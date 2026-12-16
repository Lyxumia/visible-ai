"""GroqCloud Smart integration (OpenAI-compatible chat + Whisper) with strict consent and local fallback.

Design goals:
- The Groq API key lives only in data/secrets.json (server side, chmod 0600); it is never written to config.json,
  logs, API responses or client code. Admin surfaces only ``api_key_set`` booleans.
- External calls happen only when the admin explicitly selected MATEO SMART, granted consent bound to the fixed
  Groq endpoint, and stored a key. Otherwise every path fails closed and callers use the local stack.
- GroqCloud is used on its free tier only; no billing configuration is touched. Rate-limit headers returned by
  Groq are captured for transparent quota display and a short cooldown prevents hammering after 429/auth errors.
- LLM streaming is passed through token by token so the orchestrator can synthesize and speak the first phrase
  while the rest is still being generated. ASR uses whisper-large-v3-turbo with automatic DE/ES detection.
"""
from __future__ import annotations

import asyncio
import datetime as _dt
import json
import logging
import os
import re
import threading
import time
from pathlib import Path
from typing import Any, AsyncIterator

import httpx

from . import config

log = logging.getLogger("visible.groq")

GROQ_BASE_URL = "https://api.groq.com/openai/v1"
PREFERRED_MODEL = "openai/gpt-oss-120b"
ASR_MODEL = "whisper-large-v3-turbo"
FALLBACK_MODELS = (
    "openai/gpt-oss-120b",
    "openai/gpt-oss-20b",
    "llama-3.3-70b-versatile",
    "llama-3.1-8b-instant",
)
FREE_TIER_HINT = "GroqCloud Free-Tier: GPT-OSS 120B/20B und Whisper Large V3 Turbo; die tatsächlichen Request-, Token- und Audio-Limits werden live aus den API-Headern gelesen (nur Free-Tier, keine kostenpflichtigen Kontingente)."

SMART_DEFAULTS: dict[str, Any] = {
    "mode": "local",  # "local" (MATEO LOCAL) | "smart" (MATEO SMART via GroqCloud)
    "provider": "groq",
    "external_consent": False,
    "external_consent_endpoint": "",
    "model": PREFERRED_MODEL,
    "asr_model": ASR_MODEL,
    "temperature": 0.65,
    "top_p": 0.9,
    "max_tokens": 220,
    "reasoning_effort": "low",
    "timeout": 18.0,
    "asr_timeout": 12.0,
    "tts_tempo": 1.0,
}

_KIND_TEXT = {
    "local": "MATEO LOCAL aktiv",
    "consent_required": "Externe Verarbeitung nicht freigegeben",
    "consent_endpoint_mismatch": "Freigabe nicht an den GroqCloud-Endpunkt gebunden",
    "api_key_missing": "Kein GroqCloud-API-Schlüssel gespeichert",
    "cooldown": "GroqCloud vorübergehend pausiert (Kontingent/Fehler)",
    "config": "GroqCloud nicht konfiguriert",
    "rate_limit": "GroqCloud-Kontingent/Rate-Limit erreicht",
    "auth": "GroqCloud-API-Schlüssel ungültig oder nicht berechtigt",
    "model": "GroqCloud-Modell nicht verfügbar",
    "timeout": "GroqCloud-Zeitüberschreitung",
    "network": "GroqCloud nicht erreichbar",
    "server": "GroqCloud-Serverfehler",
    "http": "GroqCloud-Anfrage abgelehnt",
    "asr_unavailable": "GroqCloud-Spracherkennung nicht verfügbar",
}


def _sanitize(text: Any, limit: int = 320) -> str:
    s = str(text or "")
    try:
        key = config.load_secrets().get("groq_api_key") or ""
        if key:
            s = s.replace(key, "[redacted]")
    except Exception:
        pass
    s = re.sub(r"gsk_[A-Za-z0-9_\-]+", "[redacted]", s)
    s = re.sub(r"Bearer\s+[A-Za-z0-9_\-\.=]+", "Bearer [redacted]", s, flags=re.I)
    s = re.sub(r"\s+", " ", s).strip()
    return s[:limit]


class GroqError(RuntimeError):
    def __init__(self, message: str, *, status: int | None = None, kind: str = "http", retry_after: float | None = None):
        super().__init__(_sanitize(message))
        self.status = status
        self.kind = kind
        self.retry_after = retry_after

    @property
    def retryable(self) -> bool:
        return self.kind in ("rate_limit", "auth", "timeout", "network", "server", "model", "asr_unavailable")


def _fmtduration(seconds: float) -> str:
    seconds = max(0, int(seconds))
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    if h:
        return f"{h}h {m:02d}m"
    if m:
        return f"{m}m {s:02d}s"
    return f"{s}s"


def parse_retry_after(value: Any) -> float | None:
    """Parse Groq Retry-After numbers or reset strings such as ``7.66s``/``2m59.56s``."""
    if value is None:
        return None
    s = str(value).strip().lower()
    if not s:
        return None
    try:
        return max(0.0, float(s))
    except ValueError:
        pass
    total = 0.0
    matched = False
    for num, unit in re.findall(r"(\d+(?:\.\d+)?)\s*(ms|s|m|h)", s):
        matched = True
        v = float(num)
        total += v * {"ms": 0.001, "s": 1.0, "m": 60.0, "h": 3600.0}[unit]
    if matched:
        return total
    return None


class GroqCloud:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._usage: dict | None = None
        self._usage_path: Path | None = None
        self._model_cache: dict[str, Any] = {"fetched_at": 0.0, "ids": [], "error": ""}
        self._model_lock = threading.Lock()
        self._cooldown_until = 0.0
        self._selected_model = ""
        self._last_engine = "local"

    # ------------------------------------------------------------------ settings / secrets
    @staticmethod
    def settings(cfg: dict | None = None) -> dict:
        cfg = cfg or config.load_config()
        raw = cfg.get("smart") if isinstance(cfg.get("smart"), dict) else {}
        out = dict(SMART_DEFAULTS)
        out.update(raw)
        # The endpoint is fixed and never user controlled: the stored key is only sent to GroqCloud.
        out["provider"] = "groq"
        out["base_url"] = GROQ_BASE_URL
        out["mode"] = "smart" if str(out.get("mode", "local")).strip().lower() == "smart" else "local"
        out["model"] = str(out.get("model") or PREFERRED_MODEL).strip()[:120] or PREFERRED_MODEL
        out["asr_model"] = str(out.get("asr_model") or ASR_MODEL).strip()[:120] or ASR_MODEL
        try:
            out["temperature"] = max(0.0, min(1.5, float(out.get("temperature", 0.65))))
        except Exception:
            out["temperature"] = 0.65
        try:
            out["top_p"] = max(0.1, min(1.0, float(out.get("top_p", 0.9))))
        except Exception:
            out["top_p"] = 0.9
        try:
            out["max_tokens"] = max(40, min(1200, int(out.get("max_tokens", 220))))
        except Exception:
            out["max_tokens"] = 220
        if str(out.get("reasoning_effort", "low")).lower() not in ("low", "medium", "high"):
            out["reasoning_effort"] = "low"
        else:
            out["reasoning_effort"] = str(out.get("reasoning_effort")).lower()
        try:
            out["timeout"] = max(4.0, min(60.0, float(out.get("timeout", 18.0))))
        except Exception:
            out["timeout"] = 18.0
        try:
            out["asr_timeout"] = max(4.0, min(45.0, float(out.get("asr_timeout", 12.0))))
        except Exception:
            out["asr_timeout"] = 12.0
        try:
            out["tts_tempo"] = max(0.85, min(1.75, float(out.get("tts_tempo", 1.0))))
        except Exception:
            out["tts_tempo"] = 1.0
        out["external_consent"] = bool(out.get("external_consent"))
        out["external_consent_endpoint"] = str(out.get("external_consent_endpoint") or "").rstrip("/")
        return out

    def get_api_key(self) -> str:
        try:
            return str(config.load_secrets().get("groq_api_key") or "").strip()
        except Exception:
            return ""

    def has_api_key(self) -> bool:
        return bool(self.get_api_key())

    def set_api_key(self, value: str | None) -> bool:
        """Store or clear the Groq key in data/secrets.json only. Returns True if a key is present afterwards."""
        with self._lock:
            sec = config.load_secrets()
            if value is None or str(value).strip() == "":
                if "groq_api_key" in sec:
                    sec.pop("groq_api_key", None)
                    config.save_secrets(sec)
                self._clear_cooldown_locked()
                return False
            key = str(value).strip()
            if key.lower().startswith("bearer "):
                key = key[7:].strip()
            if any(ch.isspace() for ch in key) or len(key) < 16 or len(key) > 240 or not re.match(r"^[A-Za-z0-9_\-\.]+$", key):
                raise ValueError("API-Schlüssel hat ein ungültiges Format.")
            sec["groq_api_key"] = key
            config.save_secrets(sec)
            # A new key supersedes a previous auth failure/cooldown and invalidates cached models.
            self._clear_cooldown_locked()
            with self._model_lock:
                self._model_cache = {"fetched_at": 0.0, "ids": [], "error": ""}
            return True

    def clear_api_key(self) -> None:
        self.set_api_key(None)

    def active_state(self, cfg: dict | None = None) -> tuple[bool, str]:
        s = self.settings(cfg)
        if s["mode"] != "smart":
            return False, "local"
        if not s["external_consent"]:
            return False, "consent_required"
        if s["external_consent_endpoint"] != GROQ_BASE_URL:
            return False, "consent_endpoint_mismatch"
        if not self.has_api_key():
            return False, "api_key_missing"
        if self.cooldown_remaining() > 0:
            return False, "cooldown"
        return True, ""

    def is_active(self, cfg: dict | None = None) -> bool:
        return self.active_state(cfg)[0]

    def _external_prereq(self, cfg: dict | None = None) -> tuple[bool, str]:
        """Consent + key required for any external Groq request (also admin model/test calls)."""
        s = self.settings(cfg)
        if not s["external_consent"]:
            return False, "consent_required"
        if s["external_consent_endpoint"] != GROQ_BASE_URL:
            return False, "consent_endpoint_mismatch"
        if not self.has_api_key():
            return False, "api_key_missing"
        return True, ""

    # ------------------------------------------------------------------ cooldown
    def cooldown_remaining(self) -> float:
        with self._lock:
            return max(0.0, self._cooldown_until - time.time())

    def _set_cooldown(self, seconds: float) -> None:
        with self._lock:
            self._cooldown_until = max(self._cooldown_until, time.time() + max(0.0, float(seconds)))
            self._save_usage_locked()

    def _clear_cooldown_locked(self) -> None:
        self._cooldown_until = 0.0
        if self._usage is not None:
            self._usage["cooldown_until"] = 0.0
            self._save_usage_locked()

    def clear_cooldown(self) -> None:
        with self._lock:
            self._clear_cooldown_locked()

    # ------------------------------------------------------------------ usage persistence
    def _usage_path_now(self) -> Path:
        return Path(config.DATA_DIR) / "groq_usage.json"

    @staticmethod
    def _empty_usage() -> dict:
        day = _dt.datetime.now().strftime("%Y-%m-%d")
        return {
            "version": 1,
            "day": day,
            "daily": {
                "requests": 0, "chat_requests": 0, "asr_requests": 0, "model_requests": 0,
                "prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0,
                "errors": 0, "fallbacks_llm": 0, "fallbacks_asr": 0, "quota_errors": 0,
            },
            "total": {
                "requests": 0, "chat_requests": 0, "asr_requests": 0, "model_requests": 0,
                "prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0,
                "errors": 0, "fallbacks_llm": 0, "fallbacks_asr": 0, "quota_errors": 0,
            },
            "limits": {},
            "last_request_at": "",
            "last_success_at": "",
            "last_service": "",
            "last_model": "",
            "last_asr_model": "",
            "last_error": "",
            "last_error_kind": "",
            "last_error_status": None,
            "tokens_estimated": False,
            "cooldown_until": 0.0,
        }

    def _load_usage_locked(self) -> dict:
        path = self._usage_path_now()
        if self._usage is not None and self._usage_path == path:
            return self._usage
        data = self._empty_usage()
        try:
            if path.exists():
                raw = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    base = self._empty_usage()
                    for key in ("daily", "total", "limits"):
                        if isinstance(raw.get(key), dict):
                            base[key].update({k: raw[key][k] for k in base[key] if k in raw[key]})
                    for key in base:
                        if key in raw and key not in ("daily", "total", "limits"):
                            base[key] = raw[key]
                    data = base
        except Exception:
            data = self._empty_usage()
        today = _dt.datetime.now().strftime("%Y-%m-%d")
        if data.get("day") != today:
            data["day"] = today
            for k in data["daily"]:
                data["daily"][k] = 0
        self._usage = data
        self._usage_path = path
        if data.get("cooldown_until"):
            try:
                self._cooldown_until = max(self._cooldown_until, float(data["cooldown_until"]))
            except Exception:
                pass
        return data

    def _save_usage_locked(self) -> None:
        if self._usage is None:
            return
        path = self._usage_path_now()
        if self._usage_path != path:
            # Isolated data directory changed (tests / fresh VISIBLE_DATA): never copy stale counters.
            self._usage = None
            self._usage_path = path
            return
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(f".json.tmp-{os.getpid()}-{threading.get_ident()}")
            tmp.write_text(json.dumps(self._usage, ensure_ascii=False, indent=2), encoding="utf-8")
            try:
                os.chmod(tmp, 0o600)
            except Exception:
                pass
            os.replace(tmp, path)
        except Exception as exc:
            log.debug("groq usage save failed: %s", _sanitize(exc, 120))

    def _reset_daily_if_needed(self, data: dict) -> None:
        today = _dt.datetime.now().strftime("%Y-%m-%d")
        if data.get("day") != today:
            data["day"] = today
            for k in data["daily"]:
                data["daily"][k] = 0

    @staticmethod
    def _parse_headers(headers: Any) -> dict:
        out: dict[str, str] = {}
        if not headers:
            return out
        try:
            items = headers.items()
        except Exception:
            return out
        for key, value in items:
            kl = str(key).lower()
            if kl.startswith("x-ratelimit-") or kl in ("retry-after",):
                name = kl[len("x-ratelimit-"):] if kl.startswith("x-ratelimit-") else kl
                out[name.replace("-", "_")] = str(value)[:160]
        return out

    def record_event(
        self,
        kind: str,
        *,
        ok: bool,
        status: int | None = None,
        error: str = "",
        error_kind: str = "",
        headers: Any = None,
        usage: dict | None = None,
        model: str = "",
        asr_model: str = "",
        fallback: str = "",
        fallback_reason: str = "",
        quota_error: bool = False,
    ) -> dict:
        with self._lock:
            data = self._load_usage_locked()
            self._reset_daily_if_needed(data)
            now = _dt.datetime.now().isoformat(timespec="seconds")
            for bucket in ("daily", "total"):
                b = data[bucket]
                if kind in ("chat", "asr", "models"):
                    b["requests"] += 1
                    key = {"chat": "chat_requests", "asr": "asr_requests", "models": "model_requests"}[kind]
                    b[key] += 1
                if fallback:
                    fkey = "fallbacks_asr" if fallback == "asr" else "fallbacks_llm"
                    b[fkey] += 1
                if quota_error:
                    b["quota_errors"] += 1
                if not ok:
                    b["errors"] += 1
                if ok and isinstance(usage, dict):
                    pt = int(usage.get("prompt_tokens") or usage.get("input_tokens") or 0)
                    ct = int(usage.get("completion_tokens") or usage.get("output_tokens") or 0)
                    tt = int(usage.get("total_tokens") or (pt + ct) or 0)
                    b["prompt_tokens"] += pt
                    b["completion_tokens"] += ct
                    b["total_tokens"] += tt
            if kind in ("chat", "asr", "models"):
                data["last_request_at"] = now
            if ok:
                data["last_success_at"] = now
                data["last_error"] = ""
                data["last_error_kind"] = ""
                data["last_error_status"] = None
                data["last_service"] = kind
                if model:
                    data["last_model"] = model
                    self._selected_model = model
                if asr_model:
                    data["last_asr_model"] = asr_model
            else:
                data["last_error"] = _sanitize(error or error_kind or "GroqCloud-Fehler", 280)
                data["last_error_kind"] = str(error_kind or "")[:40]
                data["last_error_status"] = status
            limits = self._parse_headers(headers)
            if limits:
                data["limits"].update(limits)
            if usage and isinstance(usage, dict):
                data["tokens_estimated"] = bool(usage.get("estimated"))
            if fallback:
                data["last_fallback"] = {"service": fallback, "reason": _sanitize(fallback_reason, 120), "at": now}
            if self._cooldown_until > 0:
                data["cooldown_until"] = self._cooldown_until
            self._save_usage_locked()
            return json.loads(json.dumps(data))

    def record_fallback(self, service: str, reason: str) -> None:
        """Count a turn/request that fell back to local Ollama/Whisper (without a Groq success)."""
        with self._lock:
            data = self._load_usage_locked()
            self._reset_daily_if_needed(data)
            now = _dt.datetime.now().isoformat(timespec="seconds")
            fkey = "fallbacks_asr" if service == "asr" else "fallbacks_llm"
            for bucket in ("daily", "total"):
                data[bucket][fkey] += 1
                if service == "llm" and str(reason).find("rate") >= 0:
                    pass
            data["last_fallback"] = {"service": service, "reason": _sanitize(reason, 120), "at": now}
            if reason in ("rate_limit", "quota"):
                for bucket in ("daily", "total"):
                    data[bucket]["quota_errors"] += 1
            self._save_usage_locked()

    def usage_snapshot(self) -> dict:
        with self._lock:
            data = self._load_usage_locked()
            self._reset_daily_if_needed(data)
            return json.loads(json.dumps(data))

    def reset_usage(self) -> None:
        with self._lock:
            self._usage = self._empty_usage()
            self._usage_path = self._usage_path_now()
            self._cooldown_until = 0.0
            self._usage["cooldown_until"] = 0.0
            self._save_usage_locked()

    # ------------------------------------------------------------------ HTTP helpers
    def _headers(self, *, accept: str = "application/json") -> dict:
        key = self.get_api_key()
        if not key:
            raise GroqError("Kein GroqCloud-API-Schlüssel gespeichert.", kind="api_key_missing")
        return {"Authorization": f"Bearer {key}", "Accept": accept}

    @staticmethod
    def _error_from_response(r: httpx.Response, body: str, headers: Any = None) -> GroqError:
        status = int(getattr(r, "status_code", 0) or 0)
        message = ""
        try:
            obj = json.loads(body or "{}")
            err = obj.get("error")
            if isinstance(err, dict):
                message = str(err.get("message") or err.get("code") or err.get("type") or "")
            elif isinstance(err, str):
                message = err
            elif isinstance(obj.get("message"), str):
                message = obj["message"]
        except Exception:
            message = (body or "").strip()
        lower = (message + " " + body[:300]).lower()
        hdrs = headers if headers is not None else getattr(r, "headers", None)
        ra = parse_retry_after(hdrs.get("retry-after") if hdrs is not None else None)
        if status == 429:
            kind = "rate_limit"
            if ra is None:
                ra = parse_retry_after(hdrs.get("x-ratelimit-reset-tokens") if hdrs is not None else None) or parse_retry_after(hdrs.get("x-ratelimit-reset-requests") if hdrs is not None else None)
            msg = "GroqCloud-Kontingent oder Rate-Limit erreicht."
            if message:
                msg += " " + message
            return GroqError(msg, status=status, kind=kind, retry_after=ra)
        if status in (401, 403):
            return GroqError("GroqCloud-API-Schlüssel ungültig oder nicht berechtigt.", status=status, kind="auth", retry_after=ra)
        if status == 404 or "model_not_found" in lower or "does not exist" in lower or "decommissioned" in lower or "model" in lower and "not found" in lower:
            return GroqError("GroqCloud-Modell nicht verfügbar: " + (message or str(status)), status=status, kind="model", retry_after=ra)
        if status >= 500:
            return GroqError(f"GroqCloud-Serverfehler ({status}): " + (message or "bitte später erneut versuchen"), status=status, kind="server", retry_after=ra)
        if status == 400 and "model" in lower:
            return GroqError("GroqCloud-Modell nicht akzeptiert: " + (message or "Bad Request"), status=status, kind="model", retry_after=ra)
        return GroqError(f"GroqCloud-Anfrage abgelehnt (HTTP {status}): " + (message or "Antwort ungültig"), status=status, kind="http", retry_after=ra)

    @staticmethod
    def _raise_transport(exc: Exception, timeout: float = 0.0) -> None:
        if isinstance(exc, httpx.TimeoutException):
            raise GroqError(f"GroqCloud-Zeitüberschreitung nach {timeout:.0f} s.", kind="timeout") from exc
        if isinstance(exc, httpx.ConnectError):
            raise GroqError("GroqCloud nicht erreichbar (Internet/API-Störung).", kind="network") from exc
        raise GroqError("GroqCloud-Anfrage fehlgeschlagen: " + _sanitize(exc, 160), kind="network") from exc

    def _apply_error_side_effects(self, exc: GroqError, headers: Any = None, kind: str = "chat", model: str = "") -> None:
        cooldown = 0.0
        if exc.kind == "rate_limit":
            cooldown = exc.retry_after if exc.retry_after is not None else 15.0
            cooldown = min(max(1.0, cooldown), 300.0)
        elif exc.kind == "auth":
            cooldown = min(max(30.0, exc.retry_after or 0.0), 300.0)
        elif exc.kind == "network":
            cooldown = 5.0
        elif exc.kind == "timeout":
            cooldown = 3.0
        elif exc.kind == "server":
            cooldown = 5.0
        if cooldown:
            self._set_cooldown(cooldown)
        self.record_event(
            kind, ok=False, status=exc.status, error=str(exc), error_kind=exc.kind,
            headers=headers, model=model, quota_error=(exc.kind == "rate_limit"),
        )

    # ------------------------------------------------------------------ models / availability
    async def list_models(self, *, force: bool = False, cfg: dict | None = None) -> dict:
        s = self.settings(cfg)
        ok, reason = self._external_prereq(cfg)
        if not ok:
            raise GroqError(_KIND_TEXT.get(reason, reason), kind=reason)
        now = time.time()
        with self._model_lock:
            if not force and self._model_cache.get("ids") and now - float(self._model_cache.get("fetched_at") or 0) < 300:
                return {"models": list(self._model_cache["ids"]), "preferred_available": PREFERRED_MODEL in self._model_cache["ids"],
                        "asr_available": s["asr_model"] in self._model_cache["ids"], "cached": True}
        headers = self._headers()
        t0 = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(connect=4.0, read=12.0, write=8.0, pool=4.0)) as client:
                r = await client.get(f"{GROQ_BASE_URL}/models", headers=headers)
                body = r.text[:4000]
                if r.status_code >= 400:
                    exc = self._error_from_response(r, body)
                    self._apply_error_side_effects(exc, r.headers, kind="models")
                    raise exc
                data = r.json()
                ids = sorted({str(m.get("id")) for m in (data.get("data") or []) if isinstance(m, dict) and m.get("id")})
                with self._model_lock:
                    self._model_cache = {"fetched_at": time.time(), "ids": ids, "error": ""}
                self.record_event("models", ok=True, status=r.status_code, headers=r.headers, model=s["model"])
                self._clear_cooldown_locked()
                return {"models": ids, "preferred_available": PREFERRED_MODEL in ids, "asr_available": s["asr_model"] in ids,
                        "cached": False, "latency_ms": round((time.perf_counter() - t0) * 1000, 1)}
        except GroqError:
            raise
        except Exception as exc:
            self._raise_transport(exc, 12.0)

    def cached_models(self) -> dict:
        with self._model_lock:
            ids = list(self._model_cache.get("ids") or [])
            return {"models": ids, "fetched_at": self._model_cache.get("fetched_at") or 0.0,
                    "preferred_available": (PREFERRED_MODEL in ids) if ids else None,
                    "asr_available": None if not ids else any("whisper-large-v3-turbo" == x for x in ids)}

    def choose_model(self, cfg: dict | None = None) -> str:
        s = self.settings(cfg)
        configured = s["model"]
        with self._model_lock:
            ids = list(self._model_cache.get("ids") or [])
        if ids and configured not in ids:
            for cand in FALLBACK_MODELS:
                if cand in ids:
                    return cand
        return configured

    # ------------------------------------------------------------------ chat completions
    def _chat_payload(self, messages: list[dict], s: dict, *, stream: bool, model: str,
                      temperature: float | None = None, max_tokens: int | None = None) -> dict:
        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "stream": bool(stream),
            "temperature": float(s["temperature"] if temperature is None else temperature),
            "max_tokens": int(s["max_tokens"] if max_tokens is None else max_tokens),
        }
        if s.get("top_p") is not None:
            payload["top_p"] = float(s["top_p"])
        if "gpt-oss" in model.lower():
            payload["reasoning_effort"] = str(s.get("reasoning_effort") or "low")
            payload["include_reasoning"] = False
        return payload

    async def stream_chat(
        self,
        messages: list[dict],
        temperature: float | None = None,
        max_tokens: int | None = None,
        cfg: dict | None = None,
    ) -> AsyncIterator[str]:
        ok, reason = self.active_state(cfg)
        if not ok:
            raise GroqError(_KIND_TEXT.get(reason, reason), kind=reason)
        s = self.settings(cfg)
        model = self.choose_model(cfg)
        self._last_engine = "smart"
        candidates = [model] + [m for m in FALLBACK_MODELS if m != model]
        last_exc: GroqError | None = None
        for candidate in candidates[:2]:
            payload = self._chat_payload(messages, s, stream=True, model=candidate, temperature=temperature, max_tokens=max_tokens)
            headers = self._headers(accept="text/event-stream")
            timeout_s = float(s["timeout"])
            to = httpx.Timeout(connect=4.0, read=timeout_s, write=10.0, pool=4.0)
            prompt_est = max(1, sum(len(str(m.get("content") or "")) for m in messages) // 4)
            text_parts: list[str] = []
            usage_obj: dict | None = None
            resp_headers: Any = None
            t0 = time.perf_counter()
            got_any = False
            failed = False
            recorded = False
            try:
                async with httpx.AsyncClient(timeout=to) as client:
                    async with client.stream("POST", f"{GROQ_BASE_URL}/chat/completions", headers=headers, json=payload) as r:
                        resp_headers = r.headers
                        if r.status_code >= 400:
                            body = (await r.aread()).decode("utf-8", "ignore")[:4000]
                            raise self._error_from_response(r, body, r.headers)
                        async for line in r.aiter_lines():
                            if not line:
                                continue
                            if line.startswith(":"):
                                continue
                            if not line.startswith("data:"):
                                continue
                            data_s = line[5:].strip()
                            if data_s == "[DONE]":
                                break
                            try:
                                obj = json.loads(data_s)
                            except Exception:
                                continue
                            if isinstance(obj, dict):
                                if isinstance(obj.get("usage"), dict):
                                    usage_obj = obj["usage"]
                                if isinstance(obj.get("x_groq"), dict) and isinstance(obj["x_groq"].get("usage"), dict):
                                    usage_obj = obj["x_groq"]["usage"]
                                choices = obj.get("choices") or []
                                if not choices:
                                    continue
                                delta = choices[0].get("delta") or {}
                                # Ignore reasoning/filter fields completely; only final content is spoken.
                                piece = delta.get("content")
                                if piece is None:
                                    msg = choices[0].get("message") or {}
                                    piece = msg.get("content")
                                if piece:
                                    got_any = True
                                    text_parts.append(piece)
                                    yield str(piece)
                self._record_chat_ok(candidate, prompt_est, text_parts, usage_obj, resp_headers, t0)
                recorded = True
                return
            except GroqError as exc:
                failed = True
                last_exc = exc
                self._apply_error_side_effects(exc, resp_headers, kind="chat", model=candidate)
                log.warning("GROQ chat failed model=%s kind=%s status=%s elapsed=%.2fs: %s", candidate, exc.kind, exc.status, time.perf_counter() - t0, _sanitize(exc, 200))
                if exc.kind == "model" and candidate != candidates[-1] and not text_parts:
                    continue
                raise
            except Exception as exc:
                failed = True
                last_exc = GroqError("GroqCloud-Anfrage fehlgeschlagen.", kind="network")
                try:
                    self._raise_transport(exc, timeout_s)
                except GroqError as ge:
                    last_exc = ge
                self._apply_error_side_effects(last_exc, resp_headers, kind="chat", model=candidate)
                log.warning("GROQ chat transport error model=%s kind=%s: %s", candidate, last_exc.kind, _sanitize(last_exc, 160))
                raise last_exc
            finally:
                # The reply orchestrator intentionally stops the stream after 2-3 sentences and closes the
                # generator (GeneratorExit, not Exception). The external request still consumed quota; account
                # for it with the received headers/text instead of silently undercounting usage.
                if got_any and not recorded and not failed:
                    self._record_chat_ok(candidate, prompt_est, text_parts, usage_obj, resp_headers, t0)
        if last_exc:
            raise last_exc
        raise GroqError("GroqCloud-Modell nicht verfügbar.", kind="model")

    def _record_chat_ok(self, candidate: str, prompt_est: int, text_parts: list[str],
                        usage_obj: dict | None, resp_headers: Any, t0: float) -> None:
        if isinstance(usage_obj, dict):
            usage = {
                "prompt_tokens": int(usage_obj.get("prompt_tokens") or usage_obj.get("input_tokens") or prompt_est),
                "completion_tokens": int(usage_obj.get("completion_tokens") or usage_obj.get("output_tokens") or max(1, len("".join(text_parts)) // 4)),
                "total_tokens": int(usage_obj.get("total_tokens") or 0),
                "estimated": False,
            }
            if not usage["total_tokens"]:
                usage["total_tokens"] = usage["prompt_tokens"] + usage["completion_tokens"]
        else:
            comp_est = max(1, len("".join(text_parts)) // 4) if text_parts else 1
            usage = {"prompt_tokens": prompt_est, "completion_tokens": comp_est,
                     "total_tokens": prompt_est + comp_est, "estimated": True}
        self.record_event("chat", ok=True, status=200, headers=resp_headers, usage=usage, model=candidate)
        self._clear_cooldown_locked()
        self._selected_model = candidate
        self._last_engine = "smart"
        log.info("GROQ chat ok model=%s chunks=%d elapsed=%.2fs tokens=%s%s", candidate, len(text_parts), time.perf_counter() - t0, usage.get("total_tokens"), " (geschätzt)" if usage.get("estimated") else "")

    async def complete_chat(
        self,
        messages: list[dict],
        *,
        temperature: float = 0.0,
        max_tokens: int = 16,
        timeout: float | None = None,
        cfg: dict | None = None,
        require_consent: bool = True,
    ) -> str:
        ok, reason = self._external_prereq(cfg) if require_consent else (self.active_state(cfg)[0], self.active_state(cfg)[1])
        if not ok:
            raise GroqError(_KIND_TEXT.get(reason, reason), kind=reason)
        s = self.settings(cfg)
        model = self.choose_model(cfg)
        payload = self._chat_payload(messages, s, stream=False, model=model, temperature=temperature, max_tokens=max_tokens)
        headers = self._headers()
        timeout_s = float(timeout or min(s["timeout"], 30.0))
        to = httpx.Timeout(connect=4.0, read=timeout_s, write=10.0, pool=4.0)
        t0 = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=to) as client:
                r = await client.post(f"{GROQ_BASE_URL}/chat/completions", headers=headers, json=payload)
                body = r.text[:4000]
                if r.status_code >= 400:
                    exc = self._error_from_response(r, body)
                    self._apply_error_side_effects(exc, r.headers, kind="chat", model=model)
                    raise exc
                data = r.json()
                text = ""
                try:
                    text = ((data.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
                except Exception:
                    text = ""
                usage = data.get("usage") if isinstance(data.get("usage"), dict) else None
                if usage:
                    usage = {"prompt_tokens": int(usage.get("prompt_tokens") or 0), "completion_tokens": int(usage.get("completion_tokens") or 0),
                             "total_tokens": int(usage.get("total_tokens") or 0), "estimated": False}
                else:
                    usage = {"prompt_tokens": max(1, sum(len(str(m.get("content") or "")) for m in messages) // 4),
                             "completion_tokens": max(1, len(text) // 4), "total_tokens": 0, "estimated": True}
                    usage["total_tokens"] = usage["prompt_tokens"] + usage["completion_tokens"]
                self.record_event("chat", ok=True, status=r.status_code, headers=r.headers, usage=usage, model=model)
                self._clear_cooldown_locked()
                self._selected_model = model
                return str(text)
        except GroqError:
            raise
        except Exception as exc:
            self._raise_transport(exc, timeout_s)

    # ------------------------------------------------------------------ speech recognition
    async def transcribe(self, wav_path: str | Path, language: str = "auto", prompt: str | None = None,
                         timeout: float | None = None, cfg: dict | None = None) -> dict:
        ok, reason = self.active_state(cfg)
        if not ok:
            raise GroqError(_KIND_TEXT.get(reason, reason), kind=reason)
        s = self.settings(cfg)
        path = Path(wav_path)
        if not path.exists():
            raise GroqError("Audiodatei für GroqCloud fehlt.", kind="asr_unavailable")
        timeout_s = float(timeout or s["asr_timeout"])
        headers = self._headers()
        lang = str(language or "auto").strip().lower()
        data: dict[str, str] = {"model": s["asr_model"], "response_format": "verbose_json", "temperature": "0"}
        if lang and lang not in ("auto", "de-auto", "unknown"):
            data["language"] = "es" if lang.startswith("es") else "de" if lang.startswith("de") else lang[:8]
        if prompt:
            data["prompt"] = str(prompt)[:900]
        t0 = time.perf_counter()
        resp_headers: Any = None
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(connect=4.0, read=timeout_s, write=15.0, pool=4.0)) as client:
                with open(path, "rb") as fh:
                    files = {"file": (path.name or "audio.wav", fh, "audio/wav")}
                    r = await client.post(f"{GROQ_BASE_URL}/audio/transcriptions", headers=headers, data=data, files=files)
                resp_headers = r.headers
                body = r.text[:4000]
                if r.status_code >= 400:
                    exc = self._error_from_response(r, body)
                    self._apply_error_side_effects(exc, r.headers, kind="asr", model=s["asr_model"])
                    raise exc
                obj = r.json()
                text = str(obj.get("text") or "").strip()
                detected = str(obj.get("language") or "").strip().lower()
                detected = {"german": "de", "deutsch": "de", "spanish": "es", "español": "es", "espanol": "es", "english": "en"}.get(detected, detected[:8])
                usage = obj.get("usage") if isinstance(obj.get("usage"), dict) else None
                if usage:
                    usage = {**usage, "total_tokens": int(usage.get("total_tokens") or usage.get("tokens") or 0), "estimated": False}
                else:
                    usage = {"total_tokens": 0}
                elapsed = round(time.perf_counter() - t0, 3)
                self.record_event("asr", ok=True, status=r.status_code, headers=r.headers, usage=usage, asr_model=s["asr_model"])
                self._clear_cooldown_locked()
                log.info("GROQ asr ok model=%s lang=%s detected=%s bytes=%d elapsed=%.2fs", s["asr_model"], data.get("language", "auto"), detected, path.stat().st_size, elapsed)
                return {"text": text, "language": detected or (data.get("language") or "auto"), "elapsed": elapsed, "engine": "groq", "model": s["asr_model"]}
        except GroqError:
            raise
        except Exception as exc:
            try:
                self._raise_transport(exc, timeout_s)
            except GroqError as ge:
                self._apply_error_side_effects(ge, resp_headers, kind="asr", model=s["asr_model"])
                log.warning("GROQ asr transport error model=%s kind=%s: %s", s["asr_model"], ge.kind, _sanitize(ge, 160))
                raise ge

    # ------------------------------------------------------------------ test / status
    async def test_connection(self, cfg: dict | None = None) -> dict:
        ok, reason = self._external_prereq(cfg)
        if not ok:
            raise GroqError(_KIND_TEXT.get(reason, reason), kind=reason)
        self.clear_cooldown()
        t0 = time.perf_counter()
        models_res = await self.list_models(force=True, cfg=cfg)
        text = await self.complete_chat(
            [{"role": "system", "content": "Antworte ausschließlich mit dem Wort: Bereit."},
             {"role": "user", "content": "Statusprüfung MATEO SMART. Antworte nur mit: Bereit."}],
            temperature=0.0, max_tokens=64, timeout=20.0, cfg=cfg,
        )
        s = self.settings(cfg)
        return {
            "ok": True,
            "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
            "reply": _sanitize(text, 120),
            "model": self.choose_model(cfg),
            "preferred_model": PREFERRED_MODEL,
            "preferred_available": bool(models_res.get("preferred_available")),
            "asr_model": s["asr_model"],
            "asr_available": bool(models_res.get("asr_available")),
            "models": models_res.get("models", []),
        }

    def status(self, cfg: dict | None = None, *, include_models: bool = False) -> dict:
        cfg = cfg or config.load_config()
        s = self.settings(cfg)
        active, reason = self.active_state(cfg)
        usage = self.usage_snapshot()
        models = self.cached_models()
        model_sel = self.choose_model(cfg)
        cooldown = self.cooldown_remaining()
        reason_text = ""
        if s["mode"] == "smart" and not active:
            reason_text = _KIND_TEXT.get(reason, reason)
        out = {
            "provider": "groq",
            "label": "MATEO SMART" if active else "MATEO LOCAL",
            "mode": "smart" if active else "local",
            "configured_mode": s["mode"],
            "active": active,
            "fallback_reason": "" if active else (reason if s["mode"] == "smart" else "local"),
            "reason_text": reason_text,
            "external_consent": s["external_consent"],
            "external_consent_endpoint": s["external_consent_endpoint"],
            "api_key_set": self.has_api_key(),
            "preferred_model": PREFERRED_MODEL,
            "model": s["model"],
            "selected_model": model_sel,
            "asr_model": s["asr_model"],
            "temperature": s["temperature"],
            "max_tokens": s["max_tokens"],
            "reasoning_effort": s["reasoning_effort"],
            "tts_tempo": s["tts_tempo"],
            "cooldown_remaining_s": round(cooldown, 1),
            "models_cached": models,
            "usage": usage,
            "free_tier_hint": FREE_TIER_HINT,
        }
        if include_models:
            out["models"] = list(models.get("models") or [])
        return out

    def brief_status(self, cfg: dict | None = None) -> dict:
        cfg = cfg or config.load_config()
        st = self.status(cfg)
        limits = st["usage"].get("limits") or {}
        return {
            "mode": st["mode"],
            "configured_mode": st["configured_mode"],
            "label": st["label"],
            "active": st["active"],
            "fallback_reason": st["fallback_reason"],
            "reason_text": st["reason_text"],
            "provider": "groq" if st["active"] else "local",
            "model": (st["selected_model"] or st["model"]) if st["active"] else "Ollama (lokal)",
            "asr_model": st["asr_model"] if st["active"] else "faster-whisper (lokal)",
            "api_key_set": st["api_key_set"],
            "requests_today": int((st["usage"].get("daily") or {}).get("requests") or 0),
            "requests_remaining": limits.get("remaining_requests"),
            "tokens_remaining": limits.get("remaining_tokens"),
            "cooldown_remaining_s": st["cooldown_remaining_s"],
        }

    def tts_tempo_for_active(self, cfg: dict | None = None) -> float | None:
        """Natural Piper tempo while SMART is actively serving; None = keep local tuning."""
        cfg = cfg or config.load_config()
        if self.is_active(cfg):
            return float(self.settings(cfg).get("tts_tempo", 1.0))
        return None


groq_cloud = GroqCloud()

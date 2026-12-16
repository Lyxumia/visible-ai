"""OpenAI-compatible local LLM client (LM Studio / Ollama) with optional external endpoint support."""
from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from typing import AsyncIterator

import httpx

from . import config, groq_cloud

log = logging.getLogger("visible.llm")
_TIMING_ON = os.environ.get("VISIBLE_TIMING", "0").strip().lower() in ("1", "true", "on", "yes")


class LLMError(RuntimeError):
    pass


class LLMClient:
    def __init__(self) -> None:
        self._ensure_task: asyncio.Task | None = None
        self._keep_warm_task: asyncio.Task | None = None
        self._warmup_task: asyncio.Task | None = None
        self._primed_prompt: str | None = None
        self._primed_at: float = 0.0
        self._keep_warm_running = False
        self._inflight = 0
        self._seen_ok = False
        self._last_request_end = 0.0
        self._needs_warm = False
        self._ensure_state = {"loading": False, "last_error": None, "last_ok": 0.0, "loaded_model": None}
        self._health_cache: dict[tuple, tuple[float, float, dict]] = {}
        self._lock = asyncio.Lock()

    # ---------------------------------------------------------------- config helpers
    def _llm_cfg(self) -> dict:
        return config.load_config()["llm"]

    def _headers(self, cfg: dict | None = None) -> dict:
        cfg = cfg or self._llm_cfg()
        h = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
        if cfg.get("api_key"):
            h["Authorization"] = f"Bearer {cfg['api_key']}"
        return h

    def _base(self, cfg: dict | None = None) -> str:
        cfg = cfg or self._llm_cfg()
        return (cfg.get("base_url") or "http://127.0.0.1:1234/v1").rstrip("/")

    def _is_local(self, base_url: str) -> bool:
        from urllib.parse import urlparse
        try:
            host = (urlparse(str(base_url or "")).hostname or "").strip().lower()
        except Exception:
            return False
        return host in ("127.0.0.1", "localhost", "::1")

    def _is_ollama(self, cfg: dict) -> bool:
        return str(cfg.get("provider") or "").lower() == "ollama"

    def _external_consent_error(self) -> "LLMError":
        return LLMError("Externe KI-Endpunkte sind deaktiviert, bis die ausdrückliche Freigabe im Adminbereich erteilt wurde.")

    def _external_allowed(self, cfg: dict, base: str | None = None) -> bool:
        llm_part = cfg.get("llm") if isinstance(cfg.get("llm"), dict) else cfg
        if base is None:
            base = self._base(llm_part)
        base = base.rstrip("/")
        if self._is_local(base):
            return True
        if not llm_part.get("external_consent"):
            return False
        bound = str(llm_part.get("external_consent_endpoint") or "").rstrip("/")
        return bool(bound) and bound == base

    def invalidate_health_cache(self) -> None:
        self._health_cache.clear()

    def _ollama_root(self, cfg: dict) -> str:
        base = self._base(cfg)
        return base[:-3] if base.endswith("/v1") else base

    def _ollama_options(self, cfg: dict, temperature: float, max_tokens: int) -> dict:
        opts = {"temperature": float(temperature), "num_predict": int(max_tokens)}
        for key in ("num_ctx", "num_thread", "num_batch", "top_p", "top_k", "repeat_penalty", "repeat_last_n",
                    "presence_penalty", "frequency_penalty", "seed"):
            val = cfg.get(key)
            if val is not None:
                opts[key] = val
        return opts

    def ensure_state(self) -> dict:
        return dict(self._ensure_state)

    # ---------------------------------------------------------------- model management
    async def list_models(self, base_url: str | None = None, api_key: str | None = None) -> list[str]:
        cfg = self._llm_cfg()
        base = (base_url or cfg["base_url"]).rstrip("/")
        if not self._external_allowed(cfg, base):
            raise self._external_consent_error()
        headers = self._headers({**cfg, "api_key": api_key if api_key is not None else cfg.get("api_key", "")})
        async with httpx.AsyncClient(timeout=8) as client:
            r = await client.get(f"{base}/models", headers=headers)
            r.raise_for_status()
            data = r.json()
            return [m.get("id") for m in data.get("data", []) if m.get("id")]

    async def health(self) -> dict:
        cfg = self._llm_cfg()
        base, model = self._base(cfg), cfg["model"]
        external = not self._is_local(base)
        if external and not self._external_allowed(cfg, base):
            return {
                "ok": False, "reachable": False, "model": model, "provider": cfg.get("provider"),
                "base_url": base, "is_local": False, "available": [],
                "error": "Externe KI-Endpunkte sind deaktiviert, bis die ausdrückliche Freigabe im Adminbereich erteilt wurde.",
                "consent_required": True, "ensure": self.ensure_state(),
            }
        cache_key = (base, model, bool(cfg.get("api_key")), bool(cfg.get("external_consent")))
        if external:
            cached = self._health_cache.get(cache_key)
            if cached and time.time() - cached[0] < cached[1]:
                return dict(cached[2])
        try:
            models = await asyncio.wait_for(self.list_models(), timeout=5)
            result = {
                "ok": model in models or any(model in m for m in models),
                "reachable": True,
                "model": model,
                "provider": cfg.get("provider"),
                "base_url": base,
                "is_local": not external,
                "available": models,
                "ensure": self.ensure_state(),
            }
        except Exception as exc:
            result = {
                "ok": False, "reachable": False, "model": model, "provider": cfg.get("provider"),
                "base_url": base, "is_local": not external, "available": [],
                "error": str(exc), "ensure": self.ensure_state(),
            }
        if external:
            ttl = 300.0 if result.get("ok") else 30.0
            self._health_cache[cache_key] = (time.time(), ttl, dict(result))
        return result

    async def ensure_ready(self) -> bool:
        """For the local LM Studio provider: start the server / load the chosen model if needed."""
        cfg = self._llm_cfg()
        base = self._base(cfg)
        if not self._is_local(base) or not cfg.get("auto_start_lmstudio"):
            return False
        lms = config.lms_path()
        if not lms:
            return False
        async with self._lock:
            if self._ensure_state["loading"]:
                return False
            try:
                models = await self.list_models()
                if cfg["model"] in models or any(cfg["model"] in m for m in models):
                    self._ensure_state.update(loading=False, last_error=None, last_ok=time.time())
                    return True
            except Exception:
                pass
            self._ensure_state.update(loading=True, last_error=None)

        async def _run() -> None:
            try:
                env = {**os.environ, "PATH": f"{os.path.expanduser('~/.lmstudio/bin')}:{os.environ.get('PATH', '')}"}
                # Start server (idempotent)
                p = await asyncio.create_subprocess_exec(lms, "server", "start", stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT, env=env)
                await asyncio.wait_for(p.communicate(), timeout=25)
                # If an old model is loaded, unload to avoid memory pressure; then load our model.
                p = await asyncio.create_subprocess_exec(
                    lms, "load", cfg["model"], "--identifier", cfg["model"], "--context-length", "4096", "--parallel", "1", "--gpu", "max", "--ttl", "86400", "-y",
                    stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT, env=env,
                )
                out, _ = await asyncio.wait_for(p.communicate(), timeout=240)
                if p.returncode != 0:
                    raise RuntimeError(out.decode("utf-8", "ignore")[-400:])
                self._ensure_state.update(loading=False, last_error=None, last_ok=time.time(), loaded_model=cfg["model"])
            except Exception as exc:
                self._ensure_state.update(loading=False, last_error=str(exc))
                try:
                    from . import db
                    db.log_event("llm_ensure_error", {"error": str(exc)[:400], "model": cfg["model"]})
                except Exception:
                    pass

        self._ensure_task = asyncio.create_task(_run())
        return False

    async def warmup_cache(self, system_prompt: str | None = None, timeout: float = 150.0) -> float:
        """Prime the local Ollama prompt prefix cache with the static system prompt.

        Sends a single non-streaming 1-token request whose system message matches the conversation prefix, so the
        first real turn hits a warm prefix cache instead of paying the cold prefill (~60 s on CPU-only hosts).
        Runs only for local base URLs; errors are logged and ignored.
        """
        cfg = self._llm_cfg()
        base = self._base(cfg)
        if not self._is_local(base):
            return 0.0
        system_prompt = system_prompt or ""
        t0 = time.perf_counter()
        try:
            if self._is_ollama(cfg):
                payload = {
                    "model": cfg["model"],
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": "Hallo."},
                    ],
                    "stream": False,
                    "think": bool(cfg.get("think", False)),
                    "options": {**self._ollama_options(cfg, 0.0, 1)},
                }
                if cfg.get("keep_alive") not in (None, "", -1, "-1"):
                    payload["keep_alive"] = cfg.get("keep_alive")
                url = f"{self._ollama_root(cfg)}/api/chat"
            else:
                payload = {
                    "model": cfg["model"],
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": "Hallo."},
                    ],
                    "max_tokens": 1,
                    "temperature": 0.0,
                    "stream": False,
                }
                url = f"{base}/chat/completions"
            async with httpx.AsyncClient(timeout=httpx.Timeout(connect=3.0, read=timeout, write=8.0, pool=2.0)) as client:
                r = await client.post(url, headers=self._headers(cfg), json=payload)
                r.raise_for_status()
                if self._is_ollama(cfg):
                    data = r.json()
                    if data.get("error"):
                        raise RuntimeError(str(data.get("error")))
            self._primed_prompt = system_prompt
            self._primed_at = time.time()
            return round(time.perf_counter() - t0, 3)
        except asyncio.CancelledError:
            return 0.0
        except Exception as exc:
            log.debug("LLM prompt cache warmup failed: %s", exc)
            return 0.0

    def kick_warmup_cache(self, system_prompt: str | None = None, timeout: float = 150.0) -> asyncio.Task | None:
        if not self._is_local(self._base()):
            return None
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return None
        old = getattr(self, "_warmup_task", None)
        if old is not None and not old.done():
            if system_prompt is not None and getattr(self, "_warmup_prompt", None) == system_prompt:
                return old
            old.cancel()
        if system_prompt is not None and system_prompt == getattr(self, "_primed_prompt", None):
            # The local prompt cache already holds this exact static prefix.
            return None
        self._warmup_prompt = system_prompt
        self._warmup_task = loop.create_task(self.warmup_cache(system_prompt=system_prompt, timeout=timeout))
        return self._warmup_task

    async def keep_warm(self, timeout: float = 12.0, system_prompt: str | None = None) -> float:
        """Tiny 1-token generation to keep the local model's weights paged in and the GPU pipeline warm.

        On 16 GB Macs macOS compresses idle LLM weights while TTS/ASR run; the next real request would otherwise
        stall several seconds while the model is paged back in. This ping does that work in the background.
        """
        cfg = self._llm_cfg()
        base = self._base(cfg)
        if not self._is_local(base):
            return 0.0
        if getattr(self, "_keep_warm_running", False) or getattr(self, "_inflight", 0) > 0 or not getattr(self, "_seen_ok", False):
            return 0.0
        self._keep_warm_running = True
        t0 = time.perf_counter()
        try:
            system_prompt = system_prompt if system_prompt is not None else getattr(self, "_primed_prompt", None)
            messages = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            messages.append({"role": "user", "content": "ok"})
            payload = {
                "model": cfg["model"], "messages": messages,
                "temperature": 0.0, "max_tokens": 1, "stream": False,
            }
            async with httpx.AsyncClient(timeout=httpx.Timeout(connect=2.0, read=timeout, write=5.0, pool=2.0)) as client:
                r = await client.post(f"{base}/chat/completions", headers=self._headers(cfg), json=payload)
                ok = r.status_code < 400
            if _TIMING_ON:
                import logging as _logging
                _logging.getLogger("visible.llm").info("LLMDBG keep_warm %.2fs ok=%s", time.perf_counter() - t0, ok)
            return round(time.perf_counter() - t0, 3)
        except asyncio.CancelledError:
            return 0.0
        except Exception:
            return 0.0
        finally:
            self._keep_warm_running = False
            self._keep_warm_task = None

    def kick_keep_warm(self) -> None:
        if getattr(self, "_keep_warm_running", False) or getattr(self, "_inflight", 0) > 0:
            return
        try:
            if groq_cloud.groq_cloud.is_active():
                return
        except Exception:
            pass
        self._needs_warm = False
        try:
            loop = asyncio.get_running_loop()
            self._keep_warm_task = loop.create_task(self.keep_warm())
        except RuntimeError:
            pass

    async def _cancel_keep_warm(self) -> None:
        # Only cancel the tiny idle keep-warm ping. An in-flight startup prompt-cache warmup is deliberately left
        # running: on CPU-only hosts it prefills the full static system prompt once (~2 min on a Celeron N5105),
        # and aborting it would discard all progress and force the real turn to pay the same cold prefill again.
        # With a single Ollama slot the real turn simply queues behind the warmup and then reuses the cached prefix.
        task = getattr(self, "_keep_warm_task", None)
        if task is not None and not task.done():
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                if not task.cancelled():
                    raise
            except Exception:
                pass
        self._keep_warm_task = None

    def kick_ensure(self) -> None:
        cfg = self._llm_cfg()
        if cfg.get("auto_start_lmstudio") and self._is_local(self._base(cfg)):
            try:
                loop = asyncio.get_running_loop()
                loop.create_task(self.ensure_ready())
            except RuntimeError:
                pass

    # ---------------------------------------------------------------- chat
    async def stream_chat(
        self,
        messages: list[dict],
        temperature: float | None = None,
        max_tokens: int | None = None,
        cfg_override: dict | None = None,
    ) -> AsyncIterator[str]:
        # MATEO SMART: GroqCloud streaming with automatic, transparent fallback to the local model when the
        # external API is unavailable/quota-limited/auth-failed before the first token. The local prompt cache
        # and model stay intact for fallback; no conversation data is sent without saved consent + key.
        if not (cfg_override or {}).get("_force_local"):
            try:
                smart_on = groq_cloud.groq_cloud.is_active(config.load_config())
            except Exception:
                smart_on = False
            if smart_on:
                smart_yielded = False
                try:
                    async for piece in groq_cloud.groq_cloud.stream_chat(
                        messages, temperature=temperature, max_tokens=max_tokens
                    ):
                        if not piece:
                            continue
                        smart_yielded = True
                        yield piece
                    return
                except groq_cloud.GroqError as exc:
                    if smart_yielded:
                        raise LLMError("Die externe Antwort wurde unterbrochen. Bitte versuche es noch einmal.") from exc
                    groq_cloud.groq_cloud.record_fallback("llm", exc.kind)
                    log.warning("MATEO SMART Groq nicht verfügbar (%s); automatischer Fallback auf lokales Modell.", exc.kind)
                except asyncio.CancelledError:
                    raise
                except Exception as exc:
                    if smart_yielded:
                        raise LLMError("Die externe Antwort wurde unterbrochen. Bitte versuche es noch einmal.") from exc
                    groq_cloud.groq_cloud.record_fallback("llm", "error")
                    log.warning("MATEO SMART Groq Fehler (%s); automatischer Fallback auf lokales Modell.", type(exc).__name__)
        cfg = {**self._llm_cfg(), **(cfg_override or {})}
        base = self._base(cfg)
        if not self._external_allowed(cfg, base):
            raise self._external_consent_error()
        if not self._is_local(base):
            from urllib.parse import urlparse
            log.info("LLM external request provider=%s model=%s host=%s", cfg.get("provider"), cfg.get("model"), urlparse(base).hostname)
        eff_temp = float(cfg.get("temperature", 0.7) if temperature is None else temperature)
        eff_max = int(cfg.get("max_tokens", 160) if max_tokens is None else max_tokens)
        native_ollama = self._is_ollama(cfg)
        payload = {
            "model": cfg["model"],
            "messages": messages,
            "temperature": eff_temp,
            "max_tokens": eff_max,
            "stream": True,
        }
        if cfg.get("presence_penalty") and not native_ollama:
            payload["presence_penalty"] = float(cfg["presence_penalty"])
        if cfg.get("frequency_penalty") and not native_ollama:
            payload["frequency_penalty"] = float(cfg["frequency_penalty"])
        timeout = float(cfg.get("timeout", 90))
        # If a provider/slot stalls, bound the wait for headers/first byte. Cold-start model/prompt load
        # (before the first successful request) may legitimately take the configured timeout; afterwards a
        # stalled request must surface as an error instead of hanging for minutes.
        first_token_timeout = float(cfg.get("first_token_timeout", 45.0) or 45.0)
        read_timeout = timeout if not self._seen_ok else min(timeout, max(15.0, first_token_timeout))
        to = httpx.Timeout(connect=5.0, read=read_timeout, write=15.0, pool=5.0)
        await self._cancel_keep_warm()
        _t0 = time.perf_counter()
        _dbg = os.environ.get("VISIBLE_TIMING", "0").strip().lower() in ("1", "true", "on", "yes")
        if _dbg:
            import logging as _logging
            _logging.getLogger("visible.llm").info("LLMDBG start msgs=%d total_chars=%d read_timeout=%.0fs", len(messages), sum(len(str(m.get("content") or "")) for m in messages), read_timeout)
        self._inflight = getattr(self, "_inflight", 0) + 1
        try:
            async with httpx.AsyncClient(timeout=to) as client:
                if native_ollama:
                    np_payload = {
                        "model": cfg["model"],
                        "messages": messages,
                        "stream": True,
                        "think": bool(cfg.get("think", False)),
                        "options": self._ollama_options(cfg, eff_temp, eff_max),
                    }
                    if cfg.get("keep_alive") not in (None, "", -1, "-1"):
                        np_payload["keep_alive"] = cfg.get("keep_alive")
                    async with client.stream("POST", f"{self._ollama_root(cfg)}/api/chat", headers=self._headers(cfg), json=np_payload) as r:
                        if _dbg:
                            import logging as _logging
                            _logging.getLogger("visible.llm").info("LLMDBG headers at %.2fs status=%s", time.perf_counter() - _t0, r.status_code)
                        if r.status_code >= 400:
                            body = (await r.aread()).decode("utf-8", "ignore")[:600]
                            raise LLMError(f"LLM HTTP {r.status_code}: {body}")
                        _first = True
                        async for line in r.aiter_lines():
                            if not line:
                                continue
                            try:
                                obj = json.loads(line)
                            except Exception:
                                continue
                            if obj.get("error"):
                                raise LLMError(f"LLM: {obj.get('error')}")
                            msg = obj.get("message") or {}
                            text = msg.get("content")
                            if text:
                                if _dbg and _first:
                                    import logging as _logging
                                    _logging.getLogger("visible.llm").info("LLMDBG first_delta at %.2fs", time.perf_counter() - _t0)
                                _first = False
                                self._seen_ok = True
                                yield text
                            if obj.get("done"):
                                break
                    return
                async with client.stream("POST", f"{base}/chat/completions", headers=self._headers(cfg), json=payload) as r:
                    if _dbg:
                        import logging as _logging
                        _logging.getLogger("visible.llm").info("LLMDBG headers at %.2fs status=%s", time.perf_counter() - _t0, r.status_code)
                    if r.status_code >= 400:
                        body = (await r.aread()).decode("utf-8", "ignore")[:600]
                        raise LLMError(f"LLM HTTP {r.status_code}: {body}")
                    ctype = r.headers.get("content-type", "")
                    if "text/event-stream" not in ctype:
                        # Some servers ignore stream=true
                        data = json.loads((await r.aread()).decode("utf-8", "ignore"))
                        try:
                            text = data["choices"][0]["message"].get("content") or ""
                        except Exception:
                            text = ""
                        if text:
                            yield text
                        return
                    _first = True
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
                        choices = obj.get("choices") or []
                        if not choices:
                            continue
                        ch = choices[0]
                        delta = ch.get("delta") or {}
                        text = delta.get("content")
                        if text is None:
                            text = (ch.get("message") or {}).get("content")
                        if text:
                            if _dbg and _first:
                                import logging as _logging
                                _logging.getLogger("visible.llm").info("LLMDBG first_delta at %.2fs", time.perf_counter() - _t0)
                            _first = False
                            self._seen_ok = True
                            yield text
        except httpx.ConnectError as exc:
            if self._is_local(base):
                raise LLMError(f"Kein lokales Sprachmodell erreichbar unter {base}.") from exc
            raise LLMError(f"Externes Sprachmodell nicht erreichbar unter {base}.") from exc
        except httpx.ReadTimeout as exc:
            log.warning("LLM read timeout after %.1fs model=%s base=%s", time.perf_counter() - _t0, cfg.get("model"), base)
            raise LLMError("Das Sprachmodell hat zu lange nicht geantwortet.") from exc
        except httpx.ConnectTimeout as exc:
            log.warning("LLM connect timeout after %.1fs base=%s", time.perf_counter() - _t0, base)
            raise LLMError("Das externe Sprachmodell ist nicht erreichbar." if not self._is_local(base) else "Das lokale Sprachmodell ist nicht erreichbar.") from exc
        finally:
            self._inflight = max(0, getattr(self, "_inflight", 1) - 1)
            self._last_request_end = time.time()

    async def complete_chat(
        self,
        messages: list[dict],
        temperature: float = 0.2,
        max_tokens: int = 300,
        cfg_override: dict | None = None,
        timeout: float | None = None,
    ) -> str:
        await self._cancel_keep_warm()
        cfg = {**self._llm_cfg(), **(cfg_override or {})}
        base = self._base(cfg)
        if not self._external_allowed(cfg, base):
            raise self._external_consent_error()
        if not self._is_local(base):
            from urllib.parse import urlparse
            log.info("LLM external request provider=%s model=%s host=%s", cfg.get("provider"), cfg.get("model"), urlparse(base).hostname)
        to = httpx.Timeout(connect=5.0, read=timeout or 45.0, write=15.0, pool=5.0)
        if self._is_ollama(cfg):
            payload = {
                "model": cfg["model"], "messages": messages, "stream": False,
                "think": bool(cfg.get("think", False)),
                "options": self._ollama_options(cfg, temperature, max_tokens),
            }
            if cfg.get("keep_alive") not in (None, "", -1, "-1"):
                payload["keep_alive"] = cfg.get("keep_alive")
            async with httpx.AsyncClient(timeout=to) as client:
                r = await client.post(f"{self._ollama_root(cfg)}/api/chat", headers=self._headers(cfg), json=payload)
                if r.status_code >= 400:
                    raise LLMError(f"LLM HTTP {r.status_code}: {r.text[:400]}")
                data = r.json()
                if data.get("error"):
                    raise LLMError(f"LLM: {data.get('error')}")
                return (data.get("message") or {}).get("content") or ""
        payload = {
            "model": cfg["model"], "messages": messages,
            "temperature": temperature, "max_tokens": max_tokens, "stream": False,
        }
        async with httpx.AsyncClient(timeout=to) as client:
            r = await client.post(f"{base}/chat/completions", headers=self._headers(cfg), json=payload)
            if r.status_code >= 400:
                raise LLMError(f"LLM HTTP {r.status_code}: {r.text[:400]}")
            data = r.json()
            return ((data.get("choices") or [{}])[0].get("message") or {}).get("content") or ""


llm_client = LLMClient()

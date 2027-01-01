"""VISIBLE AI – Mateo server (FastAPI, HTTPS, WebSocket sessions, admin API, media, wake word, notifications)."""
from __future__ import annotations

import asyncio
import base64
import contextlib
import io
import json
import logging
import os
import platform
import re
import shutil
import ssl
import subprocess
import sys
import tempfile
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import httpx
import psutil
import qrcode
import soundfile as sf
import uvicorn
from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile as StarletteUploadFile

from . import __version__, config, cylinder, db, duo, emotions, groq_cloud, jannik, living as living_mod, security, social, spanish, tts, video, wake
from . import memory as memory_mod
from .asr import asr_service
from .homeassistant import home_assistant
from .llm import LLMError, llm_client
from .orchestrator import Connection, Session, build_static_system_prompt, manager

ROOT = config.ROOT
WEB = config.WEB_DIR
LOG = logging.getLogger("visible.main")
DEVICE_COOKIE = "mateo_device"
DEVICE_COOKIE_MAX_AGE = 365 * 24 * 3600

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
def setup_logging() -> None:
    if getattr(setup_logging, "_done", False):
        return
    setup_logging._done = True  # type: ignore[attr-defined]
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    sh = logging.StreamHandler(sys.stderr)
    sh.setFormatter(fmt)
    root.addHandler(sh)
    try:
        from logging.handlers import RotatingFileHandler
        fh = RotatingFileHandler(config.LOG_DIR / "visible.log", maxBytes=3_000_000, backupCount=4, encoding="utf-8")
        fh.setFormatter(fmt)
        root.addHandler(fh)
    except Exception:
        pass
    for noisy in ("httpx", "httpcore", "uvicorn.access", "python_multipart"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


setup_logging()
STARTED_AT = time.time()
_background_tasks: list[asyncio.Task] = []


# ---------------------------------------------------------------------------
# App lifecycle
# ---------------------------------------------------------------------------
@asynccontextmanager
async def lifespan(app: FastAPI):
    config.ensure_bootstrapped()
    db.init_db()
    security.ensure_tls()
    db.log_event("server_started", {"version": __version__, "platform": platform.platform()})
    LOG.info("VISIBLE AI %s starting on %s", __version__, platform.platform())

    async def _refresh_net() -> None:
        try:
            await asyncio.to_thread(config.refresh_system_info)
        except Exception as exc:
            LOG.debug("system info refresh: %s", exc)

    async def _warm_asr() -> None:
        try:
            await asr_service.warmup()
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            LOG.warning("asr warmup: %s", exc)

    async def _warm_tts() -> None:
        try:
            await tts.warmup()
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            LOG.warning("tts warmup: %s", exc)
        try:
            await tts.precompute_wake_greetings()
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            LOG.warning("greeting precompute: %s", exc)

    async def _warm_llm() -> None:
        try:
            full_cfg = config.load_config()
            llm_cfg = full_cfg["llm"]
            if llm_cfg.get("provider") in ("lmstudio", "ollama") and llm_client._is_local(llm_cfg.get("base_url", "")):
                try:
                    esettings = emotions.get_settings(profile="marco", cfg=full_cfg)
                except Exception:
                    esettings = None
                warmup_task = llm_client.kick_warmup_cache(build_static_system_prompt(full_cfg, emotion_settings=esettings))
                if warmup_task is not None:
                    ms = await warmup_task
                    LOG.info("LLM prompt cache primed in %.0f ms", ms * 1000)
        except asyncio.CancelledError:
            # Shutdown cancelled the warmup; nothing left to do.
            return
        except Exception as exc:
            LOG.warning("llm prompt cache warmup: %s", exc)

    async def _warm_tailscale() -> None:
        await _refresh_net()
        try:
            ts_info = await asyncio.to_thread(config.ensure_tailscale_serve)
            if ts_info.get("serve_active"):
                LOG.info("Tailscale Serve aktiv: %s", ts_info.get("serve_url"))
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            LOG.warning("tailscale serve: %s", exc)
        await _refresh_net()

    async def _boot() -> None:
        # The HTTP server/UI is already accepting requests before _boot runs. All network metadata probes and model
        # preloads now run off the event loop and CONCURRENTLY: no blocking subprocess on /api/health, and LLM/ASR/TTS
        # models are requested at startup without waiting for each other.
        ts_task = asyncio.create_task(_warm_tailscale())
        warm_tasks = [asyncio.create_task(_warm_asr()), asyncio.create_task(_warm_tts()), asyncio.create_task(_warm_llm())]
        try:
            await asyncio.gather(ts_task, *warm_tasks, return_exceptions=True)
        except asyncio.CancelledError:
            for t in [ts_task, *warm_tasks]:
                t.cancel()
            raise

    _background_tasks.append(asyncio.create_task(_boot()))
    _background_tasks.append(asyncio.create_task(_maintenance_loop()))
    _background_tasks.append(asyncio.create_task(_llm_keep_warm_loop()))
    _background_tasks.append(asyncio.create_task(_llm_monitor_loop()))
    try:
        yield
    finally:
        for t in _background_tasks:
            t.cancel()
        for ws, conn in list(manager.connections.items()):
            if conn.session and conn.session.task and not conn.session.task.done():
                conn.session.task.cancel()
        with contextlib.suppress(Exception):
            await asr_service.stop()
        with contextlib.suppress(Exception):
            await tts.shutdown_tts()
        await jannik.renderer.close()
        db.log_event("server_stopped", {})


app = FastAPI(title="Visible AI – Mateo", version=__version__, lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None, default_response_class=JSONResponse)

# Static assets & PWA files
app.mount("/static", StaticFiles(directory=str(WEB / "static"), check_dir=False), name="static")


@app.middleware("http")
async def security_headers(request: Request, call_next):
    # The application is owner-only inside the private LAN/Tailscale network.
    # Public internet clients are rejected before any UI/API/admin access.
    if not security.is_private_client_host(_client_ip(request)):
        return JSONResponse({"detail": "Nur im privaten Netzwerk erreichbar"}, status_code=403)
    response = await call_next(request)
    headers = response.headers
    headers.setdefault("X-Content-Type-Options", "nosniff")
    headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    headers.setdefault("Referrer-Policy", "no-referrer")
    headers.setdefault("Permissions-Policy", "camera=(self), microphone=(self), fullscreen=(self), geolocation=()")
    headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
    headers.setdefault("Strict-Transport-Security", "max-age=31536000")
    path = request.url.path
    if not path.startswith("/static/") and path not in ("/media",) and not path.startswith("/media/"):
        headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data: blob:; media-src 'self' blob: data:; "
            "connect-src 'self' ws: wss: blob: data:; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "font-src 'self'; worker-src 'self'; manifest-src 'self'; frame-ancestors 'self'; base-uri 'none'; form-action 'self'",
        )
    if path in ("/", "/sw.js", "/cylinder", "/cylinder/control"):
        # App shell and service worker must never be reused from HTTP cache; the SW keeps its own offline fallback.
        headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        headers["Pragma"] = "no-cache"
        headers["Expires"] = "0"
    elif path in ("/admin", "/app.js", "/rig.js", "/styles.css", "/admin.js", "/admin.css", "/manifest.webmanifest") and not path.startswith("/static/"):
        headers["Cache-Control"] = "no-cache"
    elif path.startswith("/static/") and path == "/static/index.html":
        headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    elif path.startswith("/static/cylinder/"):
        # v88: Cylinder-Skripte, Katalog und Animationspaket dürfen nie veraltet aus
        # HTTP-/Service-Worker-Caches bedient werden; ETag-Revalidierung erlaubt 304.
        headers["Cache-Control"] = "no-cache, must-revalidate, max-age=0"
    if path.startswith("/api/cylinder/"):
        headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    return response


async def _maintenance_loop() -> None:
    """Push due reminders/timers and clean stale temp media."""
    last_net_refresh = time.time()
    net_refresh_task: asyncio.Task | None = None
    while True:
        try:
            await asyncio.sleep(2.0)
            if time.time() - last_net_refresh > 25.0:
                last_net_refresh = time.time()
                if net_refresh_task is None or net_refresh_task.done():
                    net_refresh_task = asyncio.create_task(asyncio.to_thread(config.refresh_system_info))
            for ws, conn in list(manager.connections.items()):
                if conn.role not in ("device", "admin_test") or not conn.session:
                    continue
                session = conn.session
                if session.state != "idle":
                    continue
                db.set_active_profile(conn.profile)
                due = db.due_notifications()
                for it in due:
                    db.mark_notified(int(it["id"]))
                    await session.announce_item(it)
                try:
                    await session.maybe_social_life()
                except Exception as exc:
                    LOG.debug("social loop: %s", exc)
                try:
                    await session.maybe_proactive()
                except Exception as exc:
                    LOG.debug("proactive loop: %s", exc)
                try:
                    await session.maybe_living()
                except Exception as exc:
                    LOG.debug("living loop: %s", exc)
                try:
                    await session.maybe_duo_chat()
                except Exception as exc:
                    LOG.debug("duo loop: %s", exc)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            LOG.debug("maintenance loop: %s", exc)


async def _llm_keep_warm_loop() -> None:
    """Keep the local LM Studio model's GPU state hot while Mateo is idle.

    On 16 GB Macs the Qwen TTS / Whisper MLX workers evict the LLM weights from the GPU working set during every
    spoken answer, so the next request would stall several seconds while paging back in. A tiny 1-token ping during
    idle / playback windows absorbs that switch in the background; real turns cancel it immediately.
    """
    while True:
        try:
            await asyncio.sleep(1.5)
            cfg = config.load_config()["llm"]
            # The keep-warm ping compensates for macOS GPU working-set paging (LM Studio). Ollama/llama.cpp on
            # CPU keeps the model loaded via OLLAMA_KEEP_ALIVE=-1 and caches the whole conversation prefix; a
            # ping with a different suffix would evict that prefix and add ~15-20 s to the next turn.
            if cfg.get("provider") != "lmstudio" or not llm_client._is_local(cfg.get("base_url", "")):
                continue
            if groq_cloud.groq_cloud.is_active(cfg):
                continue
            if not getattr(llm_client, "_seen_ok", False) or not getattr(llm_client, "_needs_warm", False):
                continue
            if getattr(llm_client, "_inflight", 0) > 0 or getattr(llm_client, "_keep_warm_running", False):
                continue
            if asr_service.loading or tts_worker_busy():
                continue
            busy = False
            for c in list(manager.connections.values()):
                sess = getattr(c, "session", None)
                if sess is not None and sess.task is not None and not sess.task.done():
                    busy = True
                    break
            if busy:
                continue
            if time.time() - getattr(llm_client, "_last_request_end", 0.0) < 0.8:
                continue
            llm_client.kick_keep_warm()
        except asyncio.CancelledError:
            raise
        except Exception:
            pass


def tts_worker_busy() -> bool:
    try:
        w = tts._workers.get("qwen")
        return bool(w is not None and getattr(w, "lock", None) is not None and w.lock.locked())
    except Exception:
        return False


async def _llm_monitor_loop() -> None:
    last = 0.0
    tick = 0
    while True:
        try:
            await asyncio.sleep(6)
            tick += 1
            cfg = config.load_config()["llm"]
            if time.time() - last < 12:
                continue
            if cfg.get("provider") == "lmstudio" and cfg.get("auto_start_lmstudio") and llm_client._is_local(cfg.get("base_url", "")):
                st = llm_client.ensure_state()
                if not st.get("loading"):
                    h = await llm_client.health()
                    if not h.get("ok"):
                        last = time.time()
                        await llm_client.ensure_ready()
        except asyncio.CancelledError:
            raise
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
def _web_file(name: str, media_type: str | None = None) -> FileResponse:
    p = WEB / name
    if not p.exists():
        raise HTTPException(status_code=404, detail=f"{name} not found")
    return FileResponse(str(p), media_type=media_type)


def _deep_merge(base: dict, extra: dict) -> dict:
    out = dict(base)
    for k, v in (extra or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def _bearer(request: Request) -> str | None:
    h = request.headers.get("authorization") or ""
    if h.lower().startswith("bearer "):
        return h[7:].strip()
    return request.headers.get("x-admin-token") or None


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _is_private_request(req) -> bool:
    client = getattr(req, "client", None)
    host = getattr(client, "host", None) if client else None
    return security.is_private_client_host(host)


def require_admin(request: Request) -> str:
    # Owner access is granted directly inside the private network. No admin
    # key, token prompt or login mask is required.
    if not _is_private_request(request):
        raise HTTPException(status_code=403, detail="Nur im privaten Netzwerk erreichbar")
    return "private-network"


def _admin_profile(request: Request) -> str:
    return db.set_active_profile(request.query_params.get("profile") or "marco")


def _cookie_token(request: Request) -> str | None:
    try:
        tok = request.cookies.get(DEVICE_COOKIE)
        return tok.strip() if tok and tok.strip() else None
    except Exception:
        return None


def _device_auth(request: Request, *, touch: bool = True) -> dict | None:
    """Resolve the owner directly from the private network or an existing session."""
    tok = _bearer(request)
    dev = None
    via = None
    if tok:
        dev = db.get_device_by_token_hash(security.sha256_hex(tok))
        via = "bearer" if dev else None
    if not dev:
        ctok = _cookie_token(request)
        if ctok:
            dev = db.get_device_by_token_hash(security.sha256_hex(ctok))
            via = "cookie" if dev else None
    private = _is_private_request(request)
    if dev:
        if touch:
            db.touch_device(dev["id"])
            db.set_active_profile(dev.get("profile") or "marco")
        return {"role": "admin" if private else "device", "device_id": dev["id"],
                "profile": dev.get("profile") or "marco", "device": dev, "via": via}
    if private:
        # Owner inside LAN/Tailscale: full access without key/token/pairing.
        return {"role": "admin", "device_id": "local-owner", "profile": "marco", "via": "private_network"}
    return None


def require_device_or_admin(request: Request) -> dict:
    auth = _device_auth(request)
    if not auth:
        raise HTTPException(status_code=403, detail="Nur im privaten Netzwerk erreichbar")
    return auth


def _write_pairing_artifacts(payload: dict) -> None:
    """Keep data/pairing_final.json and data/qr_final.png automatically in sync with the current QR code."""
    try:
        info = {k: v for k, v in payload.items() if k != "qr_data_url"}
        (config.DATA_DIR / "pairing_final.json").write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
        qr_b64 = str(payload.get("qr_data_url") or "").split(",", 1)[-1]
        if qr_b64:
            (config.DATA_DIR / "qr_final.png").write_bytes(base64.b64decode(qr_b64))
    except Exception as exc:
        LOG.debug("pairing artifacts: %s", exc)


def _network_snapshot(cfg: dict | None = None) -> tuple[dict, list[str], str, str]:
    """Non-blocking network summary from the background-maintained snapshot (never runs subprocesses)."""
    cfg = cfg or config.load_config()
    snap = config.system_info_cached()
    ts = dict((snap or {}).get("tailscale") or {})
    lan_ips = list((snap or {}).get("lan_ips") or [])
    port = int((cfg.get("server") or {}).get("port", 8443))
    explicit = str((cfg.get("server") or {}).get("public_base") or "").strip().rstrip("/")
    ts_cfg = str((cfg.get("server") or {}).get("tailscale_serve_url") or "").strip().rstrip("/")
    if not ts:
        ts = {"installed": False, "running": False, "dns_name": "", "ips": [], "serve_url": "", "serve_active": False,
              "https_port": config.TAILSCALE_SERVE_PORT, "message": "Netzwerkinformationen werden im Hintergrund geladen."}
        if ts_cfg.startswith("https://") and ".ts.net" in ts_cfg:
            dns = ts_cfg.split("://", 1)[1].split(":", 1)[0]
            ts.update({"installed": True, "running": True, "dns_name": dns, "serve_url": ts_cfg, "serve_active": True,
                       "message": "Tailscale Serve aktiv"})
    lan_url = f"https://{lan_ips[0]}:{port}" if lan_ips else f"https://127.0.0.1:{port}"
    ts_url = str(ts.get("serve_url") or "").rstrip("/") if ts.get("serve_active") else ""
    dns = str(ts.get("dns_name") or "")
    if explicit:
        base = explicit
    elif ts_url and (not dns or ts_url.startswith(f"https://{dns}")) and (not lan_ips or ts_url != lan_url):
        base = ts_url
    else:
        base = lan_url
    return ts, lan_ips, lan_url, base


def _pairing_payload() -> dict | None:
    cur = security.current_pairing()
    if not cur:
        return None
    ts, lan_ips, lan_url, base = _network_snapshot()
    url = f"{base}/#p={cur['code']}"
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=8, border=2)
    qr.add_data(url); qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = io.BytesIO(); img.save(buf, format="PNG")
    data_url = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
    payload = {
        **cur, "url": url, "qr_data_url": data_url, "base_url": base,
        "lan_url": lan_url, "lan_ips": lan_ips,
        "tailscale_url": ts.get("serve_url") if ts.get("serve_active") else "",
        "trusted": bool(base != lan_url and base.startswith("https://") and ".ts.net" in base),
        "delivery": "tailscale" if ".ts.net" in base else "lan",
    }
    _write_pairing_artifacts(payload)
    return payload


def _network_payload() -> dict:
    ts, lan_ips, lan_url, base = _network_snapshot()
    return {
        "lan_ips": lan_ips,
        "lan_url": lan_url,
        "primary_url": base,
        "trusted_url": bool(".ts.net" in base),
        "hostnames": config.get_local_hostnames(),
        "tailscale": ts,
        "recommended_steps": [
            "QR-Code mit der iPhone-Kamera scannen – die Seite öffnet sich in Safari und koppelt das Gerät automatisch.",
            "In Safari auf „Teilen“ → „Zum Home-Bildschirm“ tippen.",
            "Mateo vom Home-Bildschirm öffnen – die Kopplung bleibt dauerhaft gespeichert.",
        ] if ".ts.net" in base else [
            "Tailscale auf dem Mac starten und anmelden (tools/setup_tailscale.sh) – dann gilt der QR-Code automatisch als vertrauenswürdig.",
            "Ohne Tailscale: CA-Zertifikat einmalig installieren oder im QR-Ziel die Zertifikatswarnung bestätigen.",
            "QR-Code mit der iPhone-Kamera scannen und in Safari „Zum Home-Bildschirm“ wählen.",
        ],
    }


def _safe_int(v: Any, default: int, lo: int, hi: int) -> int:
    try:
        return max(lo, min(hi, int(v)))
    except Exception:
        return default


# ---------------------------------------------------------------------------
# Public pages, PWA files, certificate
# ---------------------------------------------------------------------------
@app.get("/")
async def index_page():
    return _web_file("index.html", "text/html; charset=utf-8")


@app.get("/admin")
async def admin_page():
    return _web_file("admin.html", "text/html; charset=utf-8")


@app.get("/cylinder")
async def cylinder_page():
    return _web_file("static/cylinder/cylinder.html", "text/html; charset=utf-8")


@app.get("/cylinder/control")
async def cylinder_control_page():
    return _web_file("static/cylinder/control.html", "text/html; charset=utf-8")


@app.get("/manifest.webmanifest")
async def manifest():
    return _web_file("manifest.webmanifest", "application/manifest+json")


@app.get("/sw.js")
async def service_worker():
    r = _web_file("sw.js", "application/javascript")
    r.headers["Service-Worker-Allowed"] = "/"
    r.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    r.headers["Pragma"] = "no-cache"
    return r


@app.get("/app.js")
async def app_js():
    return _web_file("app.js", "application/javascript")


@app.get("/rig.js")
async def rig_js():
    return _web_file("rig.js", "application/javascript")


@app.get("/styles.css")
async def styles_css():
    return _web_file("styles.css", "text/css")


@app.get("/admin.js")
async def admin_js():
    return _web_file("admin.js", "application/javascript")


@app.get("/admin.css")
async def admin_css():
    return _web_file("admin.css", "text/css")


@app.get("/favicon.ico")
async def favicon():
    for n in ("icons/icon-192.png", "icons/icon-192.jpg", "icons/icon-192.webp", "icons/icon-180.png"):
        p = WEB / "static" / n
        if p.exists():
            return FileResponse(str(p))
    return Response(status_code=204)


@app.get("/ca.crt")
async def ca_cert():
    p = config.CERT_DIR / "ca.crt"
    if not p.exists():
        security.ensure_tls()
    return FileResponse(str(p), media_type="application/x-x509-ca-cert", filename="visible-ai-ca.crt")


@app.get("/setup")
async def setup_page():
    ips = config.get_lan_ips()
    base = config.primary_base_url()
    html = f"""<!DOCTYPE html><html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Mateo verbinden</title><style>body{{font-family:-apple-system,system-ui,sans-serif;background:#0f0d0c;color:#f4ede4;margin:0;padding:28px;line-height:1.55}}main{{max-width:720px;margin:0 auto}}h1{{color:#f2b880}}code,a.btn{{background:#221d19;padding:2px 7px;border-radius:6px;color:#ffd9b0}}a.btn{{display:inline-block;padding:10px 16px;margin:8px 0;text-decoration:none}}li{{margin:8px 0}}small{{color:#b9aaa0}}</style></head><body><main>
<h1>Mateo auf iPhone, iPad oder Android verbinden</h1>
<p>Server: <code>{base}</code> · LAN: {', '.join(ips) or '–'}</p>
<ol>
<li><b>Zertifikat installieren:</b> <a class="btn" href="/ca.crt">Visible-AI-CA-Zertifikat herunterladen</a></li>
<li><b>iPhone/iPad:</b> Profil installieren (Einstellungen → Allgemein → VPN &amp; Geräteverwaltung) und danach unter <i>Einstellungen → Allgemein → Info → Zertifikatsvertrauen</i> vollständig vertrauen. <b>Android:</b> unter Einstellungen → Sicherheit → Verschlüsselung &amp; Anmeldedaten → Zertifikat installieren → CA-Zertifikat.</li>
<li><b>Mateo öffnen:</b> <code>{base}/#p=&lt;Pairing-Code&gt;</code> – den Code und QR-Code findest du in der Admin-Oberfläche.</li>
<li><b>Zum Home-Bildschirm:</b> In Safari „Teilen → Zum Home-Bildschirm“, in Chrome „App installieren“. Danach startet Mateo im Vollbild.</li>
<li><b>Mikrofon &amp; Wake Word:</b> Beim ersten Tippen freigeben. Die Namenserkennung läuft lokal auf deinem Mateo-Server; im Arbeitsmodus ist sie vollständig aus.</li>
</ol>
<p><small>Alle Verbindungen sind TLS-verschlüsselt. Keine Cloud, keine kostenpflichtigen Dienste.</small></p>
</main></body></html>"""
    return HTMLResponse(html)


# ---------------------------------------------------------------------------
# Public & device API
# ---------------------------------------------------------------------------
@app.get("/api/health")
async def api_health():
    # Latency-critical endpoint: never run tailscale/ipconfig subprocesses or socket probes on the event loop.
    # Uses the background-maintained snapshot (started in lifespan before heavy model warmups).
    cfg = config.load_config()
    ts, lan_ips, lan_url, base_url = _network_snapshot(cfg)
    return {
        "status": "ok",
        "name": cfg["personality"].get("name", "Mateo"),
        "version": __version__,
        "web_build": config.WEB_BUILD,
        "platform": platform.system(),
        "lan_ips": lan_ips,
        "lan_url": lan_url,
        "base_url": base_url,
        "tailscale": {"installed": bool(ts.get("installed")), "running": bool(ts.get("running")),
                      "serve_url": ts.get("serve_url") if ts.get("serve_active") else ""},
        "tls": True,
        "uptime_s": round(time.time() - STARTED_AT, 1),
        "pairing_required": False,
        "local_network_only": True,
        "smart": groq_cloud.groq_cloud.brief_status(cfg),
    }


@app.post("/api/pair")
async def api_pair(request: Request, payload: dict, response: Response):
    ip = _client_ip(request)
    if not security.limiter.allow(f"pair:{ip}", limit=12, window_s=600):
        raise HTTPException(status_code=429, detail="Zu viele Pairing-Versuche. Bitte warte einen Moment.")
    code = str(payload.get("code") or "")
    if not security.verify_and_consume_pairing(code):
        db.log_event("pair_failed", {"ip": ip})
        await asyncio.sleep(0.4)
        raise HTTPException(status_code=403, detail="Pairing-Code ungültig oder abgelaufen.")
    token = security.new_device_token()
    name = str(payload.get("name") or "Mobilgerät").strip()[:80] or "Mobilgerät"
    platform_name = str(payload.get("platform") or request.headers.get("user-agent", ""))[:120]
    profile = "niels" if str(payload.get("profile") or "").lower() == "niels" else "marco"
    db.set_active_profile(profile)
    dev = db.create_device(name, platform_name, security.sha256_hex(token), "auto")
    db.touch_device(dev["id"])
    db.log_event("device_paired", {"device_id": dev["id"], "name": name, "platform": platform_name, "profile": profile})
    await manager.broadcast_admins({"type": "device_paired", "device_id": dev["id"], "name": name, "platform": platform_name})
    # Durable secure login: HttpOnly/Secure/SameSite=Lax cookie survives iOS Safari storage eviction and page reloads.
    response.set_cookie(key=DEVICE_COOKIE, value=token, max_age=DEVICE_COOKIE_MAX_AGE, httponly=True, secure=True, samesite="lax", path="/")
    response.headers["Cache-Control"] = "no-store"
    return {"device_id": dev["id"], "token": token, "name": name, "mode_default": "auto", "profile": {"id": profile, "name": profile.capitalize()}}


@app.get("/api/auth/session")
async def api_auth_session(request: Request, response: Response):
    """Start a direct owner session inside the private LAN/Tailscale network."""
    tok = _bearer(request)
    cookie_tok = _cookie_token(request)
    dev = None
    raw_token = None
    if tok:
        dev = db.get_device_by_token_hash(security.sha256_hex(tok))
        if dev:
            raw_token = tok
    if not dev and cookie_tok:
        dev = db.get_device_by_token_hash(security.sha256_hex(cookie_tok))
        if dev:
            raw_token = cookie_tok
    response.headers["Cache-Control"] = "no-store"
    if dev and raw_token:
        db.touch_device(dev["id"])
        pid = str(dev.get("profile") or "marco")
        db.set_active_profile(pid)
        profs = db.list_profiles()
        pname = next((p["name"] for p in profs if p["id"] == pid), pid.capitalize())
        response.set_cookie(key=DEVICE_COOKIE, value=raw_token, max_age=DEVICE_COOKIE_MAX_AGE, httponly=True, secure=True, samesite="lax", path="/")
        return {
            "authenticated": True, "role": "device",
            "device": {"id": dev["id"], "name": dev.get("name"), "platform": dev.get("platform"), "profile": pid},
            "profile": {"id": pid, "name": pname}, "profiles": profs,
        }
    if _is_private_request(request):
        pid = db.get_active_profile() or "marco"
        profs = db.list_profiles()
        pname = next((p["name"] for p in profs if p["id"] == pid), pid.capitalize())
        return {
            "authenticated": True, "role": "device", "local_network": True,
            "device": {"id": "local-owner", "name": "Eigentümer", "platform": "Privates Netzwerk", "profile": pid},
            "profile": {"id": pid, "name": pname}, "profiles": profs,
        }
    return {"authenticated": False}


@app.post("/api/auth/logout")
async def api_auth_logout(response: Response):
    response.delete_cookie(key=DEVICE_COOKIE, path="/", secure=True, httponly=True, samesite="lax")
    return {"ok": True}


def _profile_preferences(pid: str) -> dict:
    pid = "niels" if str(pid or "").lower() == "niels" else "marco"
    prev = db.get_active_profile()
    switched = pid != prev
    if switched:
        db.set_active_profile(pid)
    try:
        prefs = db.get_profile_data("preferences", {}) or {}
        return prefs if isinstance(prefs, dict) else {}
    finally:
        if switched:
            db.set_active_profile(prev)


def _clean_profile_id(pid) -> str:
    return "niels" if str(pid or "").lower() == "niels" else "marco"


def _profile_activity_overrides(pid: str) -> dict:
    pid = _clean_profile_id(pid)
    prev = db.get_active_profile()
    switched = pid != prev
    if switched:
        db.set_active_profile(pid)
    try:
        data = db.get_profile_data("activity_commands", {}) or {}
        return data if isinstance(data, dict) else {}
    finally:
        if switched:
            db.set_active_profile(prev)


def _save_profile_activity_overrides(pid: str, overrides: dict) -> None:
    pid = _clean_profile_id(pid)
    prev = db.get_active_profile()
    switched = pid != prev
    if switched:
        db.set_active_profile(pid)
    try:
        db.set_profile_data("activity_commands", overrides)
    finally:
        if switched:
            db.set_active_profile(prev)


@app.get("/api/cylinder/config")
async def api_cylinder_config(auth: dict = Depends(require_device_or_admin)):
    st = cylinder.public_state()
    st["runtime"] = cylinder.runtime_status()
    st["build"] = config.WEB_BUILD
    return st


@app.put("/api/cylinder/config")
async def api_cylinder_config_save(payload: dict, auth: dict = Depends(require_device_or_admin)):
    if not isinstance(payload, dict):
        raise HTTPException(status_code=422, detail="Ungültige Zylinder-Konfiguration")
    saved = cylinder.update(payload)
    db.log_event("cylinder_config_updated", {"by": auth.get("role", "device"), "avatar": saved.get("avatar"),
                                             "live": saved.get("live"), "calibration": saved.get("calibration")})
    return {"ok": True, "build": config.WEB_BUILD, "config": saved, **{k: v for k, v in cylinder.public_state().items() if k != "config"}}


@app.post("/api/cylinder/command")
async def api_cylinder_command(payload: dict, auth: dict = Depends(require_device_or_admin)):
    if not isinstance(payload, dict):
        raise HTTPException(status_code=422, detail="Ungültiger Befehl")
    action = str(payload.get("action") or "").strip().lower()
    if action not in ("live", "mic", "listen_once", "interrupt", "gesture", "greet", "spontaneous", "emotion",
                      "calibrate", "fullscreen", "reload", "say", "sync",
                      "manual_play", "manual_pause", "manual_resume", "manual_stop", "manual_next", "manual_prev",
                      "manual_auto", "manual_loop", "manual_set_queue"):
        raise HTTPException(status_code=422, detail="Unbekannter Zylinder-Befehl")
    command_id = str(payload.get("commandId") or "")[:80]
    target_client = str(payload.get("clientId") or "").strip()[:80]
    mode_state = cylinder.desired_mode_state()
    # Live mode is server-authoritative and always available, independent of display connectivity.
    if action == "manual_auto":
        mode_state = cylinder.set_desired_mode("live")
    elif action.startswith("manual_"):
        # Reject stale in-flight manual commands after a live switch / newer mode revision.
        req_rev = payload.get("modeRevision")
        if req_rev is not None:
            try:
                if int(req_rev) < int(mode_state["revision"]):
                    return {"ok": True, "delivered": 0, "stale": True, "action": action, "commandId": command_id,
                            "desired_mode": mode_state["mode"], "desired_mode_revision": mode_state["revision"]}
            except (TypeError, ValueError):
                pass
    out = {"type": "cylinder_command", "action": action, "commandId": command_id}
    for key in ("value", "name", "gesture", "text", "entries", "index", "loopAll", "loopClip", "clip", "activity"):
        if key in payload:
            out[key] = payload[key]
    delivered = 0
    targets = []
    for ws, conn in list(manager.connections.items()):
        if conn.role in ("device", "admin_test") and conn.session is not None:
            is_cyl = bool((conn.caps or {}).get("cylinder"))
            targets.append((ws, conn, is_cyl))
    # Prefer active Cylinder display connections; fall back to all device sessions
    # for older clients/tests that do not advertise the cylinder capability.
    cyl_targets = [t for t in targets if t[2]]
    use = cyl_targets if cyl_targets else targets
    if target_client and target_client != "default":
        matched = [t for t in use if getattr(t[1], "client_id", "") == target_client]
        if matched:
            use = matched
        else:
            # Legacy/no-clientId display connections are only addressed when no
            # explicit clientId is known by both sides.
            legacy = [t for t in use if not getattr(t[1], "client_id", "")]
            use = legacy if len(legacy) == 1 and len(use) == 1 else []
    if action == "manual_play" and use:
        # Persist desired manual mode BEFORE delivering the WS command so the
        # immediate heartbeat/ACK can never race with an old desired_mode=live.
        mode_state = cylinder.set_desired_mode("manual")
    for ws, conn, _ in use:
        try:
            await ws.send_text(json.dumps(out, ensure_ascii=False))
            delivered += 1
        except Exception:
            pass
    return {"ok": True, "delivered": delivered, "action": action, "commandId": command_id,
            "desired_mode": mode_state["mode"], "desired_mode_revision": mode_state["revision"],
            "clients": [getattr(conn, "device_id", "") for _, conn, _ in use][:8]}


@app.post("/api/cylinder/heartbeat")
async def api_cylinder_heartbeat(payload: dict, auth: dict = Depends(require_device_or_admin)):
    if isinstance(payload, dict):
        cylinder.set_runtime(payload)
    dm = cylinder.desired_mode_state()
    return {"ok": True, "desired_mode": dm["mode"], "desired_mode_revision": dm["revision"]}


@app.get("/api/cylinder/status")
async def api_cylinder_status(client: str | None = None, auth: dict = Depends(require_device_or_admin)):
    dm = cylinder.desired_mode_state()
    return {"ok": True, "build": config.WEB_BUILD, "desired_mode": dm["mode"],
            "desired_mode_revision": dm["revision"], "runtime": cylinder.runtime_status(client)}


VOICE_PREVIEW_SAMPLES = {
    "greeting": "Hallo, ich bin Mateo. Schön, dass du da bist!",
    "chat": "Heute ist ein ruhiger Tag. Erzähl mir, wie es dir gerade geht.",
    "emotional": "Ich freue mich wirklich, dass du da bist. Das bedeutet mir viel.",
    "long": "Guten Abend! Ich habe heute viel nachgedacht und möchte dir eine kleine Geschichte erzählen: Von einem Spaziergang am Meer, einem warmen Kaffee und dem Gefühl, dass alles genau so sein darf, wie es ist.",
    "spanish": "¡Hola! ¿Cómo estás? Me alegra mucho verte. Vamos a hablar un poco en español.",
}
VOICE_PREVIEW_LOCK = asyncio.Lock()


@app.post("/api/cylinder/voice/preview")
async def api_cylinder_voice_preview(payload: dict, auth: dict = Depends(require_device_or_admin)):
    """Direct local TTS preview for the cylinder control (never touches the live turn)."""
    if not isinstance(payload, dict):
        raise HTTPException(status_code=422, detail="Ungültige Hörprobe")
    cc = cylinder.load()
    sample = str(payload.get("sample") or "").strip().lower()
    lang = str(payload.get("lang") or "de").strip().lower()
    if sample in VOICE_PREVIEW_SAMPLES:
        text = VOICE_PREVIEW_SAMPLES[sample]
        if sample == "spanish":
            lang = "es"
    else:
        text = str(payload.get("text") or "").strip()
    text = text[:400]
    if not text:
        raise HTTPException(status_code=422, detail="Leerer Hörproben-Text")
    voice = str(payload.get("voice") or "").strip() or None
    voice_es = str(payload.get("voice_es") or "").strip() or None
    if voice is None and lang != "es":
        voice = str(cc.get("voice") or "").strip() or None
    if voice_es is None and lang == "es":
        voice_es = str(cc.get("voice_es") or "").strip() or None
    avatar = str(payload.get("avatar") or cc.get("avatar") or "").strip() or None
    emotion = str(payload.get("emotion") or "freundlich").strip() or None
    out = config.MEDIA_DIR / f"cylinder_preview_{uuid.uuid4().hex[:10]}.wav"
    try:
        async with VOICE_PREVIEW_LOCK:
            syn = await tts.synthesize(
                text, out, voice=voice, voice_es=voice_es, avatar=avatar, emotion=emotion,
                force_language=("es" if lang == "es" else None),
            )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Sprachsynthese fehlgeschlagen: {exc}")
    rel = out.relative_to(config.MEDIA_DIR).as_posix()
    signed = security.sign_media(rel, ttl=900)
    return {
        "ok": True, "url": signed["url"], "text": syn["text"], "duration": syn["duration"],
        "tts_ms": syn.get("tts_ms", 0), "timeline": syn.get("timeline"), "sample": sample or None,
        "lang": lang, "voice": (voice_es or syn.get("voice")) if lang == "es" else (voice or syn.get("voice")),
        "voice_es": voice_es or syn.get("voice_es"),
        "spans": syn.get("spans"), "avatar": avatar, "emotion": emotion,
    }


@app.get("/api/client/config")
async def api_client_config(response: Response, build: str = "", auth: dict = Depends(require_device_or_admin)):
    cfg = config.load_config()
    profs = db.list_profiles()
    active_persona = config.active_persona(cfg)
    activity_overrides = _profile_activity_overrides(str(auth.get("profile") or "marco"))
    response.headers["Cache-Control"] = "no-store"
    # Only clear the HTTP cache when a client runs an older/missing build.
    # Matching builds keep versioned static assets, animation packs and public
    # avatar models cached, so reloads and avatar selection stay fast.
    if build != config.WEB_BUILD:
        response.headers["Clear-Site-Data"] = '"cache"'
    wake_out = {**cfg.get("wake", {}), "words": config.persona_wake_words(cfg),
                "enabled": bool(cfg.get("wake", {}).get("enabled", True)) and wake.wake_models.load()}
    return {
        "name": active_persona.get("name", "Mateo"),
        "web_build": config.WEB_BUILD,
        "greeting": active_persona.get("greeting", ""),
        "profile": {"id": auth.get("profile", "marco"), "name": next((p["name"] for p in profs if p["id"] == auth.get("profile", "marco")), "Marco")},
        "profiles": profs,
        "display": cfg.get("display", {}),
        "avatar": cfg.get("avatar", {}),
        "jannik_available": bool(jannik.executable() and "jannik_schumann" in jannik.AVATARS
                                 and jannik.AVATARS["jannik_schumann"][1].is_file()),
        "avatars_3d": jannik.gallery_config(activity_overrides),
        "active_avatar": cfg.get("active_avatar", "mateo"),
        "persona": _persona_fields(active_persona),
        "avatar_personas": cfg.get("avatar_personas", {}),
        "proactive": cfg.get("proactive", {}),
        "living": living_mod.living_public_state(cfg),
        "apartment": __import__("app.apartment", fromlist=["public_state"]).public_state(),
        "preferences": _profile_preferences(str(auth.get("profile") or auth.get("device_id") or "marco")),
        "wardrobe": cfg.get("wardrobe", {}),
        "client_defaults": cfg.get("client_defaults", {}),
        "wake": wake_out,
        "spanish": {"enabled": bool(cfg.get("spanish", {}).get("enabled", True))},
        "smart": groq_cloud.groq_cloud.brief_status(cfg),
    }




_PERSONA_KEYS = ("name", "traits", "greeting", "voice", "voice_es", "tts_tempo", "rate", "flirt_intensity",
                 "speech_style", "likes", "dislikes", "flirt_style", "favorite_activity", "role", "age", "origin", "language",
                 "humor", "hobbies", "interests", "social_habits", "daily_rhythm", "favorite_activities", "emotional_reactions")


def _persona_fields(persona: dict) -> dict:
    src = persona if isinstance(persona, dict) else {}
    return {
        "name": src.get("name", ""), "traits": src.get("traits", ""), "greeting": src.get("greeting", ""),
        "voice": src.get("voice", ""), "voice_es": src.get("voice_es", ""),
        "tts_tempo": src.get("tts_tempo", 1.0), "rate": src.get("rate", 0.51),
        "flirt": src.get("flirt_intensity", 35),
        "speech_style": src.get("speech_style", ""), "likes": src.get("likes", ""),
        "dislikes": src.get("dislikes", ""), "flirt_style": src.get("flirt_style", ""),
        "favorite_activity": src.get("favorite_activity", ""),
        "humor": src.get("humor", ""), "hobbies": src.get("hobbies", ""), "interests": src.get("interests", ""),
        "social_habits": src.get("social_habits", ""), "daily_rhythm": src.get("daily_rhythm", {}),
        "favorite_activities": src.get("favorite_activities", []),
        "emotional_reactions": src.get("emotional_reactions", {}),
    }


@app.put("/api/client/persona")
async def api_client_persona(payload: dict, auth: dict = Depends(require_device_or_admin)):
    if not isinstance(payload, dict):
        raise HTTPException(status_code=422, detail="Ungültige Persönlichkeitsdaten")
    cfg = config.load_config()
    allowed_avatars = {"mateo", "jannik"} | set(jannik.AVATARS.keys())
    avatar = str(payload.get("avatar") or cfg.get("active_avatar") or "mateo")
    if avatar not in allowed_avatars:
        raise HTTPException(status_code=404, detail="Unbekannter Avatar")
    preset = dict((cfg.get("avatar_personas") or {}).get(avatar) or {})
    p = cfg.setdefault("personality", {})
    def text(key, limit, allow_empty=False):
        if key not in payload or not isinstance(payload[key], str):
            return
        value = payload[key].strip()[:limit]
        if value or allow_empty:
            preset[key] = value
    text("name", 40); text("traits", 600); text("greeting", 300, True)
    text("voice", 80); text("voice_es", 80)
    text("speech_style", 300, True); text("likes", 500, True); text("dislikes", 500, True)
    text("flirt_style", 400, True); text("favorite_activity", 60, True)
    text("role", 120, True); text("origin", 80); text("language", 40)
    text("humor", 260, True); text("social_habits", 360, True); text("hobbies", 500, True); text("interests", 500, True)
    for key, cap in (("daily_rhythm", 12), ("emotional_reactions", 12)):
        if key in payload and isinstance(payload[key], dict):
            clean = {}
            for k, v in payload[key].items():
                if isinstance(v, (str, int, float)) and len(clean) < cap:
                    clean[str(k)[:40]] = str(v)[:180] if isinstance(v, str) else v
            preset[key] = clean
    if "favorite_activities" in payload and isinstance(payload["favorite_activities"], list):
        preset["favorite_activities"] = [str(x).strip()[:60] for x in payload["favorite_activities"][:12] if str(x).strip()]
    try:
        if "tts_tempo" in payload:
            preset["tts_tempo"] = round(max(.8, min(2.0, float(payload["tts_tempo"]))), 2)
        if "rate" in payload:
            preset["rate"] = round(max(.25, min(.8, float(payload["rate"]))), 2)
        if "flirt" in payload:
            preset["flirt_intensity"] = int(max(0, min(100, float(payload["flirt"]))))
        if "age" in payload:
            preset["age"] = int(max(18, min(99, float(payload["age"]))))
    except (TypeError, ValueError):
        raise HTTPException(status_code=422, detail="Ungültige Stimmeinstellung") from None
    if not str(preset.get("name") or "").strip():
        raise HTTPException(status_code=422, detail="Anzeigename darf nicht leer sein")
    cfg.setdefault("avatar_personas", {})[avatar] = preset
    active = str(cfg.get("active_avatar") or "mateo")
    if avatar == active or (avatar == "mateo" and active == "mateo"):
        for key in _PERSONA_KEYS:
            if preset.get(key) not in (None, ""):
                p[key] = preset[key]
    config.save_config(cfg)
    db.log_event("persona_updated", {"by": auth.get("role", "device"), "avatar": avatar})
    effective = preset if avatar == active else cfg["personality"]
    return {"ok": True, "avatar": avatar, "persona": _persona_fields(effective),
            "avatar_persona": _persona_fields(preset)}


@app.post("/api/client/persona/activate")
async def api_client_persona_activate(payload: dict, auth: dict = Depends(require_device_or_admin)):
    if not isinstance(payload, dict):
        raise HTTPException(status_code=422, detail="Ungültige Anfrage")
    avatar = str(payload.get("avatar") or "")
    allowed = {"mateo", "jannik"} | set(jannik.AVATARS.keys())
    if avatar not in allowed:
        raise HTTPException(status_code=404, detail="Unbekannter Avatar")
    cfg = config.load_config()
    preset = (cfg.get("avatar_personas") or {}).get(avatar)
    if not isinstance(preset, dict):
        raise HTTPException(status_code=404, detail="Keine Persönlichkeit hinterlegt")
    p = cfg.setdefault("personality", {})
    for key in _PERSONA_KEYS:
        if key in preset and preset[key] not in (None, ""):
            p[key] = preset[key]
    cfg["active_avatar"] = "jannik" if avatar == "jannik_schumann" else avatar
    config.save_config(cfg)
    # Return the avatar-scoped conversation context so the client switches history,
    # persona, wake words and voice together.
    pid = _clean_profile_id(auth.get("profile"))
    prev = db.get_active_profile()
    if pid != prev:
        db.set_active_profile(pid)
    db.set_active_avatar(cfg["active_avatar"])
    conv = db.active_conversation()
    recent = [{"role": m["role"], "content": m["content"], "ts": m["created_at"]}
              for m in db.get_messages(conv["id"], limit=24, ascending=True)]
    if pid != prev:
        db.set_active_profile(prev)
    db.log_event("persona_activated", {"avatar": avatar, "by": auth.get("role", "device")})
    return {"ok": True, "avatar": avatar, "active_avatar": cfg["active_avatar"],
            "persona": _persona_fields(p), "wake_words": config.persona_wake_words(cfg),
            "conversation": {"id": conv["id"], "title": conv.get("title", "")}, "recent": recent}


def _device_private(device_id):
    for conn in list(manager.connections.values()):
        sess = getattr(conn, "session", None)
        if getattr(conn, "device_id", None) == device_id and sess is not None and getattr(sess, "private_mode", False):
            return True
    return False


def _bathroom_model_context(request: Request) -> bool:
    """Bathroom/shower scenes use only the original base model (basis)."""
    qp = request.query_params
    scene = str(qp.get("scene") or "").strip().lower()
    context = str(qp.get("context") or "").strip().lower()
    shower = str(qp.get("shower") or "").strip().lower()
    return (scene == "bathroom" or context in ("bathroom", "shower")
            or shower in ("1", "true", "yes", "run", "hair", "soap", "rinse"))


def _sauna_model_context(request: Request) -> bool:
    """The whole sauna/wellness scene is strictly base-model-only (basis)."""
    qp = request.query_params
    return (str(qp.get("scene") or "").strip().lower() == "sauna"
            or str(qp.get("context") or "").strip().lower() == "sauna")


@app.get("/api/avatar/3d/model/{avatar}/{outfit}")
async def api_avatar_3d_model(avatar: str, outfit: str, request: Request):
    auth = await run_in_threadpool(lambda: _device_auth(request, touch=False))
    if not auth:
        raise HTTPException(status_code=401, detail="Authentifizierung erforderlich")
    if avatar not in jannik.AVATARS or outfit not in ("alltag", "sport", "nude", "basis"):
        raise HTTPException(status_code=404, detail="Modell nicht gefunden")
    sauna_ctx = _sauna_model_context(request)
    if sauna_ctx and outfit != "basis":
        raise HTTPException(status_code=403, detail="Sauna nur mit Basismodell")
    bathroom_basis = outfit == "basis" and (_bathroom_model_context(request) or sauna_ctx)
    cylinder_ctx = str(request.query_params.get("cylinder") or "").strip().lower() in ("1", "true", "yes")
    if cylinder_ctx and outfit in ("nude", "basis") and not bool(cylinder.load().get("private_mode")):
        raise HTTPException(status_code=403, detail="Privatmodus erforderlich")
    if (outfit in ("nude", "basis") and auth.get("role") != "admin"
            and not _device_private(auth.get("device_id")) and not bathroom_basis):
        raise HTTPException(status_code=403, detail="Privatmodus erforderlich")
    # v86: original v84 skin textures remain the base; natural anatomical hair enhancement
    # (v86) is served only for cylinder mode. hair=0 / classic views use the originals.
    path = config.ASSETS_DIR / "avatar3d" / f"{avatar}_{outfit}.glb"
    hair = str(request.query_params.get("hair") or "").strip().lower()
    if cylinder_ctx and hair != "0":
        enhanced = config.ASSETS_DIR / "avatar3d_v86" / f"{avatar}_{outfit}.glb"
        if enhanced.is_file():
            path = enhanced
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Modell nicht gefunden")
    # Public everyday outfits may be cached browser-private (versioned URL);
    # protected Nude/Basis models are never cached.
    cache_control = "private, no-store" if outfit in ("nude", "basis") else "private, max-age=3600"
    return FileResponse(str(path), media_type="model/gltf-binary", headers={"Cache-Control": cache_control})


@app.post("/api/client/apartment")
async def api_client_apartment(payload: dict, auth: dict = Depends(require_device_or_admin)):
    try:
        state = __import__("app.apartment", fromlist=["record_presence"]).record_presence(payload)
        return {"ok": True, "apartment": state}
    except Exception as exc:
        raise HTTPException(status_code=422, detail="Wohnungszustand konnte nicht gespeichert werden") from exc


@app.get("/api/client/living")
async def api_client_living(auth: dict = Depends(require_device_or_admin)):
    cfg = config.load_config()
    session = None
    for conn in list(manager.connections.values()):
        if conn.session and auth.get("role") != "admin" and conn.device_id == auth.get("device_id"):
            session = conn.session
            break
    if session is not None:
        state = session.living.snapshot()
    else:
        ctrl = living_mod.LivingController("")
        ctrl.sync_from_config()
        state = ctrl.snapshot()
    duo_state = None
    if session is not None:
        try:
            duo_state = duo.public_state(cfg, persist=not getattr(session, "private_mode", False),
                                         runtime=getattr(session, "_duo_runtime", None))
        except Exception:
            duo_state = None
    else:
        try:
            duo_state = duo.public_state(cfg, persist=True)
        except Exception:
            duo_state = None
    social_state = None
    try:
        if session is not None:
            social_state = social.public_state(session, cfg, persist=not getattr(session, "private_mode", False),
                                               runtime=getattr(session, "_duo_runtime", None))
        else:
            social_state = social.public_state(None, cfg, persist=True)
    except Exception:
        social_state = None
    return {"ok": True, "state": state, "config": living_mod.living_public_state(cfg), "duo": duo_state, "social": social_state}


@app.post("/api/client/living")
async def api_client_living_update(payload: dict, auth: dict = Depends(require_device_or_admin)):
    if not isinstance(payload, dict):
        raise HTTPException(status_code=422, detail="Ungültige Living-Mode-Anfrage")
    cfg = config.load_config()
    try:
        living_mod.apply_living_update(payload, cfg)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    cfg = config.load_config()
    state = None
    for conn in list(manager.connections.values()):
        if conn.role in ("device", "admin_test") and conn.session:
            sess = conn.session
            sess.living.sync_from_config()
            if not sess.private_mode:
                try:
                    await sess.living.refresh_ha()
                except Exception:
                    pass
            try:
                await sess.send({"type": "living_state", **sess.living.snapshot()})
            except Exception:
                pass
            try:
                await sess.send_social_state()
            except Exception:
                pass
            if state is None:
                state = sess.living.snapshot()
            if sess.living.mode == "living" and sess.state == "idle":
                try:
                    await sess.maybe_living(force=bool(payload.get("mode") == "living" or payload.get("music")))
                except Exception:
                    pass
    if state is None:
        ctrl = living_mod.LivingController("")
        ctrl.sync_from_config()
        state = ctrl.snapshot()
    if auth.get("role") != "admin":
        db.log_event("living_updated", {"by": auth.get("role", "device"), "mode": payload.get("mode"),
                                         "music": payload.get("music")})
    return {"ok": True, "state": state, "config": living_mod.living_public_state(cfg)}


@app.post("/api/client/proactive")
async def api_client_proactive(payload: dict, auth: dict = Depends(require_device_or_admin)):
    if not isinstance(payload, dict):
        raise HTTPException(status_code=422, detail="Ungültige Anfrage")
    cfg = config.load_config()
    pc = cfg.setdefault("proactive", {})
    if "enabled" in payload:
        pc["enabled"] = bool(payload.get("enabled"))
    for key, low, high in (("interval_s", 10, 1800), ("min_gap_s", 5, 600)):
        if key in payload:
            try:
                pc[key] = max(low, min(high, int(float(payload[key]))))
            except (TypeError, ValueError):
                raise HTTPException(status_code=422, detail="Ungültiger Abstand") from None
    if "use_llm" in payload:
        pc["use_llm"] = bool(payload.get("use_llm"))
    config.save_config(cfg)
    db.log_event("proactive_updated", {"by": auth.get("role", "device"), "enabled": pc.get("enabled"), "interval_s": pc.get("interval_s")})
    return {"ok": True, "proactive": dict(pc)}


@app.get("/api/client/preferences")
async def api_client_preferences(auth: dict = Depends(require_device_or_admin)):
    pid = str(auth.get("profile") or "marco").lower()
    if pid not in ("marco", "niels"):
        pid = "marco"
    prev = db.get_active_profile()
    switched = pid != prev
    if switched:
        db.set_active_profile(pid)
    try:
        prefs = db.get_profile_data("preferences", {}) or {}
    finally:
        if switched:
            db.set_active_profile(prev)
    return {"ok": True, "profile": pid, "preferences": prefs if isinstance(prefs, dict) else {}}


@app.put("/api/client/preferences")
async def api_client_preferences_save(payload: dict, auth: dict = Depends(require_device_or_admin)):
    if not isinstance(payload, dict):
        raise HTTPException(status_code=422, detail="Ungültige Vorlieben")
    pid = str(auth.get("profile") or "marco").lower()
    if pid not in ("marco", "niels"):
        pid = "marco"
    clean = {}
    for key in ("likes", "dislikes", "notes"):
        val = str(payload.get(key) or "").strip()
        clean[key] = val[:600]
    prev = db.get_active_profile()
    switched = pid != prev
    if switched:
        db.set_active_profile(pid)
    try:
        db.set_profile_data("preferences", clean)
    finally:
        if switched:
            db.set_active_profile(prev)
    db.log_event("preferences_updated", {"by": auth.get("role", "device"), "profile": pid})
    return {"ok": True, "profile": pid, "preferences": clean}


@app.get("/api/avatar/3d/catalog")
async def api_avatar_3d_catalog(auth: dict = Depends(require_device_or_admin)):
    overrides = _profile_activity_overrides(str(auth.get("profile") or "marco"))
    return {"ok": True, "catalog": jannik.gallery_config(overrides)}


@app.get("/api/client/activity-commands")
async def api_client_activity_commands(auth: dict = Depends(require_device_or_admin)):
    pid = _clean_profile_id(auth.get("profile"))
    overrides = _profile_activity_overrides(pid)
    cfg = jannik.gallery_config(overrides)
    return {"ok": True, "profile": pid, "overrides": overrides,
            "categories": cfg["activity_categories"],
            "movements": cfg["movements"], "private_movements": cfg["private_movements"]}


@app.put("/api/client/activity-commands")
async def api_client_activity_commands_save(payload: dict, auth: dict = Depends(require_device_or_admin)):
    pid = _clean_profile_id(auth.get("profile"))
    overrides = _profile_activity_overrides(pid)
    try:
        updated = jannik.apply_activity_override(overrides, payload if isinstance(payload, dict) else {})
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc).strip("'")) from None
    except ValueError as exc:
        raise HTTPException(status_code=409 if "belegt" in str(exc) else 422, detail=str(exc)) from None
    _save_profile_activity_overrides(pid, updated)
    cid = payload.get("id")
    db.log_event("activity_commands_updated", {"profile": pid, "id": cid, "reset": bool(payload.get("reset")), "by": auth.get("role", "device")})
    cfg = jannik.gallery_config(updated)
    entry = next((a for a in (cfg["movements"] + cfg["private_movements"]) if a["id"] == cid), None)
    return {"ok": True, "profile": pid, "id": cid, "activity": entry, "customized": bool(entry and entry.get("customized"))}


@app.get("/api/avatar/3d/animations-private")
async def api_avatar_3d_animations_private(request: Request):
    auth = await run_in_threadpool(lambda: _device_auth(request, touch=False))
    if not auth:
        raise HTTPException(status_code=401, detail="Authentifizierung erforderlich")
    if auth.get("role") != "admin" and not _device_private(auth.get("device_id")):
        raise HTTPException(status_code=403, detail="Privatmodus erforderlich")
    path = config.ASSETS_DIR / "avatar3d" / "animations_private.glb"
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Animationen nicht gefunden")
    return FileResponse(str(path), media_type="model/gltf-binary", headers={"Cache-Control": "private, max-age=300"})


@app.post("/api/avatar/jannik/frame")
@app.post("/api/avatar/3d/frame")
async def api_jannik_frame(request: Request):
    gallery = request.url.path == "/api/avatar/3d/frame"
    if not await run_in_threadpool(lambda: _device_auth(request, touch=False)):
        raise HTTPException(status_code=401, detail="Authentifizierung erforderlich")
    executable = jannik.executable()
    if not executable:
        raise HTTPException(status_code=404, detail="Jannik ist auf diesem Server nicht aktiviert")
    if request.headers.get("content-type", "").split(";")[0] != "application/json":
        raise HTTPException(status_code=415)
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > 1024:
            raise HTTPException(status_code=413)
        body.extend(chunk)
    try:
        state = jannik.frame_request(json.loads(body), gallery=gallery)
    except (ValueError, RecursionError):
        raise HTTPException(status_code=422, detail="Ungültige Animation") from None
    if gallery and not jannik.AVATARS[state["avatar"]][1].is_file():
        raise HTTPException(status_code=404, detail="Das lokale Mastermodell fehlt")
    try:
        frame = await jannik.renderer.frame(state, executable)
    except jannik.Busy:
        raise HTTPException(status_code=429, detail="Janniks Renderer ist beschäftigt") from None
    except (OSError, RuntimeError, ValueError, asyncio.TimeoutError) as exc:
        LOG.warning("Jannik portrait renderer unavailable (%s)", type(exc).__name__)
        raise HTTPException(status_code=503, detail="Janniks Renderer ist nicht verfügbar") from None
    return Response(frame, media_type="image/jpeg", headers={"Cache-Control": "no-store"})

_ASR_REPEAT_RE = re.compile(r"(\b[\wÄÖÜäöüß']+(?:\s+[\wÄÖÜäöüß']+){0,2}\b)(?:[,\s]+\1){3,}", re.I)


def _asr_text_looks_degenerate(text: str) -> bool:
    """Detect faster-whisper repetition hallucinations (e.g. Spanish audio forced to German).

    Such loops are both wrong and harmful: the oversized transcript made the next LLM prefill take
    ~20 s on the CPU host. Callers retry once with auto language detection and cap the prompt text.
    """
    t = (text or "").strip()
    if len(t) > 900:
        return True
    return bool(_ASR_REPEAT_RE.search(t))


def _cap_asr_text(text: str, limit: int = 1200) -> str:
    t = (text or "").strip()
    return t if len(t) <= limit else t[:limit].rstrip()


async def _transcribe_upload(file_bytes: bytes, filename: str = "audio.wav", language: str = "auto", timeout: float = 20.0) -> dict:
    if not file_bytes:
        raise HTTPException(status_code=400, detail="Keine Audiodaten empfangen")
    if len(file_bytes) > 20_000_000:
        raise HTTPException(status_code=413, detail="Audiodatei zu groß")
    suffix = Path(filename or "audio.wav").suffix.lower()
    if suffix not in (".wav", ".webm", ".ogg", ".mp3", ".m4a", ".mp4", ".aac", ".caf", ".aiff", ".flac"):
        suffix = ".wav"
    fd_in, tmp_in = tempfile.mkstemp(suffix=suffix, dir=str(config.TMP_DIR)); os.close(fd_in)
    fd_out, tmp_out = tempfile.mkstemp(suffix=".wav", dir=str(config.TMP_DIR)); os.close(fd_out)
    try:
        Path(tmp_in).write_bytes(file_bytes)
        # Normalise to 16 kHz mono PCM16 WAV (robust for all browser recording formats)
        src = tmp_in
        try:
            info = sf.info(tmp_in)
            if not (info.samplerate == 16000 and info.channels == 1 and info.format == "WAV"):
                raise RuntimeError("needs conversion")
            shutil.copyfile(tmp_in, tmp_out)
            src = tmp_out
        except Exception:
            ff = video._ffmpeg()
            r = await asyncio.create_subprocess_exec(ff, "-y", "-loglevel", "error", "-i", tmp_in, "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", tmp_out, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
            _o, err = await asyncio.wait_for(r.communicate(), timeout=30)
            if r.returncode != 0 or not Path(tmp_out).exists():
                raise HTTPException(status_code=400, detail="Audioformat konnte nicht gelesen werden: " + err.decode("utf-8", "ignore")[-200:])
        lang = "auto" if (language or "auto") in ("auto", "", "de-auto") else language
        t0 = time.perf_counter()
        smart_cfg = config.load_config()
        smart_active, smart_reason = groq_cloud.groq_cloud.active_state(smart_cfg)
        smart_attempted = False
        smart_fallback_reason = ""
        if smart_active:
            smart_attempted = True
            try:
                smart_to = min(float(groq_cloud.groq_cloud.settings(smart_cfg).get("asr_timeout", 12.0)), max(3.0, timeout))
                # Whisper Large V3 Turbo auto-detects German/Spanish even though the local ASR hint is
                # fixed to "de" for speed; the local fallback below keeps using the fast fixed hint.
                gres = await groq_cloud.groq_cloud.transcribe(tmp_out, language="auto", timeout=smart_to, cfg=smart_cfg)
                gtext = _cap_asr_text((gres.get("text") or "").strip())
                gdetected = str(gres.get("language") or "").strip().lower()
                # Whisper auto sometimes labels short German clips as another language (e.g. Icelandic) and
                # returns gibberish ("Já, kýp."). Restrict failures to the client hint (de/es) once instead of
                # forwarding a wrong-language transcript to the LLM.
                if lang in ("de", "es") and (not gtext or gdetected not in ("de", "es")):
                    remaining = timeout - (time.perf_counter() - t0)
                    if remaining >= 2.5:
                        try:
                            retry = await groq_cloud.groq_cloud.transcribe(
                                tmp_out, language=lang, timeout=min(smart_to, remaining), cfg=smart_cfg)
                            rtext = _cap_asr_text((retry.get("text") or "").strip())
                            if rtext:
                                gres, gtext = retry, rtext
                                gdetected = str(retry.get("language") or lang).strip().lower() or lang
                                LOG.info("TRANSCRIBE smart ASR language retry requested=%s detected=%s bytes=%d text_len=%d",
                                         lang, gdetected, len(file_bytes), len(gtext))
                        except Exception as rexc:
                            LOG.warning("TRANSCRIBE smart ASR language retry failed requested=%s error=%s",
                                        lang, str(rexc)[:160])
                LOG.info("TRANSCRIBE ok engine=groq model=%s lang=auto requested=%s detected=%s bytes=%d elapsed=%.2fs wall=%.2fs text_len=%d", gres.get("model", ""), lang, gdetected, len(file_bytes), float(gres.get("elapsed") or 0.0), time.perf_counter() - t0, len(gtext))
                return {"text": gtext, "elapsed": gres.get("elapsed"), "language": gdetected or lang, "detected_language": gdetected, "engine": "groq"}
            except asyncio.CancelledError:
                raise
            except Exception as gexc:
                smart_fallback_reason = str(getattr(gexc, "kind", "error") or "error")
                try:
                    groq_cloud.groq_cloud.record_fallback("asr", smart_fallback_reason)
                except Exception:
                    pass
                LOG.warning("TRANSCRIBE smart fallback engine=local reason=%s error=%s", smart_fallback_reason, str(gexc)[:160])
                # Continue with local recognition inside the remaining request budget.
        local_budget = max(3.0, timeout - (time.perf_counter() - t0)) if smart_attempted else timeout
        local_t0 = time.perf_counter()
        try:
            res = await asr_service.transcribe(tmp_out, language=lang, timeout=local_budget)
        except asyncio.TimeoutError as exc:
            raise RuntimeError("ASR timeout") from exc
        raw_text = (res.get("text") or "").strip()
        detected = res.get("language") or ("" if lang == "auto" else lang)
        if lang != "auto" and _asr_text_looks_degenerate(raw_text):
            # A forced German hint on a Spanish/unknown sound can produce a repetition loop. Retry once
            # with auto detection inside the remaining budget instead of feeding gibberish to the LLM.
            remaining = local_budget - (time.perf_counter() - local_t0)
            if remaining < 6.0:
                LOG.warning("TRANSCRIBE retry skipped lang=%s reason=budget remaining=%.1fs", lang, remaining)
            else:
                LOG.warning("TRANSCRIBE retry lang=%s reason=degenerate bytes=%d text_len=%d remaining=%.1fs", lang, len(file_bytes), len(raw_text), remaining)
                try:
                    retry = await asr_service.transcribe(tmp_out, language="auto", timeout=remaining)
                    retry_text = (retry.get("text") or "").strip()
                    if retry_text and not _ASR_REPEAT_RE.search(retry_text):
                        res = retry
                        raw_text = retry_text
                        detected = retry.get("language") or "auto"
                        lang = "auto"
                except Exception as exc:
                    LOG.warning("TRANSCRIBE retry failed lang=%s error=%s", lang, exc)
        capped = len(raw_text) > 1200
        text = _cap_asr_text(raw_text)
        engine_label = "local-fallback" if smart_attempted else "local"
        LOG.info("TRANSCRIBE ok engine=%s lang=%s detected=%s bytes=%d elapsed=%.2fs wall=%.2fs text_len=%d capped=%s fallback=%s", engine_label, lang, detected, len(file_bytes), float(res.get("elapsed") or 0.0), time.perf_counter() - t0, len(text), capped, smart_fallback_reason)
        out = {"text": text, "elapsed": res.get("elapsed"), "language": lang, "detected_language": detected, "engine": engine_label}
        if smart_fallback_reason:
            out["fallback_reason"] = smart_fallback_reason
        return out
    finally:
        for p in (tmp_in, tmp_out):
            with contextlib.suppress(OSError):
                os.unlink(p)


@app.post("/api/transcribe")
async def api_transcribe(auth: dict = Depends(require_device_or_admin), audio: UploadFile = File(...), language: str = Form("auto")):
    t0 = time.perf_counter()
    data = await audio.read()
    try:
        return await _transcribe_upload(data, audio.filename or "audio.wav", language, timeout=20.0)
    except HTTPException as exc:
        LOG.warning("TRANSCRIBE http_error lang=%s bytes=%d wall=%.2fs status=%s detail=%s", language, len(data), time.perf_counter() - t0, exc.status_code, str(exc.detail)[:160])
        raise
    except Exception as exc:
        LOG.warning("TRANSCRIBE failed lang=%s bytes=%d wall=%.2fs error=%s", language, len(data), time.perf_counter() - t0, exc)
        if "timeout" in str(exc).lower():
            raise HTTPException(status_code=504, detail="Spracheingabe hat zu lange gedauert. Bitte versuche es noch einmal.")
        raise HTTPException(status_code=503, detail="Spracherkennung ist gerade nicht verfügbar. Bitte versuche es noch einmal.")


@app.get("/media/{path:path}")
async def get_media(path: str, request: Request, exp: str | None = None, sig: str | None = None):
    rel = path.lstrip("/")
    if not security.verify_media_signature(rel, exp, sig):
        raise HTTPException(status_code=403, detail="Signierter Medienlink ungültig oder abgelaufen")
    base = config.MEDIA_DIR.resolve()
    target = (base / rel).resolve()
    if not str(target).startswith(str(base) + os.sep) or not target.is_file():
        raise HTTPException(status_code=404, detail="Medium nicht gefunden")
    return FileResponse(str(target), media_type="video/mp4" if target.suffix == ".mp4" else "audio/wav")


# ---------------------------------------------------------------------------
# Admin API
# ---------------------------------------------------------------------------
def _services_overview() -> dict:
    wake_st = wake.wake_status()
    profiles_loaded = [pid for pid in wake.PROFILE_IDS if wake.load_speaker_profile(pid) is not None]
    wake_st["speaker_enrolled"] = bool(profiles_loaded)
    wake_st["speaker_profiles"] = profiles_loaded
    enc = video.rig_renderer.encoders()
    return {
        "tts": tts.tts_info(),
        "asr": asr_service.status(),
        "video": {**enc, "last_encoder": video.rig_renderer.last_encoder_used, "available_encoders": [e for e in video.HW_ENCODERS if enc.get(e)]},
        "wake": wake_st,
        "assistant_tools": [name for name, _ in __import__("app.tools", fromlist=["TOOL_REGISTRY"]).TOOL_REGISTRY],
    }


@app.get("/api/admin/overview")
async def admin_overview(request: Request, _: str = Depends(require_admin)):
    pid = _admin_profile(request)
    cfg = config.load_config()
    llm_h = await llm_client.health()
    svc = _services_overview()
    services = {
        "llm": llm_h,
        "groq": groq_cloud.groq_cloud.status(cfg),
        "asr": svc["asr"],
        "tts": svc["tts"],
        "video": svc["video"],
        "wake": svc["wake"],
        "home_assistant": {"enabled": bool(cfg["home_assistant"].get("enabled")), "url_set": bool(cfg["home_assistant"].get("url")), "allow_control": bool(cfg["home_assistant"].get("allow_control")), "token_set": bool(cfg["home_assistant"].get("token")), "allowed_count": len(home_assistant.approved_entities(cfg)), "controllable_count": len(home_assistant.controllable_entities(cfg))},
    }
    vm = psutil.virtual_memory()
    try:
        disk = psutil.disk_usage(str(ROOT))
        disk_free = round(disk.free / (1024 ** 3), 1)
    except Exception:
        disk_free = None
    try:
        load = list(os.getloadavg())
    except Exception:
        load = []
    online = {d["device_id"]: d for d in manager.device_list()}
    devices = []
    for d in db.list_devices(include_revoked=True):
        o = online.get(d["id"])
        devices.append({
            "id": d["id"], "name": d["name"], "platform": d["platform"], "mode": d["mode"], "profile": d.get("profile", "marco"),
            "created_at": d["created_at"], "last_seen": d["last_seen"], "revoked": bool(d["revoked"]),
            "online": bool(o), "state": o["state"] if o else "offline", "session_mode": o["mode"] if o else None,
            "private": bool(o.get("private")) if o else False, "wake_passive": bool(o.get("wake_passive")) if o else False,
            "wake_listening": bool(o.get("wake_listening")) if o else False, "connected_at": o["since"] if o else None,
            "last_diag": (o.get("last_diag") or []) if o else [],
        })
    return {
        "name": cfg["personality"].get("name", "Mateo"),
        "version": __version__,
        "platform": f"{platform.system()} {platform.release()} ({platform.machine()})",
        "uptime_s": round(time.time() - STARTED_AT, 1),
        "data_dir": str(config.DATA_DIR),
        "urls": {"local": config.local_base_url(cfg), "primary": config.primary_base_url(cfg), "lan": config.lan_base_url(cfg)},
        "lan_ips": config.get_lan_ips(),
        "network": _network_payload(),
        "services": services,
        "metrics": {
            "cpu_percent": psutil.cpu_percent(interval=None), "memory_percent": vm.percent,
            "memory_used_gb": round(vm.used / (1024 ** 3), 1), "memory_total_gb": round(vm.total / (1024 ** 3), 1),
            "disk_free_gb": disk_free, "load_avg": load, "process_rss_mb": round(psutil.Process().memory_info().rss / (1024 ** 2), 1),
        },
        "pairing": _pairing_payload(),
        "devices": devices,
        "events": db.recent_events(40),
        "tls": security.tls_info(),
        "profiles": db.list_profiles(),
        "active_profile": pid,
    }


@app.get("/api/admin/config")
async def admin_get_config(_: str = Depends(require_admin)):
    cfg = config.public_config()
    profs = db.list_profiles()
    by_id = {p["id"]: p["name"] for p in profs}
    for p in cfg.get("profiles", []):
        if p.get("id") in by_id:
            p["name"] = by_id[p["id"]]
    return cfg


def _sanitize_incoming_config(incoming: dict, current: dict) -> dict:
    inc = json.loads(json.dumps(incoming or {}))
    # secrets: empty string means "keep existing" unless explicit clear flag
    for sec, key, clear in (("llm", "api_key", "clear_api_key"), ("vision", "api_key", "clear_api_key"), ("home_assistant", "token", "clear_token")):
        part = inc.get(sec)
        if isinstance(part, dict):
            if part.get(clear):
                part[key] = ""
                part.pop(clear, None)
            elif not part.get(key):
                part.pop(key, None)
            else:
                part.pop(clear, None)
    # wake words normalisation
    w = inc.get("wake")
    if isinstance(w, dict):
        if "words" in w:
            words = w.get("words") or []
            if isinstance(words, str):
                words = [x.strip() for x in re.split(r"[,;\n]", words)]
            cleaned, seen = [], set()
            for x in words:
                if isinstance(x, dict):
                    x = x.get("word") or x.get("text") or ""
                x = re.sub(r"\s+", " ", str(x)).strip()[:60]
                if x and x.lower() not in seen:
                    seen.add(x.lower()); cleaned.append(x)
                if len(cleaned) >= 12:
                    break
            w["words"] = cleaned or wake.DEFAULT_WORDS
        if "active_window_s" in w:
            w["active_window_s"] = _safe_int(w["active_window_s"], 25, 8, 120)
        if "speaker_threshold" in w:
            try:
                w["speaker_threshold"] = max(0.4, min(0.98, float(w["speaker_threshold"])))
            except Exception:
                w.pop("speaker_threshold", None)
    if isinstance(inc.get("profiles"), list):
        cleaned = []
        levels = {"A1", "A2", "B1", "B2"}
        for pid in ("marco", "niels"):
            src = next((p for p in inc["profiles"] if isinstance(p, dict) and p.get("id") == pid), {})
            curp = next((p for p in current.get("profiles", []) if p.get("id") == pid), {})
            name = str(src.get("name") or curp.get("name") or pid.capitalize()).strip()[:40] or pid.capitalize()
            lvl = str(src.get("spanish_level") or curp.get("spanish_level") or "A2").upper()
            cleaned.append({"id": pid, "name": name, "spanish_level": lvl if levels.__contains__(lvl) else "A2"})
        inc["profiles"] = cleaned
    if isinstance(inc.get("spanish"), dict) and "level" in inc["spanish"]:
        if str(inc["spanish"]["level"]).upper() not in ("A1", "A2", "B1", "B2"):
            inc["spanish"]["level"] = "A2"
    if isinstance(inc.get("llm"), dict):
        if "provider" in inc["llm"]:
            prov = str(inc["llm"].get("provider") or "").strip().lower()
            inc["llm"]["provider"] = prov if prov in ("lmstudio", "ollama", "openai_compatible", "ionos") else "openai_compatible"
        cur_llm = current.get("llm") if isinstance(current.get("llm"), dict) else {}
        if "external_consent" in inc["llm"]:
            wanted = bool(inc["llm"]["external_consent"])
            target_base = str(inc["llm"].get("base_url") or cur_llm.get("base_url") or "").strip().rstrip("/")
            current_base = str(cur_llm.get("base_url") or "").strip().rstrip("/")
            was_consented = bool(cur_llm.get("external_consent"))
            if not wanted:
                inc["llm"]["external_consent"] = False
                inc["llm"]["external_consent_endpoint"] = ""
            elif was_consented and current_base and target_base != current_base:
                # Endpoint changed while consent was active: never carry consent to a new host silently.
                inc["llm"]["external_consent"] = False
                inc["llm"]["external_consent_endpoint"] = ""
            else:
                inc["llm"]["external_consent"] = True
                inc["llm"]["external_consent_endpoint"] = target_base if target_base else ""
        elif "base_url" in inc["llm"] and cur_llm.get("external_consent"):
            target_base = str(inc["llm"].get("base_url") or "").strip().rstrip("/")
            current_base = str(cur_llm.get("base_url") or "").strip().rstrip("/")
            if target_base != current_base:
                inc["llm"]["external_consent"] = False
                inc["llm"]["external_consent_endpoint"] = ""
        for k, lo, hi in (("temperature", 0.0, 1.5), ("max_tokens", 40, 1200), ("timeout", 10, 300)):
            if k in inc["llm"]:
                try:
                    inc["llm"][k] = max(lo, min(hi, float(inc["llm"][k]) if k != "max_tokens" and k != "timeout" else int(inc["llm"][k])))
                except Exception:
                    inc["llm"].pop(k, None)
    if isinstance(inc.get("smart"), dict):
        s = inc["smart"]
        cur_s = current.get("smart") if isinstance(current.get("smart"), dict) else {}
        # The GroqCloud key is handled out-of-band (data/secrets.json) and never merged into config.json.
        incoming_key = bool(str(s.get("api_key") or "").strip())
        clearing_key = bool(s.get("clear_api_key"))
        s.pop("api_key", None)
        s.pop("clear_api_key", None)
        s.pop("groq_api_key", None)
        s.pop("api_key_set", None)
        s["provider"] = "groq"
        s["base_url"] = groq_cloud.GROQ_BASE_URL
        cur_mode = "smart" if str(cur_s.get("mode", "local")).lower() == "smart" else "local"
        mode = str(s.get("mode", cur_mode)).strip().lower()
        s["mode"] = "smart" if mode == "smart" else "local"
        # Consent is bound to the fixed GroqCloud endpoint; never carried to another host.
        consent = bool(s.get("external_consent", cur_s.get("external_consent", False)))
        s["external_consent"] = consent
        s["external_consent_endpoint"] = groq_cloud.GROQ_BASE_URL if consent else ""
        key_present = bool(groq_cloud.groq_cloud.has_api_key()) and not clearing_key
        if incoming_key and not clearing_key:
            key_present = True
        if s["mode"] == "smart" and not (consent and key_present):
            s["mode"] = "local"
        model = str(s.get("model", cur_s.get("model", groq_cloud.PREFERRED_MODEL)) or groq_cloud.PREFERRED_MODEL).strip()[:120]
        if not re.match(r"^[A-Za-z0-9][A-Za-z0-9._:/-]{1,119}$", model):
            model = groq_cloud.PREFERRED_MODEL
        s["model"] = model
        asr_model = str(s.get("asr_model", cur_s.get("asr_model", groq_cloud.ASR_MODEL)) or groq_cloud.ASR_MODEL).strip()[:120]
        if not re.match(r"^[A-Za-z0-9][A-Za-z0-9._:/-]{1,119}$", asr_model):
            asr_model = groq_cloud.ASR_MODEL
        s["asr_model"] = asr_model
        try:
            s["temperature"] = max(0.0, min(1.5, float(s.get("temperature", cur_s.get("temperature", 0.65)))))
        except Exception:
            s.pop("temperature", None)
        try:
            s["top_p"] = max(0.1, min(1.0, float(s.get("top_p", cur_s.get("top_p", 0.9)))))
        except Exception:
            s.pop("top_p", None)
        try:
            s["max_tokens"] = max(40, min(1200, int(s.get("max_tokens", cur_s.get("max_tokens", 220)))))
        except Exception:
            s.pop("max_tokens", None)
        try:
            s["timeout"] = max(4.0, min(60.0, float(s.get("timeout", cur_s.get("timeout", 18.0)))))
        except Exception:
            s.pop("timeout", None)
        try:
            s["asr_timeout"] = max(4.0, min(45.0, float(s.get("asr_timeout", cur_s.get("asr_timeout", 12.0)))))
        except Exception:
            s.pop("asr_timeout", None)
        try:
            s["tts_tempo"] = max(0.85, min(1.75, float(s.get("tts_tempo", cur_s.get("tts_tempo", 1.0)))))
        except Exception:
            s.pop("tts_tempo", None)
        effort = str(s.get("reasoning_effort", cur_s.get("reasoning_effort", "low")) or "low").lower()
        s["reasoning_effort"] = effort if effort in ("low", "medium", "high") else "low"
    return inc


@app.put("/api/admin/config")
async def admin_put_config(request: Request, payload: dict, _: str = Depends(require_admin)):
    current = config.load_config()
    # GroqCloud key is accepted only here and stored directly in data/secrets.json (never in config.json/logs).
    raw_smart = payload.get("smart") if isinstance(payload, dict) and isinstance(payload.get("smart"), dict) else None
    if raw_smart is not None:
        try:
            if raw_smart.get("clear_api_key"):
                groq_cloud.groq_cloud.clear_api_key()
            elif raw_smart.get("api_key") and str(raw_smart.get("api_key")).strip():
                groq_cloud.groq_cloud.set_api_key(str(raw_smart.get("api_key")))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    inc = _sanitize_incoming_config(payload, current)
    try:
        _ha_valid = homeassistant.validate_config_section(inc.get("home_assistant", current.get("home_assistant")),
                                                            (inc.get("living") or {}).get("home_assistant",
                                                             (current.get("living") or {}).get("home_assistant")))
        if isinstance(inc.get("home_assistant"), dict):
            inc["home_assistant"] = _ha_valid["home_assistant"]
        if isinstance((inc.get("living") or {}).get("home_assistant"), dict):
            inc["living"]["home_assistant"] = _ha_valid["living_home_assistant"]
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    cfg = _deep_merge(current, inc)
    if isinstance(cfg.get("smart"), dict):
        for secret_key in ("api_key", "groq_api_key", "clear_api_key", "api_key_set"):
            cfg["smart"].pop(secret_key, None)
    cfg = config.save_config(cfg)
    if raw_smart is not None:
        groq_cloud.groq_cloud.clear_cooldown()
    # profile display names are persisted in DB
    for p in cfg.get("profiles", []):
        if p.get("id") in ("marco", "niels") and p.get("name"):
            db.rename_profile(p["id"], p["name"])
    # persist current emotion if set
    changed = sorted((inc or {}).keys())
    db.log_event("config_updated", {"sections": changed})
    await manager.broadcast_admins({"type": "config_updated", "sections": changed})
    if "llm" in (inc or {}):
        llm_client.invalidate_health_cache()
        llm_client.kick_ensure()
        try:
            new_cfg = config.load_config()
            lc = new_cfg.get("llm") or {}
            if lc.get("provider") in ("lmstudio", "ollama") and llm_client._is_local(str(lc.get("base_url") or "")):
                # Switching back from an external provider should prime the local prompt cache in the background.
                try:
                    esettings = emotions.get_settings(profile="marco", cfg=new_cfg)
                except Exception:
                    esettings = None
                llm_client.kick_warmup_cache(build_static_system_prompt(new_cfg, emotion_settings=esettings))
        except Exception:
            pass
    if "wake" in (inc or {}):
        await asyncio.to_thread(wake.wake_models.load)
    out = config.public_config()
    profs = db.list_profiles()
    by_id = {p["id"]: p["name"] for p in profs}
    for p in out.get("profiles", []):
        if p.get("id") in by_id:
            p["name"] = by_id[p["id"]]
    return out


@app.post("/api/admin/llm/test")
async def admin_llm_test(_: str = Depends(require_admin)):
    t0 = time.perf_counter()
    try:
        models = await llm_client.list_models()
        reply = await llm_client.complete_chat([{"role": "user", "content": "Antworte nur mit dem Wort: Bereit."}], temperature=0.0, max_tokens=12, timeout=30)
        llm_client.invalidate_health_cache()
        return {"ok": True, "latency_ms": round((time.perf_counter() - t0) * 1000), "reply": reply.strip()[:200], "models": models}
    except Exception as exc:
        llm_client.invalidate_health_cache()
        return {"ok": False, "latency_ms": round((time.perf_counter() - t0) * 1000), "error": str(exc)[:400]}


@app.post("/api/admin/llm/load")
async def admin_llm_load(_: str = Depends(require_admin)):
    await llm_client.ensure_ready()
    return {"ok": True, "ensure": llm_client.ensure_state()}


@app.get("/api/admin/llm/models")
async def admin_llm_models(base_url: str | None = None, _: str = Depends(require_admin)):
    try:
        models = await llm_client.list_models(base_url=base_url)
        return {"ok": True, "models": models}
    except Exception as exc:
        return {"ok": False, "models": [], "error": str(exc)[:300]}


@app.get("/api/admin/groq/status")
async def admin_groq_status(_: str = Depends(require_admin)):
    try:
        st = groq_cloud.groq_cloud.status(include_models=True)
        return {"ok": True, **st}
    except Exception as exc:
        return {"ok": False, "error": str(exc)[:300]}


@app.post("/api/admin/groq/models")
async def admin_groq_models(_: str = Depends(require_admin)):
    try:
        res = await groq_cloud.groq_cloud.list_models(force=True)
        return {"ok": True, **res, "status": groq_cloud.groq_cloud.status(include_models=True)}
    except Exception as exc:
        msg = str(exc)
        if isinstance(exc, groq_cloud.GroqError):
            msg = str(exc)
        return {"ok": False, "error": msg[:400], "status": groq_cloud.groq_cloud.status(include_models=True)}


@app.post("/api/admin/groq/test")
async def admin_groq_test(_: str = Depends(require_admin)):
    try:
        res = await groq_cloud.groq_cloud.test_connection()
        return {"ok": True, **res, "status": groq_cloud.groq_cloud.status(include_models=True)}
    except Exception as exc:
        return {"ok": False, "error": str(exc)[:400], "status": groq_cloud.groq_cloud.status(include_models=True)}


@app.post("/api/admin/groq/reset-usage")
async def admin_groq_reset_usage(_: str = Depends(require_admin)):
    groq_cloud.groq_cloud.reset_usage()
    return {"ok": True, "status": groq_cloud.groq_cloud.status(include_models=True)}


@app.post("/api/admin/voice/test")
async def admin_voice_test(payload: dict, _: str = Depends(require_admin)):
    text = str(payload.get("text") or "Hola, ich bin Mateo. Schön, dass du da bist.")[:400]
    voice = str(payload.get("voice") or "de")
    out = config.MEDIA_DIR / f"test_{uuid.uuid4().hex[:10]}.wav"
    try:
        syn = await tts.synthesize(text, out, force_spanish=(voice == "es"), engine=("es" if voice == "es" else None))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Sprachsynthese fehlgeschlagen: {exc}")
    rel = out.relative_to(config.MEDIA_DIR).as_posix()
    signed = security.sign_media(rel, ttl=900)
    return {"ok": True, "url": signed["url"], "text": syn["text"], "duration": syn["duration"], "timeline": syn["timeline"], "tts_ms": syn["tts_ms"], "spans": syn["spans"], "rate": syn["rate"], "pitch": syn["pitch"]}


@app.post("/api/admin/asr/test")
async def admin_asr_test(audio: UploadFile = File(...), _: str = Depends(require_admin)):
    data = await audio.read()
    return await _transcribe_upload(data, audio.filename or "audio.wav", "auto")


@app.post("/api/admin/network/refresh")
async def admin_network_refresh(_: str = Depends(require_admin)):
    await asyncio.to_thread(config.ensure_tailscale_serve)
    return {"ok": True, "network": _network_payload()}


@app.post("/api/admin/pairing/new")
async def admin_pairing_new(_: str = Depends(require_admin)):
    await asyncio.to_thread(config.ensure_tailscale_serve)
    security.create_pairing_code()
    db.log_event("pairing_created", {})
    return {"ok": True, "pairing": _pairing_payload(), "network": _network_payload()}


@app.delete("/api/admin/pairing")
async def admin_pairing_delete(_: str = Depends(require_admin)):
    security.revoke_pairing()
    return {"ok": True}


@app.patch("/api/admin/devices/{did}")
async def admin_device_patch(did: str, payload: dict, _: str = Depends(require_admin)):
    dev = db.get_device(did)
    if not dev:
        raise HTTPException(status_code=404, detail="Gerät nicht gefunden")
    if payload.get("name"):
        db.set_device_name(did, str(payload["name"]))
    if payload.get("mode") in ("auto", "client", "server"):
        db.set_device_mode(did, payload["mode"])
    if payload.get("profile") in ("marco", "niels"):
        db.set_device_profile(did, payload["profile"])
    await manager.broadcast_admins({"type": "device_updated", "device_id": did})
    return {"ok": True, "device": db.get_device(did)}


@app.post("/api/admin/devices/{did}/revoke")
async def admin_device_revoke(did: str, _: str = Depends(require_admin)):
    ok = db.revoke_device(did)
    for ws, conn in list(manager.connections.items()):
        if conn.role == "device" and conn.device_id == did:
            with contextlib.suppress(Exception):
                await ws.close(code=4401)
    db.log_event("device_revoked", {"device_id": did})
    return {"ok": ok}


@app.delete("/api/admin/devices/{did}")
async def admin_device_delete(did: str, _: str = Depends(require_admin)):
    for ws, conn in list(manager.connections.items()):
        if conn.role == "device" and conn.device_id == did:
            with contextlib.suppress(Exception):
                await ws.close(code=4401)
    ok = db.delete_device(did)
    return {"ok": ok}


# --- memories
@app.get("/api/admin/memories")
async def admin_memories(request: Request, q: str = "", _: str = Depends(require_admin)):
    pid = _admin_profile(request)
    mems = db.list_memories(q, limit=1000, profile=pid)
    return {"memories": mems, "total": len(mems), "profile": pid,
            "overview": memory_mod.memory_overview(profile=pid)}


@app.post("/api/admin/memories")
async def admin_memory_add(request: Request, payload: dict, _: str = Depends(require_admin)):
    _admin_profile(request)
    content = str(payload.get("content") or "").strip()
    if len(content) < 2:
        raise HTTPException(status_code=400, detail="Inhalt fehlt")
    m = db.add_memory(content, str(payload.get("category") or "fakt"), int(payload.get("importance") or 3), bool(payload.get("pinned")), "admin",
                      memory_type=str(payload.get("memory_type") or "fact"), actor=str(payload.get("actor") or ""),
                      confidence=float(payload.get("confidence", 1.0) if payload.get("confidence") is not None else 1.0),
                      source_ref=str(payload.get("source_ref") or ""))
    db.log_event("memory_added_admin", {"id": m["id"] if m else None, "profile": db.get_active_profile()})
    return {"memory": m}


@app.put("/api/admin/memories/{mid}")
async def admin_memory_update(request: Request, mid: int, payload: dict, _: str = Depends(require_admin)):
    _admin_profile(request)
    m = db.update_memory(mid, payload)
    if not m:
        raise HTTPException(status_code=404, detail="Erinnerung nicht gefunden")
    return {"memory": m}


@app.delete("/api/admin/memories/{mid}")
async def admin_memory_delete(request: Request, mid: int, _: str = Depends(require_admin)):
    _admin_profile(request)
    if not db.delete_memory(mid):
        raise HTTPException(status_code=404, detail="Erinnerung nicht gefunden")
    return {"ok": True}


@app.delete("/api/admin/memories")
async def admin_memories_clear(request: Request, _: str = Depends(require_admin)):
    _admin_profile(request)
    n = db.clear_memories()
    db.log_event("memories_cleared", {"count": n, "profile": db.get_active_profile()})
    return {"ok": True, "deleted": n}


@app.get("/api/admin/memories/export")
async def admin_memories_export(request: Request, _: str = Depends(require_admin)):
    _admin_profile(request)
    data = db.export_memories()
    return Response(content=json.dumps(data, ensure_ascii=False, indent=2), media_type="application/json", headers={"Content-Disposition": f'attachment; filename="mateo-gedaechtnis-{data["profile"]}.json"'})


@app.post("/api/admin/memories/import")
async def admin_memories_import(request: Request, payload: dict, _: str = Depends(require_admin)):
    pid = _admin_profile(request)
    items = payload.get("items") if isinstance(payload, dict) else payload
    if not isinstance(items, list):
        raise HTTPException(status_code=400, detail="items muss eine Liste sein")
    n = db.import_memories(items, replace=bool(payload.get("replace")), profile=pid)
    return {"ok": True, "imported": n}


# --- v72 client-accessible memories (inspect, edit, delete) -----------------
@app.get("/api/client/memories")
async def api_client_memories(q: str = "", limit: int = 300, auth: dict = Depends(require_device_or_admin)):
    pid = db.get_active_profile()
    mems = db.list_memories(q, limit=max(1, min(1000, int(limit or 300))), profile=pid)
    return {"ok": True, "profile": pid, "memories": mems, "total": len(mems),
            "overview": memory_mod.memory_overview(profile=pid),
            "layers": {"short_term": "Gesprächskontext der letzten Nachrichten", "long_term": "dauerhafte Erinnerungen",
                       "personal": "persönliche Avatar-Erinnerungen", "shared": "gemeinsame Erlebnisse",
                       "recurring": "wiederkehrende Gewohnheiten", "preferences": "erlernte Vorlieben"}}


@app.post("/api/client/memories")
async def api_client_memories_update(payload: dict, auth: dict = Depends(require_device_or_admin)):
    if not isinstance(payload, dict):
        raise HTTPException(status_code=422, detail="Ungültige Erinnerungsanfrage")
    pid = db.get_active_profile()
    action = str(payload.get("action") or "").strip().lower()
    mid = payload.get("id")
    if action in ("update", "delete") and mid is not None:
        try:
            mid = int(mid)
        except Exception:
            raise HTTPException(status_code=422, detail="Ungültige Erinnerungs-ID") from None
        existing = db.get_memory(mid)
        if not existing or (existing.get("profile") not in (pid, db._avatar_scope())):
            raise HTTPException(status_code=404, detail="Erinnerung nicht gefunden")
        if action == "delete":
            if not db.delete_memory(mid):
                raise HTTPException(status_code=404, detail="Erinnerung nicht gefunden")
            db.log_event("memory_deleted_client", {"id": mid, "by": auth.get("role", "device")})
            return {"ok": True, "deleted": mid}
        m = db.update_memory(mid, payload)
        if not m:
            raise HTTPException(status_code=404, detail="Erinnerung nicht gefunden")
        db.log_event("memory_updated_client", {"id": mid, "by": auth.get("role", "device")})
        return {"ok": True, "memory": m}
    content = str(payload.get("content") or "").strip()
    if len(content) < 2:
        raise HTTPException(status_code=400, detail="Inhalt fehlt")
    m = db.add_memory(content, str(payload.get("category") or "fakt"), int(payload.get("importance") or 3),
                      bool(payload.get("pinned")), "client", memory_type=str(payload.get("memory_type") or "fact"),
                      actor=str(payload.get("actor") or ""), profile=db._avatar_scope())
    db.log_event("memory_added_client", {"id": m["id"] if m else None, "by": auth.get("role", "device")})
    return {"ok": True, "memory": m}


# --- conversations
@app.get("/api/admin/conversations")
async def admin_conversations(request: Request, _: str = Depends(require_admin)):
    pid = _admin_profile(request)
    items = db.list_conversations(include_archived=True, limit=80, profile=pid)
    active = db.active_conversation()["id"]
    for it in items:
        it["active"] = it["id"] == active
    return {"conversations": items, "profile": pid}


@app.get("/api/admin/conversations/{cid}/messages")
async def admin_conversation_messages(cid: str, request: Request, _: str = Depends(require_admin)):
    _admin_profile(request)
    return {"messages": db.get_messages(cid, limit=500, ascending=True)}


@app.post("/api/admin/conversations/new")
async def admin_conversation_new(request: Request, payload: dict | None = None, _: str = Depends(require_admin)):
    pid = _admin_profile(request)
    title = str((payload or {}).get("title") or "Gespräch")
    conv = db.new_conversation(title=title, profile=pid)
    return {"conversation": conv}


@app.delete("/api/admin/conversations/{cid}")
async def admin_conversation_delete(cid: str, request: Request, _: str = Depends(require_admin)):
    _admin_profile(request)
    db.delete_conversation(cid)
    db.active_conversation()
    return {"ok": True}


# --- Spanish coach
# --- emotions (per profile: auto / preferred / manual, affection intensity)
def _profile_current_emotion(pid: str, settings: dict, cfg: dict) -> str:
    """Return the live emotion of an active device session for the profile, else the policy's initial emotion."""
    try:
        for conn in list(manager.connections.values()):
            if conn.role != "device" or (conn.profile or "marco") != pid:
                continue
            sess = getattr(conn, "session", None)
            if sess is not None and getattr(sess, "current_emotion", None):
                return str(sess.current_emotion)
    except Exception:
        pass
    return emotions.initial_emotion(settings, cfg)


@app.get("/api/admin/emotions")
async def admin_emotions_get(request: Request, _: str = Depends(require_admin)):
    pid = _admin_profile(request)
    cfg = config.load_config()
    settings = emotions.get_settings(profile=pid, cfg=cfg)
    return {
        "profile": pid,
        "settings": settings,
        "current_emotion": _profile_current_emotion(pid, settings, cfg),
        "modes": [{"id": k, "label": v} for k, v in emotions.MODE_LABELS.items()],
        "emotions": [
            {"id": eid, "label": e.get("label", eid), "emoji": e.get("emoji", ""),
             "desc": e.get("desc", ""), "hint": e.get("hint", "")}
            for eid, e in emotions.EMOTIONS.items()
        ],
    }


@app.put("/api/admin/emotions")
async def admin_emotions_put(request: Request, payload: dict, _: str = Depends(require_admin)):
    pid = _admin_profile(request)
    cfg = config.load_config()
    settings = emotions.update_settings(pid, payload or {}, cfg=cfg)
    db.log_event("emotion_settings_updated", {"profile": pid, "enabled": settings.get("enabled"), "mode": settings.get("mode"),
                                              "preferred": settings.get("preferred"), "manual": settings.get("manual"),
                                              "affection": settings.get("affection")})
    await manager.apply_emotion_settings(pid, settings)
    current = _profile_current_emotion(pid, settings, cfg)
    await manager.broadcast_admins({"type": "emotion_settings_updated", "profile": pid, "settings": settings,
                                    "current_emotion": current})
    # Refresh the local prompt-cache prefix in the background for the new per-profile prompt.
    try:
        lc = cfg.get("llm") or {}
        if lc.get("provider") in ("lmstudio", "ollama") and llm_client._is_local(str(lc.get("base_url") or "")):
            prev = db.get_active_profile()
            db.set_active_profile(pid)
            try:
                llm_client.kick_warmup_cache(build_static_system_prompt(cfg, emotion_settings=settings))
            finally:
                db.set_active_profile(prev)
    except Exception:
        pass
    return {"ok": True, "profile": pid, "settings": settings, "current_emotion": current}


@app.get("/api/admin/spanish")
async def admin_spanish(request: Request, _: str = Depends(require_admin)):
    pid = _admin_profile(request)
    cfg = config.load_config()
    return {"settings": cfg.get("spanish", {}), "profile": pid, "stats": spanish.stats()}


@app.post("/api/admin/spanish/items")
async def admin_spanish_add(request: Request, payload: dict, _: str = Depends(require_admin)):
    _admin_profile(request)
    es = str(payload.get("spanish") or "").strip(); de = str(payload.get("german") or "").strip()
    if not es or not de:
        raise HTTPException(status_code=400, detail="spanish und german sind erforderlich")
    item = db.add_vocab(es, de, str(payload.get("example_es") or ""), str(payload.get("example_de") or ""), str(payload.get("topic") or "alltag"), str(payload.get("level") or "A1"), str(payload.get("notes") or ""), "manual")
    if not item:
        raise HTTPException(status_code=409, detail="Diese Vokabel existiert im Profil bereits")
    return {"item": item}


@app.put("/api/admin/spanish/items/{vid}")
async def admin_spanish_update(request: Request, vid: int, payload: dict, _: str = Depends(require_admin)):
    _admin_profile(request)
    item = db.update_vocab(vid, payload)
    if not item:
        raise HTTPException(status_code=404, detail="Vokabel nicht gefunden")
    return {"item": item}


@app.delete("/api/admin/spanish/items/{vid}")
async def admin_spanish_delete(request: Request, vid: int, _: str = Depends(require_admin)):
    _admin_profile(request)
    if not db.delete_vocab(vid):
        raise HTTPException(status_code=404, detail="Vokabel nicht gefunden")
    return {"ok": True}


@app.post("/api/admin/spanish/items/{vid}/review")
async def admin_spanish_review(request: Request, vid: int, payload: dict, _: str = Depends(require_admin)):
    _admin_profile(request)
    item = spanish.review_item(vid, bool(payload.get("correct")))
    if not item:
        raise HTTPException(status_code=404, detail="Vokabel nicht gefunden")
    return {"item": item}


@app.post("/api/admin/spanish/reset")
async def admin_spanish_reset(request: Request, _: str = Depends(require_admin)):
    _admin_profile(request)
    db.reset_vocab_progress()
    return {"ok": True}


# --- Home Assistant
@app.post("/api/admin/ha/test")
async def admin_ha_test(payload: dict | None = None, _: str = Depends(require_admin)):
    payload = payload or {}
    cur = config.load_config().get("home_assistant", {})
    url = payload.get("url") if payload.get("url") else (cur.get("url") if cur.get("url_set", True) else None)
    token = payload.get("token") if payload.get("token") else cur.get("token")
    res = await home_assistant.test(url=url, token=token)
    if res.get("ok") and payload.get("url") and payload.get("token"):
        # do not auto-enable; merely report
        pass
    return res


@app.get("/api/admin/ha/entities")
async def admin_ha_entities(_: str = Depends(require_admin)):
    cfg = config.load_config()
    if not (cfg.get("home_assistant") or {}).get("enabled"):
        return {"entities": [], "error": "Home Assistant ist nicht aktiviert oder nicht erreichbar."}
    try:
        out = await home_assistant.entities_for_setup()
    except Exception:
        out = []
    if not out:
        return {"entities": [], "error": "Home Assistant ist nicht aktiviert oder nicht erreichbar."}
    return {"entities": out, "approved_count": len(home_assistant.approved_entities(cfg)),
            "controllable_count": len(home_assistant.controllable_entities(cfg))}


@app.get("/api/admin/events")
async def admin_events(limit: int = 100, _: str = Depends(require_admin)):
    return {"events": db.recent_events(_safe_int(limit, 100, 1, 500))}


# --- Wake word speaker profile (optional)
@app.post("/api/admin/wake/enroll")
async def admin_wake_enroll(audio: UploadFile = File(...), profile: str = Form("marco"), _: str = Depends(require_admin)):
    pid = str(profile or "marco").strip().lower()
    if pid not in ("marco", "niels"):
        raise HTTPException(status_code=422, detail="Profil muss marco oder niels sein")
    data = await audio.read()
    if len(data) > 20_000_000:
        raise HTTPException(status_code=413, detail="Audiodatei zu groß")
    suffix = Path(audio.filename or "voice.wav").suffix.lower() or ".wav"
    fd, tmp = tempfile.mkstemp(suffix=suffix, dir=str(config.TMP_DIR)); os.close(fd)
    try:
        Path(tmp).write_bytes(data)
        x, sr = sf.read(tmp, dtype="float32", always_2d=True)
        res = wake.save_speaker_profile(x[:, 0], sr, profile=pid)
        db.log_event("wake_speaker_enrolled", {"profile": pid})
        return res
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Stimmprofil konnte nicht erstellt werden: {exc}")
    finally:
        with contextlib.suppress(OSError):
            os.unlink(tmp)


@app.delete("/api/admin/wake/enroll")
async def admin_wake_enroll_delete(profile: str | None = None, _: str = Depends(require_admin)):
    wake.delete_speaker_profile(profile)
    return {"ok": True}


# ---------------------------------------------------------------------------
# WebSocket
# ---------------------------------------------------------------------------
async def _ws_auth(ws: WebSocket, first: dict) -> Connection | None:
    role = str(first.get("role") or "device")
    token = str(first.get("token") or "")
    hello = first.get("hello") or {}
    private_client = security.is_private_client_host(ws.client.host if getattr(ws, "client", None) else None)
    if role == "admin":
        if not (private_client or security.verify_admin_token(token)):
            return None
        return Connection(ws, "admin", name="Admin")
    if role == "admin_test":
        if not (private_client or security.verify_admin_token(token)):
            return None
        mode = hello.get("mode") if hello.get("mode") in ("auto", "client", "server") else "client"
        profile = "niels" if str(hello.get("profile") or first.get("profile") or "").lower() == "niels" else "marco"
        return Connection(ws, "admin_test", name="Admin-Test", platform="admin", mode=mode, caps=hello.get("caps") or {"prefer_server": False}, profile=profile)
    if role == "device":
        dev = db.get_device_by_token_hash(security.sha256_hex(token)) if token else None
        if not dev:
            ctok = None
            try:
                ctok = ws.cookies.get(DEVICE_COOKIE)
            except Exception:
                ctok = None
            if ctok:
                # Cookie-authenticated browser WebSockets must be same-origin (CSWSH protection). Some reverse
                # proxies (Tailscale Serve) forward a rewritten Host header, so also accept origins whose hostname is
                # this node's configured Tailscale/MagicDNS or LAN identity on the configured port.
                origin = (ws.headers.get("origin") or "").strip()
                host = (ws.headers.get("host") or "").strip().lower()
                origin_ok = not origin
                if origin and host:
                    try:
                        o = urlsplit(origin)
                        if o.netloc.lower() == host:
                            origin_ok = True
                        else:
                            snap = config.system_info_cached() or {}
                            ts_info = snap.get("tailscale") or {}
                            cfg_now = config.load_config()
                            srv_port = int((cfg_now.get("server") or {}).get("port", 8443))
                            allowed = {"localhost", "127.0.0.1", host.split(":", 1)[0]}
                            if ts_info.get("dns_name"):
                                allowed.add(str(ts_info["dns_name"]).lower())
                            for ip in list(snap.get("lan_ips") or []) + list(ts_info.get("ips") or []):
                                allowed.add(str(ip).lower())
                            public_base = str((cfg_now.get("server") or {}).get("public_base") or "")
                            if public_base:
                                try:
                                    allowed.add(urlsplit(public_base).hostname or "")
                                except Exception:
                                    pass
                            hostname = (o.hostname or "").lower()
                            oport = o.port or (443 if o.scheme == "https" else 80)
                            origin_ok = bool(o.scheme in ("http", "https") and hostname in allowed and oport == srv_port)
                    except Exception:
                        origin_ok = False
                if origin_ok:
                    dev = db.get_device_by_token_hash(security.sha256_hex(ctok))
        if not dev:
            if private_client:
                mode_pref = str(hello.get("mode") or "auto")
                profile = str(hello.get("profile") or first.get("profile") or "marco").lower()
                return Connection(
                    ws, "device", device_id="local-owner",
                    name=str(hello.get("name") or "Eigentümer")[:80] or "Eigentümer",
                    platform=str(hello.get("platform") or "Privates Netzwerk"),
                    mode=mode_pref if mode_pref in ("auto", "client", "server") else "auto",
                    caps=hello.get("caps") or {}, profile="niels" if profile == "niels" else "marco")
            return None
        db.touch_device(dev["id"])
        name = str(hello.get("name") or dev["name"])[:80] or dev["name"]
        mode_pref = str(hello.get("mode") or dev.get("mode") or "auto")
        profile = str(hello.get("profile") or dev.get("profile") or "marco").lower()
        return Connection(ws, "device", device_id=dev["id"], name=name, platform=str(hello.get("platform") or dev["platform"] or ""), mode=mode_pref if mode_pref in ("auto", "client", "server") else "auto", caps=hello.get("caps") or {}, profile="niels" if profile == "niels" else "marco")
    return None


async def _ws_send(ws: WebSocket, payload: dict) -> bool:
    try:
        await ws.send_text(json.dumps(payload, ensure_ascii=False))
        return True
    except Exception:
        return False


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    if not security.is_private_client_host(ws.client.host if getattr(ws, "client", None) else None):
        await _ws_send(ws, {"type": "auth_error", "message": "Nur im privaten Netzwerk erreichbar"})
        await ws.close(code=4403)
        return
    conn: Connection | None = None
    try:
        try:
            raw = await asyncio.wait_for(ws.receive_text(), timeout=12)
            first = json.loads(raw)
        except Exception:
            await _ws_send(ws, {"type": "auth_error", "message": "Verbindung fehlgeschlagen"})
            await ws.close(code=4401)
            return
        if first.get("type") != "auth":
            await _ws_send(ws, {"type": "auth_error", "message": "Erste Nachricht muss auth sein"})
            await ws.close(code=4401)
            return
        conn = await _ws_auth(ws, first)
        if conn is None:
            await _ws_send(ws, {"type": "auth_error", "message": "Zugriff verweigert"})
            await ws.close(code=4403)
            return
        try:
            conn.client_id = str(first.get("clientId") or (first.get("hello") or {}).get("clientId") or "")[:80]
        except Exception:
            conn.client_id = ""
        await manager.register(conn)
        if conn.role == "admin":
            await _ws_send(ws, {"type": "admin_ready", "devices": manager.device_list()})
        else:
            conn.session = Session(conn)
            db.set_active_profile(conn.profile)
            await _ws_send(ws, await conn.session.ready_payload())
            try:
                await conn.session.maybe_living()
            except Exception as exc:
                LOG.debug("living ready tick: %s", exc)
            try:
                await conn.session.maybe_social_life()
            except Exception as exc:
                LOG.debug("social ready tick: %s", exc)
            try:
                await conn.session.maybe_duo_chat()
            except Exception as exc:
                LOG.debug("duo ready tick: %s", exc)
            if conn.role == "device":
                db.log_event("device_connected", {"device_id": conn.device_id, "name": conn.name, "platform": conn.platform, "mode": conn.effective_mode(), "profile": conn.profile})
                await manager.broadcast_admins({"type": "device_connected", **{k: v for k, v in manager.device_list()[-1].items()}} if False else {"type": "device_connected", "device_id": conn.device_id, "name": conn.name, "platform": conn.platform, "mode": conn.effective_mode(), "profile": conn.profile})
        while True:
            raw = await ws.receive_text()
            try:
                msg = json.loads(raw)
            except Exception:
                continue
            mtype = msg.get("type")
            if mtype == "ping":
                await _ws_send(ws, {"type": "pong", "ts": msg.get("ts"), "server_ts": time.time()})
                continue
            if conn.role == "admin":
                continue
            session = conn.session
            if not session:
                continue
            db.set_active_profile(conn.profile)
            if mtype == "user_text":
                text = str(msg.get("text") or "")
                if len(text) > 2400:
                    text = text[:2400]
                source = str(msg.get("source") or "text")
                image = msg.get("image") if isinstance(msg.get("image"), str) and len(msg.get("image")) < 8_000_000 else None
                persp = str(msg.get("persp") or "").lower()
                if persp in ("face", "upper", "seated", "standing", "leaning", "side", "shirtless", "relaxed", "boxers", "swim", "sleep", "artistic"):
                    conn.perspective = persp
                await session.on_user_text(text, source, image)
            elif mtype == "view":
                persp = str(msg.get("persp") or "").lower()
                if persp in ("face", "upper", "seated", "standing", "leaning", "side", "shirtless", "relaxed", "boxers", "swim", "sleep", "artistic"):
                    conn.perspective = persp
            elif mtype == "interrupt":
                await session.interrupt("user")
            elif mtype == "playback_done":
                await session.on_playback_done(msg.get("turn_id"))
            elif mtype == "set_mode":
                await session.set_mode(str(msg.get("mode") or "auto"))
            elif mtype == "set_profile":
                await session.set_profile(str(msg.get("profile") or "marco"))
            elif mtype == "set_private":
                await session.set_private(bool(msg.get("enabled")))
            elif mtype == "wake_audio":
                pcm = msg.get("pcm")
                if isinstance(pcm, str):
                    await session.on_wake_audio(pcm)
            elif mtype == "wake_state":
                await session.on_wake_state(msg.get("passive"), msg.get("listening"), msg.get("reason"), msg)
            elif mtype == "client_diag":
                await session.on_client_diag(str(msg.get("event") or ""), msg.get("data") if isinstance(msg.get("data"), dict) else {})
            elif mtype == "client_context":
                await session.set_client_context(msg)
            elif mtype == "set_language":
                lang = str(msg.get("language") or "de").strip().lower()
                code = "es" if (lang.startswith("es") or lang.startswith("span")) else "de"
                try:
                    session.response_lang = code
                except Exception:
                    pass
                try:
                    cfg_l = config.load_config()
                    cfg_l.setdefault("personality", {})["language"] = "Español" if code == "es" else "Deutsch"
                    config.save_config(cfg_l)
                except Exception:
                    pass
            elif mtype == "cylinder_greeting":
                await session.on_cylinder_greeting()
            elif mtype == "cylinder_spontaneous":
                await session.on_cylinder_spontaneous()
            elif mtype == "set_living":
                await session.set_living(msg)
            elif mtype == "living_manual":
                await session.on_living_manual(msg)
            elif mtype == "living_interaction":
                await session.on_living_interaction(msg)
            elif mtype == "simulate_wake" and conn.role == "admin_test":
                await session._trigger_wake(str(msg.get("word") or "Mateo"), heard="(simuliert)", simulated=True)
            elif mtype == "spanish_practice":
                persp = str(msg.get("persp") or "").lower()
                if persp in ("face", "upper", "seated", "standing", "leaning", "side", "shirtless", "relaxed", "boxers", "swim", "sleep", "artistic"):
                    conn.perspective = persp
                await session.on_user_text("Lass uns eine kurze Spanisch-Übung machen. Frag mich eine spanische Wendung ab.", "text")
            elif mtype == "new_conversation":
                if not session.private_mode:
                    session._use_profile()
                    conv = db.new_conversation("Gespräch", profile=db._avatar_scope())
                    await _ws_send(ws, {"type": "conversation", "conversation": conv})
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        LOG.warning("websocket error device=%s: %s", conn.device_id if conn else "?", exc)
    finally:
        if conn is not None:
            session = conn.session
            if session and session.task and not session.task.done():
                session.task.cancel()
                with contextlib.suppress(Exception):
                    await asyncio.wait_for(session.task, timeout=1.5)
            await manager.unregister(ws)
            if conn.role == "device":
                db.log_event("device_disconnected", {"device_id": conn.device_id, "name": conn.name})


# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------
def run() -> None:
    config.ensure_bootstrapped()
    db.init_db()
    info = security.ensure_tls()
    cfg = config.load_config()
    host = cfg["server"].get("host") or "0.0.0.0"
    port = int(cfg["server"].get("port") or config.DEFAULT_PORT)
    LOG.info("HTTPS server on https://%s:%s (LAN: %s)", host, port, config.get_lan_ips())
    uvicorn.run(
        "app.main:app", host=host, port=port, log_level="info", access_log=False,
        ssl_certfile=info["server_cert"], ssl_keyfile=info["server_key"],
        proxy_headers=False, server_header=False, timeout_keep_alive=20, ws_ping_interval=30, ws_ping_timeout=90,
    )


if __name__ == "__main__":
    run()

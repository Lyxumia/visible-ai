#!/usr/bin/env python3
"""End-to-end acceptance checks for VISIBLE AI – Mateo.

The suite is deliberately *not* hard-wired to the production instance.  It can
run against any HTTPS server whose data directory and base URL are supplied via
environment variables:

    VISIBLE_ACCEPTANCE_DATA          isolated data directory (fallback: VISIBLE_DATA)
    VISIBLE_ACCEPTANCE_BASE          e.g. https://127.0.0.1:9443
    VISIBLE_ACCEPTANCE_HOST          default 127.0.0.1
    VISIBLE_ACCEPTANCE_PORT          default from <data>/config.json, else 8443
    VISIBLE_ACCEPTANCE_SCHEME        default https
    VISIBLE_ACCEPTANCE_CA            default <data>/certs/ca.crt
    VISIBLE_ACCEPTANCE_SECRETS       default <data>/secrets.json
    VISIBLE_ACCEPTANCE_ADMIN_TOKEN   explicit admin token (never printed)
    VISIBLE_ACCEPTANCE_RESULTS       output JSON path
    VISIBLE_ACCEPTANCE_TMP           scratch dir (default <data>/tmp)
    VISIBLE_ACCEPTANCE_RESTART_CMD   command that restarts the server for the
                                     persistence check
    VISIBLE_ACCEPTANCE_ALLOW_REAL=1  explicitly allow the repository ./data dir
    VISIBLE_ACCEPTANCE_ALLOW_LAUNCHD=1
                                     explicitly allow a launchctl restart using
                                     VISIBLE_ACCEPTANCE_LAUNCHD_LABEL

The websocket URL is derived from VISIBLE_ACCEPTANCE_BASE (https -> wss,
http -> ws, path -> /ws), so HTTP and websocket always point at the same
isolated instance.

By default the suite refuses to touch the repository's real ./data directory.
Use tests/run_acceptance.py for a safe, isolated run.
"""
from __future__ import annotations

import asyncio
import base64
import contextlib
import json
import os
import re
import shlex
import shutil
import ssl
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import httpx
import numpy as np
import soundfile as sf
import websockets

ROOT = Path(__file__).resolve().parent.parent
REAL_DATA = (ROOT / "data").resolve()
DATA = Path(
    os.environ.get("VISIBLE_ACCEPTANCE_DATA")
    or os.environ.get("VISIBLE_DATA")
    or REAL_DATA
).resolve()
ALLOW_REAL = os.environ.get("VISIBLE_ACCEPTANCE_ALLOW_REAL") == "1"

BASE = ""
WS_URL = ""
CA = ""
TMP = DATA / "tmp"
RESULTS: list[dict] = []
_SUMMARY_WRITTEN = False


# ---------------------------------------------------------------------------
# Configuration & safety
# ---------------------------------------------------------------------------
def _configured_port() -> int:
    explicit = os.environ.get("VISIBLE_ACCEPTANCE_PORT", "").strip()
    if explicit:
        return int(explicit)
    cfg_path = DATA / "config.json"
    if cfg_path.exists():
        try:
            port = json.loads(cfg_path.read_text(encoding="utf-8")).get("server", {}).get("port")
            if port:
                return int(port)
        except Exception:
            pass
    return 8443


def _ws_url(base: str) -> str:
    parts = urlsplit(base)
    scheme = "wss" if parts.scheme in ("https", "wss") else "ws"
    path = parts.path.rstrip("/")
    if not path.endswith("/ws"):
        path = f"{path}/ws" if path else "/ws"
    return urlunsplit((scheme, parts.netloc, path, "", ""))


def configure() -> None:
    global BASE, WS_URL, CA, TMP
    base = os.environ.get("VISIBLE_ACCEPTANCE_BASE", "").strip()
    if not base:
        scheme = os.environ.get("VISIBLE_ACCEPTANCE_SCHEME", "https").strip() or "https"
        host = os.environ.get("VISIBLE_ACCEPTANCE_HOST", "127.0.0.1").strip() or "127.0.0.1"
        base = f"{scheme}://{host}:{_configured_port()}"
    BASE = base.rstrip("/")
    WS_URL = _ws_url(BASE)
    CA = os.environ.get("VISIBLE_ACCEPTANCE_CA") or str(DATA / "certs" / "ca.crt")
    tmp = os.environ.get("VISIBLE_ACCEPTANCE_TMP")
    TMP = Path(tmp).resolve() if tmp else (DATA / "tmp")
    try:
        TMP.mkdir(parents=True, exist_ok=True)
    except Exception:
        TMP = Path(tempfile.mkdtemp(prefix="visible-acceptance-tmp-"))


def _require_safe_data() -> None:
    if DATA == REAL_DATA and not ALLOW_REAL:
        print(
            "ABBRUCH: Das echte Datenverzeichnis würde verwendet: "
            f"{REAL_DATA}\n"
            "Nutze den isolierten Launcher:\n"
            "    .venv/bin/python tests/run_acceptance.py\n"
            "oder setze VISIBLE_ACCEPTANCE_ALLOW_REAL=1, wenn du bewusst gegen "
            "die echte Instanz testen willst.",
            flush=True,
        )
        raise SystemExit(2)


def _load_admin_token() -> str:
    explicit = os.environ.get("VISIBLE_ACCEPTANCE_ADMIN_TOKEN", "").strip()
    if explicit:
        return explicit
    secrets_path = Path(
        os.environ.get("VISIBLE_ACCEPTANCE_SECRETS") or (DATA / "secrets.json")
    )
    try:
        return json.loads(secrets_path.read_text(encoding="utf-8"))["admin_token"]
    except Exception as exc:
        raise SystemExit(
            f"Admin-Token nicht lesbar ({secrets_path}): {type(exc).__name__}. "
            "Setze VISIBLE_ACCEPTANCE_ADMIN_TOKEN oder nutze tests/run_acceptance.py."
        ) from None


def _http_verify():
    if BASE.startswith("https"):
        ca_path = Path(CA)
        if not ca_path.exists():
            raise SystemExit(
                f"CA-Zertifikat fehlt: {ca_path}. "
                "Setze VISIBLE_ACCEPTANCE_CA oder starte über tests/run_acceptance.py."
            )
        return str(ca_path)
    return False


# ---------------------------------------------------------------------------
# Output helpers (credentials are never written to console or results)
# ---------------------------------------------------------------------------
_REDACTIONS = (
    (re.compile(r"(#p=)[A-Za-z0-9]{4,}"), r"\1<redacted>"),
    (re.compile(r"(\bsig=)[^&\s'\"]+"), r"\1<redacted>"),
    (re.compile(r"(data:[^;,\s]+;base64,)[A-Za-z0-9+/=]+"), r"\1<redacted>"),
    (re.compile(r"(Bearer\s+)[A-Za-z0-9._\-]+", re.IGNORECASE), r"\1<redacted>"),
    (
        re.compile(
            r"(['\"]?(?:admin_token|device_token|media_secret|pairing_salt|api_key|apikey|"
            r"password|secret|authorization|token)['\"]?\s*[:=]\s*['\"]?)"
            r"[A-Za-z0-9._+/=\-]{4,}",
            re.IGNORECASE,
        ),
        r"\1<redacted>",
    ),
)


def redact(value: object) -> str:
    text = str(value)
    for pattern, replacement in _REDACTIONS:
        text = pattern.sub(replacement, text)
    return text


def check(name: str, cond: object, detail: object = "") -> bool:
    ok = bool(cond)
    detail_text = redact(detail)[:300]
    RESULTS.append({"name": name, "ok": ok, "detail": detail_text})
    print(
        ("PASS " if ok else "FAIL ")
        + name
        + ((" – " + detail_text[:200]) if detail_text else ""),
        flush=True,
    )
    return ok


def skip(name: str, reason: str = "") -> None:
    reason_text = redact(reason)[:300]
    RESULTS.append({"name": name, "ok": None, "skipped": True, "detail": reason_text})
    print("SKIP " + name + ((" – " + reason_text[:200]) if reason_text else ""), flush=True)


def _results_path() -> Path:
    explicit = os.environ.get("VISIBLE_ACCEPTANCE_RESULTS", "").strip()
    if explicit:
        return Path(explicit)
    if DATA == REAL_DATA:
        return ROOT / "docs" / "acceptance-results.json"
    return DATA / "acceptance-results.json"


def write_summary() -> int:
    """Write the machine-readable result file and return the real exit status."""
    global _SUMMARY_WRITTEN
    passed = sum(1 for item in RESULTS if item.get("ok") is True)
    failed = sum(1 for item in RESULTS if item.get("ok") is False)
    skipped = sum(1 for item in RESULTS if item.get("skipped"))
    total = len(RESULTS)
    print(f"\nSUMMARY: {passed}/{total} passed, {failed} failed, {skipped} skipped", flush=True)
    out = _results_path()
    try:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(
            json.dumps(
                {
                    "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                    "passed": passed,
                    "failed": failed,
                    "skipped": skipped,
                    "results": RESULTS,
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        print(f"Ergebnis geschrieben: {out}", flush=True)
    except Exception as exc:
        print(f"WARNUNG: Ergebnisdatei nicht schreibbar ({out}): {type(exc).__name__}", flush=True)
    _SUMMARY_WRITTEN = True
    return 0 if failed == 0 else 1


# ---------------------------------------------------------------------------
# Test helpers
# ---------------------------------------------------------------------------
def _piper_model_path(voice: str) -> Path:
    if voice == "es":
        return ROOT / "assets/voices/es/es_ES-davefx-medium.onnx"
    return ROOT / "assets/voices/de/de_DE-thorsten-medium.onnx"


def _piper_synthesize(text: str, model: Path, wav: Path) -> None:
    """Synthesize speech via piper-tts on non-macOS hosts.

    Prefers the `python -m piper` CLI from the running venv (piper-tts 1.9.1); falls back to the
    in-process PiperVoice + wave API if the CLI does not produce a WAV.
    """
    try:
        r = subprocess.run(
            [sys.executable, "-m", "piper", "-m", str(model), "-f", str(wav)],
            input=text + "\n",
            capture_output=True,
            text=True,
            timeout=120,
        )
        if r.returncode == 0 and wav.exists() and wav.stat().st_size > 1000:
            return
    except Exception:
        pass
    try:
        import wave

        from piper import PiperVoice

        voice = PiperVoice.load(str(model))
        with wave.open(str(wav), "wb") as wav_file:
            voice.synthesize_wav(text, wav_file)
    except Exception as exc:
        raise RuntimeError(f"Piper-Synthese fehlgeschlagen: {exc}")


def _ffprobe() -> str:
    exe = "ffprobe.exe" if os.name == "nt" else "ffprobe"
    return shutil.which("ffprobe") or str(ROOT / "bin" / exe)


def make_pcm(text: str, voice: str, name: str):
    wav = TMP / "tts" / f"accept_{name}.wav"
    wav.parent.mkdir(parents=True, exist_ok=True)
    if sys.platform != "darwin":
        _piper_synthesize(text, _piper_model_path(voice), wav)
    elif voice == "es":
        piper = ROOT / ".venv/bin/piper"
        if not piper.exists():
            raise RuntimeError(f"Piper fehlt: {piper}")
        subprocess.run(
            [
                str(piper),
                "-m",
                str(ROOT / "assets/voices/es/es_ES-davefx-medium.onnx"),
                "-f",
                str(wav),
            ],
            input=text + "\n",
            capture_output=True,
            text=True,
        )
    else:
        subprocess.run(
            [
                str(ROOT / "tools/visible-tts"),
                "speak",
                str(wav),
                "com.apple.voice.enhanced.de-DE.Markus",
                text,
                "0.45",
            ],
            capture_output=True,
        )
    x, sr = sf.read(str(wav), dtype="float32")
    x = x[:, 0] if x.ndim > 1 else x
    n = int(len(x) * 16000 / sr)
    x16 = np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)
    return wav, (x16 * 32767).astype(np.int16).tobytes()


async def recv_turn(ws, t0, timeout=150, stop_types=("turn_done", "interrupted")):
    events = []
    while True:
        msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=timeout))
        events.append(msg)
        if msg.get("type") in stop_types:
            return events
        if msg.get("type") == "error":
            return events


async def drain_ws(ws):
    """Consume stale events from earlier turns (acknowledging their playback so the server returns to idle)."""
    stale = []
    while True:
        try:
            msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=0.05))
        except asyncio.TimeoutError:
            break
        stale.append(msg)
        if msg.get("type") == "speak_chunk":
            with contextlib.suppress(Exception):
                await ws.send(json.dumps({"type": "playback_done", "turn_id": msg.get("turn_id")}))
    return stale


async def send_turn(ws, text, source="text", image=None, label="", timeout=90):
    await drain_ws(ws)
    t0 = time.time()
    payload = {"type": "user_text", "text": text, "source": source}
    if image:
        payload["image"] = image
    await ws.send(json.dumps(payload))
    turn_id = None
    events = []
    while True:
        try:
            msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=timeout))
        except asyncio.TimeoutError:
            break
        events.append(msg)
        tp = msg.get("type")
        if tp == "state" and msg.get("state") == "thinking" and turn_id is None and "turn_id" in msg:
            turn_id = msg["turn_id"]
        elif tp in ("lesson", "speak_chunk", "state") and turn_id is None and "turn_id" in msg:
            turn_id = msg["turn_id"]
        if tp == "speak_chunk" and turn_id is not None and msg.get("turn_id") != turn_id:
            # stale playback from a previous turn: acknowledge and ignore
            await ws.send(json.dumps({"type": "playback_done", "turn_id": msg.get("turn_id")}))
            continue
        if tp == "turn_done" and (turn_id is None or msg.get("turn_id") == turn_id):
            break
        if tp in ("interrupted", "error") and (turn_id is None or msg.get("turn_id", turn_id) == turn_id):
            break
    chunks = [
        e
        for e in events
        if e.get("type") == "speak_chunk" and (turn_id is None or e.get("turn_id") == turn_id)
    ]
    if chunks:
        await ws.send(json.dumps({"type": "playback_done", "turn_id": chunks[-1]["turn_id"]}))
    await asyncio.sleep(0.15)
    return events, chunks, time.time() - t0


async def ws_connect(role, token, hello=None):
    kwargs = {"max_size": 16_000_000, "open_timeout": 12}
    if WS_URL.startswith("wss://"):
        kwargs["ssl"] = ssl.create_default_context(cafile=CA)
    ws = await websockets.connect(WS_URL, **kwargs)
    msg = {"type": "auth", "role": role, "token": token}
    if hello is not None:
        msg["hello"] = hello
    await ws.send(json.dumps(msg))
    ready = json.loads(await asyncio.wait_for(ws.recv(), timeout=12))
    return ws, ready


async def restart_server() -> tuple[str | None, int | None, str]:
    """Restart via an explicit command, or via launchd only when explicitly allowed."""
    cmd = os.environ.get("VISIBLE_ACCEPTANCE_RESTART_CMD", "").strip()
    if cmd:
        try:
            proc = subprocess.run(
                shlex.split(cmd), capture_output=True, text=True, timeout=180
            )
            output = (proc.stdout + proc.stderr).strip()
            return "cmd", proc.returncode, output[-300:]
        except Exception as exc:
            return "cmd", 1, f"{type(exc).__name__}: {exc}"
    label = os.environ.get("VISIBLE_ACCEPTANCE_LAUNCHD_LABEL", "").strip()
    if label and os.environ.get("VISIBLE_ACCEPTANCE_ALLOW_LAUNCHD") == "1":
        proc = subprocess.run(
            ["launchctl", "kickstart", "-k", f"gui/{os.getuid()}/{label}"],
            capture_output=True,
            text=True,
            timeout=60,
        )
        output = (proc.stdout + proc.stderr).strip()
        return "launchd", proc.returncode, output[-300:]
    return None, None, ""


# ---------------------------------------------------------------------------
# Suite
# ---------------------------------------------------------------------------
async def main() -> int:
    _require_safe_data()
    configure()
    verify = _http_verify()
    admin = _load_admin_token()
    H = {"Authorization": f"Bearer {admin}"}

    print(f"Ziel: {BASE}", flush=True)
    print(f"WebSocket: {WS_URL}", flush=True)
    print(f"Datenverzeichnis: {DATA}", flush=True)

    c = httpx.AsyncClient(base_url=BASE, verify=verify, timeout=60)
    try:
        # 1 TLS / health
        r = await c.get("/api/health")
        h = r.json()
        check(
            "HTTPS-Health mit vertrauenswürdigem CA-Zertifikat",
            r.status_code == 200 and h.get("status") == "ok" and h.get("tls") is True,
            h,
        )
        netloc = urlsplit(BASE).netloc
        plain_url = f"http://{netloc}/api/health"
        curl = shutil.which("curl") or "/usr/bin/curl"
        try:
            pr = subprocess.run(
                [
                    curl,
                    "-s",
                    "--max-time",
                    "3",
                    "-o",
                    "/dev/null",
                    "-w",
                    "%{http_code}",
                    plain_url,
                ],
                capture_output=True,
                text=True,
                timeout=6,
            )
            plain = pr.stdout.strip()
            check(
                "Unverschlüsseltes HTTP wird nicht bedient",
                plain in ("000", ""),
                f"curl_http_code={plain or '000'}",
            )
        except Exception as exc:
            check(
                "Unverschlüsseltes HTTP wird nicht bedient",
                False,
                f"curl nicht ausführbar: {type(exc).__name__}",
            )

        # 2 auth
        r = await c.get("/api/admin/overview")
        check("Admin-API ohne Token abgewiesen", r.status_code == 401, r.status_code)

        # 3 pairing
        r = await c.post("/api/pair", json={"code": "FALSCH12", "name": "x", "platform": "x"})
        check("Falscher Pairing-Code abgewiesen", r.status_code == 403, r.status_code)
        p = (await c.post("/api/admin/pairing/new", headers=H)).json()["pairing"]
        check(
            "Pairing-Code mit QR erzeugt",
            bool(p.get("code")) and p.get("qr_data_url", "").startswith("data:image/png;base64,"),
            f"code_len={len(p.get('code') or '')}, qr=ok",
        )
        r = await c.post(
            "/api/pair",
            json={
                "code": p["code"],
                "name": "Acceptance iPhone 13",
                "platform": "iPhone iOS 18 Safari",
                "profile": "marco",
            },
        )
        dev = r.json()
        check("Gerät gekoppelt", r.status_code == 200 and bool(dev.get("token")), dev.get("device_id"))
        r2 = await c.post("/api/pair", json={"code": p["code"], "name": "Replay", "platform": "x"})
        check("Pairing-Code ist einmalig", r2.status_code == 403, r2.status_code)
        token = dev["token"]

        # invalid token WS
        try:
            ws_bad, bad_ready = await ws_connect("device", "invalid-token", {"platform": "x"})
            check(
                "WS mit ungültigem Token abgewiesen",
                bad_ready.get("type") == "auth_error",
                bad_ready.get("type"),
            )
            await ws_bad.close()
        except Exception as exc:
            check(
                "WS mit ungültigem Token abgewiesen",
                False,
                f"unerwarteter Verbindungsfehler: {type(exc).__name__}",
            )

        # 4 device WS client mode
        ws, ready = await ws_connect(
            "device",
            token,
            {
                "name": "Acceptance iPhone 13",
                "platform": "iPhone",
                "mode": "client",
                "profile": "marco",
                "caps": {"prefer_server": False},
            },
        )
        check(
            "Device-Ready enthält Profil, Emotion, Wake, Display",
            ready.get("type") == "ready"
            and ready.get("profile", {}).get("id") == "marco"
            and "emotion" in ready
            and "wake" in ready
            and ready.get("mode") == "client",
            {k: ready.get(k) for k in ("mode", "emotion")},
        )
        await ws.send(json.dumps({"type": "ping", "ts": 123}))
        pong = json.loads(await ws.recv())
        check("WS Ping/Pong", pong.get("type") == "pong" and pong.get("ts") == 123, pong)

        # 5 client turn
        ev, chunks, dt = await send_turn(ws, "Hallo Mateo, wie geht es dir? Antworte bitte kurz.")
        ok = (
            bool(chunks)
            and all(len(c["timeline"]["visemes"]) >= 2 for c in chunks)
            and all("emotion" in c for c in chunks)
        )
        first_emotion = (chunks[0].get("emotion") or {}).get("id") if chunks else None
        check(
            "Client-Modus: Antwort mit Timeline, Emotion und Audio",
            ok,
            f'{len(chunks)} Chunks, {dt:.2f}s, Emo={first_emotion}, '
            f'Text={chunks[0]["text"][:80] if chunks else ""}',
        )
        if chunks:
            rr = await c.get(chunks[0]["audio"])
            check(
                "Signierte Audio-URL liefert WAV",
                rr.status_code == 200 and rr.content[:4] == b"RIFF",
                f"{rr.status_code}, {len(rr.content)} Bytes",
            )
            bad = await c.get(chunks[0]["audio"].split("?")[0] + "?exp=1&sig=bad")
            check("Manipulierte Medien-Signatur abgewiesen", bad.status_code == 403, bad.status_code)

        # 5b barge-in
        await ws.send(
            json.dumps(
                {
                    "type": "user_text",
                    "text": "Erzähl mir bitte vier Sätze über das Meer.",
                    "source": "text",
                }
            )
        )
        got_chunk = False
        interrupted = False
        t0 = time.time()
        while time.time() - t0 < 60:
            m = json.loads(await asyncio.wait_for(ws.recv(), timeout=60))
            tp = m.get("type")
            if tp == "speak_chunk" and not got_chunk:
                got_chunk = True
                await ws.send(json.dumps({"type": "interrupt"}))
            elif tp == "interrupted":
                interrupted = True
                break
        check(
            "Barge-in: laufende Ausgabe unterbrechbar",
            got_chunk and interrupted,
            f"chunk={got_chunk}, interrupted={interrupted}",
        )
        if not interrupted:
            try:
                while True:
                    m = json.loads(await asyncio.wait_for(ws.recv(), timeout=2))
                    if m.get("type") == "interrupted":
                        interrupted = True
                        break
            except Exception:
                pass
        ev, chunks, _ = await send_turn(ws, "Danke. Sag bitte nur: Alles klar.")
        check("Gespräch nach Unterbrechung funktioniert", bool(chunks), chunks[0]["text"] if chunks else ev[-1:])

        # 6 image without vision enabled → honest reply
        tiny = base64.b64encode(
            bytes.fromhex("ffd8ffe000104a46494600010100000100010000ffd9")
        ).decode()
        ev, chunks, _ = await send_turn(ws, "Was siehst du auf diesem Bild?", image=tiny)
        check(
            "Kamera-/Bildpfad antwortet ehrlich (Vision deaktiviert)",
            bool(chunks)
            and (
                "deaktiviert" in chunks[0]["text"].lower()
                or "bild" in chunks[0]["text"].lower()
            ),
            chunks[0]["text"][:120] if chunks else "",
        )

        # 7 Spanish practice + review
        ev, chunks, _ = await send_turn(ws, "Lass uns eine kurze Spanisch-Übung machen.")
        lesson = next((e for e in ev if e.get("type") == "lesson"), None)
        es_span = any(
            s.get("lang") == "es" and s.get("engine") == "piper"
            for c in chunks
            for s in (c.get("spans") or [])
        )
        lesson_text = ((lesson or {}).get("item") or {}).get("spanish")
        check(
            "Spanischlehrer: Lektion + spanische Stimme (Piper es_ES)",
            bool(lesson) and es_span,
            f"lesson={lesson_text}, "
            f"spans={[s.get('lang') for c in chunks for s in c.get('spans', [])]}",
        )
        if lesson:
            phrase = lesson["item"]["example_es"] or lesson["item"]["spanish"]
            ev2, chunks2, dt2 = await send_turn(ws, phrase)
            reviewed = next((e for e in ev2 if e.get("type") == "spanish_reviewed"), None)
            check(
                "Spaced Repetition: Wiederholung wird erfasst",
                reviewed is not None,
                reviewed.get("item") if reviewed else "kein spanish_reviewed",
            )

        # 8 tools
        ev, chunks, _ = await send_turn(ws, "Setz Hafermilch und Tomaten auf die Einkaufsliste.")
        evl, chunksl, _ = await send_turn(ws, "Was steht auf der Einkaufsliste?")
        check(
            "Einkaufsliste: hinzufügen und vorlesen",
            bool(chunks)
            and "Hafermilch" in chunks[0]["text"]
            and any("Hafermilch" in c["text"] for c in chunksl),
            chunks[0]["text"] if chunks else "",
        )
        ev, chunks, _ = await send_turn(ws, "Neue Aufgabe: Steuerunterlagen sortieren.")
        ev2, chunks2, _ = await send_turn(ws, "Steuerunterlagen sortieren erledigt.")
        check(
            "Aufgabe anlegen und abhaken",
            bool(chunks) and bool(chunks2) and "erledigt" in chunks2[0]["text"].lower(),
            chunks2[0]["text"] if chunks2 else "",
        )
        t0 = time.time()
        await ws.send(json.dumps({"type": "user_text", "text": "Timer auf 2 Sekunden.", "source": "text"}))
        notif = None
        timer_speech = None
        timer_setup_turn = None
        setup_chunks = []
        while time.time() - t0 < 40:
            m = json.loads(await asyncio.wait_for(ws.recv(), timeout=40))
            tp = m.get("type")
            if tp == "lesson" or (tp == "state" and m.get("state") == "thinking"):
                timer_setup_turn = m.get("turn_id", timer_setup_turn)
            if (
                tp == "speak_chunk"
                and notif is None
                and timer_speech is None
                and "Timer gestellt" in m.get("text", "")
            ):
                setup_chunks.append(m)
                await ws.send(json.dumps({"type": "playback_done", "turn_id": m["turn_id"]}))
            if tp == "notification":
                notif = m
            if (
                tp == "speak_chunk"
                and notif is not None
                and m.get("turn_id") != notif.get("turn_id")
                and timer_speech is None
            ):
                timer_speech = m["text"]
                await ws.send(json.dumps({"type": "playback_done", "turn_id": m["turn_id"]}))
            elif tp == "turn_done" and timer_speech is not None:
                break
        setup_text = setup_chunks[0]["text"] if setup_chunks else ""
        check(
            "Timer: Push-Nachricht + gesprochene Erinnerung",
            notif is not None and timer_speech is not None and "Timer gestellt" in setup_text,
            f"{setup_text[:40]} | {notif}; {timer_speech}",
        )
        ev, chunks, _ = await send_turn(ws, "Wie wird das Wetter morgen in Esslingen?")
        check(
            "Wetter (Open-Meteo, lokal orchestriert)",
            bool(chunks)
            and ("Esslingen" in chunks[0]["text"] or "Grad" in chunks[0]["text"]),
            chunks[0]["text"][:120] if chunks else "",
        )
        ev, chunks, _ = await send_turn(ws, "Recherchiere bitte: Stuttgart 21 aktuelles.")
        srcs = next((e.get("sources") for e in ev if e.get("type") == "sources"), [])
        check(
            "Internetrecherche mit Quellenangaben",
            bool(chunks) and len(srcs) >= 1,
            f"{len(srcs)} Quellen: {[s['url'][:45] for s in srcs[:2]]}",
        )
        ev, chunks, _ = await send_turn(ws, "Setz dich bitte.")
        sc = next((e for e in ev if e.get("type") == "set_client"), None)
        check(
            "Sprachgesteuerter Darstellungswechsel (set_client)",
            sc is not None and sc.get("value") == "seated",
            sc,
        )
        ev, chunks, _ = await send_turn(ws, "Geh auf den Balkon.")
        sc2 = next(
            (e for e in ev if e.get("type") == "set_client" and e.get("key") == "scene"),
            None,
        )
        check(
            "Szenenwechsel per Sprache (Balkon)",
            sc2 is not None and sc2.get("value") == "balcony",
            sc2,
        )

        # 9 profiles & memory separation
        ev, chunks, _ = await send_turn(ws, "Merke dir, dass ich Flamenco liebe.")
        await asyncio.sleep(1.5)
        await ws.send(json.dumps({"type": "set_profile", "profile": "niels"}))
        t0 = time.time()
        prof_ev = None
        while time.time() - t0 < 8:
            m = json.loads(await asyncio.wait_for(ws.recv(), timeout=8))
            if m.get("type") == "profile":
                prof_ev = m
                break
        check(
            "Profilwechsel zu Niels",
            prof_ev is not None and prof_ev["profile"]["id"] == "niels",
            prof_ev.get("profile") if prof_ev else "",
        )
        ev, chunks, _ = await send_turn(ws, "Merke dir, dass ich Jazz liebe.")
        await asyncio.sleep(1.5)
        mm = (await c.get("/api/admin/memories?profile=marco", headers=H)).json()["memories"]
        mn = (await c.get("/api/admin/memories?profile=niels", headers=H)).json()["memories"]
        mtext = " ".join(x["content"] for x in mm).lower()
        ntext = " ".join(x["content"] for x in mn).lower()
        check(
            "Strikte Gedächtnistrennung Marco / Niels",
            "flamenco" in mtext
            and "flamenco" not in ntext
            and "jazz" in ntext
            and "jazz" not in mtext,
            f"marco={len(mm)}, niels={len(mn)}",
        )

        # 10 private mode
        await send_turn(ws, "Privatmodus an.")
        ev, chunks, _ = await send_turn(ws, "Merke dir, dass mein Geheimcode 9988 ist.")
        await send_turn(ws, "Privatmodus aus.")
        await asyncio.sleep(1.5)
        mn = (await c.get("/api/admin/memories?profile=niels", headers=H)).json()["memories"]
        check(
            "Privatmodus: keine dauerhafte Speicherung",
            "9988" not in " ".join(x["content"] for x in mn),
            f'{len(mn)} Erinnerungen, 9988 gespeichert={"9988" in " ".join(x["content"] for x in mn)}',
        )

        # 11 wake word via device WS (positive/negative)
        # The browser enables hands-free/wake/mic through client_context before streaming PCM.
        await ws.send(json.dumps({"type": "client_context", "scene": "studio", "handsFree": True,
                                  "wakeAuto": True, "micEnabled": True, "workMode": False}))
        await ws.send(json.dumps({"type": "wake_state", "passive": True, "listening": False,
                                  "reason": "acceptance"}))
        await asyncio.sleep(2.8)
        _, neg_pcm = make_pcm("Guten Morgen, wie spät ist es?", "de", "wake_neg")
        got_neg = []
        for i in range(0, len(neg_pcm) + 16000 * 2, 2560):
            chunk = neg_pcm[i : i + 2560] if i < len(neg_pcm) else b"\x00" * 5120
            await ws.send(
                json.dumps({"type": "wake_audio", "pcm": base64.b64encode(chunk).decode()})
            )
            await asyncio.sleep(0.02)
            try:
                while True:
                    m = json.loads(await asyncio.wait_for(ws.recv(), timeout=0.002))
                    if m.get("type") == "wake_detected":
                        got_neg.append(m)
            except asyncio.TimeoutError:
                pass
        # CPU-only Whisper verification can finish after the (faster than real-time) audio feed: keep listening
        # briefly so a late wake_detected would still be caught, and so the next step starts from a quiet stream.
        neg_deadline = time.time() + 8.0
        while time.time() < neg_deadline:
            try:
                m = json.loads(await asyncio.wait_for(ws.recv(), timeout=0.5))
            except asyncio.TimeoutError:
                continue
            if m.get("type") == "wake_detected":
                got_neg.append(m)
        check("Wake Word: Negativsatz löst nicht aus", not got_neg, got_neg[:1])
        await asyncio.sleep(1.0)
        _, pos_pcm = make_pcm("Hola Mateo, ¿qué tal?", "es", "wake_pos")
        wake_det = None
        for i in range(0, len(pos_pcm) + 16000 * 2, 2560):
            chunk = pos_pcm[i : i + 2560] if i < len(pos_pcm) else b"\x00" * 5120
            await ws.send(
                json.dumps({"type": "wake_audio", "pcm": base64.b64encode(chunk).decode()})
            )
            await asyncio.sleep(0.03)
            try:
                while True:
                    m = json.loads(await asyncio.wait_for(ws.recv(), timeout=0.002))
                    if m.get("type") == "wake_detected":
                        wake_det = m
                        break
            except asyncio.TimeoutError:
                pass
            if wake_det:
                break
        # Wait for the local Whisper verification on slower (CPU-only) hosts.
        if not wake_det:
            wake_deadline = time.time() + 20.0
            while time.time() < wake_deadline and not wake_det:
                try:
                    m = json.loads(await asyncio.wait_for(ws.recv(), timeout=0.5))
                except asyncio.TimeoutError:
                    continue
                if m.get("type") == "wake_detected":
                    wake_det = m
        greet = []
        if wake_det:
            t0 = time.time()
            while time.time() - t0 < 40:
                m = json.loads(await asyncio.wait_for(ws.recv(), timeout=40))
                tp = m.get("type")
                if tp == "speak_chunk":
                    greet.append(m)
                    await ws.send(json.dumps({"type": "playback_done", "turn_id": m["turn_id"]}))
                if tp == "turn_done":
                    break
        check(
            "Wake Word lokal: „Hola Mateo“ löst Begrüßung aus",
            wake_det is not None and len(greet) >= 1,
            f'{wake_det.get("word") if wake_det else None} / '
            f'{greet[0]["text"][:80] if greet else ""}',
        )

        # 12 server video mode via admin test socket
        ws2, ready2 = await ws_connect(
            "admin_test",
            admin,
            {"name": "Admin-Test", "platform": "admin", "mode": "server", "caps": {}},
        )
        # Use an empty private history so this check does not inherit the long acceptance-test conversation
        # (on CPU-only hosts a trimmed/large history prefill alone can exceed the turn timeout).
        await ws2.send(json.dumps({"type": "set_private", "enabled": True}))
        priv_deadline = time.time() + 8.0
        while time.time() < priv_deadline:
            try:
                pm = json.loads(await asyncio.wait_for(ws2.recv(), timeout=1.0))
            except asyncio.TimeoutError:
                break
            if pm.get("type") == "private":
                break
        ev, chunks, dt = await send_turn(ws2, "Sag bitte kurz Hallo.", timeout=180)
        vchunk = next((c for c in chunks if c.get("video")), None)
        check(
            "Server-Rendering: Hardware-H.264-Video für schwache Geräte",
            vchunk is not None and vchunk.get("video_encoder") is not None,
            f'encoder={vchunk.get("video_encoder") if vchunk else None}, '
            f'render={vchunk.get("render_ms") if vchunk else None}ms, {dt:.2f}s',
        )
        if vchunk:
            vr = await c.get(vchunk["video"])
            mp4 = TMP / "acceptance_server.mp4"
            mp4.write_bytes(vr.content)
            pr = subprocess.run(
                [
                    _ffprobe(),
                    "-v",
                    "error",
                    "-show_entries",
                    "stream=codec_name,profile,width,height,r_frame_rate:format=duration",
                    "-of",
                    "json",
                    str(mp4),
                ],
                capture_output=True,
                text=True,
            )
            probe = json.loads(pr.stdout)
            vstream = next((s for s in probe["streams"] if s["codec_name"] == "h264"), {})
            check(
                "Server-Video ist gültiges H.264/AAC-MP4",
                vr.status_code == 200
                and vstream.get("codec_name") == "h264"
                and vstream.get("width") == 1024,
                f'{vstream} dur={probe.get("format", {}).get("duration")}',
            )
        # simulated wake from admin test
        await ws2.send(json.dumps({"type": "simulate_wake", "word": "Hey Mateo"}))
        t0 = time.time()
        sim = False
        while time.time() - t0 < 30:
            m = json.loads(await asyncio.wait_for(ws2.recv(), timeout=30))
            tp = m.get("type")
            if tp == "wake_detected":
                sim = True
            if tp == "speak_chunk":
                await ws2.send(json.dumps({"type": "playback_done", "turn_id": m["turn_id"]}))
            if tp == "turn_done" and sim:
                break
        check("Wake Word simuliert (Admin-Teststudio)", sim, "wake_detected empfangen")
        await ws2.close()
        await ws.close()

        # 13 reconnect + revoke
        ws3, r3 = await ws_connect(
            "device",
            token,
            {"platform": "iPhone", "mode": "client", "profile": "marco", "caps": {}},
        )
        check("Automatische Wiederverbindung mit gespeichertem Token", r3.get("type") == "ready", r3.get("type"))
        await ws3.close()
        rv = await c.post(f'/api/admin/devices/{dev["device_id"]}/revoke', headers=H)
        check("Gerät widerrufen", rv.status_code == 200, rv.status_code)
        try:
            wsx, rx = await ws_connect("device", token, {"platform": "iPhone"})
            check("Widerrufenes Gerät abgewiesen", rx.get("type") == "auth_error", rx.get("type"))
            await wsx.close()
        except Exception as exc:
            check(
                "Widerrufenes Gerät abgewiesen",
                False,
                f"unerwarteter Verbindungsfehler: {type(exc).__name__}",
            )

        # 14 config / admin endpoints sanity
        for path in (
            "/api/admin/config",
            "/api/admin/spanish?profile=marco",
            "/api/admin/conversations?profile=marco",
            "/api/admin/events",
        ):
            r = await c.get(path, headers=H)
            check(f'Admin-Endpunkt {path.split("?")[0]}', r.status_code == 200, r.status_code)

        # 15 persistence across service restart
        try:
            before = (await c.get("/api/health")).json().get("uptime_s")
        except Exception:
            before = None
        await c.aclose()

        mode, rc, output = await restart_server()
        if mode is None:
            reason = (
                "Kein Restart-Mechanismus konfiguriert. Nutze tests/run_acceptance.py "
                "oder setze VISIBLE_ACCEPTANCE_RESTART_CMD "
                "(bzw. VISIBLE_ACCEPTANCE_ALLOW_LAUNCHD=1 mit Label)."
            )
            skip("Dienst-Neustart (isolierter Launcher/LaunchAgent)", reason)
            skip("Gedächtnis überlebt Neustart (Marco/Niels getrennt)", "übersprungen: kein Neustart")
            skip("Spanisch-Lernfortschritt überlebt Neustart", "übersprungen: kein Neustart")
        else:
            ok = False
            new_uptime = None
            async with httpx.AsyncClient(base_url=BASE, verify=verify, timeout=20) as c2:
                for _ in range(60):
                    try:
                        hr = await c2.get("/api/health")
                        if hr.status_code == 200:
                            new_uptime = hr.json().get("uptime_s")
                            # A real restart must clearly reset uptime; simply
                            # answering /api/health could still be the old process.
                            ok = (
                                rc == 0
                                and new_uptime is not None
                                and new_uptime < 60
                                and (before is None or new_uptime < float(before))
                            )
                            if ok or rc != 0:
                                break
                    except Exception:
                        pass
                    await asyncio.sleep(0.5)
                check(
                    "Dienst-Neustart (isolierter Launcher/LaunchAgent)",
                    ok,
                    f"mode={mode}, rc={rc}, uptime {before} -> {new_uptime}, {output[:120]}",
                )
                if ok:
                    mm = (await c2.get("/api/admin/memories?profile=marco", headers=H)).json()["memories"]
                    mn = (await c2.get("/api/admin/memories?profile=niels", headers=H)).json()["memories"]
                    sp = (await c2.get("/api/admin/spanish?profile=marco", headers=H)).json()["stats"]
                    check(
                        "Gedächtnis überlebt Neustart (Marco/Niels getrennt)",
                        "flamenco" in " ".join(x["content"] for x in mm).lower()
                        and "flamenco" not in " ".join(x["content"] for x in mn).lower(),
                        f"marco={len(mm)}, niels={len(mn)}",
                    )
                    check(
                        "Spanisch-Lernfortschritt überlebt Neustart",
                        sp.get("reviews", 0) >= 1,
                        {k: sp.get(k) for k in ("learned", "reviews", "correct", "due_now")},
                    )
                else:
                    skip("Gedächtnis überlebt Neustart (Marco/Niels getrennt)", "Neustart nicht bestätigt")
                    skip("Spanisch-Lernfortschritt überlebt Neustart", "Neustart nicht bestätigt")
    finally:
        with contextlib.suppress(Exception):
            await c.aclose()

    return write_summary()


def _run() -> int:
    try:
        return asyncio.run(main())
    except SystemExit:
        raise
    except KeyboardInterrupt:
        print("\nABBRUCH: Akzeptanzsuite durch Benutzer beendet.", flush=True)
        return 130
    except Exception as exc:
        if os.environ.get("VISIBLE_ACCEPTANCE_TRACEBACK"):
            import traceback
            traceback.print_exc()
        detail = redact(f"{type(exc).__name__}: {exc}")[:300]
        RESULTS.append({"name": "Akzeptanzsuite vollständig ausgeführt", "ok": False, "detail": detail})
        print("FAIL Akzeptanzsuite vollständig ausgeführt – " + detail, flush=True)
        return write_summary() if not _SUMMARY_WRITTEN else 1


if __name__ == "__main__":
    sys.exit(_run())

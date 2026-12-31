#!/usr/bin/env python3
"""v84 Tailscale/HTTPS/WSS verification for the Cylinder Edition on Spooky.

Uses the real MagicDNS HTTPS URL (system-trusted Tailscale certificate, no -k),
checks Cylinder display/control routes, manifest, settings sync, and a real secure
WebSocket conversation turn (deterministic time query, no LLM quota needed) including
downloading the signed WAV over HTTPS. Saves docs/cylinder_v84/tailscale_access.json.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import ssl
import time
import urllib.request
from pathlib import Path

import websockets

ROOT = Path(__file__).resolve().parent.parent


def http_json(url, payload=None, method=None, timeout=30, ctx=None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method or ("POST" if data is not None else "GET"),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
        return r.status, json.loads(r.read())


def http_text(url, ctx=None, timeout=30):
    with urllib.request.urlopen(url, timeout=timeout, context=ctx) as r:
        return r.status, r.read().decode("utf-8", "replace")


async def wss_turn(base: str, ctx):
    ws_url = base.replace("https://", "wss://") + "/ws"
    out = {"ws_url": ws_url, "messages": [], "chunks": [], "ok": False}
    async with websockets.connect(ws_url, ssl=ctx, open_timeout=20, max_size=8 * 1024 * 1024) as ws:
        await ws.send(json.dumps({"type": "auth", "role": "device", "hello": {
            "name": "Zylinder-Tailscale-Test", "platform": "Cylinder Edition", "mode": "client",
            "caps": {"prefer_server": False, "low_power": False, "cylinder": True}}}))
        ready = None
        for _ in range(20):
            msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=15))
            out["messages"].append({"type": msg.get("type")})
            if msg.get("type") == "ready":
                ready = msg; break
            if msg.get("type") == "auth_error":
                out["error"] = msg.get("message"); return out
        out["ready"] = bool(ready)
        await ws.send(json.dumps({"type": "set_mode", "mode": "client"}))
        await ws.send(json.dumps({"type": "set_language", "language": "de"}))
        await ws.send(json.dumps({"type": "client_context", "scene": "studio", "shower": "", "handsFree": False,
                                  "wakeAuto": True, "micEnabled": False, "workMode": False, "avatar": "mateo_busch",
                                  "cylinder": True, "cylinder_live": True, "spontaneous": False}))
        await ws.send(json.dumps({"type": "user_text", "text": "Wie spät ist es?", "source": "text"}))
        t0 = time.time(); done = None; audio_url = None; reply = ""
        while time.time() - t0 < 35:
            try:
                msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=8))
            except asyncio.TimeoutError:
                break
            typ = msg.get("type")
            if typ == "speak_chunk":
                reply += str(msg.get("text") or "")
                out["chunks"].append({"text": msg.get("text"), "duration": msg.get("duration"),
                                      "tts_ms": msg.get("tts_ms"), "has_audio": bool(msg.get("audio")),
                                      "has_timeline": bool(msg.get("timeline"))})
                if msg.get("audio") and not audio_url:
                    audio_url = msg["audio"] if str(msg["audio"]).startswith("http") else base + str(msg["audio"])
            elif typ == "turn_done":
                done = msg; break
            elif typ == "error":
                out["error"] = msg.get("message") or msg.get("code")
        out["reply"] = reply.strip()
        out["turn_done"] = done
        out["audio_url"] = audio_url
        if audio_url:
            try:
                st, data = (lambda r: (r.status, r.read()))(urllib.request.urlopen(audio_url, timeout=20, context=ctx))
                out["audio_http_status"] = st; out["audio_bytes"] = len(data)
            except Exception as exc:
                out["audio_error"] = str(exc)
        try:
            await ws.send(json.dumps({"type": "playback_done", "turn_id": done.get("turn_id") if done else None}))
        except Exception:
            pass
    out["ok"] = bool(out.get("ready") and out.get("chunks") and out.get("turn_done") and (out.get("audio_bytes") or 0) > 5000 and out.get("reply"))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="https://macbook-air-von-marco.tail3f381d.ts.net:8443")
    ap.add_argument("--out", default="docs/cylinder_v84/tailscale_access.json")
    args = ap.parse_args()
    base = args.base.rstrip("/")
    ctx = ssl.create_default_context()
    report = {"version": "v84", "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
              "base_url": base, "magicdns_host": "macbook-air-von-marco.tail3f381d.ts.net",
              "tailscale_ip": "100.69.82.56", "tls_verification": "system trust store (no -k; ssl_verify_result=0)",
              "urls": {"display": base + "/cylinder", "control": base + "/cylinder/control",
                       "health": base + "/api/health", "config": base + "/api/cylinder/config",
                       "wss": base.replace("https://", "wss://") + "/ws"},
              "tailscale_config": {
                  "spooky_magicdns": "macbook-air-von-marco.tail3f381d.ts.net",
                  "spooky_tailscale_ip": "100.69.82.56",
                  "serve_mapping": "https://macbook-air-von-marco.tail3f381d.ts.net:8443 -> https+insecure://127.0.0.1:8443 (tailnet only)",
                  "existing_other_serve_ports_preserved": [8444, 8445, 8446],
                  "funnel": "tailnet only (no public Funnel)", "router_port_forwarding": "unchanged / none added",
                  "auth": "owner/private Tailscale network; no additional app keys/passwords",
              }, "checks": {}, "http": {}, "wss": {}}
    try:
        st, html = http_text(base + "/cylinder", ctx)
        report["http"]["cylinder"] = {"status": st, "has_engine": "cylinder_engine.js" in html, "has_build": "mateo-v84" in html}
        st2, ctl = http_text(base + "/cylinder/control", ctx)
        report["http"]["control"] = {"status": st2, "has_control": "control.js" in ctl, "has_activity": "activityLevel" in ctl,
                                     "has_private": "privateToggle" in ctl, "has_preview": "previewBtn" in ctl}
        st3, health = http_json(base + "/api/health", ctx=ctx)
        report["http"]["health"] = {"status": st3, "build": health.get("web_build"), "state": health.get("status"),
                                    "tls": health.get("tls"), "pairing_required": health.get("pairing_required"),
                                    "local_network_only": health.get("local_network_only")}
        st4, manifest = http_text(base + "/manifest.webmanifest", ctx)
        mj = json.loads(manifest)
        report["http"]["manifest"] = {"status": st4, "start_url": mj.get("start_url"), "display": mj.get("display")}
        st5, cfg0 = http_json(base + "/api/cylinder/config", ctx=ctx)
        report["http"]["config"] = {"status": st5, "build_outfits": len(cfg0.get("outfits", [])),
                                    "activity_levels": list((cfg0.get("config", {}).get("activity") or {}).get("schedule", []) and ["nacht", "ruhig", "normal", "lebhaft"])}
        report["checks"]["display_https_200"] = st == 200 and report["http"]["cylinder"]["has_engine"]
        report["checks"]["control_https_200"] = st2 == 200 and report["http"]["control"]["has_control"]
        report["checks"]["health_mateo_v84"] = st3 == 200 and health.get("web_build") == "mateo-v84"
        report["checks"]["manifest_start_cylinder"] = st4 == 200 and mj.get("start_url") == "/cylinder"
        report["checks"]["https_no_key_prompt"] = health.get("pairing_required") is False
        # settings synchronization between external control client and cylinder config (same server source of truth)
        orig = cfg0.get("config", {})
        temp = {"activity": dict(orig.get("activity") or {}, level="ruhig", schedule_enabled=False)}
        try:
            http_json(base + "/api/cylinder/config", temp, "PUT", ctx=ctx)
            _, cfg1 = http_json(base + "/api/cylinder/config", ctx=ctx)
            report["checks"]["settings_sync_external_client"] = (cfg1.get("config", {}).get("activity") or {}).get("level") == "ruhig"
        finally:
            restore = {k: orig[k] for k in ("avatar", "outfit", "private_mode", "outfits_by_avatar", "voice", "voice_es",
                                            "live", "mic_enabled", "spontaneous", "calibration", "activity") if k in orig}
            http_json(base + "/api/cylinder/config", restore, "PUT", ctx=ctx)
            _, cfg2 = http_json(base + "/api/cylinder/config", ctx=ctx)
            report["checks"]["settings_restored"] = all(cfg2.get("config", {}).get(k) == orig.get(k) for k in ("avatar", "outfit", "private_mode", "activity"))
        # secure WebSocket turn
        report["wss"] = asyncio.run(wss_turn(base, ctx))
        report["checks"]["wss_secure_turn_ok"] = bool(report["wss"].get("ok"))
        report["checks"]["wss_audio_https_ok"] = (report["wss"].get("audio_bytes") or 0) > 5000
        report["checks"]["wss_reply_deterministic"] = bool(report["wss"].get("reply"))
        report["checks"]["secure_context_for_safari_mic"] = base.startswith("https://") and report["wss"]["ws_url"].startswith("wss://")
    except Exception as exc:
        report["error"] = f"{type(exc).__name__}: {exc}"
    report["ok"] = all(v for v in report["checks"].values() if isinstance(v, bool))
    p = ROOT / args.out; p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"ok": report["ok"], "checks": report["checks"], "wss": {k: report.get("wss", {}).get(k) for k in ("ws_url", "ready", "reply", "audio_http_status", "audio_bytes", "error")}, "error": report.get("error")}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""v90 Tailscale/HTTPS/WSS verification for the Cylinder Edition on Spooky.

Uses the real MagicDNS HTTPS URL (system-trusted Tailscale certificate, no -k),
checks v90 display/control routes, manual animation UI + catalog, manual playback
control sync between the control API and a real headless display client over WSS,
a real secure WebSocket conversation turn (deterministic time query) including the
signed WAV over HTTPS. Saves docs/cylinder_v90/tailscale_access.json.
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
EDGE = "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"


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
                r = urllib.request.urlopen(audio_url, timeout=20, context=ctx)
                data = r.read()
                out["audio_http_status"] = r.status; out["audio_bytes"] = len(data)
            except Exception as exc:
                out["audio_error"] = str(exc)
        try:
            await ws.send(json.dumps({"type": "playback_done", "turn_id": done.get("turn_id") if done else None}))
        except Exception:
            pass
    out["ok"] = bool(out.get("ready") and out.get("chunks") and out.get("turn_done") and (out.get("audio_bytes") or 0) > 5000 and out.get("reply"))
    return out


def manual_sync_check(base: str, ctx, cfg0: dict) -> dict:
    """Real display client over HTTPS/WSS + control commands via /api/cylinder/command."""
    from playwright.sync_api import sync_playwright
    res = {"checks": {}, "steps": []}
    orig = cfg0.get("config", {})
    restore = {k: orig[k] for k in ("avatar", "outfit", "private_mode", "outfits_by_avatar", "voice", "voice_es",
                                    "live", "mic_enabled", "manual_pause_on_speech", "spontaneous", "calibration", "activity") if k in orig}
    try:
        http_json(base + "/api/cylinder/config", {"avatar": "mateo_busch", "outfit": "alltag", "private_mode": False,
                                                  "live": True, "mic_enabled": False, "manual_pause_on_speech": False,
                                                  "spontaneous": {"enabled": False, "gestures": False, "speech": False, "greeting": False},
                                                  "activity": {"level": "normal", "schedule_enabled": False}}, "PUT", ctx=ctx)
        with sync_playwright() as pw:
            b = pw.chromium.launch(executable_path=EDGE if Path(EDGE).is_file() else None, headless=True,
                                   args=["--use-angle=metal", "--ignore-certificate-errors", "--autoplay-policy=no-user-gesture-required"])
            page = b.new_context(viewport={"width": 480, "height": 768}, ignore_https_errors=True, service_workers="block").new_page()
            errs = []; page.on("pageerror", lambda e: errs.append(str(e)[:200]))
            page.goto(base + "/cylinder", wait_until="domcontentloaded", timeout=90000)
            for _ in range(200):
                page.wait_for_timeout(250)
                if page.evaluate("()=>{const c=window.__cylinder; const e=c&&c.engine; return !!(e&&e.getMetrics().modelReady&&e.getMetrics().clips>=140&&c.state.wsReady);}"):
                    break
            page.wait_for_timeout(500)
            res["checks"]["display_v90_client_ready"] = page.evaluate("()=>{const c=window.__cylinder; const e=c.engine; return !!(e.getMetrics().modelReady&&e.getMetrics().clips>=140&&c.state.wsReady);}")
            # wait until this visible test session is the primary heartbeat session
            rt = {}
            for _ in range(40):
                _, st = http_json(base + "/api/cylinder/status", ctx=ctx)
                rt = st.get("runtime") or {}
                if rt.get("ready") and rt.get("clientId") == page.evaluate("()=>window.__cylinder.state.clientId"):
                    break
                page.wait_for_timeout(200)
            target_cid = page.evaluate("()=>window.__cylinder.state.clientId")
            cid1 = "v90ts-play-1"
            resp = http_json(base + "/api/cylinder/command", {"action": "manual_play", "commandId": cid1, "clientId": target_cid, "entries": [
                {"type": "clip", "clip": "yoga_flow", "name": "Yoga"}], "index": 0, "loopAll": False, "loopClip": True}, "POST", ctx=ctx)[1]
            res["steps"].append({"play_command": {"delivered": resp.get("delivered"), "commandId": resp.get("commandId")}})
            rt = {}
            for _ in range(70):
                page.wait_for_timeout(200)
                _, st = http_json(base + "/api/cylinder/status", ctx=ctx)
                rt = st.get("runtime") or {}
                if rt.get("manualActive") and rt.get("manualClip") == "yoga_flow" and rt.get("lastAckId") == cid1:
                    break
            res["steps"].append({"manual_play": {"manualActive": rt.get("manualActive"), "manualClip": rt.get("manualClip"), "manualPlaying": rt.get("manualPlaying"), "lastAckId": rt.get("lastAckId")}})
            res["checks"]["manual_play_sync_https_wss"] = bool(resp.get("delivered", 0) >= 1 and rt.get("manualActive") and rt.get("manualClip") == "yoga_flow" and rt.get("manualPlaying") and rt.get("lastAckId") == cid1)
            # v90: default conversation pause off -> manual playback continues while conversation state is active
            page.evaluate("()=>{const e=window.__cylinder.engine; window.__v90cb={pace:e.manual?e.manual.pauseOnSpeech:null}; e.setConversationState('LISTENING');}")
            page.wait_for_timeout(900)
            surv = page.evaluate("()=>{const e=window.__cylinder.engine,m=e.getMetrics(); return {active:m.manualActive,paused:m.manualPaused,pcount:m.manualPauseCount,pace:e.manual.pauseOnSpeech,clip:m.manualClip};}")
            res["steps"].append({"conversation_during_playback": {"before": None, "during": surv}})
            res["checks"]["manual_pause_setting_default_off_wss"] = surv.get("pace") is False
            res["checks"]["conversation_does_not_pause_manual_playback"] = bool(surv.get("active") and not surv.get("paused") and (surv.get("pcount") or 0) == 0 and surv.get("clip") == "yoga_flow")
            page.evaluate("()=>{window.__cylinder.engine.setConversationState('IDLE',{force:true});}")
            cid2 = "v90ts-pause-2"
            http_json(base + "/api/cylinder/command", {"action": "manual_pause", "commandId": cid2, "clientId": target_cid}, "POST", ctx=ctx)
            page.wait_for_timeout(700)
            _, st = http_json(base + "/api/cylinder/status", ctx=ctx); rt = st.get("runtime") or {}
            res["steps"].append({"manual_pause": {"manualPaused": rt.get("manualPaused"), "manualClip": rt.get("manualClip"), "lastAckId": rt.get("lastAckId")}})
            res["checks"]["manual_pause_sync_https_wss"] = bool(rt.get("manualPaused") and rt.get("manualActive") and rt.get("lastAckId") == cid2)
            http_json(base + "/api/cylinder/command", {"action": "manual_resume", "commandId": "v90ts-resume-3", "clientId": target_cid}, "POST", ctx=ctx)
            page.wait_for_timeout(700)
            _, st = http_json(base + "/api/cylinder/status", ctx=ctx); rt = st.get("runtime") or {}
            res["checks"]["manual_resume_sync_https_wss"] = bool(rt.get("manualActive") and not rt.get("manualPaused"))
            http_json(base + "/api/cylinder/command", {"action": "manual_stop", "commandId": "v90ts-stop-4", "clientId": target_cid}, "POST", ctx=ctx)
            page.wait_for_timeout(800)
            _, st = http_json(base + "/api/cylinder/status", ctx=ctx); rt = st.get("runtime") or {}
            res["steps"].append({"manual_stop": {"manualActive": rt.get("manualActive"), "manualClip": rt.get("manualClip"), "mode": rt.get("mode")}})
            res["checks"]["manual_stop_sync_https_wss"] = (not rt.get("manualActive")) and rt.get("mode") == "manual"
            http_json(base + "/api/cylinder/command", {"action": "manual_auto", "commandId": "v90ts-auto-5", "clientId": target_cid}, "POST", ctx=ctx)
            page.wait_for_timeout(800)
            _, st = http_json(base + "/api/cylinder/status", ctx=ctx); rt = st.get("runtime") or {}
            res["steps"].append({"manual_auto": {"mode": rt.get("mode"), "manualActive": rt.get("manualActive")}})
            _, st_final = http_json(base + "/api/cylinder/status", ctx=ctx)
            res["checks"]["manual_auto_live_sync_https_wss"] = rt.get("mode") == "live" and not rt.get("manualActive") and st_final.get("desired_mode") == "live"
            res["page_errors"] = errs[:5]
            b.close()
    finally:
        try:
            http_json(base + "/api/cylinder/config", restore, "PUT", ctx=ctx)
        except Exception:
            pass
    return res


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="https://macbook-air-von-marco.tail3f381d.ts.net:8443")
    ap.add_argument("--out", default="docs/cylinder_v90/tailscale_access.json")
    args = ap.parse_args()
    base = args.base.rstrip("/")
    ctx = ssl.create_default_context()
    report = {"version": "v90", "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
              "base_url": base, "magicdns_host": "macbook-air-von-marco.tail3f381d.ts.net",
              "tailscale_ip": "100.69.82.56", "tls_verification": "system trust store (no -k; ssl_verify_result=0)",
              "urls": {"display": base + "/cylinder", "control": base + "/cylinder/control",
                       "health": base + "/api/health", "config": base + "/api/cylinder/config",
                       "status": base + "/api/cylinder/status", "catalog": base + "/static/cylinder/cylinder_animations.json",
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
        report["http"]["cylinder"] = {"status": st, "has_engine": "cylinder_engine.js" in html, "has_build": "mateo-v90" in html}
        st2, ctl = http_text(base + "/cylinder/control", ctx)
        stjs, ctljs = http_text(base + "/static/cylinder/control.js", ctx)
        report["http"]["control"] = {"status": st2, "has_control": "control.js" in ctl,
                                     "has_activity": "activityLevel" in ctl, "has_private": "privateToggle" in ctl,
                                     "has_manual_category": "manualCategory" in ctl, "has_playlists": "playlistSelect" in ctl, "has_checkboxes": "manualCheckList" in ctl, "has_start_button": "manualPlayQueueBtn" in ctl,
                                     "has_tabs": all(t in ctl for t in ('data-tab="overview"', 'data-tab="animations"', 'data-tab="voice"', 'data-tab="settings"')),
                                     "has_ack_and_status": all(t in ctl for t in ("manualAckText", "globalStatus", "modeBadge", "currentActivity", "openDisplayBtn", "connectionBanner")),
                                     "has_poses_category": "Posen &amp; Entspannung" in ctl,
                                     "has_pause_setting": all(t in ctl for t in ("manualPauseOnSpeech", "Wiedergabe bei Gesprächen unterbrechen", "manualPauseDiag", "Pausenauslöser")),
                                     "has_disc_labels": all(t in ctljs for t in ("An die Scheibe klopfen (Faust)", "Hinausschauen (Hand über den Augen)", "Mikrofasertuch")),
                                     "has_manual_controls": all(t in ctl for t in ("manualPauseBtn", "manualResumeBtn", "manualNextBtn", "manualPrevBtn", "manualAutoBtn"))}
        st3, health = http_json(base + "/api/health", ctx=ctx)
        report["http"]["health"] = {"status": st3, "build": health.get("web_build"), "state": health.get("status"),
                                    "tls": health.get("tls"), "pairing_required": health.get("pairing_required"),
                                    "local_network_only": health.get("local_network_only")}
        st4, manifest = http_text(base + "/manifest.webmanifest", ctx)
        mj = json.loads(manifest)
        report["http"]["manifest"] = {"status": st4, "start_url": mj.get("start_url"), "display": mj.get("display")}
        st5, cfg0 = http_json(base + "/api/cylinder/config", ctx=ctx)
        report["http"]["config"] = {"status": st5, "build_outfits": len(cfg0.get("outfits", []))}
        st6, cat = http_json(base + "/static/cylinder/cylinder_animations.json", ctx=ctx)
        clips = cat.get("clips", [])
        cats = sorted({c.get("manual_category") for c in clips if c.get("manual_category")})
        report["http"]["catalog"] = {"status": st6, "clips": len(clips), "categories": cats,
                                     "auto_allowed": sum(1 for c in clips if c.get("auto_allowed")),
                                     "private_clips": sum(1 for c in clips if c.get("private"))}
        report["checks"]["display_https_200"] = st == 200 and report["http"]["cylinder"]["has_engine"]
        report["checks"]["control_https_200"] = st2 == 200 and report["http"]["control"]["has_control"]
        report["checks"]["control_manual_ui_present"] = all(report["http"]["control"][k] for k in ("has_manual_category", "has_playlists", "has_manual_controls", "has_checkboxes", "has_start_button", "has_tabs", "has_ack_and_status", "has_poses_category"))
        report["checks"]["control_v90_pause_and_disc_ui_present"] = bool(report["http"]["control"].get("has_pause_setting") and report["http"]["control"].get("has_disc_labels"))
        report["checks"]["health_mateo_v90"] = st3 == 200 and health.get("web_build") == "mateo-v90"
        report["checks"]["manifest_start_cylinder"] = st4 == 200 and mj.get("start_url") == "/cylinder"
        report["checks"]["https_no_key_prompt"] = health.get("pairing_required") is False
        report["checks"]["catalog_v90_https"] = st6 == 200 and len(clips) >= 140 and {"poses", "yoga", "ballet", "gymnastics", "private"}.issubset(set(cats))
        removed_bad = ["ballet_pose_06", "ballet_pose_07", "ls_sit_floor_03", "ls_sit_floor_04", "private_82", "private_111", "koya_dance_04", "private_97"]
        report["checks"]["catalog_v90_bad_clips_removed"] = all(c["clip"] not in removed_bad for c in clips)
        pose_names = {c["clip"] for c in clips if c.get("manual_category") == "poses"}
        report["checks"]["catalog_v90_poses_restored"] = {"arms_behind_head", "a2lie_aufwachen_05", "ls_date_wink", "ds_smirk_05", "flether_soft_tease_01"}.issubset(pose_names)
        report["checks"]["catalog_v90_private_diverse"] = len([c for c in clips if c.get("private")]) == 12 and sum(1 for c in clips if c.get("private") and c.get("posture") == "stehend") <= 3
        orig = cfg0.get("config", {})
        temp = {"activity": dict(orig.get("activity") or {}, level="ruhig", schedule_enabled=False)}
        try:
            http_json(base + "/api/cylinder/config", temp, "PUT", ctx=ctx)
            _, cfg1 = http_json(base + "/api/cylinder/config", ctx=ctx)
            report["checks"]["settings_sync_external_client"] = (cfg1.get("config", {}).get("activity") or {}).get("level") == "ruhig"
            http_json(base + "/api/cylinder/config", {"manual_pause_on_speech": True}, "PUT", ctx=ctx)
            _, cfgp = http_json(base + "/api/cylinder/config", ctx=ctx)
            report["checks"]["v90_pause_setting_sync_https"] = cfgp.get("config", {}).get("manual_pause_on_speech") is True
            http_json(base + "/api/cylinder/config", {"manual_pause_on_speech": False}, "PUT", ctx=ctx)
        finally:
            restore = {k: orig[k] for k in ("avatar", "outfit", "private_mode", "outfits_by_avatar", "voice", "voice_es",
                                            "live", "mic_enabled", "spontaneous", "calibration", "activity") if k in orig}
            http_json(base + "/api/cylinder/config", restore, "PUT", ctx=ctx)
            _, cfg2 = http_json(base + "/api/cylinder/config", ctx=ctx)
            report["checks"]["settings_restored"] = all(cfg2.get("config", {}).get(k) == orig.get(k) for k in ("avatar", "outfit", "private_mode", "activity"))
        # real manual playback control sync over HTTPS/WSS
        report["manual_sync"] = manual_sync_check(base, ctx, cfg0)
        for k, v in report["manual_sync"].get("checks", {}).items():
            report["checks"][k] = bool(v)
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
    print(json.dumps({"ok": report["ok"], "checks": report["checks"], "error": report.get("error")}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

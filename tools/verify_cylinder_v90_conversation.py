#!/usr/bin/env python3
"""v90 real conversation during manual playlist playback over production Tailscale HTTPS/WSS:
starts a manual playlist on a real display page, sends a real user_text turn through the same
WebSocket, verifies the server conversation states/reply/audio while manual playback stays
active and is never paused (default setting off)."""
from __future__ import annotations

import json
import ssl
import time
import urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
EDGE = "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"
BASE = "https://macbook-air-von-marco.tail3f381d.ts.net:8443"
CTX = ssl._create_unverified_context()


def http(path, payload=None, method=None, timeout=60):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method or ("POST" if data is not None else "GET"),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
        return json.loads(r.read())


def main() -> int:
    out = {"version": "v90", "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"), "base": BASE,
           "checks": {}, "steps": [], "errors": []}
    orig = http("/api/cylinder/config")["config"]
    restore = {k: orig[k] for k in ("avatar", "outfit", "private_mode", "outfits_by_avatar", "voice", "voice_es",
                                    "live", "mic_enabled", "manual_pause_on_speech", "spontaneous", "calibration",
                                    "activity", "playlists") if k in orig}
    try:
        http("/api/cylinder/config", {
            "avatar": "mateo_busch", "outfit": "alltag", "private_mode": False, "live": True,
            "mic_enabled": False, "manual_pause_on_speech": False,
            "spontaneous": {"enabled": False, "gestures": False, "speech": False, "greeting": False},
            "activity": {"level": "normal", "schedule_enabled": False},
        }, "PUT")
        with sync_playwright() as pw:
            b = pw.chromium.launch(executable_path=EDGE, headless=True, args=[
                "--use-angle=metal", "--ignore-certificate-errors", "--autoplay-policy=no-user-gesture-required"])
            p = b.new_context(viewport={"width": 480, "height": 768}, ignore_https_errors=True, service_workers="block").new_page()
            errs = []
            p.on("pageerror", lambda e: errs.append(str(e)[:240]))
            p.goto(BASE + "/cylinder", wait_until="domcontentloaded", timeout=90000)
            for _ in range(350):
                p.wait_for_timeout(250)
                if p.evaluate("()=>{const c=window.__cylinder; const e=c&&c.engine; if(!e) return false; const m=e.getMetrics(); return !!(m.modelReady&&m.clips>=140&&c.state.wsReady);}"):
                    break
            try:
                btn = p.query_selector("#audioUnlockBtn")
                if btn and btn.is_visible():
                    btn.click(); p.wait_for_timeout(300)
            except Exception:
                pass
            p.evaluate("()=>{window.__conv={states:[],chunks:[],done:false,reply:'',errors:[]}; const c=window.__cylinder; const w=c&&c.state&&c.state.ws; if(w){w.addEventListener('message',function(ev){try{const m=JSON.parse(ev.data); if(m.type==='state') window.__conv.states.push(m.state||m.value||''); if(m.type==='speak_chunk'){window.__conv.chunks.push({text:m.text||'',dur:m.duration||0,has_audio:!!m.audio}); window.__conv.reply=(window.__conv.reply||'')+String(m.text||'');} if(m.type==='turn_done') window.__conv.done=true; if(m.type==='error') window.__conv.errors.push(m.message||m.code||'err');}catch(e){}});}}")
            cid = p.evaluate("()=>window.__cylinder.state.clientId")
            play = http("/api/cylinder/command", {
                "action": "manual_play", "clientId": cid, "commandId": "v90-conv-play",
                "entries": [{"type": "clip", "clip": "stand", "name": "Ruhig stehen"}, {"type": "clip", "clip": "breath", "name": "Ruhig atmen"}],
                "index": 0, "loopAll": True, "loopClip": False})
            for _ in range(60):
                p.wait_for_timeout(250)
                m = p.evaluate("()=>{const e=window.__cylinder.engine,m=e.getMetrics(); return {active:m.manualActive,paused:m.manualPaused,el:m.manualElapsed,clip:m.manualClip,pcount:m.manualPauseCount,pace:m.manualPauseOnSpeech};}")
                if m["active"] and m["clip"]:
                    break
            before = m
            p.evaluate("()=>{window.__cylinder.send({type:'user_text', text:'Wie spät ist es?', source:'text'});}")
            t0 = time.time()
            samples = []
            while time.time() - t0 < 55:
                p.wait_for_timeout(500)
                s = p.evaluate("()=>{const e=window.__cylinder.engine,m=e.getMetrics(); const c=window.__conv; return {active:m.manualActive,paused:m.manualPaused,el:m.manualElapsed,clip:m.manualClip,pcount:m.manualPauseCount,pace:m.manualPauseOnSpeech,states:c.states,chunks:c.chunks,done:c.done,reply:c.reply.slice(-240),errors:c.errors};}")
                samples.append({"t": round(time.time() - t0, 1), **{k: s[k] for k in ("active", "paused", "el", "clip", "pcount")}})
                if s["done"] or (s["reply"] and s["chunks"]):
                    if s["done"]:
                        final = s; break
                final = s
            final = final if 'final' in locals() else s
            after = p.evaluate("()=>{const e=window.__cylinder.engine,m=e.getMetrics(); return {active:m.manualActive,paused:m.manualPaused,el:m.manualElapsed,clip:m.manualClip,pcount:m.manualPauseCount,pace:m.manualPauseOnSpeech};}")
            out["steps"] = [{"play_command": play, "clientId": cid, "before": before, "after": after,
                             "samples": samples[:20], "final": {k: final[k] for k in ("active","paused","el","clip","pcount","pace","done","reply","errors")},
                             "chunks": len(final["chunks"]), "chunks_with_audio": sum(1 for c in final["chunks"] if c.get("has_audio")),
                             "states": final["states"]}]
            out["checks"]["manual_play_started"] = bool(play.get("delivered") and before.get("active"))
            out["checks"]["pause_setting_default_off"] = before.get("pace") is False
            out["checks"]["real_conversation_state_or_reply"] = bool(len(final["states"]) > 0 or final["reply"])
            out["checks"]["real_conversation_reply_audio"] = bool(final["reply"] and len(final["chunks"]) > 0 and any(c.get("has_audio") for c in final["chunks"]))
            out["checks"]["turn_completed"] = bool(final["done"])
            out["checks"]["manual_stays_active_not_paused"] = bool(after["active"] and not after["paused"])
            out["checks"]["no_pause_triggered"] = (final["pcount"] == before["pcount"]) and (final["pcount"] == 0)
            out["checks"]["playback_advanced_during_conversation"] = bool(after["el"] >= before["el"] and (after["clip"] != before["clip"] or after["el"] > before["el"] + 0.5))
            out["checks"]["no_page_errors"] = len(errs) == 0
            out["errors"] = errs
            b.close()
    finally:
        try:
            http("/api/cylinder/command", {"action": "manual_auto", "commandId": "v90-conv-live"})
            if restore:
                http("/api/cylinder/config", restore, "PUT")
        except Exception as exc:
            out["errors"].append("restore: " + str(exc)[:160])
    out["ok"] = all(out["checks"].values())
    p = ROOT / "docs" / "cylinder_v90" / "conversation_during_playback.json"
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"ok": out["ok"], "checks": out["checks"], "states": out["steps"][0]["states"] if out["steps"] else [], "reply": out["steps"][0]["final"]["reply"] if out["steps"] else ""}, ensure_ascii=False))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

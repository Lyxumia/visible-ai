#!/usr/bin/env python3
"""v90 pause/playback robustness verification against the real local display and control UI:
default conversation pause OFF, explicit setting ON with pause trigger diagnostics, automatic
resume at the correct position, setting off while busy, explicit user pause, WebSocket loss
without stopping playback, stale command rejection, gentle return-to-live from lying, mic
toggle during playback and the new control checkbox/diagnostic line."""
from __future__ import annotations

import json
import os
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
EDGE = "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"
BASE = os.environ.get("MATEO_BASE", "http://127.0.0.1:19460").rstrip("/")
OUT = ROOT / "docs" / "cylinder_v90" / "pause_behavior.json"


def api(path, method="GET", payload=None, timeout=30):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method or ("POST" if data is not None else "GET"),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def cmd(payload):
    return api("/api/cylinder/command", "POST", payload)


def main() -> int:
    res = {"version": "v90", "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"), "base": BASE,
           "checks": {}, "steps": {}, "errors": []}
    orig = api("/api/cylinder/config")
    orig_cfg = orig.get("config") or {}
    restore = {k: orig_cfg[k] for k in ("avatar", "outfit", "private_mode", "outfits_by_avatar", "live", "mic_enabled",
                                        "manual_pause_on_speech", "spontaneous", "calibration", "activity") if k in orig_cfg}
    try:
        api("/api/cylinder/config", "PUT", {
            "avatar": "mateo_busch", "outfit": "alltag", "private_mode": False, "live": True,
            "mic_enabled": False, "manual_pause_on_speech": False,
            "spontaneous": {"enabled": False, "gestures": False, "speech": False, "greeting": False},
            "activity": {"level": "normal", "schedule_enabled": False},
        })
        with sync_playwright() as pw:
            b = pw.chromium.launch(executable_path=EDGE, headless=True, args=[
                "--use-angle=metal", "--ignore-certificate-errors", "--autoplay-policy=no-user-gesture-required",
                "--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"])
            ctx = b.new_context(viewport={"width": 480, "height": 768}, ignore_https_errors=True,
                                service_workers="block", permissions=["microphone"])
            p = ctx.new_page()
            errs = []
            p.on("pageerror", lambda e: errs.append(str(e)[:240]))
            p.goto(BASE + "/cylinder", wait_until="domcontentloaded", timeout=60000)
            for _ in range(400):
                p.wait_for_timeout(200)
                if p.evaluate("()=>{const c=window.__cylinder; const e=c&&c.engine; if(!e) return false; const m=e.getMetrics(); return !!(m.modelReady&&m.clips>=140&&c.state.wsReady);}"):
                    break
            p.wait_for_timeout(700)
            try:
                btn = p.query_selector("#audioUnlockBtn")
                if btn and btn.is_visible():
                    btn.click(); p.wait_for_timeout(300)
            except Exception:
                pass
            p.evaluate("()=>{const e=window.__cylinder.engine; window.__rootRef=e.root; window.__modelTok=e.modelToken; e.activity.nextAt=1e15; e.setSpontaneous({enabled:false,gestures:false,speech:false,greeting:false});}")

            def met():
                return p.evaluate("""()=>{const e=window.__cylinder.engine,m=e.getMetrics(),c=window.__cylinder.state;
                  return {el:m.manualElapsed,clip:m.manual.currentClip,index:m.manualIndex,active:m.manualActive,paused:m.manualPaused,
                    pbconv:!!(m.manual&&m.manual.pausedByConv),trig:m.manualPauseTrigger,pcount:m.manualPauseCount,log:(m.manual&&m.manual.pauseLog)||[],
                    pace:m.manualPauseOnSpeech,mode:e.operatingMode,layer:m.overrideLayer,posture:m.posture,transition:!!m.manualTransition,
                    ws:!!c.wsReady,micEnabled:!!c.micEnabled,micDesired:!!c.micDesired,
                    rootSame:e.root===window.__rootRef,tokSame:e.modelToken===window.__modelTok,serverState:c.serverState};}""")

            # 1) default off: conversation states never pause playback
            r = cmd({"action": "manual_play", "entries": [{"type": "clip", "clip": "stand"}, {"type": "clip", "clip": "breath"}],
                     "index": 0, "loopAll": True, "loopClip": False, "commandId": "v90b-play1"})
            p.wait_for_timeout(700)
            a = met()
            p.evaluate("()=>{const e=window.__cylinder.engine; e.setConversationState('LISTENING');}")
            p.wait_for_timeout(650)
            p.evaluate("()=>{const e=window.__cylinder.engine; e.setConversationState('THINKING');}")
            p.wait_for_timeout(450)
            p.evaluate("()=>{const e=window.__cylinder.engine; e.speaking=true; e.speechUntil=e.now()+4; e.setConversationState('SPEAKING');}")
            p.wait_for_timeout(650)
            b1 = met()
            p.wait_for_timeout(500)
            b2 = met()
            res["steps"]["default_off"] = {"before": a, "during": b1, "later": b2}
            res["checks"]["default_setting_off"] = orig_cfg.get("manual_pause_on_speech") is False and b1["pace"] is False
            res["checks"]["conversation_does_not_pause_default"] = (not b1["paused"]) and b1["pcount"] == 0 and b2["el"] > b1["el"] and b1["active"]
            p.evaluate("()=>{const e=window.__cylinder.engine; e.speaking=false; e.setConversationState('IDLE',{force:true});}")
            p.wait_for_timeout(400)

            # 2) enable setting: conversation pauses with trigger diagnostics and resumes at position
            api("/api/cylinder/config", "PUT", {"manual_pause_on_speech": True})
            for _ in range(30):
                p.wait_for_timeout(150)
                if met()["pace"]: break
            res["checks"]["setting_enabled_reaches_engine"] = met()["pace"] is True
            cmd({"action": "manual_play", "entries": [{"type": "clip", "clip": "stand"}, {"type": "clip", "clip": "breath"}],
                 "index": 0, "loopAll": True, "loopClip": False, "commandId": "v90b-play2"})
            p.wait_for_timeout(900)
            p.evaluate("()=>{const e=window.__cylinder.engine; e.setConversationState('LISTENING');}")
            p.wait_for_timeout(750)
            c1 = met()
            p.wait_for_timeout(750)
            c2 = met()
            res["steps"]["pause_on_conversation"] = {"paused": c1, "held": c2}
            res["checks"]["conversation_pause_trigger_logged"] = (c1["paused"] and c1["pbconv"] and c1["trig"] == "conversation" and c2["el"] == c1["el"]
                                                                  and any(x.get("trigger") == "conversation" and x.get("clip") for x in (c1["log"] or [])))
            p.evaluate("()=>{const e=window.__cylinder.engine; e.setConversationState('IDLE',{force:true});}")
            p.wait_for_timeout(650)
            c3 = met()
            res["steps"]["resume_after_conversation"] = c3
            res["checks"]["auto_resume_same_position"] = (not c3["paused"]) and (not c3["pbconv"]) and c3["clip"] == c1["clip"] and c3["el"] >= c1["el"] and c3["pcount"] == c1["pcount"]
            # setting off while conversation-busy resumes immediately
            p.evaluate("()=>{const e=window.__cylinder.engine; e.setConversationState('LISTENING');}")
            p.wait_for_timeout(650); d1 = met()
            api("/api/cylinder/config", "PUT", {"manual_pause_on_speech": False})
            p.wait_for_timeout(1700); d2 = met(); p.wait_for_timeout(500); d3 = met()
            res["steps"]["setting_off_while_busy"] = {"paused": d1, "after_off": d2, "later": d3}
            res["checks"]["setting_off_while_busy_resumes"] = d1["paused"] and (not d2["paused"]) and d3["el"] > d2["el"]
            p.evaluate("()=>{const e=window.__cylinder.engine; e.setConversationState('IDLE',{force:true});}")
            api("/api/cylinder/config", "PUT", {"manual_pause_on_speech": True})
            p.wait_for_timeout(1600)

            # 3) explicit user pause trigger
            cmd({"action": "manual_resume", "commandId": "v90b-res"})
            p.wait_for_timeout(400)
            cmd({"action": "manual_pause", "commandId": "v90b-pause-user"})
            p.wait_for_timeout(500); e1 = met()
            res["steps"]["user_pause"] = e1
            res["checks"]["user_pause_trigger_logged"] = e1["paused"] and e1["trig"] == "user" and any(x.get("trigger") == "user" for x in (e1["log"] or []))
            cmd({"action": "manual_resume", "commandId": "v90b-res2"})
            p.wait_for_timeout(500); e2 = met()
            res["checks"]["user_resume_works"] = (not e2["paused"]) and e2["active"]
            api("/api/cylinder/config", "PUT", {"manual_pause_on_speech": False})
            p.wait_for_timeout(1500)

            # 4) playback continues while WebSocket disconnected
            cmd({"action": "manual_play", "entries": [{"type": "clip", "clip": "breath"}, {"type": "clip", "clip": "stand"}],
                 "index": 0, "loopAll": True, "loopClip": False, "commandId": "v90b-play3"})
            p.wait_for_timeout(800)
            f1 = met()
            p.evaluate("()=>window.__cylinder.state.ws.close()")
            p.wait_for_timeout(2400)
            f2 = met(); p.wait_for_timeout(600); f3 = met()
            res["steps"]["ws_loss"] = {"before": f1, "during": f2, "after": f3}
            res["checks"]["connection_loss_does_not_pause_or_stop"] = f1["active"] and f2["active"] and (not f2["paused"]) and f3["active"] and f3["el"] > f1["el"]
            res["checks"]["ws_reconnects_without_pause"] = f3["ws"] and f3["pcount"] == f1["pcount"] and not f3["paused"]

            # 5) stale pause command after live switch is rejected and does not pause
            sw = cmd({"action": "manual_auto", "commandId": "v90b-live"})
            rev = sw.get("desired_mode_revision")
            stale = cmd({"action": "manual_pause", "commandId": "v90b-stale-pause", "modeRevision": rev - 1})
            p.wait_for_timeout(500)
            g1 = met()
            res["steps"]["stale_pause"] = {"live": sw, "stale": stale, "engine": g1}
            res["checks"]["stale_pause_rejected"] = bool(stale.get("stale")) and stale.get("delivered") == 0
            res["checks"]["stale_pause_does_not_pause"] = g1["mode"] == "live" and not g1["paused"]

            # 6) gentle return-to-live from lying uses archive rise (no snap to standing)
            p.evaluate("()=>window.__cylinder.engine.activity.nextAt=1e15;")
            cmd({"action": "manual_play", "entries": [{"type": "clip", "clip": "a2lie_aufwachen_03"}], "index": 0, "loopAll": False, "loopClip": False, "commandId": "v90b-play-lie"})
            p.wait_for_timeout(800)
            # force into manual mode and wait for lying clip (direct start from standing needs descend transition first)
            for _ in range(80):
                p.wait_for_timeout(200)
                mm = met()
                if mm["posture"] == "lying" and mm["clip"] == "a2lie_aufwachen_03" and not mm["transition"]:
                    break
            p.wait_for_timeout(500)
            lie_before = met()
            cmd({"action": "manual_auto", "commandId": "v90b-live-from-lie"})
            seq = []
            for _ in range(40):
                p.wait_for_timeout(180)
                s = met()
                seq.append((s["mode"], s["clip"], s["posture"], s["layer"], s["transition"]))
                if len(seq) > 4 and s["mode"] == "live" and not s["transition"] and s["posture"] == "standing":
                    break
            res["steps"]["live_from_lying"] = {"before": lie_before, "seq": seq}
            res["checks"]["live_from_lying_uses_archive_rise"] = any("a2_knien_01" in x[1] or "a2_knien_02" in x[1] for x in seq) and seq[-1][2] == "standing"
            res["checks"]["return_to_live_has_no_model_reload"] = (met()["rootSame"] and met()["tokSame"])

            # 7) mic on/off during playback does not pause
            cmd({"action": "manual_play", "entries": [{"type": "clip", "clip": "breath"}], "index": 0, "loopAll": True, "loopClip": False, "commandId": "v90b-play-mic"})
            p.wait_for_timeout(900)
            m0 = met()
            api("/api/cylinder/config", "PUT", {"mic_enabled": True})
            cmd({"action": "mic", "value": True, "commandId": "v90b-mic-on"})
            mic_on = False
            for _ in range(30):
                p.wait_for_timeout(150)
                mm = met()
                if mm["micEnabled"]: mic_on = True; break
            m1 = met()
            api("/api/cylinder/config", "PUT", {"mic_enabled": False})
            cmd({"action": "mic", "value": False, "commandId": "v90b-mic-off"})
            p.wait_for_timeout(1200)
            m2 = met()
            res["steps"]["mic_toggle"] = {"before": m0, "on": m1, "off": m2, "mic_enabled_observed": mic_on}
            res["checks"]["mic_toggle_during_playback_no_pause"] = (m0["active"] and not m1["paused"] and not m2["paused"] and m2["el"] > m0["el"] and mic_on)
            cmd({"action": "manual_stop", "commandId": "v90b-stop"})
            p.wait_for_timeout(500)
            cmd({"action": "manual_auto", "commandId": "v90b-live-end"})
            p.wait_for_timeout(600)

            # 8) control UI: new checkbox, default off, diagnostics line updates after real pause
            cctx = b.new_context(viewport={"width": 1100, "height": 1500}, ignore_https_errors=True, service_workers="block")
            ctl = cctx.new_page()
            cerr = []
            ctl.on("pageerror", lambda e: cerr.append(str(e)[:240]))
            ctl.goto(BASE + "/cylinder/control", wait_until="domcontentloaded", timeout=60000)
            ctl.wait_for_timeout(1600)
            ui = {}
            ui["checkbox_present"] = ctl.is_visible("#manualPauseOnSpeech") or ctl.is_attached("#manualPauseOnSpeech")
            ui["label_text"] = ctl.inner_text("#manualPauseOnSpeech + *") if False else ctl.evaluate("()=>{const el=document.getElementById('manualPauseOnSpeech'); return el&&el.parentElement?el.parentElement.textContent.trim():'';}")
            ui["diag_text_default"] = ctl.inner_text("#manualPauseDiag")
            ui["checked_default"] = ctl.is_checked("#manualPauseOnSpeech")
            # start manual via API so UI shows running; set checkbox on
            cmd({"action": "manual_play", "entries": [{"type": "clip", "clip": "stand"}], "index": 0, "loopAll": True, "loopClip": False, "commandId": "v90b-ui-play"})
            ctl.wait_for_timeout(1200)
            ctl.click('.tab[data-tab="animations"]') if ctl.query_selector('.tab[data-tab="animations"]') else None
            if ctl.is_visible("#manualPauseOnSpeech"):
                ctl.check("#manualPauseOnSpeech")
                ctl.wait_for_timeout(1300)
                ui["checked_after_click"] = ctl.is_checked("#manualPauseOnSpeech")
                ui["config_after_click"] = api("/api/cylinder/config")["config"].get("manual_pause_on_speech")
                # trigger one real user pause via UI button and wait for diagnostics update
                if ctl.is_visible("#manualPauseBtn") and not ctl.is_disabled("#manualPauseBtn"):
                    ctl.click("#manualPauseBtn")
                    ctl.wait_for_timeout(1300)
                ui["diag_text_after_pause"] = ctl.inner_text("#manualPauseDiag")
                ctl.screenshot(path=str(ROOT / "docs" / "cylinder_v90" / "control_ui.png"))
                if ctl.is_visible("#manualResumeBtn") and not ctl.is_disabled("#manualResumeBtn"):
                    ctl.click("#manualResumeBtn"); ctl.wait_for_timeout(500)
            res["steps"]["control_ui"] = ui
            res["checks"]["control_checkbox_present_default_off"] = bool(ui.get("checkbox_present")) and ui.get("checked_default") is False
            res["checks"]["control_checkbox_persists"] = ui.get("config_after_click") is True and ui.get("checked_after_click") is True
            res["checks"]["control_pause_trigger_visible"] = "Benutzereingabe" in (ui.get("diag_text_after_pause") or "")
            res["checks"]["no_page_errors"] = len(errs) == 0 and len(cerr) == 0
            res["errors"] = errs + cerr
            try:
                ctl.evaluate("()=>{const el=document.getElementById('manualPauseOnSpeech'); if(el&&el.checked) el.click();}")
                ctl.wait_for_timeout(1200)
            except Exception:
                pass
            cctx.close(); b.close()
    finally:
        try:
            if restore:
                api("/api/cylinder/config", "PUT", restore)
            cmd({"action": "manual_auto", "commandId": "v90b-final-live"})
        except Exception as exc:
            res["errors"].append("restore: " + str(exc)[:160])
    res["ok"] = all(res["checks"].values())
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"ok": res["ok"], "checks": res["checks"]}, ensure_ascii=False))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

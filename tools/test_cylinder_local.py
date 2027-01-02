#!/usr/bin/env python3
"""Local/isolation browser verification of the Cylinder Edition state machine.

Runs against an isolated local server (VISIBLE_DATA fresh temporary directory)
with Chromium/Edge headless WebGL and fake media device.  Verifies greeting,
text turn, attention/listening on microphone onset, all seven conversation
states, resting after inactivity, wake-up on interaction and live animation.

Usage: .venv/bin/python tools/test_cylinder_local.py --base http://127.0.0.1:19460 \
         --out docs/cylinder_local_state.json
"""
from __future__ import annotations

import argparse
import json
import ssl
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
EDGE = "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"


def http(base: str, path: str, payload=None, method=None, timeout=30):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(base + path, data=data, method=method or ("POST" if data is not None else "GET"),
                                 headers={"Content-Type": "application/json"})
    ctx = ssl._create_unverified_context() if base.startswith("https://") else None
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as res:
        return json.loads(res.read())


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:19460")
    ap.add_argument("--out", default="docs/cylinder_local_state.json")
    ap.add_argument("--rest-after", type=int, default=45)
    args = ap.parse_args()
    base = args.base.rstrip("/")
    out = {"version": "v82", "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
           "method": "Isolated local server (fresh VISIBLE_DATA), headless Edge/WebGL, fake microphone stream; no physical device.",
           "transitions": [], "states_observed": [], "checks": {}, "limits": ["Fake audio device; no physical microphone/cylinder."]}
    original = http(base, "/api/cylinder/config").get("config") or {}
    test_cfg = {
        "avatar": "mateo_mateo", "outfit": "alltag", "live": True, "mic_enabled": True,
        "voice": "piper:de_DE-thorsten-medium", "voice_es": "piper:es_ES-sharvard-medium",
        "spontaneous": {"enabled": True, "gestures": True, "speech": False, "greeting": True,
                        "rest_after_s": args.rest_after, "speech_min_gap_s": 420},
        "calibration": {"width": 800, "height": 1280, "avatar_scale": 1.0, "offset_x": 0.0, "offset_y": 0.0,
                        "camera_fov": 30.0, "camera_height": 1.0, "camera_distance": 1.0, "safe_top": 0.03,
                        "safe_bottom": 0.04, "background": "#000000", "projection": "cylinder",
                        "wrap_zoom": 1.0, "fullscreen": True},
    }
    seen = []
    last = [None]

    def poll(page, seconds, ctx_label, stop=None):
        t0 = time.time()
        result = None
        while time.time() - t0 < seconds:
            page.wait_for_timeout(60)
            m = page.evaluate("""()=>{const c=window.__cylinder; const e=c.engine; const m=e.getMetrics();
                return {state:m.state, emotion:m.emotion, speech:m.speechActive, turn:!!c.state.turn,
                        rec:!!c.state.recording, ws:c.state.wsReady, mic:c.state.micEnabled,
                        chunks:c.state.lastChunkCount, reply:c.state.lastReplyText, foot:m.footY,
                        drift:m.rootDrift, rendered:m.rendered, motion:m.motionPerSec, err:c.state.lastError};}""")
            result = m
            if m["state"] != last[0]:
                out["transitions"].append({"context": ctx_label, "t": round(time.time() - t0, 3),
                                           "state": m["state"], "emotion": m["emotion"]})
                if m["state"] not in seen:
                    seen.append(m["state"])
                last[0] = m["state"]
            if stop and stop(m, time.time() - t0):
                break
        return result

    try:
        http(base, "/api/cylinder/config", test_cfg, "PUT")
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=EDGE if Path(EDGE).is_file() else None, headless=True,
                                         args=["--use-angle=metal", "--ignore-certificate-errors",
                                               "--autoplay-policy=no-user-gesture-required",
                                               "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"])
            context = browser.new_context(viewport={"width": 800, "height": 1280}, ignore_https_errors=True,
                                          service_workers="block", permissions=["microphone"])
            page = context.new_page()
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)[:250]))
            page.goto(base + "/cylinder?captions=1", wait_until="domcontentloaded", timeout=60000)
            for _ in range(160):
                page.wait_for_timeout(250)
                if page.evaluate("()=>{const c=window.__cylinder; const e=c&&c.engine; return !!(e&&e.getMetrics().modelReady&&e.getMetrics().clips>=40&&c.state.wsReady);}"):
                    break
            # 1) greeting at session start (speaking -> reacting -> idle)
            m = poll(page, 15, "greeting", stop=lambda m, t: m["state"] == "IDLE" and not m["turn"] and t > 0.5)
            out["checks"]["greeting_played"] = any(t["context"] == "greeting" and t["state"] == "SPEAKING" for t in out["transitions"])
            out["checks"]["reacting_after_emotion"] = "REACTING" in seen
            out["checks"]["mic_attached"] = bool(m and m.get("mic"))
            page.wait_for_timeout(600)
            # 2) short turn via deterministic time tool (THINKING -> SPEAKING -> ... -> IDLE)
            t0 = time.time()
            http(base, "/api/cylinder/command", {"action": "say", "text": "Wie spät ist es?"})
            m = poll(page, 20, "text_turn", stop=lambda m, t: m["state"] == "IDLE" and not m["turn"] and t > 1.0)
            out["checks"]["text_turn_answered"] = bool(m and m.get("reply"))
            out["checks"]["text_latency_s"] = round(time.time() - t0, 2)
            page.wait_for_timeout(1800)
            # 3) microphone onset: ATTENTIVE -> LISTENING (once-op recording with fake audio)
            http(base, "/api/cylinder/command", {"action": "listen_once"})
            m = poll(page, 3.0, "mic_listen_once", stop=lambda m, t: m["state"] == "LISTENING" and m.get("rec"))
            out["checks"]["attentive_on_onset"] = any(t["context"] == "mic_listen_once" and t["state"] == "ATTENTIVE" for t in out["transitions"])
            out["checks"]["listening_visible"] = any(t["context"] == "mic_listen_once" and t["state"] == "LISTENING" for t in out["transitions"])
            # stop recording/mic cleanly via live pause, then resume
            http(base, "/api/cylinder/config", {"live": False}, "PUT")
            page.wait_for_timeout(1600)
            m = poll(page, 1.0, "live_paused")
            http(base, "/api/cylinder/config", {"live": True, "mic_enabled": True}, "PUT")
            page.wait_for_timeout(1000)
            # 4) inactivity -> RESTING (configured short 45 s)
            http(base, "/api/cylinder/command", {"action": "gesture", "name": "nod"})
            page.wait_for_timeout(500)
            poll(page, args.rest_after + 8, "resting_wait", stop=lambda m, t: m["state"] == "RESTING")
            out["checks"]["resting_after_inactivity"] = "RESTING" in seen
            # 5) interaction wakes from RESTING immediately
            http(base, "/api/cylinder/command", {"action": "gesture", "name": "nod"})
            m = poll(page, 2.0, "wake_from_rest", stop=lambda m, t: m["state"] == "IDLE")
            out["checks"]["wakes_from_resting"] = bool(m and m["state"] == "IDLE")
            page.wait_for_timeout(500)
            final = page.evaluate("()=>{const c=window.__cylinder; const m=c.engine.getMetrics(); return {state:m.state, fps:m.fps, footY:m.footY, drift:m.rootDrift, grounded:m.feetGrounded, motion:m.motionPerSec, rendered:m.rendered, clips:m.clips, avatar:m.avatar, err:c.state.lastError};}")
            out["final_metrics"] = final
            out["page_errors"] = errors[:8]
            out["states_observed"] = seen
            out["checks"]["all_seven_states"] = set(seen) >= {"IDLE", "ATTENTIVE", "LISTENING", "THINKING", "SPEAKING", "REACTING", "RESTING"}
            out["checks"]["feet_grounded"] = abs(final.get("footY") or 0) < 0.01 and abs(final.get("drift") or 0) < 0.005
            out["checks"]["live_motion"] = (final.get("motion") or 0) > 0 and (final.get("fps") or 0) > 20
            out["checks"]["no_page_errors"] = not errors
            out["ok"] = all(v for k, v in out["checks"].items() if isinstance(v, bool))
            browser.close()
    except Exception as exc:
        out["fatal"] = str(exc)[:400]
        out["ok"] = False
    finally:
        try:
            http(base, "/api/cylinder/config", {k: original.get(k) for k in ("avatar", "outfit", "live", "mic_enabled", "voice",
                                                                              "voice_es", "spontaneous", "calibration") if k in original}, "PUT")
        except Exception:
            pass
    (ROOT / args.out).write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"ok": out.get("ok"), "checks": out.get("checks"), "states": out.get("states_observed"),
                      "transitions": out.get("transitions"), "fatal": out.get("fatal")}, ensure_ascii=False, indent=1))
    return 0 if out.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())

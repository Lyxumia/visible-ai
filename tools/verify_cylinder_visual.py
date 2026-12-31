#!/usr/bin/env python3
"""Visual/functional verification of the Cylinder Edition against a running server.

Captures real browser renderings (headless Edge/WebGL, 800x1280) of the
default view, all 8 avatars (including repeated switches), all 13 emotions,
all main gestures and the separated control surface, and writes a JSON report.

Usage:
  VISIBLE_DATA=$(mktemp -d) .venv/bin/python -m uvicorn app.main:app --port 19460 &
  .venv/bin/python tools/verify_cylinder_visual.py --base http://127.0.0.1:19460

For production use the HTTPS base URL of the owner network (no token needed).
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


def http(base, path, payload=None, method=None, timeout=30):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(base + path, data=data, method=method or ("POST" if data is not None else "GET"),
                                 headers={"Content-Type": "application/json"})
    ctx = ssl._create_unverified_context() if base.startswith("https://") else None
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as res:
        return json.loads(res.read())


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--out", default="docs/cylinder_visual_verify.json")
    ap.add_argument("--shots", default="docs/cylinder_visual_verify")
    args = ap.parse_args()
    base = args.base.rstrip("/")
    shots = ROOT / args.shots
    shots.mkdir(parents=True, exist_ok=True)
    out = {"version": "v82", "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
           "method": "Real running server, headless Edge/WebGL 800x1280; screenshots are actual renderings.",
           "limits": ["Headless desktop browser; no physical cylinder/iPhone."],
           "screenshots": [], "avatars": [], "checks": {}, "page_errors": []}
    original = http(base, "/api/cylinder/config").get("config") or {}
    test_cfg = {"avatar": "mateo_busch", "outfit": "alltag", "live": True, "mic_enabled": False,
                "spontaneous": {"enabled": False, "gestures": False, "speech": False, "greeting": False,
                                "rest_after_s": 300, "speech_min_gap_s": 420}}
    try:
        http(base, "/api/cylinder/config", test_cfg, "PUT")
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=EDGE if Path(EDGE).is_file() else None, headless=True,
                                         args=["--use-angle=metal", "--ignore-certificate-errors",
                                               "--autoplay-policy=no-user-gesture-required"])
            page = browser.new_context(viewport={"width": 800, "height": 1280}, ignore_https_errors=True,
                                       service_workers="block").new_page()
            errs = []
            page.on("pageerror", lambda e: errs.append(str(e)[:250]))
            t0 = time.time()
            page.goto(base + "/cylinder", wait_until="domcontentloaded", timeout=60000)
            for _ in range(160):
                page.wait_for_timeout(250)
                m = page.evaluate("()=>window.__cylinder&&window.__cylinder.engine?window.__cylinder.engine.getMetrics():null")
                if m and m.get("modelReady") and m.get("clips", 0) >= 40:
                    break
            out["load_seconds"] = round(time.time() - t0, 2)
            page.wait_for_timeout(1200)
            m = page.evaluate("()=>window.__cylinder.engine.getMetrics()")
            out["checks"].update({"loaded": bool(m.get("modelReady") and m.get("clips", 0) >= 40),
                                  "fps": m.get("fps"), "footY": m.get("footY"), "rootDrift": m.get("rootDrift"),
                                  "feetGrounded": m.get("feetGrounded"), "motionPerSec": m.get("motionPerSec"),
                                  "drawCalls": m.get("drawCalls"), "triangles": m.get("triangles")})
            page.screenshot(path=str(shots / "01_default.png")); out["screenshots"].append(f"{args.shots}/01_default.png")
            page.evaluate('()=>{const e=window.__cylinder.engine; e.setSpontaneous({enabled:false,gestures:false,speech:false,greeting:false}); e.setConversationState("IDLE",{force:true}); e.clearSpeech(); e.blink.next=999; e.blink.t=0; e.debugPlayPose("stand",0.2);}')
            avs = [a["id"] for a in http(base, "/api/cylinder/config")["avatars"]]
            for av in avs + ["mateo_busch", "mark_phillips"]:
                t1 = time.time(); http(base, "/api/cylinder/config", {"avatar": av}, "PUT")
                ok = False
                for _ in range(120):
                    page.wait_for_timeout(150)
                    s = page.evaluate("()=>{const e=window.__cylinder.engine;const m=e.getMetrics();return {av:m.avatar,clips:m.clips,load:e.modelLoading,footY:m.footY,drift:m.rootDrift,grounded:m.feetGrounded,fps:m.fps,tri:m.triangles,calls:m.drawCalls};}")
                    if s["av"] == av and s["clips"] >= 40 and not s["load"]:
                        ok = True; break
                page.wait_for_timeout(350)
                page.evaluate("()=>{const e=window.__cylinder.engine; e.blink.next=999; e.blink.t=0;}"); page.wait_for_timeout(80)
                shot = f"02_avatar_{av}.png"; page.screenshot(path=str(shots / shot))
                row = dict(s, ok=ok, switch_s=round(time.time() - t1, 2), shot=f"{args.shots}/{shot}")
                out["avatars"].append(row); out["screenshots"].append(row["shot"])
            out["checks"]["all_avatar_switches_ok"] = all(x["ok"] for x in out["avatars"])
            out["checks"]["all_feet_grounded"] = all(x.get("grounded") for x in out["avatars"])
            out["checks"]["all_no_drift"] = all(abs(x.get("drift") or 0) < 0.005 for x in out["avatars"])
            http(base, "/api/cylinder/config", {"avatar": "mateo_busch"}, "PUT")
            for _ in range(100):
                page.wait_for_timeout(150)
                if page.evaluate('()=>{const e=window.__cylinder.engine;return e.getMetrics().avatar==="mateo_busch"&&!e.modelLoading}'):
                    break
            page.evaluate('()=>{const e=window.__cylinder.engine; e.debugPlayPose("stand",0.2); e.blink.next=999; e.blink.t=0;}')
            for key in ["neutral", "freundlich", "froehlich", "interessiert", "aufmerksam", "nachdenklich", "ueberrascht", "verlegen", "traurig", "genervt", "veraergert", "muede", "zuneigung"]:
                page.evaluate("(x)=>{const e=window.__cylinder.engine; e.setEmotion(x); e.blink.next=999; e.blink.t=0;}", key)
                page.wait_for_timeout(1400)
                page.evaluate("()=>{const e=window.__cylinder.engine; e.blink.next=999; e.blink.t=0;}"); page.wait_for_timeout(80)
                page.screenshot(path=str(shots / f"03_emotion_{key}.png"))
            out["screenshots"].append(f"{args.shots}/03_emotion_*.png")
            page.evaluate('()=>{const e=window.__cylinder.engine; e.setEmotion("neutral");}')
            for g in ["nod", "shake", "shrug", "hands_hips", "stretch", "greet", "hands_together", "arms_crossed", "think", "laugh", "sad", "annoyed", "angry", "surprised", "wave", "warm_wave"]:
                page.evaluate("(g)=>{const e=window.__cylinder.engine; e.clearSpeech(); e.setConversationState('IDLE',{force:true}); e.playGesture(g);}", g)
                page.wait_for_timeout(900)
                page.screenshot(path=str(shots / f"04_gesture_{g}.png")); page.wait_for_timeout(100)
            out["screenshots"].append(f"{args.shots}/04_gesture_*.png")
            cp = browser.new_context(viewport={"width": 1100, "height": 900}, ignore_https_errors=True, service_workers="block").new_page()
            cp.goto(base + "/cylinder/control", wait_until="domcontentloaded"); cp.wait_for_timeout(1700)
            cp.screenshot(path=str(shots / "05_control_surface.png"), full_page=True)
            out["screenshots"].append(f"{args.shots}/05_control_surface.png")
            out["control_title"] = cp.inner_text("#statusTitle")
            out["page_errors"] = errs[:8]
            browser.close()
    except Exception as exc:
        out["fatal"] = str(exc)[:400]
    finally:
        try:
            http(base, "/api/cylinder/config", {k: original.get(k) for k in ("avatar", "outfit", "live", "mic_enabled", "voice", "voice_es", "spontaneous", "calibration") if k in original}, "PUT")
        except Exception:
            pass
    out["ok"] = bool(not out.get("fatal") and not out.get("page_errors") and out["checks"].get("loaded")
                     and out["checks"].get("all_avatar_switches_ok") and out["checks"].get("all_feet_grounded")
                     and out["checks"].get("all_no_drift"))
    (ROOT / args.out).write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"ok": out["ok"], "checks": out["checks"], "page_errors": out.get("page_errors"), "fatal": out.get("fatal")}, ensure_ascii=False, indent=1))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

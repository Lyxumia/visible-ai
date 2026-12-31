#!/usr/bin/env python3
"""v83 production verification on Spooky (real deployed mateo-v83, HTTPS owner network).

Checks health/routes, voice preview, private mode + basis/nude gating and per-avatar
outfit persistence in the real control UI + real display page, and restores the original
cylinder configuration afterwards. Never touches data/config.json or secrets.

Usage: .venv/bin/python tools/verify_cylinder_v83_prod.py --base https://... --out docs/cylinder_v84/production_verify.json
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


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="https://macbook-air-von-marco.tail3f381d.ts.net:8443")
    ap.add_argument("--out", default="docs/cylinder_v84/production_verify.json")
    args = ap.parse_args()
    base = args.base.rstrip("/")
    ctx = ssl._create_unverified_context() if base.startswith("https://") else None

    def http(path, payload=None, method=None, timeout=60):
        data = json.dumps(payload).encode() if payload is not None else None
        req = urllib.request.Request(base + path, data=data, method=method or ("POST" if data is not None else "GET"),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
            return json.loads(r.read())

    def http_status(path):
        try:
            req = urllib.request.Request(base + path)
            with urllib.request.urlopen(req, timeout=30, context=ctx) as r:
                return r.status, len(r.read())
        except Exception as exc:
            return 0, str(exc)

    out = {"version": "v84", "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
           "base": "Spooky production (HTTPS owner network)", "checks": {}, "steps": [], "errors": [],
           "limits": ["Headless Edge on Mac against real Spooky service; no physical cylinder/iPhone."]}
    health = http("/api/health")
    out["health"] = {"status": health.get("status"), "web_build": health.get("web_build")}
    out["checks"]["web_build_v84"] = health.get("web_build") == "mateo-v84"
    out["checks"]["cylinder_route"] = http_status("/cylinder")[0] == 200
    out["checks"]["control_route"] = http_status("/cylinder/control")[0] == 200
    st = http("/api/cylinder/config")
    orig = json.loads(json.dumps(st["config"]))
    out["original_config"] = {k: orig.get(k) for k in ("avatar", "outfit", "private_mode", "outfits_by_avatar", "voice", "voice_es", "live", "mic_enabled")}
    out["checks"]["outfits_all_four"] = [o["id"] for o in st.get("outfits", [])] == ["alltag", "sport", "basis", "nude"]
    out["checks"]["outfits_by_avatar_present"] = bool(st.get("outfits_by_avatar", {}).get("mateo_busch"))
    try:
        prev_de = http("/api/cylinder/voice/preview", {"sample": "greeting", "lang": "de", "avatar": "mateo_busch", "emotion": "calm"})
        prev_es = http("/api/cylinder/voice/preview", {"sample": "spanish", "lang": "es", "avatar": "mateo_busch", "emotion": "playful"})
        u_de = prev_de["url"] if prev_de["url"].startswith("http") else base + prev_de["url"]
        u_es = prev_es["url"] if prev_es["url"].startswith("http") else base + prev_es["url"]
        with urllib.request.urlopen(u_de, timeout=30, context=ctx) as r:
            b_de = len(r.read())
        with urllib.request.urlopen(u_es, timeout=30, context=ctx) as r:
            b_es = len(r.read())
        out["preview"] = {"de": {"tts_ms": prev_de.get("tts_ms"), "duration": prev_de.get("duration"), "bytes": b_de, "voice": prev_de.get("voice")},
                          "es": {"tts_ms": prev_es.get("tts_ms"), "duration": prev_es.get("duration"), "bytes": b_es, "voice": prev_es.get("voice")}}
        out["checks"]["voice_preview_de_ok"] = b_de > 10000 and prev_de.get("duration", 0) > 1
        out["checks"]["voice_preview_es_ok"] = b_es > 10000 and prev_es.get("duration", 0) > 1
    except Exception as exc:
        out["errors"].append("preview: " + str(exc))
        out["checks"]["voice_preview_de_ok"] = False
        out["checks"]["voice_preview_es_ok"] = False
    try:
        # start from clean public state for the UI test
        http("/api/cylinder/config", {"avatar": "mateo_busch", "outfit": "alltag", "private_mode": False, "live": True,
                                      "mic_enabled": False, "spontaneous": {"enabled": False, "gestures": False, "speech": False, "greeting": False}, "activity": {"level": "normal", "schedule_enabled": False}}, "PUT")
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=EDGE if Path(EDGE).is_file() else None, headless=True,
                                         args=["--use-angle=metal", "--ignore-certificate-errors", "--autoplay-policy=no-user-gesture-required"])
            context = browser.new_context(viewport={"width": 800, "height": 1280}, ignore_https_errors=True, service_workers="block")
            disp = context.new_page()
            errs = []
            frames = []
            disp.on("pageerror", lambda e: errs.append("disp:" + str(e)[:250]))
            disp.on("websocket", lambda ws: ws.on("framesent", lambda p: frames.append(p)))
            disp.goto(base + "/cylinder", wait_until="domcontentloaded", timeout=90000)
            for _ in range(200):
                disp.wait_for_timeout(250)
                m = disp.evaluate("()=>{const e=window.__cylinder&&window.__cylinder.engine; const m=e&&e.getMetrics?e.getMetrics():null; return m?{ready:m.modelReady,clips:m.clips,av:m.avatar,of:m.outfit}:null;}")
                if m and m.get("ready") and m.get("clips", 0) >= 40:
                    break
            disp.wait_for_timeout(700)
            disp.evaluate("()=>{window.__engRef=window.__cylinder.engine; window.__cam=window.__cylinder.engine.camera.position.toArray();}")
            ctl = context.new_page(); ctl.set_viewport_size({"width": 1080, "height": 1500})
            ctl.on("pageerror", lambda e: errs.append("ctl:" + str(e)[:250]))
            ctl.goto(base + "/cylinder/control", wait_until="domcontentloaded", timeout=60000)
            ctl.wait_for_timeout(1500)
            out["checks"]["control_private_off_disables_basis_nude"] = ctl.evaluate("()=>Array.from(document.getElementById('outfitSelect').options).filter(o=>o.disabled).map(o=>o.value)") == ["basis", "nude"]
            ctl.click("#privateToggle"); ctl.wait_for_timeout(1500)
            out["checks"]["control_private_on"] = http("/api/cylinder/config")["config"]["private_mode"] is True
            out["checks"]["set_private_ws_sent"] = any("set_private" in str(f) for f in frames)
            out["checks"]["control_private_on_enables_all"] = ctl.evaluate("()=>Array.from(document.getElementById('outfitSelect').options).filter(o=>o.disabled).length") == 0
            def wait_outfit(av, of):
                for _ in range(100):
                    disp.wait_for_timeout(200)
                    m = disp.evaluate("()=>window.__cylinder.engine.getMetrics()")
                    if m.get("avatar") == av and m.get("outfit") == of and not m.get("modelLoading") and m.get("clips", 0) >= 40:
                        return m
                return m
            ctl.select_option("#outfitSelect", "basis")
            m = wait_outfit("mateo_busch", "basis")
            out["checks"]["basis_applied_live"] = m.get("outfit") == "basis"
            out["checks"]["same_engine_object"] = disp.evaluate("()=>window.__cylinder.engine===window.__engRef")
            out["checks"]["camera_unchanged"] = disp.evaluate("()=>{const a=window.__cylinder.engine.camera.position.toArray(),b=window.__cam; return Math.max(...a.map((v,i)=>Math.abs(v-b[i])))<1e-6;}")
            ctl.select_option("#outfitSelect", "nude")
            m = wait_outfit("mateo_busch", "nude")
            out["checks"]["nude_applied_live"] = m.get("outfit") == "nude"
            ctl.select_option("#avatarSelect", "mark_phillips")
            m = wait_outfit("mark_phillips", "alltag")
            out["checks"]["avatar_switch_consistent"] = m.get("outfit") == "alltag"
            ctl.select_option("#outfitSelect", "sport")
            m = wait_outfit("mark_phillips", "sport")
            out["checks"]["mark_sport_applied"] = m.get("outfit") == "sport"
            ctl.select_option("#avatarSelect", "mateo_busch")
            m = wait_outfit("mateo_busch", "nude")
            out["checks"]["mateo_nude_persisted"] = m.get("outfit") == "nude"
            ctl.click("#privateToggle"); ctl.wait_for_timeout(1500)
            m = wait_outfit("mateo_busch", "alltag")
            out["checks"]["private_off_fallback_alltag"] = m.get("outfit") == "alltag"
            cfg_now = http("/api/cylinder/config")["config"]
            out["checks"]["stored_map_kept"] = cfg_now["outfits_by_avatar"].get("mateo_busch") == "nude" and cfg_now["outfits_by_avatar"].get("mark_phillips") == "sport"
            ctl.click("#privateToggle"); ctl.wait_for_timeout(1500)
            m = wait_outfit("mateo_busch", "nude")
            out["checks"]["private_on_restores_nude"] = m.get("outfit") == "nude"
            # v84 activity level/schedule/private-activity gating
            out["checks"]["control_activity_ui"] = ctl.evaluate("()=>!!document.getElementById('activityLevel') && document.getElementById('activityLevel').options.length===4 && !!document.getElementById('activityScheduleEnabled') && !!document.getElementById('schStart0') && !!document.getElementById('schEnd3')")
            ctl.select_option("#activityLevel", "lebhaft"); ctl.wait_for_timeout(1800)
            out["checks"]["activity_level_applied"] = disp.evaluate("()=>window.__cylinder.engine.getMetrics().activityLevel") == "lebhaft"
            sched=[{"start":"07:00","end":"09:00","level":"ruhig"},{"start":"09:00","end":"18:00","level":"normal"},{"start":"18:00","end":"22:00","level":"ruhig"},{"start":"22:00","end":"07:00","level":"nacht"}]
            http("/api/cylinder/config", {"activity": {"level": "normal", "schedule_enabled": True, "schedule": sched}}, "PUT"); ctl.wait_for_timeout(1800)
            lv_night = disp.evaluate("()=>window.__cylinder.engine.debugSetActivityMinutes(23*60)")
            lv_ruhig = disp.evaluate("()=>window.__cylinder.engine.debugSetActivityMinutes(8*60)")
            out["checks"]["schedule_night_ruhig"] = lv_night == "nacht" and lv_ruhig == "ruhig"
            http("/api/cylinder/config", {"avatar": "mateo_busch", "outfit": "alltag", "private_mode": False, "live": True, "mic_enabled": False, "activity": {"level": "normal", "schedule_enabled": False, "schedule": sched}}, "PUT"); ctl.wait_for_timeout(2000)
            out["checks"]["private_activity_blocked_normal"] = disp.evaluate("()=>window.__cylinder.engine.debugStartActivity('private_rest')") is False
            # voice preview via control UI
            ctl.select_option("#voiceSample", "greeting")
            ctl.click("#previewBtn")
            info = ""
            for _ in range(100):
                ctl.wait_for_timeout(150)
                info = ctl.evaluate("()=>document.getElementById('previewInfo').textContent")
                if "Hörprobe:" in info:
                    break
            out["control_preview_info"] = info
            out["checks"]["control_preview_played"] = "Hörprobe:" in info and "ms Synthese" in info
            ctl.screenshot(path=str(ROOT / "docs/cylinder_v84/production_control.png"), full_page=True)
            out["page_errors"] = errs
            out["checks"]["no_page_errors"] = not errs
            browser.close()
    finally:
        try:
            restore = {k: orig[k] for k in ("avatar", "outfit", "private_mode", "outfits_by_avatar", "voice", "voice_es",
                                            "live", "mic_enabled", "spontaneous", "calibration", "activity") if k in orig}
            http("/api/cylinder/config", restore, "PUT")
            after = http("/api/cylinder/config")["config"]
            out["restored"] = {k: after.get(k) for k in ("avatar", "outfit", "private_mode", "outfits_by_avatar")}
            out["checks"]["restored_original"] = all(after.get(k) == orig.get(k) for k in ("avatar", "outfit", "private_mode", "outfits_by_avatar", "voice", "voice_es"))
        except Exception as exc:
            out["errors"].append("restore: " + str(exc))
    out["ok"] = all(v for k, v in out["checks"].items() if isinstance(v, bool))
    p = ROOT / args.out
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"ok": out["ok"], "checks": out["checks"], "preview": out.get("preview"), "errors": out["errors"]}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

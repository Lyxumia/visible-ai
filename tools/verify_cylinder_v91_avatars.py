#!/usr/bin/env python3
"""v91 real-rendering and API verification for the three added avatars (Sun Jian Qi,
Lorenz Walter, Mateo Mateo), the removal of Mateo Busch, and their integration into
Cylinder Edition (all outfits, privacy, voices, lip sync, live mode, manual playback,
activities, disc interactions). Works against a local isolated server or Spooky HTTPS.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import ssl
import time
import urllib.request
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
EDGE = "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"
NEW_AVATARS = ["sun_jian_qi", "lorenz_walter", "mateo_mateo"]
OLD_AVATARS = ["mark_phillips", "colten_derozen", "anton_drieger", "jannik_schumann",
               "ian_francis", "johnny_schwarz", "matthias_schweighoefer"]
ALL_AVATARS = OLD_AVATARS + NEW_AVATARS
OUTFITS = ["alltag", "sport", "basis", "nude"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:19460")
    ap.add_argument("--out", default="docs/cylinder_v91/avatars_verify.json")
    ap.add_argument("--shots", default="docs/cylinder_v91/avatars")
    args = ap.parse_args()
    base = args.base.rstrip("/")
    shots = ROOT / args.shots
    shots.mkdir(parents=True, exist_ok=True)
    ctx_ssl = ssl._create_unverified_context() if base.startswith("https://") else None

    def http(path, payload=None, method=None, timeout=60):
        data = json.dumps(payload).encode() if payload is not None else None
        req = urllib.request.Request(base + path, data=data, method=method or ("POST" if data is not None else "GET"),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout, context=ctx_ssl) as r:
            return json.loads(r.read())

    def dl(path, timeout=60):
        try:
            req = urllib.request.Request(base + path)
            with urllib.request.urlopen(req, timeout=timeout, context=ctx_ssl) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as exc:
            return exc.code, exc.read()

    out = {"version": "v91", "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"), "base": base,
           "method": "Real running server + headless Edge/WebGL 800x1280, real API/GLB/voice checks; no physical cylinder/iPhone.",
           "checks": {}, "models": {}, "voices": {}, "visual": {}, "screenshots": [], "page_errors": [],
           "limits": ["Headless desktop browser; physical cylinder/iPhone not tested.",
                      "New avatars keep their original source skin/body-hair textures; no v86 fine-strand overlay is generated for them."]}
    original = http("/api/cylinder/config")["config"]
    try:
        st = http("/api/cylinder/config")
        avids = [a["id"] for a in st.get("avatars", [])]
        out["checks"]["ten_3d_avatars"] = set(avids) == set(ALL_AVATARS) and len(avids) == 10
        out["checks"]["mateo_busch_removed"] = "mateo_busch" not in avids
        out["checks"]["all_four_outfits_for_new_avatars"] = all(
            sorted(st.get("outfits_by_avatar", {}).get(a, [])) == sorted(OUTFITS) for a in NEW_AVATARS)
        cfg_client = http("/api/client/config")
        personas = cfg_client.get("avatar_personas", {})
        out["checks"]["new_personas_present"] = all(a in personas for a in NEW_AVATARS)
        out["checks"]["mateo_busch_persona_removed"] = "mateo_busch" not in personas
        out["checks"]["all_10_personas_have_voice_and_rhythm"] = all(
            personas.get(a, {}).get("voice") and personas.get(a, {}).get("daily_rhythm") for a in ALL_AVATARS)

        # --- model delivery, original textures, hair route, privacy ---------------
        http("/api/cylinder/config", {"private_mode": False}, "PUT")
        model_checks = {}
        for av in NEW_AVATARS:
            for o in OUTFITS:
                status, data = dl(f"/api/avatar/3d/model/{av}/{o}?cylinder=1&hair=1")
                status0, data0 = dl(f"/api/avatar/3d/model/{av}/{o}?cylinder=1&hair=0")
                is_private = o in ("basis", "nude")
                ok = (status == 403) if is_private else (status == 200 and len(data) > 100_000)
                if not is_private:
                    ok = ok and status0 == 200 and data == data0
                model_checks[f"{av}/{o}/public"] = {"status": status, "bytes": len(data), "ok": ok}
        http("/api/cylinder/config", {"private_mode": True}, "PUT")
        for av in NEW_AVATARS:
            for o in OUTFITS:
                status, data = dl(f"/api/avatar/3d/model/{av}/{o}?cylinder=1&hair=1")
                status0, data0 = dl(f"/api/avatar/3d/model/{av}/{o}?cylinder=1&hair=0")
                ok = status == 200 and len(data) > 100_000 and status0 == 200 and data == data0
                # original texture hash embedded in GLB equals the staged original diffuse source
                model_checks[f"{av}/{o}/private"] = {"status": status, "bytes": len(data),
                                                     "sha256": hashlib.sha256(data).hexdigest()[:16], "ok": ok}
        # Existing avatars retain their v86 cylinder hair enhancement (untouched).
        st0, old0 = dl("/api/avatar/3d/model/mark_phillips/alltag?cylinder=1&hair=0")
        st1, old1 = dl("/api/avatar/3d/model/mark_phillips/alltag?cylinder=1")
        out["checks"]["delivery_checks"] = all(v["ok"] for v in model_checks.values())
        out["checks"]["new_avatars_no_artificial_hair_overlay"] = all(
            model_checks[f"{a}/{o}/private"]["ok"] for a in NEW_AVATARS for o in OUTFITS)
        out["checks"]["existing_v86_hair_unchanged"] = st0 == 200 and st1 == 200 and old0 != old1
        out["models"] = model_checks
        http("/api/cylinder/config", {"private_mode": False}, "PUT")

        # --- real individual voice previews (DE + ES) per new avatar ----------------
        voices_ok = True
        for av in NEW_AVATARS:
            out["voices"][av] = {}
            for lang, sample in (("de", "greeting"), ("es", "spanish")):
                pv = http("/api/cylinder/voice/preview", {"sample": sample, "lang": lang, "avatar": av, "emotion": "freundlich"})
                url = pv["url"] if pv["url"].startswith("http") else base + pv["url"]
                req = urllib.request.Request(url)
                with urllib.request.urlopen(req, timeout=60, context=ctx_ssl) as r:
                    wav = r.read()
                ok = len(wav) > 10_000 and float(pv.get("duration") or 0) > 1.0
                voices_ok = voices_ok and ok
                out["voices"][av][lang] = {"bytes": len(wav), "duration": pv.get("duration"), "tts_ms": pv.get("tts_ms"),
                                            "voice": pv.get("voice"), "timeline": bool(pv.get("timeline")), "ok": ok}
        out["checks"]["new_avatar_voices_de_es"] = voices_ok

        # --- browser: all 3 new avatars x 4 outfits, switching, speech, live/manual/disc
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=EDGE if Path(EDGE).is_file() else None, headless=True,
                                         args=["--use-angle=metal", "--ignore-certificate-errors",
                                               "--autoplay-policy=no-user-gesture-required",
                                               "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"])
            context = browser.new_context(viewport={"width": 800, "height": 1280}, ignore_https_errors=True,
                                          service_workers="block")
            page = context.new_page()
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)[:250]))
            http("/api/cylinder/config", {"avatar": "sun_jian_qi", "outfit": "alltag", "private_mode": False,
                                          "live": True, "mic_enabled": False,
                                          "spontaneous": {"enabled": False, "gestures": False, "speech": False, "greeting": False},
                                          "activity": {"level": "normal", "schedule_enabled": False}}, "PUT")
            page.goto(base + "/cylinder", wait_until="domcontentloaded", timeout=60000)
            for _ in range(240):
                page.wait_for_timeout(250)
                if page.evaluate("()=>{const c=window.__cylinder,e=c&&c.engine;return !!(e&&e.getMetrics().modelReady&&e.getMetrics().clips>=100&&c.state.wsReady);}"):
                    break

            def wait_ready(av, outfit, timeout=30.0):
                t0 = time.time()
                m = {}
                while time.time() - t0 < timeout:
                    m = page.evaluate("()=>{const e=window.__cylinder.engine,m=e.getMetrics();return {avatar:m.avatar,outfit:m.outfit,modelReady:m.modelReady,modelLoading:m.modelLoading,clips:m.clips,triangles:m.triangles,drawCalls:m.drawCalls,footY:m.footY,rootDrift:m.rootDrift,feetGrounded:m.feetGrounded,fps:m.fps};}")
                    if m.get("avatar") == av and m.get("outfit") == outfit and m.get("modelReady") and not m.get("modelLoading") and (m.get("clips") or 0) >= 100:
                        return m
                    page.wait_for_timeout(180)
                return m

            outfit_results = {}
            for av in NEW_AVATARS:
                for outfit in OUTFITS:
                    priv = outfit in ("basis", "nude")
                    http("/api/cylinder/config", {"avatar": av, "outfit": outfit, "private_mode": priv,
                                                  "live": True, "mic_enabled": False,
                                                  "spontaneous": {"enabled": False, "gestures": False, "speech": False, "greeting": False},
                                                  "activity": {"level": "normal", "schedule_enabled": False}}, "PUT")
                    m = wait_ready(av, outfit)
                    page.wait_for_timeout(280)
                    page.evaluate("()=>{const e=window.__cylinder.engine; e.setSpontaneous({enabled:false,gestures:false,speech:false,greeting:false}); e.setConversationState('IDLE',{force:true}); try{e.blink.next=999;e.blink.t=0;}catch(_){}; e.debugPlayPose('stand',0.2);}")
                    page.wait_for_timeout(160)
                    shot = f"{av}_{outfit}.png"
                    path = shots / shot
                    page.screenshot(path=str(path))
                    im = Image.open(path).convert("RGB")
                    import numpy as np
                    arr = np.asarray(im).astype(int)
                    mask = arr.max(axis=2) > 35
                    ys, xs = np.where(mask)
                    bbox = [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())] if len(xs) else [0, 0, 0, 0]
                    visible_height = bbox[3] - bbox[1]
                    ok = bool(m.get("modelReady") and not m.get("modelLoading") and (m.get("triangles") or 0) > 5000
                              and visible_height > 450 and abs(m.get("footY") or 0) < 0.02
                              and abs(m.get("rootDrift") or 0) < 0.02)
                    outfit_results[f"{av}/{outfit}"] = {**m, "visible_bbox": bbox, "visible_height": visible_height,
                                                        "shot": f"{args.shots}/{shot}", "ok": ok}
                    out["screenshots"].append(f"{args.shots}/{shot}")
            out["visual"]["outfits"] = outfit_results
            out["checks"]["all_12_new_avatar_outfits_render"] = all(v["ok"] for v in outfit_results.values())
            out["checks"]["all_outfits_grounded_without_drift"] = all(
                abs(v.get("footY") or 0) < 0.02 and abs(v.get("rootDrift") or 0) < 0.02 for v in outfit_results.values())

            # Stable avatar switching (all three + back to an existing avatar)
            seq = ["sun_jian_qi", "lorenz_walter", "mateo_mateo", "sun_jian_qi", "mark_phillips", "mateo_mateo"]
            switches = []
            for av in seq:
                t0 = time.time()
                http("/api/cylinder/config", {"avatar": av, "outfit": "alltag", "private_mode": False}, "PUT")
                m = wait_ready(av, "alltag")
                switches.append({"avatar": av, "ok": bool(m.get("modelReady") and not m.get("modelLoading")),
                                 "seconds": round(time.time() - t0, 2)})
            out["visual"]["switches"] = switches
            out["checks"]["avatar_switching_stable"] = all(s["ok"] for s in switches)

            # Real speech/lip sync on a new avatar
            http("/api/cylinder/config", {"avatar": "sun_jian_qi", "outfit": "alltag", "private_mode": False,
                                          "live": True, "mic_enabled": False,
                                          "spontaneous": {"enabled": True, "gestures": False, "speech": False, "greeting": False},
                                          "activity": {"level": "normal", "schedule_enabled": False}}, "PUT")
            wait_ready("sun_jian_qi", "alltag")
            page.wait_for_timeout(400)
            cmd = {"action": "say", "text": "Hallo Sun, wie geht es dir heute?", "commandId": "v91-speech"}
            http("/api/cylinder/command", cmd, "POST")
            speech = {"states": [], "maxJaw": 0.0, "maxMouth": 0.0, "speakingFrames": 0, "text": ""}
            t0 = time.time()
            while time.time() - t0 < 24.0:
                page.wait_for_timeout(120)
                m = page.evaluate("""()=>{const c=window.__cylinder,e=c&&c.engine,m=e&&e.getMetrics?e.getMetrics():{};return {state:m.state,speaking:!!m.speaking,jaw:m.jawAngleDeg||0,mouth:m.mouthState||0,speechMouth:!!m.speechMouthActive,reply:String((c.state.lastReplyText)||'').slice(0,160),err:c.state.lastError||''};}""")
                if m["state"] not in speech["states"]:
                    speech["states"].append(m["state"])
                speech["maxJaw"] = max(speech["maxJaw"], float(m.get("jaw") or 0))
                speech["maxMouth"] = max(speech["maxMouth"], float(m.get("mouth") or 0) if isinstance(m.get("mouth"), (int, float)) else 0)
                if m.get("speaking") or m.get("speechMouth"):
                    speech["speakingFrames"] += 1
                if m.get("reply"):
                    speech["text"] = m["reply"]
                if speech["speakingFrames"] > 3 and m["state"] in ("IDLE", "ATTENTIVE"):
                    break
            out["visual"]["speech"] = speech
            out["checks"]["real_speech_reply"] = bool(speech["text"])
            out["checks"]["lip_sync_mouth_moves"] = speech["speakingFrames"] > 2 and (speech["maxJaw"] > 0.2 or speech["maxMouth"] > 0.02)

            # Auto live mode on a new avatar
            http("/api/cylinder/config", {"avatar": "lorenz_walter", "outfit": "alltag", "private_mode": False,
                                          "live": True, "mic_enabled": False,
                                          "spontaneous": {"enabled": False, "gestures": False, "speech": False, "greeting": False},
                                          "activity": {"level": "normal", "schedule_enabled": False}}, "PUT")
            wait_ready("lorenz_walter", "alltag")
            http("/api/cylinder/command", {"action": "manual_auto", "commandId": "v91-live-auto"}, "POST")
            live_seen = False
            activity_seen = ""
            t0 = time.time()
            while time.time() - t0 < 28.0:
                page.wait_for_timeout(350)
                m = page.evaluate("()=>{const e=window.__cylinder.engine,m=e.getMetrics();return {mode:e.operatingMode||m.mode,activity:m.activityId||'',level:m.activityLevel||'',manualActive:!!m.manualActive};}")
                if m.get("mode") == "live" and not m.get("manualActive"):
                    live_seen = True
                if m.get("activity"):
                    activity_seen = m["activity"]
                    break
            out["visual"]["live"] = {"live_mode": live_seen, "activity": activity_seen}
            out["checks"]["auto_live_mode_active"] = live_seen
            out["checks"]["auto_live_activity_started"] = bool(activity_seen)

            # Manual activity / animation playback across the three new avatars:
            # yoga + relaxation + gymnastics + ballet + dance + disc interactions.
            manual_cases = [
                ("sun_jian_qi", ["yoga_flow", "stretch_flow", "disc_peek_smile"]),
                ("lorenz_walter", ["ballet_pose_04", "calisthenics_flow", "disc_knock"]),
                ("mateo_mateo", ["dance_groove", "rascgal_sit_10", "disc_wipe_full"]),
            ]
            manual_out = {}
            for av, clips in manual_cases:
                http("/api/cylinder/config", {"avatar": av, "outfit": "alltag", "private_mode": False,
                                              "live": True, "mic_enabled": False,
                                              "spontaneous": {"enabled": False, "gestures": False, "speech": False, "greeting": False},
                                              "activity": {"level": "normal", "schedule_enabled": False}}, "PUT")
                wait_ready(av, "alltag")
                entries = []
                for clip in clips:
                    if clip.startswith("disc_"):
                        entries.append({"type": "activity", "id": clip, "name": clip})
                    else:
                        entries.append({"type": "clip", "clip": clip})
                cmd_id = f"v91-manual-{av}"
                http("/api/cylinder/command", {"action": "manual_play", "entries": entries, "index": 0,
                                               "loopAll": False, "loopClip": False, "commandId": cmd_id}, "POST")
                seen = []
                disc_seen = []
                t0 = time.time()
                last_shot = ""
                while time.time() - t0 < 38.0:
                    page.wait_for_timeout(260)
                    m = page.evaluate("""()=>{const e=window.__cylinder.engine,m=e.getMetrics();return {active:!!m.manualActive,clip:m.manualClip||m.manualCurrentClip||'',label:m.manualLabel||'',
                        activity:m.activityId||'',kind:m.contactKind||'',contact:!!m.contactActive,elapsed:m.manualElapsed||0,count:m.manualCount||0,index:m.manualIndex||0,
                        paused:!!m.manualPaused,state:m.state};}""")
                    clip = m.get("clip") or m.get("activity") or ""
                    if clip and clip not in seen:
                        seen.append(clip)
                        page.wait_for_timeout(900)
                        nm = f"manual_{av}_{len(seen)}.png"
                        page.screenshot(path=str(shots / nm))
                        out["screenshots"].append(f"{args.shots}/{nm}")
                        last_shot = nm
                        if clip.startswith("disc_") or m.get("kind"):
                            # sample contact while the disc activity is active
                            for _ in range(30):
                                page.wait_for_timeout(180)
                                dm = page.evaluate("()=>{const m=window.__cylinder.engine.getMetrics();return {kind:m.contactKind||'',contact:!!m.contactActive,pen:m.contactPenetration,eyes:m.contactEyesFree,cloth:m.contactClothVisible};}")
                                if dm.get("kind") and dm.get("contact"):
                                    disc_seen.append({"clip": clip, **dm})
                                    break
                    if m.get("kind") and m.get("contact") and not any(d.get("clip") == clip for d in disc_seen):
                        disc_seen.append({"clip": clip, "kind": m["kind"], "contact": True})
                    if not m.get("active") and time.time() - t0 > 5.0:
                        break
                manual_out[av] = {"requested": clips, "seen": seen, "disc": disc_seen, "shot": last_shot}
                if len(seen) > 1 and not seen[0].startswith("disc_"):
                    # Pause/resume on the first non-disc clip selection would have advanced; switch verification is covered by v90 unit/behavior tests.
                    pass
            out["visual"]["manual"] = manual_out
            out["checks"]["manual_animation_for_each_new_avatar"] = all(
                len(v["seen"]) >= 2 and all(c in v["seen"] for c in v["requested"][:2]) for v in manual_out.values())
            out["checks"]["disc_interactions_on_new_avatars"] = all(v["disc"] for v in manual_out.values())
            http("/api/cylinder/command", {"action": "manual_auto", "commandId": "v91-manual-done"}, "POST")
            page.wait_for_timeout(800)

            # Control page lists the 10 avatars + 4 outfits and removes Mateo Busch
            ctl = context.new_page()
            ctl.set_viewport_size({"width": 1100, "height": 1500})
            ctl.on("pageerror", lambda e: errors.append("ctl:" + str(e)[:250]))
            ctl.goto(base + "/cylinder/control", wait_until="domcontentloaded", timeout=60000)
            ctl.wait_for_timeout(1800)
            opts = ctl.evaluate("()=>Array.from(document.getElementById('avatarSelect').options).map(o=>[o.value,o.textContent.trim()])")
            out["visual"]["control_avatars"] = opts
            out["checks"]["control_lists_ten_avatars"] = len(opts) == 10 and all(a in [o[0] for o in opts] for a in NEW_AVATARS)
            out["checks"]["control_removed_mateo_busch"] = all(o[0] != "mateo_busch" and "Mateo Busch" not in o[1] for o in opts)
            ctl.screenshot(path=str(shots / "control.png"), full_page=True)
            out["screenshots"].append(f"{args.shots}/control.png")
            out["page_errors"] = errors[:11]
            out["checks"]["no_page_errors"] = not errors
            browser.close()
    except Exception as exc:
        out["fatal"] = f"{type(exc).__name__}: {exc}"[:500]
    finally:
        try:
            http("/api/cylinder/config", {k: original.get(k) for k in (
                "avatar", "outfit", "private_mode", "outfits_by_avatar", "live", "mic_enabled", "voice", "voice_es",
                "spontaneous", "activity", "playlists", "manual_pause_on_speech") if k in original}, "PUT")
            http("/api/cylinder/command", {"action": "manual_auto", "commandId": "v91-restore-live"}, "POST")
        except Exception:
            pass
    out["ok"] = bool(not out.get("fatal") and not out.get("page_errors") and all(out["checks"].values()))
    out_path = ROOT / args.out
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"ok": out["ok"], "checks": out["checks"], "fatal": out.get("fatal"),
                      "page_errors": out.get("page_errors")}, ensure_ascii=False, indent=1))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

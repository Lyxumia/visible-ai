#!/usr/bin/env python3
"""v90 production verification on Spooky (real deployed mateo-v90, HTTPS owner network).

Checks health/routes, v90 catalog/hair assets, voice preview, private mode + basis/nude
gating, per-avatar outfit persistence, manual animation library/queue/playlist/private
gating in the real control UI + real display page, and restores the original cylinder
configuration afterwards. Never touches data/config.json or secrets.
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
    ap.add_argument("--out", default="docs/cylinder_v90/production_verify.json")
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

    def dl(path):
        req = urllib.request.Request(base + path)
        with urllib.request.urlopen(req, timeout=60, context=ctx) as r:
            return r.status, r.read()

    out = {"version": "v90", "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
           "base": "Spooky production (HTTPS owner network)", "checks": {}, "steps": [], "errors": [],
           "limits": ["Headless Edge on Mac against real Spooky service; no physical cylinder/iPhone."]}
    health = http("/api/health")
    out["health"] = {"status": health.get("status"), "web_build": health.get("web_build")}
    out["checks"]["web_build_v90"] = health.get("web_build") == "mateo-v90"
    out["checks"]["cylinder_route"] = http_status("/cylinder")[0] == 200
    out["checks"]["control_route"] = http_status("/cylinder/control")[0] == 200
    st = http("/api/cylinder/config")
    orig = json.loads(json.dumps(st["config"]))
    out["original_config"] = {k: orig.get(k) for k in ("avatar", "outfit", "private_mode", "outfits_by_avatar", "voice", "voice_es", "live", "mic_enabled", "manual_pause_on_speech")}
    # start verification from a known live desired mode (production display must not be stuck in manual rest from an earlier test)
    try:
        http("/api/cylinder/command", {"action": "manual_auto", "commandId": "v90-prod-init-live"}, "POST")
    except Exception as exc:
        out["errors"].append("init_live: " + str(exc))
    out["checks"]["outfits_all_four"] = [o["id"] for o in st.get("outfits", [])] == ["alltag", "sport", "basis", "nude"]
    out["checks"]["outfits_by_avatar_present"] = bool(st.get("outfits_by_avatar", {}).get("mateo_busch"))
    out["checks"]["v90_pause_setting_default_off"] = st["config"].get("manual_pause_on_speech") is False
    # v90 catalog + hair GLB routing (hair=0 original vs enhanced v90)
    cat = http("/static/cylinder/cylinder_animations.json")
    clips = cat.get("clips", [])
    cats = {c.get("manual_category") for c in clips}
    out["catalog"] = {"clips": len(clips), "categories": sorted(c for c in cats if c),
                      "auto_allowed": sum(1 for c in clips if c.get("auto_allowed")),
                      "private": sum(1 for c in clips if c.get("private"))}
    out["checks"]["catalog_v90_https"] = len(clips) >= 130 and {"yoga", "ballet", "gymnastics", "private"}.issubset(cats)
    removed_bad = ["ballet_pose_06", "ballet_pose_07", "ls_sit_floor_03", "ls_sit_floor_04",
                   "private_82", "private_111", "koya_dance_04", "private_97"]
    clip_names = {c.get("clip") for c in clips}
    out["checks"]["catalog_v90_bad_clips_removed"] = all(c not in clip_names for c in removed_bad)
    out["checks"]["catalog_v90_private_not_auto"] = all(not c.get("auto_allowed") for c in clips if c.get("private"))
    pose_names = {c.get("clip") for c in clips if c.get("manual_category") == "poses"}
    out["checks"]["catalog_v90_poses_restored"] = {"arms_behind_head", "a2lie_aufwachen_05", "a2lie_unruhiger_schlaf_01",
        "rascgal_sit_02", "flether_soft_tease_01", "ls_seductive_03", "ls_date_wink", "ds_smirk_05"}.issubset(pose_names)
    out["checks"]["catalog_v90_private_diverse"] = len([c for c in clips if c.get("private")]) == 12 and sum(1 for c in clips if c.get("private") and c.get("posture") == "stehend") <= 3
    try:
        st0, b0 = dl("/api/avatar/3d/model/mateo_busch/alltag?cylinder=1&hair=0")
        st1, b1 = dl("/api/avatar/3d/model/mateo_busch/alltag?cylinder=1")
        out["hair_model"] = {"original_bytes": len(b0), "v90_bytes": len(b1), "status": [st0, st1]}
        out["checks"]["hair_model_v90_routed"] = st0 == 200 and st1 == 200 and len(b1) > 100000 and b1 != b0
        st2, b2 = dl("/api/avatar/3d/model/matteo_busch/nude?cylinder=1&hair=0") if False else (200, b"")
    except Exception as exc:
        out["errors"].append("hair_model: " + str(exc))
        out["checks"]["hair_model_v90_routed"] = False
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
        http("/api/cylinder/config", {"avatar": "mateo_busch", "outfit": "alltag", "private_mode": False, "live": True,
                                      "mic_enabled": False, "spontaneous": {"enabled": False, "gestures": False, "speech": False, "greeting": False},
                                      "activity": {"level": "normal", "schedule_enabled": False}, "playlists": []}, "PUT")
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=EDGE if Path(EDGE).is_file() else None, headless=True,
                                         args=["--use-angle=metal", "--ignore-certificate-errors", "--autoplay-policy=no-user-gesture-required"])
            context = browser.new_context(viewport={"width": 800, "height": 1280}, ignore_https_errors=True, service_workers="block")
            disp = context.new_page()
            errs = []; frames = []
            disp.on("pageerror", lambda e: errs.append("disp:" + str(e)[:250]))
            disp.on("websocket", lambda ws: ws.on("framesent", lambda p: frames.append(p)))
            disp.goto(base + "/cylinder", wait_until="domcontentloaded", timeout=90000)
            for _ in range(200):
                disp.wait_for_timeout(250)
                m = disp.evaluate("()=>{const c=window.__cylinder; const e=c&&c.engine; const m=e&&e.getMetrics?e.getMetrics():null; return m?{ready:m.modelReady,clips:m.clips,av:m.avatar,of:m.outfit,ws:!!c.state.wsReady}:null;}")
                if m and m.get("ready") and m.get("clips", 0) >= 130 and m.get("ws"):
                    break
            disp.wait_for_timeout(700)
            disp.evaluate("()=>{window.__engRef=window.__cylinder.engine; window.__cam=window.__cylinder.engine.camera.position.toArray();}")
            ctl = context.new_page(); ctl.set_viewport_size({"width": 1100, "height": 1500})
            ctl.on("pageerror", lambda e: errs.append("ctl:" + str(e)[:250]))
            ctl.goto(base + "/cylinder/control", wait_until="domcontentloaded", timeout=60000)
            ctl.wait_for_timeout(1800)
            def eng():
                return disp.evaluate("()=>{const e=window.__cylinder.engine,m=e.getMetrics(); return {mode:e.operatingMode||m.mode||'live',active:m.manualActive,clip:m.manualClip,label:m.manualLabel,playing:m.manualPlaying,paused:m.manualPaused,count:m.manualCount,index:m.manualIndex,transition:!!m.manualTransition,progress:m.manualProgress||0,outfit:m.outfit,avatar:m.avatar};}")
            def wait_eng(pred, timeout=9.0):
                t = time.time(); e = eng()
                while time.time() - t < timeout:
                    if pred(e):
                        return e
                    disp.wait_for_timeout(150); e = eng()
                return e
            def tab(name):
                ctl.click('.tab[data-tab="' + name + '"]'); ctl.wait_for_timeout(160)
            out["checks"]["v90_control_pause_setting_present"] = ctl.evaluate("()=>!!document.getElementById('manualPauseOnSpeech') && !!document.getElementById('manualPauseDiag') && document.getElementById('manualPauseOnSpeech').parentElement.textContent.indexOf('Wiedergabe bei Gesprächen unterbrechen')>=0")
            out["checks"]["v90_control_pause_default_unchecked"] = ctl.evaluate("()=>!document.getElementById('manualPauseOnSpeech').checked")
            diag_txt = ctl.evaluate("()=>{const el=document.getElementById('manualPauseDiag'); return el?el.textContent:'';}")
            out["checks"]["v90_control_pause_diag_visible"] = "Pausenauslöser" in diag_txt and "Gesprächsunterbrechung: aus" in diag_txt
            tab("settings")
            out["checks"]["control_private_off_disables_basis_nude"] = ctl.evaluate("()=>Array.from(document.getElementById('outfitSelect').options).filter(o=>o.disabled).map(o=>o.value)") == ["basis", "nude"]
            ctl.click("#privateToggle"); ctl.wait_for_timeout(1500)
            out["checks"]["control_private_on"] = http("/api/cylinder/config")["config"]["private_mode"] is True
            out["checks"]["set_private_ws_sent"] = any("set_private" in str(f) for f in frames)
            tab("overview")
            out["checks"]["control_private_on_enables_all"] = ctl.evaluate("()=>Array.from(document.getElementById('outfitSelect').options).filter(o=>o.disabled).length") == 0
            def wait_outfit(av, of):
                for _ in range(100):
                    disp.wait_for_timeout(200)
                    m = disp.evaluate("()=>window.__cylinder.engine.getMetrics()")
                    if m.get("avatar") == av and m.get("outfit") == of and not m.get("modelLoading") and m.get("clips", 0) >= 130:
                        return m
                return m
            tab("overview"); ctl.select_option("#outfitSelect", "basis")
            m = wait_outfit("mateo_busch", "basis")
            out["checks"]["basis_applied_live"] = m.get("outfit") == "basis"
            out["checks"]["same_engine_object"] = disp.evaluate("()=>window.__cylinder.engine===window.__engRef")
            out["checks"]["camera_unchanged"] = disp.evaluate("()=>{const a=window.__cylinder.engine.camera.position.toArray(),b=window.__cam; return Math.max(...a.map((v,i)=>Math.abs(v-b[i])))<1e-6;}")
            tab("overview")
            ctl.select_option("#outfitSelect", "nude")
            m = wait_outfit("mateo_busch", "nude")
            out["checks"]["nude_applied_live"] = m.get("outfit") == "nude"
            tab("overview")
            ctl.select_option("#avatarSelect", "mark_phillips")
            m = wait_outfit("mark_phillips", "alltag")
            out["checks"]["avatar_switch_consistent"] = m.get("outfit") == "alltag"
            tab("overview")
            ctl.select_option("#outfitSelect", "sport")
            m = wait_outfit("mark_phillips", "sport")
            out["checks"]["mark_sport_applied"] = m.get("outfit") == "sport"
            tab("overview")
            ctl.select_option("#avatarSelect", "mateo_busch")
            m = wait_outfit("mateo_busch", "nude")
            out["checks"]["mateo_nude_persisted"] = m.get("outfit") == "nude"
            tab("settings"); ctl.click("#privateToggle"); ctl.wait_for_timeout(1500); tab("overview")
            m = wait_outfit("mateo_busch", "alltag")
            out["checks"]["private_off_fallback_alltag"] = m.get("outfit") == "alltag"
            cfg_now = http("/api/cylinder/config")["config"]
            out["checks"]["stored_map_kept"] = cfg_now["outfits_by_avatar"].get("mateo_busch") == "nude" and cfg_now["outfits_by_avatar"].get("mark_phillips") == "sport"
            tab("settings"); ctl.click("#privateToggle"); ctl.wait_for_timeout(1500); tab("overview")
            m = wait_outfit("mateo_busch", "nude")
            out["checks"]["private_on_restores_nude"] = m.get("outfit") == "nude"
            # v84 activity level/schedule/private-activity gating
            tab("settings")
            out["checks"]["control_activity_ui"] = ctl.evaluate("()=>!!document.getElementById('activityLevel') && document.getElementById('activityLevel').options.length===4 && !!document.getElementById('activityScheduleEnabled') && !!document.getElementById('schStart0') && !!document.getElementById('schEnd3')")
            ctl.select_option("#activityLevel", "lebhaft"); ctl.wait_for_timeout(1800)
            out["checks"]["activity_level_applied"] = disp.evaluate("()=>window.__cylinder.engine.getMetrics().activityLevel") == "lebhaft"
            sched = [{"start": "07:00", "end": "09:00", "level": "ruhig"}, {"start": "09:00", "end": "18:00", "level": "normal"},
                     {"start": "18:00", "end": "22:00", "level": "ruhig"}, {"start": "22:00", "end": "07:00", "level": "nacht"}]
            http("/api/cylinder/config", {"activity": {"level": "normal", "schedule_enabled": True, "schedule": sched}}, "PUT"); ctl.wait_for_timeout(1800)
            lv_night = disp.evaluate("()=>window.__cylinder.engine.debugSetActivityMinutes(23*60)")
            lv_ruhig = disp.evaluate("()=>window.__cylinder.engine.debugSetActivityMinutes(8*60)")
            out["checks"]["schedule_night_ruhig"] = lv_night == "nacht" and lv_ruhig == "ruhig"
            http("/api/cylinder/config", {"avatar": "mateo_busch", "outfit": "alltag", "private_mode": False, "live": True, "mic_enabled": False,
                                          "activity": {"level": "normal", "schedule_enabled": False, "schedule": sched}}, "PUT"); ctl.wait_for_timeout(2000)
            out["checks"]["private_activity_blocked_normal"] = disp.evaluate("()=>window.__cylinder.engine.debugStartActivity('private_rest')") is False
            # v90 tabbed responsive UI + checkbox library + ACK-confirmed playback
            tab("animations")
            out["checks"]["control_v90_tabs"] = ctl.evaluate("()=>['overview','animations','voice','settings'].every(t=>!!document.querySelector('.tab[data-tab=\"'+t+'\"]')) && !!document.getElementById('globalStatus') && !!document.getElementById('manualAckText') && !!document.getElementById('openDisplayBtn') && !!document.getElementById('connectionBanner') && !document.getElementById('liveBtn') && !document.getElementById('manualStatus')")
            out["checks"]["control_manual_ui"] = ctl.evaluate("()=>!!document.getElementById('manualCategory') && document.getElementById('manualCategory').options.length>=10 && !!document.getElementById('manualCheckList') && !!document.getElementById('manualQueueList') && !!document.getElementById('manualPlayQueueBtn') && !!document.getElementById('manualCatAll') && !!document.getElementById('manualQueueClearBtn') && !document.getElementById('manualClip') && !document.getElementById('manualAddBtn') && !document.getElementById('manualPlayBtn')")
            ctl.click('.tab[data-tab="animations"]'); ctl.wait_for_timeout(200)
            st_ready = ""
            for _ in range(40):
                st_ready = ctl.inner_text("#statusTitle")
                if "bereit" in st_ready or "Live aktiv" in st_ready: break
                ctl.wait_for_timeout(250)
            out["checks"]["control_status_ready"] = ("bereit" in st_ready or "Live aktiv" in st_ready)
            def select_cat(cat):
                ctl.select_option("#manualCategory", cat); ctl.wait_for_timeout(160)
            def set_clip(clip, state=True):
                if clip.startswith("disc_") or clip.startswith("activity:"):
                    cat = "disc"; key = clip if clip.startswith("activity:") else ("activity:" + clip)
                else:
                    cat = cat_map_category.get(clip, "everyday"); key = "clip:" + clip
                select_cat(cat)
                sel = '#manualCheckList input[type=checkbox][value="' + key + '"]'
                if ctl.query_selector(sel) is None:
                    return False
                if ctl.is_checked(sel) != state:
                    ctl.click(sel); ctl.wait_for_timeout(200)
                return True
            cat_map_category = {c.get("clip"): (c.get("manual_category") or "everyday") for c in clips}
            select_cat("disc"); ctl.wait_for_timeout(250)
            disc_labels = ctl.evaluate("()=>Array.from(document.querySelectorAll('#manualCheckList .manual-item')).map(x=>x.innerText.replace(/\\s+/g,' ').trim())")
            out["checks"]["v90_disc_library_entries"] = any("klopfen" in x.lower() and "faust" in x.lower() for x in disc_labels) and any("hinausschauen" in x.lower() and "augen" in x.lower() for x in disc_labels) and any("wischen" in x.lower() and "mikrofaser" in x.lower() for x in disc_labels)
            select_cat("poses"); ctl.wait_for_timeout(250)
            pose_labels = ctl.evaluate("()=>Array.from(document.querySelectorAll('#manualCheckList .manual-item')).map(x=>x.innerText.replace(/\\s+/g,' ').trim())")
            out["checks"]["manual_poses_category"] = len(pose_labels) == 12 and any("Liegen" in x for x in pose_labels) and any("Arme hinter dem Kopf" in x for x in pose_labels) and any("Selbstbewusste" in x for x in pose_labels)
            for ck in ("clip:a2lie_aufwachen_05", "clip:arms_behind_head", "clip:ls_seductive_03"):
                ctl.click('#manualCheckList input[value="' + ck + '"]'); ctl.wait_for_timeout(180)
            q1 = ctl.evaluate("()=>Array.from(document.querySelectorAll('#manualQueueList .manual-queue-item')).map(x=>x.getAttribute('data-key'))")
            out["checks"]["manual_checkbox_adds_queue"] = q1 == ["clip:a2lie_aufwachen_05", "clip:arms_behind_head", "clip:ls_seductive_03"]
            e0 = eng(); out["checks"]["manual_selection_no_autostart"] = not e0["active"] and e0["mode"] == "live"
            select_cat("everyday"); select_cat("poses"); ctl.wait_for_timeout(150)
            out["checks"]["manual_selection_preserved_category"] = ctl.is_checked('#manualCheckList input[value="clip:a2lie_aufwachen_05"]') and ctl.is_checked('#manualCheckList input[value="clip:arms_behind_head"]')
            ctl.check("#manualCatAll"); ctl.wait_for_timeout(500)
            q2 = ctl.evaluate("()=>Array.from(document.querySelectorAll('#manualQueueList .manual-queue-item')).map(x=>x.getAttribute('data-key'))")
            out["checks"]["manual_select_all_category"] = len(q2) == 12 and len(set(q2)) == 12
            ctl.uncheck("#manualCatAll"); ctl.wait_for_timeout(400)
            out["checks"]["manual_reset_selection"] = ctl.evaluate("()=>document.querySelectorAll('#manualQueueList .manual-queue-item').length") == 0
            # queue: crossleg -> ls_seductive_03; start, pause/resume, selection change, next/prev
            set_clip("yoga_flow", True); set_clip("ls_seductive_03", True); ctl.wait_for_timeout(400)
            out["checks"]["manual_queue_build"] = ctl.evaluate("()=>document.querySelectorAll('#manualQueueList .manual-queue-item').length") == 2
            ctl.click("#manualPlayQueueBtn")
            e = wait_eng(lambda e: e["active"] and e["count"] == 2 and e["mode"] == "manual" and e["clip"] == "yoga_flow" and not e["transition"], 18.0)
            out["steps"].append({"manual_play": e})
            out["checks"]["manual_play_start"] = bool(e["active"] and e["clip"] == "yoga_flow" and e["mode"] == "manual")
            ack_ok = ""; act_ok = ""
            for _ in range(50):
                ack_ok = ctl.inner_text("#manualAckText"); act_ok = ctl.inner_text("#currentActivity")
                if "Bestätigt" in ack_ok and "Manuelle Wiedergabe" in act_ok: break
                ctl.wait_for_timeout(200)
            out["checks"]["manual_ack_confirmed_ui"] = "Bestätigt" in ack_ok and "Manuelle Wiedergabe" in act_ok
            out["checks"]["manual_auto_never_disabled"] = not ctl.is_disabled("#manualAutoBtn")
            cur_marked = ""
            for _ in range(30):
                cur_marked = ctl.evaluate("()=>{const r=document.querySelector('#manualQueueList .manual-queue-item.is-current'); return r?r.getAttribute('data-key'):'';}")
                if cur_marked == "clip:yoga_flow": break
                ctl.wait_for_timeout(200)
            out["checks"]["manual_current_marked"] = cur_marked == "clip:yoga_flow"
            out["checks"]["manual_progress_visible"] = ctl.evaluate("()=>!document.getElementById('globalProgressWrap').hidden")
            
            for _ in range(40):
                if not ctl.is_disabled("#manualPauseBtn"): break
                ctl.wait_for_timeout(150)
            ctl.click("#manualPauseBtn"); e = wait_eng(lambda e: e["active"] and e["paused"], 6.0)
            out["checks"]["manual_pause_ui"] = bool(e["active"] and e["paused"])
            ctl.click("#manualResumeBtn"); e = wait_eng(lambda e: e["active"] and not e["paused"], 6.0)
            out["checks"]["manual_resume_ui"] = bool(e["active"] and not e["paused"])
            set_clip("a2_ausdrucksgeste_12", True); ctl.wait_for_timeout(600)
            ea = wait_eng(lambda e: e["active"] and e["count"] == 3, 7.0)
            set_clip("a2_ausdrucksgeste_12", False); ctl.wait_for_timeout(600)
            er = wait_eng(lambda e: e["active"] and e["count"] == 2 and e["clip"] == "yoga_flow", 7.0)
            out["checks"]["manual_selection_change_while_playing"] = bool(ea["active"] and ea["count"] == 3 and er["active"] and er["count"] == 2 and er["clip"] == "yoga_flow")
            ctl.click("#manualNextBtn"); e1 = wait_eng(lambda e: e["active"] and e["index"] == 1 and e["clip"] == "ls_seductive_03" and not e["transition"], 18.0)
            out["checks"]["manual_next"] = bool(e1["active"] and e1["index"] == 1 and e1["clip"] == "ls_seductive_03")
            ctl.click("#manualPrevBtn"); e2 = wait_eng(lambda e: e["active"] and e["index"] == 0 and e["clip"] == "yoga_flow" and not e["transition"], 18.0)
            out["checks"]["manual_prev"] = bool(e2["active"] and e2["index"] == 0 and e2["clip"] == "yoga_flow")
            # v90: disc interaction playable (look outside with free eyes) and manual playback survives conversation
            ctl.click("#manualStopBtn"); wait_eng(lambda e: e["mode"] == "manual" and not e["active"], 8.0)
            for _ in range(40):
                if not ctl.is_disabled("#manualPlayQueueBtn"): break
                ctl.wait_for_timeout(150)
            ctl.click("#manualQueueClearBtn"); ctl.wait_for_timeout(500)
            for _ in range(40):
                if ctl.evaluate("()=>document.querySelectorAll('#manualQueueList .manual-queue-item').length") == 0: break
                ctl.wait_for_timeout(150)
            set_clip("disc_peek_smile", True); ctl.wait_for_timeout(900)
            for _ in range(40):
                if not ctl.is_disabled("#manualPlayQueueBtn") and ctl.evaluate("()=>document.querySelectorAll('#manualQueueList .manual-queue-item').length") == 1: break
                ctl.wait_for_timeout(150)
            ctl.click("#manualPlayQueueBtn")
            e = wait_eng(lambda e: e["active"] and e["clip"] == "disc_peek_smile", 18.0)
            peek = {}
            for _ in range(90):
                disp.wait_for_timeout(200)
                peek = disp.evaluate("()=>{const m=window.__cylinder.engine.getMetrics(); return {kind:m.contactKind,active:!!m.contactActive,w:m.contactWeight,eyes:m.contactEyesFree,eye:m.contactEyeClearance,pen:m.contactPenetration};}")
                if peek.get("kind") == "peek" and (peek.get("w") or 0) > 0.9:
                    break
            out["checks"]["v90_disc_peek_playable"] = bool((e.get("clip") == "disc_peek_smile" and e.get("active")) or (peek.get("kind") == "peek" and peek.get("active")))
            out["checks"]["v90_disc_peek_eyes_free_prod"] = peek.get("kind") == "peek" and peek.get("eyes") is True and (peek.get("pen") or 0) <= 0.004
            pre_nopause = disp.evaluate("()=>{const m=window.__cylinder.engine.getMetrics(); return {paused:m.manualPaused,active:m.manualActive,pcount:m.manualPauseCount};}")
            disp.evaluate("()=>{const e=window.__cylinder.engine; e.setConversationState('LISTENING');}")
            disp.wait_for_timeout(900)
            nopause = disp.evaluate("()=>{const m=window.__cylinder.engine.getMetrics(); return {paused:m.manualPaused,active:m.manualActive,pcount:m.manualPauseCount};}")
            out["steps"].append({"v90_peek": peek, "v90_nopause_pre": pre_nopause, "v90_nopause": nopause})
            out["checks"]["v90_conversation_does_not_pause_default"] = bool(nopause.get("active") and not nopause.get("paused") and (nopause.get("pcount") or 0) == (pre_nopause.get("pcount") or 0))
            disp.evaluate("()=>{const e=window.__cylinder.engine; e.setConversationState('IDLE',{force:true});}")
            wait_eng(lambda e: e["mode"] == "manual" and not e["active"], 14.0)
            set_clip("disc_peek_smile", False)
            for _ in range(50):
                if ctl.evaluate("()=>document.querySelectorAll('#manualQueueList .manual-queue-item').length") == 0: break
                ctl.wait_for_timeout(150)
            set_clip("yoga_flow", True); set_clip("ls_seductive_03", True); ctl.wait_for_timeout(1000)
            for _ in range(50):
                if not ctl.is_disabled("#manualPlayQueueBtn") and ctl.evaluate("()=>document.querySelectorAll('#manualQueueList .manual-queue-item').length") == 2: break
                ctl.wait_for_timeout(150)
            ctl.click("#manualPlayQueueBtn")
            e = wait_eng(lambda e: e["active"] and e["count"] == 2 and e["mode"] == "manual" and e["clip"] == "yoga_flow" and not e["transition"], 18.0)
            for _ in range(50):
                if "Bestätigt" in ctl.inner_text("#manualAckText"): break
                ctl.wait_for_timeout(150)
            # save/load/play/delete playlist
            ctl.click(".playlist-save summary"); ctl.wait_for_timeout(200)
            out["steps"].append({"v90_before_save": {"queue": ctl.evaluate("()=>Array.from(document.querySelectorAll('#manualQueueList .manual-queue-item')).map(x=>x.getAttribute('data-key'))"), "ack": ctl.inner_text("#manualAckText"), "play_dis": ctl.is_disabled("#manualPlayQueueBtn"), "queue_clear_dis": ctl.is_disabled("#manualQueueClearBtn")}})
            ctl.fill("#playlistName", "Prod Testliste"); ctl.click("#playlistSaveBtn"); ctl.wait_for_timeout(900)
            pls = http("/api/cylinder/config")["config"].get("playlists") or []
            out["checks"]["manual_playlist_save"] = any(p.get("name") == "Prod Testliste" and len(p.get("entries", [])) == 2 for p in pls)
            ctl.click("#manualStopBtn"); e = wait_eng(lambda e: e["mode"] == "manual" and not e["active"], 8.0)
            out["checks"]["manual_stop_rest_mode"] = bool(e["mode"] == "manual" and not e["active"])
            st_rest = ""
            for _ in range(30):
                ctl.wait_for_timeout(200); st_rest = ctl.inner_text("#manualAckText")
                if "Ruhehaltung" in st_rest: break
            disp.wait_for_timeout(3200)
            out["checks"]["manual_rest_no_live"] = ("Ruhehaltung" in ctl.inner_text("#currentActivity") and ctl.inner_text("#modeBadge") == "Manuell" and disp.evaluate("()=>window.__cylinder.engine.operatingMode==='manual' && !window.__cylinder.engine.activity.active"))
            ctl.click("#manualQueueClearBtn"); ctl.wait_for_timeout(250)
            plid = [p["id"] for p in pls if p.get("name") == "Prod Testliste"][0]
            ctl.select_option("#playlistSelect", plid); ctl.wait_for_timeout(200); ctl.click("#playlistLoadBtn"); ctl.wait_for_timeout(500)
            out["checks"]["manual_playlist_load"] = ctl.evaluate("()=>document.querySelectorAll('#manualQueueList .manual-queue-item').length") == 2
            ctl.click("#manualPlayQueueBtn"); e = wait_eng(lambda e: e["active"] and e["count"] == 2 and e["clip"] == "yoga_flow" and not e["transition"], 18.0)
            out["checks"]["manual_playlist_play"] = bool(e["active"] and e["count"] == 2)
            ctl.click("#manualStopBtn"); ctl.wait_for_timeout(500)
            ctl.select_option("#playlistSelect", plid); ctl.wait_for_timeout(150); ctl.click("#playlistDeleteBtn"); ctl.wait_for_timeout(600)
            out["checks"]["manual_playlist_delete"] = not any(p["id"] == plid for p in (http("/api/cylinder/config")["config"].get("playlists") or []))
            ctl.click("#manualAutoBtn"); e = wait_eng(lambda e: e["mode"] == "live" and not e["active"], 8.0)
            st_live = ""; badge = ""
            for _ in range(30):
                ctl.wait_for_timeout(200); st_live = ctl.inner_text("#manualAckText"); badge = ctl.inner_text("#modeBadge")
                if "Live aktiv" in st_live and badge == "Live": break
            st_des = http("/api/cylinder/status")
            out["checks"]["manual_return_live"] = bool(e["mode"] == "live" and "Live aktiv" in st_live and badge == "Live")
            out["checks"]["manual_auto_desired_live"] = st_des.get("desired_mode") == "live" and bool(st_des.get("desired_mode_revision", 0) > 0)
            # v86 natural base stance: idle base pool must never pick walking clips
            http("/api/cylinder/config", {"avatar": "mateo_busch", "outfit": "alltag", "private_mode": False, "activity": {"level": "normal", "schedule_enabled": False}}, "PUT")
            disp.wait_for_timeout(2200)
            out["checks"]["idle_base_not_walking"] = disp.evaluate("()=>{const e=window.__cylinder.engine; const p=e.catalog.filter(c=>c.group==='base_stand').map(c=>c.clip); return !p.includes('a2_gehstil_01') && !p.includes('a2_gehstil_02') && !['a2_gehstil_01','a2_gehstil_02','dance_step_touch'].includes(e.baseClip);}")
            # private gating in checkbox library (start from empty selection)
            tab("animations")
            ctl.click("#manualQueueClearBtn"); ctl.wait_for_timeout(300)
            select_cat("private"); ctl.wait_for_timeout(250)
            out["checks"]["manual_private_hidden_off"] = ctl.evaluate("()=>document.querySelectorAll('#manualCheckList input[type=checkbox]').length") == 0
            tab("settings"); ctl.click("#privateToggle"); ctl.wait_for_timeout(1200); tab("overview")
            ctl.select_option("#outfitSelect", "nude"); m = wait_outfit("mateo_busch", "nude"); ctl.wait_for_timeout(2200)
            tab("animations"); select_cat("private"); ctl.wait_for_timeout(300)
            n_priv = ctl.evaluate("()=>document.querySelectorAll('#manualCheckList .manual-item').length")
            priv_labels = ctl.evaluate("()=>Array.from(document.querySelectorAll('#manualCheckList .manual-item')).map(x=>x.innerText.replace(/\\s+/g,' ').trim())")
            out["checks"]["manual_private_listed_on"] = n_priv == 12 and any("Liegende" in x or "Seitliche" in x for x in priv_labels) and any("Arme hinter dem Kopf" in x for x in priv_labels) and not any("Arme tief" in x for x in priv_labels)
            set_clip("private_105", True); ctl.wait_for_timeout(350)
            ctl.click("#manualPlayQueueBtn")
            e = wait_eng(lambda e: e["active"] and str(e["clip"]) == "private_105" and not e["transition"], 20.0)
            out["checks"]["manual_private_play_allowed"] = bool(e["active"] and str(e["clip"]) == "private_105")
            tab("settings"); ctl.click("#privateToggle"); ctl.wait_for_timeout(2200)
            e = eng()
            out["checks"]["manual_private_revoked_stops"] = (not e["active"]) or not str(e["clip"]).startswith("private_")
            tab("animations"); select_cat("private"); ctl.wait_for_timeout(300)
            out["checks"]["manual_private_hidden_again"] = ctl.evaluate("()=>document.querySelectorAll('#manualCheckList input[type=checkbox]').length") == 0
            # voice preview via control UI
            tab("voice")
            ctl.select_option("#voiceSample", "greeting"); ctl.click("#previewBtn")
            info = ""
            for _ in range(100):
                ctl.wait_for_timeout(150)
                info = ctl.evaluate("()=>document.getElementById('previewInfo').textContent")
                if "Hörprobe:" in info:
                    break
            out["control_preview_info"] = info
            out["checks"]["control_preview_played"] = "Hörprobe:" in info and "ms Synthese" in info
            tab("animations"); ctl.wait_for_timeout(200)
            ctl.screenshot(path=str(ROOT / "docs/cylinder_v90/production_control.png"), full_page=True)
            out["page_errors"] = errs
            out["checks"]["no_page_errors"] = not errs
            browser.close()
    finally:
        try:
            restore = {k: orig[k] for k in ("avatar", "private_mode", "outfits_by_avatar", "voice", "voice_es",
                                            "live", "mic_enabled", "manual_pause_on_speech", "spontaneous", "calibration", "activity", "playlists") if k in orig}
            http("/api/cylinder/config", restore, "PUT")
            after = http("/api/cylinder/config")["config"]
            out["restored"] = {k: after.get(k) for k in ("avatar", "outfit", "private_mode", "outfits_by_avatar")}
            out["checks"]["restored_original"] = all(after.get(k) == orig.get(k) for k in ("avatar", "outfit", "private_mode", "outfits_by_avatar", "voice", "voice_es"))
            try:
                dm_now = http("/api/cylinder/status").get("desired_mode")
                if dm_now != "live":
                    http("/api/cylinder/command", {"action": "manual_auto"}, "POST")
                out["checks"]["desired_mode_restored_live"] = http("/api/cylinder/status").get("desired_mode") == "live"
            except Exception as exc:
                out["errors"].append("mode_restore: " + str(exc))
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

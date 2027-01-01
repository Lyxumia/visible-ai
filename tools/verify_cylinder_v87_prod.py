#!/usr/bin/env python3
"""v87 production verification on Spooky (real deployed mateo-v87, HTTPS owner network).

Checks health/routes, v87 catalog/hair assets, voice preview, private mode + basis/nude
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
    ap.add_argument("--out", default="docs/cylinder_v87/production_verify.json")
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

    out = {"version": "v87", "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
           "base": "Spooky production (HTTPS owner network)", "checks": {}, "steps": [], "errors": [],
           "limits": ["Headless Edge on Mac against real Spooky service; no physical cylinder/iPhone."]}
    health = http("/api/health")
    out["health"] = {"status": health.get("status"), "web_build": health.get("web_build")}
    out["checks"]["web_build_v87"] = health.get("web_build") == "mateo-v87"
    out["checks"]["cylinder_route"] = http_status("/cylinder")[0] == 200
    out["checks"]["control_route"] = http_status("/cylinder/control")[0] == 200
    st = http("/api/cylinder/config")
    orig = json.loads(json.dumps(st["config"]))
    out["original_config"] = {k: orig.get(k) for k in ("avatar", "outfit", "private_mode", "outfits_by_avatar", "voice", "voice_es", "live", "mic_enabled")}
    out["checks"]["outfits_all_four"] = [o["id"] for o in st.get("outfits", [])] == ["alltag", "sport", "basis", "nude"]
    out["checks"]["outfits_by_avatar_present"] = bool(st.get("outfits_by_avatar", {}).get("mateo_busch"))
    # v87 catalog + hair GLB routing (hair=0 original vs enhanced v87)
    cat = http("/static/cylinder/cylinder_animations.json")
    clips = cat.get("clips", [])
    cats = {c.get("manual_category") for c in clips}
    out["catalog"] = {"clips": len(clips), "categories": sorted(c for c in cats if c),
                      "auto_allowed": sum(1 for c in clips if c.get("auto_allowed")),
                      "private": sum(1 for c in clips if c.get("private"))}
    out["checks"]["catalog_v87_https"] = len(clips) >= 130 and {"yoga", "ballet", "gymnastics", "private"}.issubset(cats)
    removed_bad = ["ballet_pose_01", "ballet_pose_03", "ballet_pose_05", "ballet_pose_06", "ballet_pose_08",
                   "ballet_pose_09", "ballet_pose_10", "ballet_pose_11", "koya_dance_03", "koya_dance_04",
                   "ls_date_wink", "private_71", "private_97"]
    clip_names = {c.get("clip") for c in clips}
    out["checks"]["catalog_v87_bad_clips_removed"] = all(c not in clip_names for c in removed_bad)
    out["checks"]["catalog_v87_private_not_auto"] = all(not c.get("auto_allowed") for c in clips if c.get("private"))
    try:
        st0, b0 = dl("/api/avatar/3d/model/mateo_busch/alltag?cylinder=1&hair=0")
        st1, b1 = dl("/api/avatar/3d/model/mateo_busch/alltag?cylinder=1")
        out["hair_model"] = {"original_bytes": len(b0), "v87_bytes": len(b1), "status": [st0, st1]}
        out["checks"]["hair_model_v87_routed"] = st0 == 200 and st1 == 200 and len(b1) > 100000 and b1 != b0
        st2, b2 = dl("/api/avatar/3d/model/matteo_busch/nude?cylinder=1&hair=0") if False else (200, b"")
    except Exception as exc:
        out["errors"].append("hair_model: " + str(exc))
        out["checks"]["hair_model_v87_routed"] = False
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
                return disp.evaluate("()=>{const e=window.__cylinder.engine,m=e.getMetrics(); return {active:m.manualActive,clip:m.manualClip,label:m.manualLabel,playing:m.manualPlaying,paused:m.manualPaused,count:m.manualCount,index:m.manualIndex,transition:!!m.manualTransition,outfit:m.outfit,avatar:m.avatar};}")
            def wait_eng(pred, timeout=9.0):
                t = time.time(); e = eng()
                while time.time() - t < timeout:
                    if pred(e):
                        return e
                    disp.wait_for_timeout(150); e = eng()
                return e
            out["checks"]["control_private_off_disables_basis_nude"] = ctl.evaluate("()=>Array.from(document.getElementById('outfitSelect').options).filter(o=>o.disabled).map(o=>o.value)") == ["basis", "nude"]
            ctl.click("#privateToggle"); ctl.wait_for_timeout(1500)
            out["checks"]["control_private_on"] = http("/api/cylinder/config")["config"]["private_mode"] is True
            out["checks"]["set_private_ws_sent"] = any("set_private" in str(f) for f in frames)
            out["checks"]["control_private_on_enables_all"] = ctl.evaluate("()=>Array.from(document.getElementById('outfitSelect').options).filter(o=>o.disabled).length") == 0
            def wait_outfit(av, of):
                for _ in range(100):
                    disp.wait_for_timeout(200)
                    m = disp.evaluate("()=>window.__cylinder.engine.getMetrics()")
                    if m.get("avatar") == av and m.get("outfit") == of and not m.get("modelLoading") and m.get("clips", 0) >= 130:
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
            sched = [{"start": "07:00", "end": "09:00", "level": "ruhig"}, {"start": "09:00", "end": "18:00", "level": "normal"},
                     {"start": "18:00", "end": "22:00", "level": "ruhig"}, {"start": "22:00", "end": "07:00", "level": "nacht"}]
            http("/api/cylinder/config", {"activity": {"level": "normal", "schedule_enabled": True, "schedule": sched}}, "PUT"); ctl.wait_for_timeout(1800)
            lv_night = disp.evaluate("()=>window.__cylinder.engine.debugSetActivityMinutes(23*60)")
            lv_ruhig = disp.evaluate("()=>window.__cylinder.engine.debugSetActivityMinutes(8*60)")
            out["checks"]["schedule_night_ruhig"] = lv_night == "nacht" and lv_ruhig == "ruhig"
            http("/api/cylinder/config", {"avatar": "mateo_busch", "outfit": "alltag", "private_mode": False, "live": True, "mic_enabled": False,
                                          "activity": {"level": "normal", "schedule_enabled": False, "schedule": sched}}, "PUT"); ctl.wait_for_timeout(2000)
            out["checks"]["private_activity_blocked_normal"] = disp.evaluate("()=>window.__cylinder.engine.debugStartActivity('private_rest')") is False
            # v87 checkbox-based single-surface animation UI + robust playlist playback
            out["checks"]["control_manual_ui"] = ctl.evaluate("()=>!!document.getElementById('manualCategory') && document.getElementById('manualCategory').options.length>=9 && !!document.getElementById('manualCheckList') && !!document.getElementById('manualQueueList') && !!document.getElementById('manualPlayQueueBtn') && !!document.getElementById('manualCatAll') && !!document.getElementById('manualQueueClearBtn') && !document.getElementById('manualClip') && !document.getElementById('manualAddBtn') && !document.getElementById('manualPlayBtn')")
            def select_cat(cat):
                ctl.select_option("#manualCategory", cat); ctl.wait_for_timeout(150)
            def set_clip(clip, state=True):
                # clip key may be clip:<name> or activity:<id>
                if clip.startswith("disc_") or clip.startswith("activity:"):
                    cat = "disc"; key = clip if clip.startswith("activity:") else ("activity:" + clip)
                else:
                    cat = cat_map_category.get(clip, "everyday"); key = "clip:" + clip
                select_cat(cat)
                sel = '#manualCheckList input[type=checkbox][value="' + key + '"]'
                if ctl.query_selector(sel) is None:
                    return False
                if ctl.is_checked(sel) != state:
                    ctl.click(sel); ctl.wait_for_timeout(220)
                return True
            cat_map_category = {c.get("clip"): (c.get("manual_category") or "everyday") for c in clips}
            select_cat("yoga"); ctl.wait_for_timeout(200)
            n_yoga = ctl.evaluate("()=>document.querySelectorAll('#manualCheckList input[type=checkbox]').length")
            out["checks"]["manual_yoga_list"] = n_yoga >= 4
            # checkbox add -> queue; no autostart; persists across category switch
            ctl.click('#manualCheckList input[value="clip:yoga_flow"]'); ctl.wait_for_timeout(450)
            q1 = ctl.evaluate("()=>Array.from(document.querySelectorAll('#manualQueueList .manual-queue-item')).map(x=>x.getAttribute('data-key'))")
            out["checks"]["manual_checkbox_adds_queue"] = q1 == ["clip:yoga_flow"]
            e0 = eng(); out["checks"]["manual_selection_no_autostart"] = not e0["active"]
            select_cat("everyday"); select_cat("yoga"); ctl.wait_for_timeout(150)
            out["checks"]["manual_selection_preserved_category"] = ctl.is_checked('#manualCheckList input[value="clip:yoga_flow"]')
            # select all category -> 5 yoga clips, no duplicates
            ctl.click("#manualCatAll"); ctl.wait_for_timeout(450)
            q2 = ctl.evaluate("()=>Array.from(document.querySelectorAll('#manualQueueList .manual-queue-item')).map(x=>x.getAttribute('data-key'))")
            out["checks"]["manual_select_all_category"] = len(q2) == 5 and len(set(q2)) == 5
            ctl.click("#manualCatAll"); ctl.wait_for_timeout(350)
            out["checks"]["manual_reset_selection"] = ctl.evaluate("()=>document.querySelectorAll('#manualQueueList .manual-queue-item').length") == 0
            # start single yoga clip via queue
            ctl.click('#manualCheckList input[value="clip:yoga_flow"]'); ctl.wait_for_timeout(300)
            ctl.click("#manualPlayQueueBtn")
            e = wait_eng(lambda e: e["active"] and e["clip"] == "yoga_flow", 12.0)
            out["steps"].append({"manual_play": e})
            out["checks"]["manual_play_start"] = bool(e["active"] and e["clip"] == "yoga_flow")
            ctl.click("#manualPauseBtn"); e = wait_eng(lambda e: e["active"] and e["paused"], 5.0)
            out["checks"]["manual_pause_ui"] = bool(e["active"] and e["paused"])
            ctl.click("#manualResumeBtn"); e = wait_eng(lambda e: e["active"] and not e["paused"], 5.0)
            out["checks"]["manual_resume_ui"] = bool(e["active"] and not e["paused"])
            # status highlight
            st = ""
            for _ in range(30):
                ctl.wait_for_timeout(200); st = ctl.inner_text("#manualStatus")
                if "Aktuell:" in st and "läuft" in st: break
            out["checks"]["manual_status_running"] = ("Aktuell:" in st and "läuft" in st)
            cur_marked = ""
            for _ in range(30):
                cur_marked = ctl.evaluate("()=>{const r=document.querySelector('#manualQueueList .manual-queue-item.is-current'); return r?r.getAttribute('data-key'):'';}")
                if cur_marked == "clip:yoga_flow": break
                ctl.wait_for_timeout(200)
            out["checks"]["manual_current_marked"] = cur_marked == "clip:yoga_flow"
            ctl.click("#manualStopBtn"); e = wait_eng(lambda e: not e["active"], 5.0)
            out["checks"]["manual_stop_ui"] = not e["active"]
            # queue build: crossleg -> ballet_pose_04, next/prev
            ctl.click("#manualQueueClearBtn"); ctl.wait_for_timeout(250)
            set_clip("crossleg", True); set_clip("ballet_pose_04", True); ctl.wait_for_timeout(400)
            out["checks"]["manual_queue_build"] = ctl.evaluate("()=>document.querySelectorAll('#manualQueueList .manual-queue-item').length") == 2
            ctl.click("#manualPlayQueueBtn"); e = wait_eng(lambda e: e["active"] and e["count"] == 2 and e["clip"] == "crossleg", 12.0)
            out["checks"]["manual_queue_play"] = bool(e["active"] and e["count"] == 2)
            ctl.click("#manualNextBtn"); e1 = wait_eng(lambda e: e["active"] and e["index"] == 1 and e["clip"] == "ballet_pose_04", 16.0)
            out["checks"]["manual_next_to_ballet"] = bool(e1["active"] and e1["index"] == 1 and e1["clip"] == "ballet_pose_04")
            ctl.click("#manualPrevBtn"); e2 = wait_eng(lambda e: e["active"] and e["index"] == 0 and e["clip"] == "crossleg", 16.0)
            out["checks"]["manual_prev_back"] = bool(e2["active"] and e2["index"] == 0 and e2["clip"] == "crossleg")
            # save/load/play/delete playlist
            ctl.fill("#playlistName", "Prod Testliste"); ctl.click("#playlistSaveBtn"); ctl.wait_for_timeout(700)
            pls = http("/api/cylinder/config")["config"].get("playlists") or []
            out["checks"]["manual_playlist_save"] = any(p.get("name") == "Prod Testliste" and len(p.get("entries", [])) == 2 for p in pls)
            ctl.click("#manualStopBtn"); ctl.wait_for_timeout(400)
            ctl.click("#manualQueueClearBtn"); ctl.wait_for_timeout(250)
            plid = [p["id"] for p in pls if p.get("name") == "Prod Testliste"][0]
            ctl.select_option("#playlistSelect", plid); ctl.wait_for_timeout(200); ctl.click("#playlistLoadBtn"); ctl.wait_for_timeout(500)
            out["checks"]["manual_playlist_load"] = ctl.evaluate("()=>document.querySelectorAll('#manualQueueList .manual-queue-item').length") == 2
            ctl.click("#manualPlayQueueBtn"); e = wait_eng(lambda e: e["active"] and e["count"] == 2 and e["clip"] == "crossleg" and not e["transition"], 16.0)
            out["checks"]["manual_playlist_play"] = bool(e["active"] and e["count"] == 2)
            # selection change while playing: add & remove non-current entry without interrupting current clip
            before_clip = e["clip"]
            set_clip("stretch", True); ctl.wait_for_timeout(500)
            ea = wait_eng(lambda e: e["active"] and e["count"] == 3, 5.0)
            set_clip("stretch", False); ctl.wait_for_timeout(500)
            er = wait_eng(lambda e: e["active"] and e["count"] == 2 and e["clip"] == before_clip, 5.0)
            out["checks"]["manual_selection_change_while_playing"] = bool(ea["active"] and ea["count"] == 3 and er["active"] and er["count"] == 2 and er["clip"] == before_clip)
            ctl.click("#manualStopBtn"); ctl.wait_for_timeout(400)
            ctl.select_option("#playlistSelect", plid); ctl.wait_for_timeout(150); ctl.click("#playlistDeleteBtn"); ctl.wait_for_timeout(600)
            out["checks"]["manual_playlist_delete"] = not any(p["id"] == plid for p in (http("/api/cylinder/config")["config"].get("playlists") or []))
            # return to Live
            ctl.click("#manualAutoBtn"); e = wait_eng(lambda e: not e["active"], 6.0)
            st = ""
            for _ in range(30):
                ctl.wait_for_timeout(200); st = ctl.inner_text("#manualStatus")
                if "Automatischer Live-Modus" in st: break
            out["checks"]["manual_return_live"] = bool((not e["active"]) and "Automatischer Live-Modus" in st)
            # v86 natural base stance: idle base pool must never pick walking clips
            http("/api/cylinder/config", {"avatar": "mateo_busch", "outfit": "alltag", "private_mode": False, "activity": {"level": "normal", "schedule_enabled": False}}, "PUT")
            disp.wait_for_timeout(2200)
            out["checks"]["idle_base_not_walking"] = disp.evaluate("()=>{const e=window.__cylinder.engine; const p=e.catalog.filter(c=>c.group==='base_stand').map(c=>c.clip); return !p.includes('a2_gehstil_01') && !p.includes('a2_gehstil_02') && !['a2_gehstil_01','a2_gehstil_02','dance_step_touch'].includes(e.baseClip);}")
            # private gating in checkbox library (start from empty selection)
            ctl.click("#manualQueueClearBtn"); ctl.wait_for_timeout(300)
            select_cat("private"); ctl.wait_for_timeout(250)
            out["checks"]["manual_private_hidden_off"] = ctl.evaluate("()=>document.querySelectorAll('#manualCheckList input[type=checkbox]').length") == 0
            ctl.click("#privateToggle"); ctl.wait_for_timeout(1200)
            ctl.select_option("#outfitSelect", "nude"); m = wait_outfit("mateo_busch", "nude"); ctl.wait_for_timeout(2200)
            select_cat("private"); ctl.wait_for_timeout(300)
            n_priv = ctl.evaluate("()=>document.querySelectorAll('#manualCheckList input[type=checkbox]').length")
            out["checks"]["manual_private_listed_on"] = n_priv >= 10
            ctl.evaluate("()=>{const i=document.querySelector('#manualCheckList input[type=checkbox]'); if(i) i.click();}"); ctl.wait_for_timeout(350)
            ctl.click("#manualPlayQueueBtn")
            e = wait_eng(lambda e: e["active"] and str(e["clip"]).startswith("private_"), 12.0)
            out["checks"]["manual_private_play_allowed"] = bool(e["active"] and str(e["clip"]).startswith("private_"))
            ctl.click("#privateToggle"); ctl.wait_for_timeout(1800)
            e = eng()
            out["checks"]["manual_private_revoked_stops"] = (not e["active"]) or not str(e["clip"]).startswith("private_")
            select_cat("private"); ctl.wait_for_timeout(300)
            out["checks"]["manual_private_hidden_again"] = ctl.evaluate("()=>document.querySelectorAll('#manualCheckList input[type=checkbox]').length") == 0
            # voice preview via control UI
            ctl.select_option("#voiceSample", "greeting"); ctl.click("#previewBtn")
            info = ""
            for _ in range(100):
                ctl.wait_for_timeout(150)
                info = ctl.evaluate("()=>document.getElementById('previewInfo').textContent")
                if "Hörprobe:" in info:
                    break
            out["control_preview_info"] = info
            out["checks"]["control_preview_played"] = "Hörprobe:" in info and "ms Synthese" in info
            ctl.screenshot(path=str(ROOT / "docs/cylinder_v87/production_control.png"), full_page=True)
            out["page_errors"] = errs
            out["checks"]["no_page_errors"] = not errs
            browser.close()
    finally:
        try:
            restore = {k: orig[k] for k in ("avatar", "outfit", "private_mode", "outfits_by_avatar", "voice", "voice_es",
                                            "live", "mic_enabled", "spontaneous", "calibration", "activity", "playlists") if k in orig}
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

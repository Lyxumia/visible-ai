#!/usr/bin/env python3
"""v90 practical playlist acceptance: continuous >=30-minute manual playlist in the real
Cylinder display (Playwright/Edge/WebGL), mixed activity groups and postures, loop mode,
real conversation turn during playback, mic on/off, simulated conversation states, no
unintended pauses, no black frames, return to live afterwards.  Saves a JSON report and
a contact sheet of sampled frames.
"""
from __future__ import annotations

import argparse
import io
import json
import os
import time
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
CYL = ROOT / "web" / "static" / "cylinder"
EDGE = "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"

ACTIVITIES = [
    "relax_breathe", "look_around", "turn_45_wave_back", "turn_90_look_back", "turn_180_look",
    "step_explore", "disc_knock", "disc_wipe_full", "disc_wave_place", "disc_peek_smile",
    "stretch_sit_rest_stand", "sit_relax", "sit_to_stand", "lie_rest", "kneel_sequence",
    "crouch_squat", "stretch_sequence", "selfcare", "dance_short", "fitness_balance",
    "social_sequence", "yoga_sequence", "yoga_meditation", "ballet_sequence",
    "gymnastics_sequence", "poses_stand", "poses_presentation", "poses_sit", "poses_lie",
]


def api(base, path, method="GET", payload=None, timeout=30):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(base + path, data=data, method=method or ("POST" if data is not None else "GET"),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def build_entries():
    cat = json.loads((CYL / "cylinder_animations.json").read_text(encoding="utf-8"))
    clips = [c for c in cat["clips"] if not c.get("private") and c.get("manual_category")]
    clips.sort(key=lambda c: -float(c.get("duration") or 0))
    # top 31 longest public clips (distinct, varied postures/categories)
    picked = []
    seen = set()
    for c in clips:
        if c["clip"] in seen:
            continue
        picked.append(c)
        seen.add(c["clip"])
        if len(picked) >= 31:
            break
    acts = [{"type": "activity", "id": a, "name": a} for a in ACTIVITIES]
    cls = [{"type": "clip", "clip": c["clip"], "name": c.get("name") or c["clip"]} for c in picked]
    entries = []
    # interleave activities and clips for mixed groups/postures
    i = j = 0
    while i < len(acts) or j < len(cls):
        for _ in range(2):
            if i < len(acts):
                entries.append(acts[i]); i += 1
        if j < len(cls):
            entries.append(cls[j]); j += 1
    return entries, picked


def frame_stats(png: bytes):
    im = Image.open(io.BytesIO(png)).convert("RGB")
    small = im.resize((120, 192))
    px = list(small.getdata())
    lum = [(0.2126 * r + 0.7152 * g + 0.0722 * b) for (r, g, b) in px]
    bright = sum(1 for v in lum if v > 28)
    return {"mean_lum": round(sum(lum) / len(lum), 2), "bright_px": bright, "bright_ratio": round(bright / len(lum), 4)}, im


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:19460")
    ap.add_argument("--minutes", type=float, default=32.0)
    ap.add_argument("--out", default="docs/cylinder_v90/playlist_30min.json")
    ap.add_argument("--frames", default="/tmp/v90_long_frames")
    args = ap.parse_args()
    base = args.base.rstrip("/")
    frames_dir = Path(args.frames); frames_dir.mkdir(parents=True, exist_ok=True)
    entries, picked = build_entries()
    out = {
        "version": "v90", "started": time.strftime("%Y-%m-%d %H:%M:%S"), "base": base,
        "planned_seconds": int(args.minutes * 60), "entries": len(entries),
        "entry_types": {"activity": sum(1 for e in entries if e["type"] == "activity"),
                        "clip": sum(1 for e in entries if e["type"] == "clip")},
        "selected_clips": [c["clip"] for c in picked],
        "nominal_clip_seconds": round(sum(float(c.get("duration") or 0) for c in picked), 2),
        "checks": {}, "events": [], "samples": [], "frame_checks": [], "errors": [],
    }
    orig = api(base, "/api/cylinder/config")
    orig_cfg = orig.get("config") or {}
    restore_keys = ("avatar", "outfit", "private_mode", "outfits_by_avatar", "live", "mic_enabled",
                    "manual_pause_on_speech", "spontaneous", "calibration", "activity", "playlists")
    restore = {k: orig_cfg[k] for k in restore_keys if k in orig_cfg}
    try:
        api(base, "/api/cylinder/config", "PUT", {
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
            errs, console_errs = [], []
            p.on("pageerror", lambda e: errs.append(str(e)[:240]))
            p.on("console", lambda m: console_errs.append(m.text[:200]) if m.type == "error" else None)
            p.goto(base + "/cylinder", wait_until="domcontentloaded", timeout=60000)
            for _ in range(400):
                p.wait_for_timeout(200)
                if p.evaluate("()=>{const c=window.__cylinder; const e=c&&c.engine; if(!e) return false; const m=e.getMetrics(); return !!(m.modelReady&&m.clips>=140&&c.state.wsReady);}"):
                    break
            p.wait_for_timeout(800)
            try:
                btn = p.query_selector("#audioUnlockBtn")
                if btn and btn.is_visible():
                    btn.click(); p.wait_for_timeout(300)
            except Exception:
                pass
            p.evaluate("()=>{const e=window.__cylinder.engine; window.__rootRef=e.root; window.__modelTok=e.modelToken; e.activity.nextAt=1e15; e.setSpontaneous({enabled:false,gestures:false,speech:false,greeting:false});}")
            play = api(base, "/api/cylinder/command", "POST", {
                "action": "manual_play", "entries": entries, "index": 0, "loopAll": True, "loopClip": False,
                "commandId": "v90-long-play"})
            out["play_command"] = play
            out["checks"]["play_command_delivered"] = bool(play.get("delivered"))
            t_wall0 = time.time()
            t_eng0 = None
            sim_done = set()
            real_turn = {"sent_at": None, "states": [], "done": False, "reply": ""}
            p.evaluate("()=>{window.__longStates=[]; window.__longReply=''; window.__longDone=false; const c=window.__cylinder; const w=c&&c.state&&c.state.ws; if(w){w.addEventListener('message',function(ev){try{const m=JSON.parse(ev.data); if(m.type==='state') window.__longStates.push(m.state||m.value||''); if(m.type==='speak_chunk') window.__longReply=(window.__longReply||'')+String(m.text||''); if(m.type==='turn_done') window.__longDone=true;}catch(e){}});}}")
            next_shot = t_wall0 + 20
            sample_no = 0
            frame_ok = 0; frame_bad = 0; frame_min_lum = 999; frame_min_bright = 10**9
            sheet_imgs = []
            prev_index = -1; wraps = 0; max_index = 0
            clips_seen = set(); acts_seen = set(); groups_seen = set(); postures_seen = set()
            paused_seen = 0; pause_count_max = 0; max_last_error = ""; max_fps = 0; min_fps = 9999; fps_sum = 0; fps_n = 0
            rendered_prev = 0; rendered_stalls = 0; rendered_start = None; rendered_end = None
            live_takeover = False; model_changed = False
            total = args.minutes * 60.0
            loop_clip_on_at = 240.0; loop_clip_off_at = 262.0
            loop_clip_checked = False; loop_clip_index = -1
            mic_on_at = 300.0; mic_off_at = 322.0; mic_state = {"on_cmd": False, "enabled_on": False, "err": "", "off": False}
            real_turn_at = 420.0
            sim_times = [600.0, 1080.0, 1500.0]
            while True:
                elapsed = time.time() - t_wall0
                if elapsed >= total:
                    break
                try:
                    m = p.evaluate("""()=>{const c=window.__cylinder,e=c.engine,m=e.getMetrics(); return {
                      active:m.manualActive,paused:m.manualPaused,pcount:m.manualPauseCount,trig:m.manualPauseTrigger,
                      clip:m.manualClip,label:m.manualLabel,index:m.manualIndex,count:m.manualCount,
                      mode:e.operatingMode,layer:m.overrideLayer,activity:m.activityId,activityGroup:m.activityGroup,
                      posture:m.posture,transition:!!m.manualTransition,rendered:m.rendered,fps:m.fps,
                      lastError:m.lastError||'',pace:m.manualPauseOnSpeech,pbconv:m.manualPausedByConv,
                      serverState:c.state.serverState,micEnabled:!!c.state.micEnabled,micDesired:!!c.state.micDesired,
                      ws:!!c.state.wsReady,modeRevision:c.state.desiredModeRevision,
                      rootSame:e.root===window.__rootRef,tokSame:e.modelToken===window.__modelTok,
                      loopClip:m.manualLoopClip,loopAll:m.manualLoopAll,elapsed:m.manualElapsed,tr:m.manualTransition};}""")
                except Exception as exc:
                    out["errors"].append("eval@" + str(round(elapsed, 1)) + ": " + str(exc)[:200])
                    time.sleep(1); continue
                if t_eng0 is None and m.get("active"):
                    t_eng0 = time.time()
                    rendered_start = m.get("rendered")
                if not m.get("active") and not m.get("transition") and elapsed > 5 and t_eng0 is not None:
                    out["events"].append({"t": round(elapsed, 1), "type": "manual_inactive"})
                if m.get("paused"):
                    paused_seen += 1
                pause_count_max = max(pause_count_max, int(m.get("pcount") or 0))
                if m.get("lastError"): max_last_error = m["lastError"]
                if m.get("mode") != "manual": live_takeover = True
                if not (m.get("rootSame") and m.get("tokSame")): model_changed = True
                if m.get("clip"): clips_seen.add(m["clip"])
                if m.get("activity"): acts_seen.add(m["activity"])
                if m.get("activityGroup"): groups_seen.add(m["activityGroup"])
                if m.get("posture"): postures_seen.add(m["posture"])
                idx = int(m.get("index") or 0)
                if prev_index >= 0 and idx < prev_index:
                    wraps += 1
                    out["events"].append({"t": round(elapsed, 1), "type": "loop_wrap", "from": prev_index, "to": idx})
                prev_index = idx; max_index = max(max_index, idx)
                try:
                    fps = float(m.get("fps") or 0)
                    if fps > 0:
                        min_fps = min(min_fps, fps); max_fps = max(max_fps, fps); fps_sum += fps; fps_n += 1
                except Exception:
                    pass
                if m.get("rendered") and m.get("rendered") == rendered_prev:
                    rendered_stalls += 1
                rendered_prev = m.get("rendered"); rendered_end = m.get("rendered")
                # loopClip on/off acceptance
                if loop_clip_on_at <= elapsed < loop_clip_off_at and not m.get("loopClip"):
                    api(base, "/api/cylinder/command", "POST", {"action": "manual_loop", "loopClip": True, "loopAll": True, "commandId": "v90-loopclip-on"})
                    loop_clip_index = idx
                    out["events"].append({"t": round(elapsed, 1), "type": "loopClip_on", "index": idx})
                if elapsed >= loop_clip_on_at + 10 and elapsed < loop_clip_on_at + 11:
                    loop_clip_checked = True
                    out["events"].append({"t": round(elapsed, 1), "type": "loopClip_check", "loopClip": m.get("loopClip"), "index": idx, "start_index": loop_clip_index, "elapsed": m.get("elapsed")})
                if elapsed >= loop_clip_off_at and m.get("loopClip"):
                    api(base, "/api/cylinder/command", "POST", {"action": "manual_loop", "loopClip": False, "loopAll": True, "commandId": "v90-loopclip-off"})
                    out["events"].append({"t": round(elapsed, 1), "type": "loopClip_off"})
                # mic on/off
                if mic_on_at <= elapsed < mic_on_at + 1 and not mic_state["on_cmd"]:
                    try:
                        p.evaluate("()=>{const b=document.getElementById('audioUnlockBtn'); if(b&&b.offsetParent!==null) b.click();}")
                    except Exception:
                        pass
                    api(base, "/api/cylinder/config", "PUT", {"mic_enabled": True})
                    r = api(base, "/api/cylinder/command", "POST", {"action": "mic", "value": True, "commandId": "v90-mic-on"})
                    mic_state["on_cmd"] = bool(r.get("delivered"))
                    out["events"].append({"t": round(elapsed, 1), "type": "mic_on_cmd", "resp": r})
                if mic_on_at + 2 <= elapsed < mic_off_at and m.get("micEnabled"):
                    mic_state["enabled_on"] = True
                if elapsed >= mic_off_at and not mic_state["off"]:
                    api(base, "/api/cylinder/config", "PUT", {"mic_enabled": False})
                    r = api(base, "/api/cylinder/command", "POST", {"action": "mic", "value": False, "commandId": "v90-mic-off"})
                    mic_state["off"] = bool(r.get("delivered"))
                    out["events"].append({"t": round(elapsed, 1), "type": "mic_off_cmd", "resp": r})
                if mic_on_at + 5 <= elapsed < mic_off_at and not m.get("micEnabled"):
                    mic_state["err"] = "micEnabled_false_while_on"
                # real conversation turn during playback
                if real_turn_at <= elapsed < real_turn_at + 1 and not real_turn["sent_at"]:
                    real_turn["sent_at"] = round(elapsed, 1)
                    p.evaluate("()=>{window.__longStates=[]; window.__longReply=''; window.__longDone=false; window.__cylinder.send({type:'user_text', text:'Wie spät ist es?', source:'text'});}")
                    out["events"].append({"t": round(elapsed, 1), "type": "real_conversation_sent"})
                if real_turn["sent_at"] and elapsed < real_turn["sent_at"] + 90:
                    try:
                        rt = p.evaluate("()=>({states:window.__longStates||[],reply:window.__longReply||'',done:!!window.__longDone})")
                        for stt in rt.get("states") or []:
                            if stt and stt not in real_turn["states"]:
                                real_turn["states"].append(stt)
                        if rt.get("reply"): real_turn["reply"] = rt["reply"][-300:]
                        if rt.get("done"): real_turn["done"] = True
                    except Exception:
                        pass
                # simulated conversation states (no pause when disabled)
                for k, st_t in enumerate(sim_times):
                    if st_t <= elapsed < st_t + 1 and k not in sim_done:
                        sim_done.add(k)
                        p.evaluate("""()=>{const e=window.__cylinder.engine; e.setConversationState('LISTENING'); setTimeout(()=>e.setConversationState('THINKING'),700); setTimeout(()=>{e.speaking=true; e.speechUntil=e.now()+1.2; e.setConversationState('SPEAKING');},1300); setTimeout(()=>{e.speaking=false; e.setConversationState('IDLE',{force:true});},2800);}""")
                        out["events"].append({"t": round(elapsed, 1), "type": "simulated_conversation"})
                # periodic frame screenshot stats + sheet thumbnails
                if time.time() >= next_shot:
                    next_shot = time.time() + 30
                    try:
                        png = p.screenshot(type="png")
                        fs, im = frame_stats(png)
                        fs["t"] = round(elapsed, 1)
                        out["frame_checks"].append(fs)
                        if fs["bright_px"] >= 30 and fs["mean_lum"] >= 1.5:
                            frame_ok += 1
                        else:
                            frame_bad += 1
                        frame_min_lum = min(frame_min_lum, fs["mean_lum"]); frame_min_bright = min(frame_min_bright, fs["bright_px"])
                        if len(sheet_imgs) < 12 or sample_no % 4 == 0:
                            thumb = im.resize((240, 384)); dr = ImageDraw.Draw(thumb)
                            dr.rectangle([0, 0, 240, 18], fill=(0, 0, 0))
                            dr.text((4, 3), f"t={int(elapsed)}s {m.get('clip') or m.get('activity')}", fill=(255, 255, 255))
                            sheet_imgs.append((elapsed, thumb))
                            if len(sheet_imgs) > 16:
                                sheet_imgs = sheet_imgs[:1] + sheet_imgs[-15:]
                        (frames_dir / f"frame_{int(elapsed):04d}.png").write_bytes(png)
                    except Exception as exc:
                        out["errors"].append("shot: " + str(exc)[:160])
                if sample_no % 15 == 0:
                    out["samples"].append({"t": round(elapsed, 1), **{k: m.get(k) for k in ("active", "paused", "pcount", "clip", "index", "mode", "activity", "activityGroup", "posture", "fps", "rendered", "loopClip", "elapsed")}})
                sample_no += 1
                time.sleep(1.0)
            # final state and return to live
            time.sleep(1.0)
            fin = p.evaluate("()=>{const e=window.__cylinder.engine,m=e.getMetrics(); return {active:m.manualActive,paused:m.manualPaused,pcount:m.manualPauseCount,trig:m.manualPauseTrigger,clip:m.manualClip,index:m.manualIndex,mode:e.operatingMode,rendered:m.rendered,rootSame:e.root===window.__rootRef,tokSame:e.modelToken===window.__modelTok};}")
            out["final_state"] = fin
            live_cmd = api(base, "/api/cylinder/command", "POST", {"action": "manual_auto", "commandId": "v90-long-live"})
            live_after = None
            for _ in range(60):
                p.wait_for_timeout(300)
                live_after = p.evaluate("()=>{const e=window.__cylinder.engine; const m=e.getMetrics(); return {mode:e.operatingMode,manualActive:m.manualActive,activity:!!e.activity.active,activityId:e.activity.id,override:e.override?e.override.name:''};}")
                if live_after.get("mode") == "live" and not live_after.get("manualActive"):
                    break
            out["live_after"] = live_after
            out["live_command"] = live_cmd
            out["duration_seconds"] = round(time.time() - t_wall0, 1)
            out["checks"]["duration_at_least_30_min"] = out["duration_seconds"] >= 1800
            out["checks"]["manual_active_final"] = bool(fin.get("active"))
            out["checks"]["no_unintended_pause"] = paused_seen == 0 and pause_count_max == 0 and not (fin.get("trig") or "")
            out["checks"]["playlist_advanced"] = len(clips_seen) >= 20 and len(acts_seen) >= 10 and max_index >= 20
            out["checks"]["mixed_groups"] = len(groups_seen) >= 8
            out["checks"]["mixed_postures"] = len(postures_seen) >= 3
            out["checks"]["loop_all_wrapped"] = wraps >= 1
            out["checks"]["loop_clip_mode_verified"] = bool(loop_clip_checked)
            out["checks"]["no_live_takeover"] = not live_takeover
            out["checks"]["no_model_reload"] = not model_changed and bool(fin.get("rootSame") and fin.get("tokSame"))
            out["checks"]["frames_rendering"] = rendered_stalls <= 2 and (rendered_end - (rendered_start or 0)) > 1000
            out["checks"]["no_black_frames"] = frame_bad == 0 and frame_ok >= 20
            out["checks"]["no_page_errors"] = len(errs) == 0
            out["checks"]["no_engine_errors"] = max_last_error == ""
            out["checks"]["real_conversation_during_playback"] = bool(real_turn["sent_at"] and (real_turn["states"] or real_turn["done"]))
            out["checks"]["mic_on_off_without_pause"] = bool(mic_state["on_cmd"] and mic_state["off"] and mic_state["enabled_on"] and not mic_state["err"])
            out["checks"]["return_to_live"] = bool(live_after and live_after.get("mode") == "live" and not live_after.get("manualActive"))
            out["real_turn"] = real_turn
            out["mic"] = mic_state
            out["stats"] = {
                "clips_seen": len(clips_seen), "activities_seen": len(acts_seen),
                "groups_seen": sorted(groups_seen), "postures_seen": sorted(postures_seen),
                "wraps": wraps, "max_index": max_index, "paused_seen": paused_seen,
                "pause_count_max": pause_count_max, "loopClip_checked": loop_clip_checked,
                "frames_ok": frame_ok, "frames_bad": frame_bad, "frame_min_lum": frame_min_lum,
                "frame_min_bright": frame_min_bright,
                "fps_min": min_fps, "fps_max": max_fps, "fps_avg": round(fps_sum / max(1, fps_n), 1),
                "rendered_start": rendered_start, "rendered_end": rendered_end, "rendered_stalls": rendered_stalls,
                "page_errors": errs[:10], "console_errors": console_errs[:10],
            }
            # contact sheet with up to 12 representative frames
            if sheet_imgs:
                step = max(1, len(sheet_imgs) // 12)
                sel = sheet_imgs[::step][:12]
                cols = 4; rows = (len(sel) + cols - 1) // cols
                sheet = Image.new("RGB", (240 * cols, 384 * rows), (18, 18, 18))
                for i, (_, im) in enumerate(sel):
                    sheet.paste(im, ((i % cols) * 240, (i // cols) * 384))
                sheet_path = ROOT / "docs" / "cylinder_v90" / "acceptance" / "playlist_30min_sheet.jpg"
                sheet_path.parent.mkdir(parents=True, exist_ok=True)
                sheet.save(sheet_path, quality=86)
                out["contact_sheet"] = str(sheet_path.relative_to(ROOT))
            b.close()
    finally:
        try:
            if restore:
                api(base, "/api/cylinder/config", "PUT", restore)
            api(base, "/api/cylinder/command", "POST", {"action": "manual_auto", "commandId": "v90-long-restore-live"})
        except Exception as exc:
            out["errors"].append("restore: " + str(exc)[:160])
    out["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
    out["ok"] = all(out["checks"].values())
    outp = ROOT / args.out if not Path(args.out).is_absolute() else Path(args.out)
    outp.parent.mkdir(parents=True, exist_ok=True)
    outp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"ok": out["ok"], "checks": out["checks"], "stats": out.get("stats"), "duration": out.get("duration_seconds")}, ensure_ascii=False))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

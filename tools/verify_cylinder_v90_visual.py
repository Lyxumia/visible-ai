#!/usr/bin/env python3
"""v90 real-rendering visual acceptance for disc interactions (knock, look outside with
free eyes, wipe with separate microfiber cloth), all wipe stroke variants, and
posture-preserving transitions (stand->stand, sit->sit, lie->lie, sit->lie, floor->stand).
Records real MP4 videos, contact sheets and a JSON report with per-frame checks."""
from __future__ import annotations

import json
import math
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
EDGE = "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"
OUT = Path(os.environ.get("MATEO_VISUAL_OUT") or (ROOT / "docs" / "cylinder_v90"))
ACC = OUT / "acceptance"
VID = OUT / "videos"
TMP = Path("/tmp/v90_visual")
BASE = os.environ.get("MATEO_BASE", "http://127.0.0.1:19460")


def api(path, method="GET", payload=None, timeout=30):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method or ("POST" if data is not None else "GET"),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def cmd(payload):
    return api("/api/cylinder/command", "POST", payload)


def video_to_mp4(webm: Path, dst: Path):
    dst.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "0.6", "-i", str(webm), "-c:v", "libx264", "-preset", "fast",
                    "-crf", "25", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(dst)], check=True)


def video_stats(path: Path):
    cap = cv2.VideoCapture(str(path))
    fps = cap.get(cv2.CAP_PROP_FPS) or 25
    n = 0; min_bright = 10 ** 9; min_lum = 999; max_diff = 0; prev = None; bad = 0; frames = []
    while True:
        ok, fr = cap.read()
        if not ok:
            break
        n += 1
        small = cv2.resize(fr, (120, 192), interpolation=cv2.INTER_AREA)
        lum = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        mean = float(lum.mean()); bright = int((lum > 28).sum())
        min_bright = min(min_bright, bright); min_lum = min(min_lum, mean)
        if bright < 30 or mean < 1.5:
            bad += 1
        g = lum.astype(np.float32)
        if prev is not None:
            d = float(np.abs(g - prev).mean())
            if n > int(fps * 2):
                max_diff = max(max_diff, d)
        prev = g
        if n % max(1, int(fps)) == 0:
            frames.append(round(float(n / fps), 2))
    cap.release()
    dur = round(n / fps, 2) if fps else 0
    return {"frames": n, "fps": round(fps, 2), "duration_s": dur, "min_bright_px": min_bright,
            "min_mean_lum": round(min_lum, 2), "black_frames": bad, "max_frame_diff": round(max_diff, 2)}


def open_display(pw, video_dir: Path | None, name: str):
    if video_dir:
        video_dir.mkdir(parents=True, exist_ok=True)
    b = pw.chromium.launch(executable_path=EDGE, headless=True, args=[
        "--use-angle=metal", "--ignore-certificate-errors", "--autoplay-policy=no-user-gesture-required",
        "--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"])
    kw = dict(viewport={"width": 480, "height": 768}, ignore_https_errors=True, service_workers="block",
              permissions=["microphone"])
    if video_dir:
        kw["record_video_dir"] = str(video_dir)
        kw["record_video_size"] = {"width": 480, "height": 768}
    ctx = b.new_context(**kw)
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
            btn.click(); p.wait_for_timeout(250)
    except Exception:
        pass
    p.evaluate("()=>{const e=window.__cylinder.engine; window.__rootRef=e.root; window.__modelTok=e.modelToken; e.activity.nextAt=1e15; e.setSpontaneous({enabled:false,gestures:false,speech:false,greeting:false});}")
    return b, ctx, p, errs


def start_disc_monitor(p):
    p.evaluate("""()=>{
      const e=window.__cylinder.engine;
      const mon={running:true, byAct:{}, clothOutside:0, modelChanged:false, errors:[], t0:performance.now()};
      window.__v90mon=mon;
      function bucket(id){ if(!mon.byAct[id]) mon.byAct[id]={id:id, frames:0, contactFrames:0, maxPen:-99, maxKnPen:-99, minKnGap:99, eyesFalse:0, eyesPoseSamples:0, eyeClearMin:99, clothOutside:0, clothFrames:0, clothGapMin:99, clothGapMax:-99, clothPenMax:-99, wipeSweepFrames:0, wipeSweepCloseFrames:0, contactAt:0}; return mon.byAct[id]; }
      function tick(){
        if(!mon.running) return;
        const m=e.getMetrics();
        if(e.root!==window.__rootRef || e.modelToken!==window.__modelTok) mon.modelChanged=true;
        if(m.contactClothVisible && (m.contactKind!=='wipe' || !m.contactActive || !m.manualActive)){ mon.clothOutside++; }
        const aid=m.activityId || (m.manual && m.manual.currentClip) || '';
        if(m.contactActive && m.contactKind){
          const b=bucket(aid);
          b.contactFrames++;
          if(typeof m.contactPenetration==='number') b.maxPen=Math.max(b.maxPen,m.contactPenetration);
          if(typeof m.contactKnuckleGap==='number') b.minKnGap=Math.min(b.minKnGap,m.contactKnuckleGap);
          if(m.contactKind==='knock' && typeof m.contactPenetration==='number') b.maxKnPen=Math.max(b.maxKnPen,m.contactPenetration);
          if(m.contactKind==='peek'){
            if(m.contactWeight>0.9){ b.eyesPoseSamples++; if(!m.contactEyesFree) b.eyesFalse++; if(typeof m.contactEyeClearance==='number') b.eyeClearMin=Math.min(b.eyeClearMin,m.contactEyeClearance); }
          }
          if(m.contactKind==='wipe' && m.contactClothVisible){
            b.clothFrames++;
            if(typeof m.contactClothGap==='number'){ b.clothGapMin=Math.min(b.clothGapMin,m.contactClothGap); if(m.manualElapsed<8.0) b.clothGapMax=Math.max(b.clothGapMax,m.contactClothGap); }
            if(typeof m.contactClothPenetration==='number') b.clothPenMax=Math.max(b.clothPenMax,m.contactClothPenetration);
            if(m.manualElapsed>3.4 && m.manualElapsed<7.7 && typeof m.contactClothGap==='number'){
              b.wipeSweepFrames++;
              if(Math.abs(m.contactClothGap)<=0.02) b.wipeSweepCloseFrames++;
            }
            if(m.contactWipeVariant!==undefined && m.contactWipeVariant!==null) b.variant=m.contactWipeVariant;
          }
        }
        const actId=(m.manual && m.manual.active) ? (m.activityId || m.manual.currentClip) : '';
        if(actId){ bucket(actId).frames++; }
        requestAnimationFrame(tick);
      }
      requestAnimationFrame(tick);
    }""")


def disc_acceptance(pw, res):
    TMP.mkdir(parents=True, exist_ok=True)
    vdir = TMP / "video_disc"; shutil.rmtree(vdir, ignore_errors=True)
    b, ctx, p, errs = open_display(pw, vdir, "disc")
    try:
        api("/api/cylinder/config", "PUT", {"avatar": "mateo_bausch"}) if False else None
        cfg = api("/api/cylinder/config")["config"]
        api("/api/cylinder/config", "PUT", {"manual_pause_on_speech": False, "mic_enabled": False,
            "spontaneous": {"enabled": False, "gestures": False, "speech": False, "greeting": False},
            "activity": {"level": "normal", "schedule_enabled": False}})
        p.wait_for_timeout(1700)
        start_disc_monitor(p)
        entries = [{"type": "activity", "id": x, "name": x} for x in ("disc_knock", "disc_peek_smile", "disc_wipe_full")]
        play = cmd({"action": "manual_play", "entries": entries, "index": 0, "loopAll": False, "loopClip": False, "commandId": "v90-vis-disc"})
        shots = []
        t0 = time.time(); shot_flags = {"knock": 0, "peek": 0, "wipe": 0}
        last_wipe_shot = -10
        while time.time() - t0 < 41.0:
            try:
                m = p.evaluate("()=>{const e=window.__cylinder.engine,m=e.getMetrics();return {kind:m.contactKind,w:m.contactWeight,el:m.manualElapsed,act:m.activityId,active:m.manualActive,cloth:m.contactClothVisible,variant:m.contactWipeVariant};}")
            except Exception:
                break
            if m["kind"] == "knock" and m["w"] > 0.92 and shot_flags["knock"] < 2 and m["el"] > 1.6:
                name = f"knock_{shot_flags['knock']}"; p.screenshot(path=str(ACC / f"disc_{name}.png")); shots.append(name); shot_flags["knock"] += 1
            if m["kind"] == "peek" and m["w"] > 0.94 and shot_flags["peek"] < 2:
                if shot_flags["peek"] == 0 or m["el"] > 2.9:
                    name = f"peek_{shot_flags['peek']}"; p.screenshot(path=str(ACC / f"disc_{name}.png")); shots.append(name); shot_flags["peek"] += 1
            if m["kind"] == "wipe" and m["cloth"] and m["w"] > 0.9 and m["el"] > 3.2 and time.time() - last_wipe_shot > 0.85 and shot_flags["wipe"] < 7:
                name = f"wipe_{shot_flags['wipe']}"; p.screenshot(path=str(ACC / f"disc_{name}.png")); shots.append(name); shot_flags["wipe"] += 1; last_wipe_shot = time.time()
            if not m["active"] and time.time() - t0 > 6:
                break
            p.wait_for_timeout(120)
        mon = p.evaluate("()=>{window.__v90mon.running=false; const m=window.__v90mon; return {byAct:m.byAct, clothOutside:m.clothOutside, modelChanged:m.modelChanged};}")
        # sample all four wipe variants quickly (no video needed)
        variants_seen = set()
        for x in mon["byAct"].values():
            if x.get("variant") is not None: variants_seen.add(int(x["variant"]))
        tries = 0; variant_tries = []
        while len(variants_seen) < 4 and tries < 20:
            tries += 1
            p.evaluate("()=>window.__cylinder.engine.manualPlay({entries:[{type:'activity',id:'disc_wipe_full',name:'wipe'}],index:0,loopAll:false,loopClip:false})")
            tv = time.time(); got = None
            while time.time() - tv < 5.0:
                m = p.evaluate("()=>{const m=window.__cylinder.engine.getMetrics();return {kind:m.contactKind,w:m.contactWeight,v:m.contactWipeVariant,active:m.manualActive};}")
                if m["kind"] == "wipe" and m["w"] > 0.85 and m["v"] is not None:
                    got = int(m["v"]); variants_seen.add(got); break
                p.wait_for_timeout(80)
            variant_tries.append(got)
            p.evaluate("()=>window.__cylinder.engine.manualStop()")
            p.wait_for_timeout(350)
        cmd({"action": "manual_auto", "commandId": "v90-vis-disc-live"})
        p.wait_for_timeout(700)
        page = p; ctx.close(); b.close()
        vid_raw = None
        for f in sorted(vdir.glob("*.webm")):
            vid_raw = f
            break
        vid_dst = VID / "disc_interactions.mp4"
        if vid_raw:
            video_to_mp4(vid_raw, vid_dst)
            vstats = video_stats(vid_dst)
        else:
            vstats = {"error": "no video"}
        # checks
        knock = mon["byAct"].get("disc_knock", {})
        peek = mon["byAct"].get("disc_peek_smile", {})
        wipe = mon["byAct"].get("disc_wipe_full", {})
        checks = {
            "video_recorded": vid_dst.is_file() and vstats.get("frames", 0) > 500,
            "video_no_black_frames": vstats.get("black_frames") == 0 and vstats.get("min_bright_px", 0) >= 30,
            "knock_contact_frames": knock.get("contactFrames", 0) > 200,
            "knock_no_penetration": knock.get("maxPen", 99) <= 0.004,
            "knock_knuckle_touch": knock.get("minKnGap", 99) <= 0.02,
            "peek_pose_frames": peek.get("eyesPoseSamples", 0) > 150,
            "peek_eyes_always_free": peek.get("eyesFalse", 1) == 0,
            "peek_no_penetration": peek.get("maxPen", 99) <= 0.004,
            "wipe_cloth_frames": wipe.get("clothFrames", 0) > 150,
            "wipe_cloth_touches_curved_surface": wipe.get("clothGapMin", 99) <= 0.015 and wipe.get("clothPenMax", 99) <= 0.003,
            "wipe_no_hand_penetration": wipe.get("maxPen", 99) <= 0.004,
            "wipe_cloth_flush_majority": wipe.get("wipeSweepFrames", 0) > 100 and (wipe.get("wipeSweepCloseFrames", 0) / max(1, wipe.get("wipeSweepFrames", 1))) >= 0.85,
            "cloth_only_during_activity": mon.get("clothOutside", 1) == 0,
            "no_model_reload": not mon.get("modelChanged", True),
            "all_four_wipe_variants": len(variants_seen) == 4,
            "no_page_errors": len(errs) == 0,
        }
        # contact sheet
        imgs = []
        for name in shots:
            pth = ACC / f"disc_{name}.png"
            if pth.is_file():
                im = Image.open(pth).convert("RGB").resize((240, 384))
                dr = ImageDraw.Draw(im); dr.rectangle([0, 0, 240, 18], fill=(0, 0, 0)); dr.text((4, 3), name, fill=(255, 255, 255))
                imgs.append(im)
        if imgs:
            cols = 4; rows = (len(imgs) + cols - 1) // cols
            sheet = Image.new("RGB", (240 * cols, 384 * rows), (18, 18, 18))
            for i, im in enumerate(imgs):
                sheet.paste(im, ((i % cols) * 240, (i // cols) * 384))
            sheet.save(ACC / "disc_contact_sheet.jpg", quality=88)
        res["disc"] = {"checks": checks, "monitor": mon, "variants_seen": sorted(variants_seen), "variant_tries": variant_tries,
                       "video": {"file": str(vid_dst.relative_to(ROOT)), **vstats},
                       "play_command": play, "shots": shots}
    finally:
        try:
            ctx.close(); b.close()
        except Exception:
            pass


def transitions_acceptance(pw, res):
    vdir = TMP / "video_trans"; shutil.rmtree(vdir, ignore_errors=True)
    b, ctx, p, errs = open_display(pw, vdir, "trans")
    try:
        api("/api/cylinder/config", "PUT", {"manual_pause_on_speech": False, "mic_enabled": False,
            "spontaneous": {"enabled": False, "gestures": False, "speech": False, "greeting": False},
            "activity": {"level": "normal", "schedule_enabled": False}})
        p.wait_for_timeout(1700)
        p.evaluate("""()=>{
          const e=window.__cylinder.engine; const mon=window.__v90tr={running:true, samples:[], maxPelDelta:0, maxHeadDelta:-1, prev:null, footMin:99, footMax:-99, modelChanged:false, layerGaps:0, t0:performance.now()};
          const T=window.THREE, v=new T.Vector3();
          function wp(n){const b=e.bones[n]; if(!b) return 0; b.getWorldPosition(v); return v.y;}
          function tick(){ if(!mon.running) return; const m=e.getMetrics();
            if(e.root!==window.__rootRef || e.modelToken!==window.__modelTok) mon.modelChanged=true;
            const pel=wp('b__Pelvis__'), head=wp('b__Head__');
            if(mon.prev){ mon.maxPelDelta=Math.max(mon.maxPelDelta,Math.abs(pel-mon.prev.pel)); mon.maxHeadDelta=Math.max(mon.maxHeadDelta,Math.abs(head-mon.prev.head)); }
            mon.prev={pel:pel,head:head,t:performance.now()};
            mon.footMin=Math.min(mon.footMin,m.footY||0); mon.footMax=Math.max(mon.footMax,m.footY||0);
            if(m.manualActive && !m.overrideLayer) mon.layerGaps++;
            mon.samples.push([Math.round(performance.now()-mon.t0), m.manual.currentClip||'', m.posture||'', m.overrideLayer||'', +pel.toFixed(3), +head.toFixed(3), m.stageX||0, m.stageZ||0, m.stageYawDeg||0, !!m.manualTransition]);
            requestAnimationFrame(tick);
          }
          requestAnimationFrame(tick);
        }""")
        entries = [{"type": "clip", "clip": x} for x in ["stand", "breath", "ls_sit_floor_05", "ls_sit_floor_07", "a2lie_aufwachen_03", "a2lie_aufwachen_04", "stand"]]
        play = cmd({"action": "manual_play", "entries": entries, "index": 0, "loopAll": False, "loopClip": False, "commandId": "v90-vis-trans"})
        p.wait_for_timeout(900)
        steps = []
        def snap(tag):
            m = p.evaluate("()=>{const e=window.__cylinder.engine,m=e.getMetrics();return {clip:m.manual.currentClip,posture:m.posture,layer:m.overrideLayer,transition:!!m.manualTransition,active:m.manualActive,index:m.manualIndex,paused:m.manualPaused,label:m.manualLabel,phase:e.manual.transition?e.manual.transition.phase:-1,phases:e.manual.transition?e.manual.transition.phases.map(p=>p.clip+(p.offset?'@'+p.offset:'')):[]};}")
            steps.append({"tag": tag, **m}); return m
        shots = []
        def shot(name):
            p.screenshot(path=str(ACC / f"trans_{name}.png")); shots.append(name)
        snap("start_stand"); shot("01_stand")
        p.evaluate("()=>window.__cylinder.engine.manualNext()"); p.wait_for_timeout(120); snap("stand_to_stand_direct"); shot("02_stand_stand")
        p.wait_for_timeout(450); p.evaluate("()=>window.__cylinder.engine.manualNext()")
        p.wait_for_timeout(120); snap("stand_to_sit_begin"); shot("03_sit_descend")
        # sample during sit transition
        for k in range(6):
            p.wait_for_timeout(520); snap(f"stand_to_sit_progress_{k}")
        p.wait_for_timeout(1600); snap("sitting_ready"); shot("04_sitting")
        p.evaluate("()=>window.__cylinder.engine.manualNext()"); p.wait_for_timeout(100); snap("sit_to_sit_direct"); shot("05_sit_sit")
        p.wait_for_timeout(1500)
        p.evaluate("()=>window.__cylinder.engine.manualNext()"); p.wait_for_timeout(120); snap("sit_to_lie_begin"); shot("06_sit_lie_mid")
        for k in range(5):
            p.wait_for_timeout(400); snap(f"sit_to_lie_progress_{k}")
        p.wait_for_timeout(700); snap("lying_ready"); shot("07_lying")
        p.evaluate("()=>window.__cylinder.engine.manualNext()"); p.wait_for_timeout(100); snap("lie_to_lie_direct"); shot("08_lie_lie")
        p.wait_for_timeout(1600)
        p.evaluate("()=>window.__cylinder.engine.manualNext()"); p.wait_for_timeout(120); snap("lie_to_stand_begin"); shot("09_rise_start")
        for k in range(11):
            p.wait_for_timeout(500); snap(f"lie_to_stand_progress_{k}")
            if k in (2, 5, 8): shot(f"10_rise_{k}")
        p.wait_for_timeout(1200); snap("standing_end"); shot("11_stand_end")
        mon = p.evaluate("()=>{window.__v90tr.running=false; const m=window.__v90tr; delete m.prev; return m;}")
        # returns to live from lying via gentle rise (paused? test separate in behavior)
        cmd({"action": "manual_auto", "commandId": "v90-vis-trans-live"})
        p.wait_for_timeout(700)
        ctx.close(); b.close()
        vid_raw = None
        for f in sorted(vdir.glob("*.webm")):
            vid_raw = f; break
        vid_dst = VID / "transitions.mp4"
        if vid_raw:
            video_to_mp4(vid_raw, vid_dst); vstats = video_stats(vid_dst)
        else:
            vstats = {"error": "no video"}
        # analyze steps/monitor samples
        by_tag = {s["tag"]: s for s in steps}
        def sample_by_clip(clip):
            return [x for x in mon["samples"] if x[1] == clip]
        s_stand_stand = by_tag.get("stand_to_stand_direct", {})
        s_sit_sit = by_tag.get("sit_to_sit_direct", {})
        s_lie_lie = by_tag.get("lie_to_lie_direct", {})
        sit_samples = sample_by_clip("ls_sit_floor_05")
        lie_samples = sample_by_clip("a2lie_aufwachen_05")
        rise01 = sample_by_clip("a2_knien_01")
        # lie->stand uses a2_knien_02 prep then a2_knien_01 offset 10.3
        rise_pel = [x[4] for x in mon["samples"] if x[1] in ("a2_knien_02", "a2_knien_01") and x[0] > 60000]
        rise_phases = sorted(set(x[1] for x in mon["samples"] if x[1] in ("a2_knien_02", "a2_knien_01", "a2lie_aufwachen_05")))
        # sit->lie monotonic check from samples during bridge
        bridge = [x for x in mon["samples"] if x[1] == "a2lie_aufwachen_05"]
        # group into contiguous bridge runs and select the sit->lie lowering run (starts high)
        runs = []
        for x in bridge:
            if not runs or x[0] - runs[-1][-1][0] > 500:
                runs.append([x])
            else:
                runs[-1].append(x)
        runs = [r for r in runs if len(r) >= 10]
        bridge_run = max(runs, key=lambda r: r[0][5]) if runs else []
        bridge_heads = [x[5] for x in bridge_run]
        bridge_ups = sum(max(0.0, bridge_heads[i] - bridge_heads[i-1]) for i in range(1, len(bridge_heads)))
        sit_to_lie_begin = by_tag.get("sit_to_lie_begin", {})
        lie_ready = by_tag.get("lying_ready", {})
        # floor contacts in real lying/sitting clips (not during crossfades between postures)
        lie_only = [x for x in mon["samples"] if x[1] in ("a2lie_aufwachen_03", "a2lie_aufwachen_04")]
        lie_pel_max = max([x[4] for x in lie_only], default=9)
        sit_only = [x for x in mon["samples"] if x[1] in ("ls_sit_floor_05", "ls_sit_floor_07")]
        sit_pel_max = max([x[4] for x in sit_only], default=9)
        bridge_pel_max = max([x[4] for x in bridge_run], default=0)
        bridge_postures = sorted(set(x[2] for x in bridge_run))
        checks = {
            "video_recorded": vid_dst.is_file() and vstats.get("frames", 0) > 400,
            "video_no_black_frames": vstats.get("black_frames") == 0 and vstats.get("min_bright_px", 0) >= 30,
            "stand_to_stand_direct": s_stand_stand.get("clip") == "breath" and s_stand_stand.get("layer") == "manual" and not s_stand_stand.get("transition") and s_stand_stand.get("posture") == "standing",
            "stand_to_sit_uses_archive_transition": by_tag.get("stand_to_sit_begin", {}).get("posture") == "kneeling" and any("a2_knien_01" in ph for ph in (by_tag.get("stand_to_sit_begin", {}).get("phases") or [])),
            "sitting_reached": by_tag.get("sitting_ready", {}).get("clip") == "ls_sit_floor_05" and by_tag.get("sitting_ready", {}).get("posture") == "sitting",
            "sit_to_sit_direct": s_sit_sit.get("clip") == "ls_sit_floor_07" and s_sit_sit.get("layer") == "manual" and not s_sit_sit.get("transition") and s_sit_sit.get("posture") == "sitting",
            "sit_to_sit_keeps_sitting_height": bool(sit_only) and sit_pel_max < 0.75,
            "sit_to_lie_uses_recline_bridge": "a2lie_aufwachen_05" in (sit_to_lie_begin.get("phases") or []) and sit_to_lie_begin.get("posture") == "sitting",
            "sit_to_lie_natural_lowering": len(bridge_heads) > 20 and bridge_ups <= 0.38 and bridge_heads[-1] < bridge_heads[0] - 0.25 and bridge_pel_max < 0.95 and "standing" not in bridge_postures,
            "lying_reached": lie_ready.get("clip") == "a2lie_aufwachen_03" and lie_ready.get("posture") == "lying",
            "lie_to_lie_direct": s_lie_lie.get("clip") == "a2lie_aufwachen_04" and s_lie_lie.get("layer") == "manual" and not s_lie_lie.get("transition") and s_lie_lie.get("posture") == "lying",
            "lie_to_lie_keeps_floor_contact": bool(lie_only) and lie_pel_max < 0.45,
            "lie_to_stand_uses_archive_rise": "a2_knien_02" in rise_phases and "a2_knien_01" in rise_phases and by_tag.get("standing_end", {}).get("posture") == "standing",
            "ground_contact_preserved": abs(mon.get("footMin", 9)) < 0.03 and abs(mon.get("footMax", -9)) < 0.03,
            "no_override_gaps": mon.get("layerGaps", 0) == 0,
            "no_teleport_jump": mon.get("maxPelDelta", 9) < 0.09 and mon.get("maxHeadDelta", 9) < 0.12,
            "stage_not_reset": all(abs(x[6]) < 0.02 and abs(x[7]) < 0.02 and abs(x[8]) < 2 for x in mon["samples"]),
            "no_model_reload": not mon.get("modelChanged", True),
            "no_page_errors": len(errs) == 0,
        }
        imgs = []
        for name in shots:
            pth = ACC / f"trans_{name}.png"
            if pth.is_file():
                im = Image.open(pth).convert("RGB").resize((240, 384))
                dr = ImageDraw.Draw(im); dr.rectangle([0, 0, 240, 18], fill=(0, 0, 0)); dr.text((4, 3), name, fill=(255, 255, 255))
                imgs.append(im)
        if imgs:
            cols = 4; rows = (len(imgs) + cols - 1) // cols
            sheet = Image.new("RGB", (240 * cols, 384 * rows), (18, 18, 18))
            for i, im in enumerate(imgs):
                sheet.paste(im, ((i % cols) * 240, (i // cols) * 384))
            sheet.save(ACC / "transitions_contact_sheet.jpg", quality=88)
        res["transitions"] = {"checks": checks, "steps": steps, "video": {"file": str(vid_dst.relative_to(ROOT)), **vstats},
                              "stats": {"maxPelDelta": round(mon.get("maxPelDelta", 9), 4), "maxHeadDelta": round(mon.get("maxHeadDelta", 9), 4),
                                        "footMin": mon.get("footMin"), "footMax": mon.get("footMax"), "layerGaps": mon.get("layerGaps"),
                                        "sitPelMax": round(sit_pel_max, 3), "liePelMax": round(lie_pel_max, 3),
                                        "bridgeHeadUpSum": round(bridge_ups, 3), "bridgePelMax": round(bridge_pel_max, 3), "bridgePostures": bridge_postures,
                                        "bridgeHeadStart": round(bridge_heads[0], 3) if bridge_heads else None,
                                        "bridgeHeadEnd": round(bridge_heads[-1], 3) if bridge_heads else None,
                                        "risePhases": rise_phases, "samples": len(mon.get("samples", []))},
                              "play_command": play, "shots": shots}
    finally:
        try:
            ctx.close(); b.close()
        except Exception:
            pass


def main() -> int:
    ACC.mkdir(parents=True, exist_ok=True); VID.mkdir(parents=True, exist_ok=True)
    res = {"version": os.environ.get("MATEO_VISUAL_VERSION") or "v90", "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"), "base": BASE}
    try:
        with sync_playwright() as pw:
            disc_acceptance(pw, res)
            transitions_acceptance(pw, res)
            try:
                api("/api/cylinder/command", "POST", {"action": "manual_auto", "commandId": "v90-vis-final-live"})
            except Exception:
                pass
    finally:
        checks = {}
        for sec in ("disc", "transitions"):
            if sec in res:
                for k, v in res[sec]["checks"].items():
                    checks[sec + "." + k] = bool(v)
        res["checks"] = checks
        res["ok"] = bool(checks) and all(checks.values())
        p = OUT / "visual_acceptance.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(json.dumps({"ok": res["ok"], "checks": checks}, ensure_ascii=False))
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())

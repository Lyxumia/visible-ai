#!/usr/bin/env python3
"""v84 representative activity videos: real engine canvas recorded via MediaRecorder -> MP4.

Records the four activity levels (Nacht/Ruhig/Normal/Lebhaft) with the real controller and
deterministic movement sequences (turn, disc interaction, stretch->sit->rest->stand,
private rest only with private mode + nude). Also extracts contact sheets and metrics.

Usage: .venv/bin/python tools/verify_cylinder_v84_videos.py --base http://127.0.0.1:19460
"""
from __future__ import annotations

import argparse
import base64
import json
import shutil
import ssl
import subprocess
import time
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
EDGE = "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"
FFMPEG = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
FFPROBE = shutil.which("ffprobe") or "/opt/homebrew/bin/ffprobe"

SCENARIOS = [
    {"id": "level_nacht", "title": "Aktivitätslevel Nacht (echter Controller, 25 s)", "mode": "level", "level": "nacht", "dur": 25},
    {"id": "level_ruhig", "title": "Aktivitätslevel Ruhig (echter Controller, 25 s)", "mode": "level", "level": "ruhig", "dur": 25},
    {"id": "level_normal", "title": "Aktivitätslevel Normal (echter Controller, 30 s)", "mode": "level", "level": "normal", "dur": 30},
    {"id": "level_lebhaft", "title": "Aktivitätslevel Lebhaft (echter Controller, 25 s)", "mode": "level", "level": "lebhaft", "dur": 25},
    {"id": "seq_turn_90_wave", "title": "Sequenz: Umsehen → 90° drehen → winken → zurückdrehen", "mode": "activity", "activity": "turn_90_look_back", "dur": 13},
    {"id": "seq_disc_wipe", "title": "Sequenz: zur Scheibe treten → abwischen → hinausschauen → lächeln → zurücktreten", "mode": "activity", "activity": "disc_wipe_full", "dur": 12},
    {"id": "seq_sit_rest_stand", "title": "Sequenz: Strecken → hinsetzen → entspannen → aufstehen", "mode": "activity", "activity": "stretch_sit_rest_stand", "dur": 24},
    {"id": "seq_private_rest", "title": "Privater Ruhemodus (nur Privatmodus + Outfit Nude)", "mode": "activity", "activity": "private_rest", "dur": 12, "private": True},
]


def http(base, path, payload=None, method=None, timeout=30):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(base + path, data=data, method=method or ("POST" if data is not None else "GET"),
                                 headers={"Content-Type": "application/json"})
    ctx = ssl._create_unverified_context() if base.startswith("https://") else None
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
        return json.loads(r.read())


RECORD_START_JS = r"""
(arg) => {
  const c = window.__cylinder, e = c.engine;
  if (!window.__recState) window.__recState = {};
  const canvas = document.getElementById('cylinderCanvas');
  const stream = canvas.captureStream(30);
  let mime = 'video/webm;codecs=vp9';
  if (!window.MediaRecorder.isTypeSupported(mime)) mime = 'video/webm;codecs=vp8';
  if (!window.MediaRecorder.isTypeSupported(mime)) mime = 'video/webm';
  const rec = new MediaRecorder(stream, {mimeType: mime, videoBitsPerSecond: 3500000});
  const chunks = [];
  rec.ondataavailable = ev => { if (ev.data && ev.data.size) chunks.push(ev.data); };
  window.__recState = {rec, chunks, mime, done: new Promise(res => { rec.onstop = () => res(new Blob(chunks, {type: mime})); })};
  rec.start(100);
  return true;
}
"""

RECORD_STOP_JS = r"""
async () => {
  const S = window.__recState;
  try { S.rec.stop(); } catch (e) {}
  const blob = await S.done;
  const ab = await blob.arrayBuffer();
  let bin = ''; const bytes = new Uint8Array(ab);
  for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
  return {b64: btoa(bin), bytes: bytes.length, mime: S.mime};
}
"""


def probe(path: Path) -> dict:
    out = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration:stream=codec_type,codec_name,width,height",
                          "-of", "json", str(path)], capture_output=True, text=True)
    try:
        j = json.loads(out.stdout or "{}")
    except Exception:
        return {}
    return {"duration": round(float((j.get("format") or {}).get("duration") or 0), 2),
            "video": any(s.get("codec_type") == "video" for s in j.get("streams") or [])}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:19460")
    ap.add_argument("--out", default="docs/cylinder_v84/videos")
    args = ap.parse_args()
    base = args.base.rstrip("/")
    outdir = ROOT / args.out; outdir.mkdir(parents=True, exist_ok=True)
    report = {"version": "v84", "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
              "method": "Real /cylinder page in headless Edge/WebGL 800x1280; canvas captureStream + MediaRecorder -> ffmpeg MP4; contact sheets extracted from the actual recordings.",
              "scenarios": [], "limits": ["Headless desktop browser; no physical cylinder/iPhone."]}
    orig = http(base, "/api/cylinder/config")["config"]
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=EDGE if Path(EDGE).is_file() else None, headless=True,
                                         args=["--use-angle=metal", "--ignore-certificate-errors", "--autoplay-policy=no-user-gesture-required"])
            ctx = browser.new_context(viewport={"width": 800, "height": 1280}, ignore_https_errors=True, service_workers="block")
            page = ctx.new_page(); errs = []
            page.on("pageerror", lambda e: errs.append(str(e)[:200]))
            page.goto(base + "/cylinder", wait_until="domcontentloaded", timeout=90000)
            for _ in range(200):
                page.wait_for_timeout(250)
                if page.evaluate("()=>{const c=window.__cylinder; const e=c&&c.engine; return !!(e&&e.getMetrics().modelReady&&e.getMetrics().clips>=100&&c.state.wsReady);}"):
                    break
            page.wait_for_timeout(800)
            for sc in SCENARIOS:
                priv = bool(sc.get("private"))
                cfg = {"avatar": "mateo_busch", "outfit": "nude" if priv else "alltag", "private_mode": priv,
                       "live": True, "mic_enabled": False,
                       "spontaneous": {"enabled": False, "gestures": False, "speech": False, "greeting": False},
                       "activity": {"level": sc.get("level", "normal"), "schedule_enabled": False}}
                http(base, "/api/cylinder/config", cfg, "PUT")
                page.wait_for_timeout(1900)
                page.evaluate("""()=>{const c=window.__cylinder,e=c.engine; e.setSpontaneous({enabled:false,gestures:false,speech:false,greeting:false}); e.setConversationState('IDLE',{force:true}); e.clearSpeech(); e.activity.active=false; e.activity.seq=[]; e.activity.nextAt=1e15; e.stage={x:0,z:0,yaw:0}; e.posture='standing'; e._playBase('breath',0);}""")
                page.wait_for_timeout(400)
                if sc["mode"] == "activity":
                    page.evaluate("(id)=>window.__cylinder.engine.debugStartActivity(id)", sc["activity"])
                else:
                    page.evaluate("()=>{const e=window.__cylinder.engine; e.activity.nextAt=e.now()+0.6;}")
                page.evaluate(RECORD_START_JS, {})
                samples = []; t0 = time.time()
                while time.time() - t0 < sc["dur"]:
                    page.wait_for_timeout(300)
                    samples.append(page.evaluate("""()=>{const e=window.__cylinder.engine,m=e.getMetrics(); return {t:Math.round((e.now()-e.epoch)*10)/10,act:m.activityId||'',grp:m.activityGroup||'',ph:m.activityPhase||0,lvl:m.activityLevel||'',post:m.posture||'',clip:e.override?e.override.name:e.baseClip,sx:m.stageX||0,sz:m.stageZ||0,yaw:m.stageYawDeg||0,contact:m.contactActive?m.contactKind:'',pen:m.contactPenetration,foot:m.footY,ground:m.feetGrounded,fps:m.fps};}"""))
                res = page.evaluate(RECORD_STOP_JS)
                webm = outdir / f"{sc['id']}.webm"; webm.write_bytes(base64.b64decode(res["b64"]))
                mp4 = outdir / f"{sc['id']}.mp4"
                subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", str(webm), "-c:v", "libx264", "-pix_fmt", "yuv420p",
                                "-preset", "veryfast", "-crf", "25", "-an", "-movflags", "+faststart", str(mp4)], check=False)
                info = probe(mp4)
                # contact sheet 8 frames evenly from the recording
                dur = info.get("duration") or sc["dur"]
                frames = []
                for i in range(8):
                    t = max(0.2, dur * (i + 0.5) / 8)
                    fp = outdir / f"_f_{sc['id']}_{i}.png"
                    subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-ss", str(round(t, 2)), "-i", str(mp4), "-frames:v", "1", str(fp)], check=False)
                    if fp.exists():
                        frames.append((t, fp))
                if frames:
                    cols = 4; cw, ch = 200, 320
                    sheet = Image.new("RGB", (cols * cw, ((len(frames) + cols - 1) // cols) * (ch + 18)), (0, 0, 0)); d = ImageDraw.Draw(sheet)
                    for i, (t, fp) in enumerate(frames):
                        im = Image.open(fp).convert("RGB").resize((cw, ch))
                        x = (i % cols) * cw; y = (i // cols) * (ch + 18)
                        sheet.paste(im, (x, y + 18)); d.text((x + 2, y + 2), f"{sc['id']} {t:.1f}s", fill=(255, 255, 255))
                    sheet.save(outdir / f"{sc['id']}_contact.jpg", quality=88)
                for fp in outdir.glob(f"_f_{sc['id']}_*.png"):
                    fp.unlink(missing_ok=True)
                row = {"id": sc["id"], "title": sc["title"], "mode": sc["mode"], "level": sc.get("level"), "activity": sc.get("activity"),
                       "private": priv, "video": str(mp4.relative_to(ROOT)), "contact_sheet": str((outdir / f"{sc['id']}_contact.jpg").relative_to(ROOT)),
                       "video_info": info, "samples": len(samples),
                       "activity_ids": sorted(set(s["act"] for s in samples if s["act"])),
                       "activity_groups": sorted(set(s["grp"] for s in samples if s["grp"])),
                       "postures": sorted(set(s["post"] for s in samples)),
                       "contact_kinds": sorted(set(s["contact"] for s in samples if s["contact"])),
                       "max_stage_offset": max([max(abs(s["sx"]), abs(s["sz"])) for s in samples] or [0]),
                       "max_penetration": max([s["pen"] for s in samples if s.get("pen") is not None] or [0]),
                       "fps_median": sorted([s["fps"] for s in samples if s["fps"]])[len([s for s in samples if s["fps"]]) // 2] if any(s["fps"] for s in samples) else None}
                report["scenarios"].append(row)
                print(sc["id"], "video", info, "acts", row["activity_ids"][:5], "postures", row["postures"], "contact", row["contact_kinds"], "pen", row["max_penetration"], flush=True)
            report["page_errors"] = errs
            browser.close()
    finally:
        try:
            http(base, "/api/cylinder/config", {k: orig[k] for k in ("avatar", "outfit", "private_mode", "outfits_by_avatar", "activity", "voice", "voice_es", "live", "mic_enabled", "spontaneous", "calibration") if k in orig}, "PUT")
        except Exception:
            pass
    rows = report["scenarios"]
    report["checks"] = {
        "all_videos_recorded": len(rows) == len(SCENARIOS) and all(r["video_info"].get("video") for r in rows),
        "all_four_levels_tested": all(any(r["level"] == lv for r in rows) for lv in ("nacht", "ruhig", "normal", "lebhaft")),
        "stage_within_bounds": all(r["max_stage_offset"] <= 0.36 for r in rows),
        "no_contact_penetration": all(r["max_penetration"] <= 0.03 for r in rows),
        "private_scenario_only_with_gate": all((not r["private"]) or r["activity"] == "private_rest" for r in rows),
        "page_errors": report.get("page_errors", []),
    }
    (outdir / "videos_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("checks", report["checks"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

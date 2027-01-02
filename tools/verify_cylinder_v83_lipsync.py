#!/usr/bin/env python3
"""v83 lip-sync evidence: record real browser renderings with real local TTS audio + timeline.

For each sample the real server TTS preview endpoint synthesizes WAV + viseme timeline;
the Cylinder page plays that audio while recording the canvas (video) and the same audio
(WebAudio MediaStreamDestination) into a WebM, converted with ffmpeg to MP4. Also extracts
a contact sheet of mouth frames and collects real engine jaw/lip metrics during speech.

Usage: .venv/bin/python tools/verify_cylinder_v83_lipsync.py --base http://127.0.0.1:19460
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

SAMPLES = [
    {"id": "de_greeting", "title": "Deutsch · Begrüßung", "sample": "greeting", "lang": "de", "emotion": "freundlich",
     "text": "Hallo, ich bin Mateo. Schön, dass du da bist!"},
    {"id": "de_emotional", "title": "Deutsch · emotionale Antwort", "sample": "emotional", "lang": "de", "emotion": "fröhlich",
     "text": "Ich freue mich wirklich, dass du da bist. Das bedeutet mir viel!"},
    {"id": "de_long", "title": "Deutsch · längerer Text", "sample": "long", "lang": "de", "emotion": "freundlich",
     "text": "Guten Abend! Ich habe heute viel nachgedacht und möchte dir eine kleine Geschichte erzählen: Von einem Spaziergang am Meer, einem warmen Kaffee und dem Gefühl, dass alles genau so sein darf, wie es ist."},
    {"id": "es_sentence", "title": "Spanisch · Satz", "sample": "spanish", "lang": "es", "emotion": "fröhlich",
     "text": "¡Hola! ¿Cómo estás? Me alegra mucho verte. Vamos a hablar un poco en español."},
]


def http(base: str, path: str, payload=None, method=None, timeout=60):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(base + path, data=data, method=method or ("POST" if data is not None else "GET"),
                                 headers={"Content-Type": "application/json"})
    ctx = ssl._create_unverified_context() if base.startswith("https://") else None
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as res:
        return json.loads(res.read())


def probe(path: Path) -> dict:
    out = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration:stream=codec_type,codec_name,width,height,sample_rate,channels",
                          "-of", "json", str(path)], capture_output=True, text=True)
    try:
        j = json.loads(out.stdout or "{}")
    except Exception:
        return {}
    streams = j.get("streams") or []
    return {"duration": round(float((j.get("format") or {}).get("duration") or 0), 2),
            "video": any(s.get("codec_type") == "video" for s in streams),
            "audio": any(s.get("codec_type") == "audio" for s in streams),
            "streams": streams}


RECORD_JS = r"""
async (arg) => {
  const { url, timeline, emotion } = arg;
  const e = window.__cylinder.engine;
  const canvas = document.getElementById('cylinderCanvas');
  e.clearSpeech(); e.setConversationState('IDLE', {force:true}); e.setEmotion(emotion || 'freundlich');
  await new Promise(r => setTimeout(r, 350));
  const actx = window.__recCtx || (window.__recCtx = new (window.AudioContext || window.webkitAudioContext)());
  if (actx.state === 'suspended') { try { await actx.resume(); } catch (err) {} }
  const buf = await fetch(url, {credentials:'same-origin'}).then(r => r.arrayBuffer()).then(ab => actx.decodeAudioData(ab));
  const dest = actx.createMediaStreamDestination();
  const src = actx.createBufferSource(); src.buffer = buf; src.connect(dest);
  const vstream = canvas.captureStream(30);
  const stream = new MediaStream();
  vstream.getVideoTracks().forEach(t => stream.addTrack(t));
  dest.stream.getAudioTracks().forEach(t => stream.addTrack(t));
  let mime = 'video/webm;codecs=vp9,opus';
  if (!window.MediaRecorder.isTypeSupported(mime)) mime = 'video/webm;codecs=vp8,opus';
  if (!window.MediaRecorder.isTypeSupported(mime)) mime = 'video/webm';
  const rec = new MediaRecorder(stream, {mimeType: mime, videoBitsPerSecond: 3500000, audioBitsPerSecond: 96000});
  const chunks = [];
  rec.ondataavailable = ev => { if (ev.data && ev.data.size) chunks.push(ev.data); };
  const done = new Promise(res => { rec.onstop = () => res(new Blob(chunks, {type: mime})); });
  rec.start(100);
  const samples = [];
  const timer = setInterval(() => {
    const m = e.getMetrics();
    samples.push({t: Math.round(m.time*1000)/1000, state: m.state, jaw: m.jawAngleDeg || 0,
      lip: m.lipClosure || 0, mouth: m.mouthState || null, expr: m.emotion});
  }, 40);
  await new Promise(r => setTimeout(r, 350));
  const startAt = actx.currentTime + 0.18;
  const engineStart = e.now() + Math.max(0, startAt - actx.currentTime);
  e.addTimeline(timeline || null, engineStart, buf.duration);
  src.start(startAt);
  await new Promise(r => setTimeout(r, (buf.duration + 0.9) * 1000));
  clearInterval(timer);
  try { rec.stop(); } catch (err) {}
  const blob = await done;
  try { src.disconnect(); } catch (err) {}
  vstream.getTracks().forEach(t => { try { t.stop(); } catch (err) {} });
  const ab = await blob.arrayBuffer();
  let bin = ''; const bytes = new Uint8Array(ab);
  for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
  const b64 = btoa(bin);
  // summary metrics around speaking frames only
  const sp = samples.filter(s => s.state === 'SPEAKING' || (s.mouth && (s.mouth.jaw > 0.02 || s.mouth.lower > 0.02 || s.mouth.close > 0.02)));
  const maxJaw = Math.max(...samples.map(s => s.jaw), 0);
  const maxLip = Math.max(...samples.map(s => s.lip), 0);
  const openFrames = sp.filter(s => s.mouth && (s.mouth.jaw > 0.05 || s.mouth.lower > 0.05)).length;
  const closeFrames = sp.filter(s => s.mouth && s.mouth.close > 0.5).length;
  const widthFrames = sp.filter(s => s.mouth && s.mouth.width > 0.3).length;
  const roundFrames = sp.filter(s => s.mouth && s.mouth.round > 0.3).length;
  return {ok: true, mime, bytes: bytes.length, b64, audio_duration: buf.duration, samples: samples.length,
    summary: {speaking_frames: sp.length, max_jaw_deg: Math.round(maxJaw*10)/10, max_lip_closure: Math.round(maxLip*100)/100,
      open_frames: openFrames, close_frames: closeFrames, width_frames: widthFrames, round_frames: roundFrames,
      expressions_seen: Array.from(new Set(sp.map(s => s.expr)))}};
}
"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:19460")
    ap.add_argument("--out", default="docs/cylinder_v83/lipsync")
    ap.add_argument("--avatar", default="mateo_mateo")
    args = ap.parse_args()
    base = args.base.rstrip("/")
    outdir = ROOT / args.out
    outdir.mkdir(parents=True, exist_ok=True)
    report = {"version": "v83-v91", "avatar": args.avatar, "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
              "method": "Real server TTS preview WAV + viseme timeline played in real Cylinder page (headless Edge/WebGL); canvas + same audio recorded via MediaRecorder, converted with ffmpeg. Visual inspection via extracted contact sheets.",
              "limits": ["Headless desktop browser; no physical cylinder/iPhone/microphone."],
              "samples": [], "checks": {}}
    original = http(base, "/api/cylinder/config").get("config") or {}
    http(base, "/api/cylinder/config", {"avatar": args.avatar, "outfit": "alltag", "private_mode": False,
                                        "live": True, "mic_enabled": False,
                                        "spontaneous": {"enabled": False, "gestures": False, "speech": False, "greeting": False}}, "PUT")
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=EDGE if Path(EDGE).is_file() else None, headless=True,
                                         args=["--use-angle=metal", "--ignore-certificate-errors",
                                               "--autoplay-policy=no-user-gesture-required"])
            ctx = browser.new_context(viewport={"width": 800, "height": 1280}, ignore_https_errors=True, service_workers="block")
            page = ctx.new_page()
            errs = []
            page.on("pageerror", lambda e: errs.append(str(e)[:250]))
            page.goto(base + "/cylinder", wait_until="domcontentloaded", timeout=60000)
            for _ in range(160):
                page.wait_for_timeout(250)
                m = page.evaluate("()=>{const e=window.__cylinder&&window.__cylinder.engine; const m=e&&e.getMetrics?e.getMetrics():null; return m?{ready:m.modelReady,clips:m.clips}:null;}")
                if m and m.get("ready") and m.get("clips", 0) >= 40:
                    break
            page.wait_for_timeout(900)
            for s in SAMPLES:
                preview_text = s["text"]
                if args.avatar != "mateo_mateo":
                    names = {"sun_jian_qi": "Sun Jian Qi", "lorenz_walter": "Lorenz Walter", "mateo_mateo": "Mateo Mateo"}
                    preview_text = preview_text.replace("Mateo", names.get(args.avatar, args.avatar))
                prev = http(base, "/api/cylinder/voice/preview", {"sample": "lipsync_custom", "text": preview_text,
                                                                  "lang": s["lang"], "avatar": args.avatar,
                                                                  "emotion": s["emotion"]})
                res = page.evaluate(RECORD_JS, {"url": prev["url"], "timeline": prev.get("timeline"), "emotion": s["emotion"]})
                webm = outdir / f"{s['id']}.webm"
                webm.write_bytes(base64.b64decode(res["b64"]))
                mp4 = outdir / f"{s['id']}.mp4"
                subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", str(webm), "-c:v", "libx264", "-pix_fmt", "yuv420p",
                                "-preset", "veryfast", "-crf", "24", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(mp4)],
                               check=False)
                wav = outdir / f"{s['id']}.wav"
                if prev.get("url"):
                    try:
                        with urllib.request.urlopen(prev["url"], timeout=30) as r:
                            wav.write_bytes(r.read())
                    except Exception:
                        pass
                # contact sheet from real recorded MP4 frames (speech window)
                sheet = outdir / f"{s['id']}_contact.jpg"
                dur = probe(mp4).get("duration") or (prev.get("duration") or 3) + 1.2
                times = [round(0.55 + i * 0.28, 2) for i in range(10)]
                frames = []
                for i, t in enumerate(times):
                    if t > max(0.6, dur - 0.15):
                        break
                    fp = outdir / f"_f_{s['id']}_{i}.png"
                    subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-ss", str(t), "-i", str(mp4), "-frames:v", "1", str(fp)], check=False)
                    if fp.exists():
                        frames.append((t, fp))
                if frames:
                    cols = min(5, len(frames)); rows = (len(frames) + cols - 1) // cols
                    cw, ch = 220, 240
                    sheet_im = Image.new("RGB", (cols * cw, rows * (ch + 20)), (0, 0, 0))
                    d = ImageDraw.Draw(sheet_im)
                    for i, (t, fp) in enumerate(frames):
                        im = Image.open(fp).crop((325, 230, 475, 390)).resize((cw, ch))
                        x = (i % cols) * cw; y = (i // cols) * (ch + 20)
                        sheet_im.paste(im, (x, y + 20)); d.text((x + 4, y + 4), f"{t:.2f}s", fill=(255, 255, 255))
                    sheet_im.save(sheet, quality=92)
                for fp in outdir.glob(f"_f_{s['id']}_*.png"):
                    fp.unlink(missing_ok=True)
                info = probe(mp4)
                row = {"id": s["id"], "title": s["title"], "avatar": args.avatar, "text": preview_text, "emotion": s["emotion"],
                       "preview_tts_ms": prev.get("tts_ms"), "audio_duration": prev.get("duration"),
                       "voice": prev.get("voice"), "voice_es": prev.get("voice_es"),
                       "video": str(mp4.relative_to(ROOT)), "webm": str(webm.relative_to(ROOT)),
                       "wav": str(wav.relative_to(ROOT)), "contact_sheet": str(sheet.relative_to(ROOT)),
                       "video_info": info, "metrics": res["summary"], "recording_bytes": res["bytes"]}
                report["samples"].append(row)
                print(s["id"], row["metrics"], "video", info.get("duration"), info.get("video"), info.get("audio"), flush=True)
            report["page_errors"] = errs
            browser.close()
    finally:
        try:
            http(base, "/api/cylinder/config", original, "PUT")
        except Exception:
            pass
    ok_rows = report["samples"]
    report["checks"] = {
        "all_videos_recorded": len(ok_rows) == len(SAMPLES) and all(r["video_info"].get("video") and r["video_info"].get("audio") for r in ok_rows),
        "all_videos_have_audio": all(r["video_info"].get("audio") for r in ok_rows),
        "max_jaw_deg": max([r["metrics"]["max_jaw_deg"] for r in ok_rows] or [0]),
        "jaw_within_limit": all(r["metrics"]["max_jaw_deg"] <= 7.5 for r in ok_rows),
        "lip_closure_observed": all(r["metrics"]["max_lip_closure"] >= 0.5 for r in ok_rows),
        "width_and_round_shapes_observed": all(r["metrics"]["width_frames"] > 0 and r["metrics"]["round_frames"] > 0 for r in ok_rows),
        "expressions_visible_while_speaking": all(len(r["metrics"]["expressions_seen"]) > 0 for r in ok_rows),
        "page_errors": report.get("page_errors", []),
    }
    (outdir / "lipsync_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("checks", report["checks"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""v84 audio probe: records the real played assistant audio + chunk scheduling/timing.

Opens /cylinder in headless Edge, taps state.master (real AudioContext output) into a
ScriptProcessor recorder, logs every speak_chunk arrival and every scheduled
AudioBufferSource start vs. the common timeline. Saves real WAV recordings and
measures audible gaps (>0.18s) between chunks / inside a turn and chunk-boundary text.

Usage: .venv/bin/python tools/audio_gap_probe.py --base http://127.0.0.1:19460 --out docs/cylinder_v84/audio_probe.json --wav-dir docs/cylinder_v84/audio
"""
from __future__ import annotations

import argparse
import base64
import json
import ssl
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
EDGE = "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"
PROMPTS = [
    ("long_companion", "Erzähl mir ausführlich, was dich als Companion ausmacht und was dir wichtig ist."),
    ("story", "Erzähl mir eine kleine Geschichte über einen ruhigen Nachmittag am Meer."),
    ("friendship", "Gib mir bitte eine längere, ausführliche Antwort über Freundschaft."),
]


def http(base, path, payload=None, method=None, timeout=60):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(base + path, data=data, method=method or ("POST" if data is not None else "GET"),
                                 headers={"Content-Type": "application/json"})
    ctx = ssl._create_unverified_context() if base.startswith("https://") else None
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
        return json.loads(r.read())


INIT_JS = r"""
(() => {
  window.__audioProbe = { starts: [], rec: false, frames: [], sr: 0, bargein: 0 };
  const AC = window.AudioContext || window.webkitAudioContext;
  if (AC) {
    const orig = AC.prototype.createBufferSource;
    AC.prototype.createBufferSource = function () {
      const src = orig.call(this); const ctx = this; const s0 = src.start;
      src.start = function (when) {
        try { window.__audioProbe.starts.push({ now: ctx.currentTime, when: Number(when) || 0, dur: src.buffer ? src.buffer.duration : 0, at: performance.now() }); } catch (e) {}
        return s0.apply(this, arguments);
      };
      return src;
    };
  }
})();
"""

TAP_JS = r"""
() => {
  const c = window.__cylinder; const ctx = c && c.state && c.state.audioCtx;
  if (!ctx || !c.state.master) return false;
  if (window.__audioProbe.tap) return true;
  const proc = ctx.createScriptProcessor(4096, 1, 1);
  const gain = ctx.createGain(); gain.gain.value = 0;
  c.state.master.connect(proc); proc.connect(gain); gain.connect(ctx.destination);
  const P = window.__audioProbe; P.sr = ctx.sampleRate;
  proc.onaudioprocess = (ev) => { if (P.rec) P.frames.push(new Float32Array(ev.inputBuffer.getChannelData(0))); };
  P.tap = { proc, gain };
  return true;
}
"""

EXPORT_JS = r"""
() => {
  const P = window.__audioProbe; const sr = P.sr || 48000;
  let total = 0; for (const f of P.frames) total += f.length;
  const all = new Float32Array(total); let off = 0;
  for (const f of P.frames) { all.set(f, off); off += f.length; }
  const pcm = new Int16Array(total);
  for (let i = 0; i < total; i++) { const s = Math.max(-1, Math.min(1, all[i])); pcm[i] = s < 0 ? Math.round(s * 32768) : Math.round(s * 32767); }
  const ab = new ArrayBuffer(44 + total * 2); const dv = new DataView(ab);
  function wr(o, s) { for (let i = 0; i < s.length; i++) dv.setUint8(o + i, s.charCodeAt(i)); }
  wr(0, 'RIFF'); dv.setUint32(4, 36 + total * 2, true); wr(8, 'WAVE'); wr(12, 'fmt ');
  dv.setUint32(16, 16, true); dv.setUint16(20, 1, true); dv.setUint16(22, 1, true);
  dv.setUint32(24, sr, true); dv.setUint32(28, sr * 2, true); dv.setUint16(32, 2, true); dv.setUint16(34, 16, true);
  wr(36, 'data'); dv.setUint32(40, total * 2, true);
  new Int16Array(ab, 44, total).set(pcm);
  let bin = ''; const bytes = new Uint8Array(ab);
  for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
  return { wav_b64: btoa(bin), samples: total, sr };
}
"""

ANALYZE_JS = r"""
() => {
  const P = window.__audioProbe; const sr = P.sr || 48000;
  let total = 0; for (const f of P.frames) total += f.length;
  const all = new Float32Array(total); let off = 0;
  for (const f of P.frames) { all.set(f, off); off += f.length; }
  const hop = Math.round(sr * 0.01); const win = Math.round(sr * 0.03);
  const rms = [];
  for (let i = 0; i + win <= total; i += hop) {
    let s = 0; for (let j = 0; j < win; j += 4) { const v = all[i + j]; s += v * v; }
    rms.push(Math.sqrt(s / Math.ceil(win / 4)));
  }
  const peak = Math.max(...rms, 0);
  const thr = Math.max(0.006, peak * 0.04);
  let first = -1, last = -1;
  for (let i = 0; i < rms.length; i++) { if (rms[i] >= thr) { if (first < 0) first = i; last = i; } }
  const gaps = []; let gs = -1;
  for (let i = 0; i < rms.length; i++) {
    if (rms[i] < thr) { if (gs < 0) gs = i; }
    else { if (gs >= 0) { const dur = (i - gs) * 0.01; if (dur >= 0.18 && gs > first && i < last) gaps.push({ start: +(gs * 0.01).toFixed(2), dur: +dur.toFixed(2) }); gs = -1; } }
  }
  return { audio_s: +(total / sr).toFixed(2), peak_rms: +peak.toFixed(4), gaps: gaps, gap_count: gaps.length, max_gap_s: gaps.length ? Math.max(...gaps.map(g => g.dur)) : 0,
    leading_s: first >= 0 ? +(first * 0.01).toFixed(2) : 0, trailing_s: last >= 0 ? +((rms.length - last) * 0.01).toFixed(2) : 0 };
}
"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:19460")
    ap.add_argument("--out", default="docs/cylinder_v84/audio_probe.json")
    ap.add_argument("--wav-dir", default="docs/cylinder_v84/audio")
    ap.add_argument("--tag", default="")
    args = ap.parse_args()
    base = args.base.rstrip("/")
    outdir = ROOT / args.wav_dir; outdir.mkdir(parents=True, exist_ok=True)
    report = {"version": "v84", "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"), "base": base,
              "method": "Real /cylinder page in headless Edge; state.master tapped to ScriptProcessor -> real WAV; speak_chunk WS frames and AudioBufferSource.start times logged; gaps measured from actual output RMS.",
              "turns": [], "checks": {}}
    orig = http(base, "/api/cylinder/config")["config"]
    http(base, "/api/cylinder/config", {"avatar": "mateo_busch", "outfit": "alltag", "private_mode": False, "live": True, "mic_enabled": False,
                                        "voice": "piper:de_DE-thorsten-medium", "voice_es": "piper:es_ES-sharvard-medium",
                                        "spontaneous": {"enabled": False, "gestures": False, "speech": False, "greeting": False}}, "PUT")
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=EDGE if Path(EDGE).is_file() else None, headless=True,
                                         args=["--use-angle=metal", "--ignore-certificate-errors", "--autoplay-policy=no-user-gesture-required"])
            context = browser.new_context(viewport={"width": 800, "height": 1280}, ignore_https_errors=True, service_workers="block")
            page = context.new_page()
            page.add_init_script(INIT_JS)
            errs = []
            page.on("pageerror", lambda e: errs.append(str(e)[:200]))
            chunks = []
            sent = []

            def on_ws(ws):
                def on_recv(payload):
                    try:
                        j = json.loads(payload if isinstance(payload, str) else payload.decode("utf-8"))
                    except Exception:
                        return
                    if j.get("type") == "speak_chunk":
                        chunks.append({"t": round(time.time(), 3), "turn_id": j.get("turn_id"), "index": j.get("index"),
                                       "text": j.get("text"), "duration": j.get("duration"), "tts_ms": j.get("tts_ms"),
                                       "has_audio": bool(j.get("audio")), "timeline": bool(j.get("timeline"))})
                    elif j.get("type") in ("turn_done", "interrupted", "state"):
                        chunks.append({"t": round(time.time(), 3), "type": j.get("type"), "state": j.get("state"), "chunks": j.get("chunks")})
                ws.on("framereceived", on_recv)
                ws.on("framesent", lambda p: sent.append({"t": round(time.time(), 3), "payload": str(p)[:200]}))
            page.on("websocket", on_ws)
            page.goto(base + "/cylinder", wait_until="domcontentloaded", timeout=90000)
            for _ in range(160):
                page.wait_for_timeout(250)
                if page.evaluate("()=>{const c=window.__cylinder; const e=c&&c.engine; return !!(e&&e.getMetrics().modelReady&&e.getMetrics().clips>=40&&c.state.wsReady);}"):
                    break
            page.wait_for_timeout(700)
            page.evaluate("()=>window.__cylinder.state.engine.notifyInteraction()")
            if not page.evaluate(TAP_JS):
                # audio context not created yet -> trigger unlock/audio
                page.evaluate("()=>window.__cylinder.state.engine.sessionGreeting()")
                page.wait_for_timeout(500)
                page.evaluate(TAP_JS)
            for key, prompt in PROMPTS:
                chunks.clear(); sent.clear()
                page.evaluate("()=>{const P=window.__audioProbe; P.starts=[]; P.frames=[]; P.rec=true;}")
                t0 = time.time()
                http(base, "/api/cylinder/command", {"action": "say", "text": prompt})
                # wait for turn to start and finish
                started = False; first_audio = None
                while time.time() - t0 < 75:
                    page.wait_for_timeout(80)
                    m = page.evaluate("()=>{const c=window.__cylinder,e=c.engine,m=e.getMetrics(); return {state:m.state,turn:!!(c.state.turn&&c.state.turn.active),chunks:c.state.lastChunkCount,reply:c.state.lastReplyText,speech:m.speechActive};}")
                    if m["speech"] and first_audio is None:
                        first_audio = round(time.time() - t0, 3)
                    if m["state"] == "SPEAKING":
                        started = True
                    if started and m["state"] in ("IDLE", "RESTING") and not m["turn"]:
                        break
                page.wait_for_timeout(300)
                page.evaluate("()=>{window.__audioProbe.rec=false;}")
                analysis = page.evaluate(ANALYZE_JS)
                exp = page.evaluate(EXPORT_JS)
                wav = outdir / f"{args.tag + '_' if args.tag else ''}{key}.wav"
                wav.write_bytes(base64.b64decode(exp["wav_b64"]))
                starts = page.evaluate("()=>window.__audioProbe.starts")
                speak = [c for c in chunks if "text" in c]
                turns = [c for c in chunks if c.get("type") in ("turn_done", "interrupted")]
                # scheduling gaps: positive gap between cursor (prev when+dur) and next when
                sched = []
                cursor = 0.0
                for s in starts:
                    if s["when"] <= 0 or not s["dur"]:
                        continue
                    if cursor > 0:
                        gap = s["when"] - cursor
                        late = s["now"] - cursor
                        sched.append({"gap_s": round(gap, 3), "late_s": round(late, 3), "when": round(s["when"], 2), "now": round(s["now"], 2)})
                    cursor = max(cursor, s["when"] + s["dur"])
                row = {"id": key, "prompt": prompt, "first_audio_s": first_audio, "wall_s": round(time.time() - t0, 2),
                       "reply": page.evaluate("()=>window.__cylinder.state.lastReplyText"),
                       "chunk_count": len(speak),
                       "chunks": [{"index": c.get("index"), "text": c.get("text"), "duration": c.get("duration"), "tts_ms": c.get("tts_ms")} for c in speak],
                       "turn_events": turns, "interrupt_sent": any("interrupt" in s.get("payload", "") for s in sent),
                       "scheduling": sched, "audio": analysis, "wav": str(wav.relative_to(ROOT)),
                       "max_sched_gap_s": max([x["gap_s"] for x in sched] or [0]),
                       "max_late_s": max([x["late_s"] for x in sched] or [0])}
                report["turns"].append(row)
                print(key, "chunks", len(speak), "first", first_audio, "audio", analysis["audio_s"], "gaps", analysis["gap_count"],
                      "max_gap", analysis["max_gap_s"], "sched_gap", row["max_sched_gap_s"], "late", row["max_late_s"], "interrupt", row["interrupt_sent"], flush=True)
            report["page_errors"] = errs
            browser.close()
    finally:
        try:
            http(base, "/api/cylinder/config", {k: orig[k] for k in ("avatar", "outfit", "private_mode", "outfits_by_avatar", "voice", "voice_es", "live", "mic_enabled", "spontaneous", "calibration") if k in orig}, "PUT")
        except Exception:
            pass
    rows = report["turns"]
    report["checks"] = {
        "all_turns_answered": all(r["reply"] for r in rows),
        "no_interrupt_sent": not any(r["interrupt_sent"] for r in rows),
        "no_chunk_gap_gt_0_18": all(r["max_sched_gap_s"] <= 0.18 for r in rows),
        "no_audio_gap_gt_0_42": all(r["audio"]["max_gap_s"] <= 0.42 for r in rows),
        "median_first_audio_s": sorted([r["first_audio_s"] for r in rows if r["first_audio_s"] is not None])[len([r for r in rows if r["first_audio_s"] is not None]) // 2] if any(r["first_audio_s"] is not None for r in rows) else None,
    }
    p = ROOT / args.out; p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("checks", report["checks"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

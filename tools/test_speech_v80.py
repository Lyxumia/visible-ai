#!/usr/bin/env python3
"""v80 practical 30-turn speech-output stress test (local isolated browser).

The test drives 30 different text interactions (short/medium/long answers) through
the real client + server LLM + Piper TTS + WebAudio playback.  Playback timing is
captured by wrapping AudioBufferSourceNode.start (actual scheduled starts and
audible leading/trailing margins) and WebSocket speak_chunk arrivals.  Living
Mode is running with a sofa animation; every fourth turn additionally starts a
real apartment room travel while the answer is being generated/spoken to expose
speech under animation/room-change load.

Outputs docs/v80_speech_test.json with per-turn and aggregate metrics and honest
limits (headless Edge/WebAudio on Mac, synthetic text trigger, no acoustic
speaker/iPhone measurement).
"""
from __future__ import annotations

import argparse
import json
import math
import re
import statistics
import subprocess
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
EDGE = "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"

PROMPTS = [
    ("de", "Hey, wie geht es dir heute?"),
    ("de", "Erzähl mir in drei Sätzen, was du heute Schönes erlebt hast."),
    ("de", "Ich hatte heute ziemlich viel Stress, ehrlich gesagt."),
    ("de", "Was hältst du von einem entspannten Abend zu Hause? Beschreibe ihn in drei Sätzen."),
    ("de", "Glaubst du, wir sollten morgen früh laufen gehen?"),
    ("de", "Was kochst du heute Abend?"),
    ("de", "Was machst du gerade?"),
    ("de", "Wo ist Johnny?"),
    ("de", "Wer ist noch zu Hause?"),
    ("de", "Was hast du heute schon gemacht?"),
    ("de", "Was macht ihr heute Abend?"),
    ("de", "Hast du gerade Zeit für mich?"),
    ("de", "Warum bist du in der Küche?"),
    ("de", "Kannst du mir ein paar Wörter auf Spanisch beibringen? Nenne drei und erkläre sie kurz."),
    ("de", "Erzähl mir in drei Sätzen, was du heute erlebt hast."),
    ("de", "Was ist dir heute Besonderes passiert? Berichte kurz und lebendig."),
    ("de", "Und was machst du danach?"),
    ("de", "Wie war das Wetter heute bei dir?"),
    ("de", "Hast du einen guten Filmtipp für heute Abend? Erzähle kurz, worum es geht."),
    ("de", "Was hilft dir persönlich am besten gegen Stress? Nenne drei Dinge und erkläre sie."),
    ("de", "Sag mir drei schöne spanische Wörter und erklär sie kurz."),
    ("de", "Wie sagt man auf Spanisch: Ich freue mich auf morgen?"),
    ("es", "Hola Mateo, ¿cómo estás hoy?"),
    ("es", "Me gustaría practicar español contigo."),
    ("de", "Ich war heute im Park spazieren und habe die Sonne genossen. Erzähl mir etwas Aufmunterndes."),
    ("de", "Erzähl mir etwas Aufmunterndes für den Abend."),
    ("de", "Was würdest du heute Abend kochen, wenn du könntest? Beschreibe es in drei Sätzen."),
    ("de", "Kannst du mir einen kurzen Tipp für einen entspannten Abend geben? Erkläre ihn in zwei Sätzen."),
    ("de", "Was macht dich glücklich?"),
    ("de", "Danke, das war schön. Bis später!"),
]

HOOK = r"""
(function(){
  window.__v80Speech = {starts: [], stops: [], chunks: [], done: [], errors: [], interrupted: [], wsClose: 0};
  var OrigWS = window.WebSocket;
  if (OrigWS) {
    var W = function(url, protos){ var ws = protos ? new OrigWS(url, protos) : new OrigWS(url); ws.addEventListener('message', function(ev){
      try { var m = JSON.parse(ev.data); var now = performance.now();
        if (m.type === 'speak_chunk') window.__v80Speech.chunks.push({t: now, turn: m.turn_id, index: m.index, part: m.part, streaming: !!m.streaming, dur: Number(m.duration)||0, tts_ms: m.tts_ms || null, text: String(m.text || '').slice(0, 220)});
        else if (m.type === 'turn_done') window.__v80Speech.done.push({t: now, turn: m.turn_id, chunks: m.chunks, duration: m.total_duration, latency_ms: m.latency_ms});
        else if (m.type === 'interrupted') window.__v80Speech.interrupted.push({t: now, wall: Date.now(), reason: m.reason || '', turn: m.turn_id});
        else if (m.type === 'error') window.__v80Speech.errors.push({t: now, code: m.code, message: String(m.message || '').slice(0, 180)});
      } catch(e){}
    }); ws.addEventListener('close', function(){ window.__v80Speech.wsClose++; }); return ws; };
    W.prototype = OrigWS.prototype; W.CONNECTING=0; W.OPEN=1; W.CLOSING=2; W.CLOSED=3; window.WebSocket = W;
  }
  var AC = window.AudioContext || window.webkitAudioContext;
  if (AC) {
    var OAC = AC;
    var WAC = function(){ var c = new OAC(...arguments); window.__v80AudioCtx = c; return c; };
    WAC.prototype = OAC.prototype; window.AudioContext = WAC; window.webkitAudioContext = WAC;
  }
  var OStart = AudioBufferSourceNode.prototype.start;
  AudioBufferSourceNode.prototype.start = function(when, offset, dur){
    try {
      if (!this.__mateoMicInject) {
        var ctx = this.context || window.__v80AudioCtx;
        var now = ctx ? ctx.currentTime : 0;
        var target = (typeof when === 'number') ? when : now;
        var leadMs = 0, trailMs = 0, bufDur = this.buffer ? this.buffer.duration : 0;
        try {
          if (this.buffer) {
            var ch = this.buffer.getChannelData(0), n = ch.length, peak = 0;
            for (var pi = 0; pi < n; pi += 19) { var av = Math.abs(ch[pi]); if (av > peak) peak = av; }
            var thr = Math.max(0.0025, peak * 0.012), first = -1, last = -1;
            for (var si = 0; si < n; si++) { if (Math.abs(ch[si]) > thr) { if (first < 0) first = si; last = si; } }
            if (first >= 0) { leadMs = first / this.buffer.sampleRate * 1000; trailMs = (n - 1 - last) / this.buffer.sampleRate * 1000; }
          }
        } catch(eEdge){}
        window.__v80Speech.starts.push({wall: Date.now(), perf: performance.now(), ctxNow: now, when: target, dur: bufDur,
          ctxDelayMs: Math.max(0, target - now) * 1000, leadMs: leadMs, trailMs: trailMs});
      }
    } catch(e){}
    return OStart.apply(this, arguments);
  };
  if (window.AudioBufferSourceNode && AudioBufferSourceNode.prototype.stop) {
    var OStop = AudioBufferSourceNode.prototype.stop;
    AudioBufferSourceNode.prototype.stop = function(){
      try { if (!this.__mateoMicInject) window.__v80Speech.stops.push({t: performance.now(), wall: Date.now()}); } catch(e){}
      return OStop.apply(this, arguments);
    };
  }
  window.addEventListener('error', function(e){ window.__v80Speech.errors.push({type:'window_error', message: String(e.message || e).slice(0, 180)}); });
})();
"""


def stats(vals):
    vals = [v for v in vals if isinstance(v, (int, float)) and math.isfinite(v)]
    if not vals:
        return None
    s = sorted(vals)
    return {"n": len(s), "median": round(statistics.median(s), 2), "p95": round(s[min(len(s) - 1, int(round(0.95 * (len(s) - 1))))], 2),
            "min": round(s[0], 2), "max": round(s[-1], 2), "mean": round(statistics.mean(s), 2)}


def _server_cpu_seconds(pid: int | None) -> float | None:
    if not pid:
        return None
    try:
        out = subprocess.check_output(["ps", "-o", "time=", "-p", str(pid)], text=True, timeout=3).strip()
    except Exception:
        return None
    m = re.match(r"^(?:(\d+):)?(\d+):(\d+(?:\.\d+)?)$", out)
    if not m:
        return None
    h = int(m.group(1) or 0); mi = int(m.group(2)); sec = float(m.group(3))
    return h * 3600.0 + mi * 60.0 + sec


def _find_server_pid(port: int) -> int | None:
    try:
        out = subprocess.check_output(["pgrep", "-f", f"uvicorn app.main:app.*--port {port}"], text=True, timeout=3)
        pids = [int(x) for x in out.split() if x.strip()]
        return pids[0] if pids else None
    except Exception:
        return None


def audible_gaps(starts: list[dict], threshold_ms: float = 40.0) -> list[float]:
    iv = []
    for s in starts:
        dur = float(s.get("dur") or 0.0)
        lead = float(s.get("leadMs") or 0.0) / 1000.0
        trail = float(s.get("trailMs") or 0.0) / 1000.0
        a0 = float(s.get("when") or 0.0) + lead
        a1 = max(a0, float(s.get("when") or 0.0) + dur - trail)
        if a1 > a0:
            iv.append((a0, a1))
    iv.sort()
    gaps = []
    for (a1, b1), (a2, b2) in zip(iv, iv[1:]):
        gap = (a2 - b1) * 1000.0
        if gap > threshold_ms:
            gaps.append(round(gap, 1))
    return gaps


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:19453")
    ap.add_argument("--out", default="docs/v80_speech_test.json")
    ap.add_argument("--rounds", type=int, default=30)
    ap.add_argument("--server-pid", type=int, default=0)
    ap.add_argument("--skip-barge-in", action="store_true")
    args = ap.parse_args()
    port_m = re.search(r":(\d+)(?:/|$)", args.base)
    server_pid = args.server_pid or _find_server_pid(int(port_m.group(1)) if port_m else 0)
    out_path = ROOT / args.out
    out_path.parent.mkdir(parents=True, exist_ok=True)
    report = {
        "version": "v80",
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "method": "Headless Edge/WebGL+WebAudio on Mac against isolated local server; 30 different text-triggered German/Spanish interactions; real local LLM + Piper TTS + WebAudio playback; Living mode active with sofa animation and periodic real room travel during speech generation.",
        "limits": [
            "Text-triggered interactions (no microphone ASR/acoustic measurement in this run).",
            "Headless Edge chromium audio timing, not physical iPhone/Safari speaker measurement.",
            "Local Mac CPU timings; Windows Spooky latency differs and is measured separately where available.",
        ],
        "rounds": [],
    }
    with sync_playwright() as pw:
        exe = EDGE if Path(EDGE).is_file() else None
        browser = pw.chromium.launch(executable_path=exe, headless=True,
                                     args=["--use-angle=metal", "--autoplay-policy=no-user-gesture-required"])
        ctx = browser.new_context(viewport={"width": 1280, "height": 850}, service_workers="block")
        ctx.add_init_script(HOOK)
        page = ctx.new_page()
        page.goto(args.base + "/?v80_speech_test=1", wait_until="domcontentloaded")
        page.wait_for_timeout(3200)
        if page.locator("#unlockBtn").is_visible():
            page.locator("#unlockBtn").click()
        for _ in range(120):
            page.wait_for_timeout(250)
            if page.evaluate("(()=>{const c=window.__mateoDebugClient&&window.__mateoDebugClient();return !!(c&&c.loadedAvatar&&!c._loadingNow&&c._packsLoaded&&Object.keys(c._packsLoaded).length>=4&&!c._packsPending)})()"):
                break
        # Open chat and start a real sofa animation / Living activity so speech runs with animation active.
        page.locator("#btnChat").click()
        page.wait_for_timeout(300)
        try:
            if page.locator("#quickActivityBtn").is_visible():
                page.locator("#quickActivityBtn").click()
                page.wait_for_timeout(250)
                page.locator("#quickActivitySearch").fill("seated")
                page.wait_for_timeout(400)
                row = page.locator('[data-quick-activity="seated"]')
                if row.count():
                    row.first.click()
                else:
                    page.keyboard.press("Escape")
        except Exception:
            pass
        page.wait_for_timeout(900)
        report["start_state"] = page.evaluate("""()=>{const d=window.__mateoDebug();const c=window.__mateoDebugClient();
          let renderer=''; try { const gl=c.renderer&&c.renderer.getContext&&c.renderer.getContext(); const ext=gl&&gl.getExtension('WEBGL_debug_renderer_info');
            renderer=gl?String(gl.getParameter(ext?ext.UNMASKED_RENDERER_WEBGL:gl.RENDERER)||''):''; } catch(e){}
          return {clip:c.currentClip, livingMode:d.livingMode, room:(window.__mateoDebugWorld()||{}).state?.primary?.room,
                  gpu_renderer:renderer, ua:navigator.userAgent};}""")
        report["server_pid"] = server_pid
        rooms = ["kitchen", "bathroom", "living", "study", "bedroom"]
        prompt_list = PROMPTS[:args.rounds]
        for idx, (lang, prompt) in enumerate(prompt_list):
            # Clear per-turn hook buffers.
            page.evaluate("()=>{const s=window.__v80Speech; s.starts.length=0; s.stops.length=0; s.chunks.length=0; s.done.length=0; s.errors.length=0; s.interrupted.length=0;}")
            # Wait for idle/listening-ready.
            for _ in range(120):
                st = page.evaluate("(()=>{const d=window.__mateoDebug(); return {idle:d.sessionState==='idle'&&!d.turnActive&&!d.rec&&!d.transcribing, ttsReady:!!window.__v80AudioCtx};})()")
                if st["idle"]:
                    break
                page.wait_for_timeout(250)
            page.locator("#chatInput").fill(prompt)
            cpu0 = _server_cpu_seconds(server_pid)
            send_perf = page.evaluate("performance.now()")
            page.locator("#chatSend").click()
            # Every fourth interaction start a real room travel while the answer is being produced/spoken.
            travel_info = None
            if idx % 4 == 3:
                page.wait_for_timeout(250)
                target_room = rooms[(idx // 4) % len(rooms)]
                travel_info = page.evaluate("(r)=>{try{return window.__mateoDebugWorldTravel('primary', r);}catch(e){return {ok:false,error:String(e)};}}", target_room)
                if isinstance(travel_info, dict):
                    travel_info = {"target": target_room, "ok": bool(travel_info.get("ok")), "travel_s": (travel_info.get("plan") or {}).get("travel_s")}
            # Wait for response chunks + audio finish + idle again.
            t_start = time.time()
            wait_done_ok = False
            while time.time() - t_start < 120:
                page.wait_for_timeout(200)
                st = page.evaluate("""()=>{const d=window.__mateoDebug(); const s=window.__v80Speech;
                  const now=Date.now();
                  let audioEnd=0; for(const x of s.starts){ const e=(x.wall||now)+Math.max(0,(x.dur||0))*1000; if(e>audioEnd) audioEnd=e; }
                  return {chunks:s.chunks.length, done:s.done.length, starts:s.starts.length, audioEnd:audioEnd,
                    idle:d.sessionState==='idle' && !d.turnActive, state:d.sessionState, speech:window.__mateoSpeechDiag?window.__mateoSpeechDiag():null};
                }""")
                if st["done"] > 0 and st["starts"] > 0 and st["idle"] and (time.time() * 1000.0) > st["audioEnd"] + 250:
                    wait_done_ok = True
                    break
                if st["done"] > 0 and st["chunks"] == 0 and st["idle"]:
                    wait_done_ok = True
                    break
            after = page.evaluate("""()=>{const s=window.__v80Speech, d=window.__mateoDebug(), c=window.__mateoDebugClient();
              return {chunks:s.chunks.slice(), done:s.done.slice(), starts:s.starts.slice(), errors:s.errors.slice(), wsClose:s.wsClose,
                diag: window.__mateoSpeechDiag?window.__mateoSpeechDiag():null, fps:c?c.fps:0,
                livingMode:d.livingMode, sessionState:d.sessionState, privateMode:!!d.isPrivate,
                chatText:(document.getElementById('chatLog')||{}).innerText ? document.getElementById('chatLog').innerText.slice(-450) : ''};}""")
            # Metrics.
            cpu1 = _server_cpu_seconds(server_pid)
            server_cpu_delta_ms = round((cpu1 - cpu0) * 1000.0, 1) if (cpu0 is not None and cpu1 is not None) else None
            chunks = after["chunks"]
            starts = after["starts"]
            now_perf = page.evaluate("performance.now()")
            first_chunk_ms = (chunks[0]["t"] - send_perf) if chunks else None
            last_done_ms = (after["done"][-1]["t"] - send_perf) if after["done"] else None
            first_audio_delay = None
            first_audible_ms = None
            if starts:
                s0 = starts[0]
                first_audio_delay = (s0["perf"] - send_perf) + max(0.0, s0.get("ctxDelayMs", 0) or 0)
                first_audible_ms = first_audio_delay + (s0.get("leadMs", 0) or 0)
            chunk_arrival_gaps = []
            for a, b in zip(chunks, chunks[1:]):
                chunk_arrival_gaps.append(round(b["t"] - a["t"], 1))
            chunks_dur_sum = sum(float(c.get("dur") or 0) for c in chunks)
            audio_gaps = audible_gaps(starts, 40.0)
            turn = {
                "i": idx + 1, "lang": lang, "prompt": prompt,
                "ok": bool(wait_done_ok and (chunks or after["done"])),
                "first_chunk_ms": round(first_chunk_ms, 1) if first_chunk_ms is not None else None,
                "turn_done_ms": round(last_done_ms, 1) if last_done_ms is not None else None,
                "first_audio_scheduled_ms": round(first_audio_delay, 1) if first_audio_delay is not None else None,
                "first_audible_ms": round(first_audible_ms, 1) if first_audible_ms is not None else None,
                "llm_network_est_ms": (round(first_chunk_ms - float(chunks[0].get("tts_ms") or 0), 1)
                                       if chunks and isinstance(chunks[0].get("tts_ms"), (int, float)) else None),
                "server_cpu_ms": server_cpu_delta_ms,
                "chunk_count": len(chunks), "start_count": len(starts),
                "chunks_tts_ms": [c.get("tts_ms") for c in chunks],
                "chunks_duration_s": [round(float(c.get("dur") or 0), 2) for c in chunks],
                "chunk_arrival_gaps_ms": chunk_arrival_gaps,
                "audio_duration_sum_s": round(chunks_dur_sum, 2),
                "audible_gaps_ms": audio_gaps,
                "underruns": (after.get("diag") or {}).get("underruns", 0),
                "rebuffers": (after.get("diag") or {}).get("rebuffers", 0),
                "streaming": (after.get("diag") or {}).get("streaming"),
                "fps": after.get("fps"), "ws_close_count": after.get("wsClose", 0),
                "errors": after.get("errors", []), "travel": travel_info,
                "living_mode": after.get("livingMode"),
                "answer_preview": " ".join([str(c.get("text") or "") for c in chunks])[:220] or after.get("chatText", "")[-220:],
            }
            report["rounds"].append(turn)
            print(f"[{idx+1}/{len(prompt_list)}] ok={turn['ok']} chunks={turn['chunk_count']} first_chunk={turn['first_chunk_ms']}ms first_audible={turn['first_audible_ms']}ms gaps={audio_gaps} underruns={turn['underruns']} rebuf={turn['rebuffers']}", flush=True)
            out_path.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        report["barge_in"] = None
        if not args.skip_barge_in:
            # Dedicated barge-in: start a long spoken answer, interrupt while audio is
            # actually playing via the same UI button the owner/mic barge-in uses,
            # then send a follow-up and verify the new answer plays cleanly.
            for _ in range(120):
                st = page.evaluate("(()=>{const d=window.__mateoDebug(); return {idle:d.sessionState==='idle'&&!d.turnActive&&!d.rec};})()")
                if st["idle"]:
                    break
                page.wait_for_timeout(250)
            page.evaluate("()=>{const s=window.__v80Speech; s.starts.length=0; s.stops.length=0; s.chunks.length=0; s.done.length=0; s.errors.length=0; s.interrupted.length=0;}")
            page.locator("#chatInput").fill("Erzähl mir bitte in vier Sätzen etwas Aufmunterndes über unseren Abend.")
            cpu0 = _server_cpu_seconds(server_pid)
            t_send = page.evaluate("performance.now()")
            page.locator("#chatSend").click()
            playing = False
            t_play = None
            deadline = time.time() + 60
            while time.time() < deadline:
                page.wait_for_timeout(80)
                st = page.evaluate("""()=>{const s=window.__v80Speech; const c=window.__mateoDebugClient();
                  return {starts:s.starts.length, stops:s.stops.length, chunks:s.chunks.length,
                    ctxNow: window.__v80AudioCtx ? window.__v80AudioCtx.currentTime : 0,
                    lastStart: s.starts.length ? s.starts[s.starts.length-1] : null};}""")
                if st["starts"] > 0 and st["chunks"] > 0:
                    # wait until the scheduled audio would actually be audible
                    s0 = st["lastStart"]
                    if not s0.get("wall") or (time.time() * 1000.0) >= (s0["wall"] + max(0.0, s0.get("ctxDelayMs", 0))) + 180:
                        playing = True
                        t_play = page.evaluate("performance.now()")
                        break
            if playing:
                # Click the interrupt button while speech is playing.
                t_int = page.evaluate("performance.now()")
                # Click through the real DOM handler (the button is hidden in
                # headless layouts when no pointer is present; force-clicking a
                # zero-size hidden element does not dispatch the handler).
                page.locator("#btnInterrupt").evaluate("el=>el.click()")
                # Wait for stop calls, interrupted message and idle.
                for _ in range(100):
                    page.wait_for_timeout(40)
                    bi = page.evaluate("""()=>{const s=window.__v80Speech; const d=window.__mateoDebug();
                      return {stops:s.stops.slice(), interrupted:s.interrupted.slice(), idle:d.sessionState==='idle'&&!d.turnActive&&!d.rec};}""")
                    if bi["stops"] or bi["idle"]:
                        break
                t_first_stop = min((x["t"] for x in bi["stops"]), default=None)
                t_ws_int = min((x["t"] for x in bi["interrupted"]), default=None)
                # follow-up after the barge-in
                page.evaluate("()=>{const s=window.__v80Speech; s.starts.length=0; s.stops.length=0; s.chunks.length=0; s.done.length=0; s.errors.length=0; s.interrupted.length=0;}")
                for _ in range(80):
                    page.wait_for_timeout(150)
                    if page.evaluate("(()=>{const d=window.__mateoDebug(); return d.sessionState==='idle'&&!d.turnActive&&!d.rec;})()"):
                        break
                page.locator("#chatInput").fill("Danke, das reicht. Was machst du gerade?")
                t_follow = page.evaluate("performance.now()")
                page.locator("#chatSend").click()
                follow_done = False
                follow_first_chunk_ms = None
                t0 = time.time()
                while time.time() - t0 < 60:
                    page.wait_for_timeout(150)
                    st = page.evaluate("""()=>{const s=window.__v80Speech; const d=window.__mateoDebug();
                      let audioEnd=0; for(const x of s.starts){ const e=(x.wall||Date.now())+Math.max(0,(x.dur||0))*1000; if(e>audioEnd) audioEnd=e; }
                      return {chunks:s.chunks.length, done:s.done.length, starts:s.starts.length, audioEnd, errors:s.errors.slice(),
                        idle:d.sessionState==='idle'&&!d.turnActive&&!d.rec, diag:window.__mateoSpeechDiag?window.__mateoSpeechDiag():null};}""")
                    if st["done"] > 0 and st["starts"] > 0 and st["idle"] and (time.time() * 1000.0) > st["audioEnd"] + 200:
                        follow_done = True
                        fc = page.evaluate("()=>{const s=window.__v80Speech; return s.chunks.length ? s.chunks[0].t : null;}")
                        if fc is not None:
                            follow_first_chunk_ms = round(fc - t_follow, 1)
                        break
                    if st["done"] > 0 and st["chunks"] == 0 and st["idle"]:
                        follow_done = True
                        break
                cpu1 = _server_cpu_seconds(server_pid)
                report["barge_in"] = {
                    "ok": bool(playing and t_first_stop is not None and t_ws_int is not None and follow_done and not st["errors"]),
                    "playing_at_interrupt": playing,
                    "start_to_audible_ms": round((t_play - t_send), 1) if t_play is not None else None,
                    "interrupt_to_sources_stopped_ms": round(t_first_stop - t_int, 1) if t_first_stop is not None else None,
                    "interrupt_to_ws_interrupted_ms": round(t_ws_int - t_int, 1) if t_ws_int is not None else None,
                    "interrupted_messages": len(bi["interrupted"]),
                    "followup_ok": bool(follow_done),
                    "followup_first_chunk_ms": follow_first_chunk_ms,
                    "followup_underruns": (st.get("diag") or {}).get("underruns", 0),
                    "followup_rebuffers": (st.get("diag") or {}).get("rebuffers", 0),
                    "followup_errors": st.get("errors", []),
                    "server_cpu_ms": round((cpu1 - cpu0) * 1000.0, 1) if (cpu0 is not None and cpu1 is not None) else None,
                }
        browser.close()
    rounds = report["rounds"]
    ok_rounds = [r for r in rounds if r["ok"]]
    report["summary"] = {
        "rounds": len(rounds), "ok": len(ok_rounds),
        "first_chunk_ms": stats([r["first_chunk_ms"] for r in ok_rounds]),
        "first_audible_ms": stats([r["first_audible_ms"] for r in ok_rounds]),
        "llm_network_est_ms": stats([r["llm_network_est_ms"] for r in ok_rounds]),
        "server_cpu_ms": stats([r["server_cpu_ms"] for r in ok_rounds]),
        "turn_done_ms": stats([r["turn_done_ms"] for r in ok_rounds]),
        "chunk_tts_ms": stats([v for r in ok_rounds for v in r["chunks_tts_ms"] if isinstance(v, (int, float))]),
        "chunk_count": stats([r["chunk_count"] for r in ok_rounds]),
        "chunks_with_audible_gap": sum(1 for r in ok_rounds if r["audible_gaps_ms"]),
        "underruns_total": sum(int(r["underruns"] or 0) for r in ok_rounds),
        "rebuffers_total": sum(int(r["rebuffers"] or 0) for r in ok_rounds),
        "ws_close_total": sum(int(r["ws_close_count"] or 0) for r in ok_rounds),
        "travels_during_speech": sum(1 for r in ok_rounds if r.get("travel") and r["travel"].get("ok")),
        "errors_total": sum(len(r.get("errors") or []) for r in ok_rounds),
        "barge_in_ok": bool((report.get("barge_in") or {}).get("ok")) if report.get("barge_in") is not None else None,
    }
    report["ok"] = bool(len(ok_rounds) == len(rounds) and report["summary"]["underruns_total"] == 0
                        and report["summary"]["errors_total"] == 0 and report["summary"]["ws_close_total"] == 0
                        and (report.get("barge_in") is None or report["barge_in"].get("ok")))
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("SUMMARY", json.dumps(report["summary"], ensure_ascii=False), "ok", report["ok"])
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Representative 30-round spoken conversation benchmark against an isolated Mateo test server.

This is a browser/audio-injection benchmark (real Chromium/Edge + real Piper/WAV questions over a
synthetic MediaStream), NOT an acoustic iPhone/Tailscale acceptance test. It measures the complete
voice chain: spoken question -> client VAD/EOS -> ASR upload/transcription -> user_text -> LLM/TTS
first chunk -> client audio scheduling -> playback gaps and avatar-rig timeline synchronization.

Outputs per-turn timings, gap counts/lengths, full answer text, and aggregate before/after statistics.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import re
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
VOICES = {
    "de": ROOT / "assets/voices/de/de_DE-thorsten-medium.onnx",
    "es": ROOT / "assets/voices/es/es_ES-davefx-medium.onnx",
}

QUESTIONS = [
    ("de", "Hey, wie geht es dir heute?"),
    ("de", "Erzähl mir kurz, was du heute Schönes erlebt hast."),
    ("de", "Ich hatte heute ziemlich viel Stress, ehrlich gesagt."),
    ("de", "Was hältst du von einem entspannten Abend zu Hause?"),
    ("de", "Glaubst du, wir sollten morgen früh laufen gehen?"),
    ("de", "Was kochst du heute Abend?"),
    ("de", "Kannst du mir ein paar Wörter auf Spanisch beibringen?"),
    ("es", "Hola, ¿qué tal tu día?"),
    ("es", "Cuéntame algo bonito de tu día."),
    ("es", "¿Qué planes tienes para esta noche?"),
    ("de", "Erzähl mir in drei Sätzen, was du heute erlebt hast."),
    ("de", "Was ist dir heute Besonderes passiert? Berichte kurz und lebendig."),
    ("de", "Und was machst du danach?"),
    ("de", "Wie war das Wetter heute bei dir?"),
    ("de", "Hast du einen guten Filmtipp für heute Abend?"),
    ("de", "Was hilft dir persönlich am besten gegen Stress?"),
    ("de", "Sag mir drei schöne spanische Wörter und erklär sie kurz."),
    ("de", "Wie sagt man auf Spanisch: Ich freue mich auf morgen?"),
    ("es", "Hola Mateo, ¿cómo estás hoy?"),
    ("es", "Me gustaría practicar español contigo."),
    ("de", "Ich war heute im Park spazieren und habe die Sonne genossen."),
    ("de", "Erzähl mir etwas Aufmunterndes für den Abend."),
    ("de", "Was würdest du heute Abend kochen, wenn du könntest?"),
    ("de", "Kannst du mir einen kurzen Tipp für einen entspannten Abend geben?"),
    ("es", "¿Me recomiendas algo para cenar?"),
    ("de", "Ich möchte ein bisschen Spanisch lernen – üben wir zusammen?"),
    ("de", "Was macht dich glücklich?"),
    ("de", "Guten Morgen! Wie geht's dir?"),
    ("de", "Erzähl mir in zwei Sätzen von deinem Lieblingsort in Spanien."),
    ("de", "Danke, das war schön. Bis später!"),
]


def _piper(text: str, lang: str, out: Path) -> None:
    cmd = [sys.executable, "-m", "piper", "-m", str(VOICES[lang]), "-f", str(out)]
    r = subprocess.run(cmd, input=text + "\n", capture_output=True, text=True, timeout=120)
    if r.returncode != 0 or not out.exists() or out.stat().st_size < 1000:
        raise RuntimeError(f"Piper failed for {text!r}: {r.stderr[-300:]}")


def prepare_clips(out_dir: Path) -> dict[str, Path]:
    import numpy as np
    import soundfile as sf

    out_dir.mkdir(parents=True, exist_ok=True)
    specs = [("wake", "de", "Hallo Mateo.")] + [(f"q{i + 1:02d}", lang, text) for i, (lang, text) in enumerate(QUESTIONS)]
    paths: dict[str, Path] = {}
    for name, lang, text in specs:
        raw = out_dir / f"{name}_raw.wav"
        wav = out_dir / f"{name}.wav"
        if not wav.exists() or wav.stat().st_size < 1000:
            _piper(text, lang, raw)
            x, sr = sf.read(str(raw), dtype="float32")
            if x.ndim > 1:
                x = x[:, 0]
            lead = np.zeros(int(sr * 0.12), dtype=np.float32)
            tail = np.zeros(int(sr * 0.55), dtype=np.float32)
            y = np.clip(np.concatenate([lead, x, tail]), -1.0, 1.0)
            sf.write(str(wav), y, sr, subtype="PCM_16")
        paths[name] = wav
    return paths


HOOK = r"""
(function(){
  window.__b = {wsSend: [], wsRecv: [], starts: [], rig: [], fetches: [], micSays: [], errors: []};
  var AC = window.AudioContext || window.webkitAudioContext;
  var mic = window.__mic = {ctx: null, dest: null, buffers: {}, info: {}};
  function setupMic(){
    if (mic.ctx) return;
    mic.ctx = new AC();
    mic.dest = mic.ctx.createMediaStreamDestination();
    var g = mic.ctx.createGain(); g.gain.value = 0.0;
    var osc = mic.ctx.createOscillator(); osc.frequency.value = 24; osc.connect(g); g.connect(mic.dest); osc.start();
    try { mic.ctx.resume(); } catch(e){}
  }
  function freshDest(){
    setupMic();
    try {
      var tr = mic.dest.stream.getAudioTracks()[0];
      if (!tr || tr.readyState === 'ended' || tr.muted) {
        mic.dest = mic.ctx.createMediaStreamDestination();
        var g = mic.ctx.createGain(); g.gain.value = 0.0;
        var osc = mic.ctx.createOscillator(); osc.frequency.value = 24; osc.connect(g); g.connect(mic.dest); osc.start();
      }
    } catch(e) { mic.dest = mic.ctx.createMediaStreamDestination(); }
    return mic.dest;
  }
  window.__micLoad = function(name, b64){
    setupMic();
    return new Promise(function(resolve, reject){
      var bin = atob(b64), len = bin.length, bytes = new Uint8Array(len);
      for (var i = 0; i < len; i++) bytes[i] = bin.charCodeAt(i);
      mic.ctx.decodeAudioData(bytes.buffer.slice(0), function(buf){
        mic.buffers[name] = buf;
        var ch = buf.getChannelData(0), last = 0;
        for (var j = ch.length - 1; j >= 0; j--) { if (Math.abs(ch[j]) > 0.012) { last = j; break; } }
        mic.info[name] = {durMs: Math.round(buf.duration * 1000), speechEndRelMs: Math.round(last / buf.sampleRate * 1000)};
        resolve(mic.info[name]);
      }, function(e){ reject(String(e)); });
    });
  };
  window.__micSay = function(name, gain){
    setupMic();
    var buf = mic.buffers[name]; if (!buf) return null;
    try { if (mic.ctx.state === 'suspended') mic.ctx.resume(); } catch(e){}
    var dest = freshDest();
    var src = mic.ctx.createBufferSource(); src.buffer = buf; src.__mateoMicInject = true;
    var g = mic.ctx.createGain(); g.gain.value = (gain == null ? 0.90 : gain);
    src.connect(g); g.connect(dest);
    var delayMs = 30;
    var startEpoch = Date.now() + delayMs;
    src.start(mic.ctx.currentTime + delayMs / 1000);
    var info = mic.info[name] || {durMs: Math.round(buf.duration * 1000), speechEndRelMs: Math.round(buf.duration * 1000)};
    var rec = {type: 'mic_say', name: name, gain: gain, startAt: startEpoch, durMs: info.durMs,
               speechEndAt: startEpoch + info.speechEndRelMs, endAt: startEpoch + info.durMs};
    window.__b.micSays.push(rec);
    return rec;
  };
  try {
    var md = navigator.mediaDevices || (navigator.mediaDevices = {});
    md.getUserMedia = function(constraints){
      var dest = freshDest();
      try { if (mic.ctx.state === 'suspended') mic.ctx.resume(); } catch(e){}
      return Promise.resolve(dest.stream);
    };
  } catch(e) {}
  var OS = WebSocket.prototype.send;
  WebSocket.prototype.send = function(d){
    try {
      var m = JSON.parse(d);
      if (m.type !== 'wake_audio' && m.type !== 'ping') {
        window.__b.wsSend.push({t: Date.now(), type: m.type, text: (m.text || '').slice(0, 300), event: m.event || '', passive: m.passive, listening: m.listening});
      }
    } catch(e){}
    return OS.apply(this, arguments);
  };
  var OrigWS = window.WebSocket;
  window.WebSocket = function(url, protos){
    var ws = protos ? new OrigWS(url, protos) : new OrigWS(url);
    ws.addEventListener('message', function(ev){
      try {
        var m = JSON.parse(ev.data);
        if (m.type === 'wake_detected') window.__b.wsRecv.push({t: Date.now(), type: 'wake_detected', word: m.word, heard: m.heard, greeting: m.greeting_text});
        else if (m.type === 'speak_chunk') window.__b.wsRecv.push({t: Date.now(), type: 'speak_chunk', turn_id: m.turn_id, index: m.index, text: m.text || '', duration: m.duration, tts_ms: m.tts_ms, streaming: !!m.streaming, part: m.part});
        else if (m.type === 'turn_done') window.__b.wsRecv.push({t: Date.now(), type: 'turn_done', turn_id: m.turn_id, chunks: m.chunks, latency_ms: m.latency_ms});
        else if (m.type === 'state' && m.state) window.__b.wsRecv.push({t: Date.now(), type: 'state', state: m.state});
        else if (m.type === 'interrupted') window.__b.wsRecv.push({t: Date.now(), type: 'interrupted', reason: m.reason});
        else if (m.type === 'error') window.__b.wsRecv.push({t: Date.now(), type: 'error', code: m.code, message: m.message});
      } catch(e){}
    });
    return ws;
  };
  window.WebSocket.prototype = OrigWS.prototype;
  window.WebSocket.CONNECTING=0; window.WebSocket.OPEN=1; window.WebSocket.CLOSING=2; window.WebSocket.CLOSED=3;
  var OStart = AudioBufferSourceNode.prototype.start;
  AudioBufferSourceNode.prototype.start = function(when, offset, dur){
    if (this.__mateoMicInject) return OStart.apply(this, arguments);
    try {
      var ctx = this.context || (window.__b_ctx || null);
      var now = ctx ? ctx.currentTime : 0;
      var target = (typeof when === 'number') ? when : now;
      var wallStart = Date.now() + Math.max(0, target - now) * 1000;
      var leadMs = 0, trailMs = 0;
      try {
        if (this.buffer) {
          var ch = this.buffer.getChannelData(0), n = ch.length, peak = 0;
          for (var pi = 0; pi < n; pi += 17) { var av = Math.abs(ch[pi]); if (av > peak) peak = av; }
          var thr = Math.max(0.0025, peak * 0.012);
          var first = -1, last = -1;
          for (var si = 0; si < n; si++) { if (Math.abs(ch[si]) > thr) { if (first < 0) first = si; last = si; } }
          if (first >= 0) {
            leadMs = first / this.buffer.sampleRate * 1000.0;
            trailMs = (n - 1 - last) / this.buffer.sampleRate * 1000.0;
          }
        }
      } catch (eEdge) {}
      window.__b.starts.push({wall: Date.now(), ctxNow: now, when: target, startEpoch: wallStart,
        dur: this.buffer ? this.buffer.duration : 0, ctxDelayMs: Math.max(0, target - now) * 1000,
        leadMs: leadMs, trailMs: trailMs});
    } catch(e){}
    return OStart.apply(this, arguments);
  };
  var OFetch = window.fetch.bind(window);
  window.fetch = function(input, init){
    var url = (typeof input === 'string') ? input : (input && input.url) || '';
    if (url.indexOf('/api/transcribe') >= 0) {
      var f = {start: Date.now(), end: null, kind: 'transcribe', status: 0, body: ''};
      return OFetch(input, init).then(function(res){
        var copy = res.clone();
        copy.text().then(function(txt){ f.end = Date.now(); f.status = res.status; f.body = txt.slice(0, 600); window.__b.fetches.push(f); }).catch(function(){ f.end = Date.now(); window.__b.fetches.push(f); });
        return res;
      }, function(err){
        f.end = Date.now(); f.status = 0; f.body = String(err).slice(0, 200); window.__b.fetches.push(f); throw err;
      });
    }
    return OFetch(input, init);
  };
  window.addEventListener('error', function(e){ window.__b.errors.push(String(e.message || e).slice(0, 200)); });
})();
"""

RIG_HOOK = r"""
(function(){
  try {
    if (window.AvatarRig && window.AvatarRig.prototype && !window.__rigHooked) {
      window.__rigHooked = true;
      var orig = window.AvatarRig.prototype.addTimeline;
      window.AvatarRig.prototype.addTimeline = function(tl, start, dur, clk){
        try {
          var ac = window.__ac || null;
          window.__b.rig.push({wall: Date.now(), start: Number(start) || 0, dur: Number(dur) || 0,
            visemes: (tl && tl.visemes) ? tl.visemes.length : 0});
        } catch(e){}
        return orig.apply(this, arguments);
      };
    }
  } catch(e){}
})();
"""

AC_HOOK = r"""
(function(){
  try {
    var AC = window.AudioContext || window.webkitAudioContext;
    if (AC && !window.__acHooked) {
      window.__acHooked = true;
      var W = function(){ var c = new AC(...arguments); window.__ac = c; return c; };
      W.prototype = AC.prototype; window.AudioContext = W; window.webkitAudioContext = W;
    }
  } catch(e){}
})();
"""


def _assert_isolated_data_dir(data: Path) -> None:
    """Refuse to pair against a non-temporary data directory (protects production data/secrets)."""
    import os
    resolved = str(data.resolve())
    roots = [tempfile.gettempdir(), "/private/tmp", "/tmp", os.environ.get("TMPDIR") or ""]
    roots = [str(Path(r).resolve()) for r in roots if r]
    if not any(resolved == root or resolved.startswith(root.rstrip("/") + "/") for root in roots):
        raise SystemExit(f"Refusing to use non-temporary VISIBLE_DATA directory: {resolved}")


def pair(base: str, data: Path) -> str:
    _assert_isolated_data_dir(data)
    admin = json.loads((data / "secrets.json").read_text(encoding="utf-8"))["admin_token"]
    ca = str(data / "certs/ca.crt")
    with httpx.Client(base_url=base, verify=ca, timeout=30) as c:
        p = c.post("/api/admin/pairing/new", headers={"Authorization": f"Bearer {admin}"}).json()["pairing"]
        return p["url"]


def _stats(vals):
    vals = [v for v in vals if isinstance(v, (int, float))]
    if not vals:
        return None
    a = sorted(vals)
    p95 = a[min(len(a) - 1, int(round(0.95 * (len(a) - 1))))]
    return {"n": len(a), "median": round(statistics.median(a), 1), "mean": round(statistics.mean(a), 1),
            "p95": round(p95, 1), "min": round(min(a), 1), "max": round(max(a), 1)}


def _intervals_gaps(intervals: list[tuple[float, float]], threshold_ms: float = 40.0):
    iv = sorted([(a, b) for a, b in intervals if b > a])
    gaps = []
    for (a1, b1), (a2, b2) in zip(iv, iv[1:]):
        gap = (a2 - b1) * 1000.0
        if gap > threshold_ms:
            gaps.append(round(gap, 1))
    return {"count": len(gaps), "total_ms": round(sum(gaps), 1), "max_ms": round(max(gaps), 1) if gaps else 0.0, "gaps_ms": gaps}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("data", type=Path)
    ap.add_argument("base")
    ap.add_argument("out", type=Path)
    ap.add_argument("--rounds", type=int, default=30)
    ap.add_argument("--clips-dir", type=Path, default=Path(tempfile.gettempdir()) / "mateo_voice_bench_clips")
    ap.add_argument("--browser", default="msedge")
    ap.add_argument("--skip-wake", action="store_true")
    args = ap.parse_args()
    if args.rounds > len(QUESTIONS):
        raise SystemExit("max 30 rounds defined")
    clips = prepare_clips(args.clips_dir)
    pair_url = pair(args.base, args.data)
    results = []
    page_errors = []
    with sync_playwright() as pw:
        try:
            b = pw.chromium.launch(channel=args.browser, headless=True, args=["--autoplay-policy=no-user-gesture-required"])
        except Exception:
            b = pw.chromium.launch(headless=True, args=["--autoplay-policy=no-user-gesture-required"])
        ctx = b.new_context(viewport={"width": 390, "height": 844}, ignore_https_errors=True, locale="de-DE")
        ctx.add_init_script(AC_HOOK)
        ctx.add_init_script(HOOK)
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: page_errors.append(str(e)[:240]))
        pg.on("console", lambda m: page_errors.append("console:" + m.text[:200]) if m.type == "error" else None)
        pg.goto(pair_url, wait_until="domcontentloaded", timeout=30000)
        pg.wait_for_timeout(2200)
        if pg.locator("#unlockBtn").is_visible():
            pg.locator("#unlockBtn").click()
        pg.evaluate(RIG_HOOK)

        def dbg():
            return pg.evaluate("(function(){try{return window.__mateoDebug ? window.__mateoDebug() : null;}catch(e){return null;}})()")

        def m():
            return pg.evaluate("window.__b")

        def diag():
            return pg.evaluate("(function(){try{return window.__mateoDiag ? window.__mateoDiag() : [];}catch(e){return [];}})()")

        def wait_for(cond, timeout=30.0, label=""):
            t0 = time.time()
            while time.time() - t0 < timeout:
                st = dbg()
                mm = m()
                if cond(st, mm):
                    return True
                pg.wait_for_timeout(100)
            print("  TIMEOUT", label, json.dumps(dbg(), ensure_ascii=False)[:500], flush=True)
            return False

        for name, path in clips.items():
            b64 = base64.b64encode(path.read_bytes()).decode()
            pg.evaluate("([n, d]) => window.__micLoad(n, d)", [name, b64])
        ready = wait_for(
            lambda d, mm: d and d.get("unlocked") and d.get("ready") and d.get("ws") == "online"
            and d.get("voiceMode") == "passive" and d.get("micReady"),
            25, "passive ready",
        )
        if not ready:
            print("FATAL: passive ready timeout", flush=True)
            b.close()
            return 2
        pg.wait_for_timeout(400)
        wake_rec = pg.evaluate("window.__micSay('wake', 0.95)")
        got_wake = wait_for(lambda d, mm: any(x["type"] == "wake_detected" for x in mm["wsRecv"]), 15, "wake_detected")
        if not got_wake:
            print("FATAL: wake timeout", flush=True)
            b.close()
            return 2
        active_ok = wait_for(
            lambda d, mm: d.get("voiceMode") == "active" and d.get("sessionState") == "idle"
            and not d.get("turnActive") and not d.get("rec") and not d.get("transcribing")
            and (d.get("activeDeadlineLeftMs") or 0) > 3000 and any(x["type"] == "turn_done" for x in mm["wsRecv"]),
            25, "active listening after greeting",
        )
        if not active_ok:
            print("FATAL: greeting not complete", flush=True)
            b.close()
            return 2
        # Wait until the greeting audio has fully finished before the first spoken question, then clear
        # the per-turn hook buffers so greeting scheduling cannot pollute round 1.
        def audio_quiet():
            return pg.evaluate("""(function(){try{var s=window.__b.starts||[];var now=Date.now();for(var i=0;i<s.length;i++){if((s[i].startEpoch||0)+(s[i].dur||0)*1000>now+120)return false;}return true;}catch(e){return true;}})()""")
        t_greet = time.time()
        while time.time() - t_greet < 12:
            if pg.evaluate("(window.__b.starts||[]).length") > 0 and audio_quiet():
                break
            pg.wait_for_timeout(120)
        pg.wait_for_timeout(250)
        pg.evaluate("(function(){var b=window.__b;b.wsSend=[];b.wsRecv=[];b.starts=[];b.rig=[];b.fetches=[];b.micSays=[];b.errors=[];})()")

        for i in range(args.rounds):
            lang, question = QUESTIONS[i]
            clip_name = f"q{i + 1:02d}"
            r0 = wait_for(
                lambda d, mm: d and d.get("voiceMode") == "active" and d.get("sessionState") == "idle"
                and not d.get("turnActive") and not d.get("transcribing") and not d.get("rec")
                and not d.get("assistantAudible")
                and (d.get("activeDeadlineLeftMs") or 0) > 2000
                and (d.get("procAgeMs") is None or d.get("procAgeMs") < 800),
                20, f"listening before q{i + 1}",
            )
            if not r0:
                results.append({"i": i + 1, "ok": False, "stage": "not_listening_before", "dbg": dbg()})
                break
            pg.wait_for_function("(function(){try{var s=window.__b.starts||[];var now=Date.now();for(var i=0;i<s.length;i++){if((s[i].startEpoch||0)+(s[i].dur||0)*1000>now+120)return false;}return true;}catch(e){return true;}})()", timeout=15000)
            pg.wait_for_timeout(150)
            mm0 = m()
            dg0 = diag()
            n_user = sum(1 for x in mm0["wsSend"] if x["type"] == "user_text")
            n_tr = len(mm0["fetches"])
            n_chunk = sum(1 for x in mm0["wsRecv"] if x["type"] == "speak_chunk")
            n_done = sum(1 for x in mm0["wsRecv"] if x["type"] == "turn_done")
            n_start = len(mm0["starts"])
            n_rig = len(mm0["rig"])
            dg_start = len(dg0)
            round_wall_ms = int(time.time() * 1000)
            say = pg.evaluate("([n, g]) => window.__micSay(n, g)", [clip_name, 0.90])
            got_text = wait_for(
                lambda d, mm: sum(1 for x in mm["wsSend"] if x["type"] == "user_text") > n_user
                or any(x.get("event") in ("asr_empty", "transcribe_error") for x in (d.get("diagLast") or [])),
                20, f"user_text q{i + 1}",
            )
            mm1 = m()
            dg1 = diag()
            sends = [x for x in mm1["wsSend"] if x["type"] == "user_text"]
            ut = sends[-1] if len(sends) > n_user else None
            trs = mm1["fetches"][n_tr:]
            tr = trs[-1] if trs else None
            asr_text = None
            if tr and tr.get("body"):
                try:
                    asr_text = json.loads(tr["body"]).get("text")
                except Exception:
                    asr_text = tr["body"][:160]
            events_round = [e for e in dg1 if (e.get("ts") or 0) >= round_wall_ms - 100]
            stop_ev = next((e for e in reversed(events_round) if e.get("type") == "rec_stop"), None)
            start_ev = next((e for e in events_round if e.get("type") == "rec_start"), None)
            eos_to_stop = (stop_ev["ts"] - say["speechEndAt"]) if stop_ev and say else None
            got_answer = False
            answer_text = ""
            answer_chunks = []
            done_ev = None
            if ut:
                got_chunk = wait_for(
                    lambda d, mm: sum(1 for x in mm["wsRecv"] if x["type"] == "speak_chunk") > n_chunk,
                    45, f"first chunk q{i + 1}",
                )
                got_done = wait_for(
                    lambda d, mm: sum(1 for x in mm["wsRecv"] if x["type"] == "turn_done") > n_done,
                    70, f"turn_done q{i + 1}",
                )
                if got_done:
                    # Wait until all scheduled audio chunks have finished plus a short margin, and the
                    # client is idle/auto-listening again before the next spoken round.
                    mm2 = m()
                    chunks_now = [x for x in mm2["wsRecv"] if x["type"] == "speak_chunk"][n_chunk:]
                    done_now = [x for x in mm2["wsRecv"] if x["type"] == "turn_done"][n_done:]
                    done_ev = done_now[-1] if done_now else None
                    answer_chunks = [x.get("text") for x in chunks_now if x.get("text")]
                    answer_text = " ".join(answer_chunks).strip()
                    starts_now = mm2["starts"][n_start:]
                    max_end_wall = max((s.get("startEpoch", 0) + s.get("dur", 0) * 1000 for s in starts_now), default=0)
                    wait_ms = max(0, max_end_wall - int(time.time() * 1000) + 350)
                    if wait_ms > 0:
                        pg.wait_for_timeout(min(int(wait_ms), 25000))
                    got_answer = wait_for(
                        lambda d, mm: d and d.get("voiceMode") == "active" and d.get("sessionState") == "idle"
                        and not d.get("turnActive") and not d.get("transcribing") and not d.get("rec")
                        and d.get("micReady") and (d.get("activeDeadlineLeftMs") or 0) > 1500,
                        25, f"auto listen after q{i + 1}",
                    )
            mm2 = m()
            dg2 = diag()
            new_chunks = [x for x in mm2["wsRecv"] if x["type"] == "speak_chunk"][n_chunk:]
            starts_now = mm2["starts"][n_start:]
            rig_now = mm2["rig"][n_rig:]
            audio_intervals = []
            audible_intervals = []
            for st in starts_now:
                lead_s = (st.get("leadMs", 0) or 0) / 1000.0
                trail_s = (st.get("trailMs", 0) or 0) / 1000.0
                a0 = st.get("when", 0)
                a1 = a0 + st.get("dur", 0)
                audio_intervals.append((a0, a1))
                audible_intervals.append((a0 + lead_s, max(a0 + lead_s, a1 - trail_s)))
            rig_intervals = [(x.get("start", 0), x.get("start", 0) + x.get("dur", 0)) for x in rig_now]
            audio_gaps = _intervals_gaps(audio_intervals)
            audible_gaps = _intervals_gaps(audible_intervals)
            rig_gaps = _intervals_gaps(rig_intervals)
            first_chunk = new_chunks[0] if new_chunks else None
            first_sched = starts_now[0] if starts_now else None
            first_audio_epoch = first_sched.get("startEpoch") if first_sched else None
            first_audible_epoch = (first_sched.get("startEpoch", 0) + (first_sched.get("leadMs", 0) or 0)) if first_sched else None
            eos_to_first_audio = (first_audio_epoch - say["speechEndAt"]) if (first_audio_epoch and say) else None
            eos_to_first_audible = (first_audible_epoch - say["speechEndAt"]) if (first_audible_epoch and say) else None
            user_ts = ut.get("t") if ut else None
            ttfa_from_user = (first_audible_epoch - user_ts) if (first_audible_epoch and user_ts) else None
            tr_start = tr.get("start") if tr else None
            tr_end = tr.get("end") if tr else None
            rec_stop_ts = stop_ev.get("ts") if stop_ev else None
            asr_ms = (tr_end - tr_start) if (tr_start and tr_end) else None
            breakdown = {
                "eos_to_rec_stop_ms": round(eos_to_stop, 1) if eos_to_stop is not None else None,
                "rec_stop_to_transcribe_start_ms": round(tr_start - rec_stop_ts, 1) if (tr_start and rec_stop_ts) else None,
                "asr_ms": round(asr_ms, 1) if asr_ms is not None else None,
                "transcribe_end_to_user_text_ms": round(user_ts - tr_end, 1) if (user_ts and tr_end) else None,
                "user_text_to_first_chunk_ms": round(first_chunk["t"] - user_ts, 1) if (first_chunk and user_ts) else None,
                "first_chunk_to_first_audio_ms": round(first_audio_epoch - first_chunk["t"], 1) if (first_audio_epoch and first_chunk) else None,
                "first_chunk_to_first_audible_ms": round(first_audible_epoch - first_chunk["t"], 1) if (first_audible_epoch and first_chunk) else None,
                "eos_to_first_audio_ms": round(eos_to_first_audio, 1) if eos_to_first_audio is not None else None,
                "eos_to_first_audible_ms": round(eos_to_first_audible, 1) if eos_to_first_audible is not None else None,
                "user_text_to_first_audio_ms": round(ttfa_from_user, 1) if ttfa_from_user is not None else None,
                "user_text_to_first_audible_ms": round(ttfa_from_user, 1) if ttfa_from_user is not None else None,
            }
            # Rig/audio sync: scheduleLocalItem calls rig.addTimeline(timeline, startAt, dur) and
            # src.start(startAt) with the same AudioContext time in the same job. Compare exact context
            # start times and durations pairwise; count missing rig timelines explicitly.
            sync_diff_ms = None
            if starts_now or rig_now:
                n = min(len(starts_now), len(rig_now))
                diffs = []
                for a, r in zip(starts_now[:n], rig_now[:n]):
                    diffs.append(abs((a.get("when", 0) - r.get("start", 0)) * 1000.0))
                    diffs.append(abs((a.get("dur", 0) - r.get("dur", 0)) * 1000.0))
                if len(starts_now) != len(rig_now):
                    diffs.append(9999.0)
                sync_diff_ms = round(max(diffs) if diffs else 0.0, 2)
            ok = bool(ut and asr_text and got_answer and answer_text and new_chunks and first_audio_epoch)
            rec = {
                "i": i + 1, "lang": lang, "question": question, "ok": ok,
                "asr_text": asr_text, "user_text": ut.get("text") if ut else None,
                "answer": answer_text[:500], "answer_chunks": len(new_chunks),
                "chunk_texts": [x.get("text") for x in new_chunks],
                "chunk_tts_ms": [x.get("tts_ms") for x in new_chunks],
                "chunk_durations": [x.get("duration") for x in new_chunks],
                "turn_done_latency_ms": done_ev.get("latency_ms") if done_ev else None,
                "eos_to_rec_stop_ms": round(eos_to_stop, 1) if eos_to_stop is not None else None,
                "breakdown": breakdown,
                "first_chunk_recv_ms": first_chunk["t"] if first_chunk else None,
                "first_audio_epoch_ms": first_audio_epoch,
                "first_audible_epoch_ms": first_audible_epoch,
                "total_audio_s": round(sum(x.get("duration", 0) or 0 for x in new_chunks), 2),
                "audio_gaps": audio_gaps, "audible_gaps": audible_gaps, "rig_gaps": rig_gaps,
                "first_audio_lead_ms": round((first_sched.get("leadMs", 0) or 0), 1) if first_sched else None,
                "first_audio_trail_ms": round((first_sched.get("trailMs", 0) or 0), 1) if first_sched else None,
                "rig_audio_sync_max_ms": sync_diff_ms,
                "scheduled_audio_count": len(starts_now),
                "diag_tail": [e for e in dg2[dg_start:] if e.get("type") in ("rec_start", "rec_stop", "asr_start", "asr_ok", "asr_empty", "transcribe_error", "listen_timeout", "capture_recover")][:20],
            }
            results.append(rec)
            print(
                f"R{i + 1:02d} ok={ok} asr={rec['asr_text']!r} eos->stop={rec['eos_to_rec_stop_ms']}ms "
                f"asr={breakdown['asr_ms']}ms user->chunk={breakdown['user_text_to_first_chunk_ms']}ms "
                f"chunk->audio={breakdown['first_chunk_to_first_audio_ms']}ms eos->audio={breakdown['eos_to_first_audio_ms']}ms "
                f"chunks={rec['answer_chunks']} gaps={rec['audio_gaps']['count']}/{rec['audio_gaps']['total_ms']}ms max={rec['audio_gaps']['max_ms']} "
                f"riggaps={rec['rig_gaps']['count']} sync={rec['rig_audio_sync_max_ms']}ms answer={answer_text[:60]!r}",
                flush=True,
            )
            args.out.parent.mkdir(parents=True, exist_ok=True)
            sanitized_base = re.sub(r"//[^/]+", "//<test-host>", args.base)
            args.out.write_text(json.dumps({"base": sanitized_base, "rounds_requested": args.rounds, "results": results}, ensure_ascii=False, indent=1))
        diag_all = diag()
        summary = {
            "rounds_requested": args.rounds,
            "rounds_ok": sum(1 for r in results if r.get("ok")),
            "ttfa_from_eos_ms": _stats([r.get("breakdown", {}).get("eos_to_first_audible_ms") for r in results]),
            "ttfa_from_user_text_ms": _stats([r.get("breakdown", {}).get("user_text_to_first_audible_ms") for r in results]),
            "ttfa_from_chunk_ms": _stats([r.get("breakdown", {}).get("first_chunk_to_first_audible_ms") for r in results]),
            "first_channel_start_from_eos_ms": _stats([r.get("breakdown", {}).get("eos_to_first_audio_ms") for r in results]),
            "breakdown_medians": {
                k: (_stats([r.get("breakdown", {}).get(k) for r in results]) or {}).get("median")
                for k in ("eos_to_rec_stop_ms", "rec_stop_to_transcribe_start_ms", "asr_ms",
                          "transcribe_end_to_user_text_ms", "user_text_to_first_chunk_ms",
                          "first_chunk_to_first_audio_ms", "first_chunk_to_first_audible_ms")
            },
            "turn_done_latency_ms": _stats([r.get("turn_done_latency_ms") for r in results]),
            "answer_audio_s": _stats([r.get("total_audio_s") for r in results]),
            "audio_gaps_total": sum(r.get("audio_gaps", {}).get("count", 0) for r in results),
            "audio_gaps_total_ms": round(sum(r.get("audio_gaps", {}).get("total_ms", 0) for r in results), 1),
            "audio_gaps_max_ms": max([r.get("audio_gaps", {}).get("max_ms", 0) for r in results], default=0),
            "turns_with_audio_gaps": sum(1 for r in results if r.get("audio_gaps", {}).get("count", 0) > 0),
            "audible_gaps_total": sum(r.get("audible_gaps", {}).get("count", 0) for r in results),
            "audible_gaps_total_ms": round(sum(r.get("audible_gaps", {}).get("total_ms", 0) for r in results), 1),
            "audible_gaps_max_ms": max([r.get("audible_gaps", {}).get("max_ms", 0) for r in results], default=0),
            "turns_with_audible_gaps": sum(1 for r in results if r.get("audible_gaps", {}).get("count", 0) > 0),
            "rig_gaps_total": sum(r.get("rig_gaps", {}).get("count", 0) for r in results),
            "rig_audio_sync_max_ms": max([r.get("rig_audio_sync_max_ms", 0) or 0 for r in results], default=0),
            "listen_timeouts": sum(1 for e in diag_all if e.get("type") == "listen_timeout"),
            "page_errors": page_errors[:20],
            "notes": "Real Chromium/Edge with realistic Piper speech WAVs injected via synthetic MediaStream; server Windows Celeron isolated test instance; NOT acoustic iPhone/Tailscale acceptance.",
        }
        sanitized_base = re.sub(r"//[^/]+", "//<test-host>", args.base)
        out = {"base": sanitized_base, "summary": summary, "results": results, "diag_events_tail": diag_all[-120:]}
        args.out.write_text(json.dumps(out, ensure_ascii=False, indent=1))
        print("SUMMARY", json.dumps(summary, ensure_ascii=False, indent=1), flush=True)
        b.close()
    sys.stdout.flush(); sys.stderr.flush()
    os._exit(0 if summary["rounds_ok"] == args.rounds else 1)


if __name__ == "__main__":
    sys.exit(main())

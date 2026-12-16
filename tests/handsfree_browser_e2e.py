#!/usr/bin/env python3
"""Realistic browser E2E proof for hands-free follow-up conversation (NOT real iPhone acceptance).

Injects realistic speech WAVs (Piper TTS, with leading/trailing silence) into a real Chromium/Edge
MediaStream via an injected getUserMedia (synthetic media pipeline). Verifies:
- one wake activation with a spoken wake word (server Whisper wake verification),
- 10 consecutive spoken follow-up questions without wake word or button,
- client VAD end-of-speech -> recording stop <= 800 ms,
- automatic listening after every answer, no silent active-window timeout,
- optional --zero-analyser simulates iOS Safari returning zero AnalyserNode data (processor RMS fallback).

Clearly a browser test, not acoustic iPhone/Tailscale/microphone acceptance.
"""
from __future__ import annotations
import argparse, asyncio, base64, io, json, os, statistics, subprocess, sys, tempfile, time
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import httpx
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
VOICES = {"de": ROOT / "assets/voices/de/de_DE-thorsten-medium.onnx", "es": ROOT / "assets/voices/es/es_ES-davefx-medium.onnx"}

QUESTIONS = [
    ("de", "Wie geht es dir?", "Wie geht es dir?", 0.95),
    ("de", "Was hast du heute Schönes erlebt?", "Was hast du heute Schönes erlebt?", 0.85),
    ("de", "Was kochst du heute Abend?", "Was kochst du heute Abend?", 0.75),
    ("de", "Was hilft dir gegen Stress?", "Was hilft dir gegen Stress?", 0.20),
    ("de", "Erzähl mir etwas Aufmunterndes.", "Erzähl mir etwas Aufmunterndes.", 0.85),
    ("de", "Was machst du gern am Wochenende?", "Was machst du gern am Wochenende?", 0.70),
    ("de", "Guten Morgen, wie geht es dir?", "Guten Morgen, wie geht es dir?", 0.80),
    ("de", "Was ist dein Lieblingsort?", "Was ist dein Lieblingsort?", 0.65),
    ("de", "Kannst du mir einen Filmtipp geben?", "Kannst du mir einen Filmtipp geben?", 0.90),
    ("de", "Danke, bis später!", "Danke, bis später!", 0.90),
]


def _piper(text: str, voice: str, out: Path) -> None:
    cmd = [sys.executable, "-m", "piper", "-m", str(VOICES[voice]), "-f", str(out)]
    r = subprocess.run(cmd, input=text + "\n", capture_output=True, text=True, timeout=120)
    if r.returncode != 0 or not out.exists() or out.stat().st_size < 1000:
        raise RuntimeError(f"Piper failed for {text!r}: {r.stderr[-300:]}")


def prepare_clips(out_dir: Path, wake_text: str = "Hallo Mateo.") -> dict[str, Path]:
    import numpy as np, soundfile as sf
    out_dir.mkdir(parents=True, exist_ok=True)
    specs = [("wake", "de", wake_text)] + [(f"q{i+1}", lang, text) for i, (lang, text, _label, _gain) in enumerate(QUESTIONS)]
    paths = {}
    for name, lang, text in specs:
        raw = out_dir / f"{name}_raw.wav"
        wav = out_dir / f"{name}.wav"
        if name == "wake" and sys.platform == "darwin" and (ROOT / "tools/visible-tts").exists():
            subprocess.run([str(ROOT / "tools/visible-tts"), "speak", str(raw), "com.apple.voice.enhanced.de-DE.Markus", text, "0.45"], capture_output=True, timeout=60)
            if not raw.exists() or raw.stat().st_size < 1000:
                _piper(text, lang, raw)
        else:
            _piper(text, lang, raw)
        x, sr = sf.read(str(raw), dtype="float32")
        if x.ndim > 1:
            x = x[:, 0]
        lead = np.zeros(int(sr * (0.12 if name == 'wake' else 0.20)), dtype=np.float32)
        tail = np.zeros(int(sr * (0.45 if name == 'wake' else 0.55)), dtype=np.float32)
        y = np.concatenate([lead, x, tail])
        y = np.clip(y, -1.0, 1.0)
        sf.write(str(wav), y, sr, subtype="PCM_16")
        paths[name] = wav
    return paths


HOOK = r"""
(function(){
  window.__m = {wsSend: [], wsRecv: [], starts: [], fetches: [], micSays: [], errors: []};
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
    var src = mic.ctx.createBufferSource(); src.buffer = buf;
    var g = mic.ctx.createGain(); g.gain.value = (gain == null ? 0.95 : gain);
    src.connect(g); g.connect(dest);
    var delayMs = 25;
    var nowEpoch = Date.now();
    src.start(mic.ctx.currentTime + delayMs / 1000);
    var info = mic.info[name] || {durMs: Math.round(buf.duration * 1000), speechEndRelMs: Math.round(buf.duration * 1000)};
    var rec = {type: 'mic_say', name: name, gain: gain, t: nowEpoch + delayMs, durMs: info.durMs,
               speechEndAt: nowEpoch + delayMs + info.speechEndRelMs, endAt: nowEpoch + delayMs + info.durMs};
    window.__m.micSays.push(rec);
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
    try { var m = JSON.parse(d); if (m.type !== 'wake_audio' && m.type !== 'ping') window.__m.wsSend.push({t: Date.now(), type: m.type, text: (m.text||'').slice(0,180), event: m.event||'', reason: m.reason||'', passive: m.passive, listening: m.listening}); } catch(e){}
    return OS.apply(this, arguments);
  };
  var OrigWS = window.WebSocket;
  window.WebSocket = function(url, protos){
    var ws = protos ? new OrigWS(url, protos) : new OrigWS(url);
    ws.addEventListener('message', function(ev){
      try {
        var m = JSON.parse(ev.data);
        if (m.type === 'wake_detected') window.__m.wsRecv.push({t: Date.now(), type: 'wake_detected', word: m.word, heard: m.heard, greeting: m.greeting_text, simulated: m.simulated});
        if (m.type === 'speak_chunk') window.__m.wsRecv.push({t: Date.now(), type: 'speak_chunk', turn_id: m.turn_id, index: m.index, text: m.text, duration: m.duration, tts_ms: m.tts_ms, streaming: !!m.streaming, part: m.part});
        if (m.type === 'turn_done') window.__m.wsRecv.push({t: Date.now(), type: 'turn_done', turn_id: m.turn_id, chunks: m.chunks, wake: !!m.wake});
        if (m.type === 'state' && m.state) window.__m.wsRecv.push({t: Date.now(), type: 'state', state: m.state});
        if (m.type === 'interrupted') window.__m.wsRecv.push({t: Date.now(), type: 'interrupted', reason: m.reason});
        if (m.type === 'error') window.__m.wsRecv.push({t: Date.now(), type: 'error', code: m.code, message: m.message});
      } catch(e){}
    });
    return ws;
  };
  window.WebSocket.prototype = OrigWS.prototype;
  window.WebSocket.CONNECTING=0; window.WebSocket.OPEN=1; window.WebSocket.CLOSING=2; window.WebSocket.CLOSED=3;
  var OStart = AudioBufferSourceNode.prototype.start;
  AudioBufferSourceNode.prototype.start = function(when){
    try {
      var now = this.context.currentTime || 0;
      var delay = Math.max(0, (when || 0) - now) * 1000;
      window.__m.starts.push({t: Date.now() + delay, ctxDelayMs: Math.round(delay), bufDur: this.buffer ? Math.round(this.buffer.duration * 1000) : 0});
    } catch(e){}
    return OStart.apply(this, arguments);
  };
  var OFetch = window.fetch.bind(window);
  window.fetch = function(input, init){
    var url = (typeof input === 'string') ? input : (input && input.url) || '';
    if (url.indexOf('/api/transcribe') >= 0) {
      return OFetch(input, init).then(function(res){
        var copy = res.clone();
        copy.text().then(function(txt){ window.__m.fetches.push({t: Date.now(), kind: 'transcribe', status: res.status, body: txt.slice(0, 240)}); }).catch(function(){});
        return res;
      }, function(err){ window.__m.fetches.push({t: Date.now(), kind: 'transcribe', status: 0, body: String(err).slice(0,120)}); throw err; });
    }
    return OFetch(input, init);
  };
  window.addEventListener('error', function(e){ window.__m.errors.push(String(e.message || e).slice(0, 200)); });
})();
"""

ZERO_ANALYSER = r"""
(function(){
  try {
    var fillZero = function(){ for (var i = 0; i < arguments[0].length; i++) arguments[0][i] = 0; };
    var fillSilence = function(){ for (var i = 0; i < arguments[0].length; i++) arguments[0][i] = 128; };
    if (window.AnalyserNode) {
      AnalyserNode.prototype.getByteTimeDomainData = function(arr){ fillSilence.apply(null, arguments); };
      AnalyserNode.prototype.getFloatTimeDomainData = function(arr){ fillZero.apply(null, arguments); };
    }
  } catch (e) {}
})();
"""


def pair(base: str, data: Path) -> str:
    admin = json.loads((data / "secrets.json").read_text())["admin_token"]
    ca = str(data / "certs/ca.crt")
    with httpx.Client(base_url=base, verify=ca, timeout=30) as c:
        p = c.post("/api/admin/pairing/new", headers={"Authorization": f"Bearer {admin}"}).json()["pairing"]
        return p["url"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("data", type=Path)
    ap.add_argument("base")
    ap.add_argument("out", type=Path)
    ap.add_argument("--rounds", type=int, default=10)
    ap.add_argument("--zero-analyser", action="store_true")
    ap.add_argument("--clips-dir", type=Path, default=Path(tempfile.gettempdir()) / "mateo_handsfree_clips")
    ap.add_argument("--browser", default="msedge")
    ap.add_argument("--wake-text", default="Hallo Mateo.")
    ap.add_argument("--one-breath", action="store_true")
    args = ap.parse_args()
    if args.rounds > len(QUESTIONS):
        raise SystemExit("max 10 rounds defined")
    clips = prepare_clips(args.clips_dir, args.wake_text)
    pair_url = pair(args.base, args.data)
    results = []
    errors = []
    with sync_playwright() as pw:
        try:
            b = pw.chromium.launch(channel=args.browser, headless=True, args=["--autoplay-policy=no-user-gesture-required"])
        except Exception:
            b = pw.chromium.launch(headless=True, args=["--autoplay-policy=no-user-gesture-required"])
        ctx = b.new_context(viewport={"width": 390, "height": 844}, ignore_https_errors=True, locale="de-DE")
        ctx.add_init_script(HOOK)
        if args.zero_analyser:
            ctx.add_init_script(ZERO_ANALYSER)
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errors.append(str(e)[:240]))
        pg.on("console", lambda m: errors.append("console:" + m.text[:200]) if m.type == "error" else None)
        pg.goto(pair_url, wait_until="domcontentloaded", timeout=30000)
        pg.wait_for_timeout(2200)
        if pg.locator("#unlockBtn").is_visible():
            pg.locator("#unlockBtn").click()
        def dbg():
            return pg.evaluate("(function(){try{return window.__mateoDebug?window.__mateoDebug():null;}catch(e){return null;}})()")
        def m():
            return pg.evaluate("window.__m")
        def diag():
            return pg.evaluate("(function(){try{return window.__mateoDiag?window.__mateoDiag():[];}catch(e){return [];}})()")
        def wait_for(cond, timeout=25.0, label=""):
            t0 = time.time()
            while time.time() - t0 < timeout:
                st = dbg(); mm = m()
                if cond(st, mm):
                    return True
                pg.wait_for_timeout(120)
            print("  TIMEOUT waiting", label, "dbg=", json.dumps(dbg(), ensure_ascii=False)[:600], flush=True)
            return False
        for name, path in clips.items():
            b64 = base64.b64encode(path.read_bytes()).decode()
            pg.evaluate("([n, d]) => window.__micLoad(n, d)", [name, b64])
        ok = wait_for(lambda d, mm: d and d.get("unlocked") and d.get("ready") and d.get("ws") == "online" and d.get("voiceMode") == "passive" and d.get("micReady"), 25, "passive ready")
        if not ok:
            results.append({"ok": False, "stage": "passive_ready", "dbg": dbg()})
        else:
            pg.wait_for_timeout(500)
            wake_rec = pg.evaluate("window.__micSay('wake', 0.95)")
            got_wake = wait_for(lambda d, mm: any(x["type"] == "wake_detected" for x in mm["wsRecv"]), 15, "wake_detected")
            print("wake:", got_wake, flush=True)
            if got_wake:
                if args.one_breath:
                    ok_cmd = wait_for(lambda d, mm: any(x.get("type") == "wake_command_deliver" for x in (d.get("diagLast") or [])) and any(x["type"] == "user_text" for x in mm["wsSend"]), 20, "wake command delivered")
                    ut = next((x for x in reversed(m()["wsSend"]) if x["type"] == "user_text"), None)
                    ok_ans = wait_for(lambda d, mm: any(x["type"] == "turn_done" and not x.get("wake") for x in mm["wsRecv"]) and any(x["type"] == "speak_chunk" for x in mm["wsRecv"]), 55, "one-breath answer")
                    mm = m()
                    ans_chunks = [x.get("text", "") for x in mm["wsRecv"] if x["type"] == "speak_chunk"]
                    ans_text = " ".join(x for x in ans_chunks if x).strip()
                    okr = bool(ok_cmd and ut and ok_ans and ans_text)
                    results.append({"i": 1, "ok": okr, "question": args.wake_text, "asr_text": None, "user_text": ut.get("text") if ut else None,
                                    "delivered_diag": ok_cmd, "answer_chunks": len(ans_chunks), "answer": ans_text[:220], "auto_listen_resumed": okr})
                    print("ONE_BREATH", okr, "delivered=", ut.get("text") if ut else None, "answer=", ans_text[:100], flush=True)
                else:
                    active_ok = wait_for(lambda d, mm: d.get("voiceMode") == "active" and d.get("sessionState") == "idle" and not d.get("turnActive") and not d.get("rec") and not d.get("transcribing") and (d.get("activeDeadlineLeftMs") or 0) > 3000 and any(x["type"] == "turn_done" for x in mm["wsRecv"]), 25, "active listening after greeting")
                    print("active after greeting:", active_ok, flush=True)
                for i in range(0 if args.one_breath else args.rounds):
                    lang, text, label, gain = QUESTIONS[i]
                    clip = f"q{i+1}"
                    ready = wait_for(lambda d, mm: d and d.get("voiceMode") == "active" and d.get("sessionState") == "idle" and not d.get("turnActive") and not d.get("transcribing") and not d.get("rec") and (d.get("activeDeadlineLeftMs") or 0) > 2000 and (d.get("procAgeMs") is None or d.get("procAgeMs") < 800), 20, f"listening before q{i+1}")
                    if not ready:
                        results.append({"i": i + 1, "ok": False, "stage": "not_listening_before", "dbg": dbg()})
                        break
                    mm0 = m(); dg0 = diag()
                    n_user = sum(1 for x in mm0["wsSend"] if x["type"] == "user_text")
                    n_tr = len(mm0["fetches"])
                    n_chunk = sum(1 for x in mm0["wsRecv"] if x["type"] == "speak_chunk")
                    n_done = sum(1 for x in mm0["wsRecv"] if x["type"] == "turn_done")
                    dg_start = len(dg0)
                    say = pg.evaluate("([n, g]) => window.__micSay(n, g)", [clip, gain])
                    got_text = wait_for(lambda d, mm: sum(1 for x in mm["wsSend"] if x["type"] == "user_text") > n_user or any(x.get("event") in ("asr_empty", "transcribe_error") for x in (d.get("diagLast") or [])), 20, f"user_text q{i+1}")
                    mm1 = m(); dg1 = diag()
                    sends = [x for x in mm1["wsSend"] if x["type"] == "user_text"]
                    ut = sends[-1] if len(sends) > n_user else None
                    trs = mm1["fetches"][n_tr:]
                    tr = trs[-1] if trs else None
                    stop_ev = next((e for e in reversed(dg1[dg_start:]) if e.get("type") == "rec_stop"), None)
                    start_ev = next((e for e in dg1[dg_start:] if e.get("type") == "rec_start"), None)
                    asr_text = None
                    if tr and tr.get("body"):
                        try: asr_text = json.loads(tr["body"]).get("text")
                        except Exception: asr_text = tr["body"][:120]
                    eos_to_stop = (stop_ev["ts"] - say["speechEndAt"]) if stop_ev and say else None
                    got_answer = False; answer_text = ""; answer_chunks = []
                    if ut:
                        got_chunk = wait_for(lambda d, mm: sum(1 for x in mm["wsRecv"] if x["type"] == "speak_chunk") > n_chunk, 35, f"answer chunk q{i+1}")
                        done_ok = wait_for(lambda d, mm: sum(1 for x in mm["wsRecv"] if x["type"] == "turn_done") > n_done and d.get("sessionState") == "idle" and not d.get("turnActive"), 55, f"answer done q{i+1}")
                        mm2 = m()
                        new_chunks = [x for x in mm2["wsRecv"] if x["type"] == "speak_chunk"][n_chunk:]
                        answer_chunks = [x.get("text") for x in new_chunks if x.get("text")]
                        answer_text = " ".join(answer_chunks).strip()
                        resumed = wait_for(lambda d, mm: d and d.get("voiceMode") == "active" and d.get("sessionState") == "idle" and not d.get("turnActive") and not d.get("transcribing") and not d.get("rec") and d.get("micReady"), 12, f"auto listen after q{i+1}")
                        got_answer = bool(done_ok and new_chunks and answer_text and resumed)
                    okr = bool(got_text and ut and asr_text and got_answer and eos_to_stop is not None and eos_to_stop <= 800)
                    rec = {"i": i + 1, "ok": okr, "question": label, "lang": lang, "gain": gain,
                           "asr_text": asr_text, "user_text": ut.get("text") if ut else None,
                           "speech_end_at": say["speechEndAt"] if say else None,
                           "rec_start_ts": start_ev["ts"] if start_ev else None,
                           "rec_stop_ts": stop_ev["ts"] if stop_ev else None,
                           "rec_duration_ms": (stop_ev["data"].get("durationMs") if stop_ev else None),
                           "eos_to_rec_stop_ms": round(eos_to_stop, 1) if eos_to_stop is not None else None,
                           "answer_chunks": len(answer_chunks), "answer": answer_text[:220],
                           "auto_listen_resumed": bool(okr and got_answer), "dbg_after": dbg()}
                    results.append(rec)
                    print(f"R{i+1:2d} ok={okr} asr={asr_text!r} eos->stop={rec['eos_to_rec_stop_ms']}ms chunks={rec['answer_chunks']} answer={answer_text[:80]!r}", flush=True)
        diag_all = diag()
        summary = {
            "mode": "zero-analyser" if args.zero_analyser else "normal-analyser",
            "rounds_requested": 1 if args.one_breath else args.rounds, "rounds_ok": sum(1 for r in results if r.get("ok")),
            "wake_count": sum(1 for x in m()["wsRecv"] if x["type"] == "wake_detected"),
            "user_text_sends": sum(1 for x in m()["wsSend"] if x["type"] == "user_text"),
            "listen_timeout_diags": sum(1 for e in diag_all if e.get("type") == "listen_timeout"),
            "capture_recover_diags": sum(1 for e in diag_all if e.get("type") == "capture_recover"),
            "eos_to_rec_stop_ms": None,
            "results": results,
            "diag_events": diag_all[-160:],
            "page_errors": errors[:20],
            "notes": "Browser Chromium/Edge with realistic Piper speech WAVs injected via synthetic MediaStream; NOT real iPhone acoustic/microphone/Tailscale acceptance.",
        }
        vals = [r["eos_to_rec_stop_ms"] for r in results if r.get("eos_to_rec_stop_ms") is not None]
        if vals:
            summary["eos_to_rec_stop_ms"] = {"n": len(vals), "median": round(statistics.median(vals), 1), "max": round(max(vals), 1)}
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(summary, ensure_ascii=False, indent=1))
        b.close()
    print("SUMMARY", json.dumps({k: v for k, v in summary.items() if k not in ("results", "diag_events")}, ensure_ascii=False), flush=True)
    sys.stdout.flush(); sys.stderr.flush()
    # Force process termination: Playwright/Edge helper cleanup can linger in headless audio sessions and would
    # otherwise overlap the next measurement run.
    os._exit(0 if summary["rounds_ok"] == summary["rounds_requested"] else 1)


if __name__ == "__main__":
    sys.exit(main())

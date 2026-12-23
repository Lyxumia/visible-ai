#!/usr/bin/env python3
"""Dedicated v80 barge-in / interrupt test (real browser + WebAudio + WS)."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
EDGE = "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"

HOOK = r"""
(function(){
  window.__v80BI = {starts: [], stops: [], chunks: [], done: [], interrupted: [], errors: [], wsClose: 0};
  var OWS = window.WebSocket;
  if (OWS) {
    var W = function(url, protos){ var ws = protos ? new OWS(url, protos) : new OWS(url);
      ws.addEventListener('message', function(ev){ try { var m = JSON.parse(ev.data); var now = performance.now();
        if (m.type === 'speak_chunk') window.__v80BI.chunks.push({t: now, turn: m.turn_id, tts_ms: m.tts_ms || null, dur: Number(m.duration) || 0});
        else if (m.type === 'turn_done') window.__v80BI.done.push({t: now, turn: m.turn_id});
        else if (m.type === 'interrupted') window.__v80BI.interrupted.push({t: now, wall: Date.now(), reason: m.reason || '', turn: m.turn_id});
        else if (m.type === 'error') window.__v80BI.errors.push({t: now, message: String(m.message || '').slice(0, 160)});
      } catch(e){} });
      ws.addEventListener('close', function(){ window.__v80BI.wsClose++; }); return ws; };
    W.prototype = OWS.prototype; W.CONNECTING=0; W.OPEN=1; W.CLOSING=2; W.CLOSED=3; window.WebSocket = W;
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
        var ctx = this.context || window.__v80AudioCtx; var now = ctx ? ctx.currentTime : 0;
        var target = (typeof when === 'number') ? when : now;
        window.__v80BI.starts.push({wall: Date.now(), perf: performance.now(), ctxNow: now, when: target,
          dur: this.buffer ? this.buffer.duration : 0, ctxDelayMs: Math.max(0, target - now) * 1000});
      }
    } catch(e){}
    return OStart.apply(this, arguments);
  };
  var OStop = AudioBufferSourceNode.prototype.stop;
  AudioBufferSourceNode.prototype.stop = function(){
    try { if (!this.__mateoMicInject) window.__v80BI.stops.push({t: performance.now(), wall: Date.now()}); } catch(e){}
    return OStop.apply(this, arguments);
  };
  window.addEventListener('error', function(e){ window.__v80BI.errors.push({message: String(e.message || e).slice(0, 160)}); });
})();
"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:19455")
    ap.add_argument("--out", default="docs/v80_bargein_test.json")
    args = ap.parse_args()
    report = {"version": "v80", "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
              "method": "Headless Edge/WebGL+WebAudio against isolated server; long answer starts playing, UI interrupt button clicked mid-audio, follow-up prompt sent.",
              "limits": ["Text-triggered; no microphone acoustic barge-in.", "Headless Edge/Mac, no physical iPhone."]}
    with sync_playwright() as pw:
        exe = EDGE if Path(EDGE).is_file() else None
        browser = pw.chromium.launch(executable_path=exe, headless=True,
                                     args=["--use-angle=metal", "--autoplay-policy=no-user-gesture-required", "--ignore-certificate-errors"])
        ctx = browser.new_context(viewport={"width": 1280, "height": 850}, service_workers="block")
        ctx.add_init_script(HOOK)
        page = ctx.new_page()
        errs = []
        page.on("pageerror", lambda e: errs.append(str(e)[:200]))
        page.goto(args.base + "/?v80_bargein=1", wait_until="domcontentloaded")
        page.wait_for_timeout(3500)
        if page.locator("#unlockBtn").is_visible():
            page.locator("#unlockBtn").click()
        for _ in range(120):
            page.wait_for_timeout(250)
            if page.evaluate("(()=>{const c=window.__mateoDebugClient&&window.__mateoDebugClient();return !!(c&&c.loadedAvatar&&!c._loadingNow&&c._packsLoaded&&Object.keys(c._packsLoaded).length>=4&&!c._packsPending)})()"):
                break
        page.locator("#btnChat").click()
        page.wait_for_timeout(350)
        page.locator("#chatInput").fill("Erzähl mir bitte in vier Sätzen etwas Aufmunterndes über unseren Abend.")
        page.locator("#chatSend").click()
        playing = False
        t_play = None
        t_send = page.evaluate("performance.now()")
        deadline = time.time() + 50
        while time.time() < deadline:
            page.wait_for_timeout(80)
            st = page.evaluate("""()=>{const b=window.__v80BI; return {starts:b.starts.length, chunks:b.chunks.length, last:b.starts.length?b.starts[b.starts.length-1]:null};}""")
            if st["starts"] > 0 and st["chunks"] > 0:
                s0 = st["last"]
                if (time.time() * 1000.0) >= (s0["wall"] + max(0.0, s0.get("ctxDelayMs", 0))) + 200:
                    playing = True
                    t_play = page.evaluate("performance.now()")
                    break
                # second chunk playing?
                if st["starts"] > 1:
                    last = page.evaluate("()=>{const b=window.__v80BI; return b.starts[b.starts.length-1];}")
                    if (time.time() * 1000.0) >= (last["wall"] + max(0.0, last.get("ctxDelayMs", 0))) + 150:
                        playing = True; t_play = page.evaluate("performance.now()"); break
        # Interrupt via the real UI button's click handler.
        t_int = page.evaluate("performance.now()")
        clicked = page.evaluate("""()=>{const b=document.getElementById('btnInterrupt'); if(!b) return false; b.click(); return true;}""")
        bi = {}
        for _ in range(120):
            page.wait_for_timeout(40)
            bi = page.evaluate("""()=>{const b=window.__v80BI; const d=window.__mateoDebug();
              return {stops:b.stops.slice(), interrupted:b.interrupted.slice(), idle:d.sessionState==='idle'&&!d.turnActive&&!d.rec};}""")
            if bi.get("stops") and bi.get("interrupted"):
                break
        first_stop = min((x["t"] for x in bi.get("stops") or []), default=None)
        first_ws = min((x["t"] for x in bi.get("interrupted") or []), default=None)
        # Follow-up after interruption.
        for _ in range(80):
            page.wait_for_timeout(120)
            if page.evaluate("(()=>{const d=window.__mateoDebug(); return d.sessionState==='idle'&&!d.turnActive&&!d.rec;})()"):
                break
        page.evaluate("()=>{const b=window.__v80BI; b.starts.length=0; b.stops.length=0; b.chunks.length=0; b.done.length=0; b.errors.length=0; b.interrupted.length=0;}")
        page.locator("#chatInput").fill("Danke, das reicht. Was machst du gerade?")
        t_follow = page.evaluate("performance.now()")
        page.locator("#chatSend").click()
        done = False
        st = {}
        t0 = time.time()
        while time.time() - t0 < 50:
            page.wait_for_timeout(150)
            st = page.evaluate("""()=>{const b=window.__v80BI; const d=window.__mateoDebug();
              let audioEnd=0; for(const x of b.starts){ const e=(x.wall||Date.now())+Math.max(0,(x.dur||0))*1000; if(e>audioEnd) audioEnd=e; }
              return {chunks:b.chunks.length, done:b.done.length, starts:b.starts.length, audioEnd, errors:b.errors.slice(),
                first:b.chunks.length ? b.chunks[0].t - (window.__v80FollowStart||performance.now()) : null,
                idle:d.sessionState==='idle'&&!d.turnActive&&!d.rec, diag:window.__mateoSpeechDiag?window.__mateoSpeechDiag():null};}""")
            if st["done"] > 0 and st["starts"] > 0 and st["idle"] and (time.time() * 1000.0) > st["audioEnd"] + 200:
                done = True
                break
            if st["done"] > 0 and st["chunks"] == 0 and st["idle"]:
                done = True
                break
        follow_chunk = page.evaluate("()=>{const b=window.__v80BI; return b.chunks.length ? b.chunks[0].t : null;}")
        report.update({
            "playing_at_interrupt": bool(playing),
            "interrupt_clicked": bool(clicked),
            "start_to_audible_ms": round(t_play - t_send, 1) if t_play is not None else None,
            "interrupt_to_sources_stopped_ms": round(first_stop - t_int, 1) if first_stop is not None else None,
            "interrupt_to_ws_interrupted_ms": round(first_ws - t_int, 1) if first_ws is not None else None,
            "stop_calls": len(bi.get("stops") or []),
            "interrupted_messages": len(bi.get("interrupted") or []),
            "followup_ok": bool(done),
            "followup_first_chunk_ms": round(follow_chunk - t_follow, 1) if follow_chunk is not None else None,
            "followup_chunks": st.get("chunks"),
            "followup_underruns": (st.get("diag") or {}).get("underruns", 0),
            "followup_rebuffers": (st.get("diag") or {}).get("rebuffers", 0),
            "followup_errors": st.get("errors", []),
            "page_errors": errs[:8],
        })
        report["ok"] = bool(playing and clicked and first_stop is not None and first_ws is not None and done
                            and not report["followup_errors"] and not errs)
        browser.close()
    out = ROOT / args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=1))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

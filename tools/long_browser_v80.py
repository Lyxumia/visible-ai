#!/usr/bin/env python3
"""Real wall-clock endurance test for v80 in a real browser (headless Edge/WebGL).

Designed for a >=60 minute wall-clock run against the deployed production app
with multiple persistent residents.  It uses normal owner access, keeps the
Living Mode running, travels between real rooms through doors/corridors,
switches camera modes, starts sitting/lying/shower activities through the real
quick UI, sends chat questions and records:
  * sampling FPS / WebGL draw calls / triangles / JS heap / active residents
  * camera path/frames via WebGL loop (walking state, view key)
  * model requests and failures, WebSocket closes, page/console errors
  * speech first-block / underruns / rebuffers for chat turns
Writes an incrementally updated JSON report (no secrets).
"""
from __future__ import annotations

import argparse
import json
import math
import statistics
import ssl
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
EDGE = "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"
ROOMS = ["kitchen", "bathroom", "living", "study", "bedroom", "sauna"]
CAMERA_MODES = ["auto", "follow_primary", "fixed_room", "overview"]
QUICK_ACTS = [("seated", "seated"), ("k70_laptop_desk", "k70_laptop_desk"),
              ("a2lie_aufwachen_01", "a2lie_aufwachen_01"), ("bad_shower", "bad_shower")]
CHAT_PROMPTS = [
    "Was machst du gerade?", "Wer ist noch zu Hause?", "Was hast du heute schon gemacht?",
    "Was macht ihr heute Abend?", "Hast du gerade Zeit für mich?", "Warum bist du in der Küche?",
]

HOOK = r"""
(function(){
  window.__v80Long = {wsCloses: 0, wsOpens: 0, wsMessages: {}, errors: [], consoleErrors: []};
  var OWS = window.WebSocket;
  if (OWS) {
    var W = function(url, protos){ var ws = protos ? new OWS(url, protos) : new OWS(url);
      window.__v80Long.wsOpens++;
      ws.addEventListener('close', function(){ window.__v80Long.wsCloses++; });
      ws.addEventListener('message', function(ev){ try { var m = JSON.parse(ev.data); var t = m.type || '?'; window.__v80Long.wsMessages[t] = (window.__v80Long.wsMessages[t] || 0) + 1;
        if (t === 'speak_chunk') { (window.__v80Long.chunks = window.__v80Long.chunks || []).push({t: performance.now(), turn: m.turn_id, tts_ms: m.tts_ms || null, dur: Number(m.duration) || 0}); }
        if (t === 'turn_done') { (window.__v80Long.done = window.__v80Long.done || []).push({t: performance.now(), turn: m.turn_id, chunks: m.chunks}); } } catch(e){} });
      return ws; };
    W.prototype = OWS.prototype; W.CONNECTING=0; W.OPEN=1; W.CLOSING=2; W.CLOSED=3; window.WebSocket = W;
  }
  window.addEventListener('error', function(e){ window.__v80Long.errors.push(String((e && e.message) || e).slice(0, 240)); });
  window.addEventListener('unhandledrejection', function(e){ window.__v80Long.errors.push('rejection:' + String((e && e.reason) || '').slice(0, 200)); });
  var OC = console.error;
  console.error = function(){ try { window.__v80Long.consoleErrors.push(Array.prototype.slice.call(arguments).map(String).join(' ').slice(0, 220)); } catch(e){} return OC.apply(console, arguments); };
})();
"""


def http_json(url: str, method: str = "GET", payload: dict | None = None, timeout: float = 20.0):
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json"})
    ctx = ssl._create_unverified_context()
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
        return json.loads(r.read().decode("utf-8"))


def stats(vals: list[float]) -> dict | None:
    vals = [float(v) for v in vals if isinstance(v, (int, float)) and math.isfinite(v)]
    if not vals:
        return None
    s = sorted(vals)
    return {"n": len(s), "median": round(statistics.median(s), 2),
            "p95": round(s[min(len(s) - 1, int(round(0.95 * (len(s) - 1))))], 2),
            "min": round(s[0], 2), "max": round(s[-1], 2), "mean": round(statistics.mean(s), 2)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8443")
    ap.add_argument("--out", default="docs/v80_long_browser.json")
    ap.add_argument("--duration", type=float, default=3600.0)
    ap.add_argument("--sample", type=float, default=15.0)
    ap.add_argument("--action-interval", type=float, default=28.0)
    ap.add_argument("--companions", default="colten_derozen,mark_phillips,matthias_schweighoefer")
    ap.add_argument("--skip-companion-setup", action="store_true")
    ap.add_argument("--restore-living", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    base = args.base.rstrip("/")
    out_path = ROOT / args.out
    out_path.parent.mkdir(parents=True, exist_ok=True)
    safe_base = (base.split("://")[0] + "://<configured-host>") if "://" in base else "<configured-host>"
    report: dict = {
        "version": "v80", "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"), "base": safe_base,
        "planned_duration_s": args.duration,
        "method": "Wall-clock real browser endurance run (headless Edge/WebGL) against deployed app; owner access without token; real room travel, quick UI activities, chat turns, Living Mode with multiple persistent residents.",
        "limits": ["Headless Edge on Mac, not physical iPhone/Safari.",
                   "WebGL headless uses local Metal/ANGLE; GPU load differs from Spooky CPU server + physical display.",
                   "Long run uses owner access and normal UI; original living config is captured and restored if --restore-living is set."],
        "actions": [], "chats": [], "events": [],
    }
    original_living = None
    original_state = None
    try:
        if not args.skip_companion_setup:
            try:
                lv = http_json(base + "/api/client/living")
                cfg = lv.get("config") or {}
                original_living = {k: cfg.get(k) for k in ("mode", "companion", "companions", "social_life", "social_activity")}
                state = lv.get("state") or {}
                original_state = {"current": state.get("current"), "companions": state.get("companions")}
                report["original_living"] = original_living
            except Exception as exc:
                report["events"].append({"t": 0, "event": "living_get_failed", "error": str(exc)[:200]})
            try:
                active = None
                cfg_res = http_json(base + "/api/client/config") if False else None
                av = http_json(base + "/api/client/living").get("config", {}).get("residents") or []
                active = av[0] if av else None
                comps = [c.strip() for c in args.companions.split(",") if c.strip()]
                if active and active in comps:
                    comps = [c for c in comps if c != active]
                payload = {"companions": comps[:4]}
                if comps:
                    payload["companion"] = comps[0]
                payload["mode"] = "living"
                res = http_json(base + "/api/client/living", "POST", payload)
                report["companion_setup"] = {"ok": True, "payload": payload, "residents": (res.get("config") or {}).get("residents"),
                                              "companions": (res.get("config") or {}).get("companions")}
            except Exception as exc:
                report["events"].append({"t": 0, "event": "living_setup_failed", "error": str(exc)[:240]})
        t0 = time.monotonic()
        with sync_playwright() as pw:
            exe = EDGE if Path(EDGE).is_file() else None
            browser = pw.chromium.launch(executable_path=exe, headless=True,
                                         args=["--use-angle=metal", "--ignore-certificate-errors", "--enable-precise-memory-info",
                                               "--autoplay-policy=no-user-gesture-required"])
            ctx = browser.new_context(viewport={"width": 1280, "height": 850}, ignore_https_errors=True, service_workers="block")
            ctx.add_init_script(HOOK)
            page = ctx.new_page()
            page_errors: list[str] = []
            model_requests = {"total": 0, "ok": 0, "failed": [], "glb": 0, "glb_failed": []}
            reloads = {"count": 0}

            def on_response(r):
                u = r.url
                if "/api/avatar/3d/model/" in u:
                    model_requests["total"] += 1
                    if r.status < 400:
                        model_requests["ok"] += 1
                    else:
                        model_requests["failed"].append({"status": r.status, "url": u.split("?")[0].split("/api/avatar/3d/model/")[-1]})
                elif ".glb" in u:
                    model_requests["glb"] += 1
                    if r.status >= 400:
                        model_requests["glb_failed"].append({"status": r.status, "url": u.split("/")[-1]})
            page.on("response", on_response)
            page.on("pageerror", lambda e: page_errors.append(str(e)[:240]))
            page.on("requestfailed", lambda req: report["events"].append({"t": round(time.monotonic() - t0, 1), "event": "requestfailed", "url": req.url.split("?")[0][-120:], "err": str(req.failure)[:100]}))
            page.goto(base + "/?v80_long_browser=1", wait_until="domcontentloaded", timeout=90000)
            page.wait_for_timeout(4500)
            if page.locator("#unlockBtn").is_visible():
                page.locator("#unlockBtn").click()
            for _ in range(160):
                page.wait_for_timeout(250)
                if page.evaluate("(()=>{const c=window.__mateoDebugClient&&window.__mateoDebugClient();return !!(c&&c.loadedAvatar&&!c._loadingNow&&c._packsLoaded&&Object.keys(c._packsLoaded).length>=4&&!c._packsPending)})()"):
                    break
            report["start_state"] = page.evaluate("""()=>{const d=window.__mateoDebug(); const c=window.__mateoDebugClient(); const w=window.__mateoDebugWorld?window.__mateoDebugWorld():{};
              let renderer=''; try { const gl=c.renderer&&c.renderer.getContext&&c.renderer.getContext(); const ext=gl&&gl.getExtension('WEBGL_debug_renderer_info'); renderer=gl?String(gl.getParameter(ext?ext.UNMASKED_RENDERER_WEBGL:gl.RENDERER)||''):''; } catch(e){}
              return {build:d.build, avatar:c.loadedAvatar, outlet:c.loadedOutfit, livingMode:d.livingMode, room:(w.state&&w.state.primary&&w.state.primary.room)||null,
                actors:Object.keys(w.state||{}), gpu:renderer, ua:navigator.userAgent, wsCloses:(window.__v80Long&&window.__v80Long.wsCloses)||0};}""")
            report["start_state"]["living_config_api"] = (http_json(base + "/api/client/living").get("config") or {}) if args.base.startswith("http") else None
            page.evaluate("()=>{if(window.__v80Long) window.__v80Long.baseCloses = window.__v80Long.wsCloses || 0;}")
            startup_ws_closes = int(report["start_state"].get("wsCloses") or 0)
            report["startup_ws_closes"] = startup_ws_closes
            samples: list[dict] = []
            state = {"travels": 0, "travel_ok": 0, "rooms": set(), "acts": [], "chats_ok": 0, "chats_total": 0,
                     "chat_underruns": 0, "chat_rebuffers": 0, "max_resident_proxies": 0, "max_actors": 0, "living_seen": 0,
                     "camera_modes_switched": 0, "resident_names": set()}
            last_sample = -1e9
            last_action = -1e9
            act_i = 0
            next_quick_at = 0.0
            next_chat_at = 0.0
            next_cam_at = 0.0
            chat_i = 0
            quick_i = 0

            def sample(force=False):
                nonlocal last_sample
                now = time.monotonic() - t0
                if not force and now - last_sample < args.sample:
                    return None
                last_sample = now
                try:
                    s = page.evaluate("""()=>{const c=window.__mateoDebugClient(); if(!c) return {error:'no client'};
                      const m=c.getApartmentMetrics?c.getApartmentMetrics():{}; const w=window.__mateoDebugWorld?window.__mateoDebugWorld():{};
                      const l=window.__v80Long||{}; const actors=(w.state)||{};
                      let heap=null; try { heap=performance.memory?Math.round(performance.memory.usedJSHeapSize/1048576):null; } catch(e){}
                      const res=Array.isArray(m.residentActors)?m.residentActors.slice():[];
                      const pres=Object.keys(actors).filter(k=>k.indexOf('resident_')===0);
                      return {fps:Number(m.fps)||Number(c.fps)||0, calls:Number(m.calls)||0, triangles:Number(m.triangles)||0,
                        heap_mb:heap, room:(w.state&&w.state.primary&&w.state.primary.room)||'', walking:!!m.walking,
                        actors:Object.keys(actors), actor_rooms:Object.fromEntries(Object.entries(actors).map(([k,v])=>[k,{avatar:(v&&v.avatar)||'',room:(v&&v.room)||'',activity:(v&&v.activity)||''}])),
                        resident_actors:res.filter(a=>a&&a.isAvatar&&a.visible).length, resident_present:pres.length,
                        clip:(w.state&&w.state.primary&&w.state.primary.activity)||c.currentClip||'',
                        living_mode:!!(window.__mateoDebug&&window.__mateoDebug().livingMode==='living'), ws_closes:Math.max(0,(l.wsCloses||0)-(l.baseCloses||0)), errors:(l.errors||[]).length,
                        console_errors:(l.consoleErrors||[]).length, ws_opens:l.wsOpens||0};}""")
                except Exception as exc:
                    s = {"error": str(exc)[:160]}
                s["t_s"] = round(now, 1)
                samples.append(s)
                state["rooms"].add(s.get("room") or "")
                state["max_resident_proxies"] = max(state["max_resident_proxies"], int(s.get("resident_actors") or 0))
                state["max_actors"] = max(state["max_actors"], len(s.get("actors") or []))
                if s.get("living_mode"):
                    state["living_seen"] += 1
                for k, v in (s.get("actor_rooms") or {}).items():
                    if v.get("avatar") and k.startswith("resident_"):
                        state["resident_names"].add(v.get("avatar") or k)
                return s

            def wait_idle(timeout=25.0):
                end = time.monotonic() + timeout
                while time.monotonic() < end:
                    sample()
                    idle = page.evaluate("(()=>{const d=window.__mateoDebug(); return !!d && d.sessionState==='idle' && !d.turnActive && !d.rec;})()")
                    if idle:
                        return True
                    page.wait_for_timeout(300)
                return False

            def do_travel(room):
                res = page.evaluate("(r)=>{try{return window.__mateoDebugWorldTravel('primary', r);}catch(e){return {ok:false,error:String(e)};}}", room)
                ok_plan = bool(isinstance(res, dict) and res.get("ok"))
                plan_s = float(((res or {}).get("plan") or {}).get("travel_s") or 0.0) if ok_plan else 0.0
                arrived = False
                deadline = time.monotonic() + max(6.0, plan_s + 8.0)
                while time.monotonic() < deadline:
                    page.wait_for_timeout(500)
                    sample()
                    st = page.evaluate("(()=>{const w=window.__mateoDebugWorld?window.__mateoDebugWorld():{}; return {walk:!!(w.metrics&&w.metrics.walking), room:(w.state&&w.state.primary&&w.state.primary.room)||'', status:(w.state&&w.state.primary&&w.state.primary.status)||''};})()")
                    if st.get("room") == room and not st.get("walk") and st.get("status") in ("activity", "idle", "walking"):
                        if not st.get("walk"):
                            arrived = True
                            break
                state["travels"] += 1
                state["travel_ok"] += int(arrived)
                report["actions"].append({"t": round(time.monotonic() - t0, 1), "type": "travel", "room": room, "plan": ok_plan,
                                          "plan_travel_s": round(plan_s, 2), "arrived": bool(arrived)})

            def do_quick(query, want):
                try:
                    if not page.locator("#quickActivityBtn").is_visible():
                        page.evaluate("()=>document.getElementById('quickBar') && document.getElementById('quickBar').classList.remove('is-hidden')")
                    page.locator("#quickActivityBtn").click(force=True)
                    page.wait_for_timeout(250)
                    page.locator("#quickActivitySearch").fill(query)
                    page.wait_for_timeout(400)
                    row = page.locator(f'[data-quick-activity="{want}"]')
                    if row.count() == 0:
                        row = page.locator("[data-quick-activity]").first
                    aid = row.get_attribute("data-quick-activity") if row.count() else ""
                    if row.count():
                        row.click(force=True)
                    page.wait_for_timeout(2600)
                    sample()
                    st = page.evaluate("""()=>{const c=window.__mateoDebugClient(); const w=window.__mateoDebugWorld?window.__mateoDebugWorld():{};
                      return {clip:c.currentClip||'', room:(w.state&&w.state.primary&&w.state.primary.room)||'', scene:c.sceneName||''};}""")
                    try:
                        page.evaluate("()=>{try{window.__mateoDebugResumeLiving();}catch(e){}}")
                    except Exception:
                        pass
                    state["acts"].append({"query": query, "started": aid, "clip": st.get("clip"), "room": st.get("room"), "scene": st.get("scene")})
                    report["actions"].append({"t": round(time.monotonic() - t0, 1), "type": "quick_activity", "query": query, "started": aid, "observed": st})
                except Exception as exc:
                    try:
                        page.keyboard.press("Escape")
                    except Exception:
                        pass
                    report["actions"].append({"t": round(time.monotonic() - t0, 1), "type": "quick_activity", "query": query, "error": str(exc)[:180]})

            def do_chat(prompt):
                state["chats_total"] += 1
                t_chat = time.monotonic()
                try:
                    page.locator("#btnChat").click()
                    page.wait_for_timeout(250)
                    wait_idle(12.0)
                    page.evaluate("()=>{if(window.__v80Long){window.__v80Long.chatStart=performance.now(); window.__v80Long.chunks=[]; window.__v80Long.done=[]; window.__v80Long.chatBase=(window.__v80Long.wsMessages.speak_chunk||0);}}")
                    page.locator("#chatInput").fill(prompt)
                    page.locator("#chatSend").click()
                    first_ms = None
                    done = False
                    t_limit = time.monotonic() + 55.0
                    while time.monotonic() < t_limit:
                        page.wait_for_timeout(400)
                        sample()
                        st = page.evaluate("""()=>{const d=window.__mateoDebug(); const l=window.__v80Long||{}; const diag=window.__mateoSpeechDiag?window.__mateoSpeechDiag():{};
                          return {chunks:l.wsMessages&&l.wsMessages.speak_chunk||0, done:l.wsMessages&&l.wsMessages.turn_done||0,
                            idle:d.sessionState==='idle' && !d.turnActive, diag:diag};}""")
                        if st.get("done", 0) > 0 and st.get("idle"):
                            done = True
                            break
                    diag = st.get("diag") or {}
                    speech = page.evaluate("()=>{const l=window.__v80Long||{}; const ch=l.chunks||[]; const dn=l.done||[]; return {chunks:ch.length, first: ch.length ? Math.round(ch[0].t - l.chatStart) : null, first_tts_ms: ch.length ? ch[0].tts_ms : null, done: dn.length};}")
                    entry = {"t": round(t_chat - t0, 1), "prompt": prompt, "ok": bool(done),
                             "turn_wall_ms": round((time.monotonic() - t_chat) * 1000.0, 1),
                             "first_chunk_ms": first_ms if first_ms is not None else speech.get("first"),
                             "first_chunk_tts_ms": speech.get("first_tts_ms"),
                             "chunks": speech.get("chunks"),
                             "underruns": diag.get("underruns", 0), "rebuffers": diag.get("rebuffers", 0),
                             "streaming": diag.get("streaming")}
                    report["chats"].append(entry)
                    state["chats_ok"] += int(bool(done))
                    state["chat_underruns"] += int(diag.get("underruns") or 0)
                    state["chat_rebuffers"] += int(diag.get("rebuffers") or 0)
                    try:
                        page.locator("#chatClose").click()
                    except Exception:
                        try:
                            page.keyboard.press("Escape")
                        except Exception:
                            pass
                except Exception as exc:
                    report["chats"].append({"t": round(t_chat - t0, 1), "prompt": prompt, "ok": False, "error": str(exc)[:180]})

            def do_camera(mode):
                try:
                    el = page.locator("#quickCamera")
                    if el.count():
                        el.select_option(mode)
                        state["camera_modes_switched"] += 1
                        report["actions"].append({"t": round(time.monotonic() - t0, 1), "type": "camera_mode", "mode": mode})
                    page.wait_for_timeout(1400)
                    sample()
                except Exception as exc:
                    report["actions"].append({"t": round(time.monotonic() - t0, 1), "type": "camera_mode", "mode": mode, "error": str(exc)[:120]})

            # Initial baseline sample.  Start the measured wall-clock window only
            # after the app + GLB are loaded so the endurance duration is honest.
            t0 = time.monotonic()
            sample(force=True)
            loop_end = t0 + args.duration
            idx = 0
            while time.monotonic() < loop_end:
                elapsed = time.monotonic() - t0
                # Periodic actions on wall-clock schedule.
                if elapsed >= next_cam_at:
                    next_cam_at = elapsed + 120.0
                    do_camera(CAMERA_MODES[(idx // 3) % len(CAMERA_MODES)])
                if elapsed >= next_quick_at:
                    next_quick_at = elapsed + 300.0
                    q, w = QUICK_ACTS[quick_i % len(QUICK_ACTS)]
                    quick_i += 1
                    do_quick(q, w)
                if elapsed >= next_chat_at:
                    next_chat_at = elapsed + 240.0
                    do_chat(CHAT_PROMPTS[chat_i % len(CHAT_PROMPTS)])
                    chat_i += 1
                if elapsed >= last_action:
                    last_action = elapsed + args.action_interval
                    do_travel(ROOMS[act_i % len(ROOMS)])
                    act_i += 1
                sample()
                # Persist report incrementally (small raw samples list).
                if idx % 4 == 0:
                    report["samples_count"] = len(samples)
                    report["last_t_s"] = round(time.monotonic() - t0, 1)
                    report["partial"] = {
                        "fps_median": stats([s.get("fps") for s in samples[-60:]]),
                        "actions": len(report["actions"]), "chats": len(report["chats"]),
                    }
                    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
                idx += 1
                remaining = loop_end - time.monotonic()
                page.wait_for_timeout(int(max(250, min(2000, remaining * 1000))))
            # Final sample and summary.
            sample(force=True)
            end_state = page.evaluate("""()=>{const d=window.__mateoDebug(); const c=window.__mateoDebugClient(); const w=window.__mateoDebugWorld?window.__mateoDebugWorld():{}; const l=window.__v80Long||{};
              return {livingMode:d.livingMode, room:(w.state&&w.state.primary&&w.state.primary.room)||null, actors:w.state||{},
                wsCloses:Math.max(0,(l.wsCloses||0)-(l.baseCloses||0)), wsClosesTotal:l.wsCloses||0, wsOpens:l.wsOpens||0, errors:l.errors||[], consoleErrors:l.consoleErrors||[],
                diag:window.__mateoSpeechDiag?window.__mateoSpeechDiag():null, avatar:c.loadedAvatar, outfit:c.loadedOutfit};}""")
            report["end_state"] = end_state
            report["page_errors"] = page_errors[:20]
            report["model_requests"] = model_requests
            report["duration_s"] = round(time.monotonic() - t0, 1)
            report["samples"] = samples
            report["summary"] = {
                "duration_s": report["duration_s"], "samples": len(samples),
                "fps": stats([s.get("fps") for s in samples]),
                "calls": stats([s.get("calls") for s in samples]),
                "triangles": stats([s.get("triangles") for s in samples]),
                "heap_mb": stats([s.get("heap_mb") for s in samples]),
                "travels": state["travels"], "travels_ok": state["travel_ok"],
                "rooms_visited": sorted(r for r in state["rooms"] if r),
                "quick_activities": state["acts"],
                "camera_modes_switched": state["camera_modes_switched"],
                "chats_total": state["chats_total"], "chats_ok": state["chats_ok"],
                "chat_underruns": state["chat_underruns"], "chat_rebuffers": state["chat_rebuffers"],
                "max_resident_proxies": state["max_resident_proxies"], "max_actors": state["max_actors"],
                "resident_names_seen": sorted(state["resident_names"]),
                "living_seen_samples": state["living_seen"],
                "ws_closes": end_state.get("wsCloses", 0), "ws_closes_total": end_state.get("wsClosesTotal", 0), "ws_closes_startup": startup_ws_closes, "ws_opens": end_state.get("wsOpens", 0),
                "page_errors": len(page_errors), "js_errors": len(end_state.get("errors") or []),
                "console_errors": len(end_state.get("consoleErrors") or []),
                "model_requests_total": model_requests["total"], "model_requests_ok": model_requests["ok"],
                "model_requests_failed": len(model_requests["failed"]), "glb_requests": model_requests["glb"],
                "glb_failed": len(model_requests["glb_failed"]),
            }
            ms = report["summary"]
            report["ok"] = bool(
                (not args.dry_run and report["duration_s"] >= args.duration - 1.0 or args.dry_run and report["duration_s"] >= args.duration - 1.0)
                and len(samples) >= max(5, int(args.duration / max(args.sample, 1.0)) * 0.5)
                and ms["max_actors"] >= 3 and ms["living_seen_samples"] > 0
                and len(ms["rooms_visited"]) >= 3 and ms["travels_ok"] >= 1
                and ms["chats_ok"] >= 1 and ms["model_requests_failed"] == 0
                and ms["ws_closes"] == 0 and ms["page_errors"] == 0)
            out_path.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            print(json.dumps({"ok": report["ok"], "duration_s": report["duration_s"], "samples": len(samples),
                              "summary": {k: v for k, v in ms.items() if k != "quick_activities"}}, ensure_ascii=False, indent=1))
            browser.close()
    except Exception as exc:
        report["fatal"] = str(exc)[:400]
        report["timestamp_end"] = time.strftime("%Y-%m-%d %H:%M:%S")
        out_path.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print("FATAL", exc)
        return 2
    finally:
        if args.restore_living and original_living:
            try:
                payload = {k: v for k, v in original_living.items() if v is not None}
                if "companions" in original_living and original_living["companions"] is not None:
                    payload["companions"] = original_living["companions"]
                if "companion" in original_living:
                    payload["companion"] = original_living["companion"] or ""
                http_json(base + "/api/client/living", "POST", payload)
                report["restored_living"] = payload
            except Exception as exc:
                report["restore_error"] = str(exc)[:200]
            try:
                out_path.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            except Exception:
                pass
    return 0 if report.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())

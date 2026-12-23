#!/usr/bin/env python3
"""Live production visual verification for v81 multi-resident real avatar rendering.

Uses owner access (no token), configures additional residents temporarily
through the normal owner endpoint, captures real production screenshots,
checks scene-graph realities (skinned GLB avatars, no proxies/labels), then
restores the original living configuration.  No production data is exported.
"""
from __future__ import annotations
import argparse, json, ssl, time, urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(__file__).resolve().parent.parent
EDGE = "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"

def http(url, payload=None, timeout=25):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, method="POST" if data is not None else "GET", headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout, context=ssl._create_unverified_context()) as r:
        return json.loads(r.read().decode())

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--out", default="docs/v81_production_visual.json")
    ap.add_argument("--shots", default="docs/v81_production")
    args = ap.parse_args(); base = args.base.rstrip("/")
    out = ROOT / args.out; shots = ROOT / args.shots; shots.mkdir(parents=True, exist_ok=True)
    rep = {"version": "v81", "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
           "method": "Real deployed production URL (owner access), actual browser screenshots + scene assertions; temporary companions restored afterwards.",
           "limits": ["Headless Edge/WebGL on Mac; no physical iPhone."], "screenshots": [], "checks": {}}
    original = None; errs = []
    try:
        lv = http(base + "/api/client/living")
        oc = lv.get("config") or {}
        original = {k: oc.get(k) for k in ("mode", "companion", "companions", "social_life", "social_activity")}
        rep["original_living"] = original
        setup = http(base + "/api/client/living", {"companions": ["colten_derozen", "mark_phillips", "matthias_schweighoefer"],
                                                   "companion": "colten_derozen", "mode": "living", "social_life": True, "social_activity": "balanced"})
        rep["setup_residents"] = (setup.get("config") or {}).get("residents")
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=EDGE if Path(EDGE).is_file() else None, headless=True,
                                         args=["--use-angle=metal", "--ignore-certificate-errors", "--autoplay-policy=no-user-gesture-required"])
            ctx = browser.new_context(viewport={"width": 1280, "height": 850}, ignore_https_errors=True, service_workers="block")
            page = ctx.new_page(); page.on("pageerror", lambda e: errs.append(str(e)[:220]))
            page.goto(base + "/?v81_production_visual=1", wait_until="domcontentloaded", timeout=90000)
            page.wait_for_timeout(4500)
            if page.locator("#unlockBtn").is_visible(): page.locator("#unlockBtn").click()
            ready = False
            for _ in range(240):
                page.wait_for_timeout(500)
                if page.evaluate("(()=>{const c=window.__mateoDebugClient&&window.__mateoDebugClient();return !!(c&&c.loadedAvatar&&!c._loadingNow&&c._packsLoaded&&Object.keys(c._packsLoaded).length>=4&&!c._packsPending)})()"):
                    ready = True; break
            loaded = False; m = None
            for _ in range(240):
                page.wait_for_timeout(500)
                m = page.evaluate("""()=>{const c=window.__mateoDebugClient(); const a=c.getApartmentMetrics(); let proxyNames=[], spritesUnder=0;
                  c.scene.traverse(o=>{const n=String(o.name||''); if(/resident_proxy|proxy_|nameplate|debug_proxy/i.test(n))proxyNames.push(n);});
                  (a.residentActors||[]).forEach(x=>{});
                  return {mode:window.__mateoDebug().livingMode, actors:a.residentActors||[], primaryPos:a.primaryPos, primaryRoom:a.primaryRoom,
                    companionPos:a.companionPos, companionRoom:a.companionRoom, fps:c.fps, calls:a.calls, triangles:a.triangles,
                    proxyNames, avatar:c.loadedAvatar, build:window.__mateoDebug().build};}""")
                vis = [x for x in (m.get("actors") or []) if x.get("visible") and x.get("loaded") and x.get("isAvatar")]
                if m.get("mode") == "living" and len(vis) >= 2:
                    loaded = True; break
            rep["checks"]["ready"] = ready; rep["checks"]["actors_loaded"] = loaded
            p = shots / "production_four_active.png"; page.screenshot(path=str(p)); rep["screenshots"].append({"file": str(p.relative_to(ROOT))})
            # Travel primary to first extra resident's actual room for a shared-room production screenshot.
            ex = [x for x in (m.get("actors") or []) if x.get("visible") and x.get("isAvatar")]
            shared_room = ex[0].get("room") if ex else None
            if shared_room and m.get("primaryRoom") != shared_room:
                page.evaluate("(r)=>{try{return window.__mateoDebugWorldTravel('primary', r);}catch(e){return {ok:false};}}", shared_room)
                for _ in range(100):
                    page.wait_for_timeout(300)
                    st = page.evaluate("()=>{const w=window.__mateoDebugWorld(); return {walk:!!(w.metrics&&w.metrics.walking), room:w.state.primary.room};}")
                    if not st.get("walk") and st.get("room") == shared_room: break
                page.wait_for_timeout(1200)
                m2 = page.evaluate("""()=>{const c=window.__mateoDebugClient(); const a=c.getApartmentMetrics(); return {actors:a.residentActors||[], primaryRoom:a.primaryRoom, primaryPos:a.primaryPos, companionRoom:a.companionRoom, companionPos:a.companionPos, fps:c.fps};}""")
                m = m2
            p2 = shots / "production_shared_room.png"; page.screenshot(path=str(p2)); rep["screenshots"].append({"file": str(p2.relative_to(ROOT))})
            rep["metrics"] = m
            rep["checks"]["no_proxy_names"] = not (m.get("proxyNames") or [])
            rep["checks"]["all_visible_are_real_avatars"] = all(x.get("isAvatar") and int(x.get("skinnedMeshes") or 0) >= 1 for x in (m.get("actors") or []) if x.get("visible"))
            rep["checks"]["real_model_urls"] = [x.get("modelUrl") for x in (m.get("actors") or []) if x.get("loaded")]
            rep["page_errors"] = errs[:8]
            browser.close()
    except Exception as exc:
        rep["fatal"] = str(exc)[:300]
    finally:
        if original is not None:
            try:
                comps = [x for x in (original.get("companions") or []) if x]
                if not comps and original.get("companion"): comps = [original["companion"]]
                payload = {"mode": original.get("mode") or "manual", "companions": comps}
                if original.get("social_life") is not None: payload["social_life"] = bool(original["social_life"])
                if original.get("social_activity"): payload["social_activity"] = original["social_activity"]
                http(base + "/api/client/living", payload)
                rep["restored_living"] = payload
            except Exception as exc:
                rep["restore_error"] = str(exc)[:200]
    rep["ok"] = bool(not rep.get("fatal") and not rep.get("page_errors") and rep.get("checks", {}).get("ready")
                     and rep.get("checks", {}).get("actors_loaded") and rep.get("checks", {}).get("no_proxy_names")
                     and rep.get("checks", {}).get("all_visible_are_real_avatars")
                     and all(x.get("isAvatar") for x in (rep.get("metrics", {}).get("actors") or [])))
    out.write_text(json.dumps(rep, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"ok": rep["ok"], "checks": rep.get("checks"), "page_errors": rep.get("page_errors"),
                      "fps": (rep.get("metrics") or {}).get("fps"), "actors": [(x.get("avatar"), x.get("room"), x.get("modelUrl"), x.get("isAvatar"), x.get("skinnedMeshes")) for x in (rep.get("metrics", {}).get("actors") or [])]}, ensure_ascii=False, indent=1))
    return 0 if rep["ok"] else 1

if __name__ == "__main__":
    raise SystemExit(main())

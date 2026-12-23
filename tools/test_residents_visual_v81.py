#!/usr/bin/env python3
"""Visual + automated acceptance for multi-resident full avatars (isolated server).

Verifies every visible additional resident is a real avatar GLB (SkinnedMesh
skeleton, outfit, face/hair), never primitive geometry/debug proxy/name label.
Produces real browser screenshots for 1,2,3,4 active residents, same/different
rooms, room changes, observed-avatar switch, restart restore, manual/living and
low-power device emulation.  Does not touch production data.
"""
from __future__ import annotations

import argparse
import json
import ssl
import time
import urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
EDGE = "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"


def post_living(base: str, payload: dict) -> dict:
    req = urllib.request.Request(base + "/api/client/living", data=json.dumps(payload).encode(),
                                 method="POST", headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20, context=ssl._create_unverified_context()) as r:
        return json.loads(r.read().decode())


def wait_ready(page, timeout_s=40):
    end = time.time() + timeout_s
    while time.time() < end:
        page.wait_for_timeout(250)
        if page.evaluate("(()=>{const c=window.__mateoDebugClient&&window.__mateoDebugClient();return !!(c&&c.loadedAvatar&&!c._loadingNow&&c._packsLoaded&&Object.keys(c._packsLoaded).length>=4&&!c._packsPending)})()"):
            return True
    return False


def metrics(page):
    return page.evaluate("""()=>{
      const c=window.__mateoDebugClient(); if(!c) return {error:'no client'};
      const m=c.getApartmentMetrics ? c.getApartmentMetrics() : {};
      const d=window.__mateoDebug ? window.__mateoDebug() : {};
      const w=window.__mateoDebugWorld ? window.__mateoDebugWorld() : {};
      let sprites=0, proxyNames=[], labelSprites=[], residentRoots=[], residentMeshes=0, residentSkinned=0, nonSkinnedResidentMeshes=0;
      try { c.scene.traverse(function(o){
        if(o.isSprite) sprites++;
        var n=String(o.name||'');
        if(/resident_proxy|proxy_|debug_proxy|nameplate/i.test(n)) proxyNames.push(n);
        if(o.isMesh && /resident_actor_/.test(n)) {}
      }); } catch(e){}
      var roots=[];
      (m.residentActors||[]).forEach(function(a){
        if(a.key) residentRoots.push(a.key);
        residentMeshes += Number(a.meshes)||0;
        residentSkinned += Number(a.skinnedMeshes)||0;
        if((Number(a.meshes)||0) > (Number(a.skinnedMeshes)||0)) nonSkinnedResidentMeshes += (Number(a.meshes)||0)-(Number(a.skinnedMeshes)||0);
      });
      try { c.scene.traverse(function(o){
        if(/^resident_actor_/.test(String(o.name||''))){
          var sk=0, ms=0, sp=0;
          o.traverse(function(ch){ if(ch.isSkinnedMesh) sk++; if(ch.isMesh) ms++; if(ch.isSprite) sp++; });
          roots.push({name:o.name, visible:!!o.visible, skinned:sk, meshes:ms, sprites:sp});
          if(sp) labelSprites.push(o.name);
        }
      }); } catch(e){}
      var prim=c.getPoseMetrics ? c.getPoseMetrics() : null;
      var comp=c.getCompanionMetrics ? c.getCompanionMetrics() : null;
      return {mode:d.livingMode, session:d.sessionState, avatar:c.loadedAvatar, outfit:c.loadedOutfit,
        primary:{avatar:c.loadedAvatar,room:m.primaryRoom,pos:m.primaryPos,visible:!!(c.root&&c.root.visible)},
        companion: comp&&comp.root ? {avatar:comp.avatar,room:m.companionRoom,pos:m.companionPos,visible:!!(comp.visible),loaded:!!(comp.root)} : null,
        residentActors:m.residentActors||[], residentCap:m.residentActorsCap,
        actorKeys:Object.keys((w.state)||{}), sprites:sprites, proxyNames:proxyNames, labelSprites:labelSprites,
        sceneRoots:roots, nonSkinnedResidentMeshes:nonSkinnedResidentMeshes,
        fps:Number(c.fps)||0, calls:Number(m.calls)||null, triangles:Number(m.triangles)||null,
        playerErrors:0, pairId:String((c.duo && c.duo.pairId) || (c.compAction && c.compAction.pairId) || '')};
    }""")


def wait_actors(page, expect_total, expect_extras, timeout_s=35):
    end = time.time() + timeout_s
    last = None
    while time.time() < end:
        page.wait_for_timeout(300)
        last = metrics(page)
        ras = last.get("residentActors") or []
        loaded = [a for a in ras if a.get("loaded") and a.get("isAvatar")]
        vis = [a for a in loaded if a.get("visible")]
        comp_ok = last.get("companion") is None or (last.get("companion") or {}).get("loaded")
        if comp_ok and len(loaded) >= expect_extras and len(vis) >= expect_extras and all(a.get("visible") for a in loaded[:expect_extras]):
            return last
    return last or {}


def overlap_report(m):
    actors = []
    p = m.get("primary") or {}
    if p.get("pos") and p.get("visible"): actors.append({"key": "primary", "avatar": p.get("avatar"), "room": p.get("room"), "pos": p.get("pos"), "extra": False})
    c = m.get("companion")
    if c and c.get("pos") and c.get("visible"): actors.append({"key": "companion", "avatar": c.get("avatar"), "room": c.get("room"), "pos": c.get("pos"), "extra": False})
    for a in m.get("residentActors") or []:
        if a.get("loaded") and a.get("visible") and a.get("pos"):
            actors.append({"key": a.get("key"), "avatar": a.get("avatar"), "room": a.get("room"), "pos": a.get("pos"), "extra": True})
    bad = []
    min_extra = None
    min_all = None
    pair_id = str(m.get("pairId") or "")
    for i in range(len(actors)):
        for j in range(i + 1, len(actors)):
            a, b = actors[i], actors[j]
            is_pair = (not a["extra"] and not b["extra"] and bool(pair_id))
            if not (a["extra"] or b["extra"]):
                # Primary/companion in an explicitly synchronized pair may use
                # their choreographed contact offsets; independent actors never.
                if is_pair or not pair_id:
                    pass
                else:
                    continue
            if a.get("room") and b.get("room") and a["room"] != b["room"]:
                continue
            az = a["pos"][2] if len(a["pos"]) >= 3 else a["pos"][1]
            bz = b["pos"][2] if len(b["pos"]) >= 3 else b["pos"][1]
            dx = float(a["pos"][0]) - float(b["pos"][0]); dz = float(az) - float(bz)
            d = (dx * dx + dz * dz) ** 0.5
            if a["extra"] or b["extra"]:
                if min_extra is None or d < min_extra: min_extra = d
            if not is_pair:
                if min_all is None or d < min_all: min_all = d
                if d < 0.92:
                    bad.append({"a": a["key"], "b": b["key"], "room": a.get("room"), "dist": round(d, 3)})
    return {"actors": actors, "min_extra_dist": round(min_extra, 3) if min_extra is not None else None,
            "min_independent_dist": round(min_all, 3) if min_all is not None else None, "overlaps": bad}


def assert_clean(m, expect_visible_extras, expect_total_actors, errors, report, name):
    issues = []
    ras = [a for a in (m.get("residentActors") or [])]
    visible = [a for a in ras if a.get("visible")]
    loaded = [a for a in ras if a.get("loaded")]
    if len(visible) < expect_visible_extras:
        issues.append(f"visible real extra residents {len(visible)} < {expect_visible_extras}")
    for a in visible:
        if not a.get("isAvatar") or (a.get("skinnedMeshes") or 0) < 1:
            issues.append(f"{a.get('key')} is not a skinned GLB avatar")
    if m.get("proxyNames"):
        issues.append(f"primitive/proxy object names: {m['proxyNames']}")
    if m.get("labelSprites"):
        issues.append(f"label sprites under residents: {m['labelSprites']}")
    if m.get("nonSkinnedResidentMeshes"):
        issues.append(f"non-skinned resident meshes: {m.get('nonSkinnedResidentMeshes')}")
    if errors:
        issues.append(f"page errors: {errors[:3]}")
    # duplicates / unique roots
    keys = [r.get("name") for r in (m.get("sceneRoots") or [])]
    if len(keys) != len(set(keys)):
        issues.append(f"duplicate resident scene roots: {keys}")
    avs = []
    if (m.get("primary") or {}).get("avatar"): avs.append(m["primary"]["avatar"])
    if (m.get("companion") or {}).get("avatar"): avs.append(m["companion"]["avatar"])
    for a in visible: avs.append(a.get("avatar"))
    if len(avs) != len(set(avs)):
        issues.append(f"duplicate visible avatar identities: {avs}")
    ov = overlap_report(m)
    if ov["overlaps"]:
        issues.append(f"visible actor overlaps: {ov['overlaps']}")
    actor_keys = m.get("actorKeys") or []
    if expect_total_actors and len(actor_keys) < expect_total_actors:
        issues.append(f"persistent world actors {len(actor_keys)} < {expect_total_actors}")
    rec = {"scenario": name, "ok": not issues, "issues": issues, "metrics": {
        "mode": m.get("mode"), "avatar": m.get("avatar"), "outfit": m.get("outfit"),
        "residentCap": m.get("residentCap"), "actorKeys": m.get("actorKeys"),
        "residentActors": m.get("residentActors"), "sceneRoots": m.get("sceneRoots"),
        "overlap": {k: v for k, v in ov.items() if k != "actors"},
        "fps": m.get("fps"), "calls": m.get("calls"), "triangles": m.get("triangles"),
        "sprites_total": m.get("sprites")}}
    report["scenarios"].append(rec)
    print(name, "OK" if not issues else "FAIL", issues, flush=True)
    return not issues


def new_page(browser, base, scenario, mobile=False, mobile_ua=None):
    kw = {"viewport": {"width": 1280, "height": 850}, "service_workers": "block", "ignore_https_errors": True}
    if mobile:
        kw = {"viewport": {"width": 390, "height": 844}, "service_workers": "block", "ignore_https_errors": True, "is_mobile": True, "has_touch": True, "device_scale_factor": 2}
        if mobile_ua: kw["user_agent"] = mobile_ua
    ctx = browser.new_context(**kw)
    errs = []
    page = ctx.new_page()
    page.on("pageerror", lambda e: errs.append(str(e)[:220]))
    console_errs = []
    page.on("console", lambda msg: console_errs.append(msg.text[:180]) if msg.type == "error" else None)
    page.goto(base + "/?v81_res=" + scenario, wait_until="domcontentloaded")
    page.wait_for_timeout(3200)
    if page.locator("#unlockBtn").is_visible():
        page.locator("#unlockBtn").click()
    wait_ready(page)
    return ctx, page, errs, console_errs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:19457")
    ap.add_argument("--out", default="docs/v81_visual_acceptance.json")
    ap.add_argument("--shots", default="docs/v81_visual")
    ap.add_argument("--restore-living", action="store_true")
    args = ap.parse_args()
    base = args.base.rstrip("/")
    shots = ROOT / args.shots; shots.mkdir(parents=True, exist_ok=True)
    report = {"version": "v81", "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
              "method": "Isolated server; real Edge/WebGL screenshots + scene-graph assertions; full avatar GLBs, no primitive geometry.",
              "limits": ["Headless Edge/WebGL on Mac; low-power via iPhone user-agent/mobile viewport.", "Screenshots are real browser pixels."],
              "scenarios": [], "screenshots": []}
    original_living = None
    try:
        with urllib.request.urlopen(base + "/api/client/living", timeout=15, context=ssl._create_unverified_context()) as rr:
            oc = (json.loads(rr.read().decode()) or {}).get("config") or {}
            original_living = {k: oc.get(k) for k in ("mode", "companion", "companions", "social_life", "social_activity")}
            report["original_living_config"] = original_living
    except Exception as exc:
        report["original_living_error"] = str(exc)[:160]
    all_ok = True
    with sync_playwright() as pw:
        exe = EDGE if Path(EDGE).is_file() else None
        browser = pw.chromium.launch(executable_path=exe, headless=True,
                                     args=["--use-angle=metal", "--ignore-certificate-errors", "--autoplay-policy=no-user-gesture-required"])
        def shot(page, name, full=False):
            p = shots / (name + ".png")
            page.screenshot(path=str(p), full_page=full)
            report["screenshots"].append({"scenario": name, "file": str(p.relative_to(ROOT))})
            return p
        def wait_travel(page, room, extra_s=9.0):
            ok = False
            for _ in range(80):
                page.wait_for_timeout(250)
                st = page.evaluate("()=>{const w=window.__mateoDebugWorld(); return {walk:!!(w.metrics&&w.metrics.walking),room:w.state.primary.room,status:w.state.primary.status};}")
                if not st["walk"] and st["room"] == room and st["status"] == "activity":
                    ok = True; break
            page.wait_for_timeout(700)
            return ok

        # 1 active: primary only
        post_living(base, {"companions": [], "companion": "", "mode": "living", "social_life": False})
        ctx, page, errs, cerr = new_page(browser, base, "one_active")
        m = wait_actors(page, 1, 0, 8)
        time.sleep(1.2); m = metrics(page)
        shot(page, "01_one_active_primary")
        all_ok &= assert_clean(m, 0, 1, errs, report, "01_one_active")
        ctx.close()

        # 2 active: primary + companion (full GLB)
        post_living(base, {"companions": ["colten_derozen"], "companion": "colten_derozen", "mode": "living", "social_life": False})
        ctx, page, errs, cerr = new_page(browser, base, "two_active")
        wait_actors(page, 2, 0, 12); time.sleep(1.3); m = metrics(page)
        shot(page, "02_two_active_primary_companion")
        all_ok &= assert_clean(m, 0, 2, errs, report, "02_two_active")
        ctx.close()

        # 3 active: primary + companion + 1 extra full avatar
        post_living(base, {"companions": ["colten_derozen", "mark_phillips"], "companion": "colten_derozen", "mode": "living", "social_life": False})
        ctx, page, errs, cerr = new_page(browser, base, "three_active")
        m = wait_actors(page, 3, 1, 30); time.sleep(1.4); m = metrics(page)
        shot(page, "03_three_active_primary_companion_one_resident")
        all_ok &= assert_clean(m, 1, 3, errs, report, "03_three_active")
        ex_rooms = [a.get("room") for a in (m.get("residentActors") or []) if a.get("visible") and a.get("room")]
        if ex_rooms and (m.get("primary") or {}).get("room") != ex_rooms[0]:
            page.evaluate("(r)=>{try{return window.__mateoDebugWorldTravel('primary', r);}catch(e){return {ok:false};}}", ex_rooms[0])
            wait_travel(page, ex_rooms[0]); time.sleep(1.0); m = metrics(page)
        shot(page, "03b_three_active_primary_with_extra_real_avatar")
        all_ok &= assert_clean(m, 1, 3, errs, report, "03b_three_active_same_room")
        ctx.close()

        # 4 active: primary + companion + 2 extra real avatars
        post_living(base, {"companions": ["colten_derozen", "mark_phillips", "matthias_schweighoefer"], "companion": "colten_derozen", "mode": "living", "social_life": False})
        ctx, page, errs, cerr = new_page(browser, base, "four_active")
        m = wait_actors(page, 4, 2, 40); time.sleep(1.5); m = metrics(page)
        shot(page, "04_four_active_default")
        all_ok &= assert_clean(m, 2, 4, errs, report, "04_four_active")
        m_ov = m
        # Same room / room changes with residents already present / realistic avatars
        ras = [a for a in (m_ov.get("residentActors") or []) if a.get("visible")]
        rooms = []
        for a in ras:
            if a.get("room") and a["room"] not in rooms: rooms.append(a["room"])
        for ri, room in enumerate(rooms):
            page.evaluate("(r)=>{try{return window.__mateoDebugWorldTravel('primary', r);}catch(e){return {ok:false};}}", room)
            ok = wait_travel(page, room)
            time.sleep(1.1); m2 = metrics(page)
            shot(page, f"04b_four_active_primary_in_{room}")
            all_ok &= assert_clean(m2, 2, 4, errs, report, f"04b_room_change_{room}")
            rec = [r for r in report["scenarios"] if r["scenario"] == f"04b_room_change_{room}"][-1]
            rec["travel_ok"] = ok
        # observed avatar switch via real world-panel button
        selected = page.evaluate("""()=>{const b=document.querySelector('[data-world-actor="resident_mark_phillips"]'); if(!b) return false; b.click(); return true;}""")
        time.sleep(0.7)
        btn_sel = page.evaluate("""()=>{const b=document.querySelector('[data-world-actor="resident_mark_phillips"]'); return !!(b && b.classList.contains('is-primary') && b.getAttribute('aria-pressed')==='true');}""")
        m3 = metrics(page)
        shot(page, "04c_observe_resident_switch")
        all_ok &= assert_clean(m3, 2, 4, errs, report, "04c_observe_switch")
        report["scenarios"][-1]["observed_button_selected"] = bool(selected and btn_sel)
        if not (selected and btn_sel): all_ok = False
        # camera modes with multiple full avatars
        for mode in ("follow_primary", "overview", "fixed_room", "follow_companion"):
            try:
                page.locator("#quickCamera").select_option(mode); page.wait_for_timeout(1300)
            except Exception:
                pass
            mc = metrics(page)
            shot(page, "04d_camera_" + mode)
            all_ok &= assert_clean(mc, 2, 4, errs, report, "04d_camera_" + mode)
        # restart / restore Living Mode (same persisted config + apartment state)
        page.reload(wait_until="domcontentloaded"); page.wait_for_timeout(3000)
        if page.locator("#unlockBtn").is_visible(): page.locator("#unlockBtn").click()
        wait_ready(page)
        m4 = wait_actors(page, 4, 2, 40); time.sleep(1.5); m4 = metrics(page)
        shot(page, "05_restart_restore_living_multiresident")
        all_ok &= assert_clean(m4, 2, 4, errs, report, "05_restart_restore")
        ctx.close()

        # 5 active / configured 3 extras: desktop caps visible full extras at 2; no primitive fallback
        post_living(base, {"companions": ["colten_derozen", "mark_phillips", "matthias_schweighoefer", "anton_drieger"], "companion": "colten_derozen", "mode": "living", "social_life": False})
        ctx, page, errs, cerr = new_page(browser, base, "five_configured_cap")
        wait_actors(page, 4, 2, 40); time.sleep(1.2); m = metrics(page)
        shot(page, "06_desktop_cap_two_extra_real_avatars")
        all_ok &= assert_clean(m, 2, 4, errs, report, "06_desktop_cap")
        ctx.close()

        # manual mode with persisted real residents
        post_living(base, {"companions": ["colten_derozen", "mark_phillips", "matthias_schweighoefer"], "companion": "colten_derozen", "mode": "manual", "social_life": False})
        ctx, page, errs, cerr = new_page(browser, base, "manual_mode")
        wait_actors(page, 4, 2, 20); time.sleep(1.2); m = metrics(page)
        shot(page, "07_manual_mode_persisted_residents")
        # in manual mode resident actors may not receive a new plan; require no primitives/full models of whatever is shown
        vis_extra = len([a for a in (m.get("residentActors") or []) if a.get("visible")])
        ok_manual = True
        if m.get("proxyNames") or m.get("labelSprites") or errs: ok_manual = False
        for a in (m.get("residentActors") or []):
            if a.get("visible") and not a.get("isAvatar"): ok_manual = False
        report["scenarios"].append({"scenario": "07_manual_mode", "ok": ok_manual, "issues": [] if ok_manual else ["manual mode visual/proxy issue"], "metrics": {
            "mode": m.get("mode"), "actorKeys": m.get("actorKeys"), "residentActors": m.get("residentActors"), "sceneRoots": m.get("sceneRoots"),
            "visible_extra_residents": vis_extra, "overlap": overlap_report(m)["overlaps"]}})
        print("07_manual_mode", "OK" if ok_manual else "FAIL", "visible_extra", vis_extra, flush=True)
        all_ok &= ok_manual
        ctx.close()

        # low-power / mobile: iPhone UA => cap 1 extra full avatar; never primitive
        post_living(base, {"companions": ["colten_derozen", "mark_phillips", "matthias_schweighoefer"], "companion": "colten_derozen", "mode": "living", "social_life": False})
        ctx, page, errs, cerr = new_page(browser, base, "low_power", mobile=True, mobile_ua="Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")
        wait_actors(page, 3, 1, 35)
        for _ in range(40):
            page.wait_for_timeout(250)
            st = page.evaluate("""()=>{const c=window.__mateoDebugClient(); const m=c.getApartmentMetrics(); const a=(m.residentActors||[]).find(x=>x.visible&&x.loaded); return {moving:a&&a.moving, room:a&&a.room, actual:a&&a.pos?c._aptRoomAtWorld(a.pos[0],a.pos[1]):null};}""")
            if st.get("room") and st.get("actual") == st.get("room"): break
        time.sleep(1.2); m = metrics(page)
        ex_rooms = [a.get("room") for a in (m.get("residentActors") or []) if a.get("visible") and a.get("room")]
        if ex_rooms and (m.get("primary") or {}).get("room") != ex_rooms[0]:
            page.evaluate("(r)=>{try{return window.__mateoDebugWorldTravel('primary', r);}catch(e){return {ok:false};}}", ex_rooms[0])
            wait_travel(page, ex_rooms[0]); time.sleep(1.0); m = metrics(page)
        shot(page, "08_low_power_mobile_one_extra_real_avatar")
        all_ok &= assert_clean(m, 1, 3, errs, report, "08_low_power_mobile")
        report["scenarios"][-1]["metrics"]["mobile_cap"] = m.get("residentCap")
        report["scenarios"][-1]["metrics"]["mobile_visible_extra"] = len([a for a in (m.get("residentActors") or []) if a.get("visible")])
        ctx.close()
        browser.close()
    report["ok"] = bool(all_ok)
    if args.restore_living and original_living:
        try:
            comps = [x for x in (original_living.get("companions") or []) if x]
            if not comps and original_living.get("companion"):
                comps = [original_living["companion"]]
            payload = {"mode": original_living.get("mode") or "manual", "companions": comps}
            if original_living.get("social_life") is not None: payload["social_life"] = bool(original_living["social_life"])
            if original_living.get("social_activity"): payload["social_activity"] = original_living["social_activity"]
            post_living(base, payload)
            report["restored_living_payload"] = payload
        except Exception as exc:
            report["restore_error"] = str(exc)[:180]
    out = ROOT / args.out; out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("FINAL", report["ok"], "screenshots", len(report["screenshots"]), "scenarios", len(report["scenarios"]))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

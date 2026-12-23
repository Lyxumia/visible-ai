#!/usr/bin/env python3
"""Systematic contact/penetration audit for all sitting/lying activities (v80).

Runs against a local isolated Visible AI server in headless Chromium/Edge.  For
every requested avatar × outfit it loads the real GLB and scans every relevant
clip at six animation phases in the real WebGL scene:

* sofa/bedroom: furniturePenetration boxes (seat, back, arms, base, bed, floor)
* kitchen/study/sauna: body-vs-furniture boxes + seat contact vs actual pad/chair
* bathroom: tub shell/wall, floor and rim contact

Output is a JSON report; no production state is touched (use a temp VISIBLE_DATA).
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
EDGE = "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"
FRACS = [0.05, 0.2, 0.4, 0.6, 0.8, 0.95]
SCENES = ["sofa", "bedroom", "kitchen", "study", "sauna", "bathroom"]


def clips_for(activities: list[dict]) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for scene in SCENES:
        rows = []
        for a in activities:
            if a.get("private") or (a.get("scene") or "studio") != scene:
                continue
            posture = ((a.get("motion") or {}).get("posture") or "").lower()
            if scene in ("kitchen", "study", "bathroom") and posture not in ("sitzend", "liegend"):
                continue
            clip = a.get("clip") or a["id"]
            if clip and clip not in rows:
                rows.append(clip)
        out[scene] = rows
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:19448")
    ap.add_argument("--out", default="docs/v80_contact_audit.json")
    ap.add_argument("--avatars", default="mateo_busch,jannik_schumann,mark_phillips,colten_derozen,anton_drieger,ian_francis,johnny_schwarz,matthias_schweighoefer")
    ap.add_argument("--outfits", default="alltag,basis,nude,sport")
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()
    avatars = [x.strip() for x in args.avatars.split(",") if x.strip()]
    outfits = [x.strip() for x in args.outfits.split(",") if x.strip()]
    activities = json.loads((ROOT / "web/static/avatar3d/activities.json").read_text(encoding="utf-8"))["activities"]
    scene_clips = clips_for(activities)
    report = {
        "version": "v80",
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "method": "Headless Edge/WebGL; real GLBs; 6 phases; furniturePenetration + scene box collision + seat contact + tub shell",
        "thresholds": {"furniture_mm": 12, "scene_collision_mm": 8, "seat_gap_mm": 30, "bath_wall_hits": 0, "floor_mm": 10},
        "scene_clips": {k: len(v) for k, v in scene_clips.items()},
        "variants": {},
    }
    out_path = ROOT / args.out
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        exe = EDGE if Path(EDGE).is_file() else None
        browser = pw.chromium.launch(executable_path=exe, headless=True,
                                     args=["--use-angle=metal", "--ignore-certificate-errors"])
        ctx = browser.new_context(viewport={"width": 1280, "height": 850}, service_workers="block")
        page = ctx.new_page()
        errs = []
        page.on("pageerror", lambda e: errs.append(str(e)[:240]))
        page.goto(args.base + "/?v80_contact_audit=1", wait_until="domcontentloaded")
        page.wait_for_timeout(3500)
        if page.locator("#unlockBtn").is_visible():
            page.locator("#unlockBtn").click()
        # Enable private mode once so nude/basis models are served by the isolated test server.
        page.evaluate("()=>{const b=document.getElementById('quickPrivate'); if(b) b.click();}")
        page.wait_for_timeout(600)
        for _ in range(120):
            page.wait_for_timeout(250)
            if page.evaluate("(()=>{const c=window.__mateoDebugClient&&window.__mateoDebugClient();return !!(c&&c.loadedAvatar&&!c._loadingNow&&c._packsLoaded&&Object.keys(c._packsLoaded).length>=4&&!c._packsPending)})()"):
                break
        variants = [(a, o) for a in avatars for o in outfits]
        if args.limit:
            variants = variants[:args.limit]
        for vi, (avatar, outfit) in enumerate(variants):
            t0 = time.time()
            priv = outfit in ("nude", "basis")
            ok = page.evaluate("""({avatar,outfit,priv})=>{
              const c=window.__mateoDebugClient(); if(!c) return false;
              c.options.getPose=function(){return {avatar:avatar,outfit:outfit,view:'full',private:!!priv,bathroom:false,room:'living',context:''};};
              c.privateOn=!!priv;
              return true;
            }""", {"avatar": avatar, "outfit": outfit, "priv": priv})
            if not ok:
                report["variants"][f"{avatar}/{outfit}"] = {"error": "client unavailable"}
                continue
            loaded = False
            for _ in range(120):
                page.wait_for_timeout(200)
                st = page.evaluate("()=>{const c=window.__mateoDebugClient();return {av:c.loadedAvatar,out:c.loadedOutfit,loading:c._loadingNow};}")
                if st.get("av") == avatar and st.get("out") == outfit and not st.get("loading"):
                    loaded = True
                    break
            if not loaded:
                report["variants"][f"{avatar}/{outfit}"] = {"error": "model load timeout", "state": st}
                continue
            vbad = []
            for scene in SCENES:
                clips = scene_clips.get(scene) or []
                if not clips:
                    continue
                rows = page.evaluate("({clips,scene,fracs})=>window.__mateoDebugFurnitureScan(clips,scene,fracs)", {"clips": clips, "scene": scene, "fracs": FRACS})
                if not isinstance(rows, list):
                    vbad.append({"scene": scene, "error": str(type(rows))})
                    continue
                for r in rows:
                    if not isinstance(r, dict):
                        continue
                    clip = r.get("clip")
                    issues = []
                    if r.get("missing"):
                        issues.append({"type": "missing"})
                        vbad.append({"scene": scene, "clip": clip, "issues": issues})
                        continue
                    dep = max((r.get("body") or {}).get("depth", 0) or 0,
                              (r.get("legs") or {}).get("depth", 0) or 0,
                              (r.get("floor") or {}).get("depth", 0) or 0)
                    if dep > 0.012:
                        worst = r.get("body") or r.get("legs") or r.get("floor")
                        issues.append({"type": "furniture_mm", "mm": round(dep * 1000, 1), "region": (worst or {}).get("region")})
                    fit = r.get("fit")
                    if fit:
                        if (fit.get("collisionMax") or 0) > 0.008:
                            issues.append({"type": "scene_collision_mm", "mm": round(fit["collisionMax"] * 1000, 1),
                                           "worst": fit.get("collisionWorst")})
                        if (fit.get("floorMaxDepth") or 0) > 0.010:
                            issues.append({"type": "floor_mm", "mm": round(fit["floorMaxDepth"] * 1000, 1)})
                        if abs(fit.get("seatGapActualAbs") or 0) > 0.030:
                            issues.append({"type": "seat_actual_gap_mm", "mm": round(fit["seatGapActualWorst"] * 1000, 1)})
                        if abs(fit.get("seatGapAbs") or 0) > 0.050 and fit.get("seatGapActualMin") is None:
                            issues.append({"type": "seat_target_gap_mm", "mm": round(fit["seatGapWorst"] * 1000, 1)})
                    bh = r.get("bath")
                    if bh:
                        if (bh.get("wallHits") or 0) > 0:
                            issues.append({"type": "tub_wall_hits", "n": bh["wallHits"], "max_mm": round((bh.get("maxWall") or 0) * 1000, 1)})
                        if (bh.get("floorDepth") or 0) > 0.015:
                            issues.append({"type": "bath_floor_mm", "mm": round(bh["floorDepth"] * 1000, 1)})
                        if bh.get("slot") == "tub" and (bh.get("farOutsideBelowRim") or 0) > 0:
                            issues.append({"type": "tub_far_outside", "n": bh["farOutsideBelowRim"]})
                    if issues:
                        vbad.append({"scene": scene, "clip": clip, "pose": r.get("pose"), "issues": issues})
            report["variants"][f"{avatar}/{outfit}"] = {
                "loaded": f"{avatar}/{outfit}", "bad_clips": len(vbad), "elapsed_s": round(time.time() - t0, 1),
                "issues": vbad,
            }
            # Persist incrementally so an interrupted run still gives evidence.
            report["variants_total"] = len(variants)
            report["variants_done"] = vi + 1
            out_path.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            print(f"[{vi+1}/{len(variants)}] {avatar}/{outfit}: {len(vbad)} bad clips ({time.time()-t0:.1f}s)", flush=True)
        report["page_errors"] = errs[:8]
        out_path.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        browser.close()
    total_bad = sum(v.get("bad_clips", 0) for v in report["variants"].values())
    print(f"Wrote {out_path} variants={len(report['variants'])} bad={total_bad}")
    return 0 if total_bad == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())

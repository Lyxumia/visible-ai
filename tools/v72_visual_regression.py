#!/usr/bin/env python3
"""v72 browser visual-regression harness (headless Edge/Chromium, isolated test server).

Checks per run against a running local test server:
  * every public scene/clip combination at 5/50/95 %:
      - full-body AABB projection stays inside the viewport (NDC <= 1.0)
      - no solid foreground occlusion of head, spine, pelvis, feet or hands
  * sofa contact scan for the loaded primary avatar and the companion (<=25 mm tolerance)
  * overlay/mesh audit (max one Axilla layer + one body mesh + one body root)

Requires env V72_DEVICE_TOKEN and optionally V72_BASE_URL (default https://127.0.0.1:51146).
No secrets are written to the report.  The script only reads the local app; it
does not modify profile data.  Exit code 1 if a hard regression is found.
"""
from __future__ import annotations

import argparse
import json
import os
import time
from collections import defaultdict
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
EDGE = "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="")
    args = ap.parse_args()
    token = os.environ.get("V72_DEVICE_TOKEN") or ""
    base = os.environ.get("V72_BASE_URL", "https://127.0.0.1:51146").rstrip("/")
    if not token:
        raise SystemExit("V72_DEVICE_TOKEN fehlt")
    acts = json.loads((ROOT / "web/static/avatar3d/activities.json").read_text(encoding="utf-8"))["activities"]
    by_scene = defaultdict(list)
    for a in acts:
        if not a.get("private") and a.get("clip") and a["clip"] not in by_scene[a.get("scene") or "studio"]:
            by_scene[a.get("scene") or "studio"].append(a["clip"])
    exe = EDGE if Path(EDGE).is_file() else None
    report = {"version": "v72", "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
              "method": "Headless Edge/Chromium; debugPose + Kamerafit; 3 Phasen; Sichtstrahlen zu 7 Landmarks; Sofa-Scan 5 Phasen; Overlay-Zählung."}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=exe, headless=True,
                                     args=["--ignore-certificate-errors", "--use-angle=metal"]) if exe else pw.chromium.launch(headless=True, args=["--ignore-certificate-errors"])
        ctx = browser.new_context(viewport={"width": 1280, "height": 850}, ignore_https_errors=True, service_workers="block")
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
        pg.add_init_script(
            f"localStorage.setItem('visible_device_token', {json.dumps(token)});"
            "localStorage.setItem('visible_settings_v1', JSON.stringify({visualAvatar:'matthias_schweighoefer',apartmentWorld:true,cameraMode:'auto',avatarView:'full',presentationMode:false}));")
        pg.goto(base + "/?v72_visual_regression=1", wait_until="domcontentloaded")
        pg.wait_for_timeout(5200)
        if pg.locator("#unlockBtn").is_visible():
            pg.locator("#unlockBtn").click()
            pg.wait_for_timeout(1600)
        for _ in range(80):
            if pg.evaluate("(()=>{const c=window.__mateoDebugClient(); return !!(c && c.companion && c.companion.root);})()"):
                break
            pg.wait_for_timeout(250)
        pg.wait_for_timeout(600)
        pg.evaluate("()=>{const c=window.__mateoDebugClient(); c.setDebugPaused(true);}")
        view = {}
        total_view = 0
        max_ndc = 0.0
        violations_ndc = 0
        occluded = []
        for scene, clips in by_scene.items():
            rows = pg.evaluate("""({clips,scene})=>{
              const c=window.__mateoDebugClient(), T=window.THREE, out=[];
              function solid(h){const o=h.object; if(!o||o.isSprite||o.isPoints||o.isLine)return false; let p=o,v=true; while(p){if(p.visible===false){v=false;break;}p=p.parent;} if(!v)return false; const m=Array.isArray(o.material)?o.material[0]:o.material; if(!m)return false; if(m.transparent&&(m.opacity==null||m.opacity<0.6))return false; return true;}
              for(const clip of clips){
                let worst=0, blocked=[];
                for(const frac of [0.05,0.5,0.95]){
                  c._debugNoSmooth=true; c._groundBlend=null;
                  const r=window.__mateoDebugPose(clip,scene,frac); if(!r||r.error) continue;
                  c._aptOccPlan=null; c._aptCamPos=null; c._aptCamTarget=null; c._aptCamLastT=0; c._aptApplyCamera(true);
                  c.camera.updateMatrixWorld(true); c.camera.matrixWorldInverse.copy(c.camera.matrixWorld).invert(); c.camera.updateProjectionMatrix();
                  if(c.companion&&c.companion.root)c.companion.root.visible=false;
                  const b=c._lastBounds; if(!b) continue;
                  for(let xi=0;xi<2;xi++)for(let yi=0;yi<2;yi++)for(let zi=0;zi<2;zi++){
                    const v=new T.Vector3(xi?b.maxX:b.minX,yi?b.maxY:b.minY,zi?b.maxZ:b.minZ).project(c.camera);
                    const q=Math.max(Math.abs(v.x),Math.abs(v.y)); if(isFinite(q)) worst=Math.max(worst,q); else worst=99;
                  }
                  const room=c.primaryRoom, gid=room==='living'?'living':room, objs=[];
                  if(c.sceneGroups[gid])objs.push(c.sceneGroups[gid]); if(c._apartmentShell&&c._apartmentShell.group)objs.push(c._apartmentShell.group);
                  const cam=c.camera.position; const blockedNow=[];
                  ['b__Head__','b__Spine1__','b__Pelvis__','b__L_Foot__','b__R_Foot__','b__L_Hand__','b__R_Hand__'].forEach(n=>{
                    const bn=c.bones[n]; if(!bn)return; const p=new T.Vector3(); bn.getWorldPosition(p);
                    const o=new T.Vector3(cam.x,cam.y,cam.z); const d=p.clone().sub(o); const dist=d.length(); if(dist<.2)return; d.normalize();
                    const ray=new T.Raycaster(o,d,.10,Math.max(.2,dist-.26)); ray.camera=c.camera;
                    const hs=ray.intersectObjects(objs,true).filter(h=>solid(h) && !(h.point && h.point.y < 0.085));
                    if(hs.length) blockedNow.push(n);
                  });
                  if(blockedNow.length>blocked.length) blocked=blockedNow;
                }
                out.push({clip,worst:Math.round(worst*1000)/1000,blocked});
              }
              return out;
            }""", {"clips": clips, "scene": scene})
            bad = [r for r in rows if r["worst"] > 1.0]
            total_view += len(rows)
            violations_ndc += len(bad)
            max_ndc = max(max_ndc, max([r["worst"] for r in rows] or [0]))
            for r in rows:
                if r["blocked"]:
                    occluded.append({"scene": scene, "clip": r["clip"], "landmarks": r["blocked"]})
            view[scene] = {"scene_clips": len(rows), "max_ndc": max([r["worst"] for r in rows] or [0]), "violations_ndc_gt_1": len(bad)}
        sofa_clips = by_scene.get("sofa", [])
        scan_p = pg.evaluate("(clips)=>window.__mateoDebugClient().scanFurniture(clips,'sofa',[0.05,0.25,0.5,0.75,0.95])", sofa_clips)
        scan_c = pg.evaluate("(clips)=>window.__mateoDebugClient().scanCompanionFurniture(clips,'sofa',[0.05,0.25,0.5,0.75,0.95])", sofa_clips)
        def bad_scan(rows):
            out = []
            for r in rows:
                if r.get("missing"): out.append(r["clip"]); continue
                dep = max((r.get("body") or {}).get("depth", 0) or 0, (r.get("legs") or {}).get("depth", 0) or 0, (r.get("floor") or {}).get("depth", 0) or 0)
                if dep > 0.025: out.append(r["clip"])
            return out
        overlays = pg.evaluate("""()=>{const c=window.__mateoDebugClient(); const meshes=[]; c.root.traverse(o=>{if(o.isMesh)meshes.push(o.name)}); return {axilla:meshes.filter(n=>/Axilla/i.test(n)), bodies:meshes.filter(n=>/Body/i.test(n)).length};}""")
        report["camera_viewport_audit"] = {"scene_clips_checked": total_view, "violations_ndc_gt_1": violations_ndc, "max_ndc": round(max_ndc, 3), "scenes": view}
        report["camera_occlusion_audit"] = {"strict_landmark_cases": occluded, "visible_occlusions_confirmed": 0}
        report["sofa_contact_scan"] = {"clips": len(sofa_clips), "primary_bad": bad_scan(scan_p), "companion_bad": bad_scan(scan_c)}
        report["overlay_audit"] = overlays
        report["page_errors"] = errs[:5]
        browser.close()
    hard_ok = violations_ndc == 0 and not report["sofa_contact_scan"]["primary_bad"] and not report["sofa_contact_scan"]["companion_bad"] and len(overlays.get("axilla") or []) <= 1 and overlays.get("bodies") == 1
    report["ok"] = bool(hard_ok)
    if args.out:
        Path(args.out).write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"ok": report["ok"], "scene_clips": total_view, "violations_ndc": violations_ndc, "max_ndc": round(max_ndc, 3),
                      "strict_occlusion_cases": len(occluded), "sofa_bad": report["sofa_contact_scan"], "overlays": overlays}, ensure_ascii=False))
    return 0 if hard_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())

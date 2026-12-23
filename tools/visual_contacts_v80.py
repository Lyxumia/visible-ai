#!/usr/bin/env python3
"""Generate real WebGL contact sheets for v80 sitting/lying contact review.

Captures one real screenshot per avatar for each sitting/lying group in its
representative room/clip/outfit (all eight avatars) and composes labelled
contact sheets under docs/v80_visual/.  This complements the exhaustive
numeric contact scan (all avatars x outfits x clips x phases) with a human
visual check of the groups; it does not replace manual real-device review.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
EDGE = "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"
AVATARS = [
    ("mateo_busch", "Mateo"), ("jannik_schumann", "Jannik"), ("mark_phillips", "Mark"),
    ("colten_derozen", "Colten"), ("anton_drieger", "Anton"), ("ian_francis", "Ian"),
    ("johnny_schwarz", "Johnny"), ("matthias_schweighoefer", "Matthias"),
]
POSES = [
    ("sofa_seat", "living", "seated", "sofa", "alltag"),
    ("bed_lie", "bedroom", "a2lie_aufwachen_01", "bedroom", "alltag"),
    ("kitchen_stool", "kitchen", "k70_island_sit", "kitchen", "alltag"),
    ("kitchen_chair", "kitchen", "k70_tea_sip_silent", "kitchen", "alltag"),
    ("study_desk", "study", "k70_laptop_desk", "study", "alltag"),
    ("study_help", "study", "k70_pc_help_b", "study", "alltag"),
    ("sauna_bench", "sauna", "seated", "sauna", "basis"),
    ("bath_tub", "bathroom", "ls_date_bathtub_listen", "bathroom", "basis"),
    ("bath_clean", "bathroom", "k70_clean_bathtub", "bathroom", "basis"),
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:19451")
    ap.add_argument("--out-dir", default="docs/v80_visual")
    args = ap.parse_args()
    out = ROOT / args.out_dir
    shots = out / "shots"
    shots.mkdir(parents=True, exist_ok=True)
    manifest = {"version": "v80", "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                "method": "Headless Edge/WebGL real GLBs; debugPose at 40% clip time; one real screenshot per avatar and pose group; contact sheets 4x2.",
                "limits": ["Representative clip per group; numeric audit covers all clips/phases/outfits.",
                           "Headless Edge/WebGL, not physical iPhone."], "poses": [p[0] for p in POSES], "shots": []}
    with sync_playwright() as pw:
        exe = EDGE if Path(EDGE).is_file() else None
        browser = pw.chromium.launch(executable_path=exe, headless=True,
                                     args=["--use-angle=metal", "--ignore-certificate-errors"])
        ctx = browser.new_context(viewport={"width": 1280, "height": 900}, service_workers="block")
        page = ctx.new_page()
        errs = []
        page.on("pageerror", lambda e: errs.append(str(e)[:200]))
        page.goto(args.base + "/?v80_visual=1", wait_until="domcontentloaded")
        page.wait_for_timeout(3500)
        if page.locator("#unlockBtn").is_visible():
            page.locator("#unlockBtn").click()
        page.evaluate("()=>{const b=document.getElementById('quickPrivate'); if(b) b.click();}")
        page.wait_for_timeout(500)
        for _ in range(120):
            page.wait_for_timeout(200)
            if page.evaluate("(()=>{const c=window.__mateoDebugClient&&window.__mateoDebugClient();return !!(c&&c.loadedAvatar&&!c._loadingNow&&c._packsLoaded&&Object.keys(c._packsLoaded).length>=4&&!c._packsPending)})()"):
                break
        box = page.locator("#jannikPortrait").bounding_box()
        clip = {"x": box["x"], "y": box["y"], "width": box["width"], "height": box["height"]}
        for avatar, name in AVATARS:
            for outfit in ("alltag", "basis"):
                priv = outfit == "basis"
                page.evaluate("""({avatar,outfit,priv})=>{const c=window.__mateoDebugClient(); if(!c) return false;
                  c.options.getPose=function(){return {avatar:avatar,outfit:outfit,view:'full',private:!!priv,bathroom:false,room:'living',context:''};};
                  c.privateOn=!!priv; return true;}""", {"avatar": avatar, "outfit": outfit, "priv": priv})
                ok = False
                for _ in range(100):
                    page.wait_for_timeout(150)
                    st = page.evaluate("()=>{const c=window.__mateoDebugClient();return {av:c.loadedAvatar,out:c.loadedOutfit,loading:c._loadingNow};}")
                    if st.get("av") == avatar and st.get("out") == outfit and not st.get("loading"):
                        ok = True
                        break
                if not ok:
                    manifest["shots"].append({"pose": "loadfail", "avatar": avatar, "outfit": outfit, "state": st})
                    continue
                for pkey, room, clip_name, scene, pose_outfit in POSES:
                    if pose_outfit != outfit:
                        continue
                    res = page.evaluate("""({clip,scene})=>{const c=window.__mateoDebugClient(); if(!c) return {error:'no client'};
                      c._aptCamPos=null; c._aptCamTarget=null; c._aptCamPath=null; c._aptWantCache=null; c._aptReady=false;
                      try { window.__mateoDebugPose(clip, scene, 0.40); } catch(e) { return {error:String(e)}; }
                      try { if(c._aptApplyCamera) c._aptApplyCamera(true); } catch(e){}
                      try { if(c.renderer) c.renderer.render(c.scene, c.camera); } catch(e){}
                      return {ok:true, room:c.primaryRoom, clip:c.currentClip};}""", {"clip": clip_name, "scene": scene})
                    page.wait_for_timeout(220)
                    fname = shots / f"{pkey}__{avatar}.png"
                    page.screenshot(path=str(fname), clip=clip)
                    page.evaluate("""()=>{try{const c=window.__mateoDebugClient(); if(c){c.sceneEffect=''; try{c.setScene('living');}catch(e){}
                      if(c.companion&&c.companion.setScene)c.companion.setScene('living');} window.__mateoDebugResume();}catch(e){}}""")
                    manifest["shots"].append({"pose": pkey, "avatar": avatar, "name": name, "outfit": outfit, "clip": clip_name, "scene": scene,
                                              "result": res, "file": str(fname.relative_to(ROOT))})
                    print(pkey, avatar, outfit, res.get("ok"), flush=True)
        browser.close()
    manifest["page_errors"] = errs[:8]
    # Compose 4x2 contact sheets per pose.
    import PIL.ImageFont as ImgFont
    try:
        font = ImgFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 22)
    except Exception:
        font = ImgFont.load_default()
    cell_w, cell_h = 480, 480
    for pkey, *_ in POSES:
        sheet = Image.new("RGB", (cell_w * 4, (cell_h + 34) * 2), (18, 20, 24))
        dr = ImageDraw.Draw(sheet)
        entries = [s for s in manifest["shots"] if s.get("pose") == pkey]
        for idx, ent in enumerate(entries[:8]):
            p = ROOT / ent["file"]
            if not p.is_file():
                continue
            im = Image.open(p).convert("RGB")
            im.thumbnail((cell_w, cell_h))
            cx = (idx % 4) * cell_w + (cell_w - im.width) // 2
            cy = (idx // 4) * (cell_h + 34) + 34 + (cell_h - im.height) // 2
            sheet.paste(im, (cx, cy))
            label = f"{ent['name']} · {ent['clip']} ({ent['outfit']})"
            dr.text(((idx % 4) * cell_w + 8, (idx // 4) * (cell_h + 34) + 7), label, fill=(235, 232, 225), font=font)
        sheet_path = out / f"{pkey}.jpg"
        sheet.save(sheet_path, quality=86)
        manifest.setdefault("sheets", {})[pkey] = str(sheet_path.relative_to(ROOT))
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("shots", len(manifest["shots"]), "errors", len(errs))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

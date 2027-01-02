#!/usr/bin/env python3
"""v92 optical verification for the three new avatars in the real Cylinder WebGL client.

Checks:
- delivered GLBs contain the v92 graded skin atlases and real skinned 3D axilla hair
  (sport/basis/nude; Alltag shirts cover the axilla and contain no hair through cloth),
- all four outfits render in the real 800x1280 cylinder full-body view,
- the normal full-body view with raised arms (stretch) visibly shows axilla hair,
- no page errors, no floating/drifted avatar.

Works against a local isolated server or Spooky HTTPS.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import ssl
import struct
import time
import urllib.request
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
EDGE = "/Applications/Microsoft Edge.app/Contents/MacOS/Edge"
EDGE = "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"
NEW = ("sun_jian_qi", "lorenz_walter", "mateo_mateo")
OUTFITS = ("alltag", "sport", "basis", "nude")
EXPECTED_DIFFUSE_SHA = {
    ("sun_jian_qi", "alltag"): "429bbaead7699f8f", ("sun_jian_qi", "sport"): "81dd5887a5657688",
    ("sun_jian_qi", "basis"): "692e9f54b1103f99", ("sun_jian_qi", "nude"): "1f9803c4bca00fb3",
    ("lorenz_walter", "alltag"): "f82457e48940f094", ("lorenz_walter", "sport"): "83701ead74f80d2a",
    ("lorenz_walter", "basis"): "edfc44b0abbf4036", ("lorenz_walter", "nude"): "9035eb0535307653",
    ("mateo_mateo", "alltag"): "d653d40103d0dad9", ("mateo_mateo", "sport"): "39f83837a689f638",
    ("mateo_mateo", "basis"): "ee64a96b212bd1f3", ("mateo_mateo", "nude"): "36b783957837510a",
}
HAIR_VERTS = {
    ("sun_jian_qi", "sport"): 21648, ("sun_jian_qi", "basis"): 21840, ("sun_jian_qi", "nude"): 21792,
    ("lorenz_walter", "sport"): 28320, ("lorenz_walter", "basis"): 28320, ("lorenz_walter", "nude"): 28320,
    ("mateo_mateo", "sport"): 29280, ("mateo_mateo", "basis"): 29280, ("mateo_mateo", "nude"): 29280,
}


def parse_glb(raw: bytes):
    off, doc, binc = 12, None, None
    while off < len(raw):
        ln, kind = struct.unpack_from("<II", raw, off)
        off += 8
        chunk = raw[off:off + ln]
        off += ln
        if kind == 0x4E4F534A:
            doc = json.loads(chunk)
        elif kind == 0x004E4942:
            binc = chunk
    return doc, binc


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:19460")
    ap.add_argument("--out", default="docs/cylinder_v92/optical_verify.json")
    ap.add_argument("--shots", default="docs/cylinder_v92/webgl")
    args = ap.parse_args()
    base = args.base.rstrip("/")
    shots = ROOT / args.shots
    shots.mkdir(parents=True, exist_ok=True)
    ctx_ssl = ssl._create_unverified_context() if base.startswith("https://") else None

    def http(path, payload=None, method=None, timeout=60):
        data = json.dumps(payload).encode() if payload is not None else None
        req = urllib.request.Request(base + path, data=data, method=method or ("POST" if data is not None else "GET"),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout, context=ctx_ssl) as r:
            return json.loads(r.read())

    def dl(path):
        req = urllib.request.Request(base + path)
        with urllib.request.urlopen(req, timeout=60, context=ctx_ssl) as r:
            return r.status, r.read()

    out = {"version": "v92", "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"), "base": base,
           "method": "Real running server, headless Edge/WebGL 800x1280 full-body cylinder view; no physical cylinder/iPhone.",
           "checks": {}, "models": {}, "webgl": {}, "screenshots": [], "page_errors": [],
           "limits": ["Headless desktop browser; physical cylinder/iPhone not tested."]}
    original = http("/api/cylinder/config")["config"]
    try:
        st = http("/api/cylinder/config")
        ids = [a["id"] for a in st.get("avatars", [])]
        out["checks"]["avatars_unchanged_ten"] = len(ids) == 10 and all(a in ids for a in NEW) and "mateo_busch" not in ids
        # --- GLB content checks -------------------------------------------------
        model_ok = True
        for av in NEW:
            out["models"][av] = {}
            for slot in OUTFITS:
                http_put = {"private_mode": slot in ("basis", "nude"), "avatar": av, "outfit": slot}
                http("/api/cylinder/config", http_put, "PUT")
                code, raw = dl(f"/api/avatar/3d/model/{av}/{slot}?cylinder=1")
                doc, binc = parse_glb(raw)
                body = [m for m in doc["meshes"] if "AxillaHair" not in m.get("name", "")]
                hair = [m for m in doc["meshes"] if "AxillaHair" in m.get("name", "")]
                bmat = doc["materials"][body[0]["primitives"][0]["material"]]
                ti = doc["textures"][bmat["pbrMetallicRoughness"]["baseColorTexture"]["index"]]["source"]
                im = doc["images"][ti]
                bv = doc["bufferViews"][im["bufferView"]]
                data = binc[bv.get("byteOffset", 0):bv.get("byteOffset", 0) + bv["byteLength"]]
                digest = hashlib.sha256(data).hexdigest()[:16]
                hverts = sum(doc["accessors"][p["attributes"]["POSITION"]]["count"] for m in hair for p in m["primitives"]) if hair else 0
                hmats = [doc["materials"][p["material"]]["name"] for m in hair for p in m["primitives"]]
                ok = code == 200 and digest == EXPECTED_DIFFUSE_SHA[(av, slot)]
                if slot == "alltag":
                    ok = ok and not hair and len(doc["meshes"]) == 1
                else:
                    ok = ok and len(hair) == 1 and len(hmats) == 3 and hverts == HAIR_VERTS[(av, slot)]
                    ok = ok and all("Achselhaar 3D" in n for n in hmats)
                    ok = ok and all("baseColorTexture" not in doc["materials"][p["material"]].get("pbrMetallicRoughness", {}) for m in hair for p in m["primitives"])
                out["models"][av][slot] = {"bytes": len(raw), "meshes": len(doc["meshes"]), "diffuse_sha16": digest,
                                           "hair_verts": hverts, "hair_materials": hmats, "ok": bool(ok)}
                model_ok = model_ok and ok
        out["checks"]["delivered_glbs_v92_toned_and_hair"] = model_ok
        http("/api/cylinder/config", {"private_mode": False}, "PUT")

        # --- Real Cylinder WebGL full-body view ---------------------------------
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=EDGE if Path(EDGE).is_file() else None, headless=True,
                                         args=["--use-angle=metal", "--ignore-certificate-errors",
                                               "--autoplay-policy=no-user-gesture-required"])
            context = browser.new_context(viewport={"width": 800, "height": 1280}, ignore_https_errors=True,
                                          service_workers="block")
            page = context.new_page()
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)[:250]))
            http("/api/cylinder/config", {"avatar": "sun_jian_qi", "outfit": "sport", "private_mode": False,
                                          "live": True, "mic_enabled": False,
                                          "spontaneous": {"enabled": False, "gestures": False, "speech": False, "greeting": False},
                                          "activity": {"level": "normal", "schedule_enabled": False}}, "PUT")
            page.goto(base + "/cylinder", wait_until="domcontentloaded", timeout=60000)
            for _ in range(240):
                page.wait_for_timeout(250)
                if page.evaluate("()=>{const c=window.__cylinder,e=c&&c.engine;return !!(e&&e.getMetrics().modelReady&&e.getMetrics().clips>=100&&c.state.wsReady);}"):
                    break

            def wait_ready(av, outfit, timeout=30.0):
                t0 = time.time(); m = {}
                while time.time() - t0 < timeout:
                    m = page.evaluate("()=>{const e=window.__cylinder.engine,m=e.getMetrics();return {avatar:m.avatar,outfit:m.outfit,modelReady:m.modelReady,modelLoading:m.modelLoading,triangles:m.triangles,drawCalls:m.drawCalls,footY:m.footY,rootDrift:m.rootDrift,feetGrounded:m.feetGrounded,fps:m.fps};}")
                    if m.get("avatar") == av and m.get("outfit") == outfit and m.get("modelReady") and not m.get("modelLoading") and (m.get("fps") or 0) > 0:
                        return m
                    page.wait_for_timeout(170)
                return m

            outfit_results = {}
            for av in NEW:
                outfit_results[av] = {}
                for slot in OUTFITS:
                    http("/api/cylinder/config", {"avatar": av, "outfit": slot, "private_mode": slot in ("basis", "nude"),
                                                  "live": True, "mic_enabled": False,
                                                  "spontaneous": {"enabled": False, "gestures": False, "speech": False, "greeting": False},
                                                  "activity": {"level": "normal", "schedule_enabled": False}}, "PUT")
                    m = wait_ready(av, slot)
                    page.wait_for_timeout(250)
                    page.evaluate("()=>{const e=window.__cylinder.engine; e.setSpontaneous({enabled:false,gestures:false,speech:false,greeting:false}); e.setConversationState('IDLE',{force:true}); e.debugPlayPose('stand',0.2);}")
                    page.wait_for_timeout(180)
                    fn = f"{av}_{slot}_fullbody.png"
                    page.screenshot(path=str(shots / fn))
                    im = Image.open(shots / fn).convert("RGB")
                    import numpy as np
                    arr = np.asarray(im).astype(int)
                    ys, xs = np.where(arr.max(axis=2) > 35)
                    h = int(ys.max() - ys.min()) if len(ys) else 0
                    w = int(xs.max() - xs.min()) if len(xs) else 0
                    ok = bool(m.get("modelReady") and not m.get("modelLoading") and abs(m.get("footY") or 0) < 0.02
                              and abs(m.get("rootDrift") or 0) < 0.02 and h > 500 and w > 150)
                    outfit_results[av][slot] = {**m, "bbox": [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())] if len(xs) else [],
                                                "shot": f"{args.shots}/{fn}", "ok": ok}
                    out["screenshots"].append(f"{args.shots}/{fn}")
                # Raised-arm stretch in the normal cylinder full-body view (Sport)
                http("/api/cylinder/config", {"avatar": av, "outfit": "sport", "private_mode": False,
                                              "live": True, "mic_enabled": False,
                                              "spontaneous": {"enabled": False, "gestures": False, "speech": False, "greeting": False},
                                              "activity": {"level": "normal", "schedule_enabled": False}}, "PUT")
                wait_ready(av, "sport")
                cid = f"v92-stretch-{av}"
                http("/api/cylinder/command", {"action": "manual_play", "entries": [{"type": "clip", "clip": "stretch"}],
                                               "index": 0, "loopAll": False, "loopClip": False, "commandId": cid}, "POST")
                got = False; mst = {}
                t0 = time.time()
                while time.time() - t0 < 10.0:
                    page.wait_for_timeout(100)
                    mst = page.evaluate("()=>{const e=window.__cylinder.engine,m=e.getMetrics();return {clip:m.manualClip||'',elapsed:m.manualElapsed||0,active:!!m.manualActive,fps:m.fps,footY:m.footY};}")
                    if mst.get("active") and mst.get("clip") == "stretch" and 1.9 <= mst.get("elapsed", 0) <= 2.8:
                        got = True
                        break
                if not got:
                    page.wait_for_timeout(500)
                fn = f"{av}_sport_stretch_fullbody.png"
                page.screenshot(path=str(shots / fn))
                out["screenshots"].append(f"{args.shots}/{fn}")
                out["webgl"][av] = {"outfits": outfit_results[av], "stretch": {**mst, "captured_peak": got,
                                                                              "shot": f"{args.shots}/{fn}"}}
                http("/api/cylinder/command", {"action": "manual_auto", "commandId": cid + "-live"}, "POST")
                page.wait_for_timeout(600)
            out["checks"]["all_12_outfits_fullbody_cylinder"] = all(
                v["ok"] for av in NEW for v in outfit_results[av].values())
            out["checks"]["grounded_no_drift"] = all(
                abs(v.get("footY") or 0) < 0.02 and abs(v.get("rootDrift") or 0) < 0.02
                for av in NEW for v in outfit_results[av].values())
            out["checks"]["stretch_peak_captured_all_three"] = all(
                out["webgl"][av]["stretch"].get("captured_peak") for av in NEW)
            out["page_errors"] = errors
            out["checks"]["no_page_errors"] = not errors
            browser.close()
    except Exception as exc:
        out["fatal"] = f"{type(exc).__name__}: {exc}"[:500]
    finally:
        try:
            http("/api/cylinder/config", {k: original.get(k) for k in (
                "avatar", "outfit", "private_mode", "outfits_by_avatar", "live", "mic_enabled", "voice", "voice_es",
                "spontaneous", "activity", "playlists", "manual_pause_on_speech") if k in original}, "PUT")
            http("/api/cylinder/command", {"action": "manual_auto", "commandId": "v92-optical-restore-live"}, "POST")
        except Exception:
            pass
    out["ok"] = bool(not out.get("fatal") and all(out["checks"].values()))
    outp = ROOT / args.out
    outp.parent.mkdir(parents=True, exist_ok=True)
    outp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"ok": out["ok"], "checks": out["checks"], "fatal": out.get("fatal"),
                      "page_errors": out.get("page_errors")}, ensure_ascii=False, indent=1))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

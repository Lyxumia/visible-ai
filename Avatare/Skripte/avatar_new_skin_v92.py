#!/usr/bin/env python3
"""v92 optical finishing for the three new avatars only (Sun Jian Qi, Lorenz Walter,
Mateo Mateo): skin-only warm/darker grading and skin masks for 3D axilla hair.

Reads the exported v91 GLBs (body primitive + original embedded diffuse atlas) and
writes per-outfit toned RGBA PNGs plus skin masks. Clothing, eyes, lips, facial/body
hair pixels outside the skin mask stay byte-identical. Each outfit atlas is
classified by UV components (so warm garments such as brown trousers or beige
shirts are rejected) and a pixel-level skin-tone guard inside skin components
(so brows, eyes, hair, cloth seams stay untouched).

Run with the project virtualenv Python:
    .venv/bin/python Avatare/Skripte/avatar_new_skin_v92.py \
        --out-dir /tmp/avatar_new_v92/textures --masks-dir /tmp/avatar_new_v92/masks

Then embed the PNGs into the masters with avatar_new_finish_v92.py and add the
real skinned 3D axilla hair with avatar_axilla_hair3d.py using the saved masks.
"""
from __future__ import annotations

import argparse
import io
import json
import struct
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import avatar_body_hair as bh  # noqa: E402

NEW_AVATARS = ("sun_jian_qi", "lorenz_walter", "mateo_mateo")
OUTFITS = ("alltag", "sport", "basis", "nude")
CT = {5121: "u1", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
NC = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}

# Moderate, individual skin grade (darken + warm slightly; no orange/over-tan):
# gamma deepens midtones gently; channel multipliers preserve each avatar's undertone.
SKIN_GRADE = {
    "sun_jian_qi": {"gamma": 1.040, "r": 0.940, "g": 0.900, "b": 0.860},
    "lorenz_walter": {"gamma": 1.035, "r": 0.940, "g": 0.902, "b": 0.865},
    "mateo_mateo": {"gamma": 1.025, "r": 0.940, "g": 0.905, "b": 0.870},
}

# Component-level skin classification thresholds per avatar.
SKIN_PARAMS = {
    "sun_jian_qi": {"min_lum": 100, "min_rg": 32, "min_gb": 12, "min_rb": 42,
                    "max_rg": 1.90, "max_gb": 1.75, "min_diag": 0.07, "min_r": 100},
    "lorenz_walter": {"min_lum": 125, "min_rg": 28, "min_gb": 12, "min_rb": 40,
                      "max_rg": 1.70, "max_gb": 1.70, "min_diag": 0.07, "min_r": 100},
    "mateo_mateo": {"min_lum": 70, "min_rg": 26, "min_gb": 10, "min_rb": 36,
                    "max_rg": 1.85, "max_gb": 1.75, "min_diag": 0.07, "min_r": 85},
}


def load_glb_body(path: Path):
    doc, binary = bh.load_glb(path)
    prim = None
    for mesh in doc.get("meshes", []):
        if "AxillaHair" in mesh.get("name", ""):
            continue
        for cand in mesh.get("primitives", []):
            mat = doc["materials"][cand["material"]]
            if "baseColorTexture" in mat.get("pbrMetallicRoughness", {}):
                prim = cand
                break
        if prim is not None:
            break
    if prim is None:
        raise ValueError(f"No textured body primitive: {path}")

    def acc(index):
        a = doc["accessors"][index]
        bv = doc["bufferViews"][a["bufferView"]]
        start = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
        nc = NC[a["type"]]
        arr = np.frombuffer(binary, dtype=CT[a["componentType"]], count=a["count"] * nc, offset=start)
        return arr.reshape(a["count"], nc) if nc > 1 else arr

    pos = acc(prim["attributes"]["POSITION"]).astype(float)
    uv = acc(prim["attributes"]["TEXCOORD_0"]).astype(float)
    idx = acc(prim["indices"]).astype(int)
    mat = doc["materials"][prim["material"]]
    tex_idx = doc["textures"][mat["pbrMetallicRoughness"]["baseColorTexture"]["index"]]["source"]
    im = doc["images"][tex_idx]
    bv = doc["bufferViews"][im["bufferView"]]
    raw = binary[bv.get("byteOffset", 0):bv.get("byteOffset", 0) + bv["byteLength"]]
    img = Image.open(io.BytesIO(raw)).convert("RGBA")
    return pos, uv, idx, np.asarray(img)


def component_tris(idx):
    n = int(idx.max()) + 1
    parent = list(range(n))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    def union(a, b):
        a = find(a)
        b = find(b)
        if a != b:
            parent[b] = a

    for t in range(0, len(idx), 3):
        union(int(idx[t]), int(idx[t + 1]))
        union(int(idx[t]), int(idx[t + 2]))
    comps = defaultdict(list)
    for t in range(0, len(idx), 3):
        comps[find(int(idx[t]))].append(t)
    return list(comps.values())


def comp_stats(tris, pos, uv, idx, rgba):
    H, W = rgba.shape[:2]
    ids = set()
    for t in tris:
        ids.update((int(idx[t]), int(idx[t + 1]), int(idx[t + 2])))
    ps = pos[list(ids)]
    cols = []
    step = max(1, len(tris) // 100)
    for t in tris[::step]:
        i0, i1, i2 = (int(idx[t]), int(idx[t + 1]), int(idx[t + 2]))
        c = (uv[i0] + uv[i1] + uv[i2]) / 3.0
        x = min(W - 1, max(0, int((c[0] % 1.0) * W)))
        y = min(H - 1, max(0, int((c[1] % 1.0) * H)))
        if rgba[y, x, 3] > 32:
            cols.append(rgba[y, x, :3])
    if not cols:
        return None
    cols = np.asarray(cols, dtype=float)
    med = np.median(cols, axis=0)
    lum = 0.299 * med[0] + 0.587 * med[1] + 0.114 * med[2]
    return {"med": med, "lum": lum, "bbox_diag": float(np.linalg.norm(ps.max(0) - ps.min(0))),
            "n": len(tris)}


def is_skin_component(st, avatar):
    if st is None:
        return False
    r, g, b = st["med"]
    lum = st["lum"]
    p = SKIN_PARAMS[avatar]
    if st["bbox_diag"] < p["min_diag"]:
        return False
    if not (lum >= p["min_lum"] and r >= p["min_r"]):
        return False
    rg, gb, rb = r - g, g - b, r - b
    return (rg >= p["min_rg"] and gb >= p["min_gb"] and rb >= p["min_rb"]
            and r / g < p["max_rg"] and g / max(b, 1.0) < p["max_gb"])


def build_skin_mask(glb_path: Path, avatar: str):
    pos, uv, idx, rgba = load_glb_body(glb_path)
    H, W = rgba.shape[:2]
    comps = component_tris(idx)
    draw_img = Image.new("L", (W, H), 0)
    draw = ImageDraw.Draw(draw_img)
    selected = 0
    for tris in comps:
        st = comp_stats(tris, pos, uv, idx, rgba)
        if not is_skin_component(st, avatar):
            continue
        selected += 1
        for t in tris:
            pts = []
            for i in (int(idx[t]), int(idx[t + 1]), int(idx[t + 2])):
                u = float(uv[i][0]) % 1.0
                v = float(uv[i][1]) % 1.0
                pts.append((u * W, v * H))
            draw.polygon(pts, fill=255)
    comp_mask = np.asarray(draw_img) > 0
    rgb = rgba[..., :3].astype(np.float32)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    # Pixel-level guard: keeps eyes, brows, hair, lips, body hair and dark seams untouched.
    pix = ((rgba[..., 3] > 32) & (lum >= 45) & (r > 65)
           & ((r - g) >= 18) & ((g - b) >= 6) & ((r - b) >= 26)
           & (r / np.maximum(g, 1.0) < 1.80) & (g / np.maximum(b, 1.0) < 1.80))
    skin = comp_mask & pix
    return rgba, skin, comp_mask, {"skin_components": selected, "skin_pixels": int(skin.sum()),
                                   "mask_pixels": int((rgba[..., 3] > 32).sum())}


def grade_skin(avatar: str, rgba: np.ndarray, skin: np.ndarray) -> np.ndarray:
    cfg = SKIN_GRADE[avatar]
    out = rgba.copy()
    rgb = rgba[..., :3].astype(np.float32) / 255.0
    x = np.power(np.clip(rgb, 0.0, 1.0), cfg["gamma"])
    x[..., 0] = np.clip(x[..., 0] * cfg["r"], 0.0, 1.0)
    x[..., 1] = np.clip(x[..., 1] * cfg["g"], 0.0, 1.0)
    x[..., 2] = np.clip(x[..., 2] * cfg["b"], 0.0, 1.0)
    rgb2 = out[..., :3].copy()
    rgb2[skin] = np.clip(x[skin] * 255.0, 0.0, 255.0).round().astype(np.uint8)
    out[..., :3] = rgb2
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--asset-dir", type=Path, default=ROOT / "assets" / "avatar3d")
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--masks-dir", type=Path, required=True)
    ap.add_argument("--avatars", nargs="*", default=list(NEW_AVATARS))
    ap.add_argument("--outfits", nargs="*", default=list(OUTFITS))
    args = ap.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    args.masks_dir.mkdir(parents=True, exist_ok=True)
    report = {}
    for avatar in args.avatars:
        if avatar not in NEW_AVATARS:
            raise SystemExit(f"Nur die drei neuen Avatare sind für v92 freigegeben: {avatar}")
        report[avatar] = {}
        for slot in args.outfits:
            glb = args.asset_dir / f"{avatar}_{slot}.glb"
            if not glb.is_file():
                raise SystemExit(f"GLB fehlt: {glb}")
            rgba, skin, comp_mask, stats = build_skin_mask(glb, avatar)
            toned = grade_skin(avatar, rgba, skin)
            out_png = args.out_dir / f"{avatar}_{slot}.png"
            Image.fromarray(toned, "RGBA").save(out_png, optimize=False)
            # Axilla script consumes the final skin mask (same layout as the atlas).
            np.save(args.masks_dir / f"{avatar}_{slot}.npy", skin.astype(np.uint8))
            stats["before_mean"] = [round(float(x), 1) for x in rgba[..., :3][skin].mean(axis=0)]
            stats["after_mean"] = [round(float(x), 1) for x in toned[..., :3][skin].mean(axis=0)]
            stats["before_lum"] = round(float((0.299 * rgba[..., 0] + 0.587 * rgba[..., 1] + 0.114 * rgba[..., 2])[skin].mean()), 1)
            stats["after_lum"] = round(float((0.299 * toned[..., 0] + 0.587 * toned[..., 1] + 0.114 * toned[..., 2])[skin].mean()), 1)
            report[avatar][slot] = stats
            print(f"NEW_SKIN {avatar}/{slot}: {stats}", flush=True)
    (args.masks_dir / "skin_grade_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

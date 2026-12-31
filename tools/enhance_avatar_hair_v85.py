#!/usr/bin/env python3
"""v85 body-hair enhancement for all 8 avatars x 4 outfits.

Creates separate enhanced GLBs in assets/avatar3d_v85/ (originals untouched):
- Uses each outfit's own body mesh (bind pose, UVs, skin weights, normals) because
  UV layouts differ per outfit. Paints individual hair strands in UV space for chest,
  belly, upper arms, forearms, armpits, hands, thighs, calves, dorsal feet and toes,
  with 3D growth direction mapped to UV via triangle Jacobians.
- Skin-only: triangles whose texture is clothing (tank top, shorts, ...) are filtered
  out via a warm-skin color check; strand density is scaled by exposed skin area.
- Uses each avatar's own hair color (axilla hair material factors).
- Existing axilla hair geometry is preserved; only the base-color texture image is
  replaced (WebP with alpha) in a copy of the GLB.

Usage: .venv/bin/python tools/enhance_avatar_hair_v85.py [--only mateo_busch]
"""
from __future__ import annotations

import argparse
import io
import json
import math
import struct
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "assets" / "avatar3d"
OUT = ROOT / "assets" / "avatar3d_v85"
AVATARS = ["mateo_busch", "mark_phillips", "colten_derozen", "anton_drieger",
           "jannik_schumann", "ian_francis", "johnny_schwarz", "matthias_schweighoefer"]
OUTFITS = ["alltag", "sport", "basis", "nude"]
COMP = {5120: ("b", 1), 5121: ("B", 1), 5122: ("h", 2), 5123: ("H", 2), 5125: ("I", 4), 5126: ("f", 4)}
NCOMP = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def read_glb(path: Path):
    raw = path.read_bytes()
    magic, ver, _ = struct.unpack_from("<III", raw, 0)
    assert magic == 0x46546C67 and ver == 2
    off, doc, binary = 12, None, b""
    while off < len(raw):
        ln, kind = struct.unpack_from("<II", raw, off); off += 8
        chunk = raw[off:off + ln]; off += ln
        if kind == 0x4E4F534A:
            doc = json.loads(chunk.decode("utf-8"))
        elif kind == 0x004E4942:
            binary = chunk
    return doc, binary


def write_glb(path: Path, doc: dict, binary: bytes):
    js = json.dumps(doc, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    js += b" " * ((4 - len(js) % 4) % 4)
    binary = binary + b"\0" * ((4 - len(binary) % 4) % 4)
    total = 12 + 8 + len(js) + 8 + len(binary)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(struct.pack("<III", 0x46546C67, 2, total)
                     + struct.pack("<II", len(js), 0x4E4F534A) + js
                     + struct.pack("<II", len(binary), 0x004E4942) + binary)


def accessor(doc, binary, idx, normalize=False):
    acc = doc["accessors"][idx]
    bv = doc["bufferViews"][acc["bufferView"]]
    fmt, size = COMP[acc["componentType"]]
    n = NCOMP[acc["type"]]
    count = acc["count"]
    start = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    stride = bv.get("byteStride") or size * n
    if stride == size * n:
        arr = np.frombuffer(binary, dtype=np.dtype("<" + fmt), count=count * n, offset=start).reshape(count, n).astype(np.float64)
    else:
        arr = np.zeros((count, n), dtype=np.float64)
        for i in range(count):
            arr[i] = struct.unpack_from("<" + fmt * n, binary, start + i * stride)
    if normalize or acc.get("normalized"):
        ct = acc["componentType"]
        if ct == 5123:
            arr = arr / 65535.0
        elif ct == 5121:
            arr = arr / 255.0
    return arr


def image_of_material(doc, binary, mat_idx):
    mat = doc["materials"][mat_idx]
    pbr = mat.get("pbrMetallicRoughness") or {}
    tex = pbr.get("baseColorTexture")
    if not tex:
        return None
    ti = tex["index"]
    img_idx = doc["textures"][ti]["source"]
    img = doc["images"][img_idx]
    bv = doc["bufferViews"][img["bufferView"]]
    data = binary[bv.get("byteOffset", 0): bv.get("byteOffset", 0) + bv["byteLength"]]
    return img_idx, img["bufferView"], Image.open(io.BytesIO(data)).convert("RGBA")


def body_primitive(doc):
    best = None
    for mi, mesh in enumerate(doc.get("meshes", [])):
        for pi, prim in enumerate(mesh.get("primitives", [])):
            at = prim.get("attributes") or {}
            if "TEXCOORD_0" in at and "JOINTS_0" in at and "WEIGHTS_0" in at and "POSITION" in at:
                cnt = doc["accessors"][at["POSITION"]]["count"]
                if best is None or cnt > best[0]:
                    best = (cnt, mi, pi, prim)
    return best


def hair_color_for(doc):
    factors = []
    for m in doc.get("materials", []):
        nm = str(m.get("name") or "").lower()
        if "achsel" in nm or "axilla" in nm:
            f = ((m.get("pbrMetallicRoughness") or {}).get("baseColorFactor") or [])
            if len(f) >= 3:
                factors.append(f[:3])
    if factors:
        c = np.mean(np.array(factors), axis=0)
        srgb = np.clip(c, 0, 1) ** (1 / 2.2)
        return tuple(int(max(18, min(150, v * 255))) for v in srgb)
    return (52, 36, 26)


def region_for_vertex(bone: str, pos: np.ndarray) -> str | None:
    x, y, z = float(pos[0]), float(pos[1]), float(pos[2])
    b = bone
    if any(k in b for k in ("Hand", "Index", "Mid", "Ring", "Pinky", "Thumb")):
        return "hand"
    if "Forearm" in b:
        return "forearm"
    if "UpperArm" in b or "Clavicle" in b or "Shoulder" in b:
        if 1.22 <= y <= 1.56 and abs(x) <= 0.32:
            return "armpit"
        return "upperarm"
    if "Thigh" in b:
        return "thigh"
    if "Calf" in b:
        return "calf"
    if "Toe" in b:
        return "toe"
    if "Foot" in b:
        return "foot"
    if any(k in b for k in ("Spine", "Pelvis", "Neck", "Chest", "Torso")):
        if 0.92 <= y <= 1.20:
            return "belly"
        if 1.20 < y <= 1.62:
            return "chest"
        return None
    return None


# count = strands on the reference nude body; len in metres; alpha range
REGIONS = {
    "chest":    {"count": 9000, "len": 0.011, "alpha": (0.34, 0.68), "grow": lambda p: np.array([p[0] * 0.35, -1.0, 0.15])},
    "belly":    {"count": 7000, "len": 0.010, "alpha": (0.34, 0.66), "grow": lambda p: np.array([p[0] * 0.15, -1.0, 0.10])},
    "armpit":   {"count": 3600, "len": 0.010, "alpha": (0.46, 0.82), "grow": lambda p: np.array([np.sign(p[0]) * 0.45, -0.85, -0.1])},
    "upperarm": {"count": 3000, "len": 0.009, "alpha": (0.28, 0.58), "grow": lambda p: np.array([np.sign(p[0]) * 1.0, -0.25, 0.0])},
    "forearm":  {"count": 6500, "len": 0.011, "alpha": (0.38, 0.74), "grow": lambda p: np.array([np.sign(p[0]) * 1.0, -0.15, 0.0])},
    "hand":     {"count": 1300, "len": 0.007, "alpha": (0.26, 0.52), "grow": lambda p: np.array([np.sign(p[0]) * 1.0, -0.1, 0.1])},
    "thigh":    {"count": 7000, "len": 0.011, "alpha": (0.36, 0.70), "grow": lambda p: np.array([p[0] * 0.1, -1.0, 0.05])},
    "calf":     {"count": 5500, "len": 0.010, "alpha": (0.36, 0.70), "grow": lambda p: np.array([p[0] * 0.05, -1.0, -0.05])},
    "foot":     {"count": 3200, "len": 0.008, "alpha": (0.44, 0.80), "grow": lambda p: np.array([p[0] * 0.15, -0.25, 1.0])},
    "toe":      {"count": 900,  "len": 0.006, "alpha": (0.40, 0.74), "grow": lambda p: np.array([p[0] * 0.15, -0.15, 1.0])},
}


def texture_skin_mask(arr: np.ndarray) -> np.ndarray:
    """Warm skin/brown-hair mask on an RGB float array (0..255); excludes green/red/gray cloth."""
    R, G, B = arr[..., 0], arr[..., 1], arr[..., 2]
    skin = (R > 55) & (R >= G * 1.04) & (G >= B * 0.90) & ((R - B) > 12) & (R / np.maximum(G, 1) < 2.2) & (G > B * 0.75)
    return skin


def mesh_triangles(doc, binary):
    prim = body_primitive(doc)
    if prim is None:
        raise RuntimeError("no body primitive")
    _, mi, pi, p = prim
    at = p["attributes"]
    pos = accessor(doc, binary, at["POSITION"])
    uv = accessor(doc, binary, at["TEXCOORD_0"])
    joints = accessor(doc, binary, at["JOINTS_0"]).astype(int)
    weights = accessor(doc, binary, at["WEIGHTS_0"])
    if weights.max() > 1.5:
        weights = weights / 65535.0
    if "indices" in p:
        idx = accessor(doc, binary, p["indices"]).astype(int).ravel()
    else:
        idx = np.arange(len(pos), dtype=int)
    skin = doc["skins"][p.get("skin", 0)] if doc.get("skins") else doc["skins"][0]
    names = [str((doc["nodes"][jn]).get("name") or "") for jn in skin["joints"]]
    vregions = []
    for vi in range(len(pos)):
        k = int(np.argmax(weights[vi]))
        ji = int(joints[vi, k])
        bn = names[ji] if 0 <= ji < len(names) else ""
        vregions.append(region_for_vertex(bn, pos[vi]))
    return pos, uv, idx, vregions, mi, pi, p


def collect_region_triangles(doc, binary, img: Image.Image, skin_only=True):
    """Return {region: [(a,b,c,area), ...]} using this outfit's own mesh/UV."""
    pos, uv, idx, vregions, mi, pi, p = mesh_triangles(doc, binary)
    W, H = img.size
    arr = np.array(img.convert("RGB"), dtype=np.float32)
    skin = texture_skin_mask(arr) if skin_only else None
    tris_by_region = {}
    for t in range(0, len(idx) - 2, 3):
        a, b, c = int(idx[t]), int(idx[t + 1]), int(idx[t + 2])
        regs = [vregions[a], vregions[b], vregions[c]]
        non = [r for r in regs if r]
        if not non:
            continue
        reg = max(set(non), key=non.count)
        e1 = pos[b] - pos[a]; e2 = pos[c] - pos[a]
        area = 0.5 * float(np.linalg.norm(np.cross(e1, e2)))
        if area < 1e-8:
            continue
        U = (uv[a] + uv[b] + uv[c]) / 3.0
        ux = int(np.clip(U[0] * W, 0, W - 1)); uy = int(np.clip(U[1] * H, 0, H - 1))
        if skin is not None and not skin[uy, ux]:
            continue
        tris_by_region.setdefault(reg, []).append((a, b, c, area))
    return pos, uv, tris_by_region, (mi, pi, p)


def build_strand_layer(avatar: str, doc, binary, img: Image.Image, hair_col, nude_area):
    """Paint an RGBA hair strand overlay in this outfit's UV space."""
    W, H = img.size
    S = 2  # supersample for anti-aliased, tapered strands
    pos, uv, tris_by_region, _ = collect_region_triangles(doc, binary, img, skin_only=True)
    overlay = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay, "RGBA")
    uv_mask = Image.new("L", (W, H), 0)
    mdraw = ImageDraw.Draw(uv_mask)
    rng = np.random.default_rng(abs(hash(avatar + "|v85")) % (2 ** 31))
    total_drawn = 0
    for reg, tris in tris_by_region.items():
        cfg = REGIONS.get(reg)
        if not cfg:
            continue
        for a, b, c, _ in tris:
            try:
                pts = [(float(uv[v][0]) * W, float(uv[v][1]) * H) for v in (a, b, c)]
                mdraw.polygon(pts, fill=255)
            except Exception:
                pass
        areas = np.array([x[3] for x in tris], dtype=np.float64)
        area_reg = float(areas.sum())
        ref = float(nude_area.get(reg, area_reg)) or area_reg
        n = max(80, int(cfg["count"] * min(1.0, area_reg / max(ref, 1e-6))))
        probs = areas / area_reg
        picks = rng.choice(len(tris), size=n, p=probs)
        for pick in picks:
            a, b, c, _ = tris[int(pick)]
            r1, r2 = rng.random(), rng.random()
            if r1 + r2 > 1:
                r1, r2 = 1 - r1, 1 - r2
            w0, w1, w2 = 1 - r1 - r2, r1, r2
            w0 = 0.12 + w0 * 0.76; w1 = 0.12 + w1 * 0.76; w2 = 1 - w0 - w1
            if w2 < 0.05:
                continue
            p0, p1, p2 = pos[a], pos[b], pos[c]
            u0, u1, u2 = uv[a], uv[b], uv[c]
            P = w0 * p0 + w1 * p1 + w2 * p2
            U = w0 * u0 + w1 * u1 + w2 * u2
            e1 = p1 - p0; e2 = p2 - p0; d1 = u1 - u0; d2 = u2 - u0
            L1 = np.linalg.norm(e1)
            if L1 < 1e-7:
                continue
            tu = e1 / L1
            tv = e2 - tu * np.dot(e2, tu)
            Lv = np.linalg.norm(tv)
            if Lv < 1e-7:
                continue
            tv /= Lv
            g = np.array(cfg["grow"](P), dtype=np.float64)
            nrm3 = np.cross(tu, tv)
            nl = np.linalg.norm(nrm3)
            if nl < 1e-9:
                continue
            nrm3 /= nl
            g = g - nrm3 * np.dot(g, nrm3)
            gt = np.linalg.norm(g)
            if gt < 1e-4:
                continue
            g /= gt
            gu = float(np.dot(g, tu)); gv = float(np.dot(g, tv))
            eu = float(np.dot(e2, tu)); ev = Lv
            bcoef = gv / ev
            acoef = (gu - bcoef * eu) / L1
            duv = acoef * d1 + bcoef * d2
            uv_len = float(np.linalg.norm(duv))
            if uv_len < 1e-9:
                continue
            uvd = duv / uv_len
            length_m = cfg["len"] * (0.65 + 0.7 * rng.random())
            px_dir = np.array([uvd[0] * W, uvd[1] * H])
            nrm = np.linalg.norm(px_dir)
            if nrm < 1e-6:
                continue
            px_dir /= nrm
            px_len = max(3.0, min(14.0, length_m * uv_len * (W + H) * 0.5))
            ang = (rng.random() - 0.5) * 0.35
            ca, sa = math.cos(ang), math.sin(ang)
            px_dir = np.array([px_dir[0] * ca - px_dir[1] * sa, px_dir[0] * sa + px_dir[1] * ca])
            x0 = float(U[0]) * W
            y0 = float(U[1]) * H
            if not (0 <= x0 < W and 0 <= y0 < H):
                continue
            bend = (rng.random() - 0.5) * 0.5
            midx = x0 + px_dir[0] * px_len * 0.5 + px_dir[1] * bend * px_len * 0.25
            midy = y0 + px_dir[1] * px_len * 0.5 - px_dir[0] * bend * px_len * 0.25
            x1 = x0 + px_dir[0] * px_len
            y1 = y0 + px_dir[1] * px_len
            if not (-20 <= x1 < W + 20 and -20 <= y1 < H + 20):
                continue
            alpha = cfg["alpha"][0] + (cfg["alpha"][1] - cfg["alpha"][0]) * rng.random()
            br = 0.72 + 0.55 * rng.random()
            col = (int(min(255, hair_col[0] * br)), int(min(255, hair_col[1] * br)),
                   int(min(255, hair_col[2] * br)), int(alpha * 255))
            w2 = 3 if rng.random() < 0.18 else 2
            col2 = (col[0], col[1], col[2], int(col[3] * 0.68))
            draw.line([(x0 * S, y0 * S), (midx * S, midy * S)], fill=col, width=w2)
            draw.line([(midx * S, midy * S), (x1 * S, y1 * S)], fill=col2, width=max(1, w2 - 1))
            total_drawn += 1
    try:
        overlay = overlay.resize((W, H), Image.LANCZOS)
        m = np.array(uv_mask.filter(ImageFilter.MaxFilter(3)), dtype=np.float32) / 255.0
        arr = np.array(overlay, dtype=np.float32)
        arr[..., 3] *= m
        overlay = Image.fromarray(arr.astype(np.uint8), "RGBA")
    except Exception:
        pass
    return overlay, total_drawn


def replace_texture_in_glb(src: Path, dst: Path, img_idx: int, bv_idx: int, new_img: Image.Image):
    doc, binary = read_glb(src)
    buf = io.BytesIO()
    new_img.save(buf, format="WEBP", quality=92, method=4, exact=True)
    data_new = buf.getvalue()
    views = doc["bufferViews"]
    out = bytearray()
    for i, v in enumerate(views):
        while len(out) % 4:
            out.append(0)
        if i == bv_idx:
            chunk = data_new
        else:
            st = v.get("byteOffset", 0)
            chunk = binary[st: st + v["byteLength"]]
        out.extend(chunk)
        v["byteOffset"] = len(out) - len(chunk)
        v["byteLength"] = len(chunk)
    doc["images"][img_idx]["mimeType"] = "image/webp"
    doc["buffers"][0]["byteLength"] = len(out)
    write_glb(dst, doc, bytes(out))
    return len(data_new)


def nude_region_areas(avatar: str):
    doc, binary = read_glb(SRC / f"{avatar}_nude.glb")
    prim = body_primitive(doc)
    _, mi, pi, p = prim
    img = image_of_material(doc, binary, doc["meshes"][mi]["primitives"][pi]["material"])[2]
    _, _, tris, _ = collect_region_triangles(doc, binary, img, skin_only=False)
    return {reg: float(sum(x[3] for x in arr)) for reg, arr in tris.items()}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    stats = {}
    for av in AVATARS:
        if args.only and av != args.only:
            continue
        nude_doc, _ = read_glb(SRC / f"{av}_nude.glb")
        hair_col = hair_color_for(nude_doc)
        nude_area = nude_region_areas(av)
        stats[av] = {"hair_color": hair_col, "outfits": {}}
        for outfit in OUTFITS:
            src = SRC / f"{av}_{outfit}.glb"
            doc, binary = read_glb(src)
            prim = body_primitive(doc)
            mat_idx = doc["meshes"][prim[1]]["primitives"][prim[2]]["material"]
            res = image_of_material(doc, binary, mat_idx)
            if res is None:
                continue
            img_idx, bv_idx, out_img = res
            W, H = out_img.size
            overlay, drawn = build_strand_layer(av, doc, binary, out_img, hair_col, nude_area)
            ov = np.array(overlay, dtype=np.float32) / 255.0
            alpha = ov[..., 3:4]
            ov_rgb = ov[..., :3]
            base = np.array(out_img.convert("RGB"), dtype=np.float32) / 255.0
            base_a = np.array(out_img, dtype=np.float32)[..., 3:4] / 255.0
            a = alpha * 0.92
            comp = np.clip(base * (1 - a) + ov_rgb * a, 0, 1)
            new_img = Image.fromarray(np.concatenate([(comp * 255).astype(np.uint8),
                                                       (base_a * 255).astype(np.uint8)], axis=2), "RGBA")
            dst = OUT / f"{av}_{outfit}.glb"
            size = replace_texture_in_glb(src, dst, img_idx, bv_idx, new_img)
            stats[av]["outfits"][outfit] = {"bytes": dst.stat().st_size, "webp_bytes": size, "strands": drawn}
            print(av, outfit, "hair", hair_col, "strands", drawn, "bytes", dst.stat().st_size, flush=True)
    (ROOT / "docs" / "cylinder_v85").mkdir(parents=True, exist_ok=True)
    (ROOT / "docs" / "cylinder_v85" / "hair_generation_stats.json").write_text(
        json.dumps(stats, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

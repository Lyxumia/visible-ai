#!/usr/bin/env python3
"""v86 anatomically plausible body-hair enhancement for all 8 avatars x 4 outfits.

Starts from the original v84 textures (never from the rejected v85 overlay):
- Samples the outfit's own body mesh (bind-pose positions, UVs, skin weights, smooth
  vertex normals). UV layouts differ per outfit, so each GLB is processed on its own
  mesh/texture.
- Adds a modest number of fine, curved, tapered individual hairs with 3D growth
  directions mapped to UV space. Density is anatomical and strongly region/avatar
  specific: chest (soft pectoral/sternum pattern), belly (midline concentration with
  fading flanks), shoulders/upper arms (very sparse), forearms (clearly visible single
  hairs, denser lateral/dorsal), armpits (NO texture painting; existing 3D axilla hair
  geometry is preserved), thighs/calves (gradient distribution), dorsal feet and toes
  (few fine hairs only, no flat discoloration).
- Existing hair pixels in the original texture guide the placement and keep the
  avatar's characteristic distribution; hair colour comes from the avatar's own
  axilla hair material.
- Preserves all original skin pixels outside the soft, low-alpha strands; original
  skin tone/structure remains untouched. Saves separate GLBs under assets/avatar3d_v86/.

Usage: .venv/bin/python tools/enhance_avatar_hair_v86.py [--only mateo_busch]
"""
from __future__ import annotations

import argparse
import io
import json
import math
import struct
import zlib
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "assets" / "avatar3d"
OUT = ROOT / "assets" / "avatar3d_v86"
AVATARS = ["mateo_busch", "mark_phillips", "colten_derozen", "anton_drieger",
           "jannik_schumann", "ian_francis", "johnny_schwarz", "matthias_schweighoefer"]
OUTFITS = ["alltag", "sport", "basis", "nude"]
COMP = {5120: ("b", 1), 5121: ("B", 1), 5122: ("h", 2), 5123: ("H", 2), 5125: ("I", 4), 5126: ("f", 4)}
NCOMP = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
S = 3  # supersampling for anti-aliased, tapered fine strands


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


def accessor(doc, binary, idx):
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
    if acc.get("normalized"):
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
    img_idx = doc["textures"][tex["index"]]["source"]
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
    if "Clavicle" in b or "Shoulder" in b:
        return "shoulder"
    if "UpperArm" in b:
        if 1.20 <= y <= 1.56 and abs(x) <= 0.24:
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
        if 0.90 <= y <= 1.22:
            return "belly"
        if 1.22 < y <= 1.62:
            return "chest"
        return None
    return None


def texture_skin_mask(arr: np.ndarray) -> np.ndarray:
    R, G, B = arr[..., 0], arr[..., 1], arr[..., 2]
    return (R > 55) & (R >= G * 1.04) & (G >= B * 0.90) & ((R - B) > 12) & (R / np.maximum(G, 1) < 2.2) & (G > B * 0.75)


def mesh_info(doc, binary):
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
    if "NORMAL" in at:
        norm = accessor(doc, binary, at["NORMAL"])
        nl = np.linalg.norm(norm, axis=1, keepdims=True); norm = norm / np.maximum(nl, 1e-9)
    else:
        norm = None
    idx = accessor(doc, binary, p["indices"]).astype(int).ravel() if "indices" in p else np.arange(len(pos), dtype=int)
    skin = doc["skins"][p.get("skin", 0)] if doc.get("skins") else doc["skins"][0]
    names = [str((doc["nodes"][jn]).get("name") or "") for jn in skin["joints"]]
    vregions = []
    for vi in range(len(pos)):
        k = int(np.argmax(weights[vi]))
        ji = int(joints[vi, k])
        bn = names[ji] if 0 <= ji < len(names) else ""
        vregions.append(region_for_vertex(bn, pos[vi]))
    return pos, uv, norm, idx, vregions, mi, pi, p


def collect_tris(doc, binary, img: Image.Image, skin_only=True):
    """Per outfit: triangles grouped by region with skin-only filter (cloth excluded)."""
    pos, uv, norm, idx, vregions, mi, pi, p = mesh_info(doc, binary)
    W, H = img.size
    arr = np.array(img.convert("RGB"), dtype=np.float32)
    skin_px = texture_skin_mask(arr)
    out = {}
    for t in range(0, len(idx) - 2, 3):
        a, b, c = int(idx[t]), int(idx[t + 1]), int(idx[t + 2])
        regs = [vregions[a], vregions[b], vregions[c]]
        non = [r for r in regs if r]
        if not non:
            continue
        reg = max(set(non), key=non.count)
        if reg in ("armpit", "shoulder"):
            continue  # armpits use existing 3D hair; shoulders extremely sparse/clean
        p0, p1, p2 = pos[a], pos[b], pos[c]
        e1 = p1 - p0; e2 = p2 - p0
        area = 0.5 * float(np.linalg.norm(np.cross(e1, e2)))
        if area < 1e-8:
            continue
        u0, u1, u2 = uv[a], uv[b], uv[c]
        U = (u0 + u1 + u2) / 3.0
        ux = int(np.clip(U[0] * W, 0, W - 1)); uy = int(np.clip(U[1] * H, 0, H - 1))
        if skin_only and not skin_px[uy, ux]:
            continue
        out.setdefault(reg, []).append((a, b, c, area))
    return pos, uv, norm, idx, out, mi, pi, p, arr, skin_px


def smoothstep(e0, e1, x):
    if e0 == e1:
        return 1.0 if x >= e1 else 0.0
    t = min(1.0, max(0.0, (x - e0) / (e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


# base target strand counts on the nude body before avatar/area scaling
REGION_CFG = {
    "chest":    {"count": 1550, "len": (8.0, 16.0), "alpha": (0.24, 0.52), "width": (1.6, 2.4)},
    "belly":    {"count": 1350, "len": (7.0, 14.0), "alpha": (0.23, 0.50), "width": (1.6, 2.4)},
    "upperarm": {"count": 120,  "len": (5.0, 9.0),  "alpha": (0.18, 0.38), "width": (1.2, 1.8)},
    "forearm":  {"count": 1300, "len": (7.0, 14.0), "alpha": (0.25, 0.52), "width": (1.6, 2.4)},
    "hand":     {"count": 45,   "len": (3.5, 6.0),  "alpha": (0.18, 0.34), "width": (1.2, 1.6)},
    "thigh":    {"count": 1450, "len": (8.0, 15.0), "alpha": (0.22, 0.48), "width": (1.6, 2.4)},
    "calf":     {"count": 1250, "len": (7.0, 14.0), "alpha": (0.22, 0.48), "width": (1.6, 2.4)},
    "foot":     {"count": 280,  "len": (4.0, 7.5),  "alpha": (0.24, 0.45), "width": (1.2, 1.8)},
    "toe":      {"count": 75,   "len": (2.8, 4.8),  "alpha": (0.24, 0.42), "width": (1.0, 1.4)},
}


def density_at(region, P, N, pr, region_lum):
    x, y, z = float(P[0]), float(P[1]), float(P[2])
    nx, ny, nz = float(N[0]), float(N[1]), float(N[2])
    side = 1.0 if x >= 0 else -1.0
    if region == "chest":
        if not (1.20 < y < 1.52 and abs(x) < 0.185 and z > -0.02 and nz > 0.12):
            return 0.0
        pec = 0.0
        for sx in (-1.0, 1.0):
            dx = (x - sx * 0.068) / 0.070; dy = (y - 1.360) / 0.070
            pec = max(pec, math.exp(-(dx * dx + dy * dy) * 1.9))
        stern = math.exp(-((x / 0.028) ** 2)) * smoothstep(1.24, 1.32, y) * smoothstep(1.48, 1.40, y)
        edge = smoothstep(0.185, 0.14, abs(x)) * smoothstep(1.52, 1.47, y) * smoothstep(1.21, 1.27, y)
        w = max(pec * 0.85, stern * 0.90) * edge
        return max(0.0, min(1.0, w * pr["chest"] * (0.55 + 0.45 * max(0.0, nz))))
    if region == "belly":
        if not (0.96 < y < 1.24 and z > -0.02 and nz > 0.08 and abs(x) < 0.18):
            return 0.0
        sigma = 0.022 + 0.030 * math.exp(-(((y - 1.075) / 0.050) ** 2))
        mid = math.exp(-((x / sigma) ** 2))
        flank = 0.055 * math.exp(-(((y - 1.12) / 0.11) ** 2)) * smoothstep(0.18, 0.10, abs(x))
        edge = smoothstep(0.98, 1.04, y) * smoothstep(1.24, 1.18, y) * smoothstep(0.18, 0.14, abs(x))
        return max(0.0, min(1.0, (mid * 0.95 + flank) * pr["belly"] * edge))
    if region == "upperarm":
        if not (1.18 < y < 1.53): return 0.0
        along = smoothstep(1.51, 1.36, y)
        return max(0.0, min(1.0, (0.04 + 0.10 * along) * pr["upperarm"] * (0.65 + 0.35 * max(0.0, nz))))
    if region == "forearm":
        if not (0.90 < y < 1.23): return 0.0
        outx, outz = side * 0.86, -0.36
        outer = max(0.0, nx * outx + nz * outz)
        edge = smoothstep(1.23, 1.13, y) * smoothstep(0.89, 0.98, y)
        return max(0.0, min(1.0, (0.30 + 0.70 * outer) * (0.58 + 0.42 * edge) * pr["forearm"]))
    if region == "hand":
        outx, outz = side * 0.86, -0.36
        outer = max(0.0, nx * outx + nz * outz)
        edge = smoothstep(0.94, 0.88, y) * smoothstep(0.76, 0.83, y)
        return max(0.0, min(1.0, 0.09 * (0.3 + 0.7 * outer) * edge * pr["legs"]))
    if region == "thigh":
        if not (0.47 < y < 1.03): return 0.0
        outer = max(0.0, nx * side); inner = max(0.0, -nx * side)
        along = smoothstep(1.00, 0.58, y)
        w = (0.18 + 0.34 * along) * (1.0 + 0.30 * outer - 0.40 * inner)
        w *= smoothstep(1.03, 0.96, y) * smoothstep(0.47, 0.54, y)
        return max(0.0, min(1.0, w * pr["legs"]))
    if region == "calf":
        if not (0.09 < y < 0.53): return 0.0
        back = max(0.0, -nz)
        along = math.exp(-(((y - 0.33) / 0.14) ** 2))
        w = (0.22 + 0.26 * along) * (0.86 + 0.24 * back)
        w *= smoothstep(0.54, 0.47, y) * smoothstep(0.08, 0.14, y)
        return max(0.0, min(1.0, w * pr["legs"]))
    if region == "foot":
        if not (ny > 0.22 and y < 0.145 and z > -0.05): return 0.0
        edge = smoothstep(-0.05, 0.01, z) * smoothstep(0.30, 0.20, z)
        along = 0.42 + 0.58 * smoothstep(0.0, 0.12, z)
        return max(0.0, min(1.0, 0.50 * ny * edge * along * pr["feet"]))
    if region == "toe":
        if not (ny > 0.16 and y < 0.075 and z > 0.10): return 0.0
        return max(0.0, min(1.0, 0.38 * pr["feet"]))
    return 0.0

def flow_at(region, P, side):
    x, y, z = float(P[0]), float(P[1]), float(P[2])
    if region == "chest":
        return np.array([math.tanh((abs(x) - 0.03) * 12.0) * 0.55 * (1 if x >= 0 else -1), -1.0, 0.10])
    if region == "belly":
        return np.array([math.tanh(x * 14.0) * 0.25, -1.0, 0.06])
    if region in ("upperarm", "forearm", "hand"):
        return np.array([side * 0.14, -1.0, 0.05 if region != "hand" else 0.03])
    if region in ("thigh", "calf"):
        return np.array([side * 0.06, -1.0, -0.04 if region == "calf" else 0.02])
    if region == "foot":
        return np.array([side * 0.04, -0.12, 1.0])
    if region == "toe":
        return np.array([side * 0.03, -0.06, 1.0])
    return np.array([0.0, -1.0, 0.0])


def prepare_hair_context(arr_rgb, skin_px):
    """Existing painted-hair mask and distance map for hair-guided strand placement."""
    lum = arr_rgb[..., 0] * 0.299 + arr_rgb[..., 1] * 0.587 + arr_rgb[..., 2] * 0.114
    blur = ndimage.gaussian_filter(lum, sigma=11.0)
    R, G, B = arr_rgb[..., 0], arr_rgb[..., 1], arr_rgb[..., 2]
    warm = (R >= G * 0.96) & (G >= B * 0.85)
    hair = skin_px & warm & (lum < blur * 0.89) & (lum > 18) & (lum < 190)
    hair = ndimage.binary_opening(hair, iterations=1)
    dist = ndimage.distance_transform_edt(~hair)
    return hair, dist


def build_avatar_layer(avatar, doc, binary, img, hair_col, pr, nude_areas, region_lums):
    W, H = img.size
    pos, uv, norm, idx, tris_by_region, mi, pi, p, arr, skin_px = collect_tris(doc, binary, img, skin_only=True)
    hair_mask, hair_dist = prepare_hair_context(arr, skin_px)
    overlay = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay, "RGBA")
    uv_mask = Image.new("L", (W, H), 0)
    mdraw = ImageDraw.Draw(uv_mask)
    rng = np.random.default_rng(zlib.crc32((avatar + "|v86").encode("utf-8")))
    total = 0
    per_region = {}
    overall_skin = skin_px & (arr[..., 0] > 70)
    skin_median = np.median(arr[overall_skin], axis=0) if overall_skin.any() else np.array([170.0, 125.0, 95.0])
    for reg, tris in tris_by_region.items():
        cfg = REGION_CFG.get(reg)
        if not cfg:
            continue
        areas = np.array([t[3] for t in tris], dtype=np.float64)
        area_sum = float(areas.sum())
        if area_sum <= 1e-8:
            continue
        ref = float(nude_areas.get(reg, area_sum)) or area_sum
        factor = {"chest": pr["chest"], "belly": pr["belly"], "upperarm": pr["upperarm"],
                  "forearm": pr["forearm"], "hand": pr["legs"], "thigh": pr["legs"],
                  "calf": pr["legs"], "foot": pr["feet"], "toe": pr["feet"]}.get(reg, 1.0)
        count = cfg["count"] * factor * min(1.0, area_sum / max(ref, 1e-6))
        attempts = int(max(60, count * 7.5))
        probs = areas / area_sum
        picks = rng.choice(len(tris), size=attempts, p=probs)
        # region UV mask (for local hair-colour statistics)
        rmask = Image.new("L", (W, H), 0); rd = ImageDraw.Draw(rmask)
        for a, b, c, _ in tris:
            try:
                rd.polygon([(float(uv[v][0]) * W, float(uv[v][1]) * H) for v in (a, b, c)], fill=255)
            except Exception:
                pass
        rm = np.array(rmask) > 0
        hair_sel = rm & hair_mask
        if int(hair_sel.sum()) >= 80:
            local_col = np.median(arr[hair_sel], axis=0)
            has_local = True
        else:
            local_col = np.array(hair_col, dtype=np.float64)
            has_local = False
        skin_sel = rm & skin_px & ~hair_mask
        skin_col = np.median(arr[skin_sel], axis=0) if int(skin_sel.sum()) > 50 else skin_median
        # soft colour for new hairs on clean skin (blends with local skin tone)
        soft_col = (local_col * 0.48 + skin_col * 0.52) if not has_local else (local_col * 0.72 + skin_col * 0.28)
        drawn = 0
        for pick in picks:
            a, b, c, _ = tris[int(pick)]
            r1, r2 = rng.random(), rng.random()
            if r1 + r2 > 1.0:
                r1, r2 = 1.0 - r1, 1.0 - r2
            w0, w1, w2 = 1.0 - r1 - r2, r1, r2
            P = w0 * pos[a] + w1 * pos[b] + w2 * pos[c]
            N = w0 * norm[a] + w1 * norm[b] + w2 * norm[c] if norm is not None else np.array([0.0, 0.0, 1.0])
            nl = float(np.linalg.norm(N)); N = N / nl if nl > 1e-9 else np.array([0.0, 0.0, 1.0])
            d = density_at(reg, P, N, pr, region_lums.get(reg, 140.0))
            if d <= 0.0:
                continue
            U = w0 * uv[a] + w1 * uv[b] + w2 * uv[c]
            ux = int(np.clip(U[0] * W, 0, W - 1)); uy = int(np.clip(U[1] * H, 0, H - 1))
            if not skin_px[uy, ux]:
                continue
            # hair-guided acceptance: strongly extend natural painted patterns, allow only
            # a small fraction of soft new hairs on clean skin inside anatomical zones.
            prox = math.exp(-float(hair_dist[uy, ux]) / 2.2)
            hairish = bool(hair_mask[uy, ux])
            acc = d * (0.32 + 0.68 * prox)
            if rng.random() > acc:
                continue
            p0, p1, p2 = pos[a], pos[b], pos[c]
            u0, u1, u2 = uv[a], uv[b], uv[c]
            e1 = p1 - p0; e2 = p2 - p0; d1 = u1 - u0; d2 = u2 - u0
            L1 = float(np.linalg.norm(e1))
            if L1 < 1e-7:
                continue
            tu = e1 / L1
            tv = e2 - tu * np.dot(e2, tu)
            Lv = float(np.linalg.norm(tv))
            if Lv < 1e-7:
                continue
            tv /= Lv
            g = flow_at(reg, P, 1.0 if P[0] >= 0 else -1.0)
            g = g - N * float(np.dot(g, N))
            gl = float(np.linalg.norm(g))
            if gl < 1e-4:
                continue
            g /= gl
            gu = float(np.dot(g, tu)); gv = float(np.dot(g, tv))
            eu = float(np.dot(e2, tu)); ev = Lv
            bc = gv / ev; ac = (gu - bc * eu) / L1
            duv = ac * d1 + bc * d2
            ul = float(np.linalg.norm(duv))
            if ul < 1e-9:
                continue
            uvd = duv / ul
            px_dir = np.array([uvd[0] * W, uvd[1] * H])
            pl = float(np.linalg.norm(px_dir))
            if pl < 1e-6:
                continue
            px_dir /= pl
            ln = cfg["len"][0] + (cfg["len"][1] - cfg["len"][0]) * rng.random()
            ln *= pr["len_scale"]
            # natural gentle wave/curl (not straight ticks)
            ang0 = (rng.random() - 0.5) * 0.30
            ca, sa = math.cos(ang0), math.sin(ang0)
            px_dir = np.array([px_dir[0] * ca - px_dir[1] * sa, px_dir[0] * sa + px_dir[1] * ca])
            x0 = float(U[0]) * W; y0 = float(U[1]) * H
            if not (0 <= x0 < W and 0 <= y0 < H):
                continue
            bend_dir = 1.0 if rng.random() < 0.5 else -1.0
            bend_amp = (0.25 + rng.random() * 0.95) * pr["curl"] * bend_dir
            nseg = 6
            pts = [(x0, y0)]
            cx, cy = x0, y0
            for k in range(nseg):
                tfrac = (k + 1) / nseg
                ang_cur = bend_amp * (tfrac ** 1.6) + math.sin(tfrac * 3.1 + rng.random() * 0.03) * 0.04
                ca, sa = math.cos(ang_cur), math.sin(ang_cur)
                step = ln / nseg
                cx += (px_dir[0] * ca - px_dir[1] * sa) * step
                cy += (px_dir[0] * sa + px_dir[1] * ca) * step
                pts.append((cx, cy))
            alpha = cfg["alpha"][0] + (cfg["alpha"][1] - cfg["alpha"][0]) * rng.random()
            alpha *= pr["alpha_scale"]
            if hairish:
                base_col = local_col * (0.78 + rng.random() * 0.46)
            else:
                base_col = soft_col * (0.88 + rng.random() * 0.22)
                alpha *= 0.70
            col = (int(max(0, min(255, base_col[0]))), int(max(0, min(255, base_col[1]))),
                   int(max(0, min(255, base_col[2]))), int(max(0, min(255, alpha * 255))))
            w_base = cfg["width"][0] + (cfg["width"][1] - cfg["width"][0]) * rng.random()
            for k in range(nseg):
                frac = k / nseg
                seg_col = (col[0], col[1], col[2], int(col[3] * (1.0 - 0.58 * frac)))
                wseg = max(1, int(round(w_base * (1.0 - 0.32 * frac))))
                draw.line([(pts[k][0] * S, pts[k][1] * S), (pts[k + 1][0] * S, pts[k + 1][1] * S)],
                          fill=seg_col, width=wseg)
            drawn += 1
        per_region[reg] = {"strands": drawn, "triangles": len(tris), "target": round(count, 1), "local_hair": bool(has_local)}
        total += drawn
        for a, b, c, _ in tris:
            try:
                mdraw.polygon([(float(uv[v][0]) * W, float(uv[v][1]) * H) for v in (a, b, c)], fill=255)
            except Exception:
                pass
    overlay = overlay.resize((W, H), Image.LANCZOS)
    try:
        ov = np.array(overlay, dtype=np.float32)
        ov = np.array(Image.fromarray(ov.astype(np.uint8), "RGBA").filter(ImageFilter.GaussianBlur(0.32)), dtype=np.float32)
        m = np.array(uv_mask.filter(ImageFilter.MaxFilter(3)), dtype=np.float32) / 255.0
        skin_soft = np.array(Image.fromarray((skin_px * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.8)), dtype=np.float32) / 255.0
        ov[..., 3] *= m * skin_soft
        overlay = Image.fromarray(ov.astype(np.uint8), "RGBA")
    except Exception:
        pass
    return overlay, total, per_region

def replace_texture_in_glb(src: Path, dst: Path, img_idx: int, bv_idx: int, new_img: Image.Image):
    doc, binary = read_glb(src)
    buf = io.BytesIO()
    new_img.save(buf, format="WEBP", quality=94, method=4, exact=True)
    data_new = buf.getvalue()
    out = bytearray()
    for i, v in enumerate(doc["bufferViews"]):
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


def analyze_nude(avatar: str):
    """Original nude region areas + luminance statistics (avatar-specific hair distribution)."""
    doc, binary = read_glb(SRC / f"{avatar}_nude.glb")
    prim = body_primitive(doc)
    _, mi, pi, p = prim
    img = image_of_material(doc, binary, doc["meshes"][mi]["primitives"][pi]["material"])[2]
    pos, uv, norm, idx, tris, mi, pi, p, arr, skin_px = collect_tris(doc, binary, img, skin_only=False)
    W, H = img.size
    arr_img = arr
    lum = arr_img[..., 0] * 0.299 + arr_img[..., 1] * 0.587 + arr_img[..., 2] * 0.114
    areas = {}
    dark = {}
    lums = {}
    for reg, tlist in tris.items():
        areas[reg] = float(sum(t[3] for t in tlist))
        mask = Image.new("L", (W, H), 0); d = ImageDraw.Draw(mask)
        for a, b, c, _ in tlist:
            d.polygon([(float(uv[v][0]) * W, float(uv[v][1]) * H) for v in (a, b, c)], fill=255)
        m = np.array(mask) > 0
        vals = lum[m]
        if vals.size < 100:
            lums[reg] = 140.0; dark[reg] = 0.0; continue
        p75 = float(np.percentile(vals, 75))
        lums[reg] = p75
        hair = (vals < p75 * 0.80) & (vals > 16)
        dark[reg] = float(hair.mean())
    return areas, dark, lums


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
        areas, dark, lums = analyze_nude(av)
        def cl(x, a, b): return max(a, min(b, x))
        pr = {
            "chest": cl(0.42 + dark.get("chest", 0.0) * 4.6, 0.42, 1.0),
            "belly": cl(0.55 + dark.get("belly", 0.0) * 2.8, 0.55, 1.0),
            "upperarm": cl(0.55 + dark.get("upperarm", 0.0) * 2.5, 0.55, 1.0),
            "forearm": cl(0.62 + dark.get("forearm", 0.0) * 1.8, 0.62, 1.0),
            "legs": cl(0.62 + max(dark.get("thigh", 0.0), dark.get("calf", 0.0)) * 2.2, 0.62, 1.0),
            "feet": cl(0.52 + dark.get("foot", 0.0) * 1.8, 0.52, 1.0),
        }
        seed = zlib.crc32((av + "|v86p").encode("utf-8")) % 1000
        pr["curl"] = 0.75 + (seed % 7) / 10.0
        pr["len_scale"] = 0.88 + ((seed // 7) % 5) * 0.06
        pr["alpha_scale"] = 0.88 + ((seed // 5) % 4) * 0.06
        stats[av] = {"hair_color": hair_col, "params": {k: round(v, 3) for k, v in pr.items()}, "outfits": {}}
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
            overlay, drawn, per_region = build_avatar_layer(av, doc, binary, out_img, hair_col, pr, areas, lums)
            ov = np.array(overlay, dtype=np.float32) / 255.0
            alpha = ov[..., 3:4]
            ov_rgb = ov[..., :3]
            base = np.array(out_img.convert("RGB"), dtype=np.float32) / 255.0
            base_a = np.array(out_img, dtype=np.float32)[..., 3:4] / 255.0
            a = alpha * 0.95
            comp = np.clip(base * (1.0 - a) + ov_rgb * a, 0.0, 1.0)
            new_img = Image.fromarray(np.concatenate([(comp * 255).astype(np.uint8),
                                                       (base_a * 255).astype(np.uint8)], axis=2), "RGBA")
            dst = OUT / f"{av}_{outfit}.glb"
            size = replace_texture_in_glb(src, dst, img_idx, bv_idx, new_img)
            stats[av]["outfits"][outfit] = {"bytes": dst.stat().st_size, "webp_bytes": size, "strands": drawn, "regions": per_region}
            print(av, outfit, "hair", hair_col, "strands", drawn, "bytes", dst.stat().st_size, flush=True)
    (ROOT / "docs" / "cylinder_v86").mkdir(parents=True, exist_ok=True)
    (ROOT / "docs" / "cylinder_v86" / "hair_generation_stats.json").write_text(
        json.dumps(stats, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""v66: rebuild fine, mip-stable body hair for every avatar, outfit and Basis look.

The v40-v65 body hair was painted as dense, high-contrast 1-2 px dark strokes
into the 2048x4096 diffuse atlases and additionally grown as 1-2 mm thick,
opaque, 3-sided 3D leg-hair tubes.  At normal viewing distance those strokes
and tubes are far below one pixel; they alias into dark speckles and flicker
during animation.  This script replaces that stack with one consistent,
anti-aliased texture groom:

* clean skin base reconstructed from the original Sims-4 diffuse atlases,
  replaying the approved skin grade plus the documented v60-v65 cleanups,
* a supersampled (2x) three-tone hair layer projected through the real mesh
  tangent frame, with anatomical density/length/colour zones (thigh, knee,
  shin, calf, ankle, arm, chest, dorsal hand/foot),
* smooth, feathered transitions and strict skin/reference masks so clothes
  never receive strokes,
* no 3D leg-hair tube geometry (removed by the Blender apply stage); the 3D
  axilla groom stays in place.

Run the texture stage with the project venv, then apply + export in Blender::

    .venv/bin/python Avatare/Skripte/avatar_hair_v66.py --build /tmp/hair_v66
    Blender -b --factory-startup --disable-autoexec --python-exit-code 1 \
        --python Avatare/Skripte/avatar_hair_v66.py -- --apply /tmp/hair_v66 --write
    # export via Avatare/Skripte/export_avatar3d_glb.py for all avatars/slots
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import os
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
try:  # Blender's bundled Python has numpy but neither Pillow nor the venv helpers.
    import numpy as np
    from PIL import Image, ImageDraw
    import avatar_body_hair as bh  # noqa: E402
    import avatar_basis_texture_v60 as v60  # noqa: E402
    import avatar_matthias_skin as ms  # noqa: E402
except ImportError:  # pragma: no cover - only the Blender apply stage takes this path
    np = Image = ImageDraw = bh = v60 = ms = None

AVATARS = (
    "mark_phillips", "colten_derozen", "anton_drieger", "jannik_schumann",
    "ian_francis", "johnny_schwarz", "mateo_busch", "matthias_schweighoefer",
)
SLOTS = ("basis", "alltag", "sport", "nude")
ORIG_BASIS = {
    "mark_phillips": "Mark Phillips/MarkPhillips_base_diffuse.png",
    "colten_derozen": "ColtenDeRozen/ColtenDeRozen_diffuse.png",
    "anton_drieger": "Anton Drieger/AntonDrieger_diffuse.png",
    "jannik_schumann": "Jannik Schümann/JannikSchumann_diffuse.png",
    "ian_francis": "Ian Francis/IanFrancis_diffuse.png",
    "johnny_schwarz": "Johnny Schwarz/JohnnySchwarz_diffuse.png",
    "mateo_busch": "Mateo Busch/MateoBusch_diffuse.png",
    "matthias_schweighoefer": "Matthias Schweighöfer/MatthiasSchweighofer_diffuse.png",
}
SIMS_BASE = Path.home() / "Documents/Electronic Arts/Die Sims 4/Avatare"

# Same approved local cleanups as v60/v62/v65.  Cleanup patches only touch the
# penile UV island, glans, waistband or groin shadow; the shadow removal is
# re-run on the original texture (not copied from a haired atlas).
ISLAND_ROI = (1015, 3195, 1530, 3720)
GLANS_BOX = {
    "jannik_schumann": (1050, 3385, 1134, 3520),
    "colten_derozen": (1051, 3395, 1146, 3520),
    "mateo_busch": (1051, 3395, 1146, 3515),
}
MATEO_BASIS_PENIS = (1330, 3320, 1520, 3530)
ANTON_NUDE_ELLIPSES = ((1468, 3282, 70, 58), (1076, 3524, 70, 62))
ISLAND_CLEAN = ("mateo_busch", "colten_derozen", "johnny_schwarz", "ian_francis", "jannik_schumann")
MARK_WAISTBAND_ROI = (0, 2580, 1024, 2895)

# Individual hair profiles.  Density is the number of accepted strands per m²
# before anatomical zone weights; colours follow each avatar's own hair tone.
PROFILES = {
    "mark_phillips": {"rgb": (94, 69, 49), "leg_density": 105000.0, "arm_density": 72000.0,
                      "chest_density": 12000.0, "dorsal_density": 16000.0,
                      "glute_density": 52000.0, "hand_density": 31000.0, "foot_density": 43000.0,
                      "length": 1.00, "width": 0.94, "opacity": 0.94, "curl": 1.00},
    "colten_derozen": {"rgb": (48, 36, 27), "leg_density": 122000.0, "arm_density": 82000.0,
                       "chest_density": 10000.0, "dorsal_density": 16000.0,
                       "glute_density": 62000.0, "hand_density": 37000.0, "foot_density": 51000.0,
                       "length": 1.03, "width": 0.98, "opacity": 0.96, "curl": 1.04},
    "anton_drieger": {"rgb": (78, 57, 38), "leg_density": 100000.0, "arm_density": 68000.0,
                      "chest_density": 10000.0, "dorsal_density": 15000.0,
                      "glute_density": 48000.0, "hand_density": 29000.0, "foot_density": 40000.0,
                      "length": 0.97, "width": 0.94, "opacity": 0.92, "curl": 0.96},
    "jannik_schumann": {"rgb": (70, 50, 33), "leg_density": 132000.0, "arm_density": 90000.0,
                        "chest_density": 13000.0, "dorsal_density": 19000.0,
                        "glute_density": 68000.0, "hand_density": 40000.0, "foot_density": 56000.0,
                        "length": 1.06, "width": 1.00, "opacity": 0.98, "curl": 1.06},
    "ian_francis": {"rgb": (90, 68, 50), "leg_density": 58000.0, "arm_density": 42000.0,
                    "chest_density": 5000.0, "dorsal_density": 10000.0,
                    "glute_density": 26000.0, "hand_density": 18000.0, "foot_density": 22000.0,
                    "length": 0.92, "width": 0.88, "opacity": 0.70, "curl": 0.92},
    "johnny_schwarz": {"rgb": (100, 73, 47), "leg_density": 122000.0, "arm_density": 84000.0,
                       "chest_density": 12000.0, "dorsal_density": 19000.0,
                       "glute_density": 62000.0, "hand_density": 38000.0, "foot_density": 52000.0,
                       "length": 1.04, "width": 0.98, "opacity": 0.96, "curl": 1.02},
    "mateo_busch": {"rgb": (58, 41, 28), "leg_density": 118000.0, "arm_density": 80000.0,
                    "chest_density": 11000.0, "dorsal_density": 16000.0,
                    "glute_density": 59000.0, "hand_density": 35000.0, "foot_density": 49000.0,
                    "length": 1.02, "width": 0.96, "opacity": 0.95, "curl": 1.02},
    "matthias_schweighoefer": {"rgb": (88, 63, 40), "leg_density": 145000.0, "arm_density": 96000.0,
                               "chest_density": 16500.0, "dorsal_density": 17000.0,
                               "glute_density": 76000.0, "hand_density": 45000.0, "foot_density": 63000.0,
                               "length": 1.08, "width": 1.00, "opacity": 1.00, "curl": 1.04},
}
DORSAL_AVATARS = ("mark_phillips", "colten_derozen", "anton_drieger", "jannik_schumann",
                  "ian_francis", "johnny_schwarz", "mateo_busch", "matthias_schweighoefer")
DORSAL_HAND_DENSITY = 19000.0
DORSAL_FOOT_DENSITY = 22000.0
GLUTE_AVATARS = ("mark_phillips", "colten_derozen", "anton_drieger", "jannik_schumann",
                 "ian_francis", "johnny_schwarz", "mateo_busch", "matthias_schweighoefer")
TONE_FACTORS = (0.78, 1.00, 1.24)
TONE_WEIGHTS = (0.30, 0.48, 0.22)
SS = 2  # supersampling factor for hair strokes


def _smooth(lo, hi, x):
    t = max(0.0, min(1.0, (x - lo) / (hi - lo)))
    return t * t * (3.0 - 2.0 * t)


def _seed(avatar, slot, region):
    return int(hashlib.sha256(f"body-hair-v66:{avatar}:{slot}:{region}".encode()).hexdigest()[:8], 16)


def _master_path(avatar: str) -> Path:
    if avatar == "mark_phillips":
        return ROOT / "Avatare/Mark_Phillips/Modell/mark_phillips_basis.blend"
    return ROOT / "Avatare/Master" / f"{avatar}.blend"


def _glb_images(doc, binary):
    out = {}
    for im in doc.get("images", []):
        view = doc["bufferViews"][im["bufferView"]]
        raw = binary[view.get("byteOffset", 0):view.get("byteOffset", 0) + view["byteLength"]]
        out[im.get("name", f"image_{len(out)}")] = raw
    return out


def _body_primitive(doc):
    for mesh in doc.get("meshes", []):
        name = mesh.get("name", "")
        if "AxillaHair" in name or "LegHair" in name:
            continue
        for prim in mesh.get("primitives", []):
            mat = doc["materials"][prim["material"]]
            mname = mat.get("name", "").lower()
            if "penis" in mname or "beinhaar" in mname or "achselhaar" in mname:
                continue
            if "baseColorTexture" in mat.get("pbrMetallicRoughness", {}):
                return prim, mat
    raise ValueError("no textured body primitive")


def _atlas_from_glb(path: Path):
    doc, binary = bh.load_glb(path)
    prim, mat = _body_primitive(doc)
    tex = mat["pbrMetallicRoughness"]["baseColorTexture"]
    src = doc["textures"][tex["index"]]["source"]
    im = doc["images"][src]
    view = doc["bufferViews"][im["bufferView"]]
    raw = binary[view.get("byteOffset", 0):view.get("byteOffset", 0) + view["byteLength"]]
    return np.asarray(Image.open(io.BytesIO(raw)).convert("RGBA")).copy()


def _mesh_from_glb(path: Path):
    """Read body positions (Sims Z-up), normals, UVs and triangles from a runtime GLB."""
    doc, binary = bh.load_glb(path)
    prim, _mat = _body_primitive(doc)
    attrs = prim["attributes"]
    pos_g = np.asarray(bh.read_float_accessor(doc, binary, attrs["POSITION"], 3), dtype=np.float64)
    nor_g = np.asarray(bh.read_float_accessor(doc, binary, attrs["NORMAL"], 3), dtype=np.float64)
    pos = np.column_stack((pos_g[:, 0], -pos_g[:, 2], pos_g[:, 1]))
    nor = np.column_stack((nor_g[:, 0], -nor_g[:, 2], nor_g[:, 1]))
    nor /= np.maximum(np.linalg.norm(nor, axis=1, keepdims=True), 1e-12)
    uv = np.asarray(bh.read_float_accessor(doc, binary, attrs["TEXCOORD_0"], 2), dtype=np.float64)
    idx = np.asarray(bh.read_indices(doc, binary, prim["indices"]), dtype=np.int64).reshape(-1, 3)
    return pos, nor, uv, idx


def _clean_boxes(avatar: str, slot: str):
    """Local non-hair repair boxes copied from the current approved atlas.

    They are applied after the hair composite, so they stay byte-stable when the
    builder is re-run on a later release and never import old painted hair into
    the clean skin base.
    """
    boxes = []
    if slot == "basis":
        if avatar == "mateo_busch":
            boxes.append(MATEO_BASIS_PENIS)
        if avatar == "johnny_schwarz":
            boxes.append(ISLAND_ROI)
    elif slot == "nude":
        if avatar in ISLAND_CLEAN:
            boxes.append(ISLAND_ROI)
        if avatar == "anton_drieger":
            for cx, cy, rx, ry in ANTON_NUDE_ELLIPSES:
                boxes.append((max(0, cx - rx - 4), max(0, cy - ry - 4),
                              min(2048, cx + rx + 4), min(4096, cy + ry + 4)))
    elif slot == "alltag" and avatar == "mark_phillips":
        boxes.append(MARK_WAISTBAND_ROI)
    return boxes


def _build_clean_base(avatar: str, slot: str, final_cache: dict) -> np.ndarray | None:
    """Reconstruct a hair-free base with all approved color/cleanup edits."""
    if slot == "basis":
        if avatar == "matthias_schweighoefer":
            return None
        src = SIMS_BASE / ORIG_BASIS[avatar]
        arr = np.asarray(Image.open(src).convert("RGBA")).copy()
        if avatar in v60.SHADOW_ROI:
            arr[..., :3] = v60._remove_groin_shadow(arr[..., :3], v60.SHADOW_ROI[avatar])
        return arr
    src = Path(bh.original_diffuse(avatar, slot))
    arr = np.asarray(Image.open(src).convert("RGBA")).copy()
    if slot == "nude" and avatar in v60.SHADOW_ROI:
        arr[..., :3] = v60._remove_groin_shadow(arr[..., :3], v60.SHADOW_ROI[avatar])
    if slot in v60.SHADOW_EXTRA_ROI.get(avatar, {}):
        arr[..., :3] = v60._remove_groin_shadow(arr[..., :3], v60.SHADOW_EXTRA_ROI[avatar][slot])
    cfg = ms.AVATAR_CONFIG[avatar]
    img = Image.fromarray(arr, "RGBA")
    if cfg.get("tone"):
        img = ms.tone_skin(img)
    if cfg.get("warm", 0) > 0:
        # Fix bright skin highlights that fail the strict cloth-rejection mask
        # (pale washes on glutes/feet). On outfit atlases restrict this relaxed
        # mask to texels that match the raw nude skin reference, so coloured
        # or beige garments are never graded or included.
        relaxed_ref = None
        if slot in ("alltag", "sport"):
            ref_src = Path(bh.original_diffuse(avatar, "nude"))
            ref = np.asarray(Image.open(ref_src).convert("RGBA"))[..., :3]
            if ref.shape == arr[..., :3].shape:
                relaxed_ref = ref
        img = ms.warm_skin(img, cfg["warm"], relaxed_highlights=True, relaxed_ref_rgb=relaxed_ref)
    if cfg.get("leg_lift", 1.0) > 1.0:
        glb = ROOT / f"assets/avatar3d/{avatar}_{slot}.glb"
        img = ms.lift_leg_skin(img, ms.leg_region_mask(glb, *img.size), cfg["leg_lift"])
    arr = np.asarray(img).copy()
    return arr


# ---------------------------------------------------------------------------
# Anatomical fields: weight (0..1), 3D growth flow, length scale
# ---------------------------------------------------------------------------
def _leg_field(x, y, z, nz=0.0, ny=0.0):
    ax = abs(x)
    if ax > 0.250 or z < 0.042 or z > 0.905:
        return 0.0, None, 0.0
    if ax < 0.050 and y < -0.025 and z > 0.780:
        return 0.0, None, 0.0
    w = _smooth(0.042, 0.120, z) * (1.0 - _smooth(0.790, 0.905, z))
    if w <= 0.0:
        return 0.0, None, 0.0
    knee = math.exp(-((z - 0.51) / 0.055) ** 2)
    thigh = _smooth(0.57, 0.80, z)
    lower = 1.0 - _smooth(0.065, 0.17, z)
    w *= (1.0 - 0.12 * knee) * (0.94 + 0.08 * thigh) * (1.0 - 0.20 * lower)
    # Quiet dorsal foot/palm-like upward-facing instep patches so ankle fade stays soft.
    if z < 0.12 and nz > 0.42:
        w *= 0.42
    sign = 1.0 if x >= 0.0 else -1.0
    fx = sign * (0.07 + 0.09 * thigh)
    fy = 0.025 * thigh
    fz = -1.0
    ls = 1.0 + 0.06 * thigh - 0.12 * knee - 0.20 * lower
    return w, (fx, fy, fz), ls


def _arm_field(x, y, z, nz=0.0, ny=0.0):
    w, flow, kind = bh.region_weight((x, y, z))
    if w <= 0.02 or kind != "arm":
        return 0.0, None, 0.0
    # Keep the volume just below the shoulder clean; axilla carries its own 3D groom.
    if z > 1.46 and abs(x) < 0.25:
        w *= max(0.0, min(1.0, (1.50 - z) / 0.04))
    ls = 0.90 + 0.16 * _smooth(0.38, 0.59, abs(x))
    return w, flow, ls


def _chest_field(x, y, z, nz=0.0, ny=0.0):
    w, flow = ms.region_weight((x, y, z), "chest")
    if w <= 0.02 or flow is None:
        return 0.0, None, 0.0
    return w, flow, 0.90


def _dorsal_hand_field(x, y, z, nz=0.0, ny=0.0):
    """Dorsal hand/wrist skin in the A-pose: the back of the hand faces +Y."""
    ax = abs(x)
    if not (0.530 < ax < 0.750 and 0.930 < z < 1.160) or ny <= 0.10:
        return 0.0, None, 0.0
    w = _smooth(0.545, 0.595, ax) * (1.0 - _smooth(0.705, 0.742, ax))
    w *= _smooth(0.940, 0.982, z) * (1.0 - _smooth(1.125, 1.155, z))
    w *= _smooth(0.10, 0.42, ny)
    w *= _smooth(-0.030, 0.010, y)
    if w <= 0.0:
        return 0.0, None, 0.0
    sign = 1.0 if x >= 0.0 else -1.0
    return w, (sign * 0.62, -0.06, -0.78), 0.86


def _dorsal_foot_field(x, y, z, nz=0.0, ny=0.0):
    """Full dorsal instep/forefoot coat from ankle crease to the toe bases."""
    ax = abs(x)
    if not (0.028 < ax < 0.178 and 0.005 < z < 0.168 and -0.192 < y < 0.082) or nz <= 0.08:
        return 0.0, None, 0.0
    w = _smooth(0.005, 0.024, z) * (1.0 - _smooth(0.132, 0.162, z))
    w *= _smooth(0.08, 0.32, nz)
    # Cover the forefoot up to the toe bases instead of stopping mid-instep.
    w *= _smooth(-0.192, -0.162, y)
    w *= _smooth(0.030, 0.050, ax) * (1.0 - _smooth(0.160, 0.178, ax))
    # Slightly thinner over the heel/ankle transition where the leg coat takes over.
    w *= 1.0 - 0.35 * _smooth(0.040, 0.080, y)
    if w <= 0.0:
        return 0.0, None, 0.0
    sign = 1.0 if x >= 0.0 else -1.0
    return w, (sign * 0.10, -0.84, -0.25), 0.82


def _glute_field(x, y, z, nz=0.0, ny=0.0):
    """Posterior glute skin (cheeks, upper cleft, infragluteal transition)."""
    ax = abs(x)
    if ax > 0.185 or z < 0.815 or z > 1.085 or y < 0.010:
        return 0.0, None, 0.0
    w = _smooth(0.012, 0.060, y)
    w *= _smooth(0.825, 0.885, z) * (1.0 - _smooth(1.040, 1.080, z))
    w *= 1.0 - _smooth(0.150, 0.182, ax)
    if w <= 0.0:
        return 0.0, None, 0.0
    # Cheeks carry the full coat; inside the natal cleft it thins naturally.
    w *= 0.55 + 0.45 * _smooth(0.012, 0.060, ax)
    sign = 1.0 if x >= 0.0 else -1.0
    fx = sign * (0.10 + 0.06 * _smooth(0.06, 0.14, ax))
    flow = (fx, 0.08, -1.0)
    ls = 0.86 + 0.10 * _smooth(0.86, 0.98, z)
    return w, flow, ls


REGION_SPECS = (
    # name, density key, field, (len_min, len_max, len_mode) metres, tone opacity scale
    ("legs", "leg_density", _leg_field, (0.0048, 0.0145, 0.0092), 1.00),
    ("arms", "arm_density", _arm_field, (0.0038, 0.0115, 0.0072), 0.90),
    ("chest", "chest_density", _chest_field, (0.0030, 0.0075, 0.0046), 0.84),
    ("hand", "dorsal_density", _dorsal_hand_field, (0.0034, 0.0084, 0.0056), 0.90),
    ("foot", "dorsal_density", _dorsal_foot_field, (0.0032, 0.0080, 0.0052), 0.92),
    ("glutes", "glute_density", _glute_field, (0.0046, 0.0115, 0.0078), 0.92),
)


def _tone_palette(rgb):
    return [tuple(int(round(min(180.0, c * f))) for c in rgb) for f in TONE_FACTORS]


def _stroke_layers(base: np.ndarray, mask: np.ndarray, mesh, avatar: str, slot: str,
                   profile: dict, report: dict) -> np.ndarray:
    pos, nor, uv, tris = mesh
    H, W = mask.shape
    p0, p1, p2 = pos[tris[:, 0]], pos[tris[:, 1]], pos[tris[:, 2]]
    n0, n1, n2 = nor[tris[:, 0]], nor[tris[:, 1]], nor[tris[:, 2]]
    u0, u1, u2 = uv[tris[:, 0]], uv[tris[:, 1]], uv[tris[:, 2]]
    e1 = p1 - p0
    e2 = p2 - p0
    cross = np.cross(e1, e2)
    areas = 0.5 * np.linalg.norm(cross, axis=1)
    cen = (p0 + p1 + p2) / 3.0
    ncen = n0 + n1 + n2
    ncen /= np.maximum(np.linalg.norm(ncen, axis=1, keepdims=True), 1e-12)
    du1 = u1[:, 0] - u0[:, 0]
    dv1 = u1[:, 1] - u0[:, 1]
    du2 = u2[:, 0] - u0[:, 0]
    dv2 = u2[:, 1] - u0[:, 1]
    det = du1 * dv2 - du2 * dv1
    valid = (areas > 1e-11) & (np.abs(det) > 1e-13)
    safe_det = np.where(valid, det, 1.0)
    # dpdu/dpdv columns are (N,3)
    dpdu = (e1 * dv2[:, None] - e2 * dv1[:, None]) / safe_det[:, None]
    dpdv = (-e1 * du2[:, None] + e2 * du1[:, None]) / safe_det[:, None]
    m00 = np.einsum("ij,ij->i", dpdu, dpdu)
    m01 = np.einsum("ij,ij->i", dpdu, dpdv)
    m11 = np.einsum("ij,ij->i", dpdv, dpdv)
    mdet = m00 * m11 - m01 * m01
    valid &= mdet > 1e-14
    mdet_safe = np.where(valid, mdet, 1.0)
    im00 = m11 / mdet_safe
    im01 = -m01 / mdet_safe
    im11 = m00 / mdet_safe
    tp = np.sqrt(np.maximum(0.0, np.abs(det) * W * H / (2.0 * np.maximum(areas, 1e-12))))

    # barycentric probes used to estimate valid-skin coverage per triangle
    probes = ((1 / 3, 1 / 3, 1 / 3), (0.62, 0.19, 0.19), (0.19, 0.62, 0.19),
              (0.19, 0.19, 0.62), (0.45, 0.45, 0.10), (0.10, 0.45, 0.45), (0.45, 0.10, 0.45))
    probe_uv = [u0 * a + u1 * b + u2 * c for a, b, c in probes]
    probe_xy = [((uvp[:, 0] % 1.0) * W).astype(np.int64) % W for uvp in probe_uv]
    probe_yy = [((uvp[:, 1] % 1.0) * H).astype(np.int64) % H for uvp in probe_uv]

    def mask_at(u, v):
        col = int((u % 1.0) * W) % W
        row = int((v % 1.0) * H) % H
        return bool(mask[row, col])

    tones = _tone_palette(profile["rgb"])
    layers = [Image.new("L", (W * SS, H * SS), 0) for _ in range(3)]
    draws = [ImageDraw.Draw(layer) for layer in layers]
    rng = random.Random(_seed(avatar, slot, "groom"))
    counts = {}

    for rname, dens_key, field, (lmin, lmax, lmode), op_scale in REGION_SPECS:
        if dens_key == "dorsal_density" and avatar not in DORSAL_AVATARS:
            continue
        if dens_key == "glute_density" and avatar not in GLUTE_AVATARS:
            continue
        if rname == "hand":
            density = profile.get("hand_density", DORSAL_HAND_DENSITY)
        elif rname == "foot":
            density = profile.get("foot_density", DORSAL_FOOT_DENSITY)
        else:
            density = profile.get(dens_key, 0.0)
        if rname in ("hand", "foot") and avatar not in DORSAL_AVATARS:
            density = 0.0
        # Dorsal feet are viewed nearly tangentially in full-body/WebGL views:
        # use a denser, longer and slightly wider guard-hair pass so the coat
        # remains visible after mipmapping instead of dissolving into the skin.
        is_foot = rname == "foot"
        if is_foot:
            density *= 2.85
        if density <= 0.0:
            continue
        region_count = 0
        region_rej = 0
        # Evaluate the anatomical field on every triangle centroid.
        cand = []
        for ti in range(len(tris)):
            if not valid[ti]:
                continue
            c = cen[ti]
            nc = ncen[ti]
            w, flow, ls = field(float(c[0]), float(c[1]), float(c[2]), float(nc[2]), float(nc[1]))
            if w <= 0.015 or flow is None:
                continue
            cand.append((ti, w, flow, ls))
        for ti, w_c, _flow_c, _ls_c in cand:
            # Estimate how much of this UV triangle is eligible skin.
            ok = 0
            for k in range(len(probes)):
                r = int(probe_yy[k][ti])
                cc = int(probe_xy[k][ti])
                if mask[r, cc]:
                    ok += 1
            if ok == 0:
                continue
            cov = ok / len(probes)
            expected = float(areas[ti]) * density * w_c * cov
            n = int(expected)
            if rng.random() < (expected - n):
                n += 1
            if n <= 0:
                continue
            c0, c1, c2 = p0[ti], p1[ti], p2[ti]
            nn0, nn1, nn2 = n0[ti], n1[ti], n2[ti]
            uu0, uu1, uu2 = u0[ti], u1[ti], u2[ti]
            a_e1, a_e2 = e1[ti], e2[ti]
            ddu, ddv = dpdu[ti], dpdv[ti]
            i00, i01, i11 = float(im00[ti]), float(im01[ti]), float(im11[ti])
            texel = float(tp[ti])
            for _ in range(n):
                chosen = None
                for _attempt in range(4):
                    r1, r2 = rng.random(), rng.random()
                    if r1 + r2 > 1.0:
                        r1, r2 = 1.0 - r1, 1.0 - r2
                    b0, b1, b2 = 1.0 - r1 - r2, r1, r2
                    p = c0 * b0 + c1 * b1 + c2 * b2
                    nv = nn0 * b0 + nn1 * b1 + nn2 * b2
                    w_p, flow, ls = field(float(p[0]), float(p[1]), float(p[2]), float(nv[2]), float(nv[1]))
                    if w_p <= 0.008 or flow is None:
                        continue
                    if rng.random() > min(1.0, w_p / max(w_c, 1e-6)):
                        continue
                    uvp = uu0 * b0 + uu1 * b1 + uu2 * b2
                    if not mask_at(float(uvp[0]), float(uvp[1])):
                        region_rej += 1
                        continue
                    chosen = (p, uvp, flow, ls)
                    break
                if chosen is None:
                    continue
                _p, uvp, flow, ls = chosen
                fx, fy, fz = flow
                gx = ddu[0] * fx + ddu[1] * fy + ddu[2] * fz
                gy = ddv[0] * fx + ddv[1] * fy + ddv[2] * fz
                du = (i00 * gx + i01 * gy) * W
                dv = (i01 * gx + i11 * gy) * H
                ln = math.hypot(du, dv)
                if ln < 1e-9:
                    continue
                du /= ln
                dv /= ln
                # natural individual direction jitter
                ang = rng.gauss(0.0, 0.13)
                ca, sa = math.cos(ang), math.sin(ang)
                du2, dv2 = du * ca - dv * sa, du * sa + dv * ca
                length_m = rng.triangular(lmin, lmax, lmode) * profile["length"] * ls
                if is_foot:
                    length_m *= 1.85
                lpix = max(1.6, min(24.0, length_m * texel))
                if is_foot:
                    alpha = rng.uniform(0.34, 0.64) * profile["opacity"] * max(op_scale, 0.96)
                else:
                    alpha = rng.uniform(0.16, 0.42) * profile["opacity"] * op_scale
                intensity = int(round(alpha * 255.0))
                if intensity < 2:
                    continue
                tone_i = rng.choices((0, 1, 2), weights=TONE_WEIGHTS)[0]
                # very subtle tone opacity variation so darker strands do not dominate
                if tone_i == 0:
                    intensity = int(intensity * 0.92)
                elif tone_i == 2:
                    intensity = int(intensity * 0.88)
                if intensity < 2:
                    continue
                w_base = rng.uniform(0.52, 1.02) * profile["width"]
                if is_foot:
                    w_base *= 1.65
                w_ss = 1 if w_base < 0.76 else (2 if w_base < 1.24 else 3)
                if rng.random() < 0.58:
                    w_ss = max(1, w_ss - 1)
                if is_foot:
                    w_ss = max(2, w_ss)
                bend = rng.gauss(0.0, 0.16) * profile["curl"]
                phase = rng.uniform(0.0, 2.0 * math.pi)
                wave = rng.uniform(-0.10, 0.10) * profile["curl"]
                x0 = float(uvp[0]) * W
                y0 = float(uvp[1]) * H
                # UV wrap is not crossed by single islands; keep strokes clipped by PIL.
                perp_u, perp_v = -dv2, du2
                pts = []
                for t in (0.0, 0.25, 0.5, 0.75, 1.0):
                    k = bend * math.sin(math.pi * t) * 0.52 + wave * math.sin(2.0 * math.pi * t * 1.35 + phase) * 0.30
                    px = x0 + du2 * lpix * t + perp_u * (k * lpix)
                    py = y0 + dv2 * lpix * t + perp_v * (k * lpix)
                    pts.append((px * SS, py * SS))
                draw = draws[tone_i]
                if w_ss <= 1:
                    draw.line(pts, fill=intensity, width=1, joint="curve")
                else:
                    widths = [max(1, w_ss - 1), w_ss, w_ss, max(1, w_ss - 1)]
                    for k in range(4):
                        draw.line((pts[k], pts[k + 1]), fill=intensity, width=widths[k])
                region_count += 1
        counts[rname] = region_count
        print(f"HAIR66 {avatar}/{slot}/{rname}: {region_count} strokes (rejected {region_rej})", flush=True)

    out = base.astype(np.float32).copy()
    rgb = out[..., :3]
    for t_i in range(3):
        a = np.asarray(layers[t_i].resize((W, H), Image.LANCZOS), dtype=np.float32) / 255.0
        a *= mask.astype(np.float32)
        if not np.any(a > 0.002):
            continue
        tone = np.asarray(tones[t_i], dtype=np.float32)[None, None, :]
        rgb = rgb * (1.0 - a[..., None]) + tone * a[..., None]
    out[..., :3] = np.clip(rgb, 0.0, 255.0)
    report.update({"strokes": counts, "tones": tones})
    return np.clip(out, 0, 255).astype(np.uint8)


def _basis_glans_cleaned(avatar: str, base: np.ndarray) -> np.ndarray:
    """Re-run v65's narrow Basis glans-strip cleanup on the clean base."""
    if avatar not in GLANS_BOX:
        return base
    import avatar_v65_finish as v65
    out = base.copy()
    out[..., :3] = v65._clean_glans(out[..., :3], GLANS_BOX[avatar])
    return out


def _apply_post_cleanup(out: np.ndarray, avatar: str, slot: str, final_cache: dict,
                        glans_base: np.ndarray | None) -> np.ndarray:
    """Restore approved small non-hair repair ROIs after the hair composite."""
    out = out.copy()
    if slot == "basis" and glans_base is not None and avatar in GLANS_BOX:
        x0, y0, x1, y1 = GLANS_BOX[avatar]
        out[y0:y1, x0:x1] = glans_base[y0:y1, x0:x1]
    for x0, y0, x1, y1 in _clean_boxes(avatar, slot):
        out[y0:y1, x0:x1] = final_cache[avatar][slot][y0:y1, x0:x1]
    return out


def _eligible_mask(base: np.ndarray, nude_rgb: np.ndarray | None, slot: str):
    rgb = base[..., :3]
    skin = ms.strict_skin_mask(rgb) & (base[..., 3] > 0)
    if nude_rgb is not None and slot in ("alltag", "sport"):
        diff = np.abs(rgb.astype(np.int16) - nude_rgb[..., :3].astype(np.int16)).max(axis=2)
        skin &= diff <= 26
    return skin


# Mark's approved v52 skin grade (warm skin retouch + z-matched leg tone).
# The 1D LUT per channel maps the standard warm grade onto that approved
# skin look; only skin texels are touched, so clothing/face hair stay intact.
MARK_SKIN_LUT = (
    (0.5520230839713279, -3.213164297931509, 11.104883963482063,
     -12.019311962414847, 4.35858210024345),
    (0.031233432828852492, 0.1371350595283616, 4.108840797885151,
     -6.746049460228392, 3.3860995156176896),
    (0.12842817130506828, -1.498252126489751, 12.317887642901288,
     -21.838392799209252, 12.746362279937687),
)


def _mark_legacy_grade(arr: np.ndarray, mesh) -> np.ndarray:
    """Reapply Mark's approved skin tone + z-matched leg lightening."""
    from PIL import ImageDraw as _ImageDraw
    out = arr.astype(np.float32).copy()
    rgb = out[..., :3]
    skin = ms.strict_skin_mask(np.clip(rgb, 0, 255).astype(np.uint8)) & (out[..., 3] > 0)
    xn = np.clip(rgb / 255.0, 0.0, 1.0)
    for c, coef in enumerate(MARK_SKIN_LUT):
        val = np.zeros_like(xn[..., c])
        for a in reversed(coef):
            val = val * xn[..., c] + a
        rgb[..., c] = np.where(skin, np.clip(val, 0.0, 1.0) * 255.0, rgb[..., c])
    # Rasterise per-texel rest height z from the body mesh for the leg tone.
    pos, _nor, uv, tris = mesh
    H, W = out.shape[:2]
    zm_img = Image.new("I", (W, H), 0)
    zd = _ImageDraw.Draw(zm_img)
    cen = (pos[tris[:, 0]] + pos[tris[:, 1]] + pos[tris[:, 2]]) / 3.0
    for i, tri in enumerate(tris):
        zval = int(round(float(cen[i, 2]) * 1000))
        if zval <= 0:
            continue
        pts = [(float(uv[j, 0]) * W, float(uv[j, 1]) * H) for j in tri]
        zd.polygon(pts, fill=zval)
    zmap = np.asarray(zm_img).astype(np.float32) / 1000.0
    zmap[zmap == 0] = np.nan
    skin2 = ms.strict_skin_mask(np.clip(rgb, 0, 255).astype(np.uint8)) & (out[..., 3] > 0)
    tm = skin2 & (zmap >= 1.05) & (zmap <= 1.5)
    legzone = (zmap >= 0.042) & (zmap <= 0.93) & np.isfinite(zmap)
    lm = skin2 & legzone
    if tm.any() and lm.any():
        target = rgb[tm].mean(axis=0) * 0.97
        gain = np.clip(target / np.maximum(rgb[lm].mean(axis=0), 1.0), 1.0, 1.62)
        # One smooth per-channel gain across the exposed leg prevents UV/bone
        # height seams over knee/ankle and leaves the feet un-lightened (no
        # polygonal bright patch on the instep/foot).
        finite = np.isfinite(zmap)
        w = np.zeros_like(zmap)
        t = np.clip((zmap[finite] - 0.045) / 0.090, 0.0, 1.0)
        t = t * t * (3.0 - 2.0 * t)
        z_hi = zmap[finite]
        u = np.clip((z_hi - 0.900) / 0.070, 0.0, 1.0)
        w[finite] = t * (1.0 - u * u * (3.0 - 2.0 * u))
        zone = finite & skin2 & (w > 1e-4)
        gain_eff = 1.0 + (gain[None, None, :] - 1.0) * w[..., None]
        rgb[zone] = np.clip(rgb[zone] * gain_eff[zone], 0, 255)
    out[..., :3] = np.clip(rgb, 0, 255)
    return out.astype(np.uint8)


def build_textures(work: Path, avatars=None) -> None:
    work = Path(work)
    atlas_dir = work / "atlas"
    atlas_dir.mkdir(parents=True, exist_ok=True)
    avatars = list(avatars or AVATARS)
    # Approved atlas = source of small non-hair repair ROIs only.  The default
    # is the current runtime asset directory; HAIR66_REFERENCE_DIR allows a
    # reproducible rebuild against a pinned reference release.
    ref_dir = Path(os.environ.get("HAIR66_REFERENCE_DIR") or (ROOT / "assets/avatar3d"))
    final_cache = {av: {slot: _atlas_from_glb(ref_dir / f"{av}_{slot}.glb")
                        for slot in SLOTS} for av in avatars}
    report = {}
    for av in avatars:
        profile = PROFILES[av]
        clean = {}
        for slot in SLOTS:
            if slot == "basis" and av == "matthias_schweighoefer":
                continue
            clean[slot] = _build_clean_base(av, slot, final_cache)
        if av == "mark_phillips":
            clean["nude"] = _mark_legacy_grade(
                clean["nude"], _mesh_from_glb(ROOT / "assets/avatar3d/mark_phillips_nude.glb"))
        nude_ref = clean.get("nude")
        report[av] = {}
        for slot in ("basis", "alltag", "sport", "nude"):
            if slot == "basis" and av == "matthias_schweighoefer":
                continue
            base = clean[slot]
            glans_base = None
            if slot == "basis" and av in GLANS_BOX:
                glans_base = _basis_glans_cleaned(av, base)
                base = glans_base.copy()
            glb = ROOT / f"assets/avatar3d/{av}_{slot}.glb"
            mesh = _mesh_from_glb(glb)
            if av == "mark_phillips" and slot in ("alltag", "sport"):
                base = _mark_legacy_grade(base, mesh)
            ref = nude_ref if slot in ("alltag", "sport") else None
            mask = _eligible_mask(base, ref, slot)
            info = {"mask_pixels": int(mask.sum())}
            out = _stroke_layers(base, mask, mesh, av, slot, profile, info)
            out = _apply_post_cleanup(out, av, slot, final_cache, glans_base)
            Image.fromarray(out, "RGBA").save(atlas_dir / f"{av}_{slot}.png", optimize=False)
            report[av][slot] = info
            print(f"HAIR66_SAVED {av}/{slot} -> {atlas_dir / f'{av}_{slot}.png'}", flush=True)
        # Matthias Basis uses the cleaned Nude body atlas with a separate penis material.
        if av == "matthias_schweighoefer":
            Image.open(atlas_dir / f"{av}_nude.png").convert("RGBA").save(atlas_dir / f"{av}_basis.png")
            report[av]["basis"] = {"copy_of": "nude"}
    (work / "hair_v66_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print("HAIR66_BUILD_DONE", work, flush=True)


# ---------------------------------------------------------------------------
# Blender apply stage: replace diffuse atlases, remove 3D leg tubes, keep axilla
# ---------------------------------------------------------------------------
def _apply_to_master(avatar: str, work: Path, write: bool) -> dict:
    import bpy
    from avatar_outfits import available_outfits
    from avatar_rig import rest_pair
    from avatar_universal_finish import diffuse_nodes, replace_diffuse

    master = _master_path(avatar)
    if not master.is_file():
        raise FileNotFoundError(master)
    atlas_dir = Path(work) / "atlas"
    bpy.ops.wm.open_mainfile(filepath=str(master), load_ui=False, use_scripts=False)
    body, armature = rest_pair(bpy.context.scene)
    variants = {o.get("visible_outfit_variant"): o for o in armature.children
                if o.type == "MESH" and o.get("visible_outfit_variant")}

    removed = 0
    for obj in list(bpy.context.scene.objects):
        if obj.type == "MESH" and (obj.get("avatar_leg_hair_variant") or "_LegHair_" in obj.name):
            bpy.data.objects.remove(obj, do_unlink=True)
            removed += 1
    # Purge orphaned leg-hair meshes/materials so they are not exported.
    for mesh in list(bpy.data.meshes):
        if mesh.users == 0 and "LegHair" in mesh.name:
            bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        if mat.users == 0 and "Beinhaar 3D" in mat.name:
            bpy.data.materials.remove(mat)
    armature["leg_hair3d"] = "v66_texture_groom"
    for slot in available_outfits(armature):
        obj = body if slot == "basis" else variants.get(slot)
        if obj is None:
            continue
        png = atlas_dir / f"{avatar}_{slot}.png"
        if not png.is_file():
            raise FileNotFoundError(png)
        mats = [m for m in obj.data.materials if m and "penis" not in m.name.lower()]
        # Prefer the material that actually owns a diffuse node.
        target = None
        for m in mats:
            if len(diffuse_nodes(m)) == 1:
                target = m
                break
        if target is None:
            raise ValueError(f"No diffuse skin material on {avatar}/{slot}")
        old_name, size = replace_diffuse(target, png)
        print(f"HAIR66_ATLAS {avatar}/{slot}: {target.name} <- {png.name} ({old_name})", flush=True)
    # Axilla groom: keep the existing mesh/weights, but avoid double-sided
    # overdraw, thin the lock tubes (24 vertices/lock, 6 rings x 4 sides) and
    # brighten the matte material to match the fine texture hair palette.
    thinned = 0
    for obj in bpy.context.scene.objects:
        if obj.type != "MESH" or not obj.get("avatar_hair_variant") or obj.get("hair66_refined"):
            continue
        me = obj.data
        n = len(me.vertices)
        if n % 24 != 0:
            raise ValueError(f"Unexpected axilla hair layout: {obj.name} has {n} vertices")
        import numpy as _np
        co = _np.empty(n * 3, dtype=_np.float32)
        me.vertices.foreach_get("co", co)
        arr = co.reshape(-1, 6, 4, 3)
        centers = arr.mean(axis=2, keepdims=True)
        arr[:] = centers + (arr - centers) * 0.72
        me.vertices.foreach_set("co", co)
        me.update()
        obj["hair66_refined"] = True
        thinned += 1
    for mat in bpy.data.materials:
        if mat.name and "Achselhaar 3D" in mat.name:
            mat.use_backface_culling = True
            bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None) if mat.use_nodes else None
            if bsdf is not None:
                if not mat.get("hair66_refined"):
                    col = bsdf.inputs["Base Color"].default_value
                    bsdf.inputs["Base Color"].default_value = (
                        min(0.30, col[0] * 1.85), min(0.30, col[1] * 1.85),
                        min(0.30, col[2] * 1.85), col[3])
                    mat.diffuse_color = bsdf.inputs["Base Color"].default_value
                    mat["hair66_refined"] = True
                bsdf.inputs["Roughness"].default_value = 0.88
                if "Specular IOR Level" in bsdf.inputs:
                    bsdf.inputs["Specular IOR Level"].default_value = 0.18
    bpy.context.preferences.filepaths.save_version = 0
    if write:
        bpy.ops.wm.save_as_mainfile(filepath=str(master), check_existing=False)
        print(f"HAIR66_APPLIED {avatar} -> {master}", flush=True)
    return {"master": str(master), "removed_leg_hair_objects": removed}


def apply_masters(work: Path, avatars=None, write: bool = False) -> None:
    import bpy  # noqa: F401  (only available inside Blender)
    work = Path(work)
    report = {}
    for av in (avatars or AVATARS):
        report[av] = _apply_to_master(av, work, write)
    (work / "apply_v66_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print("HAIR66_APPLY_DONE", work, flush=True)


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--build", type=Path, help="build atlases into WORK/atlas (venv Python)")
    ap.add_argument("--apply", type=Path, help="apply WORK/atlas to canonical masters (Blender)")
    ap.add_argument("--avatar", action="append", choices=list(AVATARS))
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args(argv)
    if args.build:
        build_textures(args.build, args.avatar)
    if args.apply:
        apply_masters(args.apply, args.avatar, args.write)
    if not args.build and not args.apply:
        ap.error("choose --build or --apply")


if __name__ == "__main__":
    main()

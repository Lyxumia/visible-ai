#!/usr/bin/env python3
"""Derive the MATEO VIEW texture set from installed MPFB2/MakeHuman assets (TEX2 revision).

Improved over the v1 derivation:
  * skin tone: warm golden-olive Mediterranean (less saturated / less orange than v1),
    with subtle multi-scale mottling so the albedo is not flat under the warm key light.
  * roughness: T-zone (forehead/nose) slightly glossier, cheeks/body matte, driven by
    the same UV face masks as the colour work (no baked light, mobile-friendly 1024).
  * stubble: sparse, density-modulated 3-day beard (moustache/chin dense, cheek/sideburn
    soft, neck/ear clean, lips excluded) built from individual hairs instead of a dark wash.
  * body hair: direction-aware hairs following limb flow (forearm/upper arm/thigh/calf),
    a dense armpit tuft and sparse chest hair, rasterized from body_hair_map.json
    (exported by tools/export_body_hair_map.py) so density/length/tone vary per region.
  * fabrics: warm-white ribbed tank and cream twill shorts with softer, lower-contrast weave.

Outputs (into OUT, default assets/mpfb_textures/):
  skin_tan.png (2048 base), skin_tan_hairy.png (1024 final), skin_roughness.png (1024),
  skin_hair_mask.png (2048, regenerated from body_hair_map.json),
  eyebrow_dark.png, eyes_brown.png, hair_strands.png, tank_white.png, tank_normal.png,
  shorts_cream.png, shorts_normal.png, mouth_interior.png.

No reference pixels are copied into any texture or photo-mask.
"""
from __future__ import annotations

import json
import math
import os
import shutil
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(os.environ.get("MPFB_ROOT", Path(__file__).resolve().parent.parent))
OUT = Path(os.environ.get("MPFB_TEX_OUT", ROOT / "assets" / "mpfb_textures"))
DEBUG_DIR = ROOT / "work" / "texture_debug"
DATA = Path(os.path.expanduser("~/Library/Application Support/Blender/5.3/extensions/.user/user_default/mpfb/data"))
BODY_HAIR_MAP = Path(os.environ.get("MPFB_BODY_HAIR_MAP", ROOT / "tools" / "body_hair_map.json"))
REFERENCE_FACE = Path(os.environ.get("MATEO_FACE_REF", ROOT.parent / "assets" / "avatar" / "mateo_v2" / "face_master.png"))


def load_rgba(path: Path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGBA")).astype(np.float32)


def save_rgb(a: np.ndarray, name: str):
    Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGB").save(OUT / name, optimize=True)


def save_rgba(a: np.ndarray, name: str):
    Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA").save(OUT / name, optimize=True)


def save_l(a: np.ndarray, name: str):
    Image.fromarray(np.clip(a * 255.0, 0, 255).astype(np.uint8), "L").save(OUT / name, optimize=True)


def rgb2hsv(rgb):
    u = np.clip(rgb, 0, 255).astype(np.uint8)
    hsv = cv2.cvtColor(u, cv2.COLOR_RGB2HSV).astype(np.float32)
    return hsv[..., 0] * 2.0, hsv[..., 1] / 255.0, hsv[..., 2] / 255.0


def hsv2rgb(H, S, V):
    hsv = np.stack([np.mod(H, 360.0) / 2.0, np.clip(S, 0, 1) * 255.0, np.clip(V, 0, 1) * 255.0], -1).astype(np.uint8)
    return cv2.cvtColor(hsv, cv2.COLOR_HSV2RGB).astype(np.float32)


def smooth_noise(size: int, sigma: float, seed: int) -> np.ndarray:
    r = np.random.default_rng(seed)
    white = r.standard_normal((size, size)).astype(np.float32)
    fy = np.fft.fftfreq(size)[:, None]
    fx = np.fft.fftfreq(size)[None, :]
    filt = np.exp(-2.0 * (math.pi * sigma) ** 2 * (fx * fx + fy * fy))
    n = np.real(np.fft.ifft2(np.fft.fft2(white) * filt)).astype(np.float32)
    n -= n.mean()
    n /= (np.abs(n).max() + 1e-6)
    return n


def normal_from_height(height: np.ndarray, strength: float) -> np.ndarray:
    h = cv2.GaussianBlur(height.astype(np.float32), (0, 0), 0.7)
    gx = cv2.Sobel(h, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(h, cv2.CV_32F, 0, 1, ksize=3)
    nx = -gx * strength
    ny = gy * strength
    nz = np.ones_like(nx)
    n = np.stack([nx, ny, nz], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return (n * 0.5 + 0.5) * 255.0


def _smoothstep(x, a, b):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _poly_fill(mask: np.ndarray, uv, value: float, W: int, H: int):
    pts = np.array([[u * W, (1.0 - v) * H] for u, v in uv], np.float32)
    cv2.fillPoly(mask, [np.round(pts * 8).astype(np.int32)], float(value), lineType=cv2.LINE_AA, shift=3)


def _fill_weight(mask: np.ndarray, uv, value: float, W: int, H: int):
    if value <= 0.005:
        return
    tmp = np.zeros_like(mask)
    _poly_fill(tmp, uv, value, W, H)
    np.maximum(mask, tmp, out=mask)


# --------------------------------------------------------------------------- skin
def make_skin():
    src = load_rgba(DATA / "skins/young_caucasian_male/young_lightskinned_male_diffuse.png")[..., :3]
    H, S, V = rgb2hsv(src)
    mH, mS, mV = np.median(H), np.median(S), np.median(V)
    # warm golden-olive Mediterranean tan (master reference read conceptually).
    # v1 used (28, 0.60, 0.67): too saturated/orange -> reads flat+orange under the
    # warm key light. Less saturation + a nudge toward olive keeps warmth without grey.
    tH, tS, tV = 30.2, 0.48, 0.655
    H2 = (H + (tH - mH)) % 360.0
    S2 = np.clip(S * (tS / mS), 0, 1)
    V2 = np.clip(V + (tV - mV), 0, 1)
    rgb = hsv2rgb(H2, S2, V2)
    # subtle multi-scale mottling (pore/plump-scale) so the albedo is not a flat wash
    size = rgb.shape[0]
    n1 = smooth_noise(size, 1.6, 11)
    n2 = smooth_noise(size, 6.0, 12)
    n3 = smooth_noise(size, 32.0, 13)
    Hh, Sh, Vh = rgb2hsv(rgb)
    Vh = np.clip(Vh + 0.016 * n1 + 0.010 * n2 + 0.006 * n3, 0, 1)
    Sh = np.clip(Sh + 0.014 * n2 - 0.006 * n3, 0, 1)
    rgb = hsv2rgb(Hh, Sh, Vh)
    save_rgb(rgb, "skin_tan.png")


def build_face_masks(W: int = 2048, H: int = 2048):
    """Rasterise soft facial zones in UV space from head_uv_polys.json (world coords -> polygons)."""
    polys_path = ROOT / "tools" / "head_uv_polys.json"
    if not polys_path.is_file():
        return None
    polys = json.loads(polys_path.read_text())["polys"]
    names = [
        "lip", "lip_line", "moustache", "chin_jaw", "sideburn", "cheek_stubble",
        "lash_upper", "lash_lower", "eye_crease", "under_eye",
        "cheek_warm", "nose_warm", "forehead_soft",
    ]
    masks = {n: np.zeros((H, W), np.float32) for n in names}
    ECX, ECZ = 0.0336, 1.7365
    for p in polys:
        x, y, z = p["c"]
        nx, ny, nz = p["n"]
        uv = p["uv"]
        ax = abs(x)
        front = ny < -0.06 and y < -0.015
        if front:
            # --- lips: soft superellipse around the mouth opening
            d_lip = math.sqrt((ax / 0.0385) ** 2 + ((z - 1.6630) / 0.0160) ** 2)
            if y < -0.118 and ax < 0.065 and 1.625 < z < 1.695:
                wl = 1.0 - float(_smoothstep(d_lip, 0.84, 1.05))
                _fill_weight(masks["lip"], uv, wl, W, H)
                seam_z = 1.6645 - 0.0030 * (ax / 0.038) ** 2
                lw = math.exp(-0.5 * ((z - seam_z) / 0.0018) ** 2) * float(1.0 - _smoothstep(ax, 0.036, 0.041)) if y < -0.135 else 0.0
                _fill_weight(masks["lip_line"], uv, lw, W, H)
            lip_excl = 1.0 - float(_smoothstep(d_lip, 0.92, 1.12)) if y < -0.118 else 0.0
            # --- moustache: band above the upper lip, below the nose base, sparse centre
            if 1.665 < z < 1.690 and ax < 0.046 and y < -0.11:
                wz = float(_smoothstep(z, 1.669, 1.674) * (1.0 - _smoothstep(z, 1.680, 1.6845)))
                wx = float(_smoothstep(ax, 0.0002, 0.0028) * (1.0 - _smoothstep(ax, 0.029, 0.039)))
                wm = wz * wx * (1.0 - lip_excl) * 0.98
                _fill_weight(masks["moustache"], uv, wm, W, H)
            # --- chin + jaw beard: front chin/jaw only (never the neck under/behind the jaw)
            if 1.604 < z < 1.700 and ax < 0.085 and y < -0.02:
                if z < 1.642:
                    front_ok = (y < -0.105) and (ax < 0.048) and (ny < -0.08)
                else:
                    front_ok = (y < -0.075) and (ny < -0.08) and (nz > -0.45)
                if front_ok:
                    top0 = 1.642 + 0.40 * ax
                    wz = float(_smoothstep(z, 1.611, 1.623) * (1.0 - _smoothstep(z, top0, top0 + 0.026)))
                    wx = float(1.0 - _smoothstep(ax, 0.052, 0.074))
                    wc = wz * wx * (1.0 - lip_excl) * 0.88
                    _fill_weight(masks["chin_jaw"], uv, wc, W, H)
            # --- short sideburns in front of the ears (above jaw/neck, not on the ear lobe)
            if 1.665 < z < 1.738 and 0.058 < ax < 0.092 and -0.108 < y < -0.018:
                wz = float(_smoothstep(z, 1.668, 1.684) * (1.0 - _smoothstep(z, 1.710, 1.734)))
                wx = float(_smoothstep(ax, 0.058, 0.067) * (1.0 - _smoothstep(ax, 0.078, 0.090)))
                wy = float(_smoothstep(y, -0.108, -0.088) * (1.0 - _smoothstep(y, -0.045, -0.026)))
                _fill_weight(masks["sideburn"], uv, wz * wx * wy * 0.55, W, H)
            # --- light cheek stubble: soft, sparse band between jaw and cheekbone,
            #     fading well below the cheekbone so the upper cheek stays clean
            if 1.655 < z < 1.725 and ax < 0.090 and y < -0.045:
                wcheek = float(_smoothstep(z, 1.655, 1.680) * (1.0 - _smoothstep(z, 1.688, 1.720)))
                wcheek *= float(_smoothstep(ax, 0.006, 0.016))
                _fill_weight(masks["cheek_stubble"], uv, wcheek * 0.30, W, H)
            # --- eye rim / lash line / crease / under-eye
            if 1.708 < z < 1.772 and 0.006 < ax < 0.062 and y < -0.095:
                dx = ax - ECX
                dz = z - ECZ
                d = math.sqrt((dx / 0.0126) ** 2 + (dz / 0.0045) ** 2)
                ring = float(_smoothstep(d, 0.90, 1.08) * (1.0 - _smoothstep(d, 1.45, 2.00)))
                xfall = float(1.0 - _smoothstep(abs(dx), 0.014, 0.020))
                upper = float(_smoothstep(dz, -0.0004, 0.0014))
                _fill_weight(masks["lash_upper"], uv, ring * upper * float(_smoothstep(dx, -0.006, 0.002) * 0.4 + 0.6), W, H)
                _fill_weight(masks["lash_lower"], uv, ring * (1.0 - upper) * 0.7, W, H)
                g_crease = math.exp(-0.5 * ((dz - 0.0095) / 0.0018) ** 2) * xfall
                _fill_weight(masks["eye_crease"], uv, g_crease, W, H)
                g_under = math.exp(-0.5 * ((dz + 0.0072) / 0.0030) ** 2) * xfall
                _fill_weight(masks["under_eye"], uv, g_under, W, H)
            # --- subtle warm colour zones: cheekbones, nose tip, forehead
            w_cheek = math.exp(-0.5 * (((ax - 0.050) / 0.020) ** 2 + ((z - 1.703) / 0.020) ** 2))
            _fill_weight(masks["cheek_warm"], uv, w_cheek, W, H)
            w_nose = math.exp(-0.5 * ((ax / 0.013) ** 2 + ((z - 1.694) / 0.011) ** 2)) if ax < 0.03 else 0.0
            _fill_weight(masks["nose_warm"], uv, w_nose, W, H)
            w_fore = math.exp(-0.5 * ((ax / 0.040) ** 2 + ((z - 1.775) / 0.020) ** 2))
            _fill_weight(masks["forehead_soft"], uv, w_fore, W, H)
    sigmas = {
        "lip": 2.4, "moustache": 2.4, "chin_jaw": 4.6, "sideburn": 5.2, "cheek_stubble": 8.0, "lip_line": 1.0,
        "lash_upper": 1.1, "lash_lower": 1.1, "eye_crease": 3.2, "under_eye": 5.0,
        "cheek_warm": 7.0, "nose_warm": 5.0, "forehead_soft": 8.0,
    }
    for n, s in sigmas.items():
        masks[n] = cv2.GaussianBlur(masks[n], (0, 0), s)
        mx = float(masks[n].max())
        if mx > 1e-5:
            masks[n] /= max(1.0, mx)
    masks["beard"] = np.clip(np.maximum.reduce([
        masks["chin_jaw"], masks["moustache"], masks["sideburn"], masks["cheek_stubble"] * 0.25
    ]) * (1.0 - np.clip(masks["lip"] * 1.25, 0, 1)), 0.0, 1.0)
    # density ramp: dense moustache/chin, medium sideburn, very light cheek
    masks["beard_density"] = np.clip(
        masks["moustache"] * 0.98 + masks["chin_jaw"] * 0.84
        + masks["sideburn"] * 0.42 + masks["cheek_stubble"] * 0.10, 0.0, 1.0)
    return masks


def paint_face(base_rgba: Image.Image, masks) -> Image.Image:
    """Apply warm colour zones, lip tint, lash line/crease shading and baked 3-day stubble."""
    W, H = base_rgba.size
    rgb = np.asarray(base_rgba.convert("RGB")).astype(np.float32).copy()
    rng = np.random.default_rng(42)

    if masks is not None:
        # --- subtle skin colour variation (cheeks/nose/forehead warming)
        warm = np.clip(masks["cheek_warm"] * 0.10 + masks["nose_warm"] * 0.06, 0.0, 0.14)[..., None]
        rgb = rgb * (1.0 - warm) + np.array([196, 120, 88], np.float32)[None, None, :] * warm
        fore = np.clip(masks["forehead_soft"] * 0.06, 0.0, 0.08)[..., None]
        rgb = rgb * (1.0 - fore) + np.array([205, 160, 112], np.float32)[None, None, :] * fore

        # --- lips: natural muted rose-brown, keep original shading
        lip = np.clip(masks["lip"], 0.0, 1.0)
        lip_a = (lip * 0.32)[..., None]
        rgb = rgb * (1.0 - lip_a) + np.array([122, 74, 66], np.float32)[None, None, :] * lip_a
        line = np.clip(masks["lip_line"], 0.0, 1.0) ** 1.2
        la = (line * 0.50)[..., None]
        rgb = rgb * (1.0 - la) + np.array([72, 36, 30], np.float32)[None, None, :] * la

        # --- under-eye + eyelid crease soft warm shading
        for name, col, strength in (
            ("under_eye", (112, 72, 56), 0.12),
            ("eye_crease", (92, 55, 42), 0.20),
        ):
            a = np.clip(masks[name] * strength, 0.0, 0.5)[..., None]
            rgb = rgb * (1.0 - a) + np.array(col, np.float32)[None, None, :] * a

        # --- upper lash line: dense dark warm brown along the lid margin
        lash_u = np.clip(masks["lash_upper"], 0.0, 1.0) ** 1.35
        a = (lash_u * 0.54)[..., None]
        rgb = rgb * (1.0 - a) + np.array([36, 23, 17], np.float32)[None, None, :] * a
        lash_l = np.clip(masks["lash_lower"], 0.0, 1.0) ** 1.6
        a = (lash_l * 0.18)[..., None]
        rgb = rgb * (1.0 - a) + np.array([74, 44, 33], np.float32)[None, None, :] * a

        # --- baked stubble: individual hairs (no broad dark wash), density-modulated
        density = masks["beard_density"]
        # very soft "hair mass" shadow only in the densest zones (chin/moustache), low alpha
        mass = np.clip((density - 0.5) / 0.5, 0.0, 1.0)
        tint = (mass * 0.025)[..., None]
        col_tint = np.array([78, 60, 46], np.float32)
        rgb = rgb * (1.0 - tint) + col_tint[None, None, :] * tint

        # individual short stubble hairs following the region
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)
        ys, xs = np.where(density > 0.10)
        if len(xs):
            # sample more densely where density is high
            prob = np.clip(density[ys, xs], 0.0, 1.0)
            n_keep = min(18000, len(xs))
            idxs = rng.choice(len(xs), size=n_keep, replace=False, p=prob / prob.sum())
            for idx in idxs:
                x, y = int(xs[idx]), int(ys[idx])
                m = float(density[y, x])
                # short 3-day stubble; slightly longer on the moustache/chin
                ln = rng.uniform(1.6, 3.6) * (W / 2048.0) * (1.0 + 0.45 * (m > 0.75))
                ang = rng.normal(1.5708, 0.30)  # mostly downward, gentle sweep
                a = int(255 * rng.uniform(0.28, 0.62) * min(1.0, m * 1.25 + 0.12))
                if a < 6:
                    continue
                d.line([(x, y), (x + math.cos(ang) * ln, y + math.sin(ang) * ln)],
                       fill=(42, 31, 24, a), width=1 if m < 0.55 else 2)
        ovn = np.asarray(ov).astype(np.float32)
        al = ovn[..., 3:4] / 255.0
        rgb = rgb * (1.0 - al) + ovn[..., :3] * al

    out = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    return out


# --------------------------------------------------------------------------- reference face projection
def apply_reference_face(base_rgba: Image.Image, masks=None) -> Image.Image:
    """Project the approved master face photo read-only onto the front head UV island.

    Uses exact per-polygon corner world coordinates from head_uv_polys.json and the
    Apple-Vision-aligned front reference transform. Only a derived skin texture is
    written; the reference file itself is never copied into the repository/GLB.
    """
    if not REFERENCE_FACE.is_file():
        print(f"reference face not found ({REFERENCE_FACE}); keeping procedural face")
        return base_rgba
    polys_path = ROOT / "tools" / "head_uv_polys.json"
    if not polys_path.is_file():
        return base_rgba
    ref_raw = np.asarray(Image.open(REFERENCE_FACE).convert("RGB")).astype(np.float32)
    rgb = np.asarray(base_rgba.convert("RGB")).astype(np.float32).copy()
    # flatten the reference's strong window-light gradient onto the base skin tone; local
    # feature colours (eyes, brows, lips, stubble, pores) stay preserved in the ratio.
    ref_low = cv2.GaussianBlur(ref_raw, (0, 0), 170.0)
    target_skin = np.median(rgb.reshape(-1, 3), axis=0).astype(np.float32)
    ratio = np.clip(ref_raw / np.maximum(ref_low, 12.0), 0.0, 1.55)
    ref = np.clip(target_skin[None, None, :] * (0.06 + 0.94 * np.power(ratio, 1.12)), 0, 255)
    ref = cv2.GaussianBlur(ref, (0, 0), 0.55)
    H, W = rgb.shape[:2]
    ref_uv = np.zeros((H, W, 3), np.float32)
    wmap = np.zeros((H, W), np.float32)
    polys = json.loads(polys_path.read_text())["polys"]
    for p in polys:
        if "v" not in p:
            continue
        c, n = p["c"], p["n"]
        x, y, z = c
        if y > -0.015 or z < 1.585 or z > 1.797 or abs(x) > 0.102:
            continue
        wfront = float(_smoothstep(-n[1], 0.30, 0.70))
        if wfront < 0.03:
            continue
        uv = np.asarray(p["uv"], np.float32)
        v = np.asarray(p["v"], np.float32)
        tx = uv[:, 0] * W
        ty = (1.0 - uv[:, 1]) * H
        x0 = max(0, int(np.floor(tx.min())))
        y0 = max(0, int(np.floor(ty.min())))
        x1 = min(W, int(np.ceil(tx.max())) + 1)
        y1 = min(H, int(np.ceil(ty.max())) + 1)
        if x1 <= x0 or y1 <= y0:
            continue
        pts = np.round(np.stack([tx - x0, ty - y0], 1) * 8).astype(np.int32)
        mask = np.zeros((y1 - y0, x1 - x0), np.uint8)
        cv2.fillPoly(mask, [pts], 1, lineType=cv2.LINE_8, shift=3)
        if not mask.any():
            continue
        A = np.stack([tx, ty, np.ones_like(tx)], 1).astype(np.float64)
        cx, *_ = np.linalg.lstsq(A, v[:, 0].astype(np.float64), rcond=None)
        cz, *_ = np.linalg.lstsq(A, v[:, 2].astype(np.float64), rcond=None)
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        wx = ((xx + 0.5) * cx[0] + (yy + 0.5) * cx[1] + cx[2]).astype(np.float32)
        wz = ((xx + 0.5) * cz[0] + (yy + 0.5) * cz[1] + cz[2]).astype(np.float32)
        wside = 1.0 - _smoothstep(np.abs(wx), 0.050, 0.090)
        wtop = 1.0 - _smoothstep(wz, 1.774, 1.797)
        wbot = _smoothstep(wz, 1.585, 1.607)
        wpx = (wfront * wside * wtop * wbot).astype(np.float32)
        ref_u = (517.07 + wx * 2760.0).astype(np.float32)
        ref_v = (363.83 - (wz - 1.7365) * 2618.0).astype(np.float32)
        samp = cv2.remap(ref, ref_u, ref_v, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        m = mask.astype(bool) & (wpx > 0.03)
        if not m.any():
            continue
        dst = ref_uv[y0:y1, x0:x1]
        dst[m] = samp[m]
        wdst = wmap[y0:y1, x0:x1]
        wdst[m] = np.maximum(wdst[m], wpx[m])
    if float(wmap.max()) <= 0.0:
        print("reference face projection: no front UV coverage")
        return base_rgba
    bw = cv2.GaussianBlur(wmap, (0, 0), 1.2)
    bc = cv2.GaussianBlur(ref_uv * wmap[..., None], (0, 0), 1.2)
    smooth = bc / np.maximum(bw[..., None], 1e-4)
    alpha = np.clip(bw, 0.0, 0.84)[..., None]
    rgb = rgb * (1.0 - alpha) + smooth * alpha
    print(f"reference face projection: UV coverage {float((alpha[..., 0] > 0.05).mean() * 100):.1f}%")
    return Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB").convert("RGBA")


# --------------------------------------------------------------------------- body hair map
REGION_IDS = {"shoulder": 0, "upperarm": 1, "forearm": 2, "armpit": 3, "chest": 4,
              "thigh": 5, "calf": 6, "belly": 7, "pubic": 8}

# per-region drawing parameters (lengths in 2048-px space)
REGION_PARAMS = {
    "shoulder": {"len": (4, 8), "alpha": (0.18, 0.35), "jitter": 0.40, "random": False},
    "upperarm": {"len": (8, 15), "alpha": (0.35, 0.60), "jitter": 0.22, "random": False},
    "forearm":  {"len": (12, 22), "alpha": (0.55, 0.85), "jitter": 0.18, "random": False},
    "armpit":   {"len": (6, 14), "alpha": (0.62, 0.88), "jitter": 1.40, "random": True},
    "chest":    {"len": (7, 13), "alpha": (0.50, 0.78), "jitter": 0.75, "random": False},
    "thigh":    {"len": (14, 28), "alpha": (0.75, 1.00), "jitter": 0.28, "random": False},
    "calf":     {"len": (15, 30), "alpha": (0.78, 1.00), "jitter": 0.26, "random": False},
    "belly":    {"len": (8, 15), "alpha": (0.62, 0.90), "jitter": 0.45, "random": False},
    "pubic":    {"len": (10, 20), "alpha": (0.78, 1.00), "jitter": 1.05, "random": False},
}
# shoulders and upper arms are clean-shaven/smooth as in the reference; fine armpit tuft
REGION_DENSITY_BOOST = np.array([0.0, 0.0, 0.85, 1.45, 0.65, 0.72, 0.72, 1.30, 1.55], np.float32)


def build_body_hair_mask(W: int = 1024, H: int = 1024):
    """Rasterise soft density, limb-flow direction and blurred region boost.

    Returns (mask[0..1], flow_x, flow_y, region_id, boost_map) at WxH, or None.
    Flow is stored in UV space (fu, fv); armpit/unknown flow is (0,0) -> random.
    """
    if not BODY_HAIR_MAP.is_file():
        return None
    polys = json.loads(BODY_HAIR_MAP.read_text())["polys"]
    mask = np.zeros((H, W), np.float32)
    fx = np.zeros((H, W), np.float32)
    fy = np.zeros((H, W), np.float32)
    region = np.full((H, W), -1, np.int32)
    boost_raw = np.zeros((H, W), np.float32)
    # first pass: region weight (max) + region id + raw boost
    for p in polys:
        uv = p["uv"]
        pts8 = np.round(np.array([[u * W, (1.0 - v) * H] for u, v in uv], np.float32) * 8).astype(np.int32)
        rid = REGION_IDS.get(p["region"], -1)
        tmp = np.zeros((H, W), np.float32)
        cv2.fillPoly(tmp, [pts8], float(p["w"]), lineType=cv2.LINE_AA, shift=3)
        better = tmp > mask
        mask[better] = tmp[better]
        if rid >= 0:
            region[better] = rid
            tmpb = np.zeros((H, W), np.float32)
            cv2.fillPoly(tmpb, [pts8], float(REGION_DENSITY_BOOST[rid]), lineType=cv2.LINE_AA, shift=3)
            boost_raw = np.maximum(boost_raw, tmpb)
    # flow pass (later polygons overwrite; same-region flow is consistent)
    for p in polys:
        if p["f"] is None:
            continue
        uv = p["uv"]
        pts8 = np.round(np.array([[u * W, (1.0 - v) * H] for u, v in uv], np.float32) * 8).astype(np.int32)
        tmp = np.zeros((H, W), np.uint8)
        cv2.fillPoly(tmp, [pts8], 1, lineType=cv2.LINE_AA, shift=3)
        fx[tmp > 0] = p["f"][0]
        fy[tmp > 0] = p["f"][1]
    # soften density and region-boost edges strongly so limb transitions fade naturally
    mask = cv2.GaussianBlur(mask, (0, 0), 10.0)
    boost_map = cv2.GaussianBlur(boost_raw, (0, 0), 12.0)
    fx = cv2.GaussianBlur(fx, (0, 0), 4.0)
    fy = cv2.GaussianBlur(fy, (0, 0), 4.0)
    return mask, fx, fy, region, boost_map


def _upsample(v, W, H):
    return cv2.resize(v, (W, H), interpolation=cv2.INTER_CUBIC)


def make_skin_hairy(masks=None, body_hair=None):
    base_path = OUT / "skin_tan.png"
    base = paint_face(Image.open(base_path).convert("RGBA"), masks)
    W, H = base.size  # 2048

    if body_hair is None:
        # fallback: no directional body-hair data (map missing)
        base.resize((1024, 1024), Image.LANCZOS).convert("RGB").save(OUT / "skin_tan_hairy.png", optimize=True)
        print("skin_tan_hairy.png: no body-hair map present (face-only)")
        return

    mask, fx, fy, region, boost_map = body_hair
    # upscale to the 2048 working resolution
    mask = _upsample(mask, W, H)
    boost_map = np.clip(_upsample(boost_map, W, H), 0.0, 2.2)
    fx = _upsample(fx, W, H)
    fy = _upsample(fy, W, H)
    region = cv2.resize(region, (W, H), interpolation=cv2.INTER_NEAREST)

    # persist the regenerated 2048 mask as a standalone asset
    save_l(mask, "skin_hair_mask.png")

    # subtle low-frequency density mottling so dense leg/armpit hair does not look uniformly painted
    mottle = np.clip(0.88 + 0.24 * smooth_noise(W, 18.0, 991), 0.62, 1.18).astype(np.float32)
    mask = np.clip(mask * mottle, 0.0, 1.0)
    # project the approved reference face read-only onto the front face UVs
    base = apply_reference_face(base, masks)
    rng = np.random.default_rng(20261216)
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    S = W / 2048.0

    # seed targets proportional to covered area; sampled by density so sparse zones stay sparse
    covered = mask > 0.25
    ys, xs = np.where(covered)
    want = 30000
    if len(xs) == 0:
        base.resize((1024, 1024), Image.LANCZOS).convert("RGB").save(OUT / "skin_tan_hairy.png", optimize=True)
        print("skin_tan_hairy.png: empty body-hair mask")
        return
    reg_sel = region[ys, xs]
    prob = np.clip(mask[ys, xs] * boost_map[ys, xs], 0.002, 2.2)
    prob[boost_map[ys, xs] < 0.035] = 0.0
    # shoulders and upper arms stay clean-shaven; only lower forearms carry hair
    prob[(reg_sel == REGION_IDS["shoulder"]) | (reg_sel == REGION_IDS["upperarm"]) | (reg_sel < 0)] = 0.0
    prob /= max(1e-9, prob.sum())
    idxs = rng.choice(len(xs), size=min(want, len(xs)), replace=False, p=prob)

    drawn = 0
    drawn_by_region = {}
    for idx in idxs:
        x0 = int(xs[idx])
        y0 = int(ys[idx])
        m = float(mask[y0, x0])
        rid = int(region[y0, x0])
        rname = list(REGION_IDS.keys())[rid] if 0 <= rid < len(REGION_IDS) else "upperarm"
        prm = REGION_PARAMS.get(rname, REGION_PARAMS["upperarm"])
        # UV flow -> image direction (v flips)
        if prm["random"]:
            ang = rng.uniform(0, 2 * math.pi)
        else:
            fu, fv = float(fx[y0, x0]), float(fy[y0, x0])
            base_ang = math.atan2(-fv, fu) if abs(fu) + abs(fv) > 1e-4 else rng.uniform(0, 2 * math.pi)
            ang = base_ang + rng.normal(0, prm["jitter"])
        # fine natural hairs: mostly single hairs with occasional 2-hair tufts
        if rname in ("thigh", "calf"):
            cluster = 1 if rng.random() < 0.82 else 2
        elif rname == "armpit":
            cluster = 1 if rng.random() < 0.74 else 2
        else:
            cluster = 1 if rng.random() < 0.58 else 2
        for _ in range(cluster):
            ln = rng.uniform(*prm["len"]) * S * rng.uniform(0.82, 1.18)
            curl = rng.normal(0, 0.42)
            amp = rng.uniform(0.3, 1.0) * S
            a = int(255 * rng.uniform(*prm["alpha"]) * (0.70 + 0.28 * m))
            if a < 8:
                continue
            col = (
                int(np.clip(34 + rng.normal(0, 7), 18, 68)),
                int(np.clip(23 + rng.normal(0, 5), 12, 50)),
                int(np.clip(15 + rng.normal(0, 4), 8, 34)),
                a,
            )
            ox = x0 + rng.normal(0, 1.2) * S
            oy = y0 + rng.normal(0, 1.2) * S
            aa = ang + curl * 0.5
            pts = []
            for i in range(6):
                t = i / 5.0
                aa2 = ang + curl * (t - 0.5)
                px = ox + math.cos(aa2) * ln * t + math.sin(t * math.pi) * amp * math.cos(ang + 1.57)
                py = oy + math.sin(aa2) * ln * t + math.sin(t * math.pi) * amp * math.sin(ang + 1.57)
                pts.append((px, py))
            if rname in ("thigh", "calf"):
                stroke_w = 3 if rng.random() < 0.45 else 2
            elif rname == "armpit":
                stroke_w = 3 if rng.random() < 0.06 else 2
            else:
                stroke_w = 3 if rng.random() < 0.30 else 2
            d.line(pts, fill=col, width=stroke_w)
            drawn += 1
            drawn_by_region[rname] = drawn_by_region.get(rname, 0) + 1

    ov = np.asarray(overlay).copy()
    ov[..., 3] = (ov[..., 3].astype(np.float32) * np.clip(mask * 1.15, 0, 1)).astype(np.uint8)
    out = Image.alpha_composite(base, Image.fromarray(ov, "RGBA")).convert("RGB")
    out.save(OUT / "skin_tan_hairy.png", optimize=True)
    print(f"skin_tan_hairy.png: {drawn} body hair strokes ({len(idxs)} seeds), {W}x{H}, regions={drawn_by_region}")


def make_skin_maps(masks=None):
    """Mobile-friendly 1024 skin roughness data map (no baked light), T-zone aware.

    Slightly glossier forehead/nose (oil film), matte cheeks/body; the face zones
    come from the same UV masks used for the colour work. A normal map stays out of
    the runtime because it produced dark triangle/dot artifacts on the morph-targeted
    body at UV seams in Godot 4.7 Compatibility.
    """
    size = 1024
    mid = smooth_noise(size, 3.5, 778)
    low = smooth_noise(size, 45.0, 779)
    fine = smooth_noise(size, 1.1, 781)
    rough = 0.58 + 0.05 * mid + 0.035 * low + 0.02 * fine
    if masks is not None:
        mz = {k: cv2.resize(masks[k], (size, size), interpolation=cv2.INTER_AREA)
              for k in ("forehead_soft", "nose_warm", "cheek_warm")}
        tz = np.clip(mz["forehead_soft"] * 0.65 + mz["nose_warm"] * 0.55, 0.0, 1.0)
        rough -= 0.10 * tz
        rough += 0.045 * mz["cheek_warm"]
    rough = np.clip(rough, 0.42, 0.72)
    g = (rough * 255.0).astype(np.float32)
    save_rgb(np.dstack([g, g, g]), "skin_roughness.png")


# --------------------------------------------------------------------------- eyebrow
def make_brows_lashes():
    """Procedural dark-brown eyebrow ribbon texture (512x128 RGBA, u inner->outer, v bottom->top)."""
    W, H = 512, 128
    rng = np.random.default_rng(20261217)
    u = np.linspace(0.0, 1.0, W, dtype=np.float32)[None, :]
    v = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None]
    inner = _smoothstep(u, 0.0, 0.055)
    outer = 1.0 - _smoothstep(u, 0.76, 1.0)
    body = 0.84 + 0.16 * np.sin(np.pi * np.clip(u / 0.82, 0.0, 1.0))
    half = 0.43 * inner * outer * body
    vc = 0.50 + 0.015 * np.sin(np.pi * u) - 0.025 * u
    dist = np.abs(v - vc) / np.maximum(half, 1e-3)
    band = 1.0 - _smoothstep(dist, 0.62, 1.02)
    base_a = np.clip(band * (0.10 + 0.035 * np.sin(u * 9.0)), 0.0, 0.18)
    core = np.exp(-((v - vc) / 0.075) ** 2) * band
    base_a = np.clip(base_a + 0.06 * core, 0.0, 0.24)
    fine = cv2.GaussianBlur(rng.normal(0, 1, (H, W)).astype(np.float32), (0, 0), 0.7)
    coarse = cv2.GaussianBlur(rng.normal(0, 1, (H, W)).astype(np.float32), (0, 0), 9.0)
    lum = np.clip(0.5 + 0.05 * fine + 0.08 * coarse, 0.0, 1.0)
    col = np.zeros((H, W, 3), np.float32)
    col[..., 0] = 56 + 18 * lum + 3 * coarse
    col[..., 1] = 38 + 12 * lum + 2 * coarse
    col[..., 2] = 26 + 8 * lum
    alpha = base_a.copy()

    stroke_layer = Image.new("L", (W, H), 0)
    col_layer = Image.new("RGB", (W, H), (0, 0, 0))
    d = ImageDraw.Draw(stroke_layer)
    dc = ImageDraw.Draw(col_layer)
    n_strokes = 900
    for _ in range(n_strokes):
        u0 = float(rng.uniform(0.006, 0.985))
        h0 = float(0.43 * _smoothstep(u0, 0.0, 0.055) * (1.0 - _smoothstep(u0, 0.76, 1.0))
                   * (0.84 + 0.16 * math.sin(math.pi * min(u0 / 0.82, 1.0))))
        if h0 < 0.01:
            continue
        v0 = 0.50 + float(rng.uniform(-1.0, 1.0)) * h0 * 0.96
        L_u = float(rng.uniform(0.035, 0.13)) * (0.72 + 0.35 * math.sin(math.pi * u0))
        steps = 8
        pts = []
        vv = v0
        for k in range(steps + 1):
            tt = k / steps
            uu = u0 + L_u * tt
            if uu > 1.0:
                break
            vcen = 0.50 + 0.015 * math.sin(math.pi * uu) - 0.025 * uu
            target = vcen + (v0 - 0.50) * 0.16 - 0.045 * max(0.0, uu - 0.62) / 0.38
            vv += (target - vv) * 0.24
            vv = max(vcen - 0.42, min(vcen + 0.42, vv))
            pts.append((uu * W, (1.0 - vv) * H))
        if len(pts) < 2:
            continue
        a_val = int(np.clip(rng.uniform(190, 255), 0, 255))
        bright = float(rng.uniform(0.65, 1.35))
        ccol = (int(58 * bright + 8), int(39 * bright + 6), int(27 * bright + 4))
        w_px = 2 if rng.random() < 0.20 else 1
        d.line(pts, fill=a_val, width=w_px)
        dc.line(pts, fill=ccol, width=w_px)
    s_alpha = np.asarray(stroke_layer, np.float32) / 255.0 * band.astype(np.float32)
    s_col = np.asarray(col_layer, np.float32)
    alpha = np.clip(alpha + s_alpha * (1.0 - alpha) * 0.97, 0.0, 1.0)
    w_s = np.clip(s_alpha * 0.94, 0.0, 1.0)[..., None]
    col = col * (1.0 - w_s) + s_col * w_s
    out = np.dstack([np.clip(col, 0, 255), np.clip(alpha * 255.0, 0, 255)])
    Image.fromarray(out.astype(np.uint8), "RGBA").save(OUT / "eyebrow_dark.png", optimize=True)


# --------------------------------------------------------------------------- eyes
def make_eyes():
    """Custom warm-brown iris texture with limbal ring + dark pupil, natural sclera."""
    src = load_rgba(DATA / "eyes/materials/brown_eye.png")
    H, W = src.shape[:2]
    rgb = src[..., :3].copy()
    L = (0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]) / 255.0
    sclera_tint = np.zeros_like(rgb)
    sclera_tint[..., 0] = 196 + 28 * (L - 0.78)
    sclera_tint[..., 1] = 188 + 27 * (L - 0.78)
    sclera_tint[..., 2] = 177 + 25 * (L - 0.78)
    redness = np.clip((rgb[..., 0] - 0.5 * (rgb[..., 1] + rgb[..., 2])) / 55.0, 0.0, 1.0)
    rgb = sclera_tint * (1.0 - 0.35 * redness[..., None]) + rgb * (0.35 * redness[..., None])

    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    R_IRIS = 124.0
    rng = np.random.default_rng(31415)
    noise = cv2.GaussianBlur(rng.normal(0, 1, (H, W)).astype(np.float32), (0, 0), 2.0)
    noise2 = cv2.GaussianBlur(rng.normal(0, 1, (H, W)).astype(np.float32), (0, 0), 7.0)
    for cu, cv_ in ((0.7044, 0.7027), (0.2884, 0.2906)):
        cx, cy = cu * W, (1.0 - cv_) * H
        dx, dy = xx - cx, yy - cy
        r = np.sqrt(dx * dx + dy * dy)
        rn = r / R_IRIS
        ang = np.arctan2(dy, dx)
        edge = 1.0 + 0.025 * np.sin(ang * 7.0 + 0.4) + 0.018 * np.sin(ang * 13.0)
        mask = 1.0 - _smoothstep(rn / edge, 0.955, 1.025)
        fib = (0.5 + 0.5 * np.sin(ang * 61.0 + 0.7 * np.sin(ang * 5.0) + noise * 1.6))
        fib2 = (0.5 + 0.5 * np.sin(ang * 113.0 + noise2 * 1.2))
        fibre = 0.62 * fib + 0.38 * fib2
        c_inner = np.array([104, 68, 42], np.float32)
        c_mid = np.array([70, 45, 27], np.float32)
        c_outer = np.array([34, 23, 16], np.float32)
        t1 = _smoothstep(rn, 0.36, 0.72)[..., None]
        t2 = _smoothstep(rn, 0.72, 0.99)[..., None]
        iris = c_inner[None, None, :] * (1 - t1) + c_mid[None, None, :] * t1
        iris = iris * (1 - t2) + c_outer[None, None, :] * t2
        iris *= (0.85 + 0.27 * fibre)[..., None]
        limb = np.exp(-0.5 * ((rn - 0.975) / 0.032) ** 2)
        iris = iris * (1.0 - 0.72 * limb[..., None]) + np.array([28, 17, 12], np.float32)[None, None, :] * (0.72 * limb[..., None])
        pupil = 1.0 - _smoothstep(rn, 0.345, 0.375)
        iris = iris * (1.0 - pupil[..., None]) + np.array([5, 4, 4], np.float32)[None, None, :] * pupil[..., None]
        col_ring = np.exp(-0.5 * ((rn - 0.37) / 0.045) ** 2) * (1.0 - pupil)
        iris *= (1.0 - 0.34 * col_ring[..., None])
        rgb = rgb * (1.0 - mask[..., None]) + np.clip(iris, 0, 255) * mask[..., None]
    # soft painted catchlights (upper-left main + small lower-right fill) for lively eyes
    for cu, cv_ in ((0.7044, 0.7027), (0.2884, 0.2906)):
        cx, cy = cu * W, (1.0 - cv_) * H
        for ox, oy, rx, ry, strength in ((-0.32, -0.34, 0.066, 0.047, 0.38), (0.26, 0.30, 0.036, 0.026, 0.12)):
            spot = np.exp(-0.5 * (((xx - (cx + ox * R_IRIS)) / (rx * R_IRIS)) ** 2
                                  + ((yy - (cy + oy * R_IRIS)) / (ry * R_IRIS)) ** 2))
            spot = np.clip(spot * strength, 0.0, 1.0)[..., None]
            rgb = rgb * (1.0 - spot) + np.array([250, 246, 236], np.float32)[None, None, :] * spot
    out = np.dstack([np.clip(rgb, 0, 255), np.full((H, W), 255.0, np.float32)])
    save_rgba(out, "eyes_brown.png")


def make_hair_strands():
    """Soft dark-chocolate hair texture with warm mid-length sheen (512 RGB)."""
    size = 512
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    u = xx / size
    v = yy / size
    low = smooth_noise(size, 28.0, 921)
    mid = smooth_noise(size, 8.0, 922)
    fine = smooth_noise(size, 1.8, 923)
    s1 = np.sin(u * 2.0 * np.pi * 14.0 + 1.6 * np.sin(v * 2.0 * np.pi * 2.2 + low * 1.6) + 0.5 * low)
    s2 = np.sin(u * 2.0 * np.pi * 29.0 + 1.2 * mid + 0.8 * np.sin(v * 2.0 * np.pi * 3.8 + 0.6))
    fibre = 0.5 + 0.5 * (0.68 * s1 + 0.22 * s2 + 0.10 * fine)
    length_grad = 0.82 + 0.28 * np.sin(np.pi * np.clip(v, 0.0, 1.0))
    sheen = np.clip((0.45 * fibre + 0.28 * mid + 0.18 * low + 0.14) * length_grad, 0.0, 1.0)
    base = np.array([30.0, 19.0, 12.0], np.float32)
    hi = np.array([104.0, 67.0, 42.0], np.float32)
    rgb = base[None, None, :] + (sheen ** 1.25)[..., None] * (hi - base)[None, None, :]
    glint = np.clip((0.6 * s1 + 0.4 * s2 - 0.68) / 0.32, 0.0, 1.0) ** 2
    rgb += glint[..., None] * np.array([30.0, 19.0, 12.0], np.float32)[None, None, :]
    save_rgb(np.clip(rgb, 0, 255), "hair_strands.png")


# --------------------------------------------------------------------------- clothes
def make_tank():
    src = load_rgba(DATA / "clothes/elvs_male_athletic_tank1/wb_tex3.png")
    rgb, alpha = src[..., :3], src[..., 3]
    L = (0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]) / 255.0
    target_mean = 0.91
    b = np.clip(L + (target_mean - L.mean()), 0, 1)
    b = np.clip(target_mean + (b - target_mean) * 1.25, 0, 1)
    warm_white = np.array([244, 241, 235], np.float32)
    out = warm_white[None, None, :] * (b / target_mean)[..., None]
    h, w = rgb.shape[:2]
    x = np.arange(w)[None, :]
    # fine vertical rib; low amplitude so the texture stays subtle (geometry does the folds)
    rib = 0.5 + 0.5 * np.sin(2 * np.pi * x / 3.4)
    out *= (1 - 0.050 * rib)[..., None]
    out = np.clip(out, 0, 255)
    save_rgba(np.dstack([out, alpha]), "tank_white.png")
    shutil.copyfile(DATA / "clothes/elvs_male_athletic_tank1/wb_normals.png", OUT / "tank_normal.png")


def make_shorts():
    size = 1024
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    low = smooth_noise(size, 70, 301)
    mid = smooth_noise(size, 22, 302)
    fine = smooth_noise(size, 1.3, 303)
    twill = np.sin(2 * math.pi * (xx + yy) / 6.0)
    weave = np.sin(2 * math.pi * xx / 3.2) * 0.5 + np.sin(2 * math.pi * yy / 3.2) * 0.5
    # softer, lower-contrast drape; the geometry supplies the real folds
    fold1 = np.sin(2 * math.pi * (xx * 1.0 + yy * 0.35) / size + 0.9 * low)
    fold2 = np.sin(2 * math.pi * (xx * 2.0 - yy * 0.45) / size + 0.55 * mid + 0.4 * low)
    shade = (1.0 + 0.040 * low + 0.016 * mid + 0.012 * fold1 + 0.008 * fold2
             + 0.010 * twill + 0.004 * weave + 0.008 * fine)
    base = np.array([224, 208, 182], np.float32)
    rgb = np.clip(base[None, None, :] * shade[..., None], 0, 255)
    rgb[..., 0] += 4.0 * low
    rgb[..., 2] -= 3.0 * low
    rgb = np.clip(rgb, 0, 255)
    rgba = np.dstack([rgb, np.full((size, size), 255.0, np.float32)])
    save_rgba(rgba, "shorts_cream.png")
    height = 0.10 * twill + 0.05 * weave + 0.32 * fold1 + 0.22 * fold2 + 0.22 * low
    save_rgb(normal_from_height(height, strength=0.9), "shorts_normal.png")


# --------------------------------------------------------------------------- mouth interior
def make_mouth_interior():
    """Tiny painted mouth interior for the hidden `Mateo_Mouth` panel (512x256)."""
    W, H = 512, 256
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    u = xx / (W - 1.0)
    v = 1.0 - yy / (H - 1.0)
    rng = np.random.default_rng(551)
    radial = np.sqrt(((u - 0.5) / 0.50) ** 2 + ((v - 0.46) / 0.42) ** 2)
    shade = np.clip(1.0 - 0.62 * radial, 0.18, 1.0)
    rgb = np.zeros((H, W, 3), np.float32)
    rgb[..., 0] = 54 * shade + 5
    rgb[..., 1] = 13 * shade + 2
    rgb[..., 2] = 15 * shade + 2
    tongue = np.exp(-0.5 * (((u - 0.50) / 0.21) ** 2 + ((v - 0.17) / 0.080) ** 2))
    tc = np.array([132, 58, 62], np.float32)
    rgb = rgb * (1 - 0.86 * tongue[..., None]) + tc * (0.86 * tongue[..., None])
    gum = np.exp(-0.5 * ((v - 0.55) / 0.050) ** 2) * (1.0 - _smoothstep(np.abs(u - 0.50), 0.25, 0.33))
    gc = np.array([128, 60, 66], np.float32)
    rgb = rgb * (1 - 0.75 * gum[..., None]) + gc * (0.75 * gum[..., None])
    teeth_edges = [0.255, 0.333, 0.408, 0.5, 0.592, 0.667, 0.745]
    for k in range(6):
        u0, u1 = teeth_edges[k], teeth_edges[k + 1]
        cx = 0.5 * (u0 + u1)
        hw = 0.5 * (u1 - u0) * 0.90
        top = 0.515 - 0.012 * (k in (0, 5))
        bot = 0.335 + 0.018 * (abs(k - 2.5) > 1.5)
        du = np.abs(u - cx) / hw
        dv = np.abs(v - 0.5 * (top + bot)) / (0.5 * (top - bot))
        q = (np.clip(du, 0, 2) ** 6 + np.clip(dv, 0, 2) ** 6) ** (1.0 / 6.0)
        m = 1.0 - _smoothstep(q, 0.86, 1.02)
        t = np.clip((v - bot) / max(1e-4, top - bot), 0.0, 1.0)
        tooth = np.zeros((H, W, 3), np.float32)
        tooth[..., 0] = 196 + 30 * t
        tooth[..., 1] = 182 + 28 * t
        tooth[..., 2] = 156 + 24 * t
        tooth += rng.normal(0, 1.8, (H, W, 1)).astype(np.float32)
        rgb = rgb * (1 - 0.97 * m[..., None]) + tooth * (0.97 * m[..., None])
    edge = 1.0 - _smoothstep(np.sqrt(((u - 0.5) / 0.46) ** 2 + ((v - 0.48) / 0.40) ** 2), 0.84, 1.08)
    rgb *= (0.30 + 0.70 * edge)[..., None]
    rgb = cv2.GaussianBlur(np.clip(rgb, 0, 255).astype(np.float32), (0, 0), 0.8)
    save_rgb(np.clip(rgb, 0, 255), "mouth_interior.png")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    make_skin()
    face_masks = build_face_masks()
    if face_masks is not None and os.environ.get("MPFB_DEBUG_TEXTURES", "0") == "1":
        DEBUG_DIR.mkdir(parents=True, exist_ok=True)
        for n, m in face_masks.items():
            Image.fromarray(np.clip(m * 255, 0, 255).astype(np.uint8), "L").save(DEBUG_DIR / f"mask_{n}.png")
    make_skin_maps(face_masks)
    body_hair = build_body_hair_mask()
    make_skin_hairy(face_masks, body_hair)
    make_hair_strands()
    make_brows_lashes()
    make_eyes()
    make_tank()
    make_shorts()
    make_mouth_interior()
    print("MPFB_TEXTURES_READY", OUT)

#!/usr/bin/env python3
"""Derive the MATEO VIEW texture set from installed MPFB2/MakeHuman assets.

Requires the MPFB2 extension and asset packs installed by tools/install_mpfb.sh.
Reads the free source assets read-only; writes only into assets/mpfb_textures/.
The approved reference images are used only conceptually (colours/proportions);
no reference pixels are copied into any texture or photo-mask.

Outputs:
  skin_tan.png (clean 2048 base), skin_tan_hairy.png (1024 final face/body skin),
  skin_roughness.png, eyebrow_dark.png, eyes_brown.png,
  hair_strands.png, tank_white.png, tank_normal.png, shorts_cream.png, shorts_normal.png,
  mouth_interior.png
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

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "mpfb_textures"
DEBUG_DIR = ROOT / "work" / "texture_debug"
DATA = Path(os.path.expanduser("~/Library/Application Support/Blender/5.3/extensions/.user/user_default/mpfb/data"))


def load_rgba(path: Path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGBA")).astype(np.float32)


def save_rgb(a: np.ndarray, name: str):
    Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGB").save(OUT / name, optimize=True)


def save_rgba(a: np.ndarray, name: str):
    Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA").save(OUT / name, optimize=True)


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
    # fillPoly overwrites; keep the strongest contribution for overlapping helper islands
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
    # warm golden Mediterranean tan (master reference read conceptually)
    tH, tS, tV = 28.0, 0.60, 0.67
    H2 = (H + (tH - mH)) % 360.0
    S2 = np.clip(S * (tS / mS), 0, 1)
    V2 = np.clip(V + (tV - mV), 0, 1)
    rgb = hsv2rgb(H2, S2, V2)
    save_rgb(rgb, "skin_tan.png")


def build_face_masks(W: int = 2048, H: int = 2048):
    """Rasterise soft facial zones in UV space from head_uv_polys.json (world coords -> polygons)."""
    polys_path = ROOT / "tools" / "head_uv_polys.json"
    if not polys_path.is_file():
        return None
    polys = json.loads(polys_path.read_text())["polys"]
    names = [
        "lip", "lip_line", "moustache", "chin_jaw", "sideburn",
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
                # dark mouth closure line, slightly upturned at the corners
                seam_z = 1.6645 - 0.0030 * (ax / 0.038) ** 2
                lw = math.exp(-0.5 * ((z - seam_z) / 0.0018) ** 2) * float(1.0 - _smoothstep(ax, 0.036, 0.041)) if y < -0.135 else 0.0
                _fill_weight(masks["lip_line"], uv, lw, W, H)
            lip_excl = 1.0 - float(_smoothstep(d_lip, 0.92, 1.12)) if y < -0.118 else 0.0
            # --- moustache: band above the upper lip, below the nose base, sparse centre
            if 1.665 < z < 1.690 and ax < 0.046 and y < -0.11:
                wz = float(_smoothstep(z, 1.669, 1.674) * (1.0 - _smoothstep(z, 1.680, 1.6845)))
                wx = float(_smoothstep(ax, 0.0005, 0.006) * (1.0 - _smoothstep(ax, 0.029, 0.039)))
                wm = wz * wx * (1.0 - lip_excl) * 0.95
                _fill_weight(masks["moustache"], uv, wm, W, H)
            # --- chin + jaw beard: front chin/jaw only (never the neck under/behind the jaw)
            if 1.604 < z < 1.700 and ax < 0.085 and y < -0.02:
                if z < 1.642:
                    front_ok = (y < -0.105) and (ax < 0.048) and (ny < -0.08)
                else:
                    front_ok = (y < -0.075) and (ny < -0.08) and (nz > -0.45)
                if front_ok:
                    top0 = 1.642 + 0.42 * ax
                    wz = float(_smoothstep(z, 1.611, 1.623) * (1.0 - _smoothstep(z, top0, top0 + 0.024)))
                    wx = float(1.0 - _smoothstep(ax, 0.058, 0.080))
                    wc = wz * wx * (1.0 - lip_excl) * 0.96
                    _fill_weight(masks["chin_jaw"], uv, wc, W, H)
            # --- short sideburns in front of the ears (above jaw/neck, not on the ear lobe)
            if 1.665 < z < 1.738 and 0.058 < ax < 0.092 and -0.108 < y < -0.018:
                wz = float(_smoothstep(z, 1.668, 1.684) * (1.0 - _smoothstep(z, 1.710, 1.734)))
                wx = float(_smoothstep(ax, 0.058, 0.067) * (1.0 - _smoothstep(ax, 0.078, 0.090)))
                wy = float(_smoothstep(y, -0.108, -0.088) * (1.0 - _smoothstep(y, -0.045, -0.026)))
                _fill_weight(masks["sideburn"], uv, wz * wx * wy * 0.62, W, H)
            # --- eye rim / lash line / crease / under-eye (original v10 aperture 25.2 x 9 mm)
            if 1.708 < z < 1.772 and 0.006 < ax < 0.062 and y < -0.095:
                dx = ax - ECX
                dz = z - ECZ
                d = math.sqrt((dx / 0.0126) ** 2 + (dz / 0.0045) ** 2)
                ring = float(_smoothstep(d, 0.90, 1.08) * (1.0 - _smoothstep(d, 1.45, 2.00)))
                xfall = float(1.0 - _smoothstep(abs(dx), 0.014, 0.020))
                upper = float(_smoothstep(dz, -0.0004, 0.0014))
                _fill_weight(masks["lash_upper"], uv, ring * upper * float(_smoothstep(dx, -0.006, 0.002) * 0.4 + 0.6), W, H)
                _fill_weight(masks["lash_lower"], uv, ring * (1.0 - upper) * 0.7, W, H)
                # eyelid crease arc above the lid
                g_crease = math.exp(-0.5 * ((dz - 0.0095) / 0.0018) ** 2) * xfall
                _fill_weight(masks["eye_crease"], uv, g_crease, W, H)
                # soft under-eye shadow
                g_under = math.exp(-0.5 * ((dz + 0.0072) / 0.0030) ** 2) * xfall
                _fill_weight(masks["under_eye"], uv, g_under, W, H)
            # --- subtle warm colour zones: cheekbones, nose tip, forehead
            w_cheek = math.exp(-0.5 * (((ax - 0.050) / 0.020) ** 2 + ((z - 1.703) / 0.020) ** 2))
            _fill_weight(masks["cheek_warm"], uv, w_cheek, W, H)
            w_nose = math.exp(-0.5 * ((ax / 0.013) ** 2 + ((z - 1.694) / 0.011) ** 2)) if ax < 0.03 else 0.0
            _fill_weight(masks["nose_warm"], uv, w_nose, W, H)
            w_fore = math.exp(-0.5 * ((ax / 0.040) ** 2 + ((z - 1.775) / 0.020) ** 2))
            _fill_weight(masks["forehead_soft"], uv, w_fore, W, H)
    # smooth polygon stair-steps into natural zones
    sigmas = {
        "lip": 2.4, "moustache": 2.2, "chin_jaw": 3.8, "sideburn": 4.0, "lip_line": 1.0,
        "lash_upper": 1.1, "lash_lower": 1.1, "eye_crease": 3.2, "under_eye": 5.0,
        "cheek_warm": 7.0, "nose_warm": 5.0, "forehead_soft": 8.0,
    }
    for n, s in sigmas.items():
        masks[n] = cv2.GaussianBlur(masks[n], (0, 0), s)
        mx = float(masks[n].max())
        if mx > 1e-5:
            masks[n] /= max(1.0, mx)  # keep soft edge, cap at 1
    masks["beard"] = np.clip(np.maximum.reduce([
        masks["chin_jaw"], masks["moustache"], masks["sideburn"]
    ]) * (1.0 - np.clip(masks["lip"] * 1.25, 0, 1)), 0.0, 1.0)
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
        # forehead slightly lighter / smoother olive highlight
        fore = np.clip(masks["forehead_soft"] * 0.06, 0.0, 0.08)[..., None]
        rgb = rgb * (1.0 - fore) + np.array([205, 160, 112], np.float32)[None, None, :] * fore

        # --- lips: natural muted rose-brown, keep original shading
        lip = np.clip(masks["lip"], 0.0, 1.0)
        lip_a = (lip * 0.54)[..., None]
        rgb = rgb * (1.0 - lip_a) + np.array([146, 76, 70], np.float32)[None, None, :] * lip_a
        line = np.clip(masks["lip_line"], 0.0, 1.0) ** 1.2
        la = (line * 0.46)[..., None]
        rgb = rgb * (1.0 - la) + np.array([72, 36, 30], np.float32)[None, None, :] * la

        # --- under-eye + eyelid crease soft warm shading
        for name, col, strength in (
            ("under_eye", (112, 72, 56), 0.12),
            ("eye_crease", (92, 55, 42), 0.20),
        ):
            a = np.clip(masks[name] * strength, 0.0, 0.5)[..., None]
            rgb = rgb * (1.0 - a) + np.array(col, np.float32)[None, None, :] * a

        # --- upper lash line: dense dark warm brown along the lid margin, lighter outer tail
        lash_u = np.clip(masks["lash_upper"], 0.0, 1.0) ** 1.35
        a = (lash_u * 0.54)[..., None]
        rgb = rgb * (1.0 - a) + np.array([36, 23, 17], np.float32)[None, None, :] * a
        lash_l = np.clip(masks["lash_lower"], 0.0, 1.0) ** 1.6
        a = (lash_l * 0.18)[..., None]
        rgb = rgb * (1.0 - a) + np.array([74, 44, 33], np.float32)[None, None, :] * a

        # --- baked stubble: mixed stipple + fine hairs, strongest on moustache/chin, soft on cheeks
        beard = masks["beard"]
        fine = cv2.GaussianBlur(rng.random((H, W)).astype(np.float32), (0, 0), 0.8)
        fine = (fine - fine.mean()) / (fine.std() + 1e-6)
        mid = cv2.GaussianBlur(rng.normal(0, 1, (W, H)).astype(np.float32), (0, 0), 9.0)
        mid = mid / (mid.std() + 1e-6)
        boost = 1.0 + 0.30 * np.clip(masks["moustache"], 0.0, 1.0) + 0.12 * np.clip(masks["chin_jaw"], 0.0, 1.0)
        stubble_alpha = np.clip(beard * (0.41 + 0.10 * mid + 0.14 * fine) * boost, 0.0, 0.72)
        col = np.array([57, 41, 31], np.float32)
        rgb = rgb * (1.0 - stubble_alpha[..., None]) + col[None, None, :] * stubble_alpha[..., None]

        # short stubble hairs following the region
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)
        ys, xs = np.where(beard > 0.16)
        if len(xs):
            idxs = rng.choice(len(xs), size=min(52000, len(xs)), replace=False)
            for idx in idxs:
                x, y = int(xs[idx]), int(ys[idx])
                m = float(beard[y, x])
                ln = rng.uniform(2.2, 6.0) * (W / 2048.0) * (1.0 + 0.5 * (m > 0.7))
                ang = rng.normal(1.5708, 0.55)  # mostly downward, slight sweep
                d.line([(x, y), (x + math.cos(ang) * ln, y + math.sin(ang) * ln)],
                       fill=(30, 21, 15, int(255 * rng.uniform(0.24, 0.62) * min(1.0, m * 1.15))), width=1)
        ovn = np.asarray(ov).astype(np.float32)
        al = ovn[..., 3:4] / 255.0
        rgb = rgb * (1.0 - al) + ovn[..., :3] * al

    out = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    return out


def make_skin_hairy(masks=None):
    base_path = OUT / "skin_tan.png"
    base = paint_face(Image.open(base_path).convert("RGBA"), masks)
    W, H = base.size
    mask_path = OUT / "skin_hair_mask.png"
    if not mask_path.is_file():
        # fallback: no body-hair overlay if checked mask was removed
        base.resize((1024, 1024), Image.LANCZOS).convert("RGB").save(OUT / "skin_tan_hairy.png", optimize=True)
        print("skin_tan_hairy.png: no body-hair mask present")
        return
    mask = np.asarray(Image.open(mask_path).convert("L"), dtype=np.float32) / 255.0
    if mask.shape != (H, W):
        mask = cv2.resize(mask, (W, H), interpolation=cv2.INTER_LINEAR)
    rng = np.random.default_rng(20261216)
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    want = 11500
    attempts = 0
    drawn = 0
    S = W / 2048.0
    while drawn < want and attempts < want * 12:
        attempts += 1
        x = rng.uniform(0, W)
        y = rng.uniform(0, H)
        m = mask[int(y) % H, int(x) % W]
        if m < 0.62:
            continue
        if m < 0.9 and rng.random() > 0.28:
            continue
        ln = rng.uniform(5.0, 13.0) * S
        ang = rng.uniform(0, 2 * math.pi)
        curl = rng.normal(0, 0.42)
        amp = rng.uniform(0.4, 0.95) * S
        a = int(255 * rng.uniform(0.16, 0.42) * (0.7 if m < 0.9 else 1.0))
        col = (
            int(np.clip(74 + rng.normal(0, 8), 40, 112)),
            int(np.clip(51 + rng.normal(0, 6), 26, 88)),
            int(np.clip(35 + rng.normal(0, 4), 16, 64)),
            a,
        )
        pts = []
        for i in range(6):
            t = i / 5.0
            aa = ang + curl * (t - 0.5)
            px = x + math.cos(aa) * ln * t + math.sin(t * math.pi) * amp * math.cos(ang + 1.57)
            py = y + math.sin(aa) * ln * t + math.sin(t * math.pi) * amp * math.sin(ang + 1.57)
            pts.append((px, py))
        d.line(pts, fill=col, width=2 if rng.random() < 0.04 * S else 1)
        drawn += 1
    ov = np.asarray(overlay).copy()
    ov[..., 3] = (ov[..., 3].astype(np.float32) * np.clip(mask * 1.15, 0, 1)).astype(np.uint8)
    out = Image.alpha_composite(base, Image.fromarray(ov, "RGBA"))
    out = out.resize((1024, 1024), Image.LANCZOS).convert("RGB")
    out.save(OUT / "skin_tan_hairy.png", optimize=True)
    print(f"skin_tan_hairy.png: {drawn} body hair strokes")


def make_skin_maps():
    """Mobile-friendly 1024 skin roughness data map (no baked light).

    A normal map was evaluated and dropped at runtime: in Godot 4.7 Compatibility it
    produced dark triangle/dot artifacts on the morph-targeted body at UV seams; the
    roughness map gives matte cheeks / slightly glossier T-zone without tangents.
    """
    size = 1024
    mid = smooth_noise(size, 3.5, 778)
    low = smooth_noise(size, 45.0, 779)
    # roughness ~0.46..0.68: slightly glossier cheeks/forehead, matte body
    rough = 0.57 + 0.055 * mid + 0.035 * low + 0.03 * smooth_noise(size, 110.0, 780)
    rough = np.clip(rough, 0.44, 0.70)
    g = (rough * 255.0).astype(np.float32)
    save_rgb(np.dstack([g, g, g]), "skin_roughness.png")


# --------------------------------------------------------------------------- eyebrow
def make_brows_lashes():
    """Procedural dark-brown eyebrow ribbon texture (512x128 RGBA, u inner->outer, v bottom->top).

    Separated wavy hair strokes over a light translucent base so Godot alpha-scissor
    keeps individual hair gaps/skin showing through instead of a solid painted blob.
    """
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
    band = 1.0 - _smoothstep(dist, 0.70, 0.98)
    # only a faint under-tone; visible mass comes from individual hair strokes
    base_a = np.clip(band * (0.16 + 0.06 * np.sin(u * 9.0)), 0.0, 0.26)
    core = np.exp(-((v - vc) / 0.075) ** 2) * band
    base_a = np.clip(base_a + 0.10 * core, 0.0, 0.34)
    fine = cv2.GaussianBlur(rng.normal(0, 1, (H, W)).astype(np.float32), (0, 0), 0.7)
    coarse = cv2.GaussianBlur(rng.normal(0, 1, (H, W)).astype(np.float32), (0, 0), 9.0)
    lum = np.clip(0.5 + 0.05 * fine + 0.08 * coarse, 0.0, 1.0)
    col = np.zeros((H, W, 3), np.float32)
    col[..., 0] = 35 + 17 * lum + 3 * coarse
    col[..., 1] = 22 + 11 * lum + 2 * coarse
    col[..., 2] = 14 + 7 * lum
    alpha = base_a.copy()

    stroke_layer = Image.new("L", (W, H), 0)
    col_layer = Image.new("RGB", (W, H), (0, 0, 0))
    d = ImageDraw.Draw(stroke_layer)
    dc = ImageDraw.Draw(col_layer)
    n_strokes = 520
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
        ccol = (int(35 * bright + 6), int(22 * bright + 4), int(14 * bright + 3))
        w_px = 3 if rng.random() < 0.45 else 2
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
    """Custom warm-brown iris texture with limbal ring + dark pupil, natural sclera.

    Keeps the MPFB low-poly eye UV layout; iris discs are generated procedurally
    (no reference pixels). A subtle sclera toning avoids the bright 'doll' white.
    """
    src = load_rgba(DATA / "eyes/materials/brown_eye.png")
    H, W = src.shape[:2]
    rgb = src[..., :3].copy()
    # tone the sclera: gently warm/darken, keep fine veins from the CC0 source
    L = (0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]) / 255.0
    sclera_tint = np.zeros_like(rgb)
    sclera_tint[..., 0] = 205 + 30 * (L - 0.78)
    sclera_tint[..., 1] = 197 + 29 * (L - 0.78)
    sclera_tint[..., 2] = 186 + 27 * (L - 0.78)
    # preserve source red veins subtly
    redness = np.clip((rgb[..., 0] - 0.5 * (rgb[..., 1] + rgb[..., 2])) / 55.0, 0.0, 1.0)
    rgb = sclera_tint * (1.0 - 0.35 * redness[..., None]) + rgb * (0.35 * redness[..., None])

    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    R_IRIS = 124.0
    rng = np.random.default_rng(31415)
    # noise textures for radial fibres
    noise = cv2.GaussianBlur(rng.normal(0, 1, (H, W)).astype(np.float32), (0, 0), 2.0)
    noise2 = cv2.GaussianBlur(rng.normal(0, 1, (H, W)).astype(np.float32), (0, 0), 7.0)
    for cu, cv_ in ((0.7044, 0.7027), (0.2884, 0.2906)):
        cx, cy = cu * W, (1.0 - cv_) * H
        dx, dy = xx - cx, yy - cy
        r = np.sqrt(dx * dx + dy * dy)
        rn = r / R_IRIS
        ang = np.arctan2(dy, dx)
        # irregular limbal boundary
        edge = 1.0 + 0.025 * np.sin(ang * 7.0 + 0.4) + 0.018 * np.sin(ang * 13.0)
        mask = 1.0 - _smoothstep(rn / edge, 0.955, 1.025)
        # radial fibre pattern
        fib = (0.5 + 0.5 * np.sin(ang * 61.0 + 0.7 * np.sin(ang * 5.0) + noise * 1.6))
        fib2 = (0.5 + 0.5 * np.sin(ang * 113.0 + noise2 * 1.2))
        fibre = 0.62 * fib + 0.38 * fib2
        # base gradient: warm amber near pupil -> chestnut -> dark limbal edge
        c_inner = np.array([104, 62, 29], np.float32)
        c_mid = np.array([71, 42, 20], np.float32)
        c_outer = np.array([36, 21, 12], np.float32)
        t1 = _smoothstep(rn, 0.36, 0.72)[..., None]
        t2 = _smoothstep(rn, 0.72, 0.99)[..., None]
        iris = c_inner[None, None, :] * (1 - t1) + c_mid[None, None, :] * t1
        iris = iris * (1 - t2) + c_outer[None, None, :] * t2
        iris *= (0.85 + 0.27 * fibre)[..., None]
        # limbal ring
        limb = np.exp(-0.5 * ((rn - 0.975) / 0.032) ** 2)
        iris = iris * (1.0 - 0.72 * limb[..., None]) + np.array([28, 17, 12], np.float32)[None, None, :] * (0.72 * limb[..., None])
        # pupil
        pupil = 1.0 - _smoothstep(rn, 0.345, 0.375)
        iris = iris * (1.0 - pupil[..., None]) + np.array([5, 4, 4], np.float32)[None, None, :] * pupil[..., None]
        # soft dark collarette around pupil
        col_ring = np.exp(-0.5 * ((rn - 0.37) / 0.045) ** 2) * (1.0 - pupil)
        iris *= (1.0 - 0.34 * col_ring[..., None])
        rgb = rgb * (1.0 - mask[..., None]) + np.clip(iris, 0, 255) * mask[..., None]
    # remove unused calibration dot in texture corner (not sampled by the eye UVs)
    out = np.dstack([np.clip(rgb, 0, 255), np.full((H, W), 255.0, np.float32)])
    save_rgba(out, "eyes_brown.png")




def make_hair_strands():
    """Opaque dark espresso hair texture for the 3D strand tubes and scalp core (512 RGB).

    Subtle lengthwise strand highlights/warm chestnut variation; no alpha, no photos.
    """
    size = 512
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    u = xx / size
    v = yy / size
    low = smooth_noise(size, 22.0, 921)
    mid = smooth_noise(size, 5.0, 922)
    fine = smooth_noise(size, 1.1, 923)
    # lengthwise fibre streaks with gentle wave; darker root, slightly warmer tips
    s1 = np.sin(u * 2.0 * np.pi * 21.0 + 2.2 * np.sin(v * 2.0 * np.pi * 2.0 + low * 2.0) + 0.6 * low)
    s2 = np.sin(u * 2.0 * np.pi * 47.0 + 1.6 * mid + 1.2 * np.sin(v * 2.0 * np.pi * 3.5 + 0.7))
    fibre = 0.5 + 0.5 * (0.62 * s1 + 32.0 / 100.0 * s2 + 0.20 * fine)
    sheen = np.clip(0.42 * fibre + 0.30 * mid + 0.20 * low + 0.14 + 0.10 * (v - 0.5), 0.0, 1.0)
    base = np.array([31.0, 20.0, 13.0], np.float32)
    hi = np.array([80.0, 49.0, 30.0], np.float32)
    rgb = base[None, None, :] + (sheen ** 1.35)[..., None] * (hi - base)[None, None, :]
    # faint warm glints on crest fibres
    glint = np.clip((0.6 * s1 + 0.4 * s2 - 0.68) / 0.32, 0.0, 1.0) ** 2
    rgb += glint[..., None] * np.array([26.0, 16.0, 10.0], np.float32)[None, None, :]
    save_rgb(np.clip(rgb, 0, 255), "hair_strands.png")


# --------------------------------------------------------------------------- clothes
def make_tank():
    src = load_rgba(DATA / "clothes/elvs_male_athletic_tank1/wb_tex3.png")
    rgb, alpha = src[..., :3], src[..., 3]
    L = (0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]) / 255.0
    target_mean = 0.91
    b = np.clip(L + (target_mean - L.mean()), 0, 1)
    b = np.clip(target_mean + (b - target_mean) * 1.25, 0, 1)
    warm_white = np.array([236, 232, 224], np.float32)
    out = warm_white[None, None, :] * (b / target_mean)[..., None]
    h, w = rgb.shape[:2]
    x = np.arange(w)[None, :]
    rib = 0.5 + 0.5 * np.sin(2 * np.pi * x / 3.4)
    out *= (1 - 0.032 * rib)[..., None]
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
    fold1 = np.sin(2 * math.pi * (xx * 1.0 + yy * 0.35) / size + 0.9 * low)
    fold2 = np.sin(2 * math.pi * (xx * 2.0 - yy * 0.45) / size + 0.55 * mid + 0.4 * low)
    shade = (1.0 + 0.045 * low + 0.020 * mid + 0.018 * fold1 + 0.013 * fold2
             + 0.010 * twill + 0.004 * weave + 0.009 * fine)
    base = np.array([224, 208, 182], np.float32)
    rgb = np.clip(base[None, None, :] * shade[..., None], 0, 255)
    rgb[..., 0] += 4.0 * low
    rgb[..., 2] -= 3.0 * low
    rgb = np.clip(rgb, 0, 255)
    rgba = np.dstack([rgb, np.full((size, size), 255.0, np.float32)])
    save_rgba(rgba, "shorts_cream.png")
    height = 0.10 * twill + 0.05 * weave + 0.45 * fold1 + 0.30 * fold2 + 0.25 * low
    save_rgb(normal_from_height(height, strength=1.1), "shorts_normal.png")



# --------------------------------------------------------------------------- mouth interior
def make_mouth_interior():
    """Tiny painted mouth interior for the hidden `Mateo_Mouth` panel (512x256).

    u = left..right across the mouth, v = bottom..top. The closed lip seam sits at
    v~0.52; when `jaw_open` parts the lips the exposed lens shows a row of ivory
    upper incisors at its top, dark oral cavity and a muted tongue below.
    Drawn procedurally, no reference pixels.
    """
    W, H = 512, 256
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    u = xx / (W - 1.0)
    v = 1.0 - yy / (H - 1.0)
    rng = np.random.default_rng(551)
    # deep burgundy oral cavity with darker outer rim
    radial = np.sqrt(((u - 0.5) / 0.50) ** 2 + ((v - 0.46) / 0.42) ** 2)
    shade = np.clip(1.0 - 0.62 * radial, 0.18, 1.0)
    rgb = np.zeros((H, W, 3), np.float32)
    rgb[..., 0] = 54 * shade + 5
    rgb[..., 1] = 13 * shade + 2
    rgb[..., 2] = 15 * shade + 2
    # tongue in the lower opening
    tongue = np.exp(-0.5 * (((u - 0.50) / 0.21) ** 2 + ((v - 0.17) / 0.080) ** 2))
    tc = np.array([132, 58, 62], np.float32)
    rgb = rgb * (1 - 0.86 * tongue[..., None]) + tc * (0.86 * tongue[..., None])
    # upper gum (mostly hidden under the upper lip)
    gum = np.exp(-0.5 * ((v - 0.55) / 0.050) ** 2) * (1.0 - _smoothstep(np.abs(u - 0.50), 0.25, 0.33))
    gc = np.array([128, 60, 66], np.float32)
    rgb = rgb * (1 - 0.75 * gum[..., None]) + gc * (0.75 * gum[..., None])
    # six rounded upper incisors spanning the visible arch (slightly varied widths)
    teeth_edges = [0.255, 0.333, 0.408, 0.5, 0.592, 0.667, 0.745]
    for k in range(6):
        u0, u1 = teeth_edges[k], teeth_edges[k + 1]
        cx = 0.5 * (u0 + u1)
        hw = 0.5 * (u1 - u0) * 0.90
        top = 0.515 - 0.012 * (k in (0, 5))
        bot = 0.335 + 0.018 * (abs(k - 2.5) > 1.5)
        du = np.abs(u - cx) / hw
        dv = np.abs(v - 0.5 * (top + bot)) / (0.5 * (top - bot))
        # rounded rectangle (superellipse)
        q = (np.clip(du, 0, 2) ** 6 + np.clip(dv, 0, 2) ** 6) ** (1.0 / 6.0)
        m = 1.0 - _smoothstep(q, 0.86, 1.02)
        # vertical shading: brighter body, slightly darker incisal edge at bottom
        t = np.clip((v - bot) / max(1e-4, top - bot), 0.0, 1.0)
        tooth = np.zeros((H, W, 3), np.float32)
        tooth[..., 0] = 196 + 30 * t
        tooth[..., 1] = 182 + 28 * t
        tooth[..., 2] = 156 + 24 * t
        tooth += rng.normal(0, 1.8, (H, W, 1)).astype(np.float32)
        rgb = rgb * (1 - 0.97 * m[..., None]) + tooth * (0.97 * m[..., None])
    # soft focus and warm interior tone near the corners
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
    make_skin_hairy(face_masks)
    make_skin_maps()
    make_hair_strands()
    make_brows_lashes()
    make_eyes()
    make_tank()
    make_shorts()
    make_mouth_interior()
    print("MPFB_TEXTURES_READY", OUT)

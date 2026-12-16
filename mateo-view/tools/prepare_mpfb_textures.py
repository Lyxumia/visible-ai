#!/usr/bin/env python3
"""Derive the MATEO VIEW texture set from installed MPFB2/MakeHuman assets.

Requires the MPFB2 extension and asset packs installed by tools/install_mpfb.sh.
Reads the free source assets read-only; writes only into assets/mpfb_textures/.

Outputs:
  skin_tan.png, skin_tan_hairy.png, hair_dark.png, eyebrow_dark.png, eyes_brown.png,
  tank_white.png, tank_normal.png, shorts_cream.png, shorts_normal.png
The central reference images are only used conceptually (colours/proportions);
no pixels are copied into the face or any photo-mask.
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


# --------------------------------------------------------------------------- skin
def make_skin():
    src = load_rgba(DATA / "skins/young_caucasian_male/young_lightskinned_male_diffuse.png")[..., :3]
    H, S, V = rgb2hsv(src)
    mH, mS, mV = np.median(H), np.median(S), np.median(V)
    tH, tS, tV = 30.0, 0.44, 0.64
    H2 = (H + (tH - mH)) % 360.0
    S2 = np.clip(S * (tS / mS), 0, 1)
    V2 = np.clip(V + (tV - mV), 0, 1)
    save_rgb(hsv2rgb(H2, S2, V2), "skin_tan.png")


def _smoothstep(x, a, b):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def add_stubble(base_rgba: Image.Image) -> Image.Image:
    """Bake a short 3-day beard + moustache + sideburn stubble into the skin texture (UV space)."""
    polys_path = ROOT / "tools" / "beard_uv_polys.json"
    if not polys_path.is_file():
        return base_rgba
    polys = json.loads(polys_path.read_text())
    W, H = base_rgba.size
    mask = np.zeros((H, W), np.float32)

    def weight(c, n):
        x, y, z = c
        if n[1] > -0.10:
            return 0.0
        a = abs(x)
        # anatomical layout of the MPFB head: mouth center z~1.654, nose tip z~1.69, chin/jaw z~1.59-1.645
        w_chin = _smoothstep(z, 1.592, 1.607) * (1 - _smoothstep(z, 1.640, 1.658)) * (1 - _smoothstep(a, 0.050, 0.078))
        w_moust = _smoothstep(z, 1.671, 1.680) * (1 - _smoothstep(z, 1.690, 1.701)) * _smoothstep(a, 0.006, 0.015) * (1 - _smoothstep(a, 0.035, 0.049))
        w_side = _smoothstep(z, 1.642, 1.665) * (1 - _smoothstep(z, 1.700, 1.722)) * _smoothstep(a, 0.056, 0.070) * (1 - _smoothstep(a, 0.083, 0.094))
        w = max(w_chin * 0.88, w_moust * 0.92, w_side * 0.66)
        lip = np.exp(-(((a / 0.034) ** 2 + ((z - 1.653) / 0.018) ** 2)) * 1.6)
        return float(np.clip(w * (1.0 - min(1.0, lip * 1.25)), 0.0, 1.0))

    for p in polys:
        w = weight(p["c"], p["n"])
        if w <= 0.01:
            continue
        pts = np.array([[u * W, (1.0 - v) * H] for u, v in p["uv"]], np.float32)
        cv2.fillPoly(mask, [np.round(pts * 8).astype(np.int32)], float(w), lineType=cv2.LINE_AA, shift=3)
    mask = cv2.GaussianBlur(mask, (0, 0), 2.2)

    rgb = np.asarray(base_rgba.convert("RGB")).astype(np.float32).copy()
    rng = np.random.default_rng(42)
    fine = cv2.GaussianBlur(rng.random((H, W)).astype(np.float32), (0, 0), 0.8)
    fine = (fine - fine.mean()) / (fine.std() + 1e-6)
    mid = cv2.GaussianBlur(rng.normal(0, 1, (H, W)).astype(np.float32), (0, 0), 10.0)
    mid = mid / (mid.std() + 1e-6)
    alpha = np.clip(mask * (0.46 + 0.10 * mid + 0.16 * fine), 0.0, 0.66)
    col = np.array([66, 47, 34], np.float32)
    out = rgb * (1 - alpha[..., None]) + col[None, None, :] * alpha[..., None]
    # fine short stubble hairs inside the beard region
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    ys, xs = np.where(mask > 0.18)
    if len(xs):
        idxs = rng.choice(len(xs), size=min(26000, len(xs)), replace=False)
        for idx in idxs:
            x, y = int(xs[idx]), int(ys[idx])
            m = float(mask[y, x])
            ln = rng.uniform(2.0, 5.5) * (W / 2048.0)
            ang = rng.uniform(0, 2 * math.pi)
            d.line([(x, y), (x + math.cos(ang) * ln, y + math.sin(ang) * ln)],
                   fill=(35, 24, 16, int(255 * rng.uniform(0.22, 0.58) * m)), width=1)
    ovn = np.asarray(ov).astype(np.float32)
    al = ovn[..., 3:4] / 255.0
    out = out * (1 - al) + ovn[..., :3] * al
    out = np.clip(out, 0, 255).astype(np.uint8)
    return Image.fromarray(out, "RGB").convert("RGBA")


def make_skin_hairy():
    base_path = OUT / "skin_tan.png"
    mask_path = OUT / "skin_hair_mask.png"
    base = add_stubble(Image.open(base_path).convert("RGBA"))
    W, H = base.size
    mask = np.asarray(Image.open(mask_path).convert("L"), dtype=np.float32) / 255.0
    if mask.shape != (H, W):
        mask = cv2.resize(mask, (W, H), interpolation=cv2.INTER_LINEAR)
    rng = np.random.default_rng(20261216)
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    want = 4200
    attempts = 0
    drawn = 0
    S = W / 2048.0
    while drawn < want and attempts < want * 10:
        attempts += 1
        x = rng.uniform(0, W)
        y = rng.uniform(0, H)
        m = mask[int(y) % H, int(x) % W]
        if m < 0.62:
            continue
        if m < 0.9 and rng.random() > 0.25:
            continue
        ln = rng.uniform(5.0, 12.0) * S
        ang = rng.uniform(0, 2 * math.pi)
        curl = rng.normal(0, 0.38)
        amp = rng.uniform(0.35, 0.85) * S
        a = int(255 * rng.uniform(0.10, 0.32) * (0.65 if m < 0.9 else 1.0))
        col = (
            int(np.clip(82 + rng.normal(0, 8), 45, 120)),
            int(np.clip(57 + rng.normal(0, 6), 30, 95)),
            int(np.clip(39 + rng.normal(0, 4), 18, 70)),
            a,
        )
        pts = []
        for i in range(6):
            t = i / 5.0
            aa = ang + curl * (t - 0.5)
            px = x + math.cos(aa) * ln * t + math.sin(t * math.pi) * amp * math.cos(ang + 1.57)
            py = y + math.sin(aa) * ln * t + math.sin(t * math.pi) * amp * math.sin(ang + 1.57)
            pts.append((px, py))
        d.line(pts, fill=col, width=2 if rng.random() < 0.05 * S else 1)
        drawn += 1
    ov = np.asarray(overlay).copy()
    ov[..., 3] = (ov[..., 3].astype(np.float32) * np.clip(mask * 1.15, 0, 1)).astype(np.uint8)
    out = Image.alpha_composite(base, Image.fromarray(ov, "RGBA"))
    # 1024 px is plenty for the 800x1280 target and keeps mobile texture memory low
    out = out.resize((1024, 1024), Image.LANCZOS).convert("RGB")
    out.save(OUT / "skin_tan_hairy.png", optimize=True)
    print(f"skin_tan_hairy.png: {drawn} hair strokes")


# --------------------------------------------------------------------------- hair / beard / brows
def make_hair():
    src = load_rgba(DATA / "hair/short02/short02_diffuse.png")
    rgb, alpha = src[..., :3], src[..., 3]
    L = (0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]) / 255.0
    Ln = np.clip(L / np.percentile(L[alpha > 128], 88), 0.0, 1.25)
    # dark espresso brown: warm highlights, no orange cast
    V = 0.040 + 0.275 * (Ln ** 1.18)
    R = np.clip(V * 255.0 * 0.70, 0, 255)
    G = np.clip(V * 255.0 * 0.55, 0, 255)
    B = np.clip(V * 255.0 * 0.48, 0, 255)
    # keep a little of the natural strand hue variation
    Hh, Ss, Vv = rgb2hsv(rgb)
    R = np.clip(0.82 * R + 0.18 * R * (1 + 0.10 * np.sin(Hh * 0.2)), 0, 255)
    out = np.dstack([R, G, B, alpha])
    # 1024 px keeps the 800x1280 portrait crisp while saving ~12 MiB of texture memory
    im = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), 'RGBA').resize((1024, 1024), Image.LANCZOS)
    im.save(OUT / 'hair_dark.png', optimize=True)


def make_brows_lashes():
    # eyebrows: darken + thicken/densify the sparse source alpha so they read as strong male brows
    src = load_rgba(DATA / "eyebrows/eyebrow001/eyebrow001.png")
    alpha = src[..., 3] / 255.0
    # dilate softly and boost coverage of fine hairs, keep soft grain
    a1 = cv2.GaussianBlur(alpha, (0, 0), 0.65)
    a2 = cv2.dilate(alpha, np.ones((3, 3), np.uint8), iterations=1)
    a = np.clip(np.maximum(alpha * 1.75, a1 * 2.1) * 0.72 + a2 * 0.48, 0.0, 1.0)
    a = np.clip((a - 0.06) / 0.86, 0.0, 1.0)
    color = np.array([38, 24, 15], np.float32)
    rgb = np.tile(color[None, None, :], (alpha.shape[0], alpha.shape[1], 1))
    save_rgba(np.dstack([rgb, a * 255.0]), "eyebrow_dark.png")



def make_eyes():
    src = load_rgba(DATA / "eyes/materials/brown_eye.png")
    r, g, b = src[..., 0], src[..., 1], src[..., 2]
    iris = (r > g * 1.35) & (r > b * 1.6) & (r > 45)
    L = 0.299 * r + 0.587 * g + 0.114 * b
    nr = np.where(iris, np.clip(L * 1.12 + 6, 0, 255), r * 0.93 + 4)
    ng = np.where(iris, np.clip(L * 0.78 + 2, 0, 255), g * 0.92 + 4)
    nb = np.where(iris, np.clip(L * 0.58 + 2, 0, 255), b * 0.90 + 3)
    src[..., 0], src[..., 1], src[..., 2] = nr, ng, nb
    save_rgba(src, "eyes_brown.png")


# --------------------------------------------------------------------------- clothes
def make_tank():
    src = load_rgba(DATA / "clothes/elvs_male_athletic_tank1/wb_tex3.png")
    rgb, alpha = src[..., :3], src[..., 3]
    L = (0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]) / 255.0
    target_mean = 0.93
    b = np.clip(L + (target_mean - L.mean()), 0, 1)
    b = np.clip(target_mean + (b - target_mean) * 1.25, 0, 1)
    warm_white = np.array([242, 238, 231], np.float32)
    out = warm_white[None, None, :] * (b / target_mean)[..., None]
    h, w = rgb.shape[:2]
    x = np.arange(w)[None, :]
    rib = 0.5 + 0.5 * np.sin(2 * np.pi * x / 3.4)
    out *= (1 - 0.026 * rib)[..., None]
    # subtle vertical cotton ribs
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
    # soft drape folds (low frequency, vertical-ish) + hem/wrinkle bands
    fold1 = np.sin(2 * math.pi * (xx * 1.0 + yy * 0.35) / size + 0.9 * low)
    fold2 = np.sin(2 * math.pi * (xx * 2.0 - yy * 0.45) / size + 0.55 * mid + 0.4 * low)
    shade = (1.0 + 0.045 * low + 0.020 * mid + 0.018 * fold1 + 0.013 * fold2
             + 0.010 * twill + 0.004 * weave + 0.009 * fine)
    # warm cream / off-white like the reference shorts
    base = np.array([226, 208, 180], np.float32)
    rgb = np.clip(base[None, None, :] * shade[..., None], 0, 255)
    # gentle warm/cool tint variation in the folds
    rgb[..., 0] += 4.0 * low
    rgb[..., 2] -= 3.0 * low
    rgb = np.clip(rgb, 0, 255)
    rgba = np.dstack([rgb, np.full((size, size), 255.0, np.float32)])
    save_rgba(rgba, "shorts_cream.png")
    height = 0.10 * twill + 0.05 * weave + 0.45 * fold1 + 0.30 * fold2 + 0.25 * low
    save_rgb(normal_from_height(height, strength=1.1), "shorts_normal.png")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    make_skin()
    make_skin_hairy()
    make_hair()
    make_brows_lashes()
    make_eyes()
    make_tank()
    make_shorts()
    print("MPFB_TEXTURES_READY", OUT)

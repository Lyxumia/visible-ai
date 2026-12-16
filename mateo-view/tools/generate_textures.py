#!/usr/bin/env python3
"""Generate the texture set for MATEO VIEW from local, free sources.

Inputs (read-only, existing repository references):
  ../assets/avatar/mateo_v2/face_master.png   (approved master face)
  ../assets/avatar/mateo_v2/base_standing.jpg (body / outfit colour reference)

Outputs:
  ../assets/textures/*.png  (source textures for Blender + packed into GLB)

The script is deterministic. It never writes outside mateo-view/.
"""
from __future__ import annotations

import math
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent.parent
REPO = HERE.parent
OUT = HERE / "assets" / "textures"
OUT.mkdir(parents=True, exist_ok=True)
REF_FACE = REPO / "assets" / "avatar" / "mateo_v2" / "face_master.png"

rng = np.random.default_rng(20261216)


def save_rgb(name: str, arr: np.ndarray) -> None:
    arr = np.clip(arr, 0, 255).astype(np.uint8)
    Image.fromarray(arr, "RGB").save(OUT / name, optimize=True)
    print(f"wrote {name} {arr.shape[1]}x{arr.shape[0]}")


def tileable_noise(size: int, sigma: float, seed_shift: int = 0) -> np.ndarray:
    """Smooth noise in [-1, 1], exactly periodic in U and V (FFT Gaussian filter)."""
    r = np.random.default_rng(1000 + seed_shift)
    white = r.standard_normal((size, size)).astype(np.float32)
    fy = np.fft.fftfreq(size)[:, None]
    fx = np.fft.fftfreq(size)[None, :]
    filt = np.exp(-2.0 * (math.pi * sigma) ** 2 * (fx * fx + fy * fy))
    big = np.real(np.fft.ifft2(np.fft.fft2(white) * filt)).astype(np.float32)
    big -= big.mean()
    big /= (np.abs(big).max() + 1e-6)
    return big


def normal_from_height(height: np.ndarray, strength: float = 2.0) -> np.ndarray:
    """Tangent-space normal map (OpenGL / Godot convention) from a height field."""
    h = cv2.GaussianBlur(height.astype(np.float32), (0, 0), 0.6)
    gx = cv2.Sobel(h, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(h, cv2.CV_32F, 0, 1, ksize=3)
    nx = -gx * strength
    ny = gy * strength  # image rows go down, V goes up
    nz = np.ones_like(nx)
    n = np.stack([nx, ny, nz], axis=-1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return (n * 0.5 + 0.5) * 255.0


# --------------------------------------------------------------------------- face
def make_face_master() -> None:
    """Approved master face as a head texture.

    The front half of the head samples this image with an orthographic projection
    (x -> u, z -> v).  At the silhouette we extend the nearest valid hair/skin
    pixel so the curved 3D rim never samples the beige studio wall.
    """
    src = np.array(Image.open(REF_FACE).convert("RGB"))
    h, w = src.shape[:2]
    assert (w, h) == (1024, 1024), (w, h)

    # conservative silhouette of the head/hair in the 1024 master (row, x_left, x_right)
    sil = [
        (10, 430, 592), (30, 360, 672), (60, 312, 714), (100, 296, 732),
        (150, 286, 744), (200, 279, 752), (250, 276, 756), (300, 281, 744),
        (350, 281, 738), (400, 291, 733), (450, 330, 708), (500, 345, 690),
        (550, 360, 670), (600, 375, 653), (650, 410, 621), (685, 445, 586),
        (704, 485, 550),
    ]
    ys = np.array([r[0] for r in sil], dtype=np.float32)
    lo = np.array([r[1] for r in sil], dtype=np.float32)
    hi = np.array([r[2] for r in sil], dtype=np.float32)

    out = src.copy()
    yy = np.arange(h)
    yc = np.clip(yy, ys[0], ys[-1])
    left = np.interp(yc, ys, lo)
    right = np.interp(yc, ys, hi)
    xx = np.arange(w)
    for y in range(h):
        xl, xr = int(round(left[y])), int(round(right[y]))
        if xl > 0:
            out[y, :xl] = src[int(round(yc[y])), xl]
        if xr < w - 1:
            out[y, xr + 1:] = src[int(round(yc[y])), xr]
    save_rgb("face_master_head.png", out)


# --------------------------------------------------------------------- skin / hair
def draw_hairs(img: np.ndarray, count: int, length=(5, 15), alpha=(0.35, 0.85),
               flow_deg: float = 90.0, curl: float = 0.35, seed: int = 7,
               color=(42, 26, 15), thick_p=0.08) -> np.ndarray:
    """Draw tileable body/facial hair strokes onto an RGB uint8 array (in place)."""
    H, W = img.shape[:2]
    base = Image.fromarray(img, "RGB").convert("RGBA")
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    r = np.random.default_rng(seed)
    flow = math.radians(flow_deg)
    for _ in range(count):
        x = r.uniform(0, W)
        y = r.uniform(0, H)
        ang = flow + r.normal(0, 0.32)
        ln = r.uniform(*length) * (W / 1024.0)
        c = r.normal(0, curl)
        a = int(255 * r.uniform(*alpha))
        col = (
            int(np.clip(color[0] + r.normal(0, 10), 10, 110)),
            int(np.clip(color[1] + r.normal(0, 7), 8, 80)),
            int(np.clip(color[2] + r.normal(0, 5), 5, 60)),
            a,
        )
        width = 2 if r.random() < thick_p else 1
        pts = []
        steps = 4
        for i in range(steps + 1):
            t = i / steps
            aa = ang + c * (t - 0.5)
            px = x + math.cos(aa) * ln * t
            py = y + math.sin(aa) * ln * t
            pts.append((px, py))
        for dx in (-W, 0, W):
            for dy in (-H, 0, H):
                if max(p[0] for p in pts) + dx < 0 or min(p[0] for p in pts) + dx > W:
                    continue
                if max(p[1] for p in pts) + dy < 0 or min(p[1] for p in pts) + dy > H:
                    continue
                d.line([(p[0] + dx, p[1] + dy) for p in pts], fill=col, width=width)
    out = Image.alpha_composite(base, ov).convert("RGB")
    return np.array(out)


def make_skin_textures() -> None:
    # Base tone calibrated against the lit shoulders/neck of the master face.
    base = np.array([201, 151, 112], dtype=np.float32)

    def skin_field(size: int, seed: int) -> np.ndarray:
        low = tileable_noise(size, size * 0.05, seed)
        mid = tileable_noise(size, size * 0.012, seed + 3)
        micro = tileable_noise(size, 1.1, seed + 5)
        field = np.empty((size, size, 3), np.float32)
        field[..., 0] = base[0] + low * 7.5 + mid * 5.0 + micro * 2.6
        field[..., 1] = base[1] + low * 6.0 + mid * 4.4 + micro * 2.2
        field[..., 2] = base[2] + low * 5.0 + mid * 3.6 + micro * 1.8
        # warmer redness in patches, olives in others
        red = tileable_noise(size, size * 0.03, seed + 11)
        field[..., 0] += red * 3.0
        field[..., 2] -= red * 2.0
        # pores: sparse tiny dark specks
        r = np.random.default_rng(seed + 50)
        pores = np.zeros((size, size), np.float32)
        ys = r.integers(0, size, size * 3)
        xs = r.integers(0, size, size * 3)
        pores[ys, xs] = r.uniform(0.3, 0.8, size * 3)
        pores = cv2.GaussianBlur(pores, (0, 0), size / 900.0)
        field -= pores[..., None] * np.array([34, 28, 22], np.float32)
        return np.clip(field, 0, 255).astype(np.uint8)

    # Dense, natural body hair for arms & legs (tileable 1024)
    limbs = skin_field(1024, 21)
    limbs = draw_hairs(limbs, 13000, length=(8, 24), alpha=(0.30, 0.80), flow_deg=88,
                       curl=0.70, seed=31, color=(48, 30, 18), thick_p=0.06)
    save_rgb("skin_limbs_albedo.png", limbs)

    # Torso / neck: sparse natural hair and soft skin
    body = skin_field(512, 22)
    body = draw_hairs(body, 950, length=(4, 10), alpha=(0.25, 0.60), flow_deg=90,
                      curl=0.55, seed=33, color=(52, 33, 20), thick_p=0.05)
    save_rgb("skin_body_albedo.png", body)

    # Hands, feet, ears: nearly hairless, slightly lighter
    hands = skin_field(512, 23).astype(np.float32)
    hands[..., 0] += 4
    hands[..., 1] += 3
    hands[..., 2] += 2
    hands = np.clip(hands, 0, 255).astype(np.uint8)
    hands = draw_hairs(hands, 220, length=(3, 8), alpha=(0.16, 0.40), flow_deg=90,
                       curl=0.4, seed=35, color=(54, 36, 22), thick_p=0.02)
    save_rgb("skin_hands_albedo.png", hands)


def make_hair_texture() -> None:
    size = 512
    r = np.random.default_rng(77)
    # directional strands: vertical waviness in U, stretched in V
    cols = r.standard_normal((1, 96)).astype(np.float32)
    cols = cv2.resize(cols, (size, 1), interpolation=cv2.INTER_CUBIC)[0]
    rows = np.linspace(0, 1, size, dtype=np.float32)[:, None]
    warp = np.zeros((size, size), np.float32)
    for k, amp in enumerate((0.9, 0.55, 0.35)):
        ph = r.uniform(0, 6.28)
        warp += amp * np.sin(2 * math.pi * (rows * (1.0 + k * 0.8) + ph))
    warp *= (1.0 / 3.0) * (size / 512)
    xx = np.arange(size, dtype=np.float32)[None, :] + warp
    li = (xx % size).astype(np.int32)
    v = cols[li]
    v2 = np.random.default_rng(78).standard_normal((1, 256)).astype(np.float32)
    v2 = cv2.resize(v2, (size, 1), interpolation=cv2.INTER_CUBIC)[0]
    v2 = np.tile(v2[None, :], (size, 1)) * 0.6
    strand = np.clip(0.5 + 0.28 * v + 0.16 * np.sin((np.arange(size)[:, None] * 0.09) + warp * 0.7), 0, 1)
    highlight = np.clip((v2 + v * 0.5) * 0.5 + 0.08, 0, 1) ** 2.2
    img = np.empty((size, size, 3), np.float32)
    dark = np.array([20, 12, 8], np.float32)
    light = np.array([72, 46, 28], np.float32)
    img[...] = dark + (light - dark) * (strand[..., None] * 0.55 + highlight[..., None] * 0.22)
    # subtle low-frequency variation
    low = tileable_noise(size, 22, 99)[..., None] * 6
    img += low
    save_rgb("hair_albedo.png", img)


# ------------------------------------------------------------------------- fabrics
def make_tank_texture() -> None:
    size = 1024
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    half = size // 2
    # two panels (front = left half, back = right half) with vertical cotton ribbing
    u_local = (xx % half) / half
    ribs = np.sin(2 * math.pi * u_local * 54)
    ribs += 0.18 * np.sin(2 * math.pi * u_local * 108 + 0.9)
    # fine knit + longitudinal cotton fibres
    r = np.random.default_rng(101)
    fine = r.standard_normal((size, size)).astype(np.float32)
    fine = cv2.GaussianBlur(fine, (0, 0), 0.7)
    fine /= np.abs(fine).max() + 1e-6
    low = tileable_noise(size, 42, 103)
    height = ribs * 0.75 + fine * 0.18 + low * 0.08

    # soft white cotton, slightly warmer in the ribs' valleys
    shade = ribs * 0.8 + fine * 1.2 + low * 2.2
    rgb = np.empty((size, size, 3), np.float32)
    rgb[..., 0] = 246 + shade
    rgb[..., 1] = 243 + shade * 0.98
    rgb[..., 2] = 237 + shade * 0.93
    # panel seam: faint darker line between atlas halves and at outer edges
    seam = np.zeros((size, size), np.float32)
    seam[:, half - 2:half + 2] = 1
    seam[:, 0:2] = 1
    seam[:, -2:] = 1
    seam = cv2.GaussianBlur(seam, (0, 0), 1.2)
    rgb -= seam[..., None] * np.array([10, 10, 10], np.float32)
    save_rgb("tank_albedo.png", rgb)
    save_rgb("tank_normal.png", normal_from_height(height, strength=1.35))


def make_shorts_texture() -> None:
    size = 1024
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    # diagonal cotton twill
    twill = np.sin(2 * math.pi * (xx + yy) / 7.0)
    twill2 = np.sin(2 * math.pi * (xx - yy) / 9.0 + 0.7)
    r = np.random.default_rng(111)
    fine = r.standard_normal((size, size)).astype(np.float32)
    fine = cv2.GaussianBlur(fine, (0, 0), 0.6)
    fine /= np.abs(fine).max() + 1e-6
    low = tileable_noise(size, 56, 113)
    height = twill * 0.45 + twill2 * 0.2 + fine * 0.25 + low * 0.1

    shade = twill * 1.3 + fine * 1.8 + low * 3.0
    rgb = np.empty((size, size, 3), np.float32)
    rgb[..., 0] = 236 + shade
    rgb[..., 1] = 225 + shade * 0.96
    rgb[..., 2] = 202 + shade * 0.90
    save_rgb("shorts_albedo.png", rgb)
    save_rgb("shorts_normal.png", normal_from_height(height, strength=2.1))


if __name__ == "__main__":
    make_face_master()
    make_skin_textures()
    make_hair_texture()
    make_tank_texture()
    make_shorts_texture()
    print("TEXTURES_DONE", OUT)

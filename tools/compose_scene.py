#!/usr/bin/env python3
"""Compose a photoreal character cutout over a separately generated environment layer.

Creates natural depth: soft ambient separation shadow, directional cast shadow and a contact shadow on the floor,
then writes:
  env.png   – clean environment layer (same canvas)
  char.png  – RGBA character layer (same canvas, ready for breathing/sway animation in the rig)
  base.jpg  – final composite (poster / preview)
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter


def _shift_alpha(alpha: np.ndarray, dx: int, dy: int) -> np.ndarray:
    out = np.zeros_like(alpha)
    h, w = alpha.shape
    sx0, sx1 = max(0, -dx), min(w, w - dx)
    sy0, sy1 = max(0, -dy), min(h, h - dy)
    if sx1 > sx0 and sy1 > sy0:
        out[sy0 + dy:sy1 + dy, sx0 + dx:sx1 + dx] = alpha[sy0:sy1, sx0:sx1]
    return out


def _blur(arr: np.ndarray, radius: float) -> np.ndarray:
    im = Image.fromarray(np.clip(arr * 255.0, 0, 255).astype(np.uint8))
    return np.asarray(im.filter(ImageFilter.GaussianBlur(radius)), dtype=np.float32) / 255.0


def compose(
    char_path: Path, env_path: Path, out_dir: Path, name: str,
    size: tuple[int, int] = (1024, 1536),
    char_scale: float = 1.0, dx: int = 0, dy: int = 0,
    bottom_frac: float | None = None, center_x_frac: float | None = None,
    floor_shadow: bool = True, floor_shadow_strength: float = 0.62,
    cast_dx: int = 34, cast_dy: int = 6, cast_strength: float = 0.30, cast_blur: float = 16.0,
    ambient_dx: int = 20, ambient_dy: int = 0, ambient_strength: float = 0.30, ambient_blur: float = 38.0,
    grade: dict | None = None,
) -> dict:
    W, H = size
    env = Image.open(env_path).convert("RGB").resize((W, H), Image.LANCZOS)
    env_arr = np.asarray(env, dtype=np.float32)

    char = Image.open(char_path).convert("RGBA")
    cw, ch = char.size
    sw, sh = int(round(cw * char_scale)), int(round(ch * char_scale))
    if (sw, sh) != (cw, ch):
        char = char.resize((sw, sh), Image.LANCZOS)
    c_arr = np.asarray(char, dtype=np.float32)
    alpha = c_arr[..., 3] / 255.0

    # placement: optional bottom / horizontal-center anchoring
    ys, xs = np.where(alpha > 0.05)
    if len(xs) == 0:
        raise RuntimeError("empty character alpha")
    if center_x_frac is not None:
        dx = int(round(center_x_frac * W - (xs.min() + xs.max()) / 2.0))
    if bottom_frac is not None:
        dy = int(round(bottom_frac * H - ys.max()))
    px, py = dx, dy

    # full-canvas character layer
    canvas_char = np.zeros((H, W, 4), dtype=np.float32)
    x0, y0 = max(0, px), max(0, py)
    x1, y1 = min(W, px + sw), min(H, py + sh)
    sx0, sy0 = x0 - px, y0 - py
    sx1, sy1 = sx0 + (x1 - x0), sy0 + (y1 - y0)
    canvas_char[y0:y1, x0:x1] = c_arr[sy0:sy1, sx0:sx1]
    full_a = canvas_char[..., 3] / 255.0

    # ---- shadows on the environment
    # 1) broad ambient separation shadow (behind/right of character)
    amb = _blur(_shift_alpha(full_a, ambient_dx, ambient_dy), ambient_blur)
    env_shadow = env_arr * (1.0 - ambient_strength * amb[..., None])
    # 2) directional cast shadow
    cast = _blur(_shift_alpha(full_a, cast_dx, cast_dy), cast_blur)
    env_shadow = env_shadow * (1.0 - cast_strength * cast[..., None])
    # 3) contact shadow on the floor under the lowest part of the silhouette
    if floor_shadow and len(xs):
        feet_mask = np.zeros((H, W), dtype=np.float32)
        lowest = ys.max()  # in char-local coords
        band_h = max(10.0, ch * 0.10)
        local_band = alpha[int(max(0, lowest - band_h)):int(lowest) + 1, :]
        ys_b, xs_b = np.where(local_band > 0.1)
        if len(xs_b):
            cx = px + (xs_b.min() + xs_b.max()) / 2.0
            width = (xs_b.max() - xs_b.min()) * 1.25
            cy = py + lowest
            yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
            ell = (((xx - cx) / max(30.0, width * 0.55)) ** 2 + ((yy - cy) / max(8.0, H * 0.014)) ** 2)
            contact = np.clip(1.0 - ell, 0, 1) ** 1.4
            contact = _blur(contact, 10.0)
            env_shadow = env_shadow * (1.0 - floor_shadow_strength * contact[..., None])

    # ---- color grade of character (optional, gentle warm balance to match environment)
    char_rgb = canvas_char[..., :3].copy()
    if grade:
        char_rgb *= np.array([grade.get("r", 1.0), grade.get("g", 1.0), grade.get("b", 1.0)], dtype=np.float32)
        char_rgb += np.array([grade.get("add_r", 0.0), grade.get("add_g", 0.0), grade.get("add_b", 0.0)], dtype=np.float32)

    # ---- final composite
    base = env_shadow * (1.0 - full_a[..., None]) + char_rgb * full_a[..., None]
    base = np.clip(base, 0, 255).astype(np.uint8)

    out_dir.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.clip(env_arr, 0, 255).astype(np.uint8)).save(out_dir / f"env_{name}.png")
    char_out = np.dstack([np.clip(char_rgb, 0, 255), np.clip(full_a * 255.0, 0, 255)]).astype(np.uint8)
    Image.fromarray(char_out, "RGBA").save(out_dir / f"char_{name}.png")
    Image.fromarray(base).save(out_dir / f"base_{name}.jpg", quality=95, subsampling=0)
    # debug preview with visible char bounds
    info = {
        "name": name, "size": [W, H], "placement": {"dx": px, "dy": py, "sw": sw, "sh": sh},
        "alpha_bbox": [int(x0), int(y0), int(x1), int(y1)],
    }
    return info


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--char", required=True)
    ap.add_argument("--env", required=True)
    ap.add_argument("--out", required=True, help="output directory (usually assets/avatar/mateo_v2)")
    ap.add_argument("--name", required=True)
    ap.add_argument("--width", type=int, default=1024)
    ap.add_argument("--height", type=int, default=1536)
    ap.add_argument("--char-scale", type=float, default=1.0)
    ap.add_argument("--dx", type=int, default=0)
    ap.add_argument("--dy", type=int, default=0)
    ap.add_argument("--bottom-frac", type=float, default=None)
    ap.add_argument("--center-x-frac", type=float, default=None)
    ap.add_argument("--no-floor-shadow", action="store_true")
    ap.add_argument("--floor-strength", type=float, default=0.62)
    ap.add_argument("--cast-dx", type=int, default=34)
    ap.add_argument("--cast-strength", type=float, default=0.30)
    ap.add_argument("--ambient-strength", type=float, default=0.30)
    args = ap.parse_args()
    info = compose(
        Path(args.char), Path(args.env), Path(args.out), args.name,
        size=(args.width, args.height), char_scale=args.char_scale, dx=args.dx, dy=args.dy,
        bottom_frac=args.bottom_frac, center_x_frac=args.center_x_frac,
        floor_shadow=not args.no_floor_shadow, floor_shadow_strength=args.floor_strength,
        cast_dx=args.cast_dx, cast_strength=args.cast_strength, ambient_strength=args.ambient_strength,
    )
    print(json.dumps(info, ensure_ascii=False))

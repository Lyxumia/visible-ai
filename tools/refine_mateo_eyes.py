#!/usr/bin/env python3
"""Regenerate natural eye overlays (gaze, blink stages, closed lids) for all Mateo perspectives.

Fast/idempotent: reuses existing face crops and viseme/atlas data, only updates eye sprites and atlas keys.
Run with the local talkinghead venv (OpenCV + MediaPipe landmarks available offline):
  tools/talkinghead-src/.venv/bin/python tools/refine_mateo_eyes.py
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import build_perspective_rig as bpr  # noqa: E402
import eye_overlays as eo  # noqa: E402


def _save_sprite(rgb_bgr: np.ndarray, alpha: np.ndarray, out_dirs: list[Path], url_prefix: str,
                 name: str, fx: float, fy: float, fside: float, margin: int = 6) -> dict:
    H, W = rgb_bgr.shape[:2]
    ys, xs = np.where(alpha > 0.012)
    if len(xs) == 0:
        raise RuntimeError(f"empty sprite {name}")
    x0, x1 = max(0, int(xs.min()) - margin), min(W, int(xs.max()) + 1 + margin)
    y0, y1 = max(0, int(ys.min()) - margin), min(H, int(ys.max()) + 1 + margin)
    rgb = cv2.cvtColor(rgb_bgr[y0:y1, x0:x1], cv2.COLOR_BGR2RGB)
    rgba = np.dstack([rgb, np.round(np.clip(alpha[y0:y1, x0:x1], 0, 1) * 255).astype(np.uint8)])
    im = Image.fromarray(rgba, "RGBA")
    scale = fside / 1024.0
    bx = int(round(fx + x0 * scale))
    by = int(round(fy + y0 * scale))
    bw = max(2, int(round((x1 - x0) * scale)))
    bh = max(2, int(round((y1 - y0) * scale)))
    im = im.resize((bw, bh), Image.LANCZOS)
    for d in out_dirs:
        d.mkdir(parents=True, exist_ok=True)
        im.save(d / f"{name}.webp", "WEBP", quality=92, method=5, exact=True)
    return {"file": f"{url_prefix}{name}.webp", "x": bx, "y": by, "w": bw, "h": bh}


def refine_perspective(persp: str) -> dict:
    atlas_path = (ROOT / "web/static/rig/atlas.json") if persp == "face" else (ROOT / f"web/static/rig/{persp}/atlas.json")
    if not atlas_path.exists():
        raise RuntimeError(f"atlas missing: {atlas_path}")
    atlas = json.loads(atlas_path.read_text(encoding="utf-8"))
    out_dir = (ROOT / "assets/rig/atlas") if persp == "face" else (ROOT / "assets/rig" / persp)
    web_dir = atlas_path.parent
    url_prefix = "/static/rig/" if persp == "face" else f"/static/rig/{persp}/"

    if persp == "face":
        base_bgr = cv2.imread(str(ROOT / "web/static/avatar/mateo.jpg"))
        det = bpr.detect(base_bgr)
        if det is None:
            raise RuntimeError("face landmarks missing on mateo.jpg")
        fpts = det["pts"]
        fb = atlas.get("face_box") or {"x": 0, "y": 0, "side": 1024}
        fx, fy, fside = int(fb["x"]), int(fb["y"]), int(fb["side"])
    else:
        base_src = bpr.V2 / f"base_{persp}.jpg"
        face_path, (fx, fy, fside), det0 = bpr.ensure_face_crop(persp, base_src)
        fb = atlas.get("face_box")
        if fb:
            fx, fy, fside = int(fb["x"]), int(fb["y"]), int(fb["side"])
        base_bgr = cv2.imread(str(face_path))
        det = bpr.detect(base_bgr)
        if det is None:
            raise RuntimeError(f"{persp}: face landmarks missing in {face_path}")
        fpts = det["pts"]

    eye_imgs = eo.make_gaze_pair(base_bgr, fpts)
    eye_imgs.update(eo.blink_images(base_bgr, fpts))
    updates = {}
    for name in ("gaze_left", "gaze_right", "blink_30", "blink_55", "blink_80", "blink"):
        img = eye_imgs[name]
        alpha = eo.diff_alpha(img, base_bgr)
        info = _save_sprite(img, alpha, [out_dir, web_dir], url_prefix, name, fx, fy, fside)
        updates[name] = info
        atlas[name] = info
    atlas["eye_motion"] = {
        "version": 3,
        "gaze_dx": eo.GAZE_DX,
        "blink_stages": [k for k, _ in eo.BLINK_STAGE_FRACTIONS],
    }
    for target in (atlas_path, out_dir / "atlas.json"):
        target.write_text(json.dumps(atlas, ensure_ascii=False, indent=1), encoding="utf-8")
    return {"persp": persp, "sprites": updates, "face_box": [fx, fy, fside]}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--persp", action="append", default=[])
    args = ap.parse_args()
    persps = args.persp or list(bpr.PERSPECTIVES.keys())
    for persp in persps:
        res = refine_perspective(persp)
        sizes = {k: (v["w"], v["h"]) for k, v in res["sprites"].items()}
        print(persp, "ok", sizes, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

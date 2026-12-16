#!/usr/bin/env python3
"""Refresh the synthesised closed-lip viseme_M sprite in every existing perspective atlas.

Run with the talking-head venv:
  tools/talkinghead-src/.venv/bin/python tools/sync_closed_mouth.py
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_perspective_rig import PERSPECTIVES, ROOT, V2, detect, make_closed_mouth


def sync(persp: str) -> None:
    face_path = V2 / f"face_{persp}.jpg"
    out_dir = (ROOT / "assets/rig/atlas") if persp == "face" else (ROOT / "assets/rig" / persp)
    web_dir = (ROOT / "web/static/rig") if persp == "face" else (ROOT / "web/static/rig" / persp)
    atlas_path = out_dir / "atlas.json"
    atlas = json.loads(atlas_path.read_text(encoding="utf-8"))
    meta = atlas["sprites"]["M"]
    w, h = int(meta["w"]), int(meta["h"])
    fx, fy, side = int(atlas["face_box"]["x"]), int(atlas["face_box"]["y"]), float(atlas["face_box"]["side"])
    face = cv2.imread(str(face_path))
    if face is None:
        raise RuntimeError(f"missing face crop {face_path}")
    det = detect(face)
    if det is None:
        raise RuntimeError(f"no face landmarks in {face_path}")
    closed = make_closed_mouth(face, det["pts"])
    FW = closed.shape[1]
    FH = closed.shape[0]
    x0f = (float(meta["x"]) - fx) * FW / side
    y0f = (float(meta["y"]) - fy) * FH / side
    x1f = x0f + w * FW / side
    y1f = y0f + h * FH / side
    x0, y0 = int(round(x0f)), int(round(y0f))
    x1, y1 = int(round(x1f)), int(round(y1f))
    patch = closed[max(0, y0):min(FH, y1), max(0, x0):min(FW, x1)]
    patch = cv2.addWeighted(patch, 1.55, cv2.GaussianBlur(patch, (0, 0), 1.5), -0.55, 0)
    small = cv2.resize(patch, (w, h), interpolation=cv2.INTER_LANCZOS4)
    old_path = web_dir / "viseme_M.webp"
    old = cv2.imread(str(old_path), cv2.IMREAD_UNCHANGED)
    if old is None or old.shape[0] != h or old.shape[1] != w:
        raise RuntimeError(f"existing sprite shape mismatch for {persp}: {old_path}")
    alpha = old[:, :, 3]
    rgba = np.dstack([cv2.cvtColor(small, cv2.COLOR_BGR2RGB), alpha])
    im = Image.fromarray(rgba, "RGBA")
    out_dir.mkdir(parents=True, exist_ok=True)
    web_dir.mkdir(parents=True, exist_ok=True)
    p_out = out_dir / "viseme_M.webp"
    im.save(p_out, "WEBP", quality=92, method=5, exact=True)
    shutil.copy2(p_out, old_path)
    meta.update({"t": 0.0, "frame": 0, "text": "closed lips (synthetic)", "inliers": None, "synthetic": "closed_mouth_warp"})
    atlas["sprites"]["M"] = meta
    payload = json.dumps(atlas, ensure_ascii=False, indent=1)
    for target in (out_dir / "atlas.json", web_dir / "atlas.json"):
        target.write_text(payload, encoding="utf-8")
    print(f"[{persp}] closed-mouth M synced ({w}x{h})", flush=True)


if __name__ == "__main__":
    for name in PERSPECTIVES:
        sync(name)

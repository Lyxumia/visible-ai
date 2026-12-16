#!/usr/bin/env python3
"""Build a complete full-frame rig atlas (visemes, blink, gaze) for ONE Mateo perspective.

Perspectives:
  face      – 1024x1024 portrait base (head & shoulders)
  upper     – waist-up scene (separate environment + character layer, 2:3)
  seated    – seated scene, 2:3
  standing  – standing full-body scene, 2:3

Pipeline per perspective:
  1. Face crop (square, max detail) -> neuro viseme carrier clips via Ampixa TalkingHead (offline CoreML).
  2. Pick representative frames, align them to the face crop with MediaPipe landmarks, build feathered lower-face
     write sprites and map them back into full-frame atlas coordinates.
  3. Synthesise blink/gaze overlays on the face crop and map them back the same way.
  4. Write atlas.json + sprites to assets/rig/<persp>/ and web/static/rig/<persp>/ (face stays in the legacy flat
     /static/rig/ + /static/avatar/mateo.jpg paths so existing code keeps working).

Run with the talkinghead venv (has cv2 + mediapipe):
  tools/talkinghead-src/.venv/bin/python tools/build_perspective_rig.py --persp seated
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("GLOG_minlogloglevel", "2")
os.environ.setdefault("GLOG_minloglevel", "2")

import cv2
import numpy as np
import mediapipe as mp
from PIL import Image, ImageDraw
import eye_overlays as eo

ROOT = Path(__file__).resolve().parent.parent
V2 = ROOT / "assets/avatar/mateo_v2"
CLIPS_AUDIO = ROOT / "assets/rig_mateo/audio"
RIG_VIDEO = ROOT / "assets/rig_mateo"
SPEC = json.loads((ROOT / "tools/mateo_rig_spec.json").read_text())
PICKS = {"A": 18, "E": 19, "I": 20, "O": 18, "U": 18, "M": 14, "F": 16, "L": 19, "S": 16, "SCH": 19, "W": 17, "K": 17, "N": 16, "D": 18}
PERSPECTIVES = {
    "face": {"motion": {"gain": 1.0, "breath": 0.0, "pivot_x": 0.5, "pivot_y": 0.585}},
    "upper": {"motion": {"gain": 0.9, "breath": 0.0035, "pivot_x": 0.5, "pivot_y": 0.74}},
    "seated": {"motion": {"gain": 0.8, "breath": 0.0045, "pivot_x": 0.5, "pivot_y": 0.62}},
    "standing": {"motion": {"gain": 0.72, "breath": 0.0045, "pivot_x": 0.5, "pivot_y": 0.78}},
    "leaning": {"motion": {"gain": 0.74, "breath": 0.0045, "pivot_x": 0.5, "pivot_y": 0.78}},
    "side": {"motion": {"gain": 0.74, "breath": 0.0045, "pivot_x": 0.5, "pivot_y": 0.78}},
    "shirtless": {"motion": {"gain": 0.72, "breath": 0.0045, "pivot_x": 0.5, "pivot_y": 0.78}},
    "relaxed": {"motion": {"gain": 0.8, "breath": 0.0045, "pivot_x": 0.5, "pivot_y": 0.62}},
    "boxers": {"motion": {"gain": 0.72, "breath": 0.0045, "pivot_x": 0.5, "pivot_y": 0.78}},
    "swim": {"motion": {"gain": 0.72, "breath": 0.0045, "pivot_x": 0.5, "pivot_y": 0.78}},
    "sleep": {"motion": {"gain": 0.72, "breath": 0.0045, "pivot_x": 0.5, "pivot_y": 0.78}},
    "artistic": {"motion": {"gain": 0.72, "breath": 0.0045, "pivot_x": 0.5, "pivot_y": 0.78}},
}

from ampixa_talkinghead import weights as th_weights

_FM = None


def landmarker():
    global _FM
    if _FM is None:
        model = str(th_weights.path("common/face_landmarker.task"))
        BaseOptions = mp.tasks.BaseOptions
        vl = mp.tasks.vision
        opts = vl.FaceLandmarkerOptions(base_options=BaseOptions(model_asset_path=model), running_mode=vl.RunningMode.IMAGE, num_faces=1, output_face_blendshapes=False)
        _FM = vl.FaceLandmarker.create_from_options(opts)
    return _FM


def detect(path_or_img):
    if isinstance(path_or_img, (str, Path)):
        im = cv2.imread(str(path_or_img))
    else:
        im = path_or_img
    if im is None:
        return None
    h, w = im.shape[:2]
    rgb = cv2.cvtColor(im, cv2.COLOR_BGR2RGB)
    r = landmarker().detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb)))
    if not r.face_landmarks:
        return None
    pts = np.array([[p.x * w, p.y * h] for p in r.face_landmarks[0]], dtype=np.float32)
    return {"pts": pts, "w": w, "h": h}


OVAL = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152, 148, 176, 149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109]
FOREHEAD = [10, 338, 297, 332, 251, 389, 151, 9, 8, 107, 336, 285, 108, 109, 67, 103, 54, 21]


def face_crop_box(pts: np.ndarray, W: int, H: int) -> tuple[int, int, int]:
    oval = pts[OVAL]
    x0, x1 = float(oval[:, 0].min()), float(oval[:, 0].max())
    forehead = pts[FOREHEAD]
    top = min(float(forehead[:, 1].min()), float(pts[10, 1]))
    chin = float(pts[152, 1])
    face_w = x1 - x0
    face_h = max(1.0, chin - top)
    side = max(face_h * 2.55, face_w * 2.35)
    cx = (x0 + x1) / 2.0
    cy = top + face_h * 0.5 + side * 0.10
    side = min(side, float(min(W, H)))
    # keep box inside image
    left = cx - side / 2.0
    top_y = cy - side / 2.0
    left = max(0.0, min(left, W - side))
    top_y = max(0.0, min(top_y, H - side))
    return int(round(left)), int(round(top_y)), int(round(side))


def vision_face_box(base_path: Path, W: int, H: int) -> tuple[int, int, int] | None:
    """Apple Vision face rectangle (works for small full-body faces) -> square crop (x, y, side)."""
    tool = ROOT / "tools/vision_facebox"
    if not tool.exists():
        return None
    r = subprocess.run([str(tool), str(base_path)], capture_output=True, text=True, timeout=30)
    parts = r.stdout.strip().split()
    if len(parts) != 4:
        return None
    nx, ny, nw, nh = map(float, parts)
    x0, w = nx * W, nw * W
    top, h = (1.0 - (ny + nh)) * H, nh * H
    side = max(h * 2.70, w * 2.40, 140.0)
    cx = x0 + w * 0.5
    cy = top + h * 0.5 + side * 0.04
    side = min(side, float(min(W, H)))
    left = max(0.0, min(cx - side / 2.0, W - side))
    top_y = max(0.0, min(cy - side / 2.0, H - side))
    return int(round(left)), int(round(top_y)), int(round(side))


def ensure_face_crop(persp: str, base_path: Path) -> tuple[Path, tuple[int, int, int], dict]:
    """Create the 1024x1024 face crop used for neural viseme rendering. Returns (face_path, (x,y,side), det)."""
    face_path = V2 / f"face_{persp}.jpg"
    meta_path = V2 / f"face_{persp}.json"
    im = cv2.imread(str(base_path))
    H, W = im.shape[:2]
    det = detect(im)
    if det is not None:
        x, y, side = face_crop_box(det["pts"], W, H)
    else:
        box = vision_face_box(base_path, W, H)
        if box is None:
            raise RuntimeError(f"no face found in {base_path}")
        x, y, side = box
        print(f"[{persp}] MediaPipe missed small face; using Apple Vision box {box}", flush=True)
    full_cover = side >= min(W, H) - 4 and (x == 0 and y == 0 and side == min(W, H)) and W == H
    if not face_path.exists() or not meta_path.exists():
        if full_cover:
            crop = im
        else:
            crop = im[y:y + side, x:x + side]
        face = cv2.resize(crop, (1024, 1024), interpolation=cv2.INTER_LANCZOS4)
        cv2.imwrite(str(face_path), face, [int(cv2.IMWRITE_JPEG_QUALITY), 96])
        meta_path.write_text(json.dumps({"x": x, "y": y, "side": side, "base": str(base_path.relative_to(ROOT)), "source": [W, H]}, indent=1))
    meta = json.loads(meta_path.read_text())
    return face_path, (int(meta["x"]), int(meta["y"]), int(meta["side"])), det


# ------------------------------------------------------------------ mouth masks (same approach as build_mateo_atlas)
lower_pts_idx = (
    list(range(0, 22)) + [61, 291, 78, 308, 95, 88, 178, 87, 14, 317, 402, 318, 324, 13, 312, 311, 310, 415, 408, 306, 409,
    270, 269, 267, 271, 272, 273, 274, 275, 276, 277, 278, 279, 280, 281, 282, 283, 284, 285, 286, 287, 288, 289, 290,
    1, 2, 4, 5, 6, 19, 94, 97, 98, 326, 327, 129, 358, 203, 206, 207, 216, 36, 142, 126, 209, 49, 102, 48, 64, 50, 101, 100,
    118, 117, 123, 147, 187, 205, 242, 238, 241, 125, 354, 461, 462, 370, 294, 331, 280, 352, 419, 351, 417, 465, 413, 441,
    425, 426, 391, 393, 164, 167, 165, 92, 186, 57, 212, 202, 204, 194, 32, 211, 210, 214, 192, 213, 152, 148, 176, 149,
    150, 136, 172, 377, 400, 378, 379, 365, 397, 361, 454, 323, 356, 389, 251, 284, 332, 297, 338, 109, 67, 103, 54, 21,
    162, 127, 234, 93, 132, 58, 333, 334, 296, 336, 285, 295, 282, 283, 293, 300, 276, 353, 265, 372, 383, 457, 438, 439]
)
STABLE = [33, 133, 362, 263, 159, 145, 386, 374, 70, 63, 105, 66, 107, 336, 296, 334, 293, 168, 6, 197, 195, 5, 4, 1, 2, 19, 94, 10, 338, 297, 332, 284, 251, 389, 356, 454, 127, 162, 21, 54, 103, 67, 109]
EYES = {"left": [33, 7, 163, 144, 145, 153, 154, 155, 133, 173, 157, 158, 159, 160, 161, 246],
        "right": [263, 249, 390, 373, 374, 380, 381, 382, 362, 398, 384, 385, 386, 387, 388, 466]}
IRIS = {"left": [468, 469, 470, 471, 472], "right": [473, 474, 475, 476, 477]}
LOWER = {"left": [33, 7, 163, 144, 145, 153, 154, 155, 133], "right": [263, 249, 390, 373, 374, 380, 381, 382, 362]}
UPPER = {"left": [33, 246, 161, 160, 159, 158, 157, 173, 133], "right": [263, 466, 388, 387, 386, 385, 384, 398, 362]}


def mouth_alpha(pts: np.ndarray, H: int, W: int) -> np.ndarray:
    eye_centers = [pts[[33, 133, 159, 145, 160, 144, 158]].mean(axis=0), pts[[362, 263, 386, 374, 387, 373, 385]].mean(axis=0)]
    nose_y = float(pts[4, 1])
    sel = []
    for i in lower_pts_idx:
        p = pts[i]
        if p[1] < nose_y - 55:
            continue
        if any(np.linalg.norm(p - ec) < 62 for ec in eye_centers):
            continue
        sel.append(p)
    hull = cv2.convexHull(np.round(np.array(sel)).astype(np.int32)).reshape(-1, 2)
    mask = np.zeros((H, W), np.uint8)
    cv2.fillConvexPoly(mask, hull, 255)
    mask = cv2.dilate(mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (41, 41)))
    alpha = cv2.GaussianBlur(mask.astype(np.float32) / 255.0, (0, 0), 20.0)
    alpha = np.clip(alpha * 1.08, 0, 1)
    eye_y_max = max(c[1] for c in eye_centers)
    y_cut = int(nose_y - 60)
    fade_raw = np.clip((np.arange(H, dtype=np.float32) - y_cut) / 55.0, 0, 1)
    fade = (fade_raw * fade_raw * (3 - 2 * fade_raw))[:, None]
    return alpha * fade


def eye_region_mask(pts: np.ndarray, H: int, W: int, dilate: int, blur: float, erode: int = 0) -> np.ndarray:
    m = np.zeros((H, W), np.uint8)
    for side, c in EYES.items():
        hull = cv2.convexHull(np.round(pts[c]).astype(np.int32)).reshape(-1, 2)
        cv2.fillConvexPoly(m, hull, 255)
    if erode:
        m = cv2.erode(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * erode + 1, 2 * erode + 1)))
    if dilate:
        m = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * dilate + 1, 2 * dilate + 1)))
    return cv2.GaussianBlur(m.astype(np.float32) / 255.0, (0, 0), blur)


def make_closed(base: np.ndarray, pts: np.ndarray) -> np.ndarray:
    img = base.copy()
    H, W = base.shape[:2]
    for side in ("left", "right"):
        c = EYES[side]
        hull = cv2.convexHull(np.round(pts[c]).astype(np.int32)).reshape(-1, 2)
        m = np.zeros((H, W), np.uint8)
        cv2.fillConvexPoly(m, hull, 255)
        m_d = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
        inp = cv2.inpaint(img, m_d, 9, cv2.INPAINT_TELEA)
        soft = cv2.GaussianBlur(inp, (0, 0), 3.0)
        a = eye_region_mask(pts, H, W, dilate=0, blur=2.2)
        a_d = cv2.dilate(m_d, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
        af = np.clip(cv2.GaussianBlur(a_d.astype(np.float32) / 255.0, (0, 0), 2.2), 0, 1)[..., None]
        img = (img.astype(np.float32) * (1 - af) + soft.astype(np.float32) * af).astype(np.uint8)
        lower = pts[LOWER[side]]
        order = np.argsort(lower[:, 0])
        lx, ly = lower[order, 0], lower[order, 1]
        xs = np.linspace(lx.min() + 3, lx.max() - 3, 60)
        ys = np.interp(xs, lx, ly)
        t = (xs - xs.min()) / max(1.0, xs.max() - xs.min())
        ys = ys - 2.5 - 2.0 * np.sin(t * np.pi)
        overlay = img.copy()
        n = len(xs)
        for k in range(n - 1):
            tau = k / max(1, n - 2)
            thick = 1.0 + 2.4 * np.sin(tau * np.pi)
            p1 = (int(round(xs[k])), int(round(ys[k] + 1.6)))
            p2 = (int(round(xs[k + 1])), int(round(ys[k + 1] + 1.6)))
            cv2.line(overlay, p1, p2, (66, 54, 46), max(1, int(round(thick + 1.5))), cv2.LINE_AA)
        for k in range(n - 1):
            tau = k / max(1, n - 2)
            thick = 1.0 + 2.2 * np.sin(tau * np.pi)
            p1 = (int(round(xs[k])), int(round(ys[k])))
            p2 = (int(round(xs[k + 1])), int(round(ys[k + 1])))
            cv2.line(overlay, p1, p2, (30, 32, 44), max(1, int(round(thick))), cv2.LINE_AA)
        overlay = cv2.GaussianBlur(overlay, (0, 0), 0.45)
        band = np.zeros((H, W), np.uint8)
        poly = np.stack([xs, ys], axis=1)
        cv2.polylines(band, [np.round(poly + np.array([0, 1.5])).astype(np.int32)], False, 255, 15, cv2.LINE_AA)
        ba = cv2.GaussianBlur(band.astype(np.float32) / 255.0, (0, 0), 1.4)[..., None] * 0.93
        img = (img.astype(np.float32) * (1 - ba) + overlay.astype(np.float32) * ba).astype(np.uint8)
        upper = pts[UPPER[side]]
        order_u = np.argsort(upper[:, 0])
        ux, uy = upper[order_u, 0], upper[order_u, 1]
        uxs = np.linspace(ux.min() + 8, ux.max() - 8, 40)
        uys = np.interp(uxs, ux, uy) - 7.0
        crease = img.copy()
        cv2.polylines(crease, [np.round(np.stack([uxs, uys], axis=1)).astype(np.int32)], False, (95, 82, 76), 2, cv2.LINE_AA)
        cb = np.zeros((H, W), np.uint8)
        cv2.polylines(cb, [np.round(np.stack([uxs, uys], axis=1)).astype(np.int32)], False, 255, 9, cv2.LINE_AA)
        ca = cv2.GaussianBlur(cb.astype(np.float32) / 255.0, (0, 0), 2.2)[..., None] * 0.30
        img = (img.astype(np.float32) * (1 - ca) + cv2.GaussianBlur(crease, (0, 0), 1.4).astype(np.float32) * ca).astype(np.uint8)
    return img


def make_gaze(base: np.ndarray, pts: np.ndarray, dx: float) -> np.ndarray:
    img = base.copy()
    H, W = base.shape[:2]
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    for side in ("left", "right"):
        c = EYES[side]
        hull = cv2.convexHull(np.round(pts[c]).astype(np.int32)).reshape(-1, 2)
        m = np.zeros((H, W), np.uint8)
        cv2.fillConvexPoly(m, hull, 255)
        m_in = cv2.erode(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
        a_open = eye_region_mask(pts, H, W, dilate=0, blur=1.8)
        ic = pts[IRIS[side]].mean(axis=0)
        r = float(np.mean([np.linalg.norm(pts[i] - ic) for i in IRIS[side]])) * 1.07
        op = m > 0
        vals = base[op].astype(np.float32)
        lum = vals.mean(axis=1)
        bright = vals[lum > np.percentile(lum, 65)]
        col = bright.mean(axis=0) if len(bright) else np.array([205, 200, 195], np.float32)
        dist = np.sqrt((xx - ic[0]) ** 2 + (yy - ic[1]) ** 2)
        old_a = np.clip((r + 1.0 - dist) / 2.5, 0, 1)[..., None]
        sclera = np.ones_like(base, dtype=np.float32) * col
        ring = ((dist > r + 1.5) & (dist < r + 9)).astype(np.uint8)
        ring_blur = cv2.GaussianBlur(base.astype(np.float32) * ring[..., None], (0, 0), 6.0)
        ring_w = cv2.GaussianBlur(ring.astype(np.float32), (0, 0), 6.0)[..., None]
        local_white = np.where(ring_w > 0.02, ring_blur / np.maximum(ring_w, 0.02), sclera)
        sclera = 0.65 * sclera + 0.35 * local_white
        temp = img.astype(np.float32) * (1 - old_a) + sclera * old_a
        M = np.array([[1, 0, -dx * (W / 1024.0)], [0, 1, 0]], dtype=np.float32)
        shifted = cv2.warpAffine(base, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
        iris_a = np.clip((r + 0.8 - dist) / 2.2, 0, 1)[..., None]
        temp = temp * (1 - iris_a) + shifted * iris_a
        img = (img.astype(np.float32) * (1 - a_open[..., None]) + temp * a_open[..., None]).astype(np.uint8)
    return img


BROWS = {"left": [70, 63, 105, 66, 107, 55, 65, 52, 53, 46], "right": [300, 293, 334, 296, 336, 285, 295, 282, 283, 276]}


MOUTH_INNER_UP = [78, 191, 80, 81, 82, 13, 312, 311, 310, 415, 308]
MOUTH_INNER_LO = [78, 95, 88, 178, 87, 14, 317, 402, 318, 324, 308]


def make_closed_mouth(base: np.ndarray, pts: np.ndarray) -> np.ndarray:
    """Synthesise a genuinely closed-lip M sprite by compressing the open tooth gap.

    The offline talking-head model kept the smile open on every "Mama" frame, so no picked clip frame
    actually closes the lips. This warps the upper/lower inner-lip contours onto a shared seam (smooth
    vertical compression around the mouth, corners anchored) which removes the teeth strip and produces
    a natural closed-lip smile for the M viseme.
    """
    img = base.copy()
    H, W = img.shape[:2]
    def curve(indices: list[int]):
        pairs = {}
        for i in indices:
            x, y = float(pts[i, 0]), float(pts[i, 1])
            pairs.setdefault(x, []).append(y)
        xs = sorted(pairs)
        return np.array(xs, dtype=np.float32), np.array([min(pairs[x]) for x in xs], dtype=np.float32)
    upx, upy = curve(MOUTH_INNER_UP)
    lox, loy = curve(MOUTH_INNER_LO)
    xmin = max(float(upx[0]), float(lox[0]))
    xmax = min(float(upx[-1]), float(lox[-1]))
    xs = np.arange(xmin, xmax + 1, dtype=np.float32)
    yup = np.interp(xs, upx, upy)
    ylo = np.interp(xs, lox, loy)
    gap = np.clip(ylo - yup, 0.0, None)
    seam = (yup + ylo) * 0.5
    mapx, mapy = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32))
    R = 42.0
    for x in range(max(0, int(xmin) - 2), min(W, int(xmax) + 3)):
        xi = min(max(x, int(xmin)), int(xmax))
        g = float(gap[xi - int(xmin)])
        S = float(seam[xi - int(xmin)])
        if g < 0.05:
            continue
        y0, y1 = max(0, int(S - R) - 2), min(H, int(S + R) + 3)
        ys = np.arange(y0, y1, dtype=np.float32)
        top = ys <= S
        wt = np.clip((ys - (S - R)) / R, 0.0, 1.0)
        wb = np.clip(((S + R) - ys) / R, 0.0, 1.0)
        ws = np.where(top, wt, wb)
        ws = ws * ws * (3.0 - 2.0 * ws)
        shift = np.where(top, -1.0, 1.0) * 0.5 * g * ws
        mapy[y0:y1, x] = ys + shift
    return cv2.remap(img, mapx, mapy, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


def make_brow(base: np.ndarray, pts: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Synthesise a subtle eyebrow-raise overlay: shift the brow region a few pixels upward with a feathered mask."""
    H, W = base.shape[:2]
    s = W / 1024.0
    m = np.zeros((H, W), np.uint8)
    for side, c in BROWS.items():
        hull = cv2.convexHull(np.round(pts[c]).astype(np.int32)).reshape(-1, 2)
        cv2.fillConvexPoly(m, hull, 255)
    k = int(round(11 * s)) | 1
    m = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))
    alpha = np.clip(cv2.GaussianBlur(m.astype(np.float32) / 255.0, (0, 0), 7.0 * s) * 1.06, 0, 1)
    shift = max(2.0, 4.0 * s)
    M = np.array([[1, 0, 0], [0, 1, -shift]], dtype=np.float32)
    shifted = cv2.warpAffine(base, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    return shifted, alpha


# ------------------------------------------------------------------ clip rendering
def render_clips(persp: str, face_path: Path) -> Path:
    base = RIG_VIDEO / persp
    clips = base / "clips"
    frames_root = base / "frames"
    clips.mkdir(parents=True, exist_ok=True)
    frames_root.mkdir(parents=True, exist_ok=True)
    th_py = ROOT / "tools/talkinghead-src/.venv/bin/python"
    render = ROOT / "tools/render_rig_clip.py"
    ffmpeg = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
    only = set()
    for c in SPEC["clips"]:
        cid = c["id"]
        mp4 = clips / f"{cid}.mp4"
        fdir = frames_root / cid
        if mp4.exists() and (fdir / "f_001.jpg").exists():
            continue
        wav = CLIPS_AUDIO / f"{cid}.wav"
        if not mp4.exists():
            t0 = time.time()
            r = subprocess.run([str(th_py), str(render), str(face_path), str(wav), str(mp4), SPEC["emotion"], str(SPEC["head_motion"])],
                               capture_output=True, text=True, env={**os.environ, "HF_HUB_OFFLINE": "1"}, cwd=str(ROOT))
            line = [l for l in r.stdout.splitlines() if l.startswith("SPEAK_RESULT")]
            if r.returncode != 0 or not mp4.exists() or not line:
                raise RuntimeError(f"[{persp}/{cid}] talkinghead failed rc={r.returncode}\n{r.stdout[-800:]}\n{r.stderr[-800:]}")
            print(f"[{persp}/{cid}] rendered in {time.time() - t0:.1f}s", flush=True)
        if not (fdir / "f_001.jpg").exists():
            fdir.mkdir(parents=True, exist_ok=True)
            subprocess.run([ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(mp4), "-q:v", "2", str(fdir / "f_%03d.jpg")], check=True)
    return base


# ------------------------------------------------------------------ atlas build
def build(persp: str, force_clips: bool = False) -> None:
    t_start = time.time()
    base_src = V2 / ("base_face.png" if persp == "face" else f"base_{persp}.jpg")
    if not base_src.exists():
        for ext in (".png", ".jpg"):
            cand = V2 / f"base_{persp}{ext}"
            if cand.exists():
                base_src = cand
                break
    if not base_src.exists():
        raise RuntimeError(f"base image missing: {base_src}")
    base_bgr = cv2.imread(str(base_src))
    H, W = base_bgr.shape[:2]

    face_path, (fx, fy, fside), base_det = ensure_face_crop(persp, base_src)
    if force_clips:
        shutil.rmtree(RIG_VIDEO / persp / "frames", ignore_errors=True)
    rig_base = render_clips(persp, face_path)

    face_bgr = cv2.imread(str(face_path))
    fdet = detect(face_bgr)
    if fdet is None:
        raise RuntimeError("face landmarks missing in face crop")
    fpts = fdet["pts"]
    FW, FH = 1024, 1024
    alpha_mouth = mouth_alpha(fpts, FH, FW)
    scale = fside / float(FW)

    out_dir = (ROOT / "assets/rig/atlas") if persp == "face" else (ROOT / "assets/rig" / persp)
    web_dir = (ROOT / "web/static/rig") if persp == "face" else (ROOT / "web/static/rig" / persp)
    out_dir.mkdir(parents=True, exist_ok=True)
    web_dir.mkdir(parents=True, exist_ok=True)
    url_prefix = "/static/rig/" if persp == "face" else f"/static/rig/{persp}/"

    def save_sprite(name: str, rgb_bgr: np.ndarray, alpha: np.ndarray, margin: int = 6) -> dict:
        ys, xs = np.where(alpha > 0.012)
        if len(xs) == 0:
            raise RuntimeError(f"empty sprite {name}")
        x0, x1 = max(0, int(xs.min()) - margin), min(FW, int(xs.max()) + 1 + margin)
        y0, y1 = max(0, int(ys.min()) - margin), min(FH, int(ys.max()) + 1 + margin)
        rgb = cv2.cvtColor(rgb_bgr[y0:y1, x0:x1], cv2.COLOR_BGR2RGB)
        # Match the crispness of the sharp atlas base (neural talking-head frames are slightly softer in the mouth area)
        rgb = cv2.addWeighted(rgb, 1.55, cv2.GaussianBlur(rgb, (0, 0), 1.5), -0.55, 0)
        rgba = np.dstack([rgb, np.round(np.clip(alpha[y0:y1, x0:x1], 0, 1) * 255).astype(np.uint8)])
        im = Image.fromarray(rgba, "RGBA")
        bx = fx + x0 * scale
        by = fy + y0 * scale
        bw = max(2, int(round((x1 - x0) * scale)))
        bh = max(2, int(round((y1 - y0) * scale)))
        im = im.resize((bw, bh), Image.LANCZOS)
        path = out_dir / f"{name}.webp"
        im.save(path, "WEBP", quality=92, method=5, exact=True)
        shutil.copy2(path, web_dir / path.name)
        return {"file": f"{url_prefix}{name}.webp", "x": int(round(bx)), "y": int(round(by)), "w": bw, "h": bh}

    # ---- visemes
    sprites = {}
    preview_frames = []
    for c in SPEC["clips"]:
        cid = c["id"]
        if cid == "M":
            continue  # synthesised closed-lip M sprite below (neural clips never close the lips)
        fi = PICKS[cid]
        fdir = rig_base / "frames" / cid
        files = sorted(fdir.glob("f_*.jpg"))
        fi = min(fi, len(files) - 1)
        frame_path = files[fi]
        frame = cv2.imread(str(frame_path))
        fdet2 = detect(frame)
        if fdet2 is None:
            raise RuntimeError(f"[{persp}/{cid}] no landmarks in picked frame {frame_path.name}")
        fpts2 = fdet2["pts"] * (FW / float(frame.shape[1]))
        M, inliers = cv2.estimateAffinePartial2D(fpts[STABLE], fpts2[STABLE], method=cv2.RANSAC, ransacReprojThreshold=4.0)
        if M is None:
            raise RuntimeError(f"[{persp}/{cid}] alignment failed")
        frame_1024 = cv2.resize(frame, (FW, FH), interpolation=cv2.INTER_AREA) if frame.shape[1] != FW else frame
        aligned = cv2.warpAffine(frame_1024, M, (FW, FH), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)
        info = save_sprite(f"viseme_{cid}", aligned, alpha_mouth)
        info.update({"t": round(fi / 25.0, 2), "frame": fi, "text": c["text"], "inliers": int(inliers.sum()) if inliers is not None else None})
        sprites[cid] = info
        preview_frames.append((cid, aligned, alpha_mouth))
        print(f"[{persp}] viseme {cid}: frame {fi} -> {info['w']}x{info['h']} at {info['x']},{info['y']} (inliers {info['inliers']})", flush=True)

    closed_mouth = make_closed_mouth(face_bgr, fpts)
    info = save_sprite("viseme_M", closed_mouth, alpha_mouth)
    info.update({"t": 0.0, "frame": 0, "text": "closed lips (synthetic)", "inliers": None, "synthetic": "closed_mouth_warp"})
    sprites["M"] = info
    preview_frames.append(("M", closed_mouth, alpha_mouth))
    print(f"[{persp}] viseme M: synthesised closed lips -> {info['w']}x{info['h']} at {info['x']},{info['y']}", flush=True)

    # ---- natural blink/gaze overlays (opaque lid stages, subtle iris shift) on the face crop
    eye_imgs = eo.make_gaze_pair(face_bgr, fpts)
    eye_imgs.update(eo.blink_images(face_bgr, fpts))
    closed = eye_imgs["blink"]
    gl = eye_imgs["gaze_left"]
    gr = eye_imgs["gaze_right"]
    a_blink = eo.diff_alpha(closed, face_bgr)
    a_gaze = eo.diff_alpha(gl, face_bgr)
    blink = save_sprite("blink", closed, a_blink)
    blink_30 = save_sprite("blink_30", eye_imgs["blink_30"], eo.diff_alpha(eye_imgs["blink_30"], face_bgr))
    blink_55 = save_sprite("blink_55", eye_imgs["blink_55"], eo.diff_alpha(eye_imgs["blink_55"], face_bgr))
    blink_80 = save_sprite("blink_80", eye_imgs["blink_80"], eo.diff_alpha(eye_imgs["blink_80"], face_bgr))
    gaze_left = save_sprite("gaze_left", gl, a_gaze)
    gaze_right = save_sprite("gaze_right", gr, a_gaze)
    brow_img, a_brow = make_brow(face_bgr, fpts)
    brow_up = save_sprite("brow_up", brow_img, a_brow)

    # ---- layered scene assets (env/char) + base copy
    if persp == "face":
        dst_base = ROOT / "assets/avatar/mateo_master.jpg"
        shutil.copy2(base_src if base_src.suffix.lower() in (".jpg", ".jpeg") else base_src, dst_base) if base_src.suffix.lower() in (".jpg", ".jpeg") else Image.open(base_src).convert("RGB").save(dst_base, quality=95)
        for target in (ROOT / "assets/avatar/mateo.jpg", ROOT / "assets/avatar/lukas.jpg", ROOT / "assets/avatar/mateo_rig_base.jpg",
                       ROOT / "web/static/avatar/mateo.jpg", ROOT / "web/static/avatar/lukas.jpg"):
            shutil.copy2(dst_base, target)
        poster = Image.open(dst_base).convert("RGB")
        poster.thumbnail((900, 900))
        for name in ("mateo-poster.jpg", "lukas-poster.jpg"):
            poster.save(ROOT / "web/static/avatar" / name, quality=88, optimize=True)
        atlas_base = "/static/avatar/mateo.jpg"
        atlas_env = None
        atlas_char = None
    else:
        dst_base = V2 / f"base_{persp}.jpg"
        if base_src.resolve() != dst_base.resolve():
            Image.open(base_src).convert("RGB").save(dst_base, quality=95)
        poster_path = ROOT / "web/static/avatar" / f"mateo-{persp}.jpg"
        Image.open(dst_base).convert("RGB").save(poster_path, quality=90, optimize=True)
        atlas_base = f"/static/avatar/mateo-{persp}.jpg"
        atlas_env = atlas_char = None
        env_src = V2 / f"env_{persp}.png"
        if not env_src.exists():
            env_src = V2 / f"env_{persp}.jpg"
        char_src = V2 / f"char_{persp}.png"
        if env_src.exists() and char_src.exists():
            env_im = Image.open(env_src).convert("RGB").resize((W, H), Image.LANCZOS)
            env_path = out_dir / "env.webp"
            env_im.save(env_path, "WEBP", quality=90, method=5)
            shutil.copy2(env_path, web_dir / "env.webp")
            char_im = Image.open(char_src).convert("RGBA").resize((W, H), Image.LANCZOS)
            char_path = out_dir / "char.webp"
            char_im.save(char_path, "WEBP", quality=92, method=5, exact=True)
            shutil.copy2(char_path, web_dir / "char.webp")
            atlas_env = f"{url_prefix}env.webp"
            atlas_char = f"{url_prefix}char.webp"
        else:
            print(f"[{persp}] WARN: env/char layer missing – using single composite base", flush=True)

    atlas = {
        "version": 2, "perspective": persp, "width": W, "height": H,
        "base": atlas_base, "env": atlas_env, "char": atlas_char,
        "motion": PERSPECTIVES[persp]["motion"],
        "face_box": {"x": fx, "y": fy, "side": fside},
        "sprites": sprites, "blink": blink, "blink_30": blink_30, "blink_55": blink_55, "blink_80": blink_80,
        "gaze_left": gaze_left, "gaze_right": gaze_right, "brow_up": brow_up,
        "eye_motion": {"version": 3, "gaze_dx": eo.GAZE_DX, "blink_stages": [k for k, _ in eo.BLINK_STAGE_FRACTIONS]},
        "generated_by": "Ampixa TalkingHead offline + VISIBLE AI perspective rig v2",
    }
    for target in (out_dir / "atlas.json", web_dir / "atlas.json"):
        target.write_text(json.dumps(atlas, ensure_ascii=False, indent=1), encoding="utf-8")

    # ---- debug sheet (full-frame composite previews around the face)
    debug_dir = ROOT / "tmp/rig_v2"
    debug_dir.mkdir(parents=True, exist_ok=True)
    base_rgb = cv2.cvtColor(base_bgr, cv2.COLOR_BGR2RGB)
    tiles = []
    for name, rgb_bgr, alpha in [("BASE", base_bgr, np.zeros((H, W), np.float32))] + preview_frames + [("BLINK", closed, a_blink), ("GAZE_L", gl, a_gaze), ("GAZE_R", gr, a_gaze), ("BROW", brow_img, a_brow)]:
        if name == "BASE":
            comp = base_rgb.copy()
        else:
            # scale the face-space patch into full base coords for preview
            bx, by = fx, fy
            bw, bh = int(round(FW * scale)), int(round(FH * scale))
            small_rgb = cv2.cvtColor(cv2.resize(rgb_bgr, (bw, bh), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB).astype(np.float32)
            small_a = cv2.resize(alpha, (bw, bh), interpolation=cv2.INTER_AREA)[..., None]
            comp = base_rgb.astype(np.float32).copy()
            comp[by:by + bh, bx:bx + bw] = comp[by:by + bh, bx:bx + bw] * (1 - small_a) + small_rgb * small_a
            comp = np.clip(comp, 0, 255).astype(np.uint8)
        cx, cy = fx + fside // 2, fy + fside // 2
        half = max(60, int(fside * 0.62))
        y0, y1 = max(0, cy - half), min(H, cy + half)
        x0, x1 = max(0, cx - half), min(W, cx + half)
        crop = Image.fromarray(comp[y0:y1, x0:x1]).resize((260, 260), Image.LANCZOS)
        tiles.append((name, crop))
    cols = 5
    rows = (len(tiles) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * 260, rows * 282), (18, 18, 18))
    d = ImageDraw.Draw(sheet)
    for i, (name, im) in enumerate(tiles):
        x, y = (i % cols) * 260, (i // cols) * 282
        sheet.paste(im, (x, y + 22))
        d.text((x + 6, y + 4), name, fill=(255, 230, 150))
    sheet.save(debug_dir / f"{persp}_atlas_debug.jpg", quality=90)
    print(f"[{persp}] atlas written in {time.time() - t_start:.1f}s  base={atlas_base} env={atlas_env} char={atlas_char}", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--persp", required=True, choices=list(PERSPECTIVES))
    ap.add_argument("--force-clips", action="store_true")
    args = ap.parse_args()
    build(args.persp, force_clips=args.force_clips)

"""Natural eye overlays for the Mateo rig (blink stages, subtle gaze, closed lids).

All overlays are generated locally from the photographic base and MediaPipe landmarks (OpenCV/NumPy,
no generative services). Design goals: calm natural gaze with small iris shifts, opaque blink lid stages
without cross-faded double pupils, soft warm lash lines and no synthetic glassy sclera.
"""
from __future__ import annotations

import cv2
import numpy as np

EYES = {
    "left": [33, 7, 163, 144, 145, 153, 154, 155, 133, 173, 157, 158, 159, 160, 161, 246],
    "right": [263, 249, 390, 373, 374, 380, 381, 382, 362, 398, 384, 385, 386, 387, 388, 466],
}
IRIS = {"left": [468, 469, 470, 471, 472], "right": [473, 474, 475, 476, 477]}
LOWER = {"left": [33, 7, 163, 144, 145, 153, 154, 155, 133], "right": [263, 249, 390, 373, 374, 380, 381, 382, 362]}
UPPER = {"left": [33, 246, 161, 160, 159, 158, 157, 173, 133], "right": [263, 466, 388, 387, 386, 385, 384, 398, 362]}

GAZE_DX = 2.4                 # subtle horizontal iris shift in 1024 face coordinates (old: 5.0)
BLINK_STAGE_FRACTIONS = (("blink_30", 0.30), ("blink_55", 0.55), ("blink_80", 0.80), ("blink", 1.0))
LASH_BGR = np.array([26, 36, 52], dtype=np.float32)  # warm dark brown, not black eyeliner


def _curves(pts: np.ndarray, side: str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    up_idx, lo_idx = UPPER[side], LOWER[side]
    up, lo = pts[up_idx], pts[lo_idx]
    xmin = max(float(up[:, 0].min()), float(lo[:, 0].min())) + 2.0
    xmax = min(float(up[:, 0].max()), float(lo[:, 0].max())) - 2.0
    xg = np.linspace(xmin, xmax, 128, dtype=np.float32)

    def smooth(indices):
        pairs = {}
        for i in indices:
            x, y = float(pts[i, 0]), float(pts[i, 1])
            pairs.setdefault(x, []).append(y)
        xs = np.array(sorted(pairs), dtype=np.float32)
        ys = np.array([min(pairs[x]) for x in xs], dtype=np.float32)
        line = np.interp(xg, xs, ys).astype(np.float32)
        rad = 11
        k = np.exp(-0.5 * (np.arange(-rad, rad + 1) / 3.0) ** 2).astype(np.float32)
        k /= k.sum()
        return np.convolve(np.pad(line, (rad, rad), mode="edge"), k, mode="valid").astype(np.float32)

    yup = smooth(up_idx)
    ylo = smooth(lo_idx)
    # keep a small anatomical gap near the corners and never let upper drop below lower
    gap = np.maximum(1.2, ylo - yup)
    ylo = yup + gap
    return xg, yup, ylo


def _roi(side_curves: list[tuple[np.ndarray, np.ndarray, np.ndarray]], shape) -> tuple[int, int, int, int]:
    H, W = shape[:2]
    x0 = min(int(np.floor(c[0].min())) for c in side_curves) - 14
    x1 = max(int(np.ceil(c[0].max())) for c in side_curves) + 14
    y0 = min(int(np.floor(c[1].min())) for c in side_curves) - 16
    y1 = max(int(np.ceil(c[2].max())) for c in side_curves) + 14
    return max(0, x0), max(0, y0), min(W, x1), min(H, y1)


def _hull_mask(pts: np.ndarray, side: str, H: int, W: int) -> np.ndarray:
    hull = cv2.convexHull(np.round(pts[EYES[side]]).astype(np.int32)).reshape(-1, 2)
    m = np.zeros((H, W), np.uint8)
    cv2.fillConvexPoly(m, hull, 255)
    return m


def _draw_lash(img: np.ndarray, xg: np.ndarray, ycurve: np.ndarray, strength: float = 1.0) -> np.ndarray:
    """Draw a subtle tapered warm lash/lid line plus soft shadow below it (ROI localized)."""
    H, W = img.shape[:2]
    x0 = max(0, int(np.floor(xg.min())) - 6)
    x1 = min(W, int(np.ceil(xg.max())) + 7)
    y0 = max(0, int(np.floor(ycurve.min())) - 6)
    y1 = min(H, int(np.ceil(ycurve.max())) + 10)
    if x1 <= x0 or y1 <= y0:
        return img
    roi = img[y0:y1, x0:x1].astype(np.float32)
    rw, rh = x1 - x0, y1 - y0
    line_mask = np.zeros((rh, rw), np.uint8)
    n = len(xg)
    cx = np.round(xg - x0).astype(np.int32)
    cy = np.round(ycurve - y0).astype(np.int32)
    # draw tapered segments (small ROI, cheap)
    for i in range(n - 1):
        t = i / max(1, n - 2)
        taper = float(np.sin(np.pi * min(1.0, max(0.0, t * 1.03))))
        th = max(1, int(round(0.55 + 1.25 * taper)))
        cv2.line(line_mask, (int(cx[i]), int(cy[i])), (int(cx[i + 1]), int(cy[i + 1])), 255, th, cv2.LINE_AA)
    core = cv2.GaussianBlur(line_mask.astype(np.float32) / 255.0, (0, 0), 0.35)
    # soft shadow slightly below the lash line
    shadow = np.zeros((rh, rw), np.uint8)
    pts = np.stack([xg - x0, ycurve - y0 + 1.4], axis=1)
    cv2.polylines(shadow, [np.round(pts).astype(np.int32)], False, 255, 4, cv2.LINE_AA)
    shadow_a = cv2.GaussianBlur(shadow.astype(np.float32) / 255.0, (0, 0), 1.05) * 0.20 * strength
    # corner attenuation on core
    corner = np.ones((rh, rw), np.float32)
    xs = (np.arange(rw, dtype=np.float32) + x0 - float(xg[0])) / max(1.0, float(xg[-1] - xg[0]))
    fade = np.clip(np.minimum(xs, 1.0 - xs) / 0.08, 0.45, 1.0)
    core_a = core * (0.50 + 0.38 * corner) * fade[None, :] * strength
    # shadow + core, both warm dark brown
    roi = roi * (1.0 - shadow_a[..., None]) + LASH_BGR * shadow_a[..., None]
    roi = roi * (1.0 - core_a[..., None]) + LASH_BGR * core_a[..., None]
    img[y0:y1, x0:x1] = np.clip(roi, 0, 255).astype(np.uint8)
    return img


def make_gaze(base: np.ndarray, pts: np.ndarray, dx: float = GAZE_DX) -> np.ndarray:
    """Shift the iris/pupil disc subtly inside each eye with natural sclera reconstruction.

    The iris is moved as a complete circular disc at its *new* center (no clipped/duplicated iris rims);
    the vacated sclera is reconstructed with a local color plane from the surrounding eye white.
    """
    img = base.copy()
    H, W = base.shape[:2]
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    for side in ("left", "right"):
        m = _hull_mask(pts, side, H, W)
        pts_i = pts[IRIS[side]].astype(np.float32)
        center = pts_i.mean(axis=0)
        rx = abs(float(pts_i[1, 0] - pts_i[3, 0])) / 2.0
        ry = abs(float(pts_i[2, 1] - pts_i[4, 1])) / 2.0
        r = float((rx + ry) * 0.5) + 0.8
        dist_old = np.sqrt((xx - center[0]) ** 2 + (yy - center[1]) ** 2)
        annulus = (m > 0) & (dist_old > r + 1.0) & (dist_old < r + 4.0)
        ys, xs = np.where(annulus)
        if len(xs) < 25:
            annulus = (m > 0) & (dist_old > r) & (dist_old < r + 6.0)
            ys, xs = np.where(annulus)
        if len(xs) >= 10:
            X = np.stack([np.ones(len(xs)), (xs - center[0]) / r, (ys - center[1]) / r], axis=1)
            coef, *_ = np.linalg.lstsq(X, base[ys, xs].astype(np.float32), rcond=None)
            Xall = np.stack([np.ones(H * W, dtype=np.float32), ((xx - center[0]) / r).ravel(),
                             ((yy - center[1]) / r).ravel()], axis=1)
            sclera = (Xall @ coef).reshape(H, W, 3).astype(np.float32)
            eye_px = base[m > 0].astype(np.float32)
            lo = np.percentile(eye_px, 10, axis=0)
            hi = np.percentile(eye_px, 95, axis=0)
            sclera = np.clip(sclera, np.minimum(lo, 180), np.maximum(hi, 245))
        else:
            sclera = np.broadcast_to(np.median(base[m > 0].astype(np.float32), axis=0), (H, W, 3))
        old_a = np.clip((r + 0.8 - dist_old) / 2.0, 0, 1)[..., None]
        temp = img.astype(np.float32) * (1.0 - old_a) + sclera * old_a
        # translate the full iris disc to its new center (source pixel x-dx -> destination x)
        shifted = cv2.warpAffine(base, np.array([[1, 0, dx], [0, 1, 0]], dtype=np.float32), (W, H),
                                 flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
        new_c = center + np.array([dx, 0.0], dtype=np.float32)
        dist_new = np.sqrt((xx - new_c[0]) ** 2 + (yy - new_c[1]) ** 2)
        new_a = np.clip((r - 0.3 - dist_new) / 1.4, 0, 1)[..., None]
        temp = temp * (1.0 - new_a) + shifted * new_a
        hull = cv2.convexHull(np.round(pts[EYES[side]]).astype(np.int32)).reshape(-1, 2)
        core = np.zeros((H, W), np.uint8)
        cv2.fillConvexPoly(core, hull, 255)
        core = cv2.erode(core, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))) > 0
        a_eye = cv2.GaussianBlur(m.astype(np.float32) / 255.0, (0, 0), 1.1)[..., None]
        a_eye = np.where(core[..., None], 1.0, np.clip(a_eye * 1.10, 0, 1))
        img = np.clip(img.astype(np.float32) * (1.0 - a_eye) + temp * a_eye, 0, 255).astype(np.uint8)
    return img


def make_closed(base: np.ndarray, pts: np.ndarray) -> np.ndarray:
    """Photographic closed eyelids from the upper-lid/cheek skin with a soft warm lash line."""
    img = base.copy()
    H, W = base.shape[:2]
    curves = {s: _curves(pts, s) for s in ("left", "right")}
    # isotropic fine skin texture extracted from the cheek (shifted up to the eyelid)
    lowpass = cv2.GaussianBlur(base.astype(np.float32), (0, 0), 1.4)
    hp = base.astype(np.float32) - lowpass
    tex = cv2.warpAffine(hp, np.array([[1, 0, 0], [0, 1, -24]], dtype=np.float32), (W, H),
                         flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    for side in ("left", "right"):
        xg, yup, ylo = curves[side]
        hull = cv2.convexHull(np.round(pts[EYES[side]]).astype(np.int32)).reshape(-1, 2)
        m = np.zeros((H, W), np.uint8)
        cv2.fillConvexPoly(m, hull, 255)
        md = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
        inp = cv2.inpaint(base, md, 4, cv2.INPAINT_TELEA).astype(np.float32)
        inp = cv2.GaussianBlur(inp, (0, 0), 0.75)
        skin = inp + tex * 0.30
        # soft lid volume: slightly brighter mid-lid, softly darker near the lash seam
        x0, y0, x1, y1 = _roi([(xg, yup, ylo)], base.shape)
        yy = np.arange(y0, y1, dtype=np.float32)[:, None]
        yu = np.interp(np.arange(x0, x1), xg, yup)[None, :]
        yl = np.interp(np.arange(x0, x1), xg, ylo - 1.5)[None, :]
        t = np.clip((yy - yu) / np.maximum(1e-3, yl - yu), 0, 1)
        shade = 0.965 + 0.045 * np.exp(-((t - 0.38) / 0.35) ** 2) - 0.03 * t
        shade = cv2.GaussianBlur(shade.astype(np.float32), (0, 0), 1.2)
        skin[y0:y1, x0:x1] *= shade[..., None]
        core = cv2.erode(md, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))) > 0
        a = cv2.GaussianBlur(md.astype(np.float32) / 255.0, (0, 0), 1.8)[..., None]
        a = np.where(core[..., None], 1.0, a)
        img = np.clip(img.astype(np.float32) * (1.0 - a) + skin * a, 0, 255).astype(np.uint8)
    for side in ("left", "right"):
        xg, yup, ylo = curves[side]
        img = _draw_lash(img, xg, ylo - 1.1, strength=1.0)
    return img


def make_blink_stage(base: np.ndarray, closed: np.ndarray, pts: np.ndarray, frac: float) -> np.ndarray:
    """Opaque partial blink stage: upper eyelid skin descends over upper eye; lower eye stays open."""
    if frac >= 0.995:
        return closed
    img = base.copy()
    H, W = base.shape[:2]
    for side in ("left", "right"):
        xg, yup, ylo = _curves(pts, side)
        seam = ylo - 1.1
        ylid = yup + frac * (seam - yup)
        hull = cv2.convexHull(np.round(pts[EYES[side]]).astype(np.int32)).reshape(-1, 2)
        eye_mask = np.zeros((H, W), np.uint8)
        cv2.fillConvexPoly(eye_mask, hull, 255)
        expanded = cv2.dilate(eye_mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
        x0, y0, x1, y1 = _roi([(xg, yup, ylo)], base.shape)
        ys, xs = np.where(expanded[y0:y1, x0:x1] > 0)
        ylid_at = np.interp(xs + x0, xg, ylid)
        keep = (ys + y0) <= ylid_at
        alpha = np.zeros((H, W), np.float32)
        alpha[ys[keep] + y0, xs[keep] + x0] = 1.0
        alpha = cv2.GaussianBlur(alpha, (0, 0), 0.65)
        # keep every pixel inside the eye aperture above the new lid line fully opaque
        core = eye_mask > 0
        yy, xx = np.mgrid[0:H, 0:W]
        ylid_map = np.interp(xx, xg, ylid)
        core = core & (yy <= ylid_map)
        alpha[core] = 1.0
        a = alpha[..., None]
        img = np.clip(img.astype(np.float32) * (1.0 - a) + closed.astype(np.float32) * a, 0, 255).astype(np.uint8)
        img = _draw_lash(img, xg, ylid, strength=0.92)
    return img


def blink_images(base: np.ndarray, pts: np.ndarray) -> dict[str, np.ndarray]:
    closed = make_closed(base, pts)
    out = {"blink": closed}
    for key, frac in BLINK_STAGE_FRACTIONS:
        out[key] = closed if frac >= 0.995 else make_blink_stage(base, closed, pts, frac)
    return out


def make_gaze_pair(base: np.ndarray, pts: np.ndarray, dx: float = GAZE_DX) -> dict[str, np.ndarray]:
    return {"gaze_left": make_gaze(base, pts, -dx), "gaze_right": make_gaze(base, pts, dx)}


def diff_alpha(img: np.ndarray, base: np.ndarray, feather: float = 0.9) -> np.ndarray:
    """Opaque alpha exactly over changed pixels; feathered only where output equals the base."""
    diff = np.max(np.abs(img.astype(np.int16) - base.astype(np.int16)), axis=2)
    m = (diff > 0).astype(np.uint8) * 255
    m = cv2.dilate(m, np.ones((3, 3), np.uint8))
    a = cv2.GaussianBlur(m.astype(np.float32) / 255.0, (0, 0), feather)
    a = np.maximum(a, (diff > 0).astype(np.float32))
    return np.clip(a, 0, 1)

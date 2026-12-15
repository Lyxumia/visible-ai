#!/usr/bin/env python3
"""Synthesise blink and gaze overlays for the neural rig from the aligned base portrait.

The neural motion model produced photoreal visemes but no complete eyelid closures on this machine, so we construct
subtle, feathered eyelid/gaze sprites with OpenCV. They are only shown for a few frames at a time.
"""
import json, sys
from pathlib import Path
import cv2, numpy as np
ROOT = Path(__file__).resolve().parent.parent
A = json.loads((ROOT / 'assets/rig_mateo/analysis.json').read_text())
base = cv2.imread(str(ROOT / 'assets/avatar/mateo_rig_base.jpg'))
H, W = base.shape[:2]
pts = np.array(A['base']['pts'], dtype=np.float32)
EYES = {
    'left': [33, 7, 163, 144, 145, 153, 154, 155, 133, 173, 157, 158, 159, 160, 161, 246],
    'right': [263, 249, 390, 373, 374, 380, 381, 382, 362, 398, 384, 385, 386, 387, 388, 466],
}
IRIS = {'left': [468, 469, 470, 471, 472], 'right': [473, 474, 475, 476, 477]}
# ordered lid curves for seam drawing
LOWER = {'left': [33, 7, 163, 144, 145, 153, 154, 155, 133], 'right': [263, 249, 390, 373, 374, 380, 381, 382, 362]}
UPPER = {'left': [33, 246, 161, 160, 159, 158, 157, 173, 133], 'right': [263, 466, 388, 387, 386, 385, 384, 398, 362]}

def eye_mask(contour):
    hull = cv2.convexHull(np.round(pts[contour]).astype(np.int32)).reshape(-1, 2)
    m = np.zeros((H, W), np.uint8)
    cv2.fillConvexPoly(m, hull, 255)
    return m

def feather(mask, dilate=0, blur=6):
    if dilate:
        mask = cv2.dilate(mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2*dilate+1, 2*dilate+1)))
    a = mask.astype(np.float32) / 255.0
    a = cv2.GaussianBlur(a, (0, 0), blur)
    return np.clip(a, 0, 1)

def make_closed():
    img = base.copy()
    for side in ('left', 'right'):
        c = EYES[side]
        m = eye_mask(c)
        # carve out sclera+iris with a wider smooth inpaint
        m_d = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
        inp = cv2.inpaint(img, m_d, 9, cv2.INPAINT_TELEA)
        # soften the inpainted patch slightly so it blends as eyelid skin
        soft = cv2.GaussianBlur(inp, (0, 0), 3.0)
        a = feather(m_d, 2, 2.2)[..., None]
        img = (img.astype(np.float32) * (1 - a) + soft.astype(np.float32) * a).astype(np.uint8)
        # closed lash line following the lower lid, slightly raised in the middle
        lower = pts[LOWER[side]]
        # sort along x and fit a smooth curve y(x)
        order = np.argsort(lower[:, 0])
        lx, ly = lower[order, 0], lower[order, 1]
        xs = np.linspace(lx.min() + 3, lx.max() - 3, 60)
        ys = np.interp(xs, lx, ly)
        # raise seam a little and bow it gently upward at the centre
        t = (xs - xs.min()) / max(1.0, xs.max() - xs.min())
        ys = ys - 2.5 - 2.0 * np.sin(t * np.pi)
        overlay = img.copy()
        # tapered lash line: thin at corners, fuller in the middle, dark warm brown in BGR
        n = len(xs)
        for k in range(n - 1):
            tau = k / max(1, n - 2)
            thick = 1.0 + 2.4 * np.sin(tau * np.pi)
            shadow_col = (66, 54, 46)
            p1 = (int(round(xs[k])), int(round(ys[k] + 1.6)))
            p2 = (int(round(xs[k + 1])), int(round(ys[k + 1] + 1.6)))
            cv2.line(overlay, p1, p2, shadow_col, max(1, int(round(thick + 1.5))), cv2.LINE_AA)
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
        # give the upper eyelid a faint natural crease shadow
        upper = pts[UPPER[side]]; order_u = np.argsort(upper[:, 0]); ux, uy = upper[order_u, 0], upper[order_u, 1]
        uxs = np.linspace(ux.min() + 8, ux.max() - 8, 40); uys = np.interp(uxs, ux, uy) - 7.0
        crease = img.copy(); cv2.polylines(crease, [np.round(np.stack([uxs, uys], axis=1)).astype(np.int32)], False, (95, 82, 76), 2, cv2.LINE_AA)
        cb = np.zeros((H, W), np.uint8); cv2.polylines(cb, [np.round(np.stack([uxs, uys], axis=1)).astype(np.int32)], False, 255, 9, cv2.LINE_AA)
        ca = cv2.GaussianBlur(cb.astype(np.float32) / 255.0, (0, 0), 2.2)[..., None] * 0.30
        img = (img.astype(np.float32) * (1 - ca) + cv2.GaussianBlur(crease, (0, 0), 1.4).astype(np.float32) * ca).astype(np.uint8)
    return img

def make_gaze(dx):
    img = base.copy()
    for side in ('left', 'right'):
        c = EYES[side]
        m = eye_mask(c)
        m_in = cv2.erode(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
        a_open = feather(m_in, 0, 1.8)
        ic = pts[IRIS[side]].mean(axis=0)
        r = float(np.mean([np.linalg.norm(pts[i] - ic) for i in IRIS[side]])) * 1.07
        # eye white colour sampled from bright interior pixels
        op = m > 0
        vals = base[op].astype(np.float32)
        lum = vals.mean(axis=1)
        bright = vals[lum > np.percentile(lum, 65)]
        col = bright.mean(axis=0) if len(bright) else np.array([205, 200, 195], np.float32)
        # 1) remove the old iris by filling its disc with a softly textured eye-white
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        dist = np.sqrt((xx - ic[0]) ** 2 + (yy - ic[1]) ** 2)
        old_a = np.clip((r + 1.0 - dist) / 2.5, 0, 1)[..., None]
        sclera = np.ones_like(base, dtype=np.float32) * col
        # restore a little of the natural sclera shading by blurring the area around the iris
        ring = ((dist > r + 1.5) & (dist < r + 9)).astype(np.uint8)
        ring_blur = cv2.GaussianBlur(base.astype(np.float32) * ring[..., None], (0, 0), 6.0)
        ring_w = cv2.GaussianBlur(ring.astype(np.float32), (0, 0), 6.0)[..., None]
        local_white = np.where(ring_w > 0.02, ring_blur / np.maximum(ring_w, 0.02), sclera)
        sclera = 0.65 * sclera + 0.35 * local_white
        temp = img.astype(np.float32) * (1 - old_a) + sclera * old_a
        # 2) paste the shifted iris/pupil disc back in
        M = np.array([[1, 0, -dx], [0, 1, 0]], dtype=np.float32)
        shifted = cv2.warpAffine(base, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
        iris_a = np.clip((r + 0.8 - dist) / 2.2, 0, 1)[..., None]
        temp = temp * (1 - iris_a) + shifted * iris_a
        img = (img.astype(np.float32) * (1 - a_open[..., None]) + temp * a_open[..., None]).astype(np.uint8)
    return img

if __name__ == '__main__':
    out = ROOT / 'tmp/rig_mateo'
    closed = make_closed()
    gl = make_gaze(-5.0); gr = make_gaze(5.0)
    for name, im in [('closed', closed), ('gazeL', gl), ('gazeR', gr)]:
        cv2.imwrite(str(out / f'test_{name}.jpg'), im)
    # build side-by-side eye crops for review
    def crop(im):
        x0, x1 = int(pts[EYES['left']][:, 0].min() - 35), int(pts[EYES['right']][:, 0].max() + 35)
        y0, y1 = int(min(pts[EYES['left']][:, 1].min(), pts[EYES['right']][:, 1].min()) - 30), int(max(pts[EYES['left']][:, 1].max(), pts[EYES['right']][:, 1].max()) + 30)
        return im[y0:y1, x0:x1]
    tiles = [crop(im) for im in [base, closed, gl, gr]]
    sheet = np.concatenate(tiles, axis=0)
    cv2.imwrite(str(out / 'test_eyes_sheet.jpg'), sheet)
    np.savez_compressed(out / 'blink_gaze_src.npz', base=base, closed=closed, gl=gl, gr=gr)
    print('done', sheet.shape)

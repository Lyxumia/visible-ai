#!/usr/bin/env python3
"""Build the runtime rig atlas from the neural viseme clips and synthesised blink/gaze overlays."""
import json, shutil, sys
from pathlib import Path
import cv2, numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
A = json.loads((ROOT / 'assets/rig_mateo/analysis.json').read_text())
SPEC = {c['id']: c for c in json.loads((ROOT / 'tools/mateo_rig_spec.json').read_text())['clips']}
PICKS = {"A": 18, "E": 19, "I": 20, "O": 18, "U": 18, "M": 14, "F": 16, "L": 19, "S": 16, "SCH": 19, "W": 17, "K": 17, "N": 16, "D": 18}
OUT = ROOT / 'assets/rig_mateo/atlas'; OUT.mkdir(parents=True, exist_ok=True)
WEB_RIG = ROOT / 'web/static/rig'; WEB_AV = ROOT / 'web/static/avatar'; WEB_RIG.mkdir(parents=True, exist_ok=True); WEB_AV.mkdir(parents=True, exist_ok=True)
DEBUG = ROOT / 'tmp/rig_mateo'; DEBUG.mkdir(parents=True, exist_ok=True)

base_bgr = cv2.imread(str(ROOT / 'assets/avatar/mateo_rig_base.jpg'))
H, W = base_bgr.shape[:2]
base_pts = np.array(A['base']['pts'], dtype=np.float32)

# ------------------------------------------------------------------ lower-face mask
eye_centers = [base_pts[[33, 133, 159, 145, 160, 144, 158]].mean(axis=0), base_pts[[362, 263, 386, 374, 387, 373, 385]].mean(axis=0)]
nose_y = float(base_pts[4, 1]); chin_y = float(base_pts[152, 1])
lower_pts_idx = (
    list(range(0, 22)) + [61, 291, 78, 308, 95, 88, 178, 87, 14, 317, 402, 318, 324, 13, 312, 311, 310, 415, 408, 306, 409,
    270, 269, 267, 271, 272, 273, 274, 275, 276, 277, 278, 279, 280, 281, 282, 283, 284, 285, 286, 287, 288, 289, 290,
    1, 2, 4, 5, 6, 19, 94, 97, 98, 326, 327, 129, 358, 203, 206, 207, 216, 36, 142, 126, 209, 49, 102, 48, 64, 50, 101, 100,
    118, 117, 123, 147, 187, 205, 242, 238, 241, 125, 354, 461, 462, 370, 294, 331, 280, 352, 419, 351, 417, 465, 413, 441,
    425, 426, 391, 393, 164, 167, 165, 92, 186, 57, 212, 202, 204, 194, 32, 211, 210, 214, 192, 213, 152, 148, 176, 149,
    150, 136, 172, 377, 400, 378, 379, 365, 397, 361, 454, 323, 356, 389, 251, 284, 332, 297, 338, 109, 67, 103, 54, 21,
    162, 127, 234, 93, 132, 58, 333, 334, 296, 336, 285, 295, 282, 283, 293, 300, 276, 353, 265, 372, 383, 457, 438, 439]
)
sel = []
for i in lower_pts_idx:
    p = base_pts[i]
    if p[1] < nose_y - 55:      # never above the bridge of the nose
        continue
    if any(np.linalg.norm(p - ec) < 62 for ec in eye_centers):
        continue
    sel.append(p)
hull = cv2.convexHull(np.round(np.array(sel)).astype(np.int32)).reshape(-1, 2)
mask_mouth = np.zeros((H, W), np.uint8)
cv2.fillConvexPoly(mask_mouth, hull, 255)
mask_mouth = cv2.dilate(mask_mouth, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (41, 41)))
alpha_mouth = cv2.GaussianBlur(mask_mouth.astype(np.float32) / 255.0, (0, 0), 20.0)
alpha_mouth = np.clip(alpha_mouth * 1.08, 0, 1)
# hard safety: keep brows/eyes untouched (zero alpha above the nose bridge line)
eye_y_max = max(c[1] for c in eye_centers)
y_cut = int(nose_y - 60)
fade_raw = np.clip((np.arange(H, dtype=np.float32) - y_cut) / 55.0, 0, 1)
fade = (fade_raw * fade_raw * (3 - 2 * fade_raw))[:, None]
alpha_mouth = alpha_mouth * fade
cv2.imwrite(str(DEBUG / 'mask_debug.jpg'), np.clip(base_bgr.astype(np.float32) * (1 - 0.5 * alpha_mouth[..., None]) + np.array([60, 190, 90], np.float32) * (0.5 * alpha_mouth[..., None]), 0, 255).astype(np.uint8))

STABLE = [33, 133, 362, 263, 159, 145, 386, 374, 70, 63, 105, 66, 107, 336, 296, 334, 293, 168, 6, 197, 195, 5, 4, 1, 2, 19, 94, 10, 338, 297, 332, 284, 251, 389, 356, 454, 127, 162, 21, 54, 103, 67, 109]

def crop_rgba(rgb_bgr: np.ndarray, alpha: np.ndarray, margin: int = 4):
    ys, xs = np.where(alpha > 0.012)
    x0, x1 = max(0, int(xs.min()) - margin), min(W, int(xs.max()) + 1 + margin)
    y0, y1 = max(0, int(ys.min()) - margin), min(H, int(ys.max()) + 1 + margin)
    rgb = cv2.cvtColor(rgb_bgr[y0:y1, x0:x1], cv2.COLOR_BGR2RGB)
    rgba = np.dstack([rgb, np.round(alpha[y0:y1, x0:x1] * 255).astype(np.uint8)])
    return Image.fromarray(rgba, 'RGBA'), {'x': x0, 'y': y0, 'w': x1 - x0, 'h': y1 - y0}

def save_sprite(name, rgb_bgr, alpha):
    im, box = crop_rgba(rgb_bgr, alpha)
    path = OUT / f'{name}.webp'
    im.save(path, 'WEBP', quality=92, method=5, exact=True)
    return {'file': f'/static/rig/{name}.webp', 'x': box['x'], 'y': box['y'], 'w': box['w'], 'h': box['h']}

atlas = {'base': '/static/avatar/mateo.jpg', 'width': W, 'height': H, 'sprites': {}, 'blink': None, 'gaze_left': None, 'gaze_right': None, 'generated_by': 'Ampixa TalkingHead offline + VISIBLE AI rig'}

def composite_preview(name, rgb_bgr, alpha):
    a = alpha[..., None]
    return (base_bgr.astype(np.float32) * (1 - a) + rgb_bgr.astype(np.float32) * a).astype(np.uint8)

previews = []
for cid in SPEC:
    clip = A['clips'][cid]; fi = PICKS[cid]
    fr = clip['frames'][fi]; assert fr.get('ok'), (cid, fi)
    fp = ROOT / f'assets/rig_mateo/frames/{cid}/f_{fi + 1:03d}.jpg'
    frame = cv2.imread(str(fp)); fpts = np.array(fr['pts'], dtype=np.float32)
    M, inliers = cv2.estimateAffinePartial2D(base_pts[STABLE], fpts[STABLE], method=cv2.RANSAC, ransacReprojThreshold=4.0)
    if M is None: raise RuntimeError(f'alignment failed for {cid}')
    aligned = cv2.warpAffine(frame, M, (W, H), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)
    info = save_sprite(f'viseme_{cid}', aligned, alpha_mouth)
    info.update({'t': round(fi / 25.0, 2), 'frame': fi, 'text': SPEC[cid]['text'], 'inliers': int(inliers.sum()) if inliers is not None else None})
    atlas['sprites'][cid] = info
    previews.append((cid, composite_preview(cid, aligned, alpha_mouth)))
    print(f'viseme {cid}: frame {fi} t={fi/25:.2f}s -> {info["w"]}x{info["h"]} at {info["x"]},{info["y"]}')

# ------------------------------------------------------------------ blink / gaze
bg = np.load(DEBUG / 'blink_gaze_src.npz')
EYES = {'left': [33, 7, 163, 144, 145, 153, 154, 155, 133, 173, 157, 158, 159, 160, 161, 246],
        'right': [263, 249, 390, 373, 374, 380, 381, 382, 362, 398, 384, 385, 386, 387, 388, 466]}
def eye_region_mask(dilate, blur, erode=0):
    m = np.zeros((H, W), np.uint8)
    for side, c in EYES.items():
        hull = cv2.convexHull(np.round(base_pts[c]).astype(np.int32)).reshape(-1, 2)
        cv2.fillConvexPoly(m, hull, 255)
    if erode:
        m = cv2.erode(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2*erode+1, 2*erode+1)))
    if dilate:
        m = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2*dilate+1, 2*dilate+1)))
    return cv2.GaussianBlur(m.astype(np.float32) / 255.0, (0, 0), blur)
closed = bg['closed']; gl = bg['gl']; gr = bg['gr']
a_blink = eye_region_mask(dilate=7, blur=5.0)
atlas['blink'] = save_sprite('blink', closed, a_blink)
previews.append(('BLINK', composite_preview('blink', closed, a_blink)))
a_gaze = eye_region_mask(dilate=2, blur=2.2, erode=0)
atlas['gaze_left'] = save_sprite('gaze_left', gl, a_gaze)
atlas['gaze_right'] = save_sprite('gaze_right', gr, a_gaze)
previews.append(('GAZE_L', composite_preview('gaze_left', gl, a_gaze)))
previews.append(('GAZE_R', composite_preview('gaze_right', gr, a_gaze)))

# ------------------------------------------------------------------ write base copies and metadata
for _name in ('mateo.jpg', 'lukas.jpg'):
    shutil.copy2(ROOT / 'assets/avatar/mateo_rig_base.jpg', WEB_AV / _name)
poster = Image.open(ROOT / 'assets/avatar/mateo_rig_base.jpg').convert('RGB'); poster.thumbnail((900, 900)); poster.save(WEB_AV / 'mateo-poster.jpg', quality=88, optimize=True); poster.save(WEB_AV / 'lukas-poster.jpg', quality=88, optimize=True); poster.save(WEB_AV / 'mateo-poster.jpg', quality=88, optimize=True)
(OUT / 'atlas.json').write_text(json.dumps(atlas, ensure_ascii=False, indent=1))
(WEB_RIG / 'atlas.json').write_text(json.dumps(atlas, ensure_ascii=False, indent=1))
for p in OUT.glob('*.webp'):
    shutil.copy2(p, WEB_RIG / p.name)

# ------------------------------------------------------------------ debug sheet
tile = 280
cols = 4; rows = (len(previews) + cols - 1) // cols
sheet = Image.new('RGB', (cols * tile, rows * (tile + 22)), (18, 18, 18))
from PIL import ImageDraw
d = ImageDraw.Draw(sheet)
# crop around face (center)
cx, cy = 512, 440
for i, (name, im) in enumerate(previews):
    pil = Image.fromarray(cv2.cvtColor(im, cv2.COLOR_BGR2RGB))
    half = 400
    crop = pil.crop((cx - half, cy - half, cx + half, cy + half)).resize((tile, tile), Image.LANCZOS)
    x, y = (i % cols) * tile, (i // cols) * (tile + 22)
    sheet.paste(crop, (x, y + 22)); d.text((x + 6, y + 4), name, fill=(255, 230, 150))
sheet.save(DEBUG / 'atlas_debug.jpg', quality=90)
print('atlas written; sprites:', len(atlas['sprites']), 'blink/gaze:', bool(atlas['blink']), bool(atlas['gaze_left']))

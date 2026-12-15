#!/usr/bin/env python3
"""Analyse viseme carrier clips with MediaPipe Face Landmarker (landmarks, blendshapes, pose)."""
import json, os, sys
from pathlib import Path
os.environ.setdefault('HF_HUB_OFFLINE', '1')
os.environ.setdefault('GLOG_minloglevel', '2')
import cv2, numpy as np, mediapipe as mp
ROOT = Path(__file__).resolve().parent.parent
W = Path.home() / '.cache/ampixa_talkinghead/weights'
from ampixa_talkinghead import weights
model = str(weights.path('common/face_landmarker.task'))
BaseOptions = mp.tasks.BaseOptions; vl = mp.tasks.vision
opts = vl.FaceLandmarkerOptions(base_options=BaseOptions(model_asset_path=model), running_mode=vl.RunningMode.IMAGE, num_faces=1, output_face_blendshapes=True)
fm = vl.FaceLandmarker.create_from_options(opts)
def detect(path):
    im = cv2.imread(str(path)); h, w = im.shape[:2]
    rgb = cv2.cvtColor(im, cv2.COLOR_BGR2RGB)
    r = fm.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb))
    if not r.face_landmarks: return None
    pts = np.array([[p.x * w, p.y * h] for p in r.face_landmarks[0]], dtype=np.float32)
    bs = {b.category_name: float(b.score) for b in (r.face_blendshapes[0] if r.face_blendshapes else [])}
    return {'pts': pts, 'blend': bs, 'size': [w, h]}
def metrics(d):
    p, b = d['pts'], d['blend']
    iod = max(1.0, float(np.linalg.norm(p[33] - p[263])))
    def dist(a, c): return float(np.linalg.norm(p[a] - p[c]))
    return {
        'jawOpen': b.get('jawOpen', 0.0), 'funnel': b.get('mouthFunnel', 0.0), 'pucker': b.get('mouthPucker', 0.0),
        'smile': (b.get('mouthSmileLeft', 0.0) + b.get('mouthSmileRight', 0.0)) / 2,
        'close': b.get('mouthClose', 0.0), 'blink': (b.get('eyeBlinkLeft', 0.0) + b.get('eyeBlinkRight', 0.0)) / 2,
        'lookIn': (b.get('eyeLookInLeft', 0.0) + b.get('eyeLookOutRight', 0.0)) / 2,
        'lookOut': (b.get('eyeLookOutLeft', 0.0) + b.get('eyeLookInRight', 0.0)) / 2,
        'lookUp': (b.get('eyeLookUpLeft', 0.0) + b.get('eyeLookUpRight', 0.0)) / 2,
        'lookDown': (b.get('eyeLookDownLeft', 0.0) + b.get('eyeLookDownRight', 0.0)) / 2,
        'innerOpen': dist(13, 14) / iod, 'mouthWidth': dist(61, 291) / iod,
        'eyeL': dist(159, 145) / max(1.0, dist(33, 133)), 'eyeR': dist(386, 374) / max(1.0, dist(362, 263)),
        'eyebrowRaise': (b.get('browInnerUp', 0.0) + b.get('browOuterUpLeft', 0.0) + b.get('browOuterUpRight', 0.0)) / 3,
    }
if __name__ == '__main__':
    out = {'base': {}, 'clips': {}}
    base = detect(ROOT / 'assets/avatar/mateo_rig_base.jpg'); out['base'] = {'pts': base['pts'].round(2).tolist(), 'blend': base['blend'], 'metrics': metrics(base)}
    for cid in json.loads((ROOT / 'tools/mateo_rig_spec.json').read_text())['clips']:
        cid = cid['id']; frames = sorted((ROOT / f'assets/rig_mateo/frames/{cid}').glob('f_*.jpg'))
        meta = json.loads((ROOT / f'assets/rig_mateo/clips/{cid}.json').read_text())
        rec = {'fps': 25, 'duration': meta['duration'], 'wordTimings': meta['wordTimings'], 'frames': []}
        for i, fp in enumerate(frames):
            d = detect(fp)
            if d is None: rec['frames'].append({'i': i, 'ok': False}); continue
            m = metrics(d); rec['frames'].append({'i': i, 'ok': True, 'metrics': {k: round(v, 4) for k, v in m.items()}, 'pts': d['pts'].round(1).tolist()})
        out['clips'][cid] = rec
        print('analyzed', cid, len(frames), flush=True)
    (ROOT / 'assets/rig_mateo/analysis.json').write_text(json.dumps(out))
    print('saved analysis.json')

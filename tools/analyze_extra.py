import json, os, sys
os.environ.setdefault('HF_HUB_OFFLINE','1'); os.environ.setdefault('GLOG_minloglevel','2')
from pathlib import Path
import cv2, numpy as np, mediapipe as mp
from ampixa_talkinghead import weights
ROOT=Path(__file__).resolve().parent.parent
BaseOptions=mp.tasks.BaseOptions; vl=mp.tasks.vision
fm=vl.FaceLandmarker.create_from_options(vl.FaceLandmarkerOptions(base_options=BaseOptions(model_asset_path=str(weights.path('common/face_landmarker.task'))), running_mode=vl.RunningMode.IMAGE, num_faces=1, output_face_blendshapes=True))
out={}
for cid in ['blink','think']:
    rec=[]; frames=sorted((ROOT/f'tmp/rig_renders/frames_extra/{cid}').glob('f_*.jpg'))
    for i,fp in enumerate(frames):
        im=cv2.imread(str(fp)); h,w=im.shape[:2]; rgb=cv2.cvtColor(im,cv2.COLOR_BGR2RGB); r=fm.detect(mp.Image(image_format=mp.ImageFormat.SRGB,data=rgb))
        if not r.face_landmarks: rec.append({'i':i,'ok':False}); continue
        pts=np.array([[p.x*w,p.y*h] for p in r.face_landmarks[0]],dtype=np.float32)
        bs={b.category_name:float(b.score) for b in r.face_blendshapes[0]}
        m={'blink':(bs.get('eyeBlinkLeft',0)+bs.get('eyeBlinkRight',0))/2,'blinkL':bs.get('eyeBlinkLeft',0),'blinkR':bs.get('eyeBlinkRight',0),
           'lookIn':(bs.get('eyeLookInLeft',0)+bs.get('eyeLookOutRight',0))/2,'lookOut':(bs.get('eyeLookOutLeft',0)+bs.get('eyeLookInRight',0))/2,
           'lookUp':(bs.get('eyeLookUpLeft',0)+bs.get('eyeLookUpRight',0))/2,'lookDown':(bs.get('eyeLookDownLeft',0)+bs.get('eyeLookDownRight',0))/2,
           'brow':(bs.get('browInnerUp',0)+bs.get('browOuterUpLeft',0)+bs.get('browOuterUpRight',0))/3,
           'jaw':bs.get('jawOpen',0),
           'eyeL':float(np.linalg.norm(pts[159]-pts[145])/max(1,np.linalg.norm(pts[33]-pts[133]))),'eyeR':float(np.linalg.norm(pts[386]-pts[374])/max(1,np.linalg.norm(pts[362]-pts[263])))}
        rec.append({'i':i,'ok':True,'metrics':{k:round(v,3) for k,v in m.items()},'pts':pts.round(1).tolist()})
    out[cid]=rec; print(cid,'frames',len(frames))
(ROOT/'assets/rig/analysis_extra.json').write_text(json.dumps(out))
allf=[(cid,f) for cid,rec in out.items() for f in rec if f['ok']]
print('BLINK top:', [(c,f['i'],f['metrics']['blink'],f['metrics']['blinkL'],f['metrics']['blinkR'],f['metrics']['eyeL'],f['metrics']['eyeR']) for c,f in sorted(allf,key=lambda x:x[1]['metrics']['blink'],reverse=True)[:12]])
print('LOOKUP top:', [(c,f['i'],f['metrics']['lookUp'],f['metrics']['lookIn'],f['metrics']['lookOut']) for c,f in sorted(allf,key=lambda x:x[1]['metrics']['lookUp'],reverse=True)[:8]])
print('LOOKIN top:', [(c,f['i'],f['metrics']['lookIn'],f['metrics']['lookOut']) for c,f in sorted(allf,key=lambda x:x[1]['metrics']['lookIn'],reverse=True)[:8]])
print('LOOKOUT top:', [(c,f['i'],f['metrics']['lookIn'],f['metrics']['lookOut']) for c,f in sorted(allf,key=lambda x:x[1]['metrics']['lookOut'],reverse=True)[:8]])
print('BROW top:', [(c,f['i'],f['metrics']['brow']) for c,f in sorted(allf,key=lambda x:x[1]['metrics']['brow'],reverse=True)[:8]])

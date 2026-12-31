#!/usr/bin/env python3
"""v84 visual audit of activity sequences (real engine rendering, contact sheets + metrics)."""
import json, sys, time, urllib.request
from pathlib import Path
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parent.parent
BASE=sys.argv[1] if len(sys.argv)>1 else 'http://127.0.0.1:19460'
EDGE='/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge'
OUT=ROOT/'docs/cylinder_v84/activity_audit'; OUT.mkdir(parents=True,exist_ok=True)
def http(path,payload=None,method=None):
 data=json.dumps(payload).encode() if payload is not None else None
 req=urllib.request.Request(BASE+path,data=data,method=method or ('POST' if data is not None else 'GET'),headers={'Content-Type':'application/json'})
 with urllib.request.urlopen(req,timeout=30) as r: return json.loads(r.read())
ACTIVITIES=[
 ('turn_45_wave_back',12.0,False),('turn_90_look_back',13.0,False),('turn_180_look',15.0,False),('turn_360_spin',14.0,False),
 ('step_explore',11.0,False),('disc_knock',12.0,False),('disc_wipe_full',13.0,False),('disc_wave_place',12.0,False),('disc_peek_smile',12.0,False),
 ('stretch_sit_rest_stand',24.0,False),('sit_relax',10.0,False),('lie_rest',16.0,False),('kneel_sequence',16.0,False),('crouch_squat',10.0,False),
 ('selfcare',10.0,False),('social_sequence',9.0,False),('dance_short',11.0,False),('fitness_balance',12.0,False),
 ('private_rest',12.0,True),
]
report={'version':'v84','activities':[],'page_errors':[]}
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=EDGE,headless=True,args=['--use-angle=metal','--ignore-certificate-errors','--autoplay-policy=no-user-gesture-required'])
 p=b.new_context(viewport={'width':800,'height':1280},ignore_https_errors=True,service_workers='block').new_page()
 errs=[]; p.on('pageerror',lambda e:errs.append(str(e)[:200]))
 p.goto(BASE+'/cylinder',wait_until='domcontentloaded',timeout=90000)
 for _ in range(200):
  p.wait_for_timeout(250)
  if p.evaluate('()=>{const c=window.__cylinder; const e=c&&c.engine; return !!(e&&e.getMetrics().modelReady&&e.getMetrics().clips>=100&&c.state.wsReady);}'): break
 p.wait_for_timeout(800)
 for aid,dur,priv in ACTIVITIES:
  http('/api/cylinder/config',{'avatar':'mateo_busch','outfit':'nude' if priv else 'alltag','private_mode':bool(priv),'live':True,'mic_enabled':False,'spontaneous':{'enabled':False,'gestures':False,'speech':False,'greeting':False},'activity':{'level':'normal','schedule_enabled':False}},'PUT')
  p.wait_for_timeout(1800)
  p.evaluate('''()=>{const c=window.__cylinder,e=c.engine; e.setSpontaneous({enabled:false,gestures:false,speech:false,greeting:false}); e.setConversationState('IDLE',{force:true}); e.clearSpeech(); e.activity.active=false; e.activity.nextAt=1e15; e.stage={x:0,z:0,yaw:0}; e.posture='standing'; e._playBase('breath',0);}''')
  p.wait_for_timeout(350)
  ok=p.evaluate('(id)=>window.__cylinder.engine.debugStartActivity(id)',aid)
  frames=[]; metrics=[]; t0=time.time(); n=8
  for i in range(n):
   target=dur*(i+0.5)/n
   while time.time()-t0<target:
    p.wait_for_timeout(80)
   m=p.evaluate('''()=>{const e=window.__cylinder.engine,m=e.getMetrics(); return {t:Math.round((e.now()-e.epoch)*100)/100,act:m.activityId||'',ph:m.activityPhase||0,post:m.posture||'',sx:m.stageX||0,sz:m.stageZ||0,yaw:m.stageYawDeg||0,contact:m.contactActive?m.contactKind:'',pen:m.contactPenetration,w:m.contactWeight||0,foot:m.footY,drift:m.rootDrift,ground:m.feetGrounded,fps:m.fps,clip:e.override?e.override.name:e.baseClip,priv:e.activity.privateActive};}''')
   metrics.append(m)
   fp=OUT/f'_{aid}_{i}.png'; p.screenshot(path=fp); frames.append((i,fp,m))
  cols=4; cw,ch=200,320
  sheet=Image.new('RGB',(cols*cw,2*(ch+18)),(0,0,0)); d=ImageDraw.Draw(sheet)
  for i,(idx,fp,m) in enumerate(frames):
   im=Image.open(fp).convert('RGB').resize((cw,ch)); x=(i%cols)*cw; y=(i//cols)*(ch+18)
   sheet.paste(im,(x,y+18)); d.text((x+2,y+2),f'{aid} p{m["ph"]} y{m["yaw"]} c{m["contact"]}',fill=(255,255,255))
   Path(fp).unlink(missing_ok=True)
  sheet.save(OUT/f'{aid}.jpg',quality=88)
  report['activities'].append({'id':aid,'ok':bool(ok),'frames':metrics,'max_penetration':max([m['pen'] for m in metrics if m.get('pen') is not None] or [0]),
    'min_ground':min([m.get('foot') or 0 for m in metrics] or [0]),'max_drift':max([m.get('drift') or 0 for m in metrics] or [0])})
  print(aid,'ok',ok,'max_pen',report['activities'][-1]['max_penetration'],'max_drift',report['activities'][-1]['max_drift'],flush=True)
 report['page_errors']=errs
 b.close()
http('/api/cylinder/config',{'private_mode':False,'outfit':'alltag','activity':{'level':'normal','schedule_enabled':False}},'PUT')
(OUT/'activity_audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=1)+'\n')
print('errors',errs[:3])

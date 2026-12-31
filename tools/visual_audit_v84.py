#!/usr/bin/env python3
"""Render contact sheets for every selected v84 clip (real engine poses) for visual audit."""
import json, sys, time
from pathlib import Path
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parent.parent
BASE=sys.argv[1] if len(sys.argv)>1 else 'http://127.0.0.1:19460'
EDGE='/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge'
OUT=ROOT/'docs/cylinder_v84/visual_audit'; OUT.mkdir(parents=True,exist_ok=True)
cat=json.loads((ROOT/'web/static/cylinder/cylinder_animations.json').read_text())
clips=cat['clips']
with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path=EDGE, headless=True, args=['--use-angle=metal','--ignore-certificate-errors','--autoplay-policy=no-user-gesture-required'])
    p=b.new_context(viewport={'width':480,'height':768}, ignore_https_errors=True, service_workers='block').new_page()
    errs=[]; p.on('pageerror', lambda e: errs.append(str(e)[:200]))
    p.goto(BASE+'/cylinder', wait_until='domcontentloaded', timeout=90000)
    for _ in range(200):
        p.wait_for_timeout(250)
        m=p.evaluate('()=>{const e=window.__cylinder&&window.__cylinder.engine; const m=e&&e.getMetrics?e.getMetrics():null; return m?{ready:m.modelReady,clips:m.clips}:null;}')
        if m and m.get('ready') and m.get('clips',0)>=100: break
    print('loaded clips', p.evaluate('()=>window.__cylinder.engine.getMetrics().clips'))
    p.evaluate('''()=>{const c=window.__cylinder,e=c.engine; e.stop(); e.setSpontaneous({enabled:false,gestures:false,speech:false,greeting:false}); e.setConversationState('IDLE',{force:true}); e.clearSpeech();}''')
    rows=[]
    for i,c in enumerate(clips):
        name=c['clip']; dur=max(0.5,float(c['duration'] or 2))
        t=dur*0.45
        ok=p.evaluate('''(arg)=>{const e=window.__cylinder.engine; const ok=e.debugPlayPose(arg.name,arg.t); if(!ok) return false;
            e._resetProceduralBones(); e.mixer.update(0.0001); e._applyProcedural(e.now(),0.016); e._groundPose(); e.root.updateMatrixWorld(true);
            e.renderer.render(e.scene,e.camera); const m=e.getMetrics(); return {ok:true,foot:m.footY,drift:m.rootDrift,head:m.headWorld};}''', {'name':name,'t':t})
        if not ok: rows.append({'clip':name,'error':'missing'}); continue
        shot=OUT/f'_c_{i:03d}.png'; p.screenshot(path=str(shot))
        rows.append({'clip':name,'group':c['group'],'posture':c['posture'],'private':c['private'],'file':str(shot),'metrics':ok})
    # sheets 6 cols x 3 rows = 18 per sheet
    per=18; cols=6; cw,ch=220,330
    for s in range((len(rows)+per-1)//per):
        chunk=rows[s*per:(s+1)*per]
        sheet=Image.new('RGB',(cols*cw, ((len(chunk)+cols-1)//cols)*(ch+20)),(0,0,0)); d=ImageDraw.Draw(sheet)
        for j,r in enumerate(chunk):
            if 'file' not in r: continue
            im=Image.open(r['file']).convert('RGB').resize((cw,ch))
            x=(j%cols)*cw; y=(j//cols)*(ch+20)
            sheet.paste(im,(x,y+20)); d.text((x+3,y+3), r['clip'][:30], fill=(255,255,255))
        sheet.save(OUT/f'sheet_{s+1:02d}.jpg', quality=88)
    for r in rows:
        if 'file' in r:
            Path(r['file']).unlink(missing_ok=True)
    (OUT/'audit_poses.json').write_text(json.dumps({'clips':rows,'page_errors':errs}, indent=1))
    b.close()
print('sheets', (len(rows)+per-1)//per, 'errors', errs[:3])

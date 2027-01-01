import json,time,urllib.request,ssl,os
from pathlib import Path
from playwright.sync_api import sync_playwright
BASE=os.environ.get('MATEO_BASE','https://macbook-air-von-marco.tail3f381d.ts.net:8443'); EDGE='/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge'; CTX=ssl._create_unverified_context() if BASE.startswith('https://') else None
def http(path,payload=None,method=None):
 data=json.dumps(payload).encode() if payload is not None else None
 req=urllib.request.Request(BASE+path,data=data,method=method or ('POST' if payload is not None else 'GET'),headers={'Content-Type':'application/json'})
 with urllib.request.urlopen(req,timeout=60,context=CTX) as r: return json.loads(r.read())
base={'avatar':'mateo_busch','outfit':'alltag','private_mode':False,'live':True,'mic_enabled':False,'manual_pause_on_speech':False,'spontaneous':{'enabled':False,'gestures':False,'speech':False,'greeting':False},'activity':{'level':'normal','schedule_enabled':False},'playlists':[]}
orig_full=http('/api/cylinder/config')
orig_cfg=orig_full.get('config') or {}
restore={k:orig_cfg[k] for k in ('avatar','outfit','private_mode','outfits_by_avatar','voice','voice_es','live','mic_enabled','manual_pause_on_speech','spontaneous','calibration','activity','playlists') if k in orig_cfg}
http('/api/cylinder/config',base,'PUT')
out={'checks':{},'steps':[]}
cur=[None]
def wait(fn,timeout=15,step=0.2):
 t=time.time()
 while time.time()-t<timeout:
  try:
   v=fn()
   if v: return v
  except Exception: pass
  time.sleep(step)
 return None
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=EDGE,headless=True,args=['--use-angle=metal','--ignore-certificate-errors'])
 dctx=b.new_context(viewport={'width':600,'height':900},ignore_https_errors=True,service_workers='block')
 disp=dctx.new_page(); cur[0]=disp; derr=[]; disp.on('pageerror',lambda e:derr.append(str(e)[:200]))
 disp.goto(BASE+'/cylinder',wait_until='domcontentloaded')
 wait(lambda: disp.evaluate('()=>{const c=window.__cylinder; const e=c&&c.engine; if(!e) return false; const m=e.getMetrics(); return !!(m.modelReady&&m.clips>=140&&c.state.wsReady);}'),70)
 try:
  btn=disp.query_selector('#audioUnlockBtn')
  if btn and btn.is_visible(): btn.click()
 except Exception: pass
 disp.evaluate('()=>{const e=window.__cylinder.engine; e.setSpontaneous({enabled:false,gestures:false,speech:false,greeting:false});}')
 cctx=b.new_context(viewport={'width':1100,'height':950},ignore_https_errors=True,service_workers='block')
 ctl=cctx.new_page(); cerr=[]; ctl.on('pageerror',lambda e:cerr.append(str(e)[:200]))
 ctl.goto(BASE+'/cylinder/control',wait_until='domcontentloaded'); ctl.wait_for_timeout(1300)
 wait(lambda: 'bereit' in ctl.inner_text('#statusTitle'),10)
 def set_clip(clip,state=True):
  cat={'ls_date_wink':'poses','dance_groove':'dance','ls_seductive_03':'poses','stand':'everyday','a2lie_aufwachen_05':'poses','ds_smirk_02':'poses','a2_begruessung_05':'poses'}[clip]
  ctl.select_option('#manualCategory',cat); ctl.wait_for_timeout(120)
  sel=f'#manualCheckList input[type=checkbox][value="clip:{clip}"]'
  if ctl.is_checked(sel)!=state: ctl.click(sel); ctl.wait_for_timeout(180)
 def play_and_confirm(clip=None,timeout=15):
  ctl.click('#manualPlayQueueBtn')
  return wait(lambda: (lambda e: e if e.get('mode')=='manual' and e.get('active') and not e.get('tr') and 'Bestätigt' in ctl.inner_text('#manualAckText') and 'Manuelle Wiedergabe' in ctl.inner_text('#manualAckText') else None)(cur[0].evaluate('()=>{const e=window.__cylinder.engine; const m=e.getManualState(); return {mode:m.mode,active:m.active,paused:m.paused,clip:m.currentClip,tr:m.transition,override:e.override?e.override.name:""};}')),timeout)
 def auto_and_confirm_live(timeout=15):
  ctl.click('#manualAutoBtn')
  return wait(lambda: (lambda e: e if e.get('mode')=='live' and not e.get('active') and 'Live aktiv' in ctl.inner_text('#manualAckText') and 'Bestätigt' in ctl.inner_text('#manualAckText') else None)(cur[0].evaluate('()=>{const e=window.__cylinder.engine; const m=e.getManualState(); return {mode:m.mode,active:m.active,paused:m.paused,override:e.override?e.override.name:"",liveActive:!!e.activity.active,activityId:e.activity.id};}')),timeout)
 # --- A: manual -> connection lost -> Zurück zu Live offline -> reconnect applies live + auto activity ---
 ctl.click('#manualQueueClearBtn'); ctl.wait_for_timeout(300)
 set_clip('ls_date_wink',True); ctl.wait_for_timeout(250)
 em=play_and_confirm('ls_date_wink',15)
 out['steps'].append({'manual_started':em})
 out['checks']['manual_started']=bool(em and em['active'] and em['mode']=='manual')
 disp.evaluate('()=>{window.__cylinder.engine.activity.nextAt=1e15;}')
 disp.close(); ctl.wait_for_timeout(13500)
 out['steps'].append({'offline':{'title':ctl.inner_text('#statusTitle'),'ack':ctl.inner_text('#manualAckText'),'activity':ctl.inner_text('#currentActivity'),'auto_disabled':ctl.is_disabled('#manualAutoBtn'),'badge':ctl.inner_text('#modeBadge')}})
 out['checks']['offline_auto_still_enabled']=not ctl.is_disabled('#manualAutoBtn')
 out['checks']['offline_status_reconnecting']=('verbindung wird wiederhergestellt' in (ctl.inner_text('#statusTitle')+' '+ctl.inner_text('#manualAckText')).lower() or 'nicht verbunden' in ctl.inner_text('#statusTitle'))
 ctl.click('#manualAutoBtn'); ctl.wait_for_timeout(700)
 out['steps'].append({'live_pending_offline':{'title':ctl.inner_text('#statusTitle'),'ack':ctl.inner_text('#manualAckText'),'activity':ctl.inner_text('#currentActivity'),'badge':ctl.inner_text('#modeBadge'),'queue':ctl.evaluate('()=>Array.from(document.querySelectorAll("#manualQueueList .manual-queue-item")).map(x=>x.getAttribute("data-key"))')}})
 out['checks']['offline_live_pending_visible']=('Live vorgemerkt – wartet auf Anzeigeverbindung' in ctl.inner_text('#manualAckText') and 'Live vorgemerkt' in ctl.inner_text('#modeBadge'))
 out['checks']['queue_preserved_offline_live']=ctl.evaluate('()=>Array.from(document.querySelectorAll("#manualQueueList .manual-queue-item")).map(x=>x.getAttribute("data-key"))')==['clip:ls_date_wink']
 disp2=dctx.new_page(); cur[0]=disp2; disp2.on('pageerror',lambda e:derr.append(str(e)[:200]))
 disp2.goto(BASE+'/cylinder',wait_until='domcontentloaded')
 wait(lambda: disp2.evaluate('()=>{const c=window.__cylinder; const e=c&&c.engine; if(!e) return false; const m=e.getMetrics(); return !!(m.modelReady&&m.clips>=140&&c.state.wsReady);}'),70)
 disp2.evaluate('()=>{const e=window.__cylinder.engine; e.setSpontaneous({enabled:false,gestures:false,speech:false,greeting:false});}')
 wait(lambda: 'Live aktiv' in ctl.inner_text('#manualAckText'),12)
 em=disp2.evaluate('()=>{const e=window.__cylinder.engine; const m=e.getManualState(); return {mode:m.mode,active:m.active,override:e.override?e.override.name:"",liveActive:!!e.activity.active,id:e.activity.id};}')
 act=wait(lambda: (lambda s: s if s.get('liveActive') and s.get('id') else None)(disp2.evaluate('()=>{const e=window.__cylinder.engine; return {liveActive:!!e.activity.active,id:e.activity.id,mode:e.operatingMode,override:e.override?e.override.name:"",manual:e.getManualState().active};}')),12)
 out['steps'].append({'reconnected_live':{'engine':em,'activity':act,'ack':ctl.inner_text('#manualAckText'),'activityText':ctl.inner_text('#currentActivity')}})
 out['checks']['reconnect_applies_live_and_activity']=bool(em['mode']=='live' and not em['active'] and act and act['liveActive'] and act['id'] and 'Live aktiv' in ctl.inner_text('#manualAckText'))
 # --- A2 (v90): new pause checkbox + diagnostics; conversation does not pause default-off playback ---
 ctl.click('.tab[data-tab="animations"]'); ctl.wait_for_timeout(250)
 out['checks']['v90_control_pause_ui']=bool(ctl.evaluate("()=>!!document.getElementById('manualPauseOnSpeech') && document.getElementById('manualPauseOnSpeech').parentElement.textContent.indexOf('Wiedergabe bei Gesprächen unterbrechen')>=0 && !!document.getElementById('manualPauseDiag') && document.getElementById('manualPauseDiag').textContent.indexOf('Pausenauslöser')>=0"))
 ctl.click('#manualQueueClearBtn'); ctl.wait_for_timeout(250); set_clip('stand',True); ctl.wait_for_timeout(200)
 em=play_and_confirm('stand',15)
 disp2.evaluate("()=>{const e=window.__cylinder.engine; e.setConversationState('LISTENING');}")
 time.sleep(1.0)
 surv=disp2.evaluate("()=>{const e=window.__cylinder.engine,m=e.getMetrics();return {active:m.manualActive,paused:m.manualPaused,pcount:m.manualPauseCount,pace:e.manual.pauseOnSpeech,clip:m.manualClip};}")
 disp2.evaluate("()=>window.__cylinder.engine.setConversationState('IDLE',{force:true});")
 out['steps'].append({'v90_conversation_survives_playback':surv})
 out['checks']['v90_conversation_does_not_pause_default']=bool(em and surv.get('active') and not surv.get('paused') and (surv.get('pcount') or 0)==0 and surv.get('pace') is False)
 ctl.click('#manualAutoBtn'); auto_and_confirm_live(12); wait(lambda: disp2.evaluate('()=>!!window.__cylinder.engine.activity.active'),8)
 # --- B: repeated Live <-> Manual, no model reinit ---
 disp2.evaluate('()=>{const e=window.__cylinder.engine; window.__rootRef=e.root; window.__modelTok=e.modelToken; e.activity.nextAt=1e15;}')
 cycle_ok=True; cycles=[]
 for i,clip in enumerate(['ls_date_wink','ls_seductive_03','ds_smirk_02','a2_begruessung_05','ls_date_wink']):
  ctl.click('#manualQueueClearBtn'); ctl.wait_for_timeout(250)
  set_clip(clip,True); ctl.wait_for_timeout(200)
  pre={'ack':ctl.inner_text('#manualAckText'),'title':ctl.inner_text('#statusTitle'),'playDis':ctl.is_disabled('#manualPlayQueueBtn'),'pauseDis':ctl.is_disabled('#manualPauseBtn'),'queue':ctl.evaluate('()=>Array.from(document.querySelectorAll("#manualQueueList .manual-queue-item")).map(x=>x.getAttribute("data-key"))')}
  em=play_and_confirm(clip,15)
  if not (em and em['active'] and em['mode']=='manual'):
   post={'ack':ctl.inner_text('#manualAckText'),'title':ctl.inner_text('#statusTitle'),'activity':ctl.inner_text('#currentActivity'),'eng':disp2.evaluate('()=>{const e=window.__cylinder.engine; const m=e.getManualState(); return {mode:m.mode,active:m.active,clip:m.currentClip,tr:m.transition,paused:m.paused};}'),'rt':{k:http('/api/cylinder/status')['runtime'].get(k) for k in ('mode','manualActive','lastAckId','lastAckOk')}}
   cycle_ok=False; cycles.append({'i':i,'manual':em,'pre':pre,'post':post}); break
  lv=auto_and_confirm_live(15)
  act=wait(lambda: (lambda s: s if s.get('activity') else None)(disp2.evaluate('()=>{const e=window.__cylinder.engine; return {activity:!!e.activity.active,id:e.activity.id,mode:e.operatingMode,manual:e.getManualState().active};}')),8)
  same=disp2.evaluate('()=>{const e=window.__cylinder.engine; return {root:e.root===window.__rootRef,tok:e.modelToken===window.__modelTok,loading:!!e.modelLoading,override:e.override?e.override.name:"",mode:e.operatingMode,manual:e.getManualState().active};}')
  cycles.append({'i':i,'clip':clip,'manual':em['clip'],'live':lv,'activity':act,'model':same})
  if not (lv and lv['mode']=='live' and act and act['activity'] and same['root'] and same['tok'] and not same['loading'] and not same['manual']): cycle_ok=False
 out['steps'].append({'cycles':cycles})
 out['checks']['repeated_live_manual_cycles']=cycle_ok
 out['checks']['no_model_reinit_on_mode_switch']=all(c.get('model',{}).get('root') and c.get('model',{}).get('tok') for c in cycles)
 # --- C: paused manual -> live ---
 ctl.click('#manualQueueClearBtn'); ctl.wait_for_timeout(250); set_clip('ds_smirk_02',True); ctl.wait_for_timeout(200)
 em=play_and_confirm('ds_smirk_02',15); wait(lambda: not ctl.is_disabled('#manualPauseBtn'),5); ctl.click('#manualPauseBtn'); wait(lambda: disp2.evaluate('()=>window.__cylinder.engine.getManualState().paused'),5)
 lv=auto_and_confirm_live(12); act=wait(lambda: disp2.evaluate('()=>!!window.__cylinder.engine.activity.active'),8)
 out['checks']['paused_manual_to_live']=bool(lv and lv['mode']=='live' and not lv['paused'] and act)
 # --- D: playlist fully played -> live ---
 ctl.click('#manualQueueClearBtn'); ctl.wait_for_timeout(250); set_clip('dance_groove',True); ctl.wait_for_timeout(200)
 ctl.click('#manualPlayQueueBtn')
 ended=wait(lambda: (lambda m: m if m.get('mode')=='manual' and not m.get('active') and 'beendet' in ctl.inner_text('#manualAckText').lower() else None)(disp2.evaluate('()=>{const e=window.__cylinder.engine; const m=e.getManualState(); return {mode:m.mode,active:m.active,stopped:m.stopped,clip:m.currentClip};}')),20)
 lv=auto_and_confirm_live(12); act=wait(lambda: disp2.evaluate('()=>!!window.__cylinder.engine.activity.active'),8)
 out['steps'].append({'playlist_end':ended,'to_live':lv,'live_activity':act})
 out['checks']['playlist_complete_to_live']=bool(ended and lv and lv['mode']=='live' and act and 'beendet' in 'playliste beendet')
 # --- E: background heartbeat / WS reconnect does not mark offline ---
 disp2.evaluate('()=>{window.__cylinder.state.ws.close();}')
 t=time.time(); reconnected=False
 while time.time()-t<10:
  ctl.wait_for_timeout(250)
  if disp2.evaluate('()=>!!window.__cylinder.state.wsReady'): reconnected=True; break
 st=http('/api/cylinder/status')['runtime']
 out['checks']['ws_reconnects_after_drop']=reconnected and bool(st.get('online'))
 ui_ok=wait(lambda: ('Live aktiv' in ctl.inner_text('#statusTitle') and 'Live aktiv' in ctl.inner_text('#manualAckText')),8)
 out['checks']['not_falsely_offline']=bool(ui_ok)
 out['steps'].append({'background_ws':'reconnected' if reconnected else 'failed','runtime_online':st.get('online')})
 out['page_errors']=derr+cerr
 out['checks']['no_page_errors']=not out['page_errors']
 out['ok']=all(out['checks'].values())
 b.close()
try:
 http('/api/cylinder/config',base,'PUT')
except Exception: pass
Path('docs/cylinder_v90').mkdir(exist_ok=True)
out['base']=BASE
Path('docs/cylinder_v90/tailscale_live_mode.json').write_text(json.dumps(out,ensure_ascii=False,indent=1)+'\n')
try:
 if restore:
  http('/api/cylinder/config',restore,'PUT')
 if http('/api/cylinder/status').get('desired_mode')!='live':
  http('/api/cylinder/command',{'action':'manual_auto'},'POST')
except Exception as e:
 out['restore_error']=str(e)
print(json.dumps({'ok':out['ok'],'checks':out['checks'],'failed':[k for k,v in out['checks'].items() if not v],'errors':out['page_errors']},ensure_ascii=False,indent=1))

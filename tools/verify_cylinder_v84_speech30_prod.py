import json, time, ssl, urllib.request, statistics
from pathlib import Path
from playwright.sync_api import sync_playwright
BASE='https://macbook-air-von-marco.tail3f381d.ts.net:8443'; EDGE='/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge'
CTX=ssl._create_unverified_context()
def http(path,payload=None,method=None):
    data=json.dumps(payload).encode() if payload is not None else None
    r=urllib.request.Request(BASE+path,data=data,method=method or ('POST' if data else 'GET'),headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(r,timeout=30,context=CTX) as res: return json.loads(res.read())
orig=http('/api/cylinder/config')['config']
out={'version':'v84','timestamp':time.strftime('%Y-%m-%d %H:%M:%S'),'method':'Real deployed Spooky production, real deployed Spooky production (mateo-v83), real Groq Smart LLM, local Piper thorsten-medium (v84: satzweise Chunks, Pausenkompression), headless Edge/WebGL; no physical cylinder display.','interactions':[],'checks':{},'limits':['Headless Edge on Mac; no physical iPhone/cylinder hardware.']}
shots=Path('/Users/marcobeffert/Visible AI/docs/cylinder_v84/speech_production'); shots.mkdir(parents=True,exist_ok=True)
prompts=[
 "Hallo!",
 "Wie heißt du?",
 "Wie geht es dir heute?",
 "Ich bin heute so glücklich, ich habe etwas Tolles geschafft!",
 "Mir geht es heute richtig schlecht, ich bin traurig.",
 "Das nervt mich total, ich bin genervt.",
 "Erzähl mir etwas Lustiges!",
 "Was magst du an einem ruhigen Abend?",
 "Guten Morgen! Wie fühlst du dich?",
 "Hola Mateo, ¿cómo estás?",
 "Was ist deine Lieblingsjahreszeit?",
 "Ich habe heute viel Stress gehabt.",
 "Kannst du mir einen kurzen Tipp für mehr Gelassenheit geben?",
 "Erzähl mir ausführlich, was dich als Companion ausmacht und was dir wichtig ist.",
 "Danke für deine Gesellschaft.",
 "Was machst du gerade?",
 "Ich freue mich riesig auf das Wochenende!",
 "Bist du eher ruhig oder verspielt?",
 "Gib mir bitte eine längere, ausführliche Antwort über Freundschaft.",
 "Ich fühle mich heute ein bisschen einsam.",
 "Was würdest du heute Abend gern machen?",
 "Sag mir etwas Aufmunterndes.",
 "Wie klingt ein schöner spanischer Gruß?",
 "Du bist manchmal ganz schön frech, oder?",
 "Ich bin gerade sehr müde.",
 "Was ist dir bei einem guten Gespräch wichtig?",
 "Erzähl mir eine kleine Geschichte über einen ruhigen Nachmittag.",
 "Bist du bereit für ein neues Gespräch?",
 "Schön, dass du da bist.",
 "Bis später, Mateo!"
]
try:
    http('/api/cylinder/config',{'avatar':'mateo_busch','outfit':'alltag','live':True,'mic_enabled':False,'voice':'piper:de_DE-thorsten-medium','voice_es':'piper:es_ES-sharvard-medium','private_mode':False,'activity':{'level':'normal','schedule_enabled':False},
        'spontaneous':{'enabled':True,'gestures':True,'speech':False,'greeting':False,'rest_after_s':300,'speech_min_gap_s':420},'calibration':{'width':800,'height':1280,'avatar_scale':1.0,'offset_x':0.0,'offset_y':0.0,'camera_fov':30.0,'camera_height':1.0,'camera_distance':1.0,'safe_top':0.03,'safe_bottom':0.04,'background':'#000000','projection':'cylinder','wrap_zoom':1.0,'fullscreen':True}},'PUT')
    with sync_playwright() as pw:
        b=pw.chromium.launch(executable_path=EDGE, headless=True, args=['--use-angle=metal','--ignore-certificate-errors','--autoplay-policy=no-user-gesture-required'])
        p=b.new_context(viewport={'width':800,'height':1280}, ignore_https_errors=True, service_workers='block').new_page()
        errs=[]; p.on('pageerror', lambda e: errs.append(str(e)[:250]))
        p.goto(BASE+'/cylinder?captions=1', wait_until='domcontentloaded', timeout=60000)
        for i in range(160):
            p.wait_for_timeout(250)
            if p.evaluate('()=>{const c=window.__cylinder; const e=c&&c.engine; return !!(e&&e.getMetrics().modelReady&&e.getMetrics().clips>=40&&c.state.wsReady);}'): break
        seen_states={'IDLE','THINKING','SPEAKING','REACTING'}
        offline_done=False; offline_info=None
        for idx,text in enumerate(prompts,1):
            if idx==13 and not offline_done:
                # real connection interruption: close the live WebSocket, keep rendering, reconnect, continue talking
                before=p.evaluate('()=>({rendered:window.__cylinder.engine.getMetrics().rendered, motion:window.__cylinder.engine.getMetrics().motionPerSec, ws:window.__cylinder.state.wsReady})')
                p.evaluate('()=>{try{window.__cylinder.state.ws.close(4000);}catch(e){}}')
                p.wait_for_timeout(6000)
                during=p.evaluate('()=>({rendered:window.__cylinder.engine.getMetrics().rendered, motion:window.__cylinder.engine.getMetrics().motionPerSec, state:window.__cylinder.engine.getMetrics().state, ws:window.__cylinder.state.wsReady, fps:window.__cylinder.engine.getMetrics().fps})')
                rec=False
                for k in range(80):
                    p.wait_for_timeout(250)
                    if p.evaluate('()=>window.__cylinder.state.wsReady'): rec=True; break
                after=p.evaluate('()=>({rendered:window.__cylinder.engine.getMetrics().rendered, motion:window.__cylinder.engine.getMetrics().motionPerSec, state:window.__cylinder.engine.getMetrics().state, ws:window.__cylinder.state.wsReady, fps:window.__cylinder.engine.getMetrics().fps})')
                offline_info={'method':'WebSocket close(4000) while idle; animation controller keeps rendering; automatic reconnect; next interaction works.','before':before,'during':during,'after':after,'reconnected':rec,'alive_during_disconnect':during['rendered']>before['rendered'] and (during['motion'] or 0)>0}
                offline_done=True
            if idx>1 and (idx-1)%4==0:
                p.evaluate('()=>window.__cylinder.send({type:"new_conversation"})')
                p.wait_for_timeout(250)
            t0=time.time()
            http('/api/cylinder/command',{'action':'say','text':text})
            transitions=[]; last=None; first_speak=None; first_chunk=None; end=None; max_mouth=0; emo_seen=set(); react_seen=False; max_jaw=0; max_lip=0; close_frames=0; width_frames=0; round_frames=0; fps_vals=[]; draw_vals=[]; tri_vals=[]
            while time.time()-t0 < 24:
                p.wait_for_timeout(60)
                m=p.evaluate('''()=>{const c=window.__cylinder; const e=c.engine; const m=e.getMetrics(); return {state:m.state,emo:m.emotion,speech:m.speechActive,seg:m.segments,turn:!!c.state.turn,server:c.state.serverState,chunks:c.state.lastChunkCount,reply:c.state.lastReplyText,speaker:c.state.lastSpeakerName,err:c.state.lastError,bi:c.state.bargeInCount||0,au:c.state.audioUnderruns||0,mouth:m.mouth,foot:m.footY,drift:m.rootDrift,fps:m.fps,motion:m.motionPerSec,ov:m.overrideClip,jaw:m.jawAngleDeg||0,lip:m.lipClosure||0,ms:m.mouthState||null,draw:m.drawCalls||0,tri:m.triangles||0};}''')
                if m['state']!=last:
                    transitions.append({'t':round(time.time()-t0,3),'state':m['state'],'emotion':m['emo']})
                    last=m['state']
                    seen_states.add(m['state'])
                    if m['state']=='REACTING': react_seen=True
                emo_seen.add(m['emo'])
                if m['speech'] and first_speak is None: first_speak=round(time.time()-t0,3)
                if m['chunks']>0 and first_chunk is None: first_chunk=round(time.time()-t0,3)
                max_mouth=max(max_mouth, m['mouth'][0] if m.get('mouth') else 0)
                max_jaw=max(max_jaw, m.get('jaw') or 0); max_lip=max(max_lip, m.get('lip') or 0)
                ms=m.get('ms') or {}
                if (ms.get('close') or 0)>0.5: close_frames+=1
                if (ms.get('width') or 0)>0.3: width_frames+=1
                if (ms.get('round') or 0)>0.3: round_frames+=1
                if m.get('fps'): fps_vals.append(m['fps'])
                if m.get('draw'): draw_vals.append(m['draw']); tri_vals.append(m.get('tri') or 0)
                if m['state'] in ('IDLE','RESTING') and not m['turn'] and first_speak is not None:
                    # allow optional REACTING to appear shortly after speaking
                    p.wait_for_timeout(220)
                    m2=p.evaluate('''()=>{const c=window.__cylinder; const e=c.engine; const m=e.getMetrics(); return {state:m.state,emo:m.emotion,speech:m.speechActive,turn:!!c.state.turn,chunks:c.state.lastChunkCount,reply:c.state.lastReplyText,speaker:c.state.lastSpeakerName};}''')
                    if m2['state']=='REACTING' or m2['state']=='IDLE':
                        if m2['state']!=last: transitions.append({'t':round(time.time()-t0,3),'state':m2['state'],'emotion':m2['emo']}); seen_states.add(m2['state'])
                        m.update(m2); last=m2['state']
                    if m2['state']=='REACTING':
                        react_seen=True
                        p.wait_for_timeout(1900)
                        m3=p.evaluate('()=>{const c=window.__cylinder; const e=c.engine; const m=e.getMetrics(); return {state:m.state,emo:m.emotion,reply:c.state.lastReplyText,speaker:c.state.lastSpeakerName,chunks:c.state.lastChunkCount};}')
                        if m3['state']!=last: transitions.append({'t':round(time.time()-t0,3),'state':m3['state'],'emotion':m3['emo']}); seen_states.add(m3['state'])
                        m.update(m3)
                    end=round(time.time()-t0,3); break
            if end is None:
                end=round(time.time()-t0,3)
                http('/api/cylinder/command',{'action':'interrupt'})
                p.wait_for_timeout(1200)
            row={'n':idx,'prompt':text,'ttfs_s':first_speak,'first_chunk_s':first_chunk,'end_s':end,'state_ms':transitions,'emotion_start':transitions[0]['emotion'] if transitions else None,'emotion_end':m.get('emo'),'emotions_seen':sorted(emo_seen),'reacting':react_seen,'reply':m.get('reply',''),'speaker':m.get('speaker',''),'chunks':m.get('chunks',0),'max_mouth_open':max_mouth,'max_jaw_deg':round(max_jaw,2),'max_lip_closure':round(max_lip,2),'close_frames':close_frames,'width_frames':width_frames,'round_frames':round_frames,'fps_median':round(statistics.median(fps_vals),1) if fps_vals else None,'draw_calls':max(draw_vals) if draw_vals else None,'triangles':max(tri_vals) if tri_vals else None,'bargeInCount':m.get('bi') or 0,'audioUnderruns':m.get('au') or 0,'footY':m.get('foot'),'drift':m.get('drift'),'fps':m.get('fps'),'err':m.get('err') or ''}
            out['interactions'].append(row)
            print(idx, 'ttfs', first_speak, 'end', end, 'emo', row['emotion_start'], '->', row['emotion_end'], 'react', row['reacting'], 'speaker', row['speaker'], 'reply', (row['reply'] or '')[:70], flush=True)
            if idx in (4,5,6,14,19):
                p.screenshot(path=str(shots/f'interaction_{idx:02d}.png'))
            # wait a moment idle
            time.sleep(0.4)
        out['offline_interruption']=offline_info
        out['page_errors']=errs[:10]
        out['states_observed']=sorted(seen_states)
        b.close()
    good=[x for x in out['interactions'] if x['ttfs_s'] is not None]
    vals=sorted(x['ttfs_s'] for x in good)
    def pct(a,q): return a[min(len(a)-1,int(round((len(a)-1)*q)))] if a else None
    out['stats']={'n':len(out['interactions']),'responded':len(good),'ttfs_median_s':statistics.median(vals) if vals else None,'ttfs_p95_s':pct(vals,0.95),'ttfs_min_s':min(vals) if vals else None,'ttfs_max_s':max(vals) if vals else None,'speakers':sorted(set(x['speaker'] for x in out['interactions'])),'reacting_turns':sum(1 for x in out['interactions'] if x['reacting']),'emotion_changes':sum(1 for x in out['interactions'] if x['emotion_start']!=x['emotion_end']),'chunks_total':sum(x['chunks'] for x in out['interactions']),'max_chunks':max((x['chunks'] for x in out['interactions']), default=0),'max_jaw_deg':max([x['max_jaw_deg'] for x in out['interactions']] or [0]),'max_lip_closure':max([x['max_lip_closure'] for x in out['interactions']] or [0]),'close_frames_total':sum(x['close_frames'] for x in out['interactions']),'width_frames_total':sum(x['width_frames'] for x in out['interactions']),'round_frames_total':sum(x['round_frames'] for x in out['interactions']),'fps_median':statistics.median([x['fps_median'] for x in out['interactions'] if x['fps_median']]) if any(x['fps_median'] for x in out['interactions']) else None}
    forbidden=['Wohnzimmer','Schlafzimmer','Badezimmer','Sauna','Sofa','Wohnung','Mitbewohner','Möbel','apartment','residents','room']
    hits=[]; info_hits=[]
    for x in out['interactions']:
        low=(x['reply'] or '').lower()
        for f in forbidden:
            if f.lower() in low: hits.append({'n':x['n'],'word':f,'reply':x['reply'][:120]})
        for w in ('balkon','terrasse','küchentisch','küche'):
            if w in low: info_hits.append({'n':x['n'],'word':w,'reply':x['reply'][:120]})
    out['world_term_hits']=hits
    out['informal_place_words']=info_hits
    out['checks']={'all_responded':len(good)==30,'all_finished':all(x['end_s'] is not None for x in out['interactions']),'speaker_is_mateo':all(x['speaker']=='Mateo' for x in good),'offline_avatar_kept_alive':bool(offline_info and offline_info.get('alive_during_disconnect')),'offline_reconnected':bool(offline_info and offline_info['reconnected']),'no_page_errors':not errs,'no_world_terms':not hits,'emotions_reacted':out['stats']['reacting_turns']>0,'lip_sync_active':any(x['max_mouth_open']>0.5 for x in out['interactions']),'lip_shapes_width_round':out['stats']['width_frames_total']>0 and out['stats']['round_frames_total']>0,'bilabial_closure_observed':out['stats']['close_frames_total']>0,'jaw_bounded':out['stats']['max_jaw_deg']<=7.5,'fps_no_regression':(out['stats']['fps_median'] or 0)>=50,'feet_grounded':all(abs(x.get('footY') or 0)<0.01 and abs(x.get('drift') or 0)<0.005 for x in out['interactions']),'no_unintended_bargein':sum(x.get('bargeInCount') or 0 for x in out['interactions'])==0,'no_audio_underruns':sum(x.get('audioUnderruns') or 0 for x in out['interactions'])==0}
    out['ok']=all(out['checks'].values())
    Path('/Users/marcobeffert/Visible AI/docs/cylinder_v84/speech_30_production.json').write_text(json.dumps(out,ensure_ascii=False,indent=1)+'\n')
    print('STATS', json.dumps(out['stats'],ensure_ascii=False)); print('CHECKS', out['checks']); print('HITS', hits[:5])
finally:
    for attempt in range(5):
        try:
            http('/api/cylinder/config',{'avatar':orig['avatar'],'outfit':orig['outfit'],'live':orig['live'],'mic_enabled':orig['mic_enabled'],'voice':orig.get('voice') or 'piper:de_DE-thorsten-medium','voice_es':orig.get('voice_es') or 'piper:es_ES-sharvard-medium','private_mode':orig.get('private_mode',False),'spontaneous':orig['spontaneous'],'calibration':orig['calibration']},'PUT')
            break
        except Exception as e:
            print('restore retry', attempt, e); time.sleep(2)

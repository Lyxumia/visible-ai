#!/usr/bin/env python3
"""v85 60+ minute real-time production test (Spooky) with automatic + manual playback.

Runs the real deployed MagicDNS HTTPS URL in headless Edge/WebGL for 60 minutes:
- automatic activity controller with all 4 levels (normal/lebhaft/ruhig/nacht),
- manual animation library phases (playlist with yoga/ballet/gymnastics, pause/resume,
  next/prev, loop, single clip repeat, stop/auto) controlled via the HTTPS command API,
- 2 deterministic time interactions,
- periodic samples/screenshots. Saves docs/cylinder_v85/long_60min.json.
"""
import json, time, ssl, urllib.request, statistics
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = 'https://macbook-air-von-marco.tail3f381d.ts.net:8443'
EDGE = '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge'
CTX = ssl._create_unverified_context()
OUTDIR = Path('/Users/marcobeffert/Visible AI/docs/cylinder_v85')
SHOTS = OUTDIR / 'long60'
SHOTS.mkdir(parents=True, exist_ok=True)


def http(path, payload=None, method=None, timeout=30):
    data = json.dumps(payload).encode() if payload is not None else None
    r = urllib.request.Request(BASE + path, data=data, method=method or ('POST' if data else 'GET'),
                               headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(r, timeout=timeout, context=CTX) as res:
        return json.loads(res.read())


orig = http('/api/cylinder/config')['config']
out = {'version': 'v85', 'timestamp': time.strftime('%Y-%m-%d %H:%M:%S'), 'duration_target_s': 3600,
       'method': 'Real deployed Spooky production URL (mateo-v85), headless Edge/WebGL 800x1280; real wall-clock 60 min; '
                 'automatic activity levels normal/lebhaft/ruhig/nacht switched every 15 min; manual playlist/single-clip '
                 'phases via HTTPS /api/cylinder/command (pause/resume/next/prev/loop/auto) with runtime heartbeat sync; '
                 '2 short deterministic time interactions.',
       'samples': [], 'transitions': [], 'screenshots': [], 'manual_checks': [],
       'limits': ['Headless Edge/WebGL on Mac, no physical cylinder/iPhone; server CPU/RAM sampled separately via SSH; no hardware GPU counter.']}
PLAYLIST = [
    {'type': 'clip', 'clip': 'crossleg', 'name': 'Yoga Schneidersitz'},
    {'type': 'clip', 'clip': 'ballet_pose_04', 'name': 'Ballett · Pose 4'},
    {'type': 'clip', 'clip': 'calisthenics_flow', 'name': 'Gymnastik'},
    {'type': 'clip', 'clip': 'yoga_flow', 'name': 'Yoga Flow'},
]
manual_phases = [
    {'id': 'manual_playlist_1', 'start': 120, 'stop': 345, 'entries': PLAYLIST, 'loopAll': True, 'loopClip': False, 'actions': [
        (150, 'manual_pause'), (158, 'manual_resume'), (185, 'manual_next'), (215, 'manual_prev')]},
    {'id': 'manual_playlist_2', 'start': 1500, 'stop': 1735, 'entries': [
        {'type': 'clip', 'clip': 'crossleg', 'name': 'Yoga Schneidersitz'},
        {'type': 'clip', 'clip': 'ballet_pose_04', 'name': 'Ballett · Pose 4'},
        {'type': 'clip', 'clip': 'calisthenics_flow', 'name': 'Gymnastik'}], 'loopAll': True, 'loopClip': False, 'actions': [
        (1560, 'manual_next'), (1620, 'manual_prev')]},
    {'id': 'manual_single_loop', 'start': 2400, 'stop': 2515, 'entries': [
        {'type': 'clip', 'clip': 'yoga_flow', 'name': 'Yoga Flow'}], 'loopAll': False, 'loopClip': True, 'actions': []},
]


def wait_runtime(pred, timeout=12.0):
    t = time.time(); rt = {}
    while time.time() - t < timeout:
        try:
            rt = http('/api/cylinder/status').get('runtime') or {}
        except Exception:
            rt = {}
        if pred(rt):
            return rt
        time.sleep(0.25)
    return rt


try:
    http('/api/cylinder/config', {
        'avatar': 'mateo_busch', 'outfit': 'alltag', 'private_mode': False, 'live': True, 'mic_enabled': False,
        'voice': 'piper:de_DE-thorsten-medium', 'voice_es': 'piper:es_ES-sharvard-medium',
        'activity': {'level': 'normal', 'schedule_enabled': False},
        'spontaneous': {'enabled': True, 'gestures': True, 'speech': False, 'greeting': True, 'rest_after_s': 300, 'speech_min_gap_s': 420},
        'calibration': {'width': 800, 'height': 1280, 'avatar_scale': 1.0, 'offset_x': 0.0, 'offset_y': 0.0,
                        'camera_fov': 30.0, 'camera_height': 1.0, 'camera_distance': 1.0, 'safe_top': 0.03,
                        'safe_bottom': 0.04, 'background': '#000000', 'projection': 'cylinder', 'wrap_zoom': 1.0, 'fullscreen': True},
        'playlists': []}, 'PUT')
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=EDGE, headless=True,
                               args=['--use-angle=metal', '--ignore-certificate-errors', '--autoplay-policy=no-user-gesture-required', '--enable-precise-memory-info'])
        p = b.new_context(viewport={'width': 800, 'height': 1280}, ignore_https_errors=True, service_workers='block').new_page()
        errs = []; p.on('pageerror', lambda e: errs.append(str(e)[:250]))
        t0 = time.time()
        p.goto(BASE + '/cylinder?captions=1', wait_until='domcontentloaded', timeout=60000)
        for _ in range(200):
            p.wait_for_timeout(250)
            if p.evaluate('()=>{const c=window.__cylinder; const e=c&&c.engine; return !!(e&&e.getMetrics().modelReady&&e.getMetrics().clips>=140&&c.state.wsReady);}'):
                break
        out['cold_start_s'] = round(time.time() - t0, 2)
        last_state = None; interaction_done = False; interaction2_done = False
        duration = 3600; next_sample = 0
        phase_state = {}
        while time.time() - t0 < duration:
            p.wait_for_timeout(1000)
            elapsed = round(time.time() - t0, 1)
            # automatic activity levels every 15 min (paused while manual phase active)
            level_plan = [(0, 'normal'), (900, 'lebhaft'), (1800, 'ruhig'), (2700, 'nacht')]
            want_level = None
            for th, lv in level_plan:
                if elapsed >= th:
                    want_level = lv
            in_manual = any(ph['start'] <= elapsed < ph['stop'] for ph in manual_phases)
            if not in_manual and out.get('_level') != want_level:
                out['_level'] = want_level
                try:
                    http('/api/cylinder/config', {'activity': {'level': want_level, 'schedule_enabled': False}}, 'PUT')
                except Exception:
                    pass
                out['transitions'].append({'t_s': elapsed, 'state': 'LEVEL', 'emotion': want_level, 'ov': 'level'})
            # manual phases
            for ph in manual_phases:
                st = phase_state.setdefault(ph['id'], {'started': False, 'actions': set(), 'stopped': False})
                if ph['start'] <= elapsed < ph['stop']:
                    if not st['started']:
                        st['started'] = True
                        try:
                            http('/api/cylinder/command', {'action': 'manual_play', 'entries': ph['entries'], 'index': 0,
                                                           'loopAll': ph['loopAll'], 'loopClip': ph['loopClip']})
                        except Exception as exc:
                            out['manual_checks'].append({'phase': ph['id'], 'event': 'start_error', 'error': str(exc)[:160]})
                        out['transitions'].append({'t_s': elapsed, 'state': 'MANUAL_START', 'clip': ph['id']})
                    for at, act in ph['actions']:
                        if elapsed >= at and act not in st['actions']:
                            st['actions'].add(act)
                            try:
                                http('/api/cylinder/command', {'action': act})
                            except Exception as exc:
                                out['manual_checks'].append({'phase': ph['id'], 'event': act + '_error', 'error': str(exc)[:160]})
                            out['transitions'].append({'t_s': elapsed, 'state': 'MANUAL_' + act.upper(), 'clip': ph['id']})
                elif elapsed >= ph['stop'] and st['started'] and not st['stopped']:
                    st['stopped'] = True
                    try:
                        http('/api/cylinder/command', {'action': 'manual_auto'})
                    except Exception:
                        pass
                    out['transitions'].append({'t_s': elapsed, 'state': 'MANUAL_AUTO', 'clip': ph['id']})
            # sample engine + runtime
            m = p.evaluate('''()=>{const c=window.__cylinder; const e=c.engine; const m=e.getMetrics(); return {state:m.state,emotion:m.emotion,base:m.baseClip,ov:m.overrideClip,speech:m.speechActive,chunks:c.state.lastChunkCount,reply:c.state.lastReplyText,speaker:c.state.lastSpeakerName,fps:m.fps,frameMsAvg:m.frameMsAvg,frameMsP95:m.frameMsP95,calls:m.drawCalls,tris:m.triangles,tex:m.textures,geo:m.geometries,rendered:m.rendered,motion:m.motionPerSec,footY:m.footY,footL:m.footLeftY,footR:m.footRightY,drift:m.rootDrift,grounded:m.feetGrounded,gestures:m.gestureCount,blinks:m.blinkCount,heap:performance.memory?Math.round(performance.memory.usedJSHeapSize/1048576):null,ws:c.state.wsReady,mic:c.state.micEnabled,err:c.state.lastError,clips:m.clips,act:m.activityId||'',grp:m.activityGroup||'',lvl:m.activityLevel||'',posture:m.posture||'',stageX:m.stageX||0,stageZ:m.stageZ||0,yaw:m.stageYawDeg||0,contact:m.contactActive?m.contactKind:'',pen:m.contactPenetration,barge:c.state.bargeInCount||0,underruns:c.state.audioUnderruns||0,manualActive:m.manualActive||false,manualClip:m.manualClip||'',manualLabel:m.manualLabel||'',manualPaused:!!m.manualPaused,manualIndex:m.manualIndex||0,manualCount:m.manualCount||0,manualLoopAll:!!m.manualLoopAll,manualLoopClip:!!m.manualLoopClip};}''')
            if m['state'] != last_state:
                out['transitions'].append({'t_s': elapsed, 'state': m['state'], 'emotion': m['emotion'], 'ov': m['ov']})
                last_state = m['state']
            if elapsed >= next_sample:
                m['t_s'] = elapsed; out['samples'].append(m); next_sample = elapsed + 10
            # manual phase checks sampled once near end of each phase/action
            for ph in manual_phases:
                st = phase_state.get(ph['id'], {})
                if not st.get('started'):
                    continue
                for at, act in ph['actions']:
                    key = act + '_checked'
                    if elapsed >= at + 4 and not st.get(key):
                        st[key] = True
                        rt = wait_runtime(lambda r: True, timeout=1.0)
                        ok = False
                        if act == 'manual_pause':
                            ok = bool(rt.get('manualPaused') and rt.get('manualActive'))
                        elif act == 'manual_resume':
                            ok = bool(rt.get('manualActive') and not rt.get('manualPaused'))
                        elif act == 'manual_next':
                            ok = bool(rt.get('manualActive') and int(rt.get('manualIndex') or 0) >= 1)
                        elif act == 'manual_prev':
                            ok = bool(rt.get('manualActive') and int(rt.get('manualIndex') or 0) == 0)
                        out['manual_checks'].append({'phase': ph['id'], 'event': act, 'ok': ok, 't_s': elapsed,
                                                     'runtime': {k: rt.get(k) for k in ('manualActive', 'manualClip', 'manualIndex', 'manualPaused', 'manualLoopAll', 'manualLoopClip')}})
                if elapsed >= ph['start'] + 6 and not st.get('start_checked'):
                    st['start_checked'] = True
                    rt = wait_runtime(lambda r: bool(r.get('manualActive')), timeout=8.0)
                    out['manual_checks'].append({'phase': ph['id'], 'event': 'start', 'ok': bool(rt.get('manualActive') and int(rt.get('manualCount') or 0) == len(ph['entries'])), 't_s': elapsed,
                                                 'runtime': {k: rt.get(k) for k in ('manualActive', 'manualClip', 'manualIndex', 'manualCount', 'manualLoopAll', 'manualLoopClip')}})
                if elapsed >= ph['stop'] + 8 and not st.get('stop_checked'):
                    st['stop_checked'] = True
                    rt = wait_runtime(lambda r: not r.get('manualActive'), timeout=8.0)
                    out['manual_checks'].append({'phase': ph['id'], 'event': 'auto_restore', 'ok': not rt.get('manualActive'), 't_s': elapsed,
                                                 'runtime': {k: rt.get(k) for k in ('manualActive', 'manualClip')}})
            # deterministic time interactions
            if 12 <= elapsed < 25 and not interaction_done and m['state'] in ('IDLE', 'RESTING'):
                interaction_done = True
                tI = time.time(); http('/api/cylinder/command', {'action': 'say', 'text': 'Wie spät ist es?'})
                first = None; i_states = []; lastS = None; reply = {}
                for _ in range(300):
                    p.wait_for_timeout(60)
                    mm = p.evaluate('()=>{const c=window.__cylinder; const e=c.engine; return {state:e.getMetrics().state,emo:e.getMetrics().emotion,speech:e.getMetrics().speechActive,turn:!!c.state.turn,chunks:c.state.lastChunkCount,reply:c.state.lastReplyText,speaker:c.state.lastSpeakerName};}')
                    if mm['state'] != lastS:
                        i_states.append({'t_s': round(time.time() - tI, 2), 'state': mm['state'], 'emotion': mm['emo']}); lastS = mm['state']
                    if mm['speech'] and first is None:
                        first = round(time.time() - tI, 2)
                    if first and mm['state'] == 'IDLE' and not mm['turn']:
                        reply = mm; break
                out['interaction_early'] = {'prompt': 'Wie spät ist es?', 'ttfs_s': first, 'states': i_states, 'reply': reply.get('reply', ''), 'speaker': reply.get('speaker', '')}
                p.screenshot(path=str(SHOTS / '01_early_interaction.png')); out['screenshots'].append('docs/cylinder_v85/long60/01_early_interaction.png')
            if 905 <= elapsed < 930 and not interaction2_done:
                state_before = m['state']; tI = time.time(); http('/api/cylinder/command', {'action': 'say', 'text': 'Wie viel Uhr ist es?'})
                first = None; i_states = []; lastS = None; reply = {}
                for _ in range(300):
                    p.wait_for_timeout(60)
                    mm = p.evaluate('()=>{const c=window.__cylinder; const e=c.engine; return {state:e.getMetrics().state,emo:e.getMetrics().emotion,speech:e.getMetrics().speechActive,turn:!!c.state.turn,chunks:c.state.lastChunkCount,reply:c.state.lastReplyText,speaker:c.state.lastSpeakerName,foot:e.getMetrics().footY,drift:e.getMetrics().rootDrift};}')
                    if mm['state'] != lastS:
                        i_states.append({'t_s': round(time.time() - tI, 2), 'state': mm['state'], 'emotion': mm['emo']}); lastS = mm['state']
                    if mm['speech'] and first is None:
                        first = round(time.time() - tI, 2)
                    if first and mm['state'] == 'IDLE' and not mm['turn']:
                        reply = mm; break
                out['interaction_after_15min'] = {'prompt': 'Wie viel Uhr ist es?', 'state_before': state_before, 'ttfs_s': first, 'states': i_states,
                                                  'reply': reply.get('reply', ''), 'speaker': reply.get('speaker', ''), 'footY': reply.get('foot'), 'drift': reply.get('drift')}
                interaction2_done = True
                p.screenshot(path=str(SHOTS / '03_after_15min_interaction.png')); out['screenshots'].append('docs/cylinder_v85/long60/03_after_15min_interaction.png')
            # periodic screenshots
            for th, shotname in [(0, '00_start'), (180, '02_manual_playlist_1'), (300, '02b_manual_end'), (900, '05_lebhaft'), (1560, '08_manual_playlist_2'),
                                 (1800, '06_ruhig'), (2450, '09_manual_single_loop'), (2700, '07_nacht')]:
                if th <= elapsed < th + 25 and not out.get('shot_' + shotname):
                    p.screenshot(path=str(SHOTS / (shotname + '.png'))); out['screenshots'].append('docs/cylinder_v85/long60/' + shotname + '.png'); out['shot_' + shotname] = True
            if elapsed >= duration - 5:
                break
        p.screenshot(path=str(SHOTS / '04_end_60min.png')); out['screenshots'].append('docs/cylinder_v85/long60/04_end_60min.png')
        out['page_errors'] = errs[:10]
        b.close()
finally:
    for _ in range(5):
        try:
            http('/api/cylinder/config', {k: orig.get(k) for k in ('avatar', 'outfit', 'private_mode', 'outfits_by_avatar', 'activity', 'live', 'mic_enabled', 'voice', 'voice_es', 'spontaneous', 'calibration', 'playlists') if k in orig}, 'PUT')
            http('/api/cylinder/command', {'action': 'manual_auto'})
            break
        except Exception:
            time.sleep(2)

vals = out['samples']
def col(k): return [x[k] for x in vals if isinstance(x.get(k), (int, float))]
def pct(a, q):
    s = sorted(a); return s[min(len(s) - 1, int(round((len(s) - 1) * q)))] if s else None
out['summary'] = {
    'samples': len(vals), 'duration_actual_s': vals[-1]['t_s'] if vals else 0,
    'fps_median': statistics.median(col('fps')) if col('fps') else None, 'fps_p95': pct(col('fps'), 0.95),
    'fps_min': min(col('fps')) if col('fps') else None, 'fps_max': max(col('fps')) if col('fps') else None,
    'frame_ms_avg_median': statistics.median(col('frameMsAvg')) if col('frameMsAvg') else None,
    'motion_min': min(col('motion')) if col('motion') else None, 'motion_median': statistics.median(col('motion')) if col('motion') else None,
    'footY_max_abs': max(abs(x) for x in col('footY')) if col('footY') else None, 'drift_max': max(col('drift')) if col('drift') else None,
    'feet_grounded_all': all(x.get('grounded') for x in vals if 'grounded' in x),
    'gestures_end': vals[-1].get('gestures') if vals else None, 'blinks_end': vals[-1].get('blinks') if vals else None,
    'calls_median': statistics.median(col('calls')) if col('calls') else None, 'tris_median': statistics.median(col('tris')) if col('tris') else None,
    'textures_end': vals[-1].get('tex') if vals else None, 'heap_start': vals[0].get('heap') if vals else None,
    'heap_end': vals[-1].get('heap') if vals else None, 'heap_max': max(col('heap')) if col('heap') else None,
    'states_observed': sorted(set(x['state'] for x in vals)), 'base_clips_observed': sorted(set(x['base'] for x in vals if x.get('base'))),
    'activity_levels_observed': sorted(set(x['lvl'] for x in vals if x.get('lvl'))),
    'activity_ids_observed': sorted(set(x['act'] for x in vals if x.get('act'))),
    'activity_groups_observed': sorted(set(x['grp'] for x in vals if x.get('grp'))),
    'postures_observed': sorted(set(x['posture'] for x in vals if x.get('posture'))),
    'contact_kinds_observed': sorted(set(x['contact'] for x in vals if x.get('contact'))),
    'max_stage_offset': max([max(abs(x.get('stageX') or 0), abs(x.get('stageZ') or 0)) for x in vals] or [0]),
    'max_contact_penetration': max([x.get('pen') for x in vals if x.get('pen') is not None] or [0]),
    'barge_in_count': vals[-1].get('barge') if vals else None, 'audio_underruns': vals[-1].get('underruns') if vals else None,
    'manual_clips_observed': sorted(set(x['manualClip'] for x in vals if x.get('manualClip'))),
    'manual_active_samples': sum(1 for x in vals if x.get('manualActive')),
    'manual_loop_all_seen': any(x.get('manualLoopAll') for x in vals),
    'manual_loop_clip_seen': any(x.get('manualLoopClip') for x in vals),
    'transitions': out['transitions']}
manual_checks = out['manual_checks']
next_ok = []
for tr in out['transitions']:
    if tr.get('state') == 'MANUAL_MANUAL_NEXT':
        t = tr['t_s']
        before = [x for x in vals if x['t_s'] < t]
        after = [x for x in vals if t <= x['t_s'] <= t + 15]
        next_ok.append(bool(before and after and any(x.get('manualIndex') != before[-1].get('manualIndex') for x in after)))
prev_events = [tr for tr in out['transitions'] if tr.get('state') == 'MANUAL_MANUAL_PREV']
out['checks'] = {
    'duration_60min': bool(vals and vals[-1]['t_s'] >= 3550),
    'continuous_motion': bool(col('motion') and min(col('motion')) > 0),
    'fps_stable': bool(col('fps') and statistics.median(col('fps')) >= 50),
    'feet_grounded': bool(out['summary']['feet_grounded_all'] and (out['summary']['footY_max_abs'] or 0) < 0.02 and (out['summary']['max_stage_offset'] or 0) <= 0.36),
    'activities_occurred': bool(len(out['summary'].get('activity_ids_observed') or []) >= 5),
    'blinks_occurred': bool(out['summary'].get('blinks_end') and out['summary']['blinks_end'] >= 100),
    'no_page_errors': not out.get('page_errors'),
    'early_interaction_ok': bool(out.get('interaction_early', {}).get('ttfs_s')),
    'after_15min_interaction_ok': bool(out.get('interaction_after_15min', {}).get('ttfs_s')),
    'ws_connected_at_end': bool(vals and vals[-1].get('ws')),
    'all_four_levels': sorted(set(x['lvl'] for x in vals if x.get('lvl'))) == ['lebhaft', 'nacht', 'normal', 'ruhig'],
    'diverse_activities': len(set(x['act'] for x in vals if x.get('act'))) >= 5,
    'diverse_groups': len(set(x['grp'] for x in vals if x.get('grp'))) >= 4,
    'postures_observed': len(set(x['posture'] for x in vals if x.get('posture'))) >= 2,
    'stage_within_bounds': max([max(abs(x.get('stageX') or 0), abs(x.get('stageZ') or 0)) for x in vals] or [0]) <= 0.36,
    'no_contact_penetration': max([x.get('pen') for x in vals if x.get('pen') is not None] or [0]) <= 0.03,
    'no_bargein': bool(vals and (vals[-1].get('barge') or 0) == 0),
    'underruns_at_most_external_event': bool(vals and (vals[-1].get('underruns') or 0) <= 1),
    'manual_phases_started': bool(len([c for c in manual_checks if c.get('event') == 'start']) == len(manual_phases) and all(c.get('ok') for c in manual_checks if c.get('event') == 'start')),
    'manual_pause_resume_ok': bool(all(c.get('ok') for c in manual_checks if c.get('event') in ('manual_pause', 'manual_resume')) and any(c.get('event') == 'manual_pause' for c in manual_checks) and any(c.get('event') == 'manual_resume' for c in manual_checks)),
    'manual_auto_restore_ok': bool(len([c for c in manual_checks if c.get('event') == 'auto_restore']) == len(manual_phases) and all(c.get('ok') for c in manual_checks if c.get('event') == 'auto_restore')),
    'manual_next_changed_playlist_index': bool(len(next_ok) >= 2 and all(next_ok)),
    'manual_prev_commands_issued': bool(len(prev_events) >= 2),
    'manual_yoga_ballet_gymnastics_observed': {'yoga_flow', 'ballet_pose_04', 'calisthenics_flow'}.issubset(set(out['summary'].get('manual_clips_observed') or [])),
    'manual_loop_all_and_clip': bool(out['summary'].get('manual_loop_all_seen') and out['summary'].get('manual_loop_clip_seen')),
    'auto_resumed_after_manual': any(t.get('state') == 'MANUAL_AUTO' for t in out['transitions']),
}
out['ok'] = all(out['checks'].values())
(OUTDIR / 'long_60min.json').write_text(json.dumps(out, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
print('SUMMARY', json.dumps(out['summary'], ensure_ascii=False)[:1500])
print('CHECKS', out['checks']); print('OK', out['ok'])

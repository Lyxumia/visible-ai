#!/usr/bin/env python3
"""Build the offline neural viseme carrier clips with Ampixa TalkingHead on this Mac.

The live renderer was too slow on this M3, so TalkingHead is used offline to render
short photorealistic viseme carrier clips. The browser rig composes these frames in real time.
"""
import json, os, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPEC = json.loads((ROOT / 'tools/rig_spec.json').read_text())
FACE = ROOT / 'assets/avatar/lukas.jpg'
TTS = ROOT / 'tools/visible-tts'
OUT = ROOT / 'assets/rig/clips'; OUT.mkdir(parents=True, exist_ok=True)
AUD = ROOT / 'assets/rig/audio'; AUD.mkdir(parents=True, exist_ok=True)
TH_PY = ROOT / 'tools/talkinghead-src/.venv/bin/python'
RENDER = ROOT / 'tools/render_rig_clip.py'

only = set(sys.argv[1:])
for c in SPEC['clips']:
    cid = c['id']
    if only and cid not in only: continue
    mp4 = OUT / f'{cid}.mp4'
    meta = OUT / f'{cid}.json'
    if mp4.exists() and meta.exists():
        print(f'[{cid}] exists, skip', flush=True); continue
    wav = AUD / f'{cid}.wav'; jso = AUD / f'{cid}.json'
    t0 = time.time()
    r = subprocess.run([str(TTS), 'speak', str(wav), SPEC['voice'], c['text'], str(SPEC['rate']), str(jso)], capture_output=True, text=True)
    if r.returncode != 0 or not wav.exists():
        print(f'[{cid}] TTS failed: {r.stderr[-400:]}', flush=True); sys.exit(1)
    data = json.loads(jso.read_text())
    words = [m for m in data['markers'] if m['type'] == 1]
    sr = data['sampleRate']
    word_markers = [{'text': data['text'][m.get('location',0):m.get('location',0)+m.get('length',0)], 't': m['offset']/(4*sr)} for m in words]
    data['wordTimings'] = word_markers
    jso.write_text(json.dumps(data, ensure_ascii=False, indent=1))
    r = subprocess.run([str(TH_PY), str(RENDER), str(FACE), str(wav), str(mp4), SPEC['emotion'], str(SPEC['head_motion'])], capture_output=True, text=True, env={**os.environ, 'HF_HUB_OFFLINE': '1'})
    line = [l for l in r.stdout.splitlines() if l.startswith('SPEAK_RESULT')]
    if r.returncode != 0 or not mp4.exists() or not line:
        print(f'[{cid}] render failed (rc={r.returncode}):\n{r.stdout[-1500:]}\n{r.stderr[-1500:]}', flush=True); sys.exit(1)
    stats = json.loads(line[-1].split(' ',1)[1])
    meta.write_text(json.dumps({'id': cid, 'text': c['text'], 'wav': str(wav.relative_to(ROOT)), 'mp4': str(mp4.relative_to(ROOT)), 'wordTimings': word_markers, 'duration': data['samples']/sr, 'render': stats}, ensure_ascii=False, indent=1))
    print(f'[{cid}] done in {time.time()-t0:.1f}s ({stats["frames"]} frames, {stats["ms_per_frame"]} ms/frame)', flush=True)
print('ALL_RIG_CLIPS_DONE', flush=True)

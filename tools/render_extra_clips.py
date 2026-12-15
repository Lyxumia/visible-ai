#!/usr/bin/env python3
"""Render two extra neural clips used to harvest natural blinks, gaze and mood details."""
import json, os, subprocess, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
TTS = ROOT / 'tools/visible-tts'; TH_PY = ROOT / 'tools/talkinghead-src/.venv/bin/python'; RENDER = ROOT / 'tools/render_rig_clip.py'; FACE = ROOT / 'assets/avatar/lukas.jpg'
VOICE = 'com.apple.voice.enhanced.de-DE.Markus'
clips = [
    ('blink', 'Das ist ja schön. Ich freue mich sehr, dass du da bist. Wie geht es dir heute?', 'happy', 0.5, 0.5),
    ('think', 'Hm, lass mich kurz überlegen. Ja, ich glaube, ich weiß es. Schauen wir mal.', 'neutral', 0.5, 0.35),
]
for cid, text, emo, rate, hm in clips:
    wav = ROOT / f'assets/rig/audio_extra/{cid}.wav'; jso = ROOT / f'assets/rig/audio_extra/{cid}.json'; mp4 = ROOT / f'assets/rig/clips_extra/{cid}.mp4'; meta = mp4.with_suffix('.json')
    if mp4.exists() and meta.exists(): print(cid, 'exists'); continue
    t0 = time.time()
    r = subprocess.run([str(TTS), 'speak', str(wav), VOICE, text, str(rate), str(jso)], capture_output=True, text=True)
    if r.returncode: print('tts failed', cid, r.stderr[-300:]); sys.exit(1)
    data = json.loads(jso.read_text()); sr = data['sampleRate']; words = []
    for m in data['markers']:
        if m['type'] == 1: words.append({'text': data['text'][m.get('location',0):m.get('location',0)+m.get('length',0)], 't': m['offset']/(4*sr)})
    data['wordTimings'] = words; jso.write_text(json.dumps(data, ensure_ascii=False, indent=1))
    r = subprocess.run([str(TH_PY), str(RENDER), str(FACE), str(wav), str(mp4), emo, str(hm)], capture_output=True, text=True, env={**os.environ, 'HF_HUB_OFFLINE': '1'})
    line = [l for l in r.stdout.splitlines() if l.startswith('SPEAK_RESULT')]
    if r.returncode or not line: print('render failed', cid, r.stdout[-800:], r.stderr[-800:]); sys.exit(1)
    stats = json.loads(line[-1].split(' ',1)[1]); meta.write_text(json.dumps({'id': cid, 'text': text, 'wav': str(wav.relative_to(ROOT)), 'mp4': str(mp4.relative_to(ROOT)), 'wordTimings': words, 'duration': data['samples']/sr, 'render': stats}, ensure_ascii=False, indent=1))
    print(f'[{cid}] {time.time()-t0:.1f}s frames={stats["frames"]}', flush=True)
print('EXTRA_CLIPS_DONE', flush=True)

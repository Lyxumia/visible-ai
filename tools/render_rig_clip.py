import os, sys, time, json, logging
os.environ.setdefault('HF_HUB_OFFLINE','1')
import numpy as np
from ampixa_talkinghead import renderers, weights
import ampixa_talkinghead as th
from ampixa_talkinghead import Avatar
from ampixa_talkinghead.renderers import _CoreMLModel, NE_MIN_PSNR

class FastCoreMLRenderer:
    batch = 4
    def __init__(self):
        t=time.time()
        self.warp = _CoreMLModel(str(weights.path('coreml/warp.mlpackage')), 'CPU_AND_GPU')
        with np.load(weights.path('coreml/decoder_ref.npz')) as ref:
            x = np.random.default_rng(int(ref['seed'])).standard_normal((1,256,64,64)).astype(np.float32)
            y = ref['img'].astype(np.float32)
        for units in ('CPU_AND_NE','CPU_AND_GPU'):
            dec = _CoreMLModel(str(weights.path('coreml/decoder.mlpackage')), units)
            got = next(iter(dec.predict({'feat': x}).values()))
            psnr = 10*np.log10(1.0/max(float(np.mean((got-y)**2)),1e-12))
            if psnr >= NE_MIN_PSNR:
                self.decoder, self.decoder_units, self.decoder_psnr = dec, units, psnr; break
        print('renderer init', round(time.time()-t,1), 's warp=GPU decoder=', self.decoder_units, 'psnr', round(self.decoder_psnr,1), flush=True)
    def __call__(self, f_s, kp_s, kp_d):
        feeds = [{'f_s': f_s[i], 'kp_s': kp_s[i:i+1], 'kp_d': kp_d[i:i+1]} for i in range(len(kp_s))]
        feats = self.warp.predict(feeds)
        outs = self.decoder.predict([{'feat': next(iter(f.values()))} for f in feats])
        return np.concatenate([next(iter(o.values())) for o in outs], 0)
renderers.CoreMLRenderer = FastCoreMLRenderer

face, audio, out = sys.argv[1], sys.argv[2], sys.argv[3]
emotion = sys.argv[4] if len(sys.argv)>4 and sys.argv[4] != 'none' else None
hm = float(sys.argv[5]) if len(sys.argv)>5 else 0.6
t=time.time(); av=Avatar(face); print('avatar init', round(time.time()-t,1), flush=True)
t=time.time(); av.speak(audio, out, emotion=emotion, head_motion=hm, gestures=None, seed=7)
print('SPEAK_RESULT', json.dumps({'elapsed':round(time.time()-t,2), **av.last_stats}), flush=True)

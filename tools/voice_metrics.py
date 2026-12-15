#!/usr/bin/env python3
"""Objective acoustic metrics for voice samples (no external model downloads beyond cached Whisper).

Usage: .venv/bin/python tools/voice_metrics.py file1.wav [file2.wav ...]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf


def f0_track(x: np.ndarray, sr: int) -> np.ndarray:
    hop = int(sr * 0.02)
    win = int(sr * 0.04)
    lo, hi = int(sr / 350), int(sr / 70)
    out = []
    for i in range(0, len(x) - win, hop):
        fr = x[i:i + win]
        if np.sqrt((fr ** 2).mean()) < 0.02:
            continue
        fr = fr - fr.mean()
        ac = np.correlate(fr, fr, "full")[win - 1:]
        if ac[0] <= 0:
            continue
        k = int(np.argmax(ac[lo:hi])) + lo
        if ac[k] / ac[0] > 0.45:
            out.append(sr / k)
    return np.array(out)


def hnr_db(x: np.ndarray, sr: int) -> float:
    """Mean harmonics-to-noise ratio from autocorrelation peaks on voiced 40ms frames."""
    win = int(sr * 0.04)
    hop = int(sr * 0.02)
    lo, hi = int(sr / 350), int(sr / 70)
    vals = []
    for i in range(0, len(x) - win, hop):
        fr = x[i:i + win]
        if np.sqrt((fr ** 2).mean()) < 0.02:
            continue
        fr = fr - fr.mean()
        ac = np.correlate(fr, fr, "full")[win - 1:]
        if ac[0] <= 0:
            continue
        k = int(np.argmax(ac[lo:hi])) + lo
        r = float(ac[k] / ac[0])
        if r > 0.2:
            vals.append(10 * np.log10(max(r, 1e-4) / max(1e-4, 1 - r)))
    return float(np.median(vals)) if vals else 0.0


def metrics(path: str) -> dict:
    x, sr = sf.read(path, dtype="float32", always_2d=True)
    mono = x[:, 0]
    f = f0_track(mono, sr)
    dur = len(mono) / sr
    rms = np.sqrt((mono ** 2).mean() + 1e-12)
    # activity / pause ratio
    hop = int(sr * 0.02)
    fr = mono[: (len(mono) // hop) * hop].reshape(-1, hop)
    e = np.sqrt((fr ** 2).mean(axis=1) + 1e-12)
    th = max(0.004, float(e.max()) * 0.08)
    active = e > th
    pauses = 0
    run = 0
    for a in active:
        if not a:
            run += 1
        else:
            if run >= 8:  # >=160 ms silence
                pauses += 1
            run = 0
    S = np.abs(np.fft.rfft(mono * np.hanning(len(mono))))
    frq = np.fft.rfftfreq(len(mono), 1 / sr)
    cent = float((frq * S).sum() / max(1e-9, S.sum()))
    P = S ** 2
    hf = float(P[frq > 4000].sum() / max(1e-12, P.sum()))
    # spectral flux / frame-level f0 variation as liveliness proxy
    f0_med = float(np.median(f)) if len(f) else 0.0
    f0_std = float(np.std(f)) if len(f) else 0.0
    return {
        "file": path, "dur": round(dur, 2), "sr": sr, "peak": round(float(np.abs(mono).max()), 3), "rms": round(float(rms), 4),
        "f0_median_hz": round(f0_med, 1), "f0_std_hz": round(f0_std, 1),
        "f0_p10_p90": [round(float(np.percentile(f, 10)), 1), round(float(np.percentile(f, 90)), 1)] if len(f) else [],
        "hnr_db": round(hnr_db(mono, sr), 1), "centroid_hz": round(cent), "hf_ratio": round(hf, 3),
        "speech_ratio": round(float(active.mean()), 2), "pauses": pauses,
    }


if __name__ == "__main__":
    paths = sys.argv[1:]
    res = []
    for p in paths:
        if not Path(p).exists():
            continue
        m = metrics(p)
        res.append(m)
        print(json.dumps(m, ensure_ascii=False))
    if paths and len(res) == len(paths):
        Path("tmp/voice_metrics.json").write_text(json.dumps(res, ensure_ascii=False, indent=2))

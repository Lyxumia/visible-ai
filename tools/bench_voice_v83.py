#!/usr/bin/env python3
"""v83 voice comparison: real local Piper voices/configurations across 5 sample categories.

Runs in an isolated VISIBLE_DATA directory (no production data), synthesizes real WAV
samples through the production TTS pipeline, measures synthesis latency/duration/RTF,
audio levels/pauses/pitch variation and transcribes with local MLX Whisper for a rough
intelligibility check. Output: WAV samples + JSON report for docs/cylinder_v83.

Usage:
  VISIBLE_DATA=$(mktemp -d) .venv/bin/python tools/bench_voice_v83.py
"""
from __future__ import annotations

import asyncio
import json
import math
import os
import re
import statistics
import sys
import tempfile
import time
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if not os.environ.get("VISIBLE_DATA"):
    os.environ["VISIBLE_DATA"] = tempfile.mkdtemp(prefix="cyl83_voice_")
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402

from app import tts  # noqa: E402

OUT_DIR = ROOT / "docs" / "cylinder_v83" / "voice_samples"
REPORT = ROOT / "docs" / "cylinder_v83" / "voice_benchmark.json"

SAMPLES = {
    "greeting": ("Hallo, ich bin Mateo. Schön, dass du da bist!", "calm", "de"),
    "chat": ("Heute ist ein ruhiger Tag. Erzähl mir, wie es dir gerade geht.", "calm", "de"),
    "emotional": ("Ich freue mich wirklich, dass du da bist. Das bedeutet mir viel!", "playful", "de"),
    "long": ("Guten Abend! Ich habe heute viel nachgedacht und möchte dir eine kleine Geschichte erzählen: "
             "Von einem Spaziergang am Meer, einem warmen Kaffee und dem Gefühl, dass alles genau so sein darf, wie es ist.", "calm", "de"),
    "spanish": ("¡Hola! ¿Cómo estás? Me alegra mucho verte. Vamos a hablar un poco en español.", "playful", "es"),
}

CONFIGS = [
    {"id": "A_thorsten_medium_sharvard", "label": "Thorsten medium (v83-Standard) + Sharvard", "voice": "piper:de_DE-thorsten-medium", "voice_es": "piper:es_ES-sharvard-medium", "env": {}},
    {"id": "B_thorsten_high_sharvard", "label": "Thorsten high + Sharvard", "voice": "piper:de_DE-thorsten-high", "voice_es": "piper:es_ES-sharvard-medium", "env": {}},
    {"id": "C_karlsson_low_sharvard", "label": "Karlsson low + Sharvard", "voice": "piper:de_DE-karlsson-low", "voice_es": "piper:es_ES-sharvard-medium", "env": {}},
    {"id": "D_karlsson_low_davefx", "label": "Karlsson low + DaveFX", "voice": "piper:de_DE-karlsson-low", "voice_es": "piper:es_ES-davefx-medium", "env": {}},
    {"id": "E_thorsten_medium_classic", "label": "Thorsten medium klassisch (alte Prosodie 0.667/0.82/0.14)", "voice": "piper:de_DE-thorsten-medium", "voice_es": "piper:es_ES-sharvard-medium",
     "env": {"VISIBLE_PIPER_NOISE_SCALE": "0.667", "VISIBLE_PIPER_NOISE_W": "0.82", "VISIBLE_PIPER_SENTENCE_SILENCE": "0.14"}},
]


def norm_words(text: str) -> list[str]:
    t = text.lower()
    t = t.replace("ß", "ss").replace("ñ", "n")
    t = re.sub(r"[^a-z0-9áéíóúüöäß ]+", " ", t)
    return [w for w in t.split() if w]


def wer(ref: str, hyp: str) -> float:
    r, h = norm_words(ref), norm_words(hyp)
    if not r:
        return 0.0
    d = list(range(len(h) + 1))
    for i, rw in enumerate(r, 1):
        prev, d[0] = d[0], i
        for j, hw in enumerate(h, 1):
            cur = d[j]
            d[j] = min(d[j] + 1, d[j - 1] + 1, prev + (rw != hw))
            prev = cur
    return round(d[len(h)] / len(r), 3)


def wav_stats(path: Path) -> dict:
    import soundfile as sf
    x, sr = sf.read(str(path), dtype="float32", always_2d=True)
    mono = x[:, 0]
    peak = float(np.max(np.abs(mono))) if len(mono) else 0.0
    rms = float(np.sqrt(np.mean(mono ** 2))) if len(mono) else 0.0
    # frame energy for pause ratio and rough pitch variation (autocorrelation on voiced frames)
    fl = int(sr * 0.025)
    hop = int(sr * 0.010)
    if len(mono) > fl:
        frames = np.lib.stride_tricks.sliding_window_view(mono, fl)[::hop]
        energies = np.sqrt(np.mean(frames ** 2, axis=1))
        thr = max(0.008, float(np.percentile(energies, 90)) * 0.08)
        pause_ratio = float(np.mean(energies < thr))
        voiced = frames[energies >= thr]
    else:
        pause_ratio, voiced = 0.0, np.zeros((0, fl), dtype=np.float32)
    f0s = []
    step = max(1, len(voiced) // 120)
    min_lag, max_lag = int(sr / 320), int(sr / 65)
    for fr in voiced[::step]:
        fr = fr - np.mean(fr)
        if not np.any(fr):
            continue
        ac = np.correlate(fr, fr, mode="full")[len(fr) - 1:]
        if ac[0] <= 0 or max_lag >= len(ac):
            continue
        seg = ac[min_lag:max_lag]
        lag = int(np.argmax(seg)) + min_lag
        if ac[lag] / ac[0] > 0.35:
            f0s.append(sr / lag)
    f0_med = float(statistics.median(f0s)) if f0s else 0.0
    f0_std = float(statistics.pstdev(f0s)) if len(f0s) > 2 else 0.0
    return {
        "duration_s": round(len(mono) / float(sr), 3), "sample_rate": sr,
        "peak": round(peak, 3), "rms": round(rms, 4),
        "clipped": bool(peak >= 0.999), "pause_ratio": round(pause_ratio, 3),
        "f0_median_hz": round(f0_med, 1), "f0_std_hz": round(f0_std, 1),
    }


def transcribe(path: Path, lang: str) -> str:
    try:
        import mlx_whisper
        res = mlx_whisper.transcribe(str(path), path_or_hf_repo="mlx-community/whisper-small-mlx", language=lang)
        return str(res.get("text") or "").strip()
    except Exception as exc:
        return f"[ASR error: {exc}]"


async def run() -> dict:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    report = {"version": "v83", "engine": "Piper (lokal, CPU)", "pipeline": "app.tts.synthesize (echte Produktionskette)",
              "isolated_data": True, "samples": {k: v[0] for k, v in SAMPLES.items()}, "configs": []}
    for cfg in CONFIGS:
        saved_env = {}
        for k, v in cfg["env"].items():
            saved_env[k] = os.environ.get(k)
            os.environ[k] = v
        rows = {}
        try:
            for skey, (text, emo, lang) in SAMPLES.items():
                out = OUT_DIR / f"{cfg['id']}__{skey}.wav"
                t0 = time.perf_counter()
                try:
                    syn = await tts.synthesize(
                        text, out, voice=cfg["voice"], voice_es=cfg["voice_es"],
                        avatar="mateo_busch", emotion=emo,
                        force_language=("es" if lang == "es" else None),
                    )
                    wall = time.perf_counter() - t0
                    stats = wav_stats(out)
                    hyp = transcribe(out, lang)
                    rows[skey] = {
                        "file": str(out.relative_to(ROOT)),
                        "text": text, "emotion": emo, "lang": lang,
                        "tts_ms": int(syn.get("tts_ms", 0)), "wall_ms": int(wall * 1000),
                        "audio_s": syn.get("duration"), "rtf": round(float(syn.get("duration") or 0) / max(wall, 0.001), 2),
                        "voice_used": syn.get("voice"), "spans": syn.get("spans"),
                        "asr_text": hyp, "asr_wer": wer(text, hyp) if not hyp.startswith("[ASR error") else None,
                        "stats": stats,
                    }
                except Exception as exc:
                    rows[skey] = {"error": f"{type(exc).__name__}: {exc}"}
        finally:
            for k, v in saved_env.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
        ok = [r for r in rows.values() if "error" not in r]
        de_rows = [rows[k] for k in ("greeting", "chat", "emotional", "long") if k in rows and "error" not in rows[k]]
        report["configs"].append({
            "id": cfg["id"], "label": cfg["label"], "voice": cfg["voice"], "voice_es": cfg["voice_es"],
            "env": cfg["env"], "samples": rows,
            "summary": {
                "ok_samples": len(ok), "total_samples": len(SAMPLES),
                "median_tts_ms": int(statistics.median([r["tts_ms"] for r in ok])) if ok else None,
                "max_tts_ms": max([r["tts_ms"] for r in ok]) if ok else None,
                "median_rtf": round(statistics.median([r["rtf"] for r in ok]), 2) if ok else None,
                "median_asr_wer": round(statistics.median([r["asr_wer"] for r in ok if r.get("asr_wer") is not None]), 3) if any(r.get("asr_wer") is not None for r in ok) else None,
                "de_median_tts_ms": int(statistics.median([r["tts_ms"] for r in de_rows])) if de_rows else None,
                "de_median_rtf": round(statistics.median([r["rtf"] for r in de_rows]), 2) if de_rows else None,
            },
        })
        print(cfg["id"], report["configs"][-1]["summary"], flush=True)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("wrote", REPORT)
    return report


if __name__ == "__main__":
    asyncio.run(run())

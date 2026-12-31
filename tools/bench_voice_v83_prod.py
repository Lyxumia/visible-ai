#!/usr/bin/env python3
"""v83 voice comparison on the real Spooky production (local Piper, no cloud).

Uses /api/cylinder/voice/preview for 5 real voice configurations x 5 sample categories,
downloads the real WAVs and records synthesis latency/duration/levels. Optional local ASR
is done by a separate pass or included here with --asr.

Usage: .venv/bin/python tools/bench_voice_v83_prod.py --base https://... --out docs/cylinder_v83/voice_benchmark_spooky.json
"""
from __future__ import annotations

import argparse
import json
import re
import ssl
import statistics
import time
import urllib.request
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = {
    "greeting": ("Hallo, ich bin Mateo. Schön, dass du da bist!", "calm", "de"),
    "chat": ("Heute ist ein ruhiger Tag. Erzähl mir, wie es dir gerade geht.", "calm", "de"),
    "emotional": ("Ich freue mich wirklich, dass du da bist. Das bedeutet mir viel!", "playful", "de"),
    "long": ("Guten Abend! Ich habe heute viel nachgedacht und möchte dir eine kleine Geschichte erzählen: "
             "Von einem Spaziergang am Meer, einem warmen Kaffee und dem Gefühl, dass alles genau so sein darf, wie es ist.", "calm", "de"),
    "spanish": ("¡Hola! ¿Cómo estás? Me alegra mucho verte. Vamos a hablar un poco en español.", "playful", "es"),
}
CONFIGS = [
    {"id": "A_thorsten_medium_sharvard", "label": "Thorsten medium (v83-Prosodie) + Sharvard", "voice": "piper:de_DE-thorsten-medium", "voice_es": "piper:es_ES-sharvard-medium"},
    {"id": "B_thorsten_high_sharvard", "label": "Thorsten high + Sharvard", "voice": "piper:de_DE-thorsten-high", "voice_es": "piper:es_ES-sharvard-medium"},
    {"id": "C_karlsson_low_sharvard", "label": "Karlsson low + Sharvard", "voice": "piper:de_DE-karlsson-low", "voice_es": "piper:es_ES-sharvard-medium"},
    {"id": "D_karlsson_low_davefx", "label": "Karlsson low + DaveFX", "voice": "piper:de_DE-karlsson-low", "voice_es": "piper:es_ES-davefx-medium"},
    {"id": "E_thorsten_medium_sharvard_davefx", "label": "Thorsten medium + DaveFX", "voice": "piper:de_DE-thorsten-medium", "voice_es": "piper:es_ES-davefx-medium"},
]


def norm_words(text: str) -> list[str]:
    t = text.lower().replace("ß", "ss").replace("ñ", "n")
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
    fl = int(sr * 0.025); hop = int(sr * 0.010)
    if len(mono) > fl:
        frames = np.lib.stride_tricks.sliding_window_view(mono, fl)[::hop]
        energies = np.sqrt(np.mean(frames ** 2, axis=1))
        thr = max(0.008, float(np.percentile(energies, 90)) * 0.08)
        pause_ratio = float(np.mean(energies < thr))
    else:
        pause_ratio = 0.0
    return {"duration_s": round(len(mono) / float(sr), 3), "sample_rate": sr, "peak": round(peak, 3),
            "rms": round(rms, 4), "clipped": bool(peak >= 0.999), "pause_ratio": round(pause_ratio, 3)}


def transcribe(path: Path, lang: str) -> str:
    try:
        import mlx_whisper
        res = mlx_whisper.transcribe(str(path), path_or_hf_repo="mlx-community/whisper-small-mlx", language=lang)
        return str(res.get("text") or "").strip()
    except Exception as exc:
        return f"[ASR error: {exc}]"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="https://macbook-air-von-marco.tail3f381d.ts.net:8443")
    ap.add_argument("--out", default="docs/cylinder_v83/voice_benchmark_spooky.json")
    ap.add_argument("--samples", default="docs/cylinder_v83/voice_samples_spooky")
    ap.add_argument("--asr", action="store_true")
    args = ap.parse_args()
    base = args.base.rstrip("/")
    outdir = ROOT / args.samples; outdir.mkdir(parents=True, exist_ok=True)
    ctx = ssl._create_unverified_context() if base.startswith("https://") else None

    def http(path, payload=None, method=None, timeout=90):
        data = json.dumps(payload).encode() if payload is not None else None
        req = urllib.request.Request(base + path, data=data, method=method or ("POST" if data is not None else "GET"),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
            return json.loads(r.read())

    report = {"version": "v83", "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"), "host": "Spooky production (Windows 11, Celeron N5105), local Piper only",
              "method": "Real /api/cylinder/voice/preview calls against deployed Spooky; downloaded WAVs; optional local MLX Whisper ASR pass on the downloaded files.",
              "samples": {k: v[0] for k, v in SAMPLES.items()}, "configs": []}
    for cfg in CONFIGS:
        rows = {}
        for skey, (text, emo, lang) in SAMPLES.items():
            try:
                t0 = time.perf_counter()
                res = http("/api/cylinder/voice/preview", {"sample": skey, "lang": lang, "voice": cfg["voice"],
                                                           "voice_es": cfg["voice_es"], "avatar": "mateo_busch", "emotion": emo})
                wall = time.perf_counter() - t0
                wav = outdir / f"{cfg['id']}__{skey}.wav"
                audio_url = res["url"]
                if audio_url.startswith("/"):
                    audio_url = base + audio_url
                with urllib.request.urlopen(audio_url, timeout=60, context=ctx) as r:
                    wav.write_bytes(r.read())
                stats = wav_stats(wav)
                row = {"file": str(wav.relative_to(ROOT)), "text": text, "emotion": emo, "lang": lang,
                       "tts_ms": int(res.get("tts_ms", 0)), "wall_ms": int(wall * 1000), "audio_s": res.get("duration"),
                       "rtf": round(float(res.get("duration") or 0) / max(wall, 0.001), 2),
                       "voice_used": res.get("voice"), "spans": res.get("spans"), "stats": stats}
                if args.asr:
                    hyp = transcribe(wav, lang)
                    row["asr_text"] = hyp
                    row["asr_wer"] = wer(text, hyp) if not hyp.startswith("[ASR error") else None
                rows[skey] = row
            except Exception as exc:
                rows[skey] = {"error": f"{type(exc).__name__}: {exc}"}
        ok = [r for r in rows.values() if "error" not in r]
        de_rows = [rows[k] for k in ("greeting", "chat", "emotional", "long") if k in rows and "error" not in rows[k]]
        report["configs"].append({"id": cfg["id"], "label": cfg["label"], "voice": cfg["voice"], "voice_es": cfg["voice_es"],
                                  "samples": rows, "summary": {
                                      "ok_samples": len(ok), "total_samples": len(SAMPLES),
                                      "median_tts_ms": int(statistics.median([r["tts_ms"] for r in ok])) if ok else None,
                                      "max_tts_ms": max([r["tts_ms"] for r in ok]) if ok else None,
                                      "de_median_tts_ms": int(statistics.median([r["tts_ms"] for r in de_rows])) if de_rows else None,
                                      "de_max_tts_ms": max([r["tts_ms"] for r in de_rows]) if de_rows else None,
                                      "median_rtf": round(statistics.median([r["rtf"] for r in ok]), 2) if ok else None,
                                      "median_asr_wer": round(statistics.median([r["asr_wer"] for r in ok if r.get("asr_wer") is not None]), 3) if any(r.get("asr_wer") is not None for r in ok) else None}})
        print(cfg["id"], report["configs"][-1]["summary"], flush=True)
    p = ROOT / args.out; p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("wrote", p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

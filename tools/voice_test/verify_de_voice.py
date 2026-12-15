#!/usr/bin/env python3
"""Verify the German Piper voice (de_DE-thorsten-high) end to end.

Usage (from project root):
    HF_HUB_OFFLINE=1 .venv/bin/python tools/voice_test/verify_de_voice.py

Checks:
1. Synthesizes a German test sentence with piper (timed).
2. Probes the WAV (sample rate, duration, peak/RMS, clipping).
3. Transcribes it offline with mlx_whisper large-v3-turbo (language=de).
"""
from __future__ import annotations

import json
import os
import statistics
import subprocess
import sys
import time
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PIPER = ROOT / ".venv/bin/piper"
MODEL = ROOT / "assets/voices/de/de_DE-thorsten-high.onnx"
OUT_DIR = ROOT / "tmp/voice_test"
TEXT = "Hallo, ich bin Mateo. Schön, dass du da bist."
LENGTH_SCALE = 1.25
ASR_MODEL = "mlx-community/whisper-large-v3-turbo"


def synth(out: Path, length_scale: float) -> float:
    t0 = time.perf_counter()
    proc = subprocess.run(
        [
            str(PIPER),
            "-m", str(MODEL),
            "-f", str(out),
            "--sentence-silence", "0.1",
            "--length-scale", str(length_scale),
        ],
        input=TEXT + "\n",
        text=True,
        capture_output=True,
        check=True,
    )
    elapsed = time.perf_counter() - t0
    if proc.stderr.strip():
        print("piper stderr:", proc.stderr.strip(), file=sys.stderr)
    return elapsed


def analyze(path: Path) -> dict:
    with wave.open(str(path), "rb") as w:
        sr, n, ch, sw = w.getframerate(), w.getnframes(), w.getnchannels(), w.getsampwidth()
        raw = w.readframes(n)
    samples = [int.from_bytes(raw[i:i + 2], "little", signed=True) for i in range(0, len(raw), 2)]
    peak = max(abs(s) for s in samples)
    at_full = sum(1 for s in samples if abs(s) >= 32767)
    # Longest contiguous run at full scale: >1 would indicate flat-topped clipping.
    run = longest = 0
    for s in samples:
        if abs(s) >= 32767:
            run += 1
            longest = max(longest, run)
        else:
            run = 0
    rms = (sum(s * s for s in samples) / len(samples)) ** 0.5
    return {
        "sample_rate": sr,
        "channels": ch,
        "bits": sw * 8,
        "duration_s": round(n / sr, 3),
        "peak_dbfs": round(20 * __import__("math").log10(peak / 32768), 2),
        "rms_dbfs": round(20 * __import__("math").log10(rms / 32768), 2),
        "samples_at_full_scale": at_full,
        "longest_full_scale_run": longest,
    }


def main() -> None:
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    times = []
    out = OUT_DIR / "de_test.wav"
    for _ in range(3):
        times.append(synth(out, LENGTH_SCALE))

    import mlx_whisper

    t0 = time.perf_counter()
    result = mlx_whisper.transcribe(
        str(out), path_or_hf_repo=ASR_MODEL, language="de"
    )
    asr_time = time.perf_counter() - t0
    transcript = result.get("text", "").strip()

    report = {
        "model": str(MODEL.relative_to(ROOT)),
        "text": TEXT,
        "length_scale": LENGTH_SCALE,
        "synthesis_s": [round(t, 2) for t in times],
        "synthesis_median_s": round(statistics.median(times), 2),
        "audio": analyze(out),
        "transcript": transcript,
        "transcript_matches": transcript == TEXT,
        "asr_model": ASR_MODEL,
        "asr_time_s": round(asr_time, 2),
        "wav": str(out.relative_to(ROOT)),
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    (OUT_DIR / "verify_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()

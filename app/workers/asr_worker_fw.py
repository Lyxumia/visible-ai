#!/usr/bin/env python3
"""Persistent faster-whisper worker for Windows/Linux (CPU int8 or CUDA). Same JSON-lines protocol as the MLX worker."""
from __future__ import annotations

import contextlib
import json
import os
import sys
import time
import traceback

os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
MODEL_NAME = os.environ.get("VISIBLE_FW_MODEL", "small")
DEVICE = os.environ.get("VISIBLE_FW_DEVICE", "auto")
COMPUTE = os.environ.get("VISIBLE_FW_COMPUTE", "")
MODEL = None


def _load():
    global MODEL
    if MODEL is None:
        from faster_whisper import WhisperModel

        device = DEVICE
        compute = COMPUTE
        if device == "auto":
            try:
                import ctranslate2

                device = "cuda" if ctranslate2.get_cuda_device_count() > 0 else "cpu"
            except Exception:
                device = "cpu"
        if not compute:
            compute = "float16" if device == "cuda" else "int8"
        with contextlib.redirect_stdout(sys.stderr):
            MODEL = WhisperModel(MODEL_NAME, device=device, compute_type=compute, cpu_threads=max(2, (os.cpu_count() or 4) - 1))
    return MODEL


def _transcribe(path: str, language: str | None) -> str:
    m = _load()
    lang = None if language in (None, "", "auto", "de-auto") else language
    segments, info = m.transcribe(path, language=lang, task="transcribe", beam_size=1, vad_filter=True, condition_on_previous_text=False)
    parts = [seg.text for seg in segments]
    return "".join(parts).strip()


def main() -> None:
    _load()
    print(json.dumps({"ready": True, "model": f"faster-whisper:{MODEL_NAME} ({DEVICE}/{COMPUTE or 'auto'})"}), flush=True)
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        t0 = time.perf_counter(); rid = None
        try:
            req = json.loads(line); rid = req.get("id")
            if req.get("cmd") == "quit":
                print(json.dumps({"id": rid, "bye": True}), flush=True); break
            text = _transcribe(req["wav"], req.get("language"))
            print(json.dumps({"id": rid, "text": text, "elapsed": round(time.perf_counter() - t0, 3)}, ensure_ascii=False), flush=True)
        except Exception as exc:
            traceback.print_exc(file=sys.stderr)
            print(json.dumps({"id": rid, "error": f"{type(exc).__name__}: {exc}"}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()

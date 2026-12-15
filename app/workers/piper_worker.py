#!/usr/bin/env python3
"""Persistent Piper TTS worker. Loads ONNX voices once and answers JSON-lines requests on stdin/stdout."""
from __future__ import annotations

import contextlib
import json
import os
import sys
import time
import traceback
import wave

os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")


def main() -> None:
    from piper import PiperVoice, SynthesisConfig

    voices: dict[str, PiperVoice] = {}
    use_cuda = os.environ.get("VISIBLE_PIPER_CUDA", "0") == "1"
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        rid = None
        t0 = time.perf_counter()
        try:
            req = json.loads(line)
            rid = req.get("id")
            if req.get("cmd") == "quit":
                print(json.dumps({"id": rid, "bye": True}), flush=True)
                break
            model_path = req["model"]
            if model_path not in voices:
                with contextlib.redirect_stdout(sys.stderr):
                    voices[model_path] = PiperVoice.load(model_path, use_cuda=use_cuda)
            voice = voices[model_path]
            cfg = SynthesisConfig(
                length_scale=float(req.get("length_scale") or 1.0),
                noise_scale=float(req.get("noise_scale") or 0.667),
                noise_w_scale=float(req.get("noise_w_scale") or 0.8),
                normalize_audio=True,
                volume=1.0,
            )
            out = req["out"]
            with contextlib.redirect_stdout(sys.stderr):
                with wave.open(out, "wb") as wf:
                    voice.synthesize_wav(req["text"], wf, syn_config=cfg)
            print(json.dumps({"id": rid, "ok": True, "ms": round((time.perf_counter() - t0) * 1000), "model": os.path.basename(model_path)}), flush=True)
        except Exception as exc:
            traceback.print_exc(file=sys.stderr)
            print(json.dumps({"id": rid, "ok": False, "error": f"{type(exc).__name__}: {exc}"}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()

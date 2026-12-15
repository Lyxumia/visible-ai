#!/usr/bin/env python3
"""Persistent local Whisper worker (MLX). Reads JSON-lines requests on stdin, writes JSON-lines responses on stdout."""
from __future__ import annotations

import contextlib
import json
import os
import sys
import time
import traceback
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

DEFAULT_MODEL = os.environ.get("VISIBLE_ASR_MODEL", "mlx-community/whisper-small-mlx")


def _transcribe(path: str, model: str, language: str, prompt: str | None) -> str:
    import mlx_whisper

    kwargs = dict(
        path_or_hf_repo=model,
        task="transcribe",
        temperature=0.0,
        condition_on_previous_text=False,
        word_timestamps=False,
    )
    if language and language not in ("auto", "de-auto"):
        kwargs["language"] = language
    if prompt:
        kwargs["initial_prompt"] = prompt
    with contextlib.redirect_stdout(sys.stderr):
        res = mlx_whisper.transcribe(path, **kwargs)
    return (res.get("text") or "").strip()


def main() -> None:
    model = DEFAULT_MODEL
    print(json.dumps({"ready": True, "model": model}), flush=True)
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        t0 = time.perf_counter()
        rid = None
        try:
            req = json.loads(line)
            rid = req.get("id")
            if req.get("cmd") == "quit":
                print(json.dumps({"id": rid, "bye": True}), flush=True)
                break
            text = _transcribe(req["wav"], req.get("model") or model, req.get("language") or "de", req.get("prompt"))
            try:
                import mlx.core as mx
                mx.clear_cache()
            except Exception:
                pass
            print(json.dumps({"id": rid, "text": text, "elapsed": round(time.perf_counter() - t0, 3)}, ensure_ascii=False), flush=True)
        except Exception as exc:  # keep the worker alive
            traceback.print_exc(file=sys.stderr)
            print(json.dumps({"id": rid, "error": f"{type(exc).__name__}: {exc}"}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()

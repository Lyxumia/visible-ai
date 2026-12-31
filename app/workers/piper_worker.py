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


def _load_voice(path: str, use_cuda: bool):
    from piper import PiperVoice, PiperConfig
    if use_cuda:
        return PiperVoice.load(path, use_cuda=True)
    import json
    import onnxruntime as ort
    cfg_path = path + ".json"
    with open(cfg_path, "r", encoding="utf-8") as f:
        cfg_dict = json.load(f)
    try:
        from piper_tts.voice import ESPEAK_DATA_DIR
    except Exception:
        from piper.voice import ESPEAK_DATA_DIR
    so = ort.SessionOptions()
    so.intra_op_num_threads = max(1, int(os.environ.get("VISIBLE_PIPER_THREADS", "4") or "4"))
    so.inter_op_num_threads = 1
    so.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    # Avoid busy-waiting ORT worker threads that starve the concurrent Ollama LLM threads on the 4-core Celeron.
    try:
        so.add_session_config_entry("session.intra_op.allow_spinning", "0")
        so.add_session_config_entry("session.inter_op.allow_spinning", "0")
    except Exception:
        pass
    sess = ort.InferenceSession(path, sess_options=so, providers=["CPUExecutionProvider"])
    return PiperVoice(config=PiperConfig.from_dict(cfg_dict), session=sess,
                      espeak_data_dir=ESPEAK_DATA_DIR, download_dir=".")


def main() -> None:
    from piper import PiperVoice, SynthesisConfig
    from pathlib import Path
    if os.name == "nt":
        try:
            import ctypes
            # Give short Piper syntheses HIGH priority over the continuous Ollama generation so audio
            # chunks are ready in time instead of starving and causing multi-second playback gaps.
            k32 = ctypes.windll.kernel32
            k32.GetCurrentProcess.restype = ctypes.c_void_p
            k32.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
            k32.SetPriorityClass.restype = ctypes.c_int
            k32.SetPriorityClass(k32.GetCurrentProcess(), 0x00000080)
        except Exception:
            pass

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
                    voices[model_path] = _load_voice(model_path, use_cuda)
            voice = voices[model_path]
            cfg = SynthesisConfig(
                length_scale=float(req.get("length_scale") or 1.0),
                noise_scale=float(req.get("noise_scale") or 0.667),
                noise_w_scale=float(req.get("noise_w_scale") or 0.8),
                normalize_audio=True,
                volume=1.0,
                sentence_silence=float(req.get("sentence_silence") or 0.0),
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

#!/usr/bin/env python3
"""Persistent Qwen3-TTS (MLX) worker with voice cloning. JSON-lines protocol on stdin/stdout.

Started with the project's dedicated MLX TTS environment (tools/tts-venv/bin/python) so the main server
environment stays free of heavyweight MLX/TTS dependencies. The voice model is loaded once and kept warm.
"""
from __future__ import annotations

import base64
import contextlib
import json
import os
import sys
import tempfile
import time
import traceback
from pathlib import Path

import numpy as np
import soundfile as sf


def config_tmp_dir() -> str:
    d = os.environ.get("VISIBLE_TMP_DIR") or os.path.join(os.path.expanduser("~"), ".cache", "visible-ai-tmp")
    try:
        os.makedirs(d, exist_ok=True)
    except OSError:
        d = tempfile.gettempdir()
    return d

os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
DEFAULT_MODEL = os.environ.get("VISIBLE_QWEN_TTS_MODEL", "mlx-community/Qwen3-TTS-12Hz-1.7B-Base-4bit")
ALIGNER_MODEL = os.environ.get("VISIBLE_QWEN_ALIGNER_MODEL", "mlx-community/Qwen3-ForcedAligner-0.6B-8bit")
_ALIGN_LANGS = {"german": "German", "spanish": "Spanish", "english": "English", "auto": "English"}


_KNEE = 0.89


def _soft_limit(x: np.ndarray) -> np.ndarray:
    """Static soft limiter (identity below 0.89). Prevents libsndfile's integer wrap-around on float->PCM_16 overflow."""
    x = np.asarray(x, dtype=np.float32)
    a = np.abs(x)
    if a.size == 0 or float(a.max()) <= _KNEE:
        return x
    over = a > _KNEE
    y = x.copy()
    room = 1.0 - _KNEE
    y[over] = np.sign(x[over]) * (_KNEE + room * np.tanh((a[over] - _KNEE) / room))
    return np.clip(y, -0.999, 0.999).astype(np.float32)


def _declick_edges(x: np.ndarray, sr: int, head_s: float = 0.003, tail_s: float = 0.008) -> np.ndarray:
    """Raised-cosine edge fades for a COMPLETE phrase (never for streamed parts)."""
    x = np.array(x, dtype=np.float32, copy=True)
    n = len(x)
    k = min(n // 3, int(sr * head_s))
    if k > 8:
        x[:k] *= 0.5 - 0.5 * np.cos(np.linspace(0.0, np.pi, k, dtype=np.float32))
    k = min(n // 3, int(sr * tail_s))
    if k > 8:
        x[-k:] *= 0.5 + 0.5 * np.cos(np.linspace(0.0, np.pi, k, dtype=np.float32))
    return x


def _load_aligner():
    from mlx_audio.stt.utils import load_model as load_stt_model
    return load_stt_model(ALIGNER_MODEL)


def _align_words(aligner, wav_path: str, text: str, lang: str) -> list[dict]:
    res = aligner.generate(audio=wav_path, text=text, language=_ALIGN_LANGS.get((lang or "auto").lower(), "English"))
    out = []
    for it in getattr(res, "items", []) or []:
        t = str(getattr(it, "text", "") or "").strip()
        if not t:
            continue
        out.append({"text": t, "t": round(float(it.start_time), 3), "end": round(float(it.end_time), 3)})
    return out


def main() -> None:
    model = None
    aligner = None
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        rid = None
        t0 = time.perf_counter()
        try:
            req = json.loads(line)
            rid = req.get("id")
            cmd = req.get("cmd") or "speak"
            if cmd == "quit":
                print(json.dumps({"id": rid, "bye": True}), flush=True)
                break
            if cmd in ("warmup", "speak", "stream"):
                if model is None:
                    from mlx_audio.tts.utils import load_model

                    with contextlib.redirect_stdout(sys.stderr):
                        model = load_model(req.get("model") or DEFAULT_MODEL)
                    # The forced aligner (1.3 GB) is optional: the built-in acoustic phrase estimator already anchors
                    # word timings to detected pauses with ~80 ms accuracy and saves memory + per-chunk latency.
                    if os.environ.get("VISIBLE_QWEN_ALIGNER", "0").strip().lower() in ("1", "true", "on", "yes"):
                        try:
                            with contextlib.redirect_stdout(sys.stderr):
                                aligner = _load_aligner()
                        except Exception:
                            traceback.print_exc(file=sys.stderr)
                            aligner = None
                    if cmd == "warmup":
                        # Compile the Metal kernels once with a tiny generation + alignment so the first real reply is fast.
                        try:
                            import tempfile
                            root = Path(__file__).resolve().parents[2]
                            ref_wav = str(root / "assets/voices/mateo_v2/ref_de.wav")
                            ref_txt = (root / "assets/voices/mateo_v2/ref_de.txt").read_text(encoding="utf-8").strip()
                            with contextlib.redirect_stdout(sys.stderr):
                                res = list(model.generate(text="Hallo.", ref_audio=ref_wav, ref_text=ref_txt, lang_code="german"))
                            audio = np.concatenate([np.asarray(r.audio, dtype=np.float32).reshape(-1) for r in res])
                            sr = int(getattr(res[0], "sample_rate", 24000))
                            fd, tmp = tempfile.mkstemp(suffix=".wav", dir=str(config_tmp_dir()))
                            os.close(fd)
                            sf.write(tmp, audio, sr, subtype="PCM_16")
                            if aligner is not None:
                                _align_words(aligner, tmp, "Hallo.", "german")
                            try:
                                os.unlink(tmp)
                            except OSError:
                                pass
                        except Exception:
                            traceback.print_exc(file=sys.stderr)
                        print(json.dumps({"id": rid, "ok": True, "warmed": True, "aligner": bool(aligner), "load_ms": round((time.perf_counter() - t0) * 1000)}), flush=True)
                        continue
                    print(json.dumps({"id": rid, "ok": True, "warmed": True, "aligner": bool(aligner), "load_ms": round((time.perf_counter() - t0) * 1000)}), flush=True)
                kwargs = {
                    "text": req["text"],
                    "ref_audio": req.get("ref_audio"),
                    "ref_text": req.get("ref_text") or "",
                    "lang_code": req.get("lang") or "auto",
                }
                if req.get("speed"):
                    kwargs["speed"] = float(req["speed"])
                if req.get("temperature") is not None:
                    kwargs["temperature"] = float(req["temperature"])
                if cmd == "stream":
                    # True incremental synthesis: yield raw float32 PCM chunks as soon as the model produces them.
                    kwargs["stream"] = True
                    kwargs["streaming_interval"] = max(0.12, float(req.get("streaming_interval") or 0.28))
                    kwargs["streaming_context_size"] = int(req.get("streaming_context_size") or 25)
                    # Retain PCM only when a caller explicitly requests the complete WAV.
                    out = req.get("out")
                    pieces = [] if out else None
                    total_samples = 0
                    sr = 24000
                    seq = 0
                    proto_out = sys.stdout  # real protocol stdout (redirect keeps model logs off the JSON stream)
                    with contextlib.redirect_stdout(sys.stderr):
                        for r in model.generate(**kwargs):
                            a = _soft_limit(np.asarray(r.audio, dtype=np.float32).reshape(-1))
                            if len(a) == 0:
                                continue
                            sr = int(getattr(r, "sample_rate", sr))
                            total_samples += len(a)
                            if pieces is not None:
                                pieces.append(a)
                            print(json.dumps({
                                "id": rid, "stream": True, "seq": seq,
                                "audio_b64": base64.b64encode(a.tobytes()).decode("ascii"),
                                "sample_rate": sr, "samples": int(len(a)), "dur": round(len(a) / float(sr), 3),
                            }), file=proto_out, flush=True)
                            seq += 1
                    if not total_samples:
                        raise RuntimeError("model returned no audio")
                    if out:
                        audio = np.concatenate(pieces)
                        sf.write(out, audio, sr, subtype="PCM_16")
                    try:
                        import mlx.core as mx
                        mx.clear_cache()
                    except Exception:
                        pass
                    print(json.dumps({"id": rid, "ok": True, "done": True, "stream": False, "sample_rate": sr, "samples": int(total_samples), "duration": round(total_samples / float(sr), 3), "chunks": seq, "ms": round((time.perf_counter() - t0) * 1000)}), file=proto_out, flush=True)
                    continue
                with contextlib.redirect_stdout(sys.stderr):
                    results = list(model.generate(**kwargs))
                if not results:
                    raise RuntimeError("model returned no audio")
                audio = np.concatenate([np.asarray(r.audio, dtype=np.float32).reshape(-1) for r in results])
                if len(audio) == 0:
                    raise RuntimeError("empty audio")
                sr = int(getattr(results[0], "sample_rate", 24000))
                out = req["out"]
                audio = _declick_edges(_soft_limit(audio), sr)
                sf.write(out, audio, sr, subtype="PCM_16")
                t_tts = time.perf_counter()
                gen_ms = round((t_tts - t0) * 1000)
                words = []
                if aligner is not None:
                    try:
                        words = _align_words(aligner, out, req["text"], req.get("lang") or "auto")
                    except Exception:
                        traceback.print_exc(file=sys.stderr)
                        words = []
                try:
                    import mlx.core as mx
                    mx.clear_cache()
                except Exception:
                    pass
                print(json.dumps({"id": rid, "ok": True, "sample_rate": sr, "samples": int(len(audio)), "duration": round(len(audio) / float(sr), 3), "words": words, "gen_ms": gen_ms, "align_ms": round((time.perf_counter() - t_tts) * 1000), "ms": round((time.perf_counter() - t0) * 1000)}), flush=True)
            else:
                print(json.dumps({"id": rid, "ok": False, "error": f"unknown command: {cmd}"}), flush=True)
        except Exception as exc:
            traceback.print_exc(file=sys.stderr)
            print(json.dumps({"id": rid, "ok": False, "error": f"{type(exc).__name__}: {exc}"}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()

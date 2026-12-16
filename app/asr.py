"""Local speech-to-text service (persistent MLX Whisper worker)."""
from __future__ import annotations

import asyncio
import json
import os
import platform
import sys
import tempfile
import time
from pathlib import Path

from . import config


class ASRService:
    def __init__(self) -> None:
        self.proc: asyncio.subprocess.Process | None = None
        self.lock = asyncio.Lock()
        self.ready = False
        self.loading = False
        self.error: str | None = None
        self.backend = self._choose_backend()
        self.model = (os.environ.get("VISIBLE_FW_MODEL", "small") if self.backend == "faster-whisper" else os.environ.get("VISIBLE_ASR_MODEL", "mlx-community/whisper-small-mlx"))
        self.last_elapsed: float | None = None
        self._req_id = 0
        self._log_path = config.LOG_DIR / "asr.log"

    def _choose_backend(self) -> str:
        env = (os.environ.get("VISIBLE_ASR_BACKEND") or "").lower()
        if env in ("faster-whisper", "faster_whisper", "fw"):
            return "faster-whisper"
        if platform.system() != "Darwin" or platform.machine() != "arm64":
            return "faster-whisper"
        try:
            import mlx_whisper  # noqa: F401
            return "mlx"
        except Exception:
            return "faster-whisper"

    def _python(self) -> str:
        # The application's own venv carries the ASR stack; allow override for exotic setups.
        env = os.environ.get("VISIBLE_ASR_PYTHON")
        if env and Path(env).exists():
            return env
        return sys.executable

    def status(self) -> dict:
        return {
            "ok": self.ready and self.proc is not None and self.proc.returncode is None,
            "loading": self.loading,
            "model": self.model,
            "engine": "MLX Whisper (lokal)" if self.backend == "mlx" else f"faster-whisper (lokal, {self.model})",
            "backend": self.backend,
            "error": self.error,
            "last_elapsed": self.last_elapsed,
        }

    async def _start(self, timeout: float = 45.0) -> None:
        if self.proc is not None and self.proc.returncode is None:
            return
        worker_name = "asr_worker_fw.py" if self.backend == "faster-whisper" else "asr_worker.py"
        worker = str(config.ROOT / "app" / "workers" / worker_name)
        env = {**os.environ, "PYTHONUNBUFFERED": "1", "GLOG_minloglevel": "2"}
        if self.backend == "mlx":
            env["HF_HUB_OFFLINE"] = "1"
        else:
            env.setdefault("VISIBLE_FW_MODEL", self.model)
        logf = open(self._log_path, "ab")
        self.proc = await asyncio.create_subprocess_exec(
            self._python(), "-u", worker,
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=logf,
            env=env, cwd=str(config.ROOT),
        )
        # Worker emits a ready line after imports/model load. The caller's request deadline bounds it.
        try:
            line = await asyncio.wait_for(self.proc.stdout.readline(), timeout=max(0.05, timeout))
        except asyncio.TimeoutError:
            self._kill()
            raise RuntimeError("ASR timeout (worker start)")
        if not line:
            self._kill()
            raise RuntimeError("ASR worker exited during start (see data/logs/asr.log)")
        try:
            hello = json.loads(line.decode("utf-8", "ignore"))
        except Exception:
            hello = {}
        self.model = hello.get("model", self.model)
        self.ready = True
        self.error = None

    def _kill(self) -> None:
        try:
            if self.proc and self.proc.returncode is None:
                self.proc.kill()
        except Exception:
            pass
        self.proc = None
        self.ready = False

    async def _request(self, payload: dict, timeout: float = 120.0) -> dict:
        deadline = time.monotonic() + max(0.05, timeout)
        if self.proc is None or self.proc.returncode is not None or self.proc.stdin is None or self.proc.stdout is None:
            await self._start(timeout=max(0.05, deadline - time.monotonic()))
        assert self.proc is not None and self.proc.stdin is not None and self.proc.stdout is not None
        remaining = deadline - time.monotonic()
        if remaining <= 0.0:
            self._kill()
            raise RuntimeError("ASR timeout")
        data = (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8")
        self.proc.stdin.write(data)
        await self.proc.stdin.drain()
        try:
            raw = await asyncio.wait_for(self.proc.stdout.readline(), timeout=remaining)
        except asyncio.TimeoutError:
            self._kill()
            raise RuntimeError("ASR timeout")
        if not raw:
            self._kill()
            raise RuntimeError("ASR worker crashed (see data/logs/asr.log)")
        return json.loads(raw.decode("utf-8", "ignore"))

    async def transcribe(self, wav_path: str, language: str = "de", prompt: str | None = None, timeout: float = 120.0) -> dict:
        # The timeout is a total budget for lock wait + worker start/model load + transcription.
        deadline = time.monotonic() + max(0.05, timeout)
        try:
            await asyncio.wait_for(self.lock.acquire(), timeout=max(0.05, deadline - time.monotonic()))
        except asyncio.TimeoutError:
            self.error = "ASR timeout (busy)"
            raise RuntimeError("ASR timeout (busy)")
        self.loading = True
        t0 = time.perf_counter()
        try:
            remaining = deadline - time.monotonic()
            if remaining <= 0.0:
                raise RuntimeError("ASR timeout")
            self._req_id += 1
            res = await self._request(
                {"id": self._req_id, "wav": str(wav_path), "language": language or "auto", "prompt": prompt, "model": self.model},
                timeout=remaining,
            )
            if res.get("error"):
                raise RuntimeError(res["error"])
            self.last_elapsed = res.get("elapsed")
            self.error = None
            return {"text": (res.get("text") or "").strip(), "language": res.get("language") or "", "elapsed": res.get("elapsed") or round(time.perf_counter() - t0, 3)}
        except Exception as exc:
            self.error = str(exc)
            raise
        finally:
            self.loading = False
            self.lock.release()

    async def warmup(self) -> None:
        """Load the Whisper weights in the background so the first spoken sentence is fast."""
        if self.ready:
            return
        tmp = None
        try:
            import numpy as np
            import soundfile as sf

            fd, tmp = tempfile.mkstemp(suffix=".wav", dir=str(config.TMP_DIR))
            os.close(fd)
            sr = 16000
            t = np.arange(sr // 2, dtype=np.float32) / sr
            sf.write(tmp, 0.0005 * np.sin(2 * np.pi * 220 * t), sr, subtype="PCM_16")
            self.loading = True
            await self.transcribe(tmp, language="de", prompt="", timeout=180)
        except Exception as exc:
            self.error = str(exc)
        finally:
            self.loading = False
            if tmp:
                try:
                    os.unlink(tmp)
                except OSError:
                    pass

    async def stop(self) -> None:
        try:
            if self.proc and self.proc.returncode is None:
                try:
                    self.proc.stdin.write(b'{"cmd":"quit"}\n')
                    await self.proc.stdin.drain()
                except Exception:
                    pass
                try:
                    await asyncio.wait_for(self.proc.wait(), timeout=2)
                except Exception:
                    self._kill()
        finally:
            self.proc = None
            self.ready = False


asr_service = ASRService()

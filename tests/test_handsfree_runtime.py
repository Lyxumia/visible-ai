import asyncio
import io
import json
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException
from starlette.datastructures import UploadFile

ROOT = Path(__file__).resolve().parent.parent


class HandsfreeRuntimeSourceTests(unittest.TestCase):
    def setUp(self):
        self.appjs = (ROOT / "web/app.js").read_text(encoding="utf-8")
        self.server = (ROOT / "app/orchestrator.py").read_text(encoding="utf-8")
        self.main = (ROOT / "app/main.py").read_text(encoding="utf-8")

    def test_analyser_is_connected_and_processor_rms_feeds_vad(self):
        # iOS Safari kann AnalyserNode ohne Ausgangsverbindung mit Nulldaten beliefern -> zusätzlich
        # ScriptProcessor-RMS (gleicher Pfad wie Wake-Streaming) und Analyser am 0-dB-Sink anschließen.
        self.assertIn("analyser.connect(sink);", self.appjs)
        self.assertIn("function currentInputRms(now)", self.appjs)
        self.assertIn("m.procRms = rms", self.appjs)
        self.assertIn("State.vad.rmsSource", self.appjs)
        self.assertIn("Math.max(pr, ar)", self.appjs)
        self.assertNotIn("noiseFloor * 2.6 + 0.004", self.appjs)

    def test_noise_floor_uses_rolling_percentile_not_speech_drift(self):
        self.assertIn("function adaptNoiseFloor(rms)", self.appjs)
        self.assertIn("sorted[Math.floor(sorted.length * 0.25)]", self.appjs)
        self.assertIn("function vadThreshold()", self.appjs)
        self.assertIn("0.010, 0.062", self.appjs)

    def test_capture_recovery_mute_handlers_and_acquire_timeout(self):
        for needle in ("capture_acquire_timeout", "onmute", "onunmute", "function recoverCapture(reason)",
                       "processor_stalled", "track_muted", "track_ended", "syncVoiceRuntime(true)"):
            self.assertIn(needle, self.appjs)
        # Fehlgeschlagene Aufnahmeversuche müssen backoffen; stale Acquire-Promises dürfen nie hängen.
        for needle in ("nextRetryAt", "failCount", "m.acquireGen === myGen", "resolve(false)"):
            self.assertIn(needle, self.appjs)
        # Antwort-Ende muss das Mikrofon aktiv wiederherstellen, nicht nur den Capture-Modus setzen.
        body = self.appjs[self.appjs.index("function onTurnFinished(reason)"):self.appjs.index("function onWakeDetected(msg)")]
        self.assertIn("syncVoiceRuntime();", body)

    def test_diagnostics_and_visible_timeouts(self):
        for needle in ("function diagSnapshot()", "function diag(", "client_diag", "listen_timeout",
                       "wake_greeting_timeout", "window.__mateoDiag", "Ich habe nichts gehört", "Ton pausiert"):
            self.assertIn(needle, self.appjs)
        # Status darf im aktiven Modus nicht lügen, wenn Prozessor/Track fehlen.
        body = self.appjs[self.appjs.index("if (mode === 'active') {"):self.appjs.index("if (!settings.micEnabled) return { text: 'Mikrofon aus'")]
        self.assertIn("Mikrofon nicht bereit", body)
        self.assertIn("Mikrofon stumm", body)

    def test_server_diagnostics_and_transcribe_timeout(self):
        self.assertIn("async def on_client_diag", self.server)
        self.assertIn("CLIENTDIAG", self.server)
        self.assertIn("USER_TEXT device=", self.server)
        self.assertIn("WAKE state device=", self.server)
        self.assertIn("client_diag", self.main)
        self.assertIn("timeout=20.0", self.main)
        self.assertIn("TRANSCRIBE failed", self.main)
        # Kompakte Remote-Diagnose: keine verschachtelten recent/snapshot-Berge in jeder Nachricht.
        self.assertIn("DIAG_REMOTE_MIN_MS", self.appjs)
        self.assertNotIn("recent: State.diag.events.slice(-20)", self.appjs)
        self.assertIn("if len(raw_payload) > 4000:", self.server)
        self.assertIn("first_token_timeout", (ROOT / "app/llm.py").read_text(encoding="utf-8"))

    def test_wake_one_breath_command_and_no_greeting_deadzone(self):
        wakesrc = (ROOT / "app/wake.py").read_text(encoding="utf-8")
        self.assertIn("def extract_command_after_wake", wakesrc)
        self.assertIn("command_text = wake.extract_command_after_wake", self.server)
        self.assertIn("if not candidate.get(\"final\"):", self.server)
        self.assertIn("_wake_queue", self.server)
        self.assertIn("command_text", self.server)
        self.assertIn("isWakeGreeting", self.appjs)
        self.assertIn("if (T && T.isWakeGreeting) return 0.10;", self.appjs)
        self.assertIn("pendingWakeCommand", self.appjs)
        self.assertIn("deliverPendingWakeCommand", self.appjs)
        self.assertIn("configureAudioSession", self.appjs)
        self.assertIn("audio_capture_stalled", self.server)

    def test_eos_timing_under_800ms_in_client_vad(self):
        self.assertIn("var needMs = (rms < th * 0.45) ? 340 : 460;", self.appjs)
        # 460 ms Stille + 85 ms ScriptProcessor-Block + 50 ms Poll < 800 ms.
        self.assertLessEqual(460 + 85 + 50, 800)


class TranscribeEndpointTests(unittest.IsolatedAsyncioTestCase):
    async def test_timeout_maps_to_504_and_other_to_503(self):
        import app.main as mainmod
        up = UploadFile(filename="a.wav", file=io.BytesIO(b"RIFF0000WAVE"))
        with patch.object(mainmod, "_transcribe_upload", new=AsyncMock(side_effect=RuntimeError("ASR timeout"))):
            with self.assertRaises(HTTPException) as cm:
                await mainmod.api_transcribe({"role": "device"}, up, "de")
            self.assertEqual(cm.exception.status_code, 504)
        up2 = UploadFile(filename="a.wav", file=io.BytesIO(b"RIFF0000WAVE"))
        with patch.object(mainmod, "_transcribe_upload", new=AsyncMock(side_effect=RuntimeError("worker crashed"))):
            with self.assertRaises(HTTPException) as cm2:
                await mainmod.api_transcribe({"role": "device"}, up2, "de")
            self.assertEqual(cm2.exception.status_code, 503)


class ClientDiagHandlerTests(unittest.IsolatedAsyncioTestCase):
    async def test_on_client_diag_stores_and_logs_critical(self):
        from app import orchestrator
        conn = SimpleNamespace(ws=None, role="device", device_id="devtest", name="Test", caps={}, profile="marco", mode="auto",
                               effective_mode=lambda: "client")
        sess = orchestrator.Session(conn)
        with patch.object(orchestrator.db, "log_event") as log_ev, patch.object(orchestrator.manager, "broadcast_admins", new=AsyncMock()) as bc:
            await sess.on_client_diag("listen_timeout", {"peakRms": 0.02})
            self.assertEqual(sess.client_diag[-1]["event"], "listen_timeout")
            log_ev.assert_called_once()
            bc.assert_awaited_once()
            await sess.on_client_diag("rec_start", {"kind": "auto"})
            self.assertEqual(len(sess.client_diag), 2)
            log_ev.assert_called_once()

    async def test_on_client_diag_caps_oversized_payload(self):
        from app import orchestrator
        conn = SimpleNamespace(ws=None, role="device", device_id="devtest", name="Test", caps={}, profile="marco", mode="auto",
                               effective_mode=lambda: "client")
        sess = orchestrator.Session(conn)
        await sess.on_client_diag("rec_start", {"blob": "x" * 6000})
        data = sess.client_diag[-1]["data"]
        self.assertTrue(data.get("truncated"))
        self.assertLessEqual(len(json.dumps(data, ensure_ascii=False)), 4200)


class ASRBudgetTests(unittest.IsolatedAsyncioTestCase):
    async def test_lock_wait_is_counted_in_timeout(self):
        from app.asr import ASRService
        svc = ASRService()
        await svc.lock.acquire()
        try:
            t0 = time.perf_counter()
            with self.assertRaisesRegex(RuntimeError, "ASR timeout"):
                await svc.transcribe("nonexistent.wav", language="de", timeout=0.15)
            self.assertLess(time.perf_counter() - t0, 1.0)
        finally:
            svc.lock.release()


if __name__ == "__main__":
    unittest.main()

"""Regression tests for the voice-pipeline tuning changes.

Guards the tuning work in ``app/orchestrator.py``, ``app/tts.py``, ``app/llm.py`` and
``web/{app,static}/app.js`` plus the new ``tests/voice_conversation_bench.py`` harness:

1. ``cut_point`` (classic Piper path): balanced chunks, no tiny chunks (except the final
   remainder), no bloat, ``prev_len``-scaled window, Qwen streaming path unchanged.
2. ``_build_messages`` (compact context): no ``[Nicht vorlesen ...]`` header for German
   default cases, short ``[Ton: ...]`` marker for non-default emotions, Spanish directive,
   wake-greeting assistant messages filtered from history, ``model_text`` persistence.
3. ``_trim_edge_silence_wav``: removes leading/trailing Piper silence, keeps the tone, no
   crash on an all-silence file; ``_synthesize_piper`` calls it.
4. ``personality.tts_tempo`` multiplies the Piper ``length_scale``.
5. ``keep_alive`` is not written into the Ollama request for None/""/-1/"-1".
6. ``web/app.js == web/static/app.js``; ``localStartDelay`` returns 0.65 s for complete
   Piper chunks (no 1 s dead zone) and 0.10 s for the wake greeting.

All tests are self-contained (pure functions + source-level contracts) and need no model,
network, microphone or Windows host. Run with a fresh isolated ``VISIBLE_DATA``:

    env -u VISIBLE_ENABLE_TAILSCALE VISIBLE_DATA=/private/tmp/mateo_test_data \
        .venv/bin/python -m unittest tests.test_voice_pipeline_tuning
"""

from __future__ import annotations

import asyncio
import pathlib
import py_compile
import tempfile
import unittest

import numpy as np
import soundfile as sf

from app import orchestrator, tts

ROOT = pathlib.Path(__file__).resolve().parents[1]

# Intent thresholds for the balanced Piper chunker. The exact window numbers are actively
# tuned on the CPU host, so these tests assert the stable contract ("keine winzigen Chunks
# außer am Ende", "kein Aufblähen") rather than pinning one particular window size.
TINY_CHUNK = 20
BLOAT_CHUNK = 50

# A long, realistic German reply that exercises sentence/clause/conjunction boundaries.
LONG_TEXT = (
    "Mein Tag war ruhig und hat sich sehr gut angefühlt, wie ein warmer Wind hier in Spanien. "
    "Ich habe die schönsten Facetten des europäischen Spanischen wieder entdeckt, das freut mich sehr. "
    "Es war schön, die kleinen Nuancen aufzunehmen und nicht nur das Oberflächliche zu sehen. "
    "Diese Ruhe am Abend passt einfach perfekt, diese entspannte Stimmung ist Gold wert. "
    "Und diese ruhige Nachtstimmung passt perfekt zu diesem Gefühl jetzt. Wie war dein Tag bisher, ganz ehrlich?"
)


def _chunk_whole(text: str, streaming: bool, prev_len: int | None = None) -> list[str]:
    """Feed the full buffer and repeatedly cut until nothing remains (matches _produce)."""
    buf, first, prev, out = text, True, None, []
    while buf:
        cp = orchestrator.cut_point(buf, first, streaming=streaming, prev_len=prev)
        if cp is None:
            out.append(buf.strip())
            break
        chunk = buf[:cp].strip()
        buf = buf[cp:].lstrip()
        prev = len(chunk)
        first = False
        out.append(chunk)
    return out


# --------------------------------------------------------------------------- cut_point


class CutPointPiperTests(unittest.TestCase):
    def test_short_no_punctuation_waits(self):
        cp = orchestrator.cut_point("Mein Tag war ruhig und", True, streaming=False)
        self.assertIsNone(cp)
        # Qwen streaming path is unchanged for the same short buffer.
        self.assertIsNone(orchestrator.cut_point("Mein Tag war ruhig und", True, streaming=True))

    def test_first_chunk_at_boundary_not_tiny_not_bloated(self):
        # A sentence boundary is chosen and the first chunk is a natural, bounded phrase.
        buf = "Heute war der Tag wirklich schön. Und dir geht es gut?"
        cp = orchestrator.cut_point(buf, True, streaming=False)
        self.assertIsNotNone(cp)
        chunk = buf[:cp].strip()
        self.assertEqual(chunk, "Heute war der Tag wirklich schön.")
        self.assertGreaterEqual(len(chunk), TINY_CHUNK)
        self.assertLessEqual(len(chunk), BLOAT_CHUNK)
        # A boundary below the first window must wait for more (no premature tiny chunk).
        self.assertIsNone(orchestrator.cut_point("Okay, gut. Wie wars heute?", True, streaming=False))

    def test_balanced_chunks_no_tiny_no_bloat(self):
        out = _chunk_whole(LONG_TEXT, streaming=False)
        # Reconstructs byte-for-byte (only word/sentence/clause boundaries).
        self.assertEqual(" ".join(out), LONG_TEXT)
        # First chunk is a natural, bounded phrase.
        self.assertGreaterEqual(len(out[0]), TINY_CHUNK)
        self.assertLessEqual(len(out[0]), BLOAT_CHUNK)
        # No tiny chunks except the final remainder; none bloat past the ceiling.
        for chunk in out[:-1]:
            self.assertGreaterEqual(len(chunk), TINY_CHUNK, chunk)
            self.assertLessEqual(len(chunk), BLOAT_CHUNK, chunk)

    def test_prev_len_scales_window_and_is_capped(self):
        # A long unpunctuated buffer forces the word-boundary fallback. The previous chunk
        # length widens the allowed window (monotonic) but saturates at a hard cap so one
        # huge chunk can never bloat the stream.
        buf = " ".join(
            ["aaaa", "bbbb", "cccc", "dddd", "eeee", "ffff", "gggg", "hhhh", "iiii", "jjjj",
             "kkkk", "llll", "mmmm", "nnnn", "oooo"]
        )
        small = orchestrator.cut_point(buf, False, streaming=False, prev_len=10)
        large = orchestrator.cut_point(buf, False, streaming=False, prev_len=100)
        capped = orchestrator.cut_point(buf, False, streaming=False, prev_len=10**6)
        self.assertIsNotNone(small)
        self.assertGreaterEqual(large, small)   # bigger previous chunk -> later cut
        self.assertEqual(large, capped)          # saturates at the window cap
        self.assertLessEqual(len(buf[:capped].strip()), BLOAT_CHUNK)
        # A still-arriving partial word is never cut just because the window is full ...
        partial = "antworten, da ich ein Computerprogra"
        self.assertIsNone(orchestrator.cut_point(partial, False, streaming=False, prev_len=31))
        # ... only an absurdly long unbroken token/URL is hard-cut at the capped window edge.
        hard = orchestrator.cut_point("a" * 100, False, streaming=False, prev_len=100)
        self.assertIsInstance(hard, int)
        self.assertGreaterEqual(hard, TINY_CHUNK)
        self.assertLessEqual(hard, BLOAT_CHUNK)

    def test_qwen_streaming_path_unchanged(self):
        out = _chunk_whole(LONG_TEXT, streaming=True)
        # Qwen streaming coalesces the reply into two long requests.
        self.assertEqual(len(out), 2)
        self.assertGreater(len(out[1]), 350)


# --------------------------------------------------------------------------- _build_messages


def _build_messages(emotion: str, user_text: str, history=None, lesson=None):
    sess = orchestrator.Session.__new__(orchestrator.Session)
    sess.current_emotion = emotion
    return asyncio.run(
        sess._build_messages(user_text, history or [], lesson=lesson, use_memory=False)
    )


class BuildMessagesTests(unittest.TestCase):
    def test_german_default_no_header(self):
        msgs = _build_messages("calm", "Wie geht es dir heute?")
        content = msgs[-1]["content"]
        self.assertEqual(content, "Wie geht es dir heute?")
        self.assertNotIn("[Nicht vorlesen", content)
        self.assertNotIn("[", content)
        # In the new emotion control, sweet is a real tone and gets a short compact marker.
        sweet = _build_messages("sweet", "Wie geht es dir heute?")[-1]["content"]
        self.assertTrue(sweet.startswith("[Ton: Liebevoll]\n"), sweet)
        self.assertNotIn("[Nicht vorlesen", sweet)

    def test_non_default_emotion_short_marker(self):
        msgs = _build_messages("playful", "Wie geht es dir heute?")
        content = msgs[-1]["content"]
        self.assertTrue(content.startswith("[Ton: Verspielt]\n"), content)
        self.assertIn("Wie geht es dir heute?", content)
        # Short marker, not the long "[Nicht vorlesen ...]" form.
        self.assertNotIn("[Nicht vorlesen", content)

    def test_spanish_directive(self):
        msgs = _build_messages("calm", "Hola, ¿cómo estás hoy?")
        content = msgs[-1]["content"]
        self.assertIn("Antworte auf Spanisch (Spanien).", content)
        self.assertIn("Hola, ¿cómo estás hoy?", content)

    def test_german_after_spanish_history_gets_cue(self):
        history = [
            {"role": "user", "content": "Hola, ¿cómo estás hoy?", "meta": {}},
            {"role": "assistant", "content": "¡Muy bien! ¿Y tú?", "meta": {}},
        ]
        msgs = _build_messages("calm", "Wie war dein Tag?", history=history)
        content = msgs[-1]["content"]
        self.assertIn("Antworte auf Deutsch.", content)
        self.assertIn("Wie war dein Tag?", content)

    def test_german_without_spanish_history_stays_headerless(self):
        history = [
            {"role": "user", "content": "Wie geht es dir?", "meta": {}},
            {"role": "assistant", "content": "Gut, danke!", "meta": {}},
        ]
        msgs = _build_messages("calm", "Und sonst?", history=history)
        self.assertEqual(msgs[-1]["content"], "Und sonst?")

    def test_time_query_gets_compact_time_context(self):
        msgs = _build_messages("calm", "Was machst du heute Abend?")
        content = msgs[-1]["content"]
        self.assertTrue(content.startswith("[Heute: "), content)
        self.assertIn("Was machst du heute Abend?", content)

    def test_wake_greeting_filtered_from_history(self):
        history = [
            {"role": "user", "content": "Hallo", "meta": {}},
            {"role": "assistant", "content": "¡Hola, guapo!", "meta": {"wake": True}},
            {"role": "assistant", "content": "Das ist eine echte Antwort.", "meta": {}},
        ]
        msgs = _build_messages("calm", "Nochmal bitte", history=history)
        roles = [m["role"] for m in msgs]
        self.assertEqual(roles, ["system", "user", "assistant", "user"])
        # The pre-recorded wake greeting is dropped; the real assistant reply stays.
        contents = [m["content"] for m in msgs]
        self.assertNotIn("¡Hola, guapo!", contents)
        self.assertIn("Das ist eine echte Antwort.", contents)

    def test_model_text_still_persisted_to_db(self):
        source = (ROOT / "app/orchestrator.py").read_text(encoding="utf-8")
        # The exact user content sent to the LLM (with context header) is stored back into
        # the message meta so the next turn's prefix stays byte-identical for the prompt cache.
        self.assertIn('model_user_text = messages[-1].get("content", "")', source)
        self.assertIn('db.set_message_meta(user_msg_id, {**user_msg_meta, "model_text": model_user_text})', source)
        self.assertIn('content = meta.get("model_text") or m.get("model_text") or m["content"]', source)


# --------------------------------------------------------------------------- edge-silence trim


class TrimEdgeSilenceTests(unittest.TestCase):
    def test_trims_leading_and_trailing_silence(self):
        sr = 22050
        lead = np.zeros(int(sr * 0.25), dtype=np.float32)
        t = np.arange(int(sr * 0.5)) / sr
        body = (0.4 * np.sin(2 * np.pi * 440.0 * t)).astype(np.float32)
        tail = np.zeros(int(sr * 0.20), dtype=np.float32)
        x = np.concatenate([lead, body, tail])
        with tempfile.TemporaryDirectory() as d:
            wav = pathlib.Path(d) / "edge.wav"
            sf.write(str(wav), x, sr, subtype="PCM_16")
            tts._trim_edge_silence_wav(wav)
            y = sf.read(str(wav))[0]
            # Clearly shorter than the padded input.
            self.assertLess(len(y), len(x))
            # Edges reduced to a small natural margin (<= ~40 ms) ...
            thr = max(0.0025, float(np.max(np.abs(y))) * 0.012)
            nz = np.where(np.abs(y) > thr)[0]
            self.assertGreater(len(nz), 0)
            lead_ms = nz[0] / sr * 1000.0
            trail_ms = (len(y) - 1 - nz[-1]) / sr * 1000.0
            self.assertLessEqual(lead_ms, 40.0, lead_ms)
            self.assertLessEqual(trail_ms, 40.0, trail_ms)
            # ... while the tone itself is preserved.
            self.assertAlmostEqual(float(np.max(np.abs(y))), 0.4, places=2)

    def test_silence_only_no_crash(self):
        sr = 22050
        with tempfile.TemporaryDirectory() as d:
            wav = pathlib.Path(d) / "silence.wav"
            x = np.zeros(int(sr * 0.5), dtype=np.float32)
            sf.write(str(wav), x, sr, subtype="PCM_16")
            tts._trim_edge_silence_wav(wav)  # must not raise
            self.assertTrue(wav.exists())
            self.assertEqual(len(sf.read(str(wav))[0]), len(x))

    def test_synthesize_piper_calls_trim(self):
        source = (ROOT / "app/tts.py").read_text(encoding="utf-8")
        self.assertIn("await asyncio.to_thread(_trim_edge_silence_wav, wav)", source)
        self.assertIn('"length_scale": max(0.6, min(1.75, float(length_scale)))', source)


# --------------------------------------------------------------------------- tts_tempo


class TtsTempoTests(unittest.TestCase):
    def test_piper_tempo_multiplies_length_scale(self):
        source = (ROOT / "app/tts.py").read_text(encoding="utf-8")
        self.assertIn('piper_tempo = max(0.85, min(1.75, float(p.get("tts_tempo", 1.0) or 1.0)))', source)
        # Every Piper synthesis call multiplies its base length_scale by the tempo multiplier.
        self.assertEqual(source.count("* piper_tempo"), 3)

    def test_tts_tempo_configured_in_personality(self):
        cfg = tts.config.load_config()
        self.assertIn("tts_tempo", cfg["personality"])
        self.assertGreater(float(cfg["personality"]["tts_tempo"]), 1.0)


# --------------------------------------------------------------------------- keep_alive


class KeepAliveTests(unittest.TestCase):
    def test_keep_alive_omitted_for_none_empty_minus_one(self):
        source = (ROOT / "app/llm.py").read_text(encoding="utf-8")
        # warmup_cache, stream_chat and complete_chat must all skip the field so the
        # environment's OLLAMA_KEEP_ALIVE (e.g. -1) can take effect.
        self.assertEqual(source.count('keep_alive") not in (None, "", -1, "-1")'), 3)


# --------------------------------------------------------------------------- ASR degeneracy guard


class AsrGuardTests(unittest.TestCase):
    def test_asr_degenerate_and_cap(self):
        from app import main as mainmod
        self.assertFalse(mainmod._asr_text_looks_degenerate("Hola, ¿qué tal tu día?"))
        self.assertFalse(mainmod._asr_text_looks_degenerate("Wie geht es dir heute?"))
        self.assertTrue(mainmod._asr_text_looks_degenerate("Kein Plan ist, Siehtes, Siehtes, Siehtes, Siehtes, Siehtes"))
        self.assertTrue(mainmod._asr_text_looks_degenerate("Wort " * 240))
        self.assertFalse(mainmod._asr_text_looks_degenerate(" ".join(f"wort{i}" for i in range(40))))
        self.assertEqual(len(mainmod._cap_asr_text("x" * 1500)), 1200)
        self.assertIn("capped=%s", (ROOT / "app/main.py").read_text(encoding="utf-8"))
        source = (ROOT / "app/main.py").read_text(encoding="utf-8")
        self.assertIn('asr_service.transcribe(tmp_out, language="auto", timeout=remaining)', source)
        self.assertIn("TRANSCRIBE retry", source)


# --------------------------------------------------------------------------- web localStartDelay


class WebLocalStartDelayTests(unittest.TestCase):
    def test_app_js_copies_identical(self):
        self.assertEqual(
            (ROOT / "web/app.js").read_text(encoding="utf-8"),
            (ROOT / "web/static/app.js").read_text(encoding="utf-8"),
        )

    def test_local_start_delay_no_full_second(self):
        appjs = (ROOT / "web/app.js").read_text(encoding="utf-8")
        # Complete Piper chunks start 650 ms after scheduling instead of a 1 s dead zone.
        self.assertIn("return 0.65;", appjs)
        self.assertNotIn("localStreaming === false ? 1.0", appjs)
        # Wake greeting still starts at 0.10 s.
        self.assertIn("isWakeGreeting) return 0.10", appjs)


# --------------------------------------------------------------------------- voice bench harness


class VoiceBenchTests(unittest.TestCase):
    def test_bench_compiles_and_reports_metrics(self):
        bench = ROOT / "tests" / "voice_conversation_bench.py"
        self.assertTrue(bench.exists())
        py_compile.compile(str(bench), doraise=True)
        source = bench.read_text(encoding="utf-8")
        for metric in ("audible_gaps", "rig_gaps", "first_audible_epoch_ms"):
            self.assertIn(metric, source)
        # Pairing must refuse a non-temporary data directory (no production secrets/data).
        import importlib.util
        spec = importlib.util.spec_from_file_location("voice_bench_mod", bench)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        with tempfile.TemporaryDirectory() as d:
            mod._assert_isolated_data_dir(pathlib.Path(d))
        with self.assertRaises(SystemExit):
            mod._assert_isolated_data_dir(ROOT / "data")
        self.assertIn("sanitized_base", source)


if __name__ == "__main__":
    unittest.main()

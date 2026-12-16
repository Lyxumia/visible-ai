import tempfile
import unittest
from pathlib import Path

import numpy as np
import soundfile as sf

from app.rig import build_timeline, word_to_visemes
from app.tts import _concat_wavs, _estimate_words


class LipSyncTests(unittest.TestCase):
    def setUp(self):
        state = tempfile.TemporaryDirectory()
        self.addCleanup(state.cleanup)
        self.root = Path(state.name)
        self.wav = self.root / "source.wav"
        self.sr = 24000
        # A controlled 1 s speech interval bracketed by silence.
        t = np.arange(self.sr) / self.sr
        sf.write(self.wav, np.pad(0.25 * np.sin(2 * np.pi * 140 * t), (2400, 4800)), self.sr)

    def test_piper_markers_fit_measured_activity(self):
        words, duration, sr = _estimate_words(self.wav, "Das ist ein schneller Satz, und Mateo spricht weiter.")
        self.assertAlmostEqual(words[0]["t"], 0.1)
        self.assertAlmostEqual(words[-1]["end"], 1.1)
        for before, after in zip(words, words[1:]):
            self.assertLessEqual(before["end"], after["t"])
        timeline = build_timeline(str(self.wav), words, duration, sr)
        self.assertAlmostEqual(timeline["visemes"][-1]["t1"], 1.1)

    def test_spanish_does_not_use_german_rules(self):
        self.assertEqual(word_to_visemes("pingüino", "es"), ["M", "I", "N", "K", "U", "I", "N", "O"])
        self.assertEqual(word_to_visemes("¿Qué?", "es"), ["K", "E"])
        self.assertEqual(word_to_visemes("niño", "es"), ["N", "I", "N", "O"])
        self.assertEqual(word_to_visemes("chico", "es"), ["SCH", "I", "K", "O"])
        self.assertEqual(word_to_visemes("nein"), ["N", "A", "I", "N"])
        self.assertEqual(word_to_visemes("2026", "es"), word_to_visemes("dos mil veintiséis", "es"))
        self.assertEqual(word_to_visemes("10%", "es"), word_to_visemes("diez por ciento", "es"))

    def test_short_clip_stays_within_activity(self):
        x = np.zeros(self.sr)
        x[7200:10080] = 0.1
        sf.write(self.wav, x, self.sr)
        words, _, _ = _estimate_words(self.wav, "Ja!")
        self.assertEqual(words, [{"text": "Ja!", "t": 0.3, "end": 0.42}])

    def test_number_weighs_more_than_a_short_word_and_dash_is_not_a_word(self):
        words, _, _ = _estimate_words(self.wav, "Hoy — 2026.", "es")
        self.assertEqual([w["text"] for w in words], ["Hoy", "2026."])
        self.assertGreater(words[1]["end"] - words[1]["t"], words[0]["end"] - words[0]["t"])

    def test_mixed_spans_keep_language_and_word_bounds(self):
        parts = [
            {"wav": self.wav, "words": [{"text": "nein", "lang": "de", "t": 0.1, "end": 0.7}]},
            {"wav": self.wav, "words": [{"text": "qué", "lang": "es", "t": 0.1, "end": 0.7}]},
        ]
        out = self.root / "mixed.wav"
        words, duration, sr = _concat_wavs(parts, out)
        self.assertEqual(words[1], {"text": "qué", "lang": "es", "t": 1.47, "end": 2.07})
        timeline = build_timeline(str(out), words, duration, sr)
        # Co-articulation lets the mouth start shortly before the acoustic word marker (Piper lead),
        # so the Spanish /k/ begins just before the second word's marker (1.47 s).
        self.assertEqual(timeline.get("lead_ms"), 18)
        spanish = [s for s in timeline["visemes"] if s["t0"] >= 1.40]
        self.assertGreaterEqual(len(spanish), 2)
        self.assertEqual([s["v"] for s in spanish[:2]], ["K", "E"])
        self.assertLess(spanish[0]["t0"], words[1]["t"])

    def test_markers_do_not_overlap_or_extend_past_audio(self):
        marks = [{"text": "ja", "t": 0.1}, {"text": "a", "t": 0.12},
                 {"text": "nein", "t": 0.24}, {"text": "spät", "t": 0.3}]
        timeline = build_timeline(str(self.wav), marks, 0.25, self.sr)
        segments = timeline["visemes"]
        self.assertTrue(segments)
        self.assertTrue(all(0 <= s["t0"] < s["t1"] <= 0.25 for s in segments))
        self.assertTrue(all(a["t1"] <= b["t0"] for a, b in zip(segments, segments[1:])))


if __name__ == "__main__":
    unittest.main()

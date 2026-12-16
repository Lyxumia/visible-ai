import json
import unittest

import numpy as np

from app import wake

WORDS = ["Mateo", "Hey Mateo", "Hola Mateo"]


class WakeMatcherTests(unittest.TestCase):
    def test_whisper_spellings_of_mateo_trigger(self):
        cases = {
            "Hey, Matthew.": "Hey Mateo",
            "Matthew.": "Mateo",
            "Matteo.": "Mateo",
            "Hey, Mateo!": "Hey Mateo",
            "Hola Matiu!": "Hola Mateo",
            "Hola Matio.": "Hola Mateo",
            "Hola Mateo.": "Hola Mateo",
            "Heimatio.": "Mateo",
            "Hallo Matteo.": "Hey Mateo",
            "mateo": "Mateo",
        }
        for text, expected in cases.items():
            self.assertEqual(wake.match_spoken_wake(text, WORDS), expected, text)

    def test_similar_words_never_trigger(self):
        for text in [
            "Möchtest du einen Mathe-Tee trinken?",
            "Mathe war heute echt schwer in der Schule?",
            "Wie wird das Wetter morgen?",
            "Ich heiße Marco und wohne in Stuttgart.",
            "Mach mir bitte einen Timer auf fünf Minuten.",
            "Hallo, wie geht es dir heute?",
            "Heute ist wirklich schönes Wetter draußen.",
            "Erzähl mir mal einen lustigen Witz.",
            "Matheva",
            "Mathe",
            "Hallo?",
        ]:
            self.assertIsNone(wake.match_spoken_wake(text, WORDS), text)

    def test_custom_wake_word_still_supported(self):
        self.assertEqual(wake.match_spoken_wake("Computer, wie spät ist es?", ["Computer"]), "Computer")
        self.assertIsNone(wake.match_spoken_wake("Wie spät ist es?", ["Computer"]))

    def test_extract_command_after_wake_keeps_one_breath_question(self):
        self.assertEqual(wake.extract_command_after_wake("Mateo, wie geht es dir?", WORDS), "wie geht es dir")
        self.assertEqual(wake.extract_command_after_wake("Hey Mateo, was kochst du heute?", WORDS), "was kochst du heute")
        self.assertEqual(wake.extract_command_after_wake("Hola Mateo, ¿qué tal tu día?", WORDS), "qué tal tu día")
        self.assertEqual(wake.extract_command_after_wake("Mateo.", WORDS), "")
        self.assertEqual(wake.extract_command_after_wake("Mateo, bitte.", WORDS), "")
        self.assertEqual(wake.extract_command_after_wake("Guten Morgen, wie spät ist es?", WORDS), "")

    def test_name_must_be_near_start(self):
        long_prefix = "Ich habe gestern mit einem Freund über viele Dinge geredet und dann sagte er etwas über Mateo"
        self.assertIsNone(wake.match_spoken_wake(long_prefix, WORDS))


class WakeStreamTests(unittest.TestCase):
    def _tone(self, seconds: float, amp: float = 0.2) -> bytes:
        sr = 16000
        t = np.arange(int(sr * seconds)) / sr
        sig = (amp * np.sin(2 * np.pi * 180 * t) * (1 + 0.4 * np.sin(2 * np.pi * 4 * t)) * 32767).astype(np.int16)
        return sig.tobytes()

    def test_vad_segments_speech_and_emits_final_candidate(self):
        st = wake.WakeStream()
        stream = b"\x00" * 3200 + self._tone(0.9) + b"\x00" * int(16000 * 0.6) * 2
        cands = []
        for i in range(0, len(stream), 2720):
            c = st.feed(stream[i:i + 2720])
            if c:
                cands.append(c)
        self.assertTrue(any(c["final"] for c in cands), cands)
        fin = [c for c in cands if c["final"]][-1]
        self.assertGreater(fin["duration"], 0.8)
        self.assertLess(fin["duration"], 1.6)
        self.assertEqual(fin["audio"].dtype, np.float32)

    def test_silence_emits_no_candidate(self):
        st = wake.WakeStream()
        for _ in range(50):
            self.assertIsNone(st.feed(b"\x00" * 2720))

    def test_greeting_options_and_choice(self):
        opts = wake.greeting_options()
        self.assertGreaterEqual(len(opts), 8)
        text, emo = wake.choose_greeting("Mateo", None)
        self.assertTrue(text)
        self.assertIn(emo, {e for _, e in opts})
        short, emo2 = wake.choose_greeting("Mateo", __import__("time").time())
        self.assertIn(short, [t for t, _ in opts[:4]])


if __name__ == "__main__":
    unittest.main()

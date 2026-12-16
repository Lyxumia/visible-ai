"""Regression tests for monolingual MATEO responses, ASR language retries and Piper voice consistency."""
from __future__ import annotations

import asyncio
import contextlib
import copy
import json
import pathlib
import tempfile
import unittest

from app import config, db, groq_cloud, orchestrator, tts, wake


@contextlib.contextmanager
def isolated_env():
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="lang_consistency_"))
    saved = {k: getattr(config, k) for k in ("DATA_DIR", "CERT_DIR", "MEDIA_DIR", "TMP_DIR", "LOG_DIR", "CONFIG_PATH", "SECRETS_PATH", "DB_PATH")}
    try:
        config.DATA_DIR = tmp
        config.CERT_DIR = tmp / "certs"
        config.MEDIA_DIR = tmp / "media"
        config.TMP_DIR = tmp / "tmp"
        config.LOG_DIR = tmp / "logs"
        config.CONFIG_PATH = tmp / "config.json"
        config.SECRETS_PATH = tmp / "secrets.json"
        config.DB_PATH = tmp / "visible.db"
        for d in (config.CERT_DIR, config.MEDIA_DIR, config.TMP_DIR, config.LOG_DIR):
            d.mkdir(parents=True, exist_ok=True)
        db.init_db()
        yield tmp
    finally:
        for k, v in saved.items():
            setattr(config, k, v)


def _external(cfg):
    cfg["llm"].update({
        "provider": "ionos",
        "base_url": "https://openai.inference.de-txl.ionos.com/v1",
        "model": "meta-llama/Llama-3.3-70B-Instruct",
        "external_consent": True,
        "external_consent_endpoint": "https://openai.inference.de-txl.ionos.com/v1",
        "prompt_compact": True,
        "context_compact": True,
    })


class LanguageDetectionTests(unittest.TestCase):
    def test_spanish_detection_rejects_short_garbled_asr(self):
        for text in ("Já, kýp.", "Já, kýp.", "Okay.", "Genau.", "You and me.", "Wir waren im Tal wandern.", "Echo."):
            self.assertFalse(tts._is_spanish(text), text)
        for text in ("Hola", "Vale.", "Gracias.", "Sí.", "¿Qué planes tienes para esta noche?",
                     "Buenas noches, cariño.", "Cuéntame algo bonito de tu día.",
                     "¿Me recomiendas algo para cenar?", "Me gustaría practicar español contigo."):
            self.assertTrue(tts._is_spanish(text), text)

    def test_conversation_language_switches_only_on_clear_change_or_explicit_request(self):
        sess = orchestrator.Session.__new__(orchestrator.Session)
        with isolated_env():
            self.assertEqual(orchestrator._resolve_turn_language(sess, "Wie geht es dir?"), "de")
            # Short/garbled ASR fragments must not flip a German conversation to Spanish.
            self.assertEqual(orchestrator._resolve_turn_language(sess, "Já, kýp."), "de")
            self.assertEqual(orchestrator._resolve_turn_language(sess, "Hola, ¿qué tal tu día?"), "es")
            self.assertEqual(orchestrator._resolve_turn_language(sess, "Cuéntame algo bonito de tu día."), "es")
            self.assertEqual(orchestrator._resolve_turn_language(sess, "Okay."), "es")
            self.assertEqual(orchestrator._resolve_turn_language(sess, "Perfekt, du fehlst mir halt."), "de")
            # Translation/word questions stay in the conversation language; only explicit switches flip it.
            self.assertEqual(orchestrator._resolve_turn_language(sess, "Was heißt das auf Deutsch?"), "de")
            self.assertEqual(orchestrator._resolve_turn_language(sess, "Was heißt das auf Spanisch?"), "de")
            self.assertEqual(orchestrator._resolve_turn_language(sess, "Kannst du mir ein paar Wörter auf Spanisch beibringen?"), "de")
            self.assertEqual(orchestrator._resolve_turn_language(sess, "Bitte sprich jetzt Spanisch."), "es")
            self.assertEqual(orchestrator._resolve_turn_language(sess, "Antworte wieder auf Deutsch."), "de")
            # A deliberate Spanish lesson stays bilingual (German explanation + Spanish example).
            lesson = {"mode": "practice", "item": {"id": 1, "spanish": "Buenas noches", "german": "Gute Nacht"}}
            self.assertEqual(orchestrator._resolve_turn_language(sess, "Lass uns eine kurze Spanisch-Übung machen.", lesson=lesson), "de")


class PromptAndGreetingTests(unittest.TestCase):
    def test_rich_prompt_forbids_unrequested_spanish_and_legacy_config_migrates(self):
        with isolated_env():
            cfg = config.load_config()
            self.assertNotIn("gelegentlich einem spanischen Wort", cfg["personality"]["system_prompt"])
            self.assertIn("keine spanischen Wörter", cfg["personality"]["style_rules"])
            self.assertEqual(cfg["personality"]["voice_es"], "piper:es_ES-sharvard-medium")
            self.assertNotIn("¡Hola", cfg["personality"]["greeting"])
            self.assertIn("Hallo", cfg["personality"]["greeting"])
            _external(cfg)
            config.save_config(cfg)
            prompt = orchestrator.build_static_system_prompt(config.load_config(), use_memory=False)
            self.assertIn("kein spanisches Wort", prompt)
            self.assertIn("keine spanische Begrüßung", prompt)
            self.assertIn("ausschließlich europäisches Spanisch", prompt)
            self.assertNotIn("gelegentlich einem spanischen Wort", prompt)
            self.assertNotIn("„guapo“", prompt)
            self.assertNotIn("„cariño“", prompt)
            # Compact local prompt remains within its CPU prompt budget.
            with isolated_env():
                local_prompt = orchestrator.build_static_system_prompt(config.load_config(), use_memory=False)
                self.assertLess(len(local_prompt), 1700)
                self.assertIn("keine spanischen Wörter", local_prompt)

    def test_legacy_config_values_are_migrated_without_touching_custom_fields(self):
        with isolated_env():
            cfg = copy.deepcopy(config.DEFAULT_CONFIG)
            cfg["personality"]["system_prompt"] = (
                "Du bist Mateo. " + "Du sprichst Deutsch mit einem Lächeln in der Stimme und gelegentlich einem spanischen Wort "
                "oder einem lockeren «¡Vamos!», «cariño» oder «guapo»." + " Eigene Zeile bleibt."
            )
            cfg["personality"]["style_rules"] = config._LEGACY_STYLE_RULE_5 + "Eigene Regel bleibt."
            cfg["personality"]["greeting"] = config._LEGACY_GREETING
            cfg["personality"]["voice_es"] = config._LEGACY_VOICE_ES
            cfg["personality"]["custom_field"] = "bleibt"
            config.CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")
            migrated = config.load_config()
            self.assertNotIn("gelegentlich einem spanischen Wort", migrated["personality"]["system_prompt"])
            self.assertIn("Eigene Zeile bleibt.", migrated["personality"]["system_prompt"])
            self.assertNotIn("„guapo“", migrated["personality"]["style_rules"])
            self.assertIn("Eigene Regel bleibt.", migrated["personality"]["style_rules"])
            self.assertEqual(migrated["personality"]["greeting"], config.DEFAULT_CONFIG["personality"]["greeting"])
            self.assertEqual(migrated["personality"]["voice_es"], "piper:es_ES-sharvard-medium")
            self.assertEqual(migrated["personality"]["custom_field"], "bleibt")

    def test_wake_greetings_are_monolingual(self):
        de_options = wake.greeting_options()
        self.assertGreaterEqual(len(de_options), 8)
        for text, _ in de_options:
            for bad in ("¡", "¿", "Hola", "Buenos", "Buenas", "guapo", "cariño"):
                self.assertNotIn(bad, text)
        es_options = wake.greeting_options(language="es")
        self.assertGreaterEqual(len(es_options), 8)
        for text, _ in es_options:
            for bad in ("Hallo", "Guten", "Schön", "Ich ", "Wie geht"):
                self.assertNotIn(bad, text)
        self.assertIn(wake.choose_greeting(language="es")[0], [t for t, _ in es_options])
        self.assertIn(wake.choose_greeting()[0], [t for t, _ in de_options])

    def test_prompt_context_has_strict_target_language_and_skips_wake_greeting(self):
        with isolated_env():
            cfg = config.load_config()
            _external(cfg)
            config.save_config(cfg)
            sess = orchestrator.Session.__new__(orchestrator.Session)
            sess.current_emotion = "sassy"
            history = [
                {"role": "assistant", "content": "¡Hola! Der Abend gehört uns.", "meta": {"wake": True}},
                {"role": "user", "content": "Wie geht es dir?", "meta": {}},
                {"role": "assistant", "content": "Mir geht's super!", "meta": {}},
            ]
            msgs = asyncio.run(sess._build_messages("Was heißt das auf Deutsch?", history, lesson=None, use_memory=False))
            content = msgs[-1]["content"]
            self.assertIn("Antworte auf Deutsch.", content)
            self.assertIn("ausschließlich auf Deutsch", content)
            self.assertNotIn("¡Hola! Der Abend gehört uns.", content)
            msgs_es = asyncio.run(sess._build_messages("Hola, ¿qué tal tu día?", history, lesson=None, use_memory=False))
            content_es = msgs_es[-1]["content"]
            self.assertIn("Antworte auf Spanisch (Spanien).", content_es)
            self.assertIn("ausschließlich auf europäischem Spanisch", content_es)

    def test_tts_prefers_configured_sharvard_voice_and_matches_spanish_rate(self):
        with isolated_env():
            self.assertEqual(tts._piper_model("es").name, "es_ES-sharvard-medium.onnx")
            src = pathlib.Path(tts.__file__).read_text(encoding="utf-8")
            self.assertIn("voice_es", src)
            self.assertIn("VISIBLE_PIPER_ES_MODEL", src)
            self.assertIn("0.90 + (0.5 - eff_rate) * 0.8", src)
            self.assertIn("gap_s=lang_gap", src)
            self.assertIn("lang_gap = 0.12 if len({p.get(\"lang\") for p in parts}) > 1 else 0.07", src)
            self.assertIn("force_language", src)


if __name__ == "__main__":
    unittest.main()

"""Regression tests for conversation quality, prompt modes, history, memory and external LLM guard."""
from __future__ import annotations

import asyncio
import contextlib
import copy
import json
import pathlib
import tempfile
import threading
import unittest
from unittest import mock
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from app import config, db, orchestrator
from app.llm import LLMError, llm_client

ROOT = pathlib.Path(__file__).resolve().parents[1]


@contextlib.contextmanager
def _patched_config(updater):
    original = copy.deepcopy(config.load_config())
    try:
        cfg = copy.deepcopy(original)
        updater(cfg)
        config.save_config(cfg)
        yield config.load_config()
    finally:
        config.save_config(original)


def _build_messages(emotion: str, user_text: str, history=None, use_memory=True):
    sess = orchestrator.Session.__new__(orchestrator.Session)
    sess.current_emotion = emotion
    return asyncio.run(sess._build_messages(user_text, history or [], lesson=None, use_memory=use_memory))


def _external_llm(cfg: dict) -> None:
    cfg["llm"].update({
        "provider": "ionos",
        "base_url": "https://openai.inference.de-txl.ionos.com/v1",
        "model": "meta-llama/Llama-3.3-70B-Instruct",
        "external_consent": False,
        "prompt_compact": True,
        "context_compact": True,
    })


class PromptQualityTests(unittest.TestCase):
    def test_compact_prompt_quality_and_budget(self):
        cfg = config.load_config()
        prompt = orchestrator.build_static_system_prompt(cfg, use_memory=False)
        self.assertLess(len(prompt), 1700)
        for needle in ("intelligent, charmant, humorvoll", "Sage niemals, du seist ein Computerprogramm",
                       "keine Begrüßung am Anfang", "ausschließlich auf Deutsch", "freundlich nach",
                       "wiederhole dich nicht"):
            self.assertIn(needle, prompt)
        self.assertNotIn("digitaler Companion", prompt)

    def test_external_provider_uses_rich_persona_and_full_context(self):
        with _patched_config(_external_llm):
            msgs = _build_messages("playful", "Was machst du heute Abend und morgen?")
            system = msgs[0]["content"]
            self.assertIn("Gesprächsqualität (verbindlich)", system)
            self.assertIn("Mateo – intelligent, charmant, humorvoll", system)
            self.assertIn("du bist eine KI, spielst aber glaubwürdig", system)
            self.assertIn("antworte ehrlich und kurz", system)
            content = msgs[-1]["content"]
            self.assertIn("[Kontext, nicht vorlesen:", content)
            self.assertIn("Uhr", content)
            self.assertIn("Stimmung:", content)
            self.assertIn("Was machst du heute Abend und morgen?", content)

    def test_english_or_garbled_input_gets_german_cue(self):
        with _patched_config(lambda cfg: cfg["llm"].update({"provider": "ollama", "base_url": "http://127.0.0.1:11434/v1", "prompt_compact": True, "context_compact": True})):
            content = _build_messages("calm", "to hold it for.")[-1]["content"]
            self.assertIn("Antworte auf Deutsch.", content)
            self.assertIn("to hold it for.", content)
            # A previous English assistant reply also triggers the German cue on a German follow-up.
            hist = [
                {"role": "user", "content": "to hold it for.", "meta": {}},
                {"role": "assistant", "content": "I understand you want to hold something important.", "meta": {}},
            ]
            content2 = _build_messages("calm", "Was meinst du?", history=hist)[-1]["content"]
            self.assertIn("Antworte auf Deutsch.", content2)

    def test_rich_mode_spanish_and_german_language_directives(self):
        with _patched_config(_external_llm):
            es = _build_messages("calm", "Hola, ¿qué tal tu día?")[-1]["content"]
            self.assertIn("Antworte auf Spanisch (Spanien).", es)
            history = [
                {"role": "user", "content": "Hola, ¿qué tal tu día?", "meta": {}},
                {"role": "assistant", "content": "¡Muy bien! ¿Y tú?", "meta": {}},
            ]
            de = _build_messages("calm", "Wie geht es dir heute?", history=history)[-1]["content"]
            self.assertIn("Antworte auf Deutsch.", de)

    def test_time_context_only_for_time_queries_in_compact_mode(self):
        with _patched_config(lambda cfg: cfg["llm"].update({"provider": "ollama", "base_url": "http://127.0.0.1:11434/v1", "prompt_compact": True, "context_compact": True})):
            plain = _build_messages("calm", "Wie geht es dir heute?")[-1]["content"]
            self.assertEqual(plain, "Wie geht es dir heute?")
            timed = _build_messages("calm", "Was machst du heute Abend?")[-1]["content"]
            self.assertTrue(timed.startswith("[Heute: "), timed)


class LanguageAndEmotionTests(unittest.TestCase):
    def test_language_detection_ignores_german_english_false_positives(self):
        from app import tts
        for text in ("Wir waren im Tal wandern.", "You and me.", "Das ist genial.", "Echo."):
            self.assertFalse(tts._is_spanish(text), text)
        for text in ("Hola", "Vale.", "Gracias.", "Sí.", "¿Qué planes tienes para esta noche?", "Buenas noches, cariño."):
            self.assertTrue(tts._is_spanish(text), text)

    def test_stress_turn_changes_emotion_to_concerned(self):
        from app import emotions
        emo, _ = emotions.choose_emotion("Ich hatte heute ziemlich viel Stress, ehrlich gesagt.", "calm")
        self.assertEqual(emo, "concerned")


class CleanInputTests(unittest.TestCase):
    def test_clean_for_llm_collapses_repetition_loops_only(self):
        cleaned = orchestrator.clean_for_llm("Ha ha ha ha ha ha ha ha, was ist los?")
        self.assertEqual(cleaned, "Ha Ha Ha, was ist los?")
        self.assertEqual(orchestrator.clean_for_llm("Das ist sehr sehr gut."), "Das ist sehr sehr gut.")
        self.assertLessEqual(len(orchestrator.clean_for_llm("x" * 5000)), 2400)


class HistoryWindowTests(unittest.TestCase):
    def test_overflow_keeps_recent_coherent_suffix_instead_of_amnesia(self):
        msgs = []
        for i in range(40):
            msgs.append({"id": i * 2 + 1, "role": "user", "content": f"Frage {i} " + "x" * 40, "meta": {}})
            msgs.append({"id": i * 2 + 2, "role": "assistant", "content": f"Antwort {i} " + "y" * 40, "meta": {}})
        kept = orchestrator.trim_history_window(msgs, 32, 1400)
        self.assertTrue(kept)
        self.assertEqual(kept[0]["role"], "user")
        self.assertEqual(kept[-1], msgs[-1])
        self.assertLessEqual(len(kept), 32)
        chars = sum(len(str((m.get("meta") or {}).get("model_text") or m.get("content") or "")) for m in kept)
        self.assertLessEqual(chars, 1400)
        # Rollover keeps headroom so the next turns can append without a new prefix-cache epoch every turn.
        self.assertLessEqual(chars, 700)
        # Even an oversized newest exchange still keeps both newest messages rather than an empty window.
        huge = [
            {"id": 1, "role": "user", "content": "alt", "meta": {}},
            {"id": 2, "role": "assistant", "content": "alt", "meta": {}},
            {"id": 3, "role": "user", "content": "Frage " + "x" * 2000, "meta": {}},
            {"id": 4, "role": "assistant", "content": "Antwort " + "y" * 2000, "meta": {}},
        ]
        kept2 = orchestrator.trim_history_window(huge, 32, 1400)
        self.assertEqual(kept2[0]["role"], "user")
        self.assertEqual(kept2[-1]["role"], "assistant")

    def test_external_mode_uses_larger_history_budget(self):
        local = config.load_config()
        with _patched_config(_external_llm):
            ext = config.load_config()
            local_lim = orchestrator.history_window_limits(local, rich=False)
            ext_lim = orchestrator.history_window_limits(ext)
            self.assertGreater(ext_lim[1], local_lim[1])
            self.assertGreaterEqual(ext_lim[0], 24)


class MemoryPromptTests(unittest.TestCase):
    def setUp(self):
        db.init_db()
        db.clear_memories()
        db.set_active_profile("marco")

    def tearDown(self):
        db.clear_memories()
        db.set_active_profile("marco")

    def test_memories_injected_independent_of_provider_and_profile_isolated(self):
        db.add_memory("Der Nutzer wohnt in Esslingen.", "person", 5, True, "test")
        db.set_active_profile("niels")
        db.add_memory("Der Nutzer wohnt in Hamburg.", "person", 5, True, "test")
        db.set_active_profile("marco")
        local_prompt = orchestrator.build_static_system_prompt(config.load_config(), use_memory=True)
        self.assertIn("Esslingen", local_prompt)
        self.assertNotIn("Hamburg", local_prompt)
        with _patched_config(_external_llm):
            msgs = _build_messages("calm", "Wo wohne ich?", use_memory=True)
            self.assertIn("Esslingen", msgs[0]["content"])
            self.assertNotIn("Hamburg", msgs[0]["content"])

    def test_relevant_memories_prefix_match_german_inflection(self):
        db.add_memory("Der Nutzer wohnt in Esslingen.", "person", 3, False, "test")
        for i in range(6):
            db.add_memory(f"Andere Notiz Nummer {i} über ein Hobby.", "notiz", 2 + (i % 2), False, "test")
        top = db.relevant_memories("Wo wohne ich?", limit=1)
        self.assertTrue(top)
        self.assertIn("Esslingen", top[0]["content"])

    def test_explicit_fact_extraction_handles_common_phrases(self):
        from app import memory
        facts = memory.extract_explicit_facts("Ich wohne jetzt in Esslingen.")
        self.assertTrue(any("Esslingen" in f["content"] for f in facts), facts)
        facts2 = memory.extract_explicit_facts("Merke dir: Ich trinke keinen Kaffee.")
        self.assertTrue(any("Kaffee" in f["content"] for f in facts2), facts2)

    def test_memory_extraction_prompt_uses_active_persona_not_lukas(self):
        source = (ROOT / "app/memory.py").read_text(encoding="utf-8")
        self.assertIn("config.active_persona(full_cfg)", source)
        self.assertIn("{speaker}: {assistant_text", source)
        self.assertNotIn("Lukas:", source)


class ExternalProviderGuardTests(unittest.IsolatedAsyncioTestCase):
    async def test_external_requests_blocked_without_consent_and_no_network(self):
        def upd(cfg):
            cfg["llm"].update({
                "provider": "ionos",
                "base_url": "https://external.invalid/v1",
                "model": "test-model",
                "api_key": "test-key",
                "external_consent": False,
            })
        with _patched_config(upd), mock.patch("app.llm.httpx.AsyncClient", side_effect=AssertionError("network call attempted")):
            with self.assertRaises(LLMError):
                await llm_client.complete_chat([{"role": "user", "content": "Hallo"}])
            with self.assertRaises(LLMError):
                async for _ in llm_client.stream_chat([{"role": "user", "content": "Hallo"}]):
                    pass
            with self.assertRaises(LLMError):
                await llm_client.list_models()
            h = await llm_client.health()
            self.assertFalse(h["ok"])
            self.assertTrue(h.get("consent_required"))

    async def test_external_consent_fails_closed_when_endpoint_binding_missing(self):
        cfg = config.load_config()
        cfg["llm"].update({"provider": "ionos", "base_url": "https://endpoint-a.example/v1", "model": "m",
                           "external_consent": True, "external_consent_endpoint": ""})
        self.assertFalse(llm_client._external_allowed(cfg))
        # Bound consent for host A must not authorize a different host (also blocks vision overrides on host B).
        cfg["llm"]["external_consent_endpoint"] = "https://endpoint-a.example/v1"
        self.assertTrue(llm_client._external_allowed(cfg))
        merged_vision = {**cfg["llm"], "base_url": "https://vision-b.example/v1"}
        self.assertFalse(llm_client._external_allowed(merged_vision))

    async def test_external_consent_is_bound_to_endpoint(self):
        def upd(cfg):
            cfg["llm"].update({
                "provider": "ionos",
                "base_url": "https://endpoint-a.example/v1",
                "model": "test-model",
                "external_consent": True,
                "external_consent_endpoint": "https://endpoint-a.example/v1",
            })
        with _patched_config(upd):
            self.assertTrue(llm_client._external_allowed(config.load_config()))
            cfg = config.load_config()
            cfg["llm"]["base_url"] = "https://endpoint-b.example/v1"
            cfg["llm"]["external_consent_endpoint"] = "https://endpoint-a.example/v1"
            self.assertFalse(llm_client._external_allowed(cfg))

    async def test_local_detection_uses_exact_hostname_not_substring(self):
        self.assertTrue(llm_client._is_local("http://127.0.0.1:11434/v1"))
        self.assertTrue(llm_client._is_local("https://localhost:1234/v1"))
        self.assertFalse(llm_client._is_local("http://127.0.0.1.evil.example/v1"))
        self.assertFalse(llm_client._is_local("https://openai.inference.de-txl.ionos.com/v1"))

    async def test_local_openai_compatible_stream_complete_and_models(self):
        state = {"requests": [], "auth": []}

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                return
            def _json(self, obj):
                raw = json.dumps(obj).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
            def do_GET(self):
                if self.path.endswith("/models"):
                    self._json({"data": [{"id": "test-model"}]})
                else:
                    self.send_response(404); self.end_headers()
            def do_POST(self):
                n = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
                state["requests"].append(body)
                state["auth"].append(self.headers.get("Authorization"))
                if body.get("stream"):
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream")
                    self.end_headers()
                    for chunk in ("Hallo", "!"):
                        self.wfile.write(("data: " + json.dumps({"choices": [{"delta": {"content": chunk}}]}) + "\n\n").encode("utf-8"))
                    self.wfile.write(b"data: [DONE]\n\n")
                    self.wfile.flush()
                else:
                    self._json({"choices": [{"message": {"content": "Bereit."}}]})

        srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        th = threading.Thread(target=srv.serve_forever, daemon=True)
        th.start()
        port = srv.server_address[1]
        try:
            def upd(cfg):
                cfg["llm"].update({
                    "provider": "ionos",
                    "base_url": f"http://127.0.0.1:{port}/v1",
                    "model": "test-model",
                    "api_key": "test-secret",
                    "external_consent": False,
                })
            with _patched_config(upd):
                self.assertEqual(await llm_client.complete_chat([{"role": "user", "content": "Hallo"}]), "Bereit.")
                chunks = []
                async for c in llm_client.stream_chat([{"role": "user", "content": "Hallo"}]):
                    chunks.append(c)
                self.assertEqual("".join(chunks), "Hallo!")
                self.assertIn("test-model", await llm_client.list_models())
                h = await llm_client.health()
                self.assertTrue(h["ok"])
                self.assertTrue(h["is_local"])
                self.assertEqual(state["auth"][0], "Bearer test-secret")
        finally:
            srv.shutdown(); srv.server_close()
            llm_client.invalidate_health_cache()


class AdminConfigSanitizeTests(unittest.TestCase):
    def test_ionos_provider_and_consent_survive_config_sanitizing(self):
        from app import main as mainmod
        current = config.load_config()
        inc = mainmod._sanitize_incoming_config({
            "llm": {"provider": "ionos", "base_url": "https://openai.inference.de-txl.ionos.com/v1",
                    "model": "meta-llama/Llama-3.3-70B-Instruct", "api_key": "jwt-secret", "external_consent": True}
        }, current)
        self.assertEqual(inc["llm"]["provider"], "ionos")
        self.assertEqual(inc["llm"]["api_key"], "jwt-secret")
        self.assertTrue(inc["llm"]["external_consent"])
        self.assertEqual(inc["llm"]["external_consent_endpoint"], "https://openai.inference.de-txl.ionos.com/v1")
        off = mainmod._sanitize_incoming_config({"llm": {"external_consent": False}}, current)
        self.assertEqual(off["llm"]["external_consent_endpoint"], "")
        # Changing the base URL while consent is active must revoke consent (no silent carry-over to a new host).
        cur = copy.deepcopy(current)
        cur["llm"].update({"provider": "ionos", "base_url": "https://endpoint-a.example/v1",
                           "external_consent": True, "external_consent_endpoint": "https://endpoint-a.example/v1"})
        moved = mainmod._sanitize_incoming_config({"llm": {"provider": "ionos", "base_url": "https://endpoint-b.example/v1",
                                                             "external_consent": True}}, cur)
        self.assertFalse(moved["llm"]["external_consent"])
        self.assertEqual(moved["llm"]["external_consent_endpoint"], "")
        unknown = mainmod._sanitize_incoming_config({"llm": {"provider": "evil"}}, current)
        self.assertEqual(unknown["llm"]["provider"], "openai_compatible")


class AdminUiTests(unittest.TestCase):
    def test_ionos_provider_and_consent_ui_copies_are_in_sync(self):
        for rel in ("web/admin.html", "web/static/admin.html"):
            html = (ROOT / rel).read_text(encoding="utf-8")
            self.assertIn('value="ionos"', html)
            self.assertIn("openai.inference.de-txl.ionos.com/v1", html)
            self.assertIn("Ohne diese Freigabe werden keine Gesprächsinhalte", html)
        self.assertEqual((ROOT / "web/admin.html").read_text(encoding="utf-8"), (ROOT / "web/static/admin.html").read_text(encoding="utf-8"))
        self.assertEqual((ROOT / "web/admin.js").read_text(encoding="utf-8"), (ROOT / "web/static/admin.js").read_text(encoding="utf-8"))
        js = (ROOT / "web/admin.js").read_text(encoding="utf-8")
        self.assertIn("IONOS AI Model Hub", js)
        self.assertIn("applyLlmProviderPreset", js)


class DialogBenchSourceTests(unittest.TestCase):
    def test_dialog_bench_compiles_and_covers_multi_turn_de_es_without_external_defaults(self):
        import py_compile
        bench = ROOT / "tests/dialog_quality_bench.py"
        self.assertTrue(bench.exists())
        py_compile.compile(str(bench), doraise=True)
        src = bench.read_text(encoding="utf-8")
        self.assertIn('"de_alltag"', src)
        self.assertIn('"es_alltag"', src)
        self.assertIn('"memory_kontext"', src)
        self.assertIn('default="http://127.0.0.1:11434/v1"', src)
        self.assertIn("isolated temporary VISIBLE_DATA", src)


if __name__ == "__main__":
    unittest.main()

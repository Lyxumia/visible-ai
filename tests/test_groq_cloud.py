"""Tests for MATEO SMART / GroqCloud integration, consent, secret handling, fallback and usage display."""
from __future__ import annotations

import asyncio
import contextlib
import copy
import io
import json
import os
import pathlib
import tempfile
import threading
import unittest
import wave
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

from app import config, groq_cloud
from app.groq_cloud import GroqError, GroqCloud, GROQ_BASE_URL, PREFERRED_MODEL
from app.llm import LLMClient, LLMError

ROOT = pathlib.Path(__file__).resolve().parents[1]


@contextlib.contextmanager
def isolated_env():
    """Fresh isolated VISIBLE_DATA for one test (no production data/secrets touched)."""
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="groq_test_"))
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
        # deterministic base config incl. defaults, plus local Ollama URL for fallback tests
        cfg = copy.deepcopy(config.DEFAULT_CONFIG)
        cfg["llm"].update({"provider": "ollama", "base_url": "http://127.0.0.1:11434/v1", "model": "qwen-local", "api_key": "", "external_consent": False})
        config.save_config(cfg)
        yield tmp
    finally:
        for k, v in saved.items():
            setattr(config, k, v)


def _cfg_smart(tmp: pathlib.Path, *, consent: bool, endpoint: str | None = None, key: str | None = "gsk_test_1234567890abcdef"):
    cfg = config.load_config()
    cfg["smart"].update({
        "mode": "smart",
        "external_consent": consent,
        "external_consent_endpoint": endpoint if endpoint is not None else GROQ_BASE_URL,
    })
    config.save_config(cfg)
    if key:
        groq_cloud.groq_cloud.set_api_key(key)
    if not consent:
        groq_cloud.groq_cloud.clear_cooldown()
    return config.load_config()


def _tiny_wav_bytes() -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
        w.writeframes(b"\x00\x00" * 1600)
    return buf.getvalue()


class _MockGroq:
    """Tiny local HTTP server used only in tests (no external network)."""

    def __init__(self):
        self.requests = []
        self.chat_status = 200
        self.chat_headers = {
            "x-ratelimit-limit-requests": "1000",
            "x-ratelimit-remaining-requests": "999",
            "x-ratelimit-reset-requests": "1m0s",
            "x-ratelimit-limit-tokens": "8000",
            "x-ratelimit-remaining-tokens": "7900",
            "x-ratelimit-reset-tokens": "7.66s",
        }
        self.chat_sse = [
            {"choices": [{"delta": {"reasoning": "intern"}}]},
            {"choices": [{"delta": {"content": "Hallo"}}]},
            {"choices": [{"delta": {"content": " Welt"}}]},
            {"usage": {"prompt_tokens": 12, "completion_tokens": 2, "total_tokens": 14}, "choices": []},
        ]
        self.chat_json = {"choices": [{"message": {"content": "Bereit."}}], "usage": {"prompt_tokens": 10, "completion_tokens": 2, "total_tokens": 12}}
        self.models = [{"id": PREFERRED_MODEL}, {"id": "openai/gpt-oss-20b"}, {"id": "whisper-large-v3-turbo"}, {"id": "llama-3.3-70b-versatile"}]
        self.asr_status = 200
        self.asr_json = {"text": "Hola, ¿qué tal tu día?", "language": "spanish", "duration": 1.0}
        self.asr_jsons = None
        self.asr_headers = {
            "x-ratelimit-limit-requests": "2000",
            "x-ratelimit-remaining-requests": "1999",
            "x-ratelimit-remaining-audio-seconds": "7198",
            "x-ratelimit-limit-audio-seconds": "7200",
        }
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                return

            def _send_json(self, status, obj, headers=None):
                raw = json.dumps(obj).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                for k, v in (headers or {}).items():
                    self.send_header(k, v)
                self.end_headers()
                self.wfile.write(raw)

            def do_GET(self):
                outer.requests.append(("GET", self.path, dict(self.headers)))
                if self.path.endswith("/models"):
                    self._send_json(200, {"data": outer.models}, {"x-ratelimit-remaining-requests": "998"})
                else:
                    self._send_json(404, {"error": {"message": "not found"}})

            def do_POST(self):
                n = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(n)
                outer.requests.append(("POST", self.path, dict(self.headers), raw))
                if self.path.endswith("/chat/completions"):
                    if outer.chat_status >= 400:
                        body = {"error": {"message": "Rate limit reached for model on requests per day (RPD)"}}
                        self._send_json(outer.chat_status, body, {**outer.chat_headers, "retry-after": "2"})
                        return
                    try:
                        body = json.loads(raw.decode("utf-8"))
                    except Exception:
                        body = {}
                    if body.get("stream"):
                        self.send_response(200)
                        self.send_header("Content-Type", "text/event-stream")
                        for k, v in outer.chat_headers.items():
                            self.send_header(k, v)
                        self.end_headers()
                        for obj in outer.chat_sse:
                            self.wfile.write(("data: " + json.dumps(obj) + "\n\n").encode("utf-8"))
                        self.wfile.write(b"data: [DONE]\n\n")
                        self.wfile.flush()
                    else:
                        self._send_json(200, outer.chat_json, outer.chat_headers)
                elif self.path.endswith("/audio/transcriptions"):
                    if outer.asr_status >= 400:
                        self._send_json(outer.asr_status, {"error": {"message": "audio rate limit"}}, {"retry-after": "3"})
                    else:
                        if isinstance(outer.asr_jsons, list) and outer.asr_jsons:
                            obj = outer.asr_jsons.pop(0) if len(outer.asr_jsons) > 1 else outer.asr_jsons[0]
                        else:
                            obj = outer.asr_json
                        self._send_json(200, obj, outer.asr_headers)
                else:
                    self._send_json(404, {"error": {"message": "not found"}})

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.srv.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.srv.server_address[1]}/v1"

    def close(self):
        self.srv.shutdown(); self.srv.server_close()


class _MockLocalOllama:
    def __init__(self):
        self.requests = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                return

            def do_POST(self):
                n = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(n)
                outer.requests.append((self.path, dict(self.headers), raw))
                if self.path.endswith("/api/chat"):
                    self.send_response(200)
                    self.send_header("Content-Type", "application/x-ndjson")
                    self.end_headers()
                    for obj in ({"message": {"content": "Lokal"}}, {"message": {"content": "!"}}, {"done": True}):
                        self.wfile.write((json.dumps(obj) + "\n").encode("utf-8"))
                    self.wfile.flush()
                else:
                    self.send_response(404); self.end_headers()

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.srv.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.srv.server_address[1]}"

    def close(self):
        self.srv.shutdown(); self.srv.server_close()


class GroqSecretAndConfigTests(unittest.TestCase):
    def test_key_only_in_secrets_masked_and_never_in_config_or_status(self):
        with isolated_env() as tmp:
            key = "gsk_very_secret_test_key_1234567890"
            groq_cloud.groq_cloud.set_api_key(key)
            sec = config.load_secrets()
            self.assertEqual(sec.get("groq_api_key"), key)
            cfg_raw = config.CONFIG_PATH.read_text(encoding="utf-8")
            self.assertNotIn(key, cfg_raw)
            # Even a payload that tries to merge the key into config is stripped by save_config/public_config.
            cfg = config.load_config()
            cfg["smart"]["api_key"] = key
            saved = config.save_config(cfg)
            self.assertNotIn("api_key", saved["smart"])
            self.assertNotIn(key, config.CONFIG_PATH.read_text(encoding="utf-8"))
            pub = config.public_config()
            self.assertTrue(pub["smart"]["api_key_set"])
            self.assertNotIn("api_key", pub["smart"])
            self.assertNotIn(key, json.dumps(pub))
            st = groq_cloud.groq_cloud.status(config.load_config(), include_models=True)
            self.assertTrue(st["api_key_set"])
            self.assertNotIn(key, json.dumps(st))
            usage = (tmp / "groq_usage.json")
            self.assertNotIn(key, usage.read_text(encoding="utf-8") if usage.exists() else "")
            # Clear removes it server-side; status/public config update immediately.
            groq_cloud.groq_cloud.clear_api_key()
            self.assertNotIn("groq_api_key", config.load_secrets())
            self.assertFalse(config.public_config()["smart"]["api_key_set"])

    def test_sanitizer_locks_groq_endpoint_and_enforces_consent_key(self):
        from app import main as mainmod
        with isolated_env():
            cur = config.load_config()
            inc = mainmod._sanitize_incoming_config({
                "smart": {
                    "mode": "smart", "provider": "evil", "base_url": "https://evil.example/v1",
                    "external_consent": True, "api_key": "gsk_incoming_key_1234567890",
                    "model": "openai/gpt-oss-120b", "asr_model": "whisper-large-v3-turbo",
                    "temperature": 9, "max_tokens": 2, "tts_tempo": 99,
                }
            }, cur)
            s = inc["smart"]
            self.assertEqual(s["provider"], "groq")
            self.assertEqual(s["base_url"], GROQ_BASE_URL)
            self.assertEqual(s["external_consent_endpoint"], GROQ_BASE_URL)
            self.assertEqual(s["mode"], "smart")  # incoming key + consent allows activation
            self.assertNotIn("api_key", s)
            self.assertEqual(s["temperature"], 1.5)
            self.assertEqual(s["max_tokens"], 40)
            self.assertEqual(s["tts_tempo"], 1.75)
            # No consent -> stays local even with a key
            no_consent = mainmod._sanitize_incoming_config({"smart": {"mode": "smart", "external_consent": False, "api_key": "gsk_x_1234567890"}}, cur)
            self.assertEqual(no_consent["smart"]["mode"], "local")
            self.assertEqual(no_consent["smart"]["external_consent_endpoint"], "")
            # Consent without key -> stays local
            with isolated_env():
                cur = config.load_config()
                no_key = mainmod._sanitize_incoming_config({"smart": {"mode": "smart", "external_consent": True}}, cur)
                self.assertEqual(no_key["smart"]["mode"], "local")
            # Clear key + smart -> local
            with isolated_env():
                groq_cloud.groq_cloud.set_api_key("gsk_existing_key_1234567890")
                cur = config.load_config()
                clearing = mainmod._sanitize_incoming_config({"smart": {"mode": "smart", "external_consent": True, "clear_api_key": True}}, cur)
                self.assertEqual(clearing["smart"]["mode"], "local")


class GroqConsentAndFallbackTests(unittest.IsolatedAsyncioTestCase):
    async def test_fail_closed_without_consent_or_key_no_network(self):
        with isolated_env():
            cfg = _cfg_smart(pathlib.Path(config.DATA_DIR), consent=False, key="gsk_test_1234567890abcdef")
            g = GroqCloud()
            with mock.patch("app.groq_cloud.httpx.AsyncClient", side_effect=AssertionError("network attempted")):
                with self.assertRaises(GroqError) as cm:
                    async for _ in g.stream_chat([{"role": "user", "content": "Hallo"}]):
                        pass
                self.assertEqual(cm.exception.kind, "consent_required")
                with self.assertRaises(GroqError):
                    await g.transcribe(tmp_file := pathlib.Path(config.TMP_DIR) / "x.wav")
                with self.assertRaises(GroqError):
                    await g.list_models(force=True)
            # No key -> local
            cfg = config.load_config(); cfg["smart"].update({"mode": "smart", "external_consent": True, "external_consent_endpoint": GROQ_BASE_URL}); config.save_config(cfg)
            groq_cloud.groq_cloud.clear_api_key()
            self.assertFalse(g.active_state(cfg)[0])
            self.assertEqual(g.active_state(cfg)[1], "api_key_missing")

    async def test_successful_groq_stream_and_usage_headers(self):
        mock_srv = _MockGroq()
        try:
            with isolated_env() as tmp:
                _cfg_smart(tmp, consent=True, key="gsk_test_1234567890abcdef")
                with mock.patch.object(groq_cloud, "GROQ_BASE_URL", mock_srv.base):
                    cfg = config.load_config()
                    cfg["smart"].update({"external_consent_endpoint": mock_srv.base}); config.save_config(cfg)
                    g = GroqCloud()
                    chunks = []
                    async for piece in g.stream_chat([{"role": "user", "content": "Hi"}]):
                        chunks.append(piece)
                    self.assertEqual("".join(chunks), "Hallo Welt")
                    # reasoning deltas are never yielded/spoken
                    self.assertNotIn("intern", "".join(chunks))
                    auth = mock_srv.requests[0][2].get("Authorization") or mock_srv.requests[0][2].get("authorization")
                    self.assertEqual(auth, "Bearer gsk_test_1234567890abcdef")
                    self.assertNotIn("gsk_test_1234567890abcdef", json.dumps(g.status(cfg)))
                    st = g.usage_snapshot()
                    self.assertEqual(st["daily"]["chat_requests"], 1)
                    self.assertEqual(st["daily"]["total_tokens"], 14)
                    self.assertEqual(st["limits"].get("remaining_requests"), "999")
                    self.assertEqual(st["limits"].get("remaining_tokens"), "7900")
                    self.assertFalse(g.status(cfg)["fallback_reason"])
                    self.assertEqual(g.tts_tempo_for_active(cfg), 1.0)
        finally:
            mock_srv.close()

    async def test_stream_early_close_still_records_usage(self):
        mock_srv = _MockGroq()
        try:
            with isolated_env() as tmp:
                _cfg_smart(tmp, consent=True, key="gsk_test_1234567890abcdef")
                with mock.patch.object(groq_cloud, "GROQ_BASE_URL", mock_srv.base):
                    cfg = config.load_config(); cfg["smart"].update({"external_consent_endpoint": mock_srv.base}); config.save_config(cfg)
                    g = GroqCloud()
                    agen = g.stream_chat([{"role": "user", "content": "Hi"}])
                    first = await agen.__anext__()
                    self.assertEqual(first, "Hallo")
                    await agen.aclose()  # like the sentence cap in orchestrator._produce
                    st = g.usage_snapshot()
                    self.assertEqual(st["daily"]["chat_requests"], 1)
                    self.assertEqual(st["daily"]["requests"], 1)
                    self.assertGreater(st["daily"]["total_tokens"], 0)
                    self.assertTrue(st["tokens_estimated"])
                    self.assertEqual(st["last_service"], "chat")
                    self.assertEqual(st["limits"].get("remaining_requests"), "999")
        finally:
            mock_srv.close()

    async def test_llm_client_falls_back_to_local_on_quota_and_keeps_quota_display(self):
        groq_srv = _MockGroq(); groq_srv.chat_status = 429
        local_srv = _MockLocalOllama()
        try:
            with isolated_env() as tmp:
                _cfg_smart(tmp, consent=True, key="gsk_test_1234567890abcdef")
                cfg = config.load_config()
                cfg["llm"].update({"provider": "ollama", "base_url": f"{local_srv.base}/v1"})
                cfg["smart"].update({"external_consent_endpoint": groq_srv.base})
                config.save_config(cfg)
                with mock.patch.object(groq_cloud, "GROQ_BASE_URL", groq_srv.base):
                    client = LLMClient()
                    out = []
                    async for piece in client.stream_chat([{"role": "user", "content": "Hallo"}]):
                        out.append(piece)
                    self.assertEqual("".join(out), "Lokal!")
                    self.assertEqual(len(local_srv.requests), 1)
                    st = groq_cloud.groq_cloud.usage_snapshot()
                    self.assertGreaterEqual(st["daily"]["fallbacks_llm"], 1)
                    self.assertGreaterEqual(st["daily"]["quota_errors"], 1)
                    self.assertEqual(st["limits"].get("remaining_requests"), "999")
                    self.assertIn("Rate", (st.get("last_error") or "") + st.get("last_error_kind", ""))
                    self.assertGreater(groq_cloud.groq_cloud.cooldown_remaining(), 0)
                    # Due to cooldown the next call goes straight to local without another external call.
                    out2 = []
                    async for piece in client.stream_chat([{"role": "user", "content": "Nochmal"}]):
                        out2.append(piece)
                    self.assertEqual("".join(out2), "Lokal!")
                    self.assertEqual(len(groq_srv.requests), 1)
        finally:
            groq_srv.close(); local_srv.close()

    async def test_transcribe_uses_groq_and_main_falls_back_to_local(self):
        from app import main as mainmod
        mock_srv = _MockGroq()
        try:
            with isolated_env() as tmp:
                _cfg_smart(tmp, consent=True, key="gsk_test_1234567890abcdef")
                with mock.patch.object(groq_cloud, "GROQ_BASE_URL", mock_srv.base):
                    cfg = config.load_config(); cfg["smart"].update({"external_consent_endpoint": mock_srv.base}); config.save_config(cfg)
                    g = GroqCloud()
                    wav = tmp / "clip.wav"; wav.write_bytes(_tiny_wav_bytes())
                    res = await g.transcribe(wav, language="auto")
                    self.assertEqual(res["text"], "Hola, ¿qué tal tu día?")
                    self.assertEqual(res["language"], "es")
                    self.assertEqual(res["engine"], "groq")
                    st = g.usage_snapshot()
                    self.assertEqual(st["daily"]["asr_requests"], 1)
                    self.assertEqual(st["limits"].get("remaining_audio_seconds"), "7198")
                    # Integration through _transcribe_upload with Groq success; even a fixed local hint ("de")
                    # uses Groq auto-detection for German/Spanish.
                    mainmod.groq_cloud.groq_cloud.reset_usage()
                    out = await mainmod._transcribe_upload(_tiny_wav_bytes(), "clip.wav", "de", timeout=20.0)
                    self.assertEqual(out["text"], "Hola, ¿qué tal tu día?")
                    self.assertEqual(out["engine"], "groq")
                    self.assertEqual(out["detected_language"], "es")
                    self.assertEqual(out["language"], "es")
                    asr_posts = [r for r in mock_srv.requests if r[0] == "POST" and r[1].endswith("/audio/transcriptions")]
                    self.assertTrue(asr_posts)
                    self.assertNotIn(b'name="language"', asr_posts[-1][3])
                    # Now simulate quota -> automatic local fallback (local ASR mocked, keeps fixed local hint)
                    mock_srv.asr_status = 429
                    async def fake_local(_path, language="auto", timeout=20.0, **_kw):
                        return {"text": "Lokaler Text", "language": "de", "elapsed": 0.2}
                    with mock.patch.object(mainmod.asr_service, "transcribe", side_effect=fake_local):
                        fb = await mainmod._transcribe_upload(_tiny_wav_bytes(), "clip.wav", "auto", timeout=20.0)
                    self.assertEqual(fb["text"], "Lokaler Text")
                    self.assertEqual(fb["engine"], "local-fallback")
                    self.assertEqual(fb["fallback_reason"], "rate_limit")
                    self.assertGreaterEqual(groq_cloud.groq_cloud.usage_snapshot()["daily"]["fallbacks_asr"], 1)
        finally:
            mock_srv.close()

    async def test_transcribe_retries_wrong_auto_language_once_with_hint(self):
        from app import main as mainmod
        mock_srv = _MockGroq()
        try:
            with isolated_env() as tmp:
                _cfg_smart(tmp, consent=True, key="gsk_test_1234567890abcdef")
                with mock.patch.object(groq_cloud, "GROQ_BASE_URL", mock_srv.base):
                    cfg = config.load_config(); cfg["smart"].update({"external_consent_endpoint": mock_srv.base}); config.save_config(cfg)
                    mock_srv.asr_jsons = [
                        {"text": "Já, kýp.", "language": "Icelandic", "duration": 0.5},
                        {"text": "Ja, okay.", "language": "German", "duration": 0.5},
                    ]
                    out = await mainmod._transcribe_upload(_tiny_wav_bytes(), "clip.wav", "de", timeout=20.0)
                    self.assertEqual(out["text"], "Ja, okay.")
                    self.assertEqual(out["engine"], "groq")
                    self.assertEqual(out["detected_language"], "de")
                    posts = [r for r in mock_srv.requests if r[0] == "POST" and r[1].endswith("/audio/transcriptions")]
                    self.assertEqual(len(posts), 2)
                    self.assertNotIn(b'name="language"', posts[0][3])
                    self.assertIn(b'name="language"', posts[1][3])
                    self.assertEqual(groq_cloud.groq_cloud.usage_snapshot()["daily"]["asr_requests"], 2)
        finally:
            mock_srv.close()

    async def test_models_preferred_availability_and_test_connection(self):
        mock_srv = _MockGroq()
        try:
            with isolated_env() as tmp:
                _cfg_smart(tmp, consent=True, key="gsk_test_1234567890abcdef")
                with mock.patch.object(groq_cloud, "GROQ_BASE_URL", mock_srv.base):
                    cfg = config.load_config(); cfg["smart"].update({"external_consent_endpoint": mock_srv.base}); config.save_config(cfg)
                    g = GroqCloud()
                    res = await g.list_models(force=True)
                    self.assertTrue(res["preferred_available"])
                    self.assertTrue(res["asr_available"])
                    self.assertEqual(g.choose_model(cfg), PREFERRED_MODEL)
                    t = await g.test_connection()
                    self.assertTrue(t["ok"])
                    self.assertTrue(t["preferred_available"])
                    self.assertEqual(t["reply"], "Bereit.")
                    # Reasoning tokens count toward max_tokens on gpt-oss; 12 tokens once produced an empty reply live.
                    chat_posts = [r for r in mock_srv.requests if r[0] == "POST" and r[1].endswith("/chat/completions")]
                    self.assertTrue(chat_posts)
                    probe_payload = json.loads(chat_posts[-1][3].decode("utf-8"))
                    self.assertGreaterEqual(probe_payload.get("max_tokens", 0), 64)
                    self.assertEqual(probe_payload.get("reasoning_effort"), "low")
                    self.assertIs(probe_payload.get("include_reasoning"), False)
                    # Preferred missing -> fallback to next free candidate, no 120B guess
                    mock_srv.models = [{"id": "openai/gpt-oss-20b"}, {"id": "whisper-large-v3-turbo"}]
                    res2 = await g.list_models(force=True)
                    self.assertFalse(res2["preferred_available"])
                    self.assertEqual(g.choose_model(cfg), "openai/gpt-oss-20b")
        finally:
            mock_srv.close()


class GroqReplyChunkingTests(unittest.TestCase):
    def _produce_text(self, text: str, max_sentences: int = 2):
        from types import SimpleNamespace
        from app import orchestrator as orch

        async def fake_stream(_messages):
            yield text

        async def run():
            sess = orch.Session.__new__(orch.Session)
            sess.turn_id = 1
            sess.conn = SimpleNamespace(effective_mode=lambda: "client")
            queue = asyncio.Queue()
            result = {}
            with mock.patch.object(orch.tts, "_qwen_enabled", return_value=False), \
                 mock.patch.object(orch.llm_client, "stream_chat", side_effect=lambda messages: fake_stream(messages)):
                await sess._produce(1, [], queue, result, lang_de=False, max_sentences=max_sentences)
            chunks = []
            while True:
                kind, val = await queue.get()
                if kind == "end":
                    break
                if kind == "chunk":
                    chunks.append(val)
            return chunks, result

        return asyncio.run(run())

    def test_reply_stops_at_sentence_boundary_without_dangling_tail(self):
        with isolated_env():
            text = ("Ein gemütlicher Abend zu Hause ist perfekt, um den Stress abzuschütteln. "
                    "Ich würde ein leichtes Abendessen machen, ein gutes Buch aufschlagen und leise Musik "
                    "im Hintergrund laufen lassen – das schafft sofort Ruhe. "
                    "Wie würdest du dir deinen Abend gestalten?")
            chunks, result = self._produce_text(text, max_sentences=2)
            joined = " ".join(chunks)
            self.assertTrue(joined.endswith("Ruhe."), joined)
            self.assertNotIn("Wie würdest", joined)
            self.assertNotIn("Wie würdest", result.get("text", ""))

    def test_unicode_narrow_spaces_do_not_split_words(self):
        with isolated_env():
            text = "Na klar, los geht’s!\u202f„Danke“ heißt\u202fgracias,\u202f„Bitte“\u202fpor favor."
            chunks, result = self._produce_text(text, max_sentences=2)
            joined = " ".join(chunks)
            self.assertIn("gracias", joined)
            self.assertNotIn("graci as", joined)
            self.assertNotIn("\u202f", joined)
            self.assertIn("gracias", result.get("text", ""))


class GroqUiAndDocsTests(unittest.TestCase):
    def test_web_copies_in_sync_and_smart_ui_present(self):
        for a, b in (("web/admin.html", "web/static/admin.html"), ("web/admin.js", "web/static/admin.js"),
                     ("web/index.html", "web/static/index.html"), ("web/app.js", "web/static/app.js")):
            self.assertEqual((ROOT / a).read_text(encoding="utf-8"), (ROOT / b).read_text(encoding="utf-8"), a)
        html = (ROOT / "web/admin.html").read_text(encoding="utf-8")
        for token in ('id="smart-mode"', 'id="smart-external-consent"',
                      "MATEO SMART", "MATEO LOCAL", "GroqCloud", "whisper-large-v3-turbo", "openai/gpt-oss-120b"):
            self.assertIn(token, html)
        # Owner access is network-based: no admin-key/login/password prompt and no
        # user-facing API-key input fields remain in the admin surface.
        for forbidden in ('id="smart-api-key"', 'id="llm-api-key"', 'id="vision-api-key"',
                          'id="ha-token"', 'id="login-token"', 'type="password"',
                          'id="login-screen"', 'admin_token'):
            self.assertNotIn(forbidden, html)
        js = (ROOT / "web/admin.js").read_text(encoding="utf-8")
        for token in ("/api/admin/groq/status", "/api/admin/groq/test", "/api/admin/groq/models", "renderSmartStatus", "smart-mode"):
            self.assertIn(token, js)
        idx = (ROOT / "web/index.html").read_text(encoding="utf-8")
        self.assertIn('id="engineChip"', idx)
        sw = (ROOT / "web/sw.js").read_text(encoding="utf-8")
        self.assertIn(f"var VERSION = '{config.WEB_BUILD}';", sw)
        self.assertIn(f'<meta name="mateo-build" content="{config.WEB_BUILD}">', idx)


if __name__ == "__main__":
    unittest.main()

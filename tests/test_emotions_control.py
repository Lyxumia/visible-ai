"""Tests for per-profile emotion control (auto/preferred/manual), affection intensity and prompt wiring."""
from __future__ import annotations

import asyncio
import copy
import contextlib
import json
import os
import pathlib
import shutil
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

_OWN_TMP = None
if not os.environ.get("VISIBLE_DATA"):
    _OWN_TMP = tempfile.mkdtemp(prefix="emotions_test_")
    os.environ["VISIBLE_DATA"] = _OWN_TMP
from app import config, db, emotions, groq_cloud, orchestrator
from app.llm import llm_client
from app.groq_cloud import GROQ_BASE_URL


class _Base(unittest.TestCase):
    def setUp(self):
        db.init_db()
        db.set_active_profile("marco")
        self._orig = {pid: emotions.get_settings(profile=pid) for pid in ("marco", "niels")}
        # Baseline per-profile settings for isolated assertions.
        emotions.update_settings("marco", {"enabled": True, "mode": "auto", "preferred": "calm", "manual": "calm", "affection": 35})
        emotions.update_settings("niels", {"enabled": True, "mode": "auto", "preferred": "calm", "manual": "calm", "affection": 35})

    def tearDown(self):
        for pid, orig in self._orig.items():
            emotions.update_settings(pid, orig)
        db.set_active_profile("marco")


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


def _build_messages(emotion: str, user_text: str, history=None, use_memory=False):
    sess = orchestrator.Session.__new__(orchestrator.Session)
    sess.current_emotion = emotion
    return asyncio.run(sess._build_messages(user_text, history or [], lesson=None, use_memory=use_memory))


class EmotionSettingsTests(_Base):
    def test_per_profile_settings_persist_separately(self):
        emotions.update_settings("marco", {"enabled": True, "mode": "manual", "manual": "sassy", "preferred": "playful", "affection": 80})
        emotions.update_settings("niels", {"enabled": True, "mode": "preferred", "preferred": "calm", "manual": "sleepy", "affection": 15})
        marco = emotions.get_settings(profile="marco")
        niels = emotions.get_settings(profile="niels")
        self.assertEqual((marco["mode"], marco["manual"], marco["preferred"], marco["affection"]), ("manual", "sassy", "playful", 80))
        self.assertEqual((niels["mode"], niels["manual"], niels["preferred"], niels["affection"]), ("preferred", "sleepy", "calm", 15))
        # Fresh read from DB (persistent, not just an in-memory object)
        db.set_active_profile("niels")
        self.assertEqual(emotions.get_settings()["preferred"], "calm")
        db.set_active_profile("marco")
        self.assertEqual(emotions.get_settings()["manual"], "sassy")

    def test_normalize_rejects_invalid_values_and_clamps_affection(self):
        s = emotions.normalize_settings({"enabled": False, "mode": "bogus", "preferred": "nope", "manual": "invalid", "affection": 999})
        self.assertFalse(s["enabled"])
        self.assertEqual(s["mode"], "auto")
        self.assertIn(s["preferred"], emotions.EMOTIONS)
        self.assertIn(s["manual"], emotions.EMOTIONS)
        self.assertEqual(s["affection"], 100)
        self.assertEqual(emotions.normalize_settings({"affection": -20})["affection"], 0)


class EmotionModeTests(_Base):
    def test_auto_preferred_manual_and_disabled(self):
        # auto: reacts automatically
        auto = emotions.normalize_settings({"enabled": True, "mode": "auto"})
        emo, _ = emotions.resolve_turn_emotion("Ich hatte heute ziemlich viel Stress, ehrlich gesagt.", "calm", auto)
        self.assertEqual(emo, "concerned")
        # manual: fixed regardless of strong signals
        manual = emotions.normalize_settings({"enabled": True, "mode": "manual", "manual": "sassy"})
        emo, _ = emotions.resolve_turn_emotion("Ich hatte heute ziemlich viel Stress, ehrlich gesagt.", "calm", manual)
        self.assertEqual(emo, "sassy")
        self.assertEqual(emotions.initial_emotion(manual), "sassy")
        # preferred: baseline preferred; strong cue may override for one turn, then returns
        pref = emotions.normalize_settings({"enabled": True, "mode": "preferred", "preferred": "calm"})
        self.assertEqual(emotions.initial_emotion(pref), "calm")
        neutral, _ = emotions.resolve_turn_emotion("Was machst du heute Abend?", "sassy", pref)
        self.assertEqual(neutral, "calm")
        strong, _ = emotions.resolve_turn_emotion("Ich hatte heute ziemlich viel Stress, ehrlich gesagt.", "calm", pref)
        self.assertEqual(strong, "concerned")
        back, _ = emotions.resolve_turn_emotion("Und was kochst du heute?", "concerned", pref)
        self.assertEqual(back, "calm")
        # disabled: neutral calm, manual/preferred ignored
        off = emotions.normalize_settings({"enabled": False, "mode": "manual", "manual": "sassy"})
        self.assertEqual(emotions.resolve_turn_emotion("Stress", "sassy", off)[0], "calm")
        self.assertEqual(emotions.initial_emotion(off), "calm")

    def test_event_policy_wake_tool_and_manual_override(self):
        auto = emotions.normalize_settings({"enabled": True, "mode": "auto"})
        manual = emotions.normalize_settings({"enabled": True, "mode": "manual", "manual": "intellectual"})
        pref = emotions.normalize_settings({"enabled": True, "mode": "preferred", "preferred": "playful"})
        self.assertEqual(emotions.event_emotion(auto, "playful"), "playful")
        self.assertEqual(emotions.event_emotion(manual, "sweet"), "intellectual")
        self.assertEqual(emotions.event_emotion(pref, "concerned"), "playful")
        self.assertEqual(emotions.event_emotion(emotions.normalize_settings({"enabled": False}), "sweet"), "calm")

    def test_affection_instruction_bands(self):
        low = emotions.affection_instruction(10)
        mid = emotions.affection_instruction(35)
        high = emotions.affection_instruction(90)
        self.assertIn("10/100", low)
        self.assertIn("keine Kosenamen", low)
        self.assertIn("35/100", mid)
        self.assertIn("Schmeicheleien", mid)
        self.assertIn("90/100", high)
        self.assertIn("sehr liebevoll", high)
        self.assertNotEqual(low, mid)
        self.assertNotEqual(mid, high)


def tearDownModule():
    if _OWN_TMP:
        shutil.rmtree(_OWN_TMP, ignore_errors=True)


class EmotionPromptTests(_Base):
    def test_static_prompt_contains_anti_flattery_and_profile_affection(self):
        cfg = config.load_config()
        emotions.update_settings("marco", {"mode": "manual", "manual": "sassy", "affection": 85})
        emotions.update_settings("niels", {"mode": "manual", "manual": "sweet", "affection": 10})
        s_marco = emotions.get_settings("marco")
        s_niels = emotions.get_settings("niels")
        p_marco = orchestrator.build_static_system_prompt(cfg, use_memory=False, emotion_settings=s_marco)
        p_niels = orchestrator.build_static_system_prompt(cfg, use_memory=False, emotion_settings=s_niels)
        self.assertIn("Zuneigung 85/100", p_marco)
        self.assertIn("Zuneigung 10/100", p_niels)
        self.assertNotEqual(p_marco, p_niels)
        self.assertLess(len(p_marco), 1700)
        for needle in ("Keine übertriebenen Komplimente", "künstlichen Liebesbekundungen", "repetitiven Kosenamen",
                       "authentisch", "widerspruchsfähig", "eigener Meinung"):
            self.assertIn(needle, p_marco)

    def test_compact_local_prompt_reflects_manual_and_affection(self):
        emotions.update_settings("marco", {"enabled": True, "mode": "manual", "manual": "sassy", "affection": 80})
        def upd(cfg):
            cfg["llm"].update({"provider": "ollama", "base_url": "http://127.0.0.1:11434/v1", "prompt_compact": True, "context_compact": True})
        with _patched_config(upd):
            msgs = _build_messages("sassy", "Was machst du heute Abend?")
            self.assertIn("Zuneigung 80/100", msgs[0]["content"])
            self.assertIn("Keine übertriebenen Komplimente", msgs[0]["content"])
            content = msgs[-1]["content"]
            self.assertIn("Ton: Frech", content)
            self.assertIn("Was machst du heute Abend?", content)

    def test_groq_smart_path_gets_rich_prompt_with_emotion_and_affection(self):
        emotions.update_settings("marco", {"enabled": True, "mode": "manual", "manual": "sassy", "affection": 70})
        def upd(cfg):
            cfg["smart"].update({"mode": "smart", "external_consent": True, "external_consent_endpoint": GROQ_BASE_URL})
            cfg["llm"].update({"provider": "ollama", "base_url": "http://127.0.0.1:11434/v1", "prompt_compact": True, "context_compact": True})
        with _patched_config(upd), mock.patch.object(groq_cloud.groq_cloud, "has_api_key", return_value=True), \
             mock.patch.object(groq_cloud.groq_cloud, "cooldown_remaining", return_value=0.0):
            settings = emotions.get_settings("marco")
            self.assertEqual(settings["mode"], "manual")
            self.assertEqual(emotions.initial_emotion(settings), "sassy")
            msgs = _build_messages("sassy", "Erzähl mir etwas über heute Abend.")
            system = msgs[0]["content"]
            self.assertIn("Gesprächsqualität (verbindlich)", system)
            self.assertIn("Zuneigung 70/100", system)
            self.assertIn("Keine übertriebenen Komplimente", system)
            self.assertIn("widerspruchsfähig", system)
            self.assertIn("Stimmung: Frech (sassy)", msgs[-1]["content"])

    def test_disabled_emotion_control_removes_affection_and_tone(self):
        emotions.update_settings("marco", {"enabled": False, "mode": "manual", "manual": "sassy", "affection": 95})
        def upd(cfg):
            cfg["llm"].update({"provider": "ollama", "base_url": "http://127.0.0.1:11434/v1", "prompt_compact": True, "context_compact": True})
        with _patched_config(upd):
            msgs = _build_messages("sassy", "Was machst du heute Abend?")
            self.assertNotIn("Zuneigung", msgs[0]["content"])
            self.assertNotIn("Ton: Frech", msgs[-1]["content"])
            self.assertEqual(msgs[-1]["content"].startswith("[Heute: "), True)
        rich = orchestrator.build_static_system_prompt(config.load_config(), use_memory=False,
                                                       emotion_settings=emotions.normalize_settings({"enabled": False, "affection": 95}))
        self.assertNotIn("Zuneigung 95/100", rich)

    def test_niels_and_marco_use_separate_prompt_settings(self):
        emotions.update_settings("marco", {"mode": "manual", "manual": "sassy", "affection": 75})
        emotions.update_settings("niels", {"mode": "manual", "manual": "calm", "affection": 20})
        def upd(cfg):
            cfg["llm"].update({"provider": "ollama", "base_url": "http://127.0.0.1:11434/v1", "prompt_compact": True, "context_compact": True})
        with _patched_config(upd):
            db.set_active_profile("marco")
            m = _build_messages("sassy", "Hallo")
            db.set_active_profile("niels")
            n = _build_messages("calm", "Hallo")
            self.assertIn("Zuneigung 75/100", m[0]["content"])
            self.assertIn("Ton: Frech", m[-1]["content"])
            self.assertIn("Zuneigung 20/100", n[0]["content"])
            self.assertNotIn("Ton: Frech", n[-1]["content"])


class GroqEmotionWiringTests(_Base):
    def test_llm_client_groq_path_receives_emotion_affection_messages(self):
        import asyncio
        emotions.update_settings("marco", {"enabled": True, "mode": "manual", "manual": "sassy", "affection": 65})
        def upd(cfg):
            cfg["smart"].update({"mode": "smart", "external_consent": True, "external_consent_endpoint": GROQ_BASE_URL})
            cfg["llm"].update({"provider": "ollama", "base_url": "http://127.0.0.1:11434/v1", "prompt_compact": True, "context_compact": True})
        captured = {}
        async def fake_stream(messages, temperature=None, max_tokens=None, cfg=None):
            captured["messages"] = messages
            yield "Bereit."
        async def run():
            with _patched_config(upd), mock.patch.object(groq_cloud.groq_cloud, "has_api_key", return_value=True), \
                 mock.patch.object(groq_cloud.groq_cloud, "cooldown_remaining", return_value=0.0), \
                 mock.patch.object(groq_cloud.groq_cloud, "stream_chat", side_effect=fake_stream):
                sess = orchestrator.Session.__new__(orchestrator.Session)
                sess.current_emotion = "sassy"
                msgs = await sess._build_messages("Erzähl mir etwas über heute Abend.", [], lesson=None, use_memory=False)
                out = []
                async for c in llm_client.stream_chat(msgs):
                    out.append(c)
                return "".join(out)
        self.assertEqual(asyncio.run(run()), "Bereit.")
        sent = captured.get("messages") or []
        self.assertTrue(sent)
        self.assertIn("Zuneigung 65/100", sent[0]["content"])
        self.assertIn("Keine übertriebenen Komplimente", sent[0]["content"])
        self.assertIn("Stimmung: Frech (sassy)", sent[-1]["content"])


class AdminEndpointTests(_Base):
    def test_admin_emotions_endpoints_persist_per_profile(self):
        import asyncio
        from app import main as mainmod

        class Req:
            def __init__(self, profile):
                self.query_params = {"profile": profile}

        async def run():
            with mock.patch.object(mainmod.manager, "apply_emotion_settings", new=mock.AsyncMock()), \
                 mock.patch.object(mainmod.manager, "broadcast_admins", new=mock.AsyncMock()), \
                 mock.patch.object(mainmod.llm_client, "kick_warmup_cache", new=mock.MagicMock()):
                r1 = await mainmod.admin_emotions_put(Req("marco"), {"enabled": True, "mode": "manual", "manual": "sassy", "affection": 85}, "")
                r2 = await mainmod.admin_emotions_put(Req("niels"), {"enabled": True, "mode": "preferred", "preferred": "calm", "affection": 15}, "")
                g1 = await mainmod.admin_emotions_get(Req("marco"), "")
                g2 = await mainmod.admin_emotions_get(Req("niels"), "")
                return r1, r2, g1, g2
        r1, r2, g1, g2 = asyncio.run(run())
        self.assertEqual(r1["settings"]["manual"], "sassy")
        self.assertEqual(r1["settings"]["affection"], 85)
        self.assertEqual(r2["settings"]["preferred"], "calm")
        self.assertEqual(r2["settings"]["affection"], 15)
        self.assertEqual(g1["settings"]["manual"], "sassy")
        self.assertEqual(g2["settings"]["preferred"], "calm")
        self.assertEqual(g1["current_emotion"], "sassy")
        self.assertEqual(g2["current_emotion"], "calm")
        self.assertEqual(len(g1["emotions"]), len(emotions.EMOTIONS))
        self.assertGreaterEqual(len(g1["emotions"]), 17)
        ids = {m["id"] for m in g1["emotions"]}
        for req in ("happy", "clingy", "playful", "tired", "bored", "thoughtful", "shy", "annoyed", "flirty"):
            self.assertIn(req, ids)
        self.assertEqual({m["id"] for m in g1["modes"]}, {"auto", "preferred", "manual"})


class EmotionAdminLiveStateTests(_Base):
    def test_admin_put_returns_current_and_live_device_emotion(self):
        import asyncio
        from types import SimpleNamespace
        from app import main as mainmod

        class Req:
            def __init__(self, profile):
                self.query_params = {"profile": profile}

        calls = []
        fake_conn = SimpleNamespace(role="device", profile="marco", session=SimpleNamespace(current_emotion="playful"))
        async def fake_apply(pid, settings):
            calls.append((pid, dict(settings)))
            if pid == "marco" and getattr(fake_conn, "session", None) is not None:
                fake_conn.session.current_emotion = settings.get("manual") if settings.get("mode") == "manual" else settings.get("preferred", fake_conn.session.current_emotion)
        async def fake_broadcast(payload):
            calls.append(("broadcast", dict(payload)))
        async def run():
            old_conns = dict(mainmod.manager.connections)
            mainmod.manager.connections["fake"] = fake_conn
            try:
                with mock.patch.object(mainmod.manager, "apply_emotion_settings", new=fake_apply), \
                     mock.patch.object(mainmod.manager, "broadcast_admins", new=fake_broadcast), \
                     mock.patch.object(mainmod.llm_client, "kick_warmup_cache", new=mock.MagicMock()):
                    g_live = await mainmod.admin_emotions_get(Req("marco"), "")
                    p = await mainmod.admin_emotions_put(Req("marco"), {"enabled": True, "mode": "manual", "manual": "sassy", "affection": 70}, "")
                    p2 = await mainmod.admin_emotions_put(Req("niels"), {"enabled": True, "mode": "preferred", "preferred": "concerned", "affection": 20}, "")
                    return g_live, p, p2
            finally:
                mainmod.manager.connections.clear()
                mainmod.manager.connections.update(old_conns)
        g_live, p, p2 = asyncio.run(run())
        # Live device emotion is reported in GET while auto mode keeps the live conversational state.
        self.assertEqual(g_live["settings"]["mode"], "auto")
        self.assertEqual(g_live["current_emotion"], "playful")
        # PUT returns and broadcasts the policy's current emotion (manual overrides live state).
        self.assertEqual(p["current_emotion"], "sassy")
        self.assertEqual(p2["current_emotion"], "concerned")
        bcasts = [x for x in calls if x[0] == "broadcast"]
        self.assertTrue(bcasts)
        self.assertEqual(bcasts[-1][1]["current_emotion"], "concerned")
        self.assertEqual(bcasts[-1][1]["profile"], "niels")


class EmotionAdminWiringTests(unittest.TestCase):
    def test_admin_ui_cards_clickable_and_controls_wired(self):
        for rel in ("web/admin.html", "web/static/admin.html"):
            html = pathlib.Path(rel).read_text(encoding="utf-8")
            self.assertIn('id="emotion-mode-group"', html)
            self.assertIn('id="emotion-affection"', html)
            self.assertIn('data-emotion-mode="auto"', html)
            self.assertIn('data-emotion-mode="preferred"', html)
            self.assertIn('data-emotion-mode="manual"', html)
        for rel in ("web/admin.js", "web/static/admin.js"):
            js = pathlib.Path(rel).read_text(encoding="utf-8")
            self.assertIn("function selectEmotion", js)
            self.assertIn("onEmotionModeSelect", js)
            self.assertIn("onAffectionCommit", js)
            self.assertIn("'/api/admin/emotions'", js)
            self.assertIn("h('button'", js)
        self.assertEqual(pathlib.Path("web/admin.html").read_text(encoding="utf-8"), pathlib.Path("web/static/admin.html").read_text(encoding="utf-8"))
        self.assertEqual(pathlib.Path("web/admin.js").read_text(encoding="utf-8"), pathlib.Path("web/static/admin.js").read_text(encoding="utf-8"))

    def test_admin_endpoints_are_registered_and_profile_scoped(self):
        main_src = pathlib.Path("app/main.py").read_text(encoding="utf-8")
        self.assertIn('@app.get("/api/admin/emotions")', main_src)
        self.assertIn('@app.put("/api/admin/emotions")', main_src)
        self.assertIn("emotions.update_settings(pid", main_src)
        self.assertIn("manager.apply_emotion_settings(pid", main_src)


if __name__ == "__main__":
    unittest.main()

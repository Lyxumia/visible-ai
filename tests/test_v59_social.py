"""v59: realistic seating/lying grounding + autonomous social life, user inclusion and settings."""
from __future__ import annotations

import asyncio
import copy
import json
import os
import random
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

if not os.environ.get("VISIBLE_DATA"):
    os.environ["VISIBLE_DATA"] = tempfile.mkdtemp(prefix="v59_social_test_")

from app import config, db, duo, living, social

ROOT = Path(__file__).resolve().parent.parent


class _MemDB:
    def __init__(self):
        self.store = {}

    def get(self, key, default=None):
        return copy.deepcopy(self.store.get(key, default))

    def set(self, key, value):
        self.store[key] = copy.deepcopy(value)


def _cfg(active="mark_phillips", companion="colten_derozen", **living_over):
    cfg = copy.deepcopy(config.DEFAULT_CONFIG)
    cfg["active_avatar"] = active
    cfg["living"]["mode"] = "living"
    cfg["living"]["companion"] = companion
    cfg["living"]["social_life"] = True
    cfg["living"]["social_activity"] = "balanced"
    cfg["living"]["social_include_user"] = True
    cfg["proactive"]["use_llm"] = False
    cfg["living"].update(living_over)
    return cfg


def _snap(phase="leisure", label="Freizeit", scene="sofa", activity="seated", history=None, ha=None):
    return {"current": {"id": activity, "name": "Sitzen", "category": "sitzen", "scene": scene,
                        "phase": phase, "phase_label": label},
            "phase": phase, "phase_label": label, "history": list(history or []),
            "ha": ha or {"presence": "unknown", "summary": ""}}


def _fake_session(cfg, now=1700000000.0, snap=None):
    snap = snap or _snap()
    s = SimpleNamespace(
        state="idle", private_mode=False, sent=[], admin_msgs=[], _duo_runtime={}, _duo_log=[],
        _duo_token=0, _duo_task=None, _duo_active_conv="", _duo_resume_at=0.0,
        _social_token=1, _social_task=None, _social_feed=[], _social_recent_modes=[],
        client_context={}, last_interaction=now - 1000.0, connected_at=now,
        living=SimpleNamespace(mode="living", avatar=cfg.get("active_avatar"), snapshot=lambda now=None: snap,
                               current=snap["current"], companion_current=None, manual_until=0.0,
                               interaction_until=0.0, social_plan=None, recent_modes=[]),
        conn=SimpleNamespace(device_id="dev-v59", profile="marco"),
    )

    async def send(payload):
        s.sent.append(payload)

    async def broadcast(payload):
        s.admin_msgs.append(payload)

    s.send = send
    s.manager = SimpleNamespace(broadcast_admins=broadcast)

    async def send_duo_state():
        s.sent.append(duo.duo_state_payload(s, cfg, now=now))

    async def send_social_state():
        s.sent.append(social.state_payload(s, cfg, now=now))

    async def maybe_living(now=None, force=False):
        # Simulate the controller starting the planned shared activity.
        s.living.current = {"id": "pair_relation_01", "name": "Umarmung", "scene": "sofa", "shared": True,
                            "shared_with": cfg["living"]["companion"], "phase": "leisure", "pair_id": "pair_relation_01"}
        s.living.companion_current = {"avatar": cfg["living"]["companion"], "pair_id": "pair_relation_01",
                                      "pair_kind": "couple", "scene": "sofa"}
        s.sent.append({"type": "living_action", "id": "ls_confessing_01", "shared": True, "pair_id": "pair_relation_01",
                       "companion": s.living.companion_current})
        return True

    s.send_duo_state = send_duo_state
    s.send_social_state = send_social_state
    s.maybe_living = maybe_living
    return s


class SocialSettingsTests(unittest.TestCase):
    def test_defaults_public_state_and_update_validation(self):
        self.assertTrue(config.DEFAULT_CONFIG["living"]["social_life"])
        self.assertEqual(config.DEFAULT_CONFIG["living"]["social_activity"], "balanced")
        self.assertTrue(config.DEFAULT_CONFIG["living"]["social_include_user"])
        cfg = _cfg()
        st = living.living_config(cfg)
        self.assertTrue(st["social_life"])
        self.assertEqual(st["social_activity"], "balanced")
        self.assertTrue(st["social_include_user"])
        with mock.patch.object(living.config, "save_config"):
            living.apply_living_update({"social_life": False, "social_activity": "calm", "social_include_user": False}, cfg)
            self.assertFalse(cfg["living"]["social_life"])
            self.assertEqual(cfg["living"]["social_activity"], "calm")
            self.assertFalse(cfg["living"]["social_include_user"])
            with self.assertRaises(ValueError):
                living.apply_living_update({"social_activity": "wild"}, cfg)
            self.assertEqual(cfg["living"]["social_activity"], "calm")
        pub = living.living_public_state(cfg)
        self.assertIn("social_life", pub)
        self.assertEqual(pub["social_activity"], "calm")
        self.assertIn("social_include_user", pub)

    def test_config_load_normalizes_social_settings(self):
        with tempfile.TemporaryDirectory() as td, mock.patch.object(config, "CONFIG_PATH", Path(td) / "config.json"), \
             mock.patch.object(config, "DATA_DIR", Path(td)):
            raw = copy.deepcopy(config.DEFAULT_CONFIG)
            raw["living"]["social_activity"] = "turbo"
            raw["living"]["social_life"] = 0
            (Path(td) / "config.json").write_text(json.dumps(raw), encoding="utf-8")
            loaded = config.load_config()
            self.assertEqual(loaded["living"]["social_activity"], "balanced")
            self.assertIs(loaded["living"]["social_life"], False)


class RelationshipAndPresenceTests(unittest.TestCase):
    def test_shared_activity_log_persists_and_recall_uses_real_entries(self):
        mem = _MemDB(); cfg = _cfg()
        with mock.patch.object(duo.db, "get_profile_data", side_effect=mem.get), \
             mock.patch.object(duo.db, "set_profile_data", side_effect=mem.set):
            rel = duo.load_relationship("mark_phillips", "colten_derozen", cfg, persist=True, now=1000.0)
            self.assertIn("shared_activity_log", rel)
            e1 = duo.record_shared_activity(rel, {"id": "pair_dance_01", "name": "Gemeinsamer Tanz 1", "scene": "living"},
                                            kind="dance", scene="living", now=1100.0)
            e2 = duo.record_shared_activity(rel, {"id": "pair_dance_01", "name": "Gemeinsamer Tanz 1", "scene": "living"},
                                            kind="dance", scene="living", now=1100.2)
            self.assertEqual(e1["ts"], e2["ts"])  # duplicate within 2s ignored
            duo.record_shared_activity(rel, {"id": "pair_relation_01", "name": "Umarmung", "scene": "sofa"},
                                       kind="couple", scene="sofa", now=1200.0)
            duo.add_shared_memory(rel, "Zusammen gelacht: „Haha“", "laugh", now=1300.0)
            duo.save_relationship(rel, persist=True)
            again = duo.load_relationship("mark_phillips", "colten_derozen", cfg, persist=True, now=1300.0)
            self.assertEqual(len(again["shared_activity_log"]), 2)
            self.assertEqual(again["shared_activity_log"][0]["name"], "Gemeinsamer Tanz 1")
            recalled = duo.recall_memories(again, {"scene": "sofa", "scene_label": "Sofa"}, limit=3)
            self.assertTrue(any("Umarmung" in x for x in recalled), recalled)
            self.assertTrue(all("Strand" not in x for x in recalled))
            duo.update_relationship(again, "activity", kind="couple", activity={"id": "pair_relation_02", "name": "Kuss", "scene": "sofa"}, now=1400.0)
            self.assertEqual(len(again["shared_activity_log"]), 3)

    def test_events_since_only_returns_actual_events_after_since(self):
        cfg = _cfg()
        rel = duo.default_relationship("mark_phillips", "colten_derozen", cfg, now=1000.0)
        duo.record_shared_activity(rel, {"id": "a", "name": "Alte Aktivität", "scene": "sofa"}, now=1000.0)
        duo.record_shared_activity(rel, {"id": "b", "name": "Gemeinsamer Tanz 1", "scene": "living"}, now=1200.0)
        duo.add_shared_memory(rel, "Zusammen gelacht: „Haha“", "laugh", now=1250.0)
        ev = social.events_since(rel, 1100.0, now=1300.0)
        labels = [e["label"] for e in ev]
        self.assertIn("Gemeinsamer Tanz 1", labels)
        self.assertIn("zusammen gelacht", labels)
        self.assertNotIn("Alte Aktivität", labels)

    def test_presence_absence_greeting_mentions_only_real_events_and_never_invents(self):
        mem = _MemDB(); cfg = _cfg()
        with mock.patch.object(duo.db, "get_profile_data", side_effect=mem.get), \
             mock.patch.object(duo.db, "set_profile_data", side_effect=mem.set):
            s = _fake_session(cfg, now=1000.0)
            self.assertEqual(social.mark_presence_start(s, cfg, now=1000.0), {})
            # A real shared activity happens while the user is away.
            rel = duo.load_relationship("mark_phillips", "colten_derozen", cfg, persist=True, now=1100.0)
            duo.record_shared_activity(rel, {"id": "pair_fitness_01", "name": "Gemeinsames Training 1", "scene": "fitness"},
                                       kind="fitness", scene="fitness", now=1200.0)
            duo.save_relationship(rel, persist=True)
            pend = social.mark_presence_start(s, cfg, now=5000.0)
            self.assertTrue(pend)
            self.assertGreaterEqual(pend["absence_s"], social._RETURN_ABSENCE_S)
            text, events = asyncio.run(social.build_return_greeting(s, cfg, rel, pend["since"], pend["absence_s"], now=5000.0))
            self.assertIn("Gemeinsames Training 1", text)
            self.assertNotIn("Strand", text)
            self.assertTrue(events)
            # No real events -> generic greeting only, no activity invented.
            rel2 = duo.default_relationship("mark_phillips", "colten_derozen", cfg, now=5000.0)
            text2, events2 = asyncio.run(social.build_return_greeting(s, cfg, rel2, 1000.0, 4000.0, now=5000.0))
            self.assertEqual(events2, [])
            self.assertIn("wieder da", text2.lower())
            self.assertNotIn("gemacht", text2)
            # User interaction clears pending greeting and updates presence.
            s._social_return_pending = pend
            social.note_user_present(s, cfg, now=5100.0)
            self.assertIsNone(s._social_return_pending)
            self.assertEqual(mem.store[social._PRESENCE_KEY]["last_seen"], 5100.0)
            # Private mode never writes presence to the profile store.
            before = copy.deepcopy(mem.store)
            sp = _fake_session(cfg, now=5200.0); sp.private_mode = True
            social.mark_presence_start(sp, cfg, now=5200.0)
            self.assertEqual(mem.store, before)


class SocialPlanTests(unittest.TestCase):
    def test_activity_level_and_phase_shape_plan_choices(self):
        cfg = _cfg(); rng_seed = list(range(40))
        ctx = social.social_context(_fake_session(cfg), cfg, now=1700000000.0)
        rel = duo.default_relationship("mark_phillips", "colten_derozen", cfg, now=1.0)
        moods = {"mark_phillips": {"mood": "happy", "energy": 0.7, "social": 0.7},
                 "colten_derozen": {"mood": "playful", "energy": 0.8, "social": 0.8}}
        counts = {}
        for level in ("calm", "balanced", "lively"):
            c = copy.deepcopy(cfg); c["living"]["social_activity"] = level
            modes = [social.choose_plan_deterministic(c, ctx, moods, rel, ["seated"], [], random.Random(seed))["mode"]
                     for seed in rng_seed]
            counts[level] = modes.count("shared")
        self.assertGreater(counts["lively"], counts["calm"])
        self.assertGreaterEqual(counts["balanced"], counts["calm"])
        # Sleep phase: rest dominates and shared is not selected by heuristic.
        cfg_sleep = _cfg(); ctx_sleep = dict(ctx, phase="sleep", phase_label="Schlaf", now=ctx["now"])
        plans = [social.choose_plan_deterministic(cfg_sleep, ctx_sleep, moods, rel, [], [], random.Random(i)) for i in range(12)]
        self.assertTrue(all(p["mode"] in ("rest", "withdraw", "parallel") for p in plans))
        # High tension/distance must not force closeness.
        tense = dict(rel, tension=0.65, affinity=35.0)
        for i in range(20):
            p = social.choose_plan_deterministic(cfg, ctx, moods, tense, [], [], random.Random(i))
            self.assertNotEqual(p.get("focus"), "couple")

    def test_positive_pair_selection_and_focus(self):
        cat = living.pair_catalog()
        negative_ids = {p["id"] for p in cat["pairs"] if p.get("positive") is False}
        self.assertEqual(len(negative_ids), 5)
        self.assertTrue(all(not living.pair_is_positive(p) for p in cat["pairs"] if p["id"] in negative_ids))
        rng = random.Random(5)
        # No genuine dance/fitness two-person clips exist: music/focus must never
        # invent a synchronized pair; only dialog/couple/bed pairs are genuine.
        self.assertIsNone(living.choose_pair_for("music", True, rng))
        for focus in ("dance", "sport", "relax", "talk", "couple"):
            p = living.choose_pair_for_focus("leisure", False, rng, preferred_scene="living", focus=focus)
            self.assertIsNotNone(p)
            self.assertNotIn(p["id"], negative_ids)
            self.assertIn(p["kind"], ("dialog", "couple"))
            self.assertEqual(p["scene"], "living")
            self.assertTrue(living.pair_is_positive(p))
        self.assertIsNone(living.choose_pair_for_focus("leisure", False, rng, preferred_scene="fitness", focus="sport"))
        p = living.choose_pair_for_focus("leisure", False, rng, preferred_scene="sofa", focus="talk")
        self.assertEqual(p["scene"], "sofa")
        p2 = living.choose_pair_for_focus("leisure", False, rng, preferred_scene="sofa", focus="talk", exclude_ids={p["id"]})
        self.assertNotEqual(p2["id"], p["id"])

    def test_llm_plan_is_parsed_cached_and_falls_back(self):
        cfg = _cfg(); cfg["proactive"]["use_llm"] = True
        s = _fake_session(cfg, now=1700000000.0)
        calls = {"n": 0}
        async def fake_chat(messages, **kw):
            calls["n"] += 1
            self.assertTrue(any("JSON" in m["content"] for m in messages))
            return '{"mode":"shared","focus":"dance","reason":"Die beiden sind heute lebhaft."}'
        with mock.patch.object(social.llm_client, "complete_chat", side_effect=fake_chat):
            p1 = asyncio.run(social.decide_social_plan(s, cfg, now=1700000000.0, force=False))
            self.assertEqual(p1["mode"], "shared")
            self.assertEqual(p1["focus"], "dance")
            self.assertEqual(p1["source"], "llm")
            n1 = calls["n"]
            p2 = asyncio.run(social.decide_social_plan(s, cfg, now=1700000005.0, force=False))
            self.assertEqual(calls["n"], n1, "plan must be cached to save Spooky resources")
            self.assertEqual(p2["mode"], "shared")
            # invalid LLM answer -> heuristic fallback
            async def bad_chat(messages, **kw):
                calls["n"] += 1
                return "vielleicht irgendwas"
            with mock.patch.object(social.llm_client, "complete_chat", side_effect=bad_chat):
                p3 = asyncio.run(social.decide_social_plan(s, cfg, now=1700000000.0, force=True))
                self.assertIn(p3["source"], ("heuristic",))
                self.assertIn(p3["mode"], social.MODES)

    def test_plan_prompt_contains_context_and_real_memories_only(self):
        cfg = _cfg(); cfg["proactive"]["use_llm"] = True
        s = _fake_session(cfg, now=1700000000.0)
        ctx = social.social_context(s, cfg, now=1700000000.0)
        rel = duo.default_relationship("mark_phillips", "colten_derozen", cfg, now=1.0)
        duo.record_shared_activity(rel, {"id": "x", "name": "Gemeinsamer Tanz 1", "scene": "living"}, now=1600000000.0)
        moods = {"mark_phillips": {"mood": "happy", "energy": 0.7}, "colten_derozen": {"mood": "tired", "energy": 0.4}}
        det = social.choose_plan_deterministic(cfg, ctx, moods, rel)
        system, user = social._plan_prompt(cfg, ctx, moods, rel, "mark_phillips", "colten_derozen", ["seated"], ["parallel"], det)
        self.assertIn("JSON", system)
        self.assertIn("Gemeinsamer Tanz 1", user)
        self.assertIn("Mark", user)
        self.assertIn("Colten", user)
        self.assertIn("Stimmung", user)
        self.assertIn("Sympathie", user)


class SocialInitiativeTests(unittest.TestCase):
    def test_initiative_generates_speech_and_records_only_actual_shared_activity(self):
        mem = _MemDB(); cfg = _cfg(); s = _fake_session(cfg, now=1700000000.0)
        plan = {"mode": "shared", "focus": "relax", "reason": "test", "source": "heuristic", "ts": 1700000000.0, "level": "balanced"}
        async def fake_synth(text, avatar, mood, conv, idx):
            return {"audio": "/media/duo/test.wav", "wav": "/tmp/nonexistent-test.wav", "duration": 1.4,
                    "timeline": None, "sample_rate": 22050, "tts_ms": 1, "text": text, "audio_b64": "AA=="}
        with mock.patch.object(duo.db, "get_profile_data", side_effect=mem.get), \
             mock.patch.object(duo.db, "set_profile_data", side_effect=mem.set), \
             mock.patch.object(social.duo, "synthesize_duo_line", side_effect=fake_synth):
            asyncio.run(social.run_social_initiative(s, cfg, plan, now=1700000000.0))
            rel = duo.load_relationship("mark_phillips", "colten_derozen", cfg, persist=True, now=1700000000.0)
        speech = [m for m in s.sent if m.get("type") == "duo_speech"]
        self.assertEqual(len(speech), 1)
        self.assertTrue(speech[0]["text"])
        self.assertIn(speech[0]["speaker"], ("primary", "companion"))
        self.assertEqual(speech[0]["initiative"], "shared")
        self.assertTrue(any(m.get("type") == "living_action" for m in s.sent))
        self.assertEqual(len(rel["shared_activity_log"]), 1)
        self.assertEqual(rel["shared_activity_log"][0]["name"], "Umarmung")
        self.assertTrue(any(e.get("kind") == "shared_activity" for e in s._social_feed))
        self.assertTrue(any(m.get("type") == "social_state" for m in s.sent))
        # Text-only fallback when TTS is unavailable still works and does not fabricate memory.
        s2 = _fake_session(cfg, now=1700000100.0)
        with mock.patch.object(duo.db, "get_profile_data", side_effect=mem.get), \
             mock.patch.object(duo.db, "set_profile_data", side_effect=mem.set), \
             mock.patch.object(social.duo, "synthesize_duo_line", side_effect=AssertionError("no tts")):
            # with TTS unavailable synth returns None in production; simulate that
            with mock.patch.object(social.duo, "synthesize_duo_line", new=mock.AsyncMock(return_value=None)):
                asyncio.run(social.run_social_initiative(s2, cfg, plan, now=1700000100.0))
        self.assertTrue(any(m.get("type") == "duo_speech" for m in s2.sent))

    def test_private_mode_and_disallowed_phases_stay_silent(self):
        cfg = _cfg(); s = _fake_session(cfg); s.private_mode = True
        plan = {"mode": "shared", "focus": "relax", "ts": 1700000000.0}
        asyncio.run(social.run_social_initiative(s, cfg, plan, now=1700000000.0))
        self.assertEqual(s.sent, [])
        s2 = _fake_session(cfg); s2.private_mode = False
        ok, _ = social.social_allowed(s2, cfg, now=1700000000.0)
        self.assertTrue(ok)
        cfg2 = _cfg(social_life=False)
        ok2, _ = social.social_allowed(s2, cfg2, now=1700000000.0)
        self.assertFalse(ok2)
        cfg3 = _cfg()
        s3 = _fake_session(cfg3, snap=_snap(phase="sleep", label="Schlaf", scene="bedroom", activity="reclined"))
        self.assertFalse(social.social_allowed(s3, cfg3, now=1700000000.0)[0])

    def test_living_controller_consumes_social_plan_modes(self):
        from datetime import datetime
        cfg = _cfg()
        ts = datetime(2026, 12, 20, 15, 0).timestamp()
        with mock.patch.object(living.config, "load_config", return_value=cfg):
            ctrl = living.LivingController("dev-plan"); ctrl.sync_from_config(); ctrl.set_avatar("mark_phillips")
            ctrl.social_plan = {"mode": "shared", "focus": "dance", "ts": ts, "source": "test"}
            act = ctrl.tick(now=ts, force=True)
            self.assertTrue(act.get("shared"))
            self.assertEqual(act.get("pair_id"), act["companion"]["pair_id"])
            self.assertIn(act["companion"].get("pair_kind"), ("dialog", "couple"))
            self.assertTrue(act["companion"].get("pair_id"))
            self.assertEqual(act.get("social_mode"), "shared")
            self.assertIsNone(ctrl.social_plan)
            ctrl.social_plan = {"mode": "parallel", "focus": "relax", "ts": ts + 100, "source": "test"}
            act2 = ctrl.tick(now=ts + 100, force=True)
            self.assertFalse(act2.get("shared"))
            self.assertEqual(act2.get("social_mode"), "parallel")
            ctrl.social_plan = {"mode": "rest", "focus": "quiet", "ts": ts + 200, "source": "test"}
            act3 = ctrl.tick(now=ts + 200, force=True)
            self.assertFalse(act3.get("shared"))
            self.assertGreaterEqual(float(act3.get("hold_s") or 0), 45.0)
            self.assertEqual(act3.get("scene"), act2.get("scene"))
            self.assertNotEqual(act3.get("scene"), "studio")
            self.assertEqual(act3.get("social_mode"), "rest")
            ctrl.social_plan = {"mode": "withdraw", "focus": "quiet", "ts": ts + 300, "source": "test"}
            act4 = ctrl.tick(now=ts + 300, force=True)
            self.assertFalse(act4.get("shared"))
            self.assertEqual(act4.get("scene"), act3.get("scene"))
            self.assertEqual(act4.get("social_mode"), "withdraw")

    def test_initiative_prompt_and_fallback_include_user_and_memories(self):
        cfg = _cfg(); cfg["proactive"]["use_llm"] = True
        ctx = {"scene": "sofa", "scene_label": "Sofa", "phase": "leisure", "phase_label": "Freizeit",
               "daypart": "Abend", "include_user": True, "user_present": True, "user_name": "Marco"}
        rel = duo.default_relationship("mark_phillips", "colten_derozen", cfg, now=1.0)
        duo.record_shared_activity(rel, {"id": "pair_dance_01", "name": "Gemeinsamer Tanz 1", "scene": "living"}, now=10.0)
        msgs = social.build_initiative_prompt(cfg, speaker_avatar="mark_phillips", listener_avatar="colten_derozen",
                                              plan={"mode": "shared", "focus": "relax"}, context=ctx, rel=rel,
                                              mood_s={"mood": "happy"}, recent_lines=[])
        self.assertIn("Marco", msgs[1]["content"])
        self.assertIn("Gemeinsamer Tanz 1", msgs[1]["content"])
        self.assertIn("Initiative", msgs[1]["content"])
        with mock.patch.object(social.llm_client, "complete_chat", side_effect=social.LLMError("offline")):
            line, src = asyncio.run(social.generate_initiative_line(cfg, speaker_avatar="mark_phillips", listener_avatar="colten_derozen",
                                                                    plan={"mode": "withdraw", "focus": "quiet"}, context=ctx,
                                                                    rel=rel, mood_s={"mood": "happy"}, recent_lines=[],
                                                                    rng=random.Random(2)))
        self.assertTrue(line)
        self.assertEqual(src, "fallback")
        self.assertTrue(any(k in line.lower() for k in ("zurück", "ruhige", "pause", "für mich")))


class SocialIntegrationContractTests(unittest.TestCase):
    def test_ui_settings_client_handlers_and_copy_consistency(self):
        html = (ROOT / "web/index.html").read_text(encoding="utf-8")
        self.assertEqual(html, (ROOT / "web/static/index.html").read_text(encoding="utf-8"))
        for el in ("livingSocialLifeSwitch", "livingSocialActivity", "livingSocialIncludeUserSwitch",
                   "livingSocialStatus", "livingSocialLog"):
            self.assertIn(f'id="{el}"', html)
        for opt in ('value="calm"', 'value="balanced"', 'value="lively"'):
            self.assertIn(opt, html)
        app = (ROOT / "web/app.js").read_text(encoding="utf-8")
        self.assertEqual(app, (ROOT / "web/static/app.js").read_text(encoding="utf-8"))
        for tok in ("case 'social_state': onSocialState(msg); break;", "case 'social_event': onSocialEvent(msg); break;",
                    "function onSocialState(msg)", "function renderSocialUI()", "social_life: next", "social_activity: level",
                    "social_include_user: next", "livingSocialLifeSwitch.disabled = !State.living.companion || State.isPrivate",
                    "socialState: State.social.state || null", "socialFeed:"):
            self.assertIn(tok, app)
        css = (ROOT / "web/styles.css").read_text(encoding="utf-8")
        self.assertEqual(css, (ROOT / "web/static/styles.css").read_text(encoding="utf-8"))
        self.assertIn(".living-social-log", css)
        self.assertIn(".living-social-line.is-activity", css)

    def test_orchestrator_main_and_build_contracts(self):
        orch = (ROOT / "app/orchestrator.py").read_text(encoding="utf-8")
        main = (ROOT / "app/main.py").read_text(encoding="utf-8")
        for tok in ("social.mark_presence_start(self, cfg)", "async def maybe_social_life",
                    "def cancel_social", "await social.decide_social_plan", "social.run_social_initiative",
                    "social.build_return_greeting", "social.note_user_present(self, cfg_now",
                    "def _start_proactive_text", "await self.send_social_state()",
                    "\"social\": social.public_state(self, cfg"):
            self.assertIn(tok, orch)
        for tok in ("from . import __version__, config, cylinder, db, duo, emotions, groq_cloud, jannik, living as living_mod, security, social",
                    "await session.maybe_social_life()", "await conn.session.maybe_social_life()",
                    "social_state = social.public_state", "await sess.send_social_state()"):
            self.assertIn(tok, main)
        from app import config as app_config
        self.assertEqual(app_config.WEB_BUILD, "mateo-v90")
        self.assertIn("var CLIENT_BUILD = 'mateo-v90';", (ROOT / "web/app.js").read_text(encoding="utf-8"))
        self.assertIn('content="mateo-v90"', (ROOT / "web/index.html").read_text(encoding="utf-8"))
        sw = (ROOT / "web/sw.js").read_text(encoding="utf-8")
        self.assertIn("var VERSION = 'mateo-v90';", sw)
        for tok in ("/static/app.js?v=89", "/static/avatar3d.js?v=50", "/static/avatar3d_companion.js?v=20",
                    "/static/styles.css?v=55"):
            self.assertIn(tok, (ROOT / "web/index.html").read_text(encoding="utf-8"))
            self.assertIn(tok, sw)

    def test_v59_seating_grounding_contracts(self):
        js = (ROOT / "web/static/avatar3d.js").read_text(encoding="utf-8")
        comp = (ROOT / "web/static/avatar3d_companion.js").read_text(encoding="utf-8")
        for tok in ("buttIndices", "thighIndices", "backIndices", "lowerIndices",
                    "minYOf(butt)", "top - sink", "bed_edge", "bed_hang", "bed_floor",
                    "contactH = torso.concat(butt)", "SEAT_YAW", "SEAT_BACKREST",
                    "client._pairPoseActive ? 0 : (SEAT_YAW[name] || 0)",
                    "setDebugPaused", "debugPose"):
            self.assertIn(tok, js)
        # Seat placement anchors the full contact set (buttocks + thighs) on the cushion.
        # Residual soft-cushion penetration is corrected by a strictly bounded lift
        # (<= 55 mm) and dangling feet by a bounded floor correction (<= 110 mm),
        # never by an unbounded pelvis lift that hides collisions (v72 quality fix).
        seat = js[js.index("if (pose === 'seat' || pose === 'folded') {"):js.index("} else if (pose === 'sofa_lie') {")]
        self.assertIn("this.root.position.y = (top - sink) - by;", seat)
        self.assertIn("contactSet =", seat)
        self.assertIn("var liftSeat = Math.min(0.035, w.depth - 0.005);", seat)
        self.assertIn("this.root.position.y += liftSeat;", seat)
        self.assertIn("this.root.position.y += Math.min(0.11, pen.floor.depth + 0.003);", seat)
        self.assertNotIn("this.root.position.y = 0.44", seat)
        for tok in ("_groundCompanionPose", "comp.buttIndices", "comp.backIndices",
                    "comp._seatFoldCache", "contactH = torso.concat(butt)", "bed_hang", "bed_floor",
                    "comp.root.position.y = (top - sink) - by;"):
            self.assertIn(tok, comp)
        # Pair roles keep their authored relative orientation; solo yaw corrections are skipped for pairs.
        self.assertIn("this._pairPoseActive = !!((this.duo && this.duo.pairId)", js)
        self.assertIn("this._pairPoseActive = !!(this.duo && this.duo.pairId)", comp)


if __name__ == "__main__":
    unittest.main()

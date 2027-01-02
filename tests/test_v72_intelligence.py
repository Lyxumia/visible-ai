"""v72 contracts: individual personas, layered persistent memory, evolving social
relationships, quiet/observe intent, optional allowlist-only Home Assistant and
the hardware-independent MATEO VIEW presentation mode. All fixtures are local."""
from __future__ import annotations

import asyncio
import copy
import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

if not os.environ.get("VISIBLE_DATA"):
    os.environ["VISIBLE_DATA"] = tempfile.mkdtemp(prefix="v72_intelligence_test_")

from app import config, db, duo, homeassistant, living, memory, orchestrator, personas, social

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
AVATARS = ("mateo", "jannik_schumann", "mark_phillips", "colten_derozen",
           "anton_drieger", "ian_francis", "johnny_schwarz", "matthias_schweighoefer",
           "sun_jian_qi", "lorenz_walter", "mateo_mateo")


class PersonaTests(unittest.TestCase):
    def test_all_personas_have_distinct_rich_profiles_and_mateo_identity_is_preserved(self):
        cfg = config.load_config()
        sigs = {}
        for aid in AVATARS:
            b = personas.behavior_profile(cfg, aid)
            self.assertTrue(b["name"])
            self.assertTrue(b["traits"])
            self.assertTrue(b["humor"], aid)
            self.assertTrue(b["hobbies"], aid)
            self.assertTrue(b["interests"], aid)
            self.assertTrue(b["social_habits"], aid)
            self.assertTrue(b["daily_rhythm"].get("chronotype"), aid)
            self.assertTrue(b["favorite_activities"], aid)
            for ev in ("joy", "stress", "tease", "conflict", "comfort"):
                self.assertTrue(b["emotional_reactions"].get(ev), (aid, ev))
            sig = json.dumps({k: b[k] for k in ("humor", "hobbies", "interests", "social_habits",
                                                  "daily_rhythm", "favorite_activities", "emotional_reactions")},
                             sort_keys=True, ensure_ascii=False)
            sigs[aid] = sig
        self.assertEqual(len(set(sigs.values())), len(AVATARS), "every avatar must have a distinct v72 profile")
        # Mateo's established identity, voice, greeting and traits are untouched.
        mateo = config.DEFAULT_CONFIG["avatar_personas"]["mateo"]
        self.assertEqual(mateo["traits"], "warm, humorvoll, charmant, verspielt, liebevoll")
        self.assertEqual(mateo["voice"], "piper:de_DE-thorsten-medium")
        self.assertEqual(mateo["voice_es"], "piper:es_ES-sharvard-medium")
        self.assertTrue(mateo["greeting"].startswith("Hallo! Da bist du ja."))
        self.assertEqual(config.persona_for(cfg, "mateo")["name"], "Mateo")

    def test_profiles_change_prompts_living_preferences_and_fallbacks(self):
        cfg = config.load_config()
        prompts = {aid: personas.prompt_block(cfg, aid) for aid in AVATARS}
        self.assertEqual(len(set(prompts.values())), len(AVATARS))
        self.assertIn("Humor", prompts["colten_derozen"])
        self.assertIn("Hobbys", prompts["jannik_schumann"])
        prof_mark = living.profile_for("mark_phillips", cfg)
        prof_colten = living.profile_for("colten_derozen", cfg)
        self.assertIn("persona_humor", prof_mark)
        self.assertIn("persona_daily_rhythm", prof_colten)
        self.assertEqual(prof_colten["persona_daily_rhythm"]["chronotype"], "late")
        # Deterministic fallback lines differ by persona even without an LLM.
        import random
        lines = {aid: personas.fallback_line(cfg, aid, "tease", [], random.Random(1)) for aid in AVATARS}
        self.assertEqual(len(set(lines.values())), len(AVATARS))
        # Compact prompt remains within the local CPU prompt budget and carries persona flavour.
        cfg2 = copy.deepcopy(cfg); cfg2["active_avatar"] = "colten_derozen"; cfg2["personality"].update(cfg2["avatar_personas"]["colten_derozen"])
        p = orchestrator.build_static_system_prompt(cfg2, use_memory=False, avatar="colten_derozen")
        self.assertLess(len(p), 1700)
        self.assertTrue("Persönlichkeit:" in p)

    def test_living_activity_scoring_uses_persona_favourites(self):
        cfg = config.load_config()
        catalog = {a["id"]: a for a in living._public_catalog().values()}
        block = {"phase": "leisure", "label": "Freizeit", "scene": "living"}
        from datetime import datetime
        now = datetime(2026, 12, 22, 14, 0)
        dance = catalog.get("dance_groove")
        self.assertIsNotNone(dance)
        s_colten = living._score_activity(dance, block, living.profile_for("colten_derozen", cfg), "colten_derozen", [], now)
        s_mark = living._score_activity(dance, block, living.profile_for("mark_phillips", cfg), "mark_phillips", [], now)
        self.assertGreater(s_colten, s_mark)


class MemoryLayerTests(unittest.TestCase):
    def setUp(self):
        db.clear_memories()
        db.set_active_profile("marco")
        db.set_active_avatar("")
        for key in list(db._connect().execute("SELECT key FROM learning_state WHERE key LIKE 'data:memory_habit_%'").fetchall()):
            db.set_state(key["key"], "")

    def tearDown(self):
        db.clear_memories()
        db.set_active_profile("marco")
        db.set_active_avatar("")

    def test_contradiction_supersedes_old_fact_without_losing_history(self):
        old = db.add_memory("Der Nutzer wohnt in Esslingen.", "person", 4, False, "test")
        time.sleep(0.01)
        new = db.add_memory("Der Nutzer wohnt in Stuttgart.", "person", 4, False, "test")
        self.assertIsNotNone(old); self.assertIsNotNone(new)
        visible = db.list_memories(limit=50, profile="marco")
        texts = [m["content"] for m in visible]
        self.assertIn("Der Nutzer wohnt in Stuttgart.", texts)
        self.assertNotIn("Der Nutzer wohnt in Esslingen.", texts)
        allrows = db.list_memories(limit=50, profile="marco", include_superseded=True)
        self.assertEqual(len([m for m in allrows if "Esslingen" in m["content"]]), 1)
        self.assertEqual(int(next(m for m in allrows if "Esslingen" in m["content"])["superseded"]), 1)
        top = db.relevant_memories("Wo wohne ich?", limit=1)
        self.assertTrue(top)
        self.assertIn("Stuttgart", top[0]["content"])
        # Unrelated note must not supersede the residence memory.
        db.add_memory("Gemerkte Info: Kaffee nur morgens.", "notiz", 3, False, "test")
        self.assertEqual(len(db.list_memories(limit=50, profile="marco")), 2)

    def test_personal_shared_recurring_memories_are_factual_and_selective(self):
        db.add_memory("Der Nutzer mag Jazz.", "vorliebe", 4, False, "test", memory_type="preference")
        m1 = memory.record_personal_event("mark_phillips", "Ich habe im Fitnessbereich trainiert.", source_ref="act1")
        m2 = memory.record_shared_event(["mark_phillips", "colten_derozen"], "Gemeinsam in der Küche gekocht.", source_ref="pair1")
        self.assertIsNotNone(m1); self.assertIsNotNone(m2)
        self.assertEqual(m1["memory_type"], "personal"); self.assertEqual(m1["actor"], "mark_phillips")
        self.assertEqual(m2["memory_type"], "shared"); self.assertIn("colten_derozen", m2["actor"])
        # Wrong number of shared actors never creates a shared memory.
        self.assertIsNone(memory.record_shared_event(["mark_phillips"], "Nur einer allein."))
        # Living action writes personal memory and shared memory only for shared actions.
        a = {"id": "k70_cook_idle", "name": "Kochen am Herd", "scene": "kitchen", "shared": False, "companion": {"id": "k70_mix_talk", "name": "Mixen", "shared": False}}
        out = memory.note_living_action(a, "mark_phillips", "colten_derozen", now=time.time())
        self.assertTrue(out["personal"])
        self.assertFalse(out["shared"])
        sole = db.list_memories(limit=50, profile="marco")
        self.assertTrue(any(m["memory_type"] == "personal" and "mark_phillips" in m["actor"] for m in sole))
        self.assertTrue(any(m["memory_type"] == "personal" and "colten_derozen" in m["actor"] for m in sole))
        pair_action = {"id": "k70_cook_talk", "name": "Gemeinsam kochen", "scene": "kitchen", "shared": True, "pair_id": "pair_wash_dishes_talk",
                       "companion": {"id": "k70_cook_talk", "name": "Gemeinsam kochen", "shared": True, "pair_id": "pair_wash_dishes_talk"}}
        out2 = memory.note_living_action(pair_action, "mark_phillips", "colten_derozen", now=time.time())
        self.assertTrue(out2["shared"])
        self.assertTrue(any(m["memory_type"] == "shared" and "Gemeinsam" in m["content"] for m in db.list_memories(limit=50, profile="marco")))
        # Recurring threshold: the same activity@room three times creates a recurring memory once.
        for i in range(3):
            memory.note_living_action({"id": "yoga_flow", "name": "Yoga", "scene": "fitness"}, "mark_phillips", now=time.time())
        rec = db.list_memories(query="Wiederkehrend", limit=20, profile="marco", memory_type="recurring")
        self.assertTrue(any("mark_phillips" in m["actor"] or "Mark" in m["content"] for m in rec))
        # Selective retrieval returns only matching memories within budget.
        ctx = memory.context_for_turn("Wo habe ich trainiert?", cfg=config.load_config(), avatar="mark_phillips", scene="fitness", activity="Yoga")
        self.assertIn("trainiert", ctx)
        self.assertNotIn("Wohnzimmer", ctx)
        self.assertLessEqual(len(ctx), 650)
        cfg_off = copy.deepcopy(config.load_config()); cfg_off["memory"]["selective_recall"] = False
        self.assertEqual(memory.context_for_turn("trainiert", cfg=cfg_off), "")

    def test_memory_edit_delete_and_layers_overview(self):
        m = db.add_memory("Der Nutzer mag Tee.", "vorliebe", 3, False, "test", memory_type="preference")
        self.assertIsNotNone(m)
        edited = memory.edit_memory(m["id"], {"content": "Der Nutzer mag grünen Tee.", "importance": 5, "memory_type": "preference"})
        self.assertEqual(edited["content"], "Der Nutzer mag grünen Tee.")
        self.assertEqual(edited["importance"], 5)
        ov = memory.memory_overview(profile="marco")
        self.assertGreaterEqual(ov["layers"]["long_term"], 1)
        self.assertIn("preference", ov["layers"]["by_type"])
        self.assertTrue(memory.delete_memory(m["id"]))
        self.assertNotIn(m["id"], [x["id"] for x in db.list_memories(limit=50, profile="marco")])


class SocialPersonaV72Tests(unittest.TestCase):
    def setUp(self):
        db.set_active_profile("marco"); db.set_active_avatar("")

    def test_relationship_dimensions_grow_from_real_interactions_only(self):
        cfg = config.load_config()
        rel = duo.default_relationship("mark_phillips", "colten_derozen", cfg, now=10.0)
        for key in ("friendship", "trust", "humor_sync", "teases", "disagreements", "supports", "appointments"):
            self.assertIn(key, rel)
        before = {k: rel[k] for k in ("friendship", "trust", "humor_sync")}
        duo.update_relationship(rel, "turn", speaker="colten_derozen", text="Na klar, typisch du wieder, haha!", now=20.0)
        self.assertGreater(rel["humor_sync"], before["humor_sync"])
        self.assertGreaterEqual(rel["teases"], 1)
        duo.update_relationship(rel, "turn", speaker="mark_phillips", text="Keine Sorge, ich bin da und verstehe dich.", now=30.0)
        self.assertGreaterEqual(rel["supports"], 1)
        self.assertGreater(rel["trust"], before["trust"])
        duo.update_relationship(rel, "turn", speaker="colten_derozen", text="Nein, so stimmt das nicht.", now=40.0)
        self.assertGreaterEqual(rel["disagreements"], 1)
        duo.update_relationship(rel, "activity", kind="dialog", activity={"id": "a2_paargespraech_01", "name": "Paargespräch", "scene": "living"}, now=50.0)
        self.assertTrue(rel["shared_activity_log"])
        self.assertIsNotNone(duo.note_appointment(rel, "Lass uns später zusammen kochen.", {"scene": "kitchen"}, now=60.0))
        self.assertTrue(any("kochen" in a["text"] for a in rel["appointments"]))
        self.assertIsNone(duo.note_appointment(rel, "Das Wetter ist schön.", {}, now=61.0))

    def test_prompts_carry_persona_and_relationship_context(self):
        cfg = config.load_config()
        rel = duo.default_relationship("colten_derozen", "jannik_schumann", cfg, now=1.0)
        rel["friendship"] = 0.72; rel["trust"] = 0.8; rel["humor_sync"] = 0.64
        duo.add_shared_memory(rel, "Gemeinsam Musik gehört.", "activity", now=2.0)
        ctx = {"scene": "kitchen", "scene_label": "Küche", "phase": "household", "phase_label": "Haushalt",
               "activity_id": "k70_cook_idle", "activity_name": "Kochen", "daypart": "Tag", "user_mode": "observe"}
        msgs = duo.build_conversation_prompt(cfg, speaker_avatar="colten_derozen", listener_avatar="jannik_schumann",
                                             context=ctx, rel=rel,
                                             mood_s={"avatar": "colten_derozen", "mood": "playful"},
                                             mood_l={"avatar": "jannik_schumann", "mood": "happy"},
                                             recent_lines=[], goal="joke")
        self.assertIn("Humor", msgs[0]["content"])
        self.assertIn("Individuelle Eigenheiten", msgs[0]["content"])
        self.assertIn("Freundschaft", msgs[1]["content"])
        self.assertIn("Humor-Sync", msgs[1]["content"])
        self.assertIn("beobachtet", msgs[1]["content"])
        self.assertIn("Gemeinsam Musik", msgs[1]["content"])

    def test_quiet_and_observe_intent_suppresses_autonomous_chatter(self):
        self.assertEqual(social.classify_user_message("Bitte seid ruhig, ich möchte meine Ruhe."), "quiet")
        self.assertEqual(social.classify_user_message("Schaut mal zu, ich beobachte euch nur."), "observe")
        self.assertEqual(social.classify_user_message("Hallo Colten, wie geht es dir?"), "present")
        cfg = config.load_config()
        cfg["living"]["mode"] = "living"; cfg["living"]["companion"] = "colten_derozen"; cfg["living"]["social_life"] = True
        class _S:
            private_mode = False
            client_context = {"scene": "living"}
            last_interaction = time.time()
            living = mock.Mock()
            user_quiet_until = 0.0; user_observe_until = 0.0
        s = _S(); s.living.snapshot.return_value = {"current": {"phase": "leisure", "scene": "living"}}
        ctx = social.social_context(s, cfg, now=time.time())
        self.assertTrue(ctx["include_user"])
        s.user_quiet_until = time.time() + 120
        self.assertFalse(social.social_allowed(s, cfg)[0])
        ok, _ = duo.conversation_allowed(s, cfg)
        self.assertFalse(ok)
        ctx2 = social.social_context(s, cfg, now=time.time())
        self.assertEqual(ctx2["user_mode"], "quiet"); self.assertFalse(ctx2["include_user"])
        s.user_quiet_until = 0.0; s.user_observe_until = time.time() + 120
        ctx3 = social.social_context(s, cfg, now=time.time())
        self.assertEqual(ctx3["user_mode"], "observe"); self.assertFalse(ctx3["include_user"])
        self.assertIn("classify_user_message", (ROOT / "app/orchestrator.py").read_text(encoding="utf-8"))


class HomeAssistantV72Tests(unittest.TestCase):
    def setUp(self):
        self.cfg = copy.deepcopy(config.load_config())

    def test_defaults_disabled_and_allowlist_rejects_safety_domains(self):
        self.assertFalse(config.DEFAULT_CONFIG["home_assistant"]["enabled"])
        self.assertFalse(config.DEFAULT_CONFIG["home_assistant"]["allow_control"])
        with self.assertRaises(ValueError):
            homeassistant.validate_config_section({"allowed_entities": ["lock.front_door"]})
        with self.assertRaises(ValueError):
            homeassistant.validate_config_section({"allowed_entities": ["alarm_control_panel.home"]})
        with self.assertRaises(ValueError):
            homeassistant.validate_config_section({"allowed_entities": ["camera.garden"]})
        with self.assertRaises(ValueError):
            homeassistant.validate_config_section({"allowed_entities": ["cover.garage"]})
        with self.assertRaises(ValueError):
            homeassistant.validate_config_section({"allowed_entities": ["light.wohnzimmer"], "allowed_actions": ["unlock"]})
        clean = homeassistant.validate_config_section({"allowed_entities": [" Light.Wohnzimmer ", "sensor.temperatur"]})
        self.assertEqual(clean["home_assistant"]["allowed_entities"], ["light.wohnzimmer", "sensor.temperatur"])

    def test_only_approved_entities_are_read_and_controlled(self):
        ha_cfg = {"enabled": True, "url": "http://ha.invalid:8123", "token": "secret-token-xyz",
                  "allow_control": True, "allowed_entities": ["light.wohnzimmer", "sensor.temperatur", "weather.home"],
                  "allowed_actions": ["turn_on", "turn_off"]}
        self.cfg["home_assistant"] = ha_cfg
        self.cfg["living"]["home_assistant"] = {"enabled": True, "allowed_entities": ["light.wohnzimmer"],
                                                "weather_entity": "weather.home"}
        raw = [
            {"entity_id": "light.wohnzimmer", "state": "off", "attributes": {"friendly_name": "Wohnzimmerlicht"}},
            {"entity_id": "light.geheim", "state": "on", "attributes": {"friendly_name": "Geheim"}},
            {"entity_id": "sensor.temperatur", "state": "21.5", "attributes": {"unit_of_measurement": "°C", "friendly_name": "Temperatur"}},
            {"entity_id": "weather.home", "state": "sunny", "attributes": {"temperature": 22, "humidity": 45}},
            {"entity_id": "lock.tuer", "state": "locked", "attributes": {"friendly_name": "Tür"}},
            {"entity_id": "camera.hof", "state": "idle", "attributes": {}},
        ]
        with mock.patch.object(config, "load_config", return_value=self.cfg), \
             mock.patch.object(homeassistant.home_assistant, "raw_states", new=mock.AsyncMock(return_value=raw)):
            states = asyncio.run(homeassistant.home_assistant.states(force=True))
            ids = [s["entity_id"] for s in states]
            self.assertEqual(set(ids), {"light.wohnzimmer", "sensor.temperatur", "weather.home"})
            self.assertEqual(homeassistant.home_assistant.controllable_entities(self.cfg), ["light.wohnzimmer"])
            ctx = asyncio.run(homeassistant.home_assistant.context_for_query("Wie ist das Wetter und wie warm ist es?", self.cfg))
            self.assertIn("weather.home", ctx)
            self.assertIn("sensor.temperatur", ctx)
            self.assertNotIn("lock.tuer", ctx)
            self.assertNotIn("secret-token-xyz", ctx)
            # Voice command on approved room light works; unapproved room/lock never.
            class _Resp:
                status_code = 200
                def json(self): return {}
            calls = []
            class _Client:
                def __init__(self, *a, **k): pass
                async def __aenter__(self): return self
                async def __aexit__(self, *a): pass
                async def post(self, url, headers=None, json=None):
                    calls.append((url, json, headers.get("Authorization") if headers else ""))
                    return _Resp()
            with mock.patch.object(homeassistant.httpx, "AsyncClient", _Client):
                res = asyncio.run(homeassistant.home_assistant.handle_voice_command("Schalte das Wohnzimmerlicht aus."))
                self.assertTrue(res and res["ok"], res)
                self.assertEqual(calls[-1][0], "http://ha.invalid:8123/api/services/light/turn_off")
                self.assertEqual(calls[-1][1]["entity_id"], "light.wohnzimmer")
                bad = asyncio.run(homeassistant.home_assistant.handle_voice_command("Öffne die Haustür."))
                self.assertIsNone(bad)
                den = asyncio.run(homeassistant.home_assistant.call_service("lock.tuer", "turn_on"))
                self.assertFalse(den["ok"]); self.assertEqual(den["error"], "forbidden_entity")
                unap = asyncio.run(homeassistant.home_assistant.call_service("light.geheim", "turn_on"))
                self.assertFalse(unap["ok"]); self.assertEqual(unap["error"], "not_approved")
                forest = asyncio.run(homeassistant.home_assistant.call_service("light.wohnzimmer", "open_cover"))
                self.assertFalse(forest["ok"]); self.assertEqual(forest["error"], "action_not_allowed")
        # Disabled integration reads nothing and controls nothing.
        self.cfg["home_assistant"]["enabled"] = False
        with mock.patch.object(config, "load_config", return_value=self.cfg):
            self.assertEqual(homeassistant.home_assistant.controllable_entities(self.cfg), [])
            res = asyncio.run(homeassistant.home_assistant.call_service("light.wohnzimmer", "turn_on"))
            self.assertFalse(res["ok"])

    def test_ha_admin_config_validation_and_voice_tool_are_wired(self):
        main = (ROOT / "app/main.py").read_text(encoding="utf-8")
        self.assertIn("validate_config_section", main)
        self.assertIn("entities_for_setup", main)
        tools = (ROOT / "app/tools.py").read_text(encoding="utf-8")
        self.assertIn("handle_voice_command", tools)
        admin_html = (ROOT / "web/admin.html").read_text(encoding="utf-8")
        self.assertIn("ha-allowed-entities", admin_html)
        self.assertIn("ha-weather-entity", admin_html)
        admin_js = (ROOT / "web/admin.js").read_text(encoding="utf-8")
        self.assertIn("allowed_entities", admin_js)
        self.assertEqual(admin_js, (ROOT / "web/static/admin.js").read_text(encoding="utf-8"))
        self.assertEqual(admin_html, (ROOT / "web/static/admin.html").read_text(encoding="utf-8"))


class PresentationAndVoiceContractsTests(unittest.TestCase):
    def test_mateo_view_presentation_mode_is_hardware_independent_and_uses_existing_state(self):
        app = (ROOT / "web/app.js").read_text(encoding="utf-8")
        apt = (ROOT / "web/static/avatar3d_apartment.js").read_text(encoding="utf-8")
        html = (ROOT / "web/index.html").read_text(encoding="utf-8")
        css = (ROOT / "web/styles.css").read_text(encoding="utf-8")
        for tok in ("presentationMode", "applyPresentationMode", "setPresentationMode", "mateoView",
                    "presentationSwitch", "presentationBackground", "mateoViewExit"):
            self.assertIn(tok, app, tok)
        for tok in ("setPresentationMode", "presentationMode", "mode: 'presentation'", "presentationDesired(this, pb0"):
            self.assertIn(tok, apt, tok)
        self.assertIn('id="presentationSwitch"', html)
        self.assertIn('id="mateoViewExit"', html)
        self.assertIn("body.mateo-view", css)
        self.assertIn("mateo-view-bg-black", css)
        self.assertIn("mateo-view-bg-soft", css)
        self.assertEqual(html, (ROOT / "web/static/index.html").read_text(encoding="utf-8"))
        self.assertEqual(css, (ROOT / "web/static/styles.css").read_text(encoding="utf-8"))

    def test_keepalive_fix_and_memory_client_contracts(self):
        main = (ROOT / "app/main.py").read_text(encoding="utf-8")
        self.assertIn("ws_ping_interval=30, ws_ping_timeout=90", main)
        self.assertIn("/api/client/memories", main)
        self.assertIn("/api/client/apartment", main)
        self.assertIn("memory_overview", main)
        app = (ROOT / "web/app.js").read_text(encoding="utf-8")
        self.assertIn("setApartmentMode", app)
        self.assertIn("presentationMode: !!settings.presentationMode", app)
        # v72 build / cache tokens
        self.assertIn('content="mateo-v91"', (ROOT / "web/index.html").read_text(encoding="utf-8"))
        sw = (ROOT / "web/sw.js").read_text(encoding="utf-8")
        self.assertIn("var VERSION = 'mateo-v91';", sw)
        self.assertIn("/static/app.js?v=89", sw)
        self.assertIn("/static/styles.css?v=55", sw)
        self.assertIn("/static/avatar3d_apartment.js?v=12", sw)
        self.assertEqual(app, (ROOT / "web/static/app.js").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()

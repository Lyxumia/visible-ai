"""Living Mode: autonomous day plans, personalities, playlists, music, shared moments, HA context."""
from __future__ import annotations

import asyncio
import copy
import json
import random
import tempfile
import time
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from app import config, db, jannik, living

ROOT = Path(__file__).resolve().parent.parent
AVATARS = ("mark_phillips", "colten_derozen", "anton_drieger", "jannik_schumann",
           "ian_francis", "johnny_schwarz", "matthias_schweighoefer",
           "sun_jian_qi", "lorenz_walter", "mateo_mateo")


class LivingCatalogTests(unittest.TestCase):
    def test_all_ten_avatars_have_individual_profiles_and_full_day_plans(self):
        cfg = config.load_config()
        profiles = {}
        for aid in AVATARS:
            prof = living.profile_for(aid, cfg)
            self.assertTrue(prof.get("chronotype"))
            self.assertGreater(float(prof.get("energy")), 0)
            self.assertTrue(prof.get("category_bias"))
            profiles[aid] = (prof.get("chronotype"), prof.get("energy"), prof.get("favorite_activity"))
            plan = living.day_plan(aid, cfg)
            phases = {b["phase"] for b in plan}
            for required in ("wakeup", "hygiene", "breakfast", "sport", "wellness", "leisure", "relaxation", "wind_down", "sleep"):
                self.assertIn(required, phases, aid)
            self.assertEqual(len(plan), 14, aid)
            # Every activity in every block exists, is public, and carries scene metadata.
            catalog = {a["id"]: a for a in jannik.effective_activities()}
            for block in plan:
                self.assertTrue(block["activities"], (aid, block["phase"]))
                for activity_id in block["activities"]:
                    self.assertIn(activity_id, catalog)
                    self.assertFalse(catalog[activity_id]["private"])
        self.assertGreater(len(set(profiles.values())), 5)
        self.assertNotEqual(living.day_plan("mark_phillips", cfg)[0]["start"], living.day_plan("colten_derozen", cfg)[0]["start"])

    def test_activity_choice_is_personality_weighted_and_not_a_rigid_loop(self):
        cfg = config.load_config()
        block = {"phase": "leisure", "label": "Freizeit", "scene": "living", "outfit": "alltag",
                 "activities": living.PHASE_POOLS["leisure"], "start_min": 600, "end_min": 900,
                 "start": "10:00", "end": "15:00"}
        now = datetime(2026, 12, 20, 14, 0)
        counts = {aid: {} for aid in ("colten_derozen", "mark_phillips", "jannik_schumann")}
        for aid in counts:
            history = []
            picks = []
            for i in range(40):
                rng = random.Random(1000 + i * 17 + sum(ord(c) for c in aid))
                chosen, _ = living.choose_activity(aid, block, cfg, now, history=history, rng=rng)
                self.assertFalse(chosen["private"])
                self.assertNotEqual(chosen["id"], history[-1] if history else None, "immediate repeat")
                history.append(chosen["id"])
                picks.append(chosen["id"])
                counts[aid][chosen["id"]] = counts[aid].get(chosen["id"], 0) + 1
            self.assertGreater(len(set(picks)), 5, aid)
            self.assertLess(max(counts[aid].values()) / len(picks), 0.6, aid)
        self.assertGreater(counts["colten_derozen"].get("dance_groove", 0), counts["mark_phillips"].get("dance_groove", 0))
        # No three identical picks in a row anywhere.
        for aid in counts:
            history = []
            for i in range(30):
                chosen, _ = living.choose_activity(aid, block, cfg, now, history=history, rng=random.Random(i + 3))
                history.append(chosen["id"])
            for i in range(2, len(history)):
                self.assertFalse(history[i] == history[i - 1] == history[i - 2], (aid, history))

    def test_custom_playlist_schedule_and_music_playlist(self):
        cfg = config.load_config()
        cfg["living"]["playlists"] = {"mark_phillips": ["yoga_flow", "stretch_flow"]}
        block = {"phase": "leisure", "label": "Freizeit", "scene": "living", "outfit": "alltag",
                 "activities": living.PHASE_POOLS["leisure"], "start_min": 0, "end_min": 1440,
                 "start": "00:00", "end": "24:00"}
        chosen, _ = living.choose_activity("mark_phillips", block, cfg, datetime(2026, 12, 20, 12, 0),
                                           history=[], rng=random.Random(1))
        self.assertIn(chosen["id"], {"yoga_flow", "stretch_flow"})
        # Custom schedule overrides the generated day and rejects private IDs.
        raw = [{"start": "08:00", "end": "09:00", "phase": "breakfast", "label": "Brunch",
                "activities": ["ls_talk2_03", "private_01"], "scene": "living", "outfit": "alltag"},
               {"start": "22:00", "end": "07:00", "phase": "sleep", "label": "Schlaf",
                "activities": ["reclined"], "scene": "bedroom", "outfit": "alltag"}]
        cfg2 = config.load_config()
        living.apply_living_update({"avatar": "mark_phillips", "schedule": raw}, cfg2)
        plan = living.day_plan("mark_phillips", config.load_config())
        self.assertEqual(plan[0]["label"], "Brunch")
        self.assertEqual(plan[0]["activities"], ["ls_talk2_03"])
        self.assertEqual(plan[1]["start"], "22:00")
        # Private/invalid playlist entries raise and do not persist.
        with self.assertRaises(ValueError):
            living.apply_living_update({"avatar": "mark_phillips", "playlist": ["yoga_flow", "private_01"]})
        with self.assertRaises(ValueError):
            living.apply_living_update({"avatar": "mark_phillips", "music_playlist": ["bad_shower"]})
        living.apply_living_update({"avatar": "mark_phillips", "playlist": ["yoga_flow", "stretch_flow"]}, config.load_config())
        living.apply_living_update({"avatar": "mark_phillips", "music_playlist": ["dance_groove", "koya_dance_02"]}, config.load_config())
        self.assertEqual(living.living_config(config.load_config())["playlists"]["mark_phillips:music"],
                         ["dance_groove", "koya_dance_02"])

    def test_controller_modes_manual_override_pause_and_music(self):
        cfg = config.load_config()
        ctrl = living.LivingController("dev-test")
        self.assertEqual(ctrl.mode, "manual")
        self.assertIsNone(ctrl.tick(now=1000))
        ctrl.set_mode("living", now=1000)
        self.assertEqual(ctrl.mode, "living")
        # Force a daytime block for deterministic action selection.
        day = datetime(2026, 12, 20, 14, 0)
        ts = day.timestamp()
        action = ctrl.tick(now=ts, force=True)
        self.assertIsNotNone(action)
        self.assertEqual(action["type"], "living_action")
        self.assertFalse(action["private_safe"] is False)
        self.assertIn(action["scene"], {"living", "sofa", "studio", "bedroom", "fitness", "bathroom", "kitchen", "study", "sauna"})
        self.assertTrue(action["clip"])
        # Repeated ticks before end do not produce a new action (no rapid loop).
        self.assertIsNone(ctrl.tick(now=ts + 0.2))
        # Manual intervention pauses autonomous decisions until the grace period ends.
        ctrl.note_manual(now=ts + 0.3, activity="stand")
        self.assertIsNone(ctrl.tick(now=ts + 0.4, force=True))
        self.assertIsNotNone(ctrl.tick(now=ts + 0.3 + 30, force=True))
        # Pause stops actions, resume continues.
        ctrl.set_mode("paused", now=ts + 100)
        self.assertIsNone(ctrl.tick(now=ts + 101, force=True))
        ctrl.set_mode("living", now=ts + 102)
        self.assertIsNotNone(ctrl.tick(now=ts + 103, force=True))
        # Music mode uses dance clips and carries bpm/music metadata.
        ctrl.set_music(True, now=ts + 200)
        act = ctrl.tick(now=ts + 201, force=True)
        self.assertTrue(act["music"])
        self.assertEqual(act["phase"], "music")
        self.assertIn(act["id"], living.DEFAULT_MUSIC_PLAYLIST)
        self.assertGreater(act["bpm"], 60)
        # Manual mode stops everything.
        ctrl.set_mode("manual", now=ts + 300)
        self.assertIsNone(ctrl.tick(now=ts + 301, force=True))

    def test_home_assistant_context_and_shared_companion(self):
        cfg = config.load_config()
        cfg["home_assistant"] = {**cfg.get("home_assistant", {}), "enabled": True}
        cfg["living"]["home_assistant"] = {"enabled": True, "presence_entities": ["person.marco"],
                                           "light_entities": ["light.living"]}
        states = [
            {"entity_id": "person.marco", "state": "not_home", "attributes": {}},
            {"entity_id": "light.living", "state": "off", "attributes": {}},
        ]
        with patch("app.homeassistant.home_assistant.states", new=unittest.mock.AsyncMock(return_value=states)):
            ctx = asyncio.run(living.home_context(cfg))
        self.assertTrue(ctx["enabled"] and ctx["connected"])
        self.assertEqual(ctx["presence"], "away")
        self.assertTrue(ctx["dark"])
        # Away context shifts a leisure block to calm activities.
        block = {"phase": "leisure", "label": "Freizeit", "scene": "living", "outfit": "alltag",
                 "activities": living.PHASE_POOLS["leisure"], "start_min": 0, "end_min": 1440,
                 "start": "00:00", "end": "24:00"}
        chosen, _ = living.choose_activity("colten_derozen", block, cfg, datetime(2026, 12, 20, 15, 0),
                                           history=[], ha=ctx, rng=random.Random(5))
        self.assertIn(chosen["id"], living.PHASE_POOLS["quiet"])
        # Companion: shared activity chosen sometimes and described with matching companion metadata.
        ctrl = living.LivingController("dev-shared")
        cfg3 = config.load_config()
        cfg3["living"]["companion"] = "colten_derozen"
        cfg3["living"]["mode"] = "living"
        config.save_config(cfg3)
        ctrl.sync_from_config()
        act = ctrl.tick(now=datetime(2026, 12, 20, 10, 30).timestamp(), force=True)
        self.assertIsNotNone(act)
        self.assertEqual(ctrl.snapshot()["companion"], "colten_derozen")
        comps = ctrl.snapshot()["companions"]
        self.assertTrue(any(c["id"] == "colten_derozen" and c["shared"] for c in comps))
        self.assertGreaterEqual(len(comps), 8)
        # Force the shared branch and verify the companion action matches the active clip.
        class _ZeroRng(random.Random):
            def random(self):
                return 0.0
        shared_act, shared = living.choose_activity(
            "mark_phillips", {"phase": "leisure", "label": "Freizeit", "scene": "living", "outfit": "alltag",
                              "activities": living.PHASE_POOLS["leisure"], "start_min": 0, "end_min": 1440,
                              "start": "00:00", "end": "24:00"},
            cfg, datetime(2026, 12, 20, 15, 0), history=[], companion="colten_derozen", rng=_ZeroRng(1))
        self.assertTrue(shared)
        self.assertIn(shared_act["id"], living.SHARED_POOLS["leisure"])
        comp_act = ctrl.companion_action({"shared": True, "id": shared_act["id"], "scene": shared_act.get("scene", "living")})
        self.assertEqual(comp_act["avatar"], "colten_derozen")
        self.assertEqual(comp_act["activity"], shared_act["id"])
        # Independent conversations already scoped per avatar: verify DB scope helper keys differ.
        self.assertNotEqual(living._norm_avatar("mark_phillips"), living._norm_avatar("colten_derozen"))

    def test_proactive_living_context_and_private_mode_silence(self):
        from types import SimpleNamespace
        from app import orchestrator
        cfg = config.load_config()
        cfg["proactive"] = {"enabled": True, "interval_s": 180, "min_gap_s": 45, "use_llm": False}
        cfg["living"]["mode"] = "living"
        config.save_config(cfg)
        ctrl = living.LivingController("dev-pro")
        ctrl.sync_from_config()
        ctrl.set_avatar("mark_phillips")
        act = ctrl.tick(now=datetime(2026, 12, 20, 10, 30).timestamp(), force=True)
        self.assertIsNotNone(act)
        fake = SimpleNamespace(client_context={"scene": "fitness", "shower": ""}, private_mode=False,
                               living=ctrl, proactive_seq=0)
        text = asyncio.run(orchestrator._make_proactive_text(fake, cfg))
        self.assertTrue(text)
        self.assertIn(act["name"], text)
        conn = SimpleNamespace(ws=None, role="device", device_id="devtest", name="Test", caps={}, profile="marco",
                               mode="auto", effective_mode=lambda: "client")
        sess = orchestrator.Session(conn)
        sess.private_mode = True
        self.assertFalse(asyncio.run(sess.maybe_proactive(now=time.time() + 10000)))

    def test_client_and_server_contracts_present(self):
        app = (ROOT / "web/static/app.js").read_text(encoding="utf-8")
        html = (ROOT / "web/static/index.html").read_text(encoding="utf-8")
        client = (ROOT / "web/static/avatar3d.js").read_text(encoding="utf-8")
        self.assertEqual((ROOT / "web/index.html").read_text(encoding="utf-8"), html)
        for token in ('id="livingModeSwitch"', 'data-living-mode="manual"', 'data-living-mode="living"',
                      'data-living-mode="paused"', 'id="panelMode"', 'id="panelAvatars"', 'id="panelActivities"',
                      'id="panelEnvironment"', 'id="livingMusicSwitch"',
                      'id="livingPlaylist"', 'id="livingMusicPlaylist"', 'id="livingSchedule"',
                      'id="livingCompanion"', 'id="livingHaSwitch"'):
            self.assertIn(token, html, token)
        for token in ("function applyLivingPayload", "function onLivingAction", "function startGalleryActivity",
                      "function livingSetMode", "function livingSetMusic", "function livingMusicStart",
                      "function startLivingNatural", "function livingSaveSettings", "living_action",
                      "living_state", "set_living", "living_manual", "living_interaction"):
            self.assertIn(token, app, token)
        self.assertIn("Avatar3DClient.prototype.setLiving", client)
        self.assertIn("this.living", client)
        # Mode/music persist in config for permanent Spooky operation.
        from app import config as _cfg
        cfg = _cfg.load_config()
        living.apply_living_update({"mode": "living", "music": True, "interaction_resume_s": 12}, cfg)
        reloaded = _cfg.load_config()
        self.assertEqual(reloaded["living"]["mode"], "living")
        self.assertTrue(reloaded["living"]["music"])
        self.assertEqual(float(reloaded["living"]["interaction_resume_s"]), 12.0)
        living.apply_living_update({"mode": "manual", "music": False}, reloaded)
        server = (ROOT / "app/main.py").read_text(encoding="utf-8")
        for token in ("/api/client/living", 'mtype == "set_living"', 'mtype == "living_manual"', "maybe_living"):
            self.assertIn(token, server, token)


if __name__ == "__main__":
    unittest.main()

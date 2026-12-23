"""v74 correction contracts: camera/visibility, walking, iPhone/WebGL resilience,
shower placement, WC geometry/routine, Living persistence/sequences/social
frequency, speech/animation coordination and reachable full UI."""
from __future__ import annotations

import asyncio
import copy
import json
import os
import random
import tempfile
import time
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

if not os.environ.get("VISIBLE_DATA"):
    os.environ["VISIBLE_DATA"] = tempfile.mkdtemp(prefix="v74_correction_test_")

from app import apartment, config, duo, jannik, living, social

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"


class V74ClientContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.apt = (WEB / "static/avatar3d_apartment.js").read_text(encoding="utf-8")
        cls.base = (WEB / "static/avatar3d.js").read_text(encoding="utf-8")
        cls.props = (WEB / "static/avatar3d_props.js").read_text(encoding="utf-8")
        cls.comp = (WEB / "static/avatar3d_companion.js").read_text(encoding="utf-8")
        cls.app = (WEB / "app.js").read_text(encoding="utf-8")
        cls.html = (WEB / "index.html").read_text(encoding="utf-8")
        cls.css = (WEB / "styles.css").read_text(encoding="utf-8")

    def test_camera_dynamic_follow_occlusion_and_distance_guards(self):
        for tok in ("aptOccluders", "aptSegmentBlocked", "aptCountBlocked", "aptCameraAllowedWalk",
                    "aptCameraAllowed", "aptChooseSettledCamera", "aptWalkingCamera", "aptTrailPoint",
                    "function aptFitFov", "isSkinnedMesh", "primaryActualRoom", "cameraViewKey"):
            self.assertIn(tok, self.apt, tok)
        # Camera stays outside the avatar and orbits the target on arrival.
        self.assertIn("var minD = walkingNow ? 1.75 : 0.85;", self.apt)
        self.assertIn("this._arrivalOrbit", self.apt)
        self.assertIn("aptBlockersFor(this, this._aptCamPos, want.fitActors, cameraBounds)", self.apt)
        self.assertIn("aptChooseSettledCamera(this, room, 'pair', [this, this.companion]", self.apt)

    def test_walking_animation_speed_contact_and_companion(self):
        self.assertIn("this.action.timeScale = ws.phase === 'walk' ? (Number(ws.rate) || 1) : 1;", self.apt)
        self.assertIn("comp.action.timeScale = ws.phase === 'walk' ? (Number(ws.rate) || 1) : 1;", self.apt)
        self.assertIn("this.walkState = ws", self.apt)
        self.assertIn("this.compWalkState = ws", self.apt)
        self.assertIn("this.sceneName = '__apt_walk__';", self.apt)
        self.assertIn("this._groundYOverride = Number((layout() || {}).floorY", self.apt)
        self.assertIn("_groundYOverride", self.base)
        self.assertIn("stand_up", self.apt)
        self.assertIn("arrive_blend_s", self.apt)
        lay = json.loads((WEB / "static/avatar3d/apartment.json").read_text(encoding="utf-8"))
        self.assertEqual(lay["walk"]["normal"]["clip"], "a2_gehstil_03")
        self.assertGreater(lay["walk"]["normal"]["rate"], 0)

    def test_iphone_clock_queue_and_webgl_context_recovery(self):
        for tok in ("function rigVisualNow", "avatarDirectorClock", "function audioStartToVisual",
                    "audioStartToVisual(startAt)", "function activityClientReady", "function schedulePendingFlush",
                    "pendingLivingMsg", "pendingManualActivity", "Aktivität startet, sobald das 3D-Modell bereit ist"):
            self.assertIn(tok, self.app, tok)
        self.assertIn("set_language", self.app)
        self.assertIn("webglcontextlost", self.base)
        self.assertIn("webglcontextrestored", self.base)
        self.assertIn("if (self._glLost) return;", self.base)
        self.assertIn("isContextLost()", self.base)
        # Low-memory mode may reduce particle/segment counts, never mixer playback.
        self.assertIn("if (self.mixer) { self._resetFaceForMixer(); self.mixer.update(dt); }", self.base)
        self.assertNotIn("if (!this._propLow && this.mixer)", self.base)
        self.assertIn("if (self.mixer) { self._resetFaceForMixer(); self.mixer.update(dt); }", self.base)
        self.assertEqual((WEB / "app.js").read_bytes(), (WEB / "static/app.js").read_bytes())

    def test_shower_group_is_placed_into_apartment_bathroom_and_cleaned_up(self):
        self.assertIn("function placeShowerGroup", self.apt)
        self.assertIn("placeShowerGroup(client);", self.apt)
        self.assertIn("A.prototype._aptPlaceShower", self.apt)
        self.assertIn("if (this._aptPlaceShower) this._aptPlaceShower();", self.base)
        self.assertIn("jannikPortrait.setSceneEffect('')", self.app)
        self.assertIn("jannikPortrait.stopShower()", self.app)
        # World transform: bathroom offset (8.7, 3.02) + local shower (-0.88, 0.46) -> (7.82, 3.48).
        lay = json.loads((WEB / "static/avatar3d/apartment.json").read_text(encoding="utf-8"))
        br = lay["rooms"]["bathroom"]
        self.assertAlmostEqual(br["offset"]["x"] - 0.88, 7.82, places=2)
        self.assertAlmostEqual(br["offset"]["z"] + 0.46, 3.48, places=2)
        for tok in ("waterFine", "waterStreaks", "showerSteam", "dropTex", "sprayOuter"):
            self.assertIn(tok, self.base, tok)

    def test_wc_geometry_anchor_living_and_restore(self):
        props = json.loads((WEB / "static/avatar3d/prop_bindings.json").read_text(encoding="utf-8"))
        self.assertIn("wc", props["bath_geometry"])
        self.assertEqual(props["bath_clip_index"]["seated"], "wc_use")
        a = props["bath_anchors"]["wc_use"]
        self.assertEqual(a["slot"], "wc")
        self.assertEqual(a["seatTop"], 0.44)
        self.assertIn("approach", a)
        self.assertIn("wc_use", self.props)
        lay = json.loads((WEB / "static/avatar3d/apartment.json").read_text(encoding="utf-8"))
        self.assertTrue(any(o.get("label") == "bath_wc" for o in lay["obstacles"]))
        # Toilet mesh: bowl, seat, cistern/tank, flush buttons and paper holder/roll.
        for tok in ("v74 WC", "wcTankX", "wcBowl", "wcSeatRing", "wcLid", "wcRoll", "wcSheet", "wcHole"):
            self.assertIn(tok, self.base, tok)
        self.assertRegex(self.base, r"\[wcz - \.045, wcz \+ \.045\]")
        # Manual/Living client fallback + outfit restore via basis requirement.
        self.assertIn("msg.id === 'wc_use'", self.app)
        self.assertIn("required_outfit: msg.required_outfit || 'basis'", self.app)
        self.assertIn("btnWcUse", self.html)

    def test_ui_quick_controls_and_full_settings_reachability(self):
        for el in ('id="quickAvatar"', 'id="quickCompanion"', 'id="quickOutfit"', 'id="quickCompanionOutfit"',
                   'id="quickActivityBtn"', 'id="quickRoom"', 'id="quickCamera"', 'id="quickLanguage"',
                   'id="quickVolume"', 'id="quickLivingBtn"', 'id="quickLivingPauseBtn"', 'id="quickControlBtn"',
                   'id="quickActivityModal"', 'id="settingsOpenControl"', 'id="controlOpenSettings"',
                   'id="memoryNewContent"', 'id="livingSocialActivity"', 'id="livingHaSwitch"',
                   'id="presentationSwitch"', 'id="ambientSoundSwitch"', 'id="btnWcUse"'):
            self.assertIn(el, self.html, el)
        self.assertIn("Kein Companion (entfernen)", self.app)
        self.assertIn("Auto (Tagesplan)", self.app)
        self.assertIn("option value=\"calm\">Selten", self.html)
        self.assertIn("option value=\"balanced\">Ausgewogen", self.html)
        self.assertIn("option value=\"lively\">Häufig", self.html)
        self.assertIn(".qb-group[hidden] { display: none !important; }", self.css)
        self.assertIn("loadClientMemories", self.app)
        for tab in ('data-control-tab="avatars"', 'data-control-tab="mode"',
                    'data-control-tab="activities"', 'data-control-tab="environment"'):
            self.assertIn(tab, self.html, tab)
        self.assertEqual((WEB / "index.html").read_bytes(), (WEB / "static/index.html").read_bytes())
        self.assertEqual((WEB / "styles.css").read_bytes(), (WEB / "static/styles.css").read_bytes())
        # Voice/mic/personality/device remain in the settings sheet.
        for el in ('id="personaVoice"', 'id="personaVoiceEs"', 'data-setting="micEnabled"',
                   'data-setting="privateMode"', 'data-setting="wakeLock"', 'id="btnLogout"'):
            self.assertIn(el, self.html, el)

    def test_speech_animation_coordination_and_anti_repetition(self):
        src = (ROOT / "app/duo.py").read_text(encoding="utf-8")
        for tok in ("_CONTEXT_FALLBACK", "Zuletzt besprochene Themen", "Beziehe dich, wenn es natürlich passt",
                    "recent_for_prompt.append", "[-10:]", "recent[-10:]"):
            self.assertIn(tok, src, tok)
        # Actual non-repeating fallback sequence (accelerated, deterministic).
        cfg = config.load_config()
        rng = random.Random(7)
        resent = []
        for i in range(14):
            line = duo._fallback_line("mark_phillips", "colten_derozen", {"mood": "happy"}, "smalltalk",
                                      resent, rng, cfg, context={"scene": "kitchen", "activity_name": "Kochen"})
            self.assertTrue(line)
            self.assertFalse(duo._too_similar(line, resent), (i, line))
            resent.append(line)
        self.assertGreaterEqual(len(set(resent)), 8)
        msg = duo.build_conversation_prompt(cfg, speaker_avatar="mark_phillips", listener_avatar="colten_derozen",
                                            context={"scene": "kitchen", "scene_label": "Küche", "phase": "lunch",
                                                     "phase_label": "Mittagessen", "activity_name": "Kochen",
                                                     "daypart": "Mittag"},
                                            rel={"affinity": 60, "topics": ["kochen"], "recent_lines": []},
                                            mood_s={"mood": "happy"}, mood_l={"mood": "happy"},
                                            recent_lines=[{"speaker": "companion", "name": "Colten", "text": "Hallo"}],
                                            goal="smalltalk")
        self.assertTrue(any("Zuletzt besprochene Themen" in m["content"] for m in msg))
        self.assertTrue(any("Kochen" in m["content"] for m in msg))
        # Speaker/listener gestures and partner gaze are wired.
        for tok in ("playDuoGesture(msg.speaker", "playDuoGesture(listenerRole", "gesture.listener_delay_ms"):
            self.assertIn(tok, self.app, tok)
        for tok in ("playDuoGesture = function", "_partnerGaze = function", "_duoSpeaking"):
            self.assertIn(tok, self.comp, tok)


class V74LivingTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.patch = mock.patch.object(config, "DATA_DIR", Path(self.tmp.name))
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def test_persistent_history_and_family_cooldowns(self):
        doc = living.load_living_history()
        self.assertEqual(doc["avatars"], {})
        act = {"id": "k70_cook_idle", "clip": "k70_cook_idle", "name": "Kochen", "scene": "kitchen", "category": "kueche"}
        living._append_history_entry(doc, "mark_phillips", act, scene="kitchen", hold_s=60, now=1000.0)
        living.save_living_history(doc)
        doc2 = living.load_living_history()
        entries = living._history_entries_for(doc2, "mark_phillips")
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["family"], "kochen")
        self.assertEqual(entries[0]["room"], "kitchen")
        # Family variants share a family; WC has its own family.
        self.assertEqual(living.activity_family("k70_cook_talk", "k70_cook_talk", "kitchen", ""), "kochen")
        self.assertEqual(living.activity_family("wc_use", "seated", "bathroom", "bad"), "wc")
        self.assertEqual(living.activity_family("bad_shower", "ds_getready_shower", "bathroom", "bad"), "duschen")
        # Immediate identical clip is practically blocked; a second family variant is strongly penalized.
        cfg = config.load_config()
        block = {"phase": "lunch", "scene": "kitchen", "label": "Mittagessen"}
        prof = living.profile_for("mark_phillips", cfg)
        now = datetime(2026, 12, 22, 12, 30)
        eat = {"id": "k70_bowl_eat_01", "clip": "k70_bowl_eat_01", "scene": "kitchen", "category": "kueche", "duration": 8}
        cook2 = {"id": "k70_cook_talk", "clip": "k70_cook_talk", "scene": "kitchen", "category": "kueche", "duration": 8}
        s_eat = living._score_activity(eat, block, prof, "mark_phillips", [], now, history_entries=entries)
        s_cook = living._score_activity(cook2, block, prof, "mark_phillips", [], now, history_entries=entries)
        # Logical chain cook -> eat and family cooldown on cooking variant.
        s_cook_nohist = living._score_activity(cook2, block, prof, "mark_phillips", [], now)
        self.assertGreater(s_cook_nohist, s_cook)
        s_eat_nohist = living._score_activity(eat, block, prof, "mark_phillips", [], now)
        self.assertGreater(s_eat, s_eat_nohist)
        # Two consecutive entries of same family further suppress repeating that family.
        doc3 = {"version": 1, "avatars": {"mark_phillips": {"entries": [
            {**entries[0], "id": "k70_cook_idle"}, {**entries[0], "id": "k70_cook_talk"}, {**entries[0], "id": "k70_cut_idle"}]}}}
        ents3 = living._history_entries_for(doc3, "mark_phillips")
        s_cook3 = living._score_activity(cook2, block, prof, "mark_phillips", [], now, history_entries=ents3)
        self.assertLess(s_cook3, s_cook)

    def test_wc_routine_and_persistent_entries_via_controller(self):
        cfg = config.load_config()
        cfg["active_avatar"] = "matthias_schweighoefer"
        with mock.patch.object(config, "load_config", lambda: cfg):
            ctrl = living.LivingController("dev")
            ctrl.avatar = "matthias_schweighoefer"
            ctrl.mode = "living"
            now = datetime(2026, 12, 22, 8, 10).timestamp()  # hygiene block for balanced profile
            a1 = ctrl.tick(now=now, force=True)
            self.assertEqual(a1["id"], "wc_use")
            self.assertEqual(a1["scene"], "bathroom")
            self.assertEqual(a1["clip"], "seated")
            self.assertEqual(a1.get("required_outfit"), "basis")
            # v80: WC session remains a plausible short visit (~2 min), shower/cook are minutes.
            self.assertLessEqual(a1["hold_s"], 240.0)
            self.assertGreaterEqual(a1["hold_s"], 90.0)
            a2 = ctrl.tick(now=now + 60, force=True)
            self.assertNotEqual(a2["id"], "wc_use")
            self.assertEqual(a2["scene"], "bathroom")
            doc = living.load_living_history()
            ids = [e["id"] for e in living._history_entries_for(doc, "matthias_schweighoefer")]
            self.assertIn("wc_use", ids)
            self.assertGreaterEqual(len(ids), 2)
            # New controller instance reads persisted history (survives restart).
            ctrl2 = living.LivingController("dev2")
            ctrl2.avatar = "matthias_schweighoefer"
            self.assertIn("wc_use", ctrl2.history)

    def test_quiet_phase_allows_longer_calm_tasks(self):
        cfg = config.load_config()
        cfg["active_avatar"] = "matthias_schweighoefer"
        with mock.patch.object(living.config, "save_config"):
            living.apply_living_update({"social_life": False, "companion": ""}, cfg)
        with mock.patch.object(config, "load_config", lambda: cfg):
            ctrl = living.LivingController("dev-q")
            ctrl.avatar = "matthias_schweighoefer"
            ctrl.mode = "living"
            # Find relaxation/quiet block time for balanced profile: 17:00-18:00 relaxation.
            now = datetime(2026, 12, 22, 17, 30).timestamp()
            act = ctrl.tick(now=now, force=True)
            self.assertIsNotNone(act)
            self.assertIn(act["phase"], ("relaxation", "quiet", "wind_down"))
            # v80: quiet/relaxation sessions are 10-30+ min instead of 42-150 s.
            self.assertGreater(act["hold_s"], 600.0)
            self.assertLessEqual(act["hold_s"], 2400.0)


class V74SocialFrequencyTests(unittest.TestCase):
    def test_frequency_setting_defaults_and_labels(self):
        cfg = copy.deepcopy(config.DEFAULT_CONFIG)
        self.assertEqual(cfg["living"]["social_frequency"], "balanced")
        with mock.patch.object(living.config, "save_config"):
            lc = living.apply_living_update({"social_frequency": "rare"}, cfg)
            self.assertEqual(lc["social_frequency"], "rare")
            self.assertEqual(lc["social_activity"], "calm")
            lc = living.apply_living_update({"social_frequency": "frequent"}, cfg)
            self.assertEqual(lc["social_frequency"], "frequent")
            self.assertEqual(lc["social_activity"], "lively")
            lc = living.apply_living_update({"social_activity": "calm"}, cfg)
            self.assertEqual(lc["social_frequency"], "rare")
            with self.assertRaises(ValueError):
                living.apply_living_update({"social_frequency": "always"}, cfg)
            lc = living.apply_living_update({"social_frequency": "balanced"}, cfg)
            self.assertEqual(lc["social_activity"], "balanced")
        pub = living.living_public_state(cfg)
        self.assertEqual(pub["social_frequency"], "balanced")
        self.assertEqual(pub["social_frequency_labels"]["balanced"], "Ausgewogen")

    def test_two_avatar_shared_frequency_and_variety(self):
        cfg = copy.deepcopy(config.DEFAULT_CONFIG)
        cfg["living"].update({"mode": "living", "companion": "colten_derozen", "social_life": True,
                              "social_activity": "balanced", "social_include_user": True})
        cfg["active_avatar"] = "mark_phillips"
        session = type("S", (), {"living": None, "client_context": {}, "last_interaction": 0.0,
                                 "user_quiet_until": 0.0, "user_observe_until": 0.0})()
        ctx = social.social_context(session, cfg, now=datetime(2026, 12, 22, 19, 30).timestamp())
        rel = duo.default_relationship("mark_phillips", "colten_derozen", cfg, now=1.0)
        moods = {"mark_phillips": {"mood": "happy", "energy": 0.7, "social": 0.7},
                 "colten_derozen": {"mood": "playful", "energy": 0.8, "social": 0.8}}
        counts = {}
        for level in ("calm", "balanced", "lively"):
            c = copy.deepcopy(cfg); c["living"]["social_activity"] = level
            modes = [social.choose_plan_deterministic(c, ctx, moods, rel, ["seated"], [], random.Random(seed % 50))["mode"]
                     for seed in range(120)]
            counts[level] = modes.count("shared")
        self.assertGreater(counts["lively"], counts["balanced"])
        self.assertGreater(counts["balanced"], counts["calm"])
        # Balanced with two avatars interacts frequently (>= 50% shared plans in the evening leisure slot).
        self.assertGreaterEqual(counts["balanced"], 60)
        # Sleep remains rest-dominated, no forced conversations.
        ctx_sleep = dict(ctx, phase="sleep", phase_label="Schlaf")
        plans = [social.choose_plan_deterministic(cfg, ctx_sleep, moods, rel, [], [], random.Random(i)) for i in range(15)]
        self.assertTrue(all(p["mode"] in ("rest", "withdraw", "parallel") for p in plans))
        # Pair catalog untouched (65 curated pairs) and other catalog counts preserved.
        cat = living.pair_catalog()
        self.assertEqual(cat["count"], 65)
        self.assertEqual(len(jannik.effective_activities()), 709)


class V74CatalogAndLayoutPreserved(unittest.TestCase):
    def test_catalog_counts_and_bath_routes(self):
        self.assertEqual(len(jannik.effective_activities()), 709)
        self.assertEqual(len([a for a in jannik.effective_activities() if not a.get("private") and not a.get("incompatible")]), 547)
        props = json.loads((WEB / "static/avatar3d/prop_bindings.json").read_text(encoding="utf-8"))
        lay = json.loads((WEB / "static/avatar3d/apartment.json").read_text(encoding="utf-8"))
        g = apartment._grid()
        sx, sz = apartment.default_target_world("bathroom")
        self.assertTrue(g["walkable"](sx, sz))
        a = props["bath_anchors"]["wc_use"]
        ap = a["approach"]
        aw = apartment.local_to_world("bathroom", float(ap["x"]), float(ap["z"]))[:2]
        tw = apartment.local_to_world("bathroom", float(a["x"]), float(a["z"]))[:2]
        self.assertTrue(g["walkable"](*aw))
        route = apartment.plan_route(sx, sz, tw[0], tw[1], approach=aw, room="bathroom")
        self.assertTrue(route["route"])
        self.assertTrue(route["used_approach"])
        self.assertLessEqual(abs(route["target"][0] - aw[0]) + abs(route["target"][1] - aw[1]), 0.03)
        # WC obstacle leaves the entrance and default target reachable.
        self.assertTrue(any(o.get("label") == "bath_wc" for o in lay["obstacles"]))
        self.assertEqual(apartment.approach_local_for("wc_use", "seated", "bathroom"), (0.4, 0.8))


if __name__ == "__main__":
    unittest.main()

"""v80 quality contracts: systematic contacts, calm camera/flicker roots,
multi-resident persistent living, realistic session durations, truthful normal
answers, speech continuity and honest error-free baseline tests."""
from __future__ import annotations

import copy
import json
import os
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

if not os.environ.get("VISIBLE_DATA"):
    os.environ["VISIBLE_DATA"] = tempfile.mkdtemp(prefix="v80_quality_test_")

from app import apartment, config, living, world_state

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"


class V80DurationsAndMultiResidentTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data = Path(self.tmp.name)
        self.cfg = copy.deepcopy(config.DEFAULT_CONFIG)
        self.cfg["active_avatar"] = "mateo_busch"
        self.cfg["living"].update({
            "mode": "living", "companion": "colten_derozen",
            "companions": ["colten_derozen", "mark_phillips", "matthias_schweighoefer"],
            "social_life": False, "chatter": False, "duo_chat": False,
        })
        self.patches = [
            mock.patch.object(config, "DATA_DIR", self.data),
            mock.patch.object(config, "CONFIG_PATH", self.data / "config.json"),
            mock.patch.object(apartment, "state_path", lambda: self.data / "apartment_state.json"),
        ]
        for p in self.patches:
            p.start()
        config.save_config(self.cfg)

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        self.tmp.cleanup()

    def test_session_durations_are_minutes_and_activity_appropriate(self):
        cfg = config.load_config()
        cat = living._public_catalog()
        blk = {"phase": "hygiene", "label": "Hygiene", "scene": "bathroom"}
        shower = living._hold_seconds(cat["bad_shower"], blk, {"energy": 0.65}, False)
        self.assertGreaterEqual(shower, 300.0)
        self.assertLessEqual(shower, 660.0)
        breakfast = living._hold_seconds(cat["k70_bowl_eat_01"], {"phase": "breakfast", "label": "Frühstück", "scene": "kitchen"}, {"energy": 0.65}, False)
        self.assertGreaterEqual(breakfast, 600.0)
        self.assertLessEqual(breakfast, 1200.0)
        cook = living._hold_seconds(cat["k70_cook_idle"], {"phase": "dinner", "label": "Abendessen", "scene": "kitchen"}, {"energy": 0.65}, False)
        self.assertGreaterEqual(cook, 900.0)
        self.assertLessEqual(cook, 3000.0)
        pc = living._hold_seconds(cat["k70_laptop_desk"], {"phase": "work", "label": "Arbeit", "scene": "study"}, {"energy": 0.65}, False)
        self.assertGreaterEqual(pc, 1200.0)
        self.assertLessEqual(pc, 3600.0)
        relax = living._hold_seconds(cat["seated"], {"phase": "relaxation", "label": "Entspannung", "scene": "living"}, {"energy": 0.6}, False)
        self.assertGreaterEqual(relax, 600.0)
        self.assertLessEqual(relax, 2000.0)
        wc = living._hold_seconds(dict(living.WC_ACTIVITY, id="wc_use", name="Toilette benutzen", scene="bathroom", category="bad"),
                                  {"phase": "hygiene", "label": "Hygiene"}, {"energy": 0.7}, False)
        self.assertGreaterEqual(wc, 90.0)
        self.assertLessEqual(wc, 180.0)

    def test_more_than_two_residents_persist_independent_state_and_rooms(self):
        ctrl = living.LivingController("dev-v80")
        ctrl.sync_from_config()
        ctrl.avatar = "mateo_busch"
        now = datetime(2026, 12, 23, 10, 30).timestamp()
        action = ctrl.tick(now=now, force=True)
        self.assertIsNotNone(action)
        self.assertEqual(action.get("companion", {}).get("avatar"), "colten_derozen")
        extras = action.get("residents") or []
        self.assertEqual({r["avatar"] for r in extras}, {"mark_phillips", "matthias_schweighoefer"})
        for r in extras:
            self.assertGreater(float(r["hold_s"]), 180.0)
            self.assertEqual(bool(r.get("shared")), False)
        pub = apartment.public_state(now)
        keys = set(pub["actors"])
        self.assertTrue({"primary", "companion", "resident_mark_phillips", "resident_matthias_schweighoefer"} <= keys)
        # Different residents do not share the same single-seat room in the same tick.
        rooms = [pub["actors"][k]["room"] for k in ("primary", "companion", "resident_mark_phillips", "resident_matthias_schweighoefer")]
        self.assertEqual(len(rooms), 4)
        self.assertLess(len([r for r in rooms if r in ("bathroom", "bedroom", "study", "sauna")]), 4)
        # No-op tick leaves timers and states untouched (no reload/teleport).
        self.assertIsNone(ctrl.tick(now=now + 5))
        # An extra resident finishing alone emits an update while primary stays unchanged.
        av = "mark_phillips"
        ctrl.resident_currents[av]["ends_at"] = now + 1
        upd = ctrl.tick(now=now + 2)
        self.assertIsNotNone(upd)
        self.assertTrue(upd.get("primary_unchanged"))
        changed = [r for r in upd.get("residents", []) if r["avatar"] == av]
        self.assertTrue(changed and changed[0].get("changed"))

    def test_world_state_and_prompt_include_all_residents(self):
        ctrl = living.LivingController("dev-v80-w")
        ctrl.sync_from_config()
        ctrl.avatar = "mateo_busch"
        now = datetime(2026, 12, 23, 11, 0).timestamp()
        ctrl.tick(now=now, force=True)
        fake = type("S", (), {})()
        fake.living = ctrl
        fake.client_context = {}
        fake.response_avatar_id = "mateo_busch"
        world = world_state.build_world_state(fake, config.load_config(), now=now)
        names = {a["name"] for a in world["actors"]}
        self.assertIn("Mark", names)
        self.assertIn("Matthias", names)
        block = world_state.prompt_block(world)
        self.assertIn("Mark", block)
        self.assertIn("Matthias", block)
        self.assertIn("VERBINDLICHER WELTZUSTAND", block)

    def test_ordinary_answer_validation_and_situational_questions(self):
        fake = type("S", (), {})()
        fake.living = living.LivingController("dev-v80-ans")
        fake.living.sync_from_config()
        fake.living.avatar = "mateo_busch"
        fake.client_context = {}
        fake.response_avatar_id = "mateo_busch"
        now = datetime(2026, 12, 23, 12, 0).timestamp()
        fake.living.tick(now=now, force=True)
        world = world_state.build_world_state(fake, config.load_config(), now=now)
        for q in ("Was machst du gerade?", "Was hast du heute schon gemacht?", "Wo ist Mark?",
                  "Was macht ihr heute Abend?", "Hast du gerade Zeit für mich?",
                  "Warum bist du in der Küche?", "Wer ist noch zu Hause?"):
            self.assertTrue(world_state.is_situational_question(q, world), q)
        wrong = world_state.validate_answer("Mark ist gerade im Fitnessbereich und trainiert.", "Wo ist Mark?", world)
        self.assertFalse(wrong["ok"], wrong)
        balkon = world_state.validate_answer("Ich entspanne auf dem Balkon.", "Was machst du gerade?", world)
        self.assertFalse(balkon["ok"])
        self.assertTrue(world_state.factual_answer("Wer ist noch zu Hause?", world))


    def test_normal_chat_not_hijacked_but_world_claims_validated(self):
        fake = type("S", (), {})()
        fake.living = living.LivingController("dev-v80-normal")
        fake.living.sync_from_config()
        fake.living.avatar = "mateo_busch"
        fake.client_context = {}
        fake.response_avatar_id = "mateo_busch"
        now = datetime(2026, 12, 23, 12, 0).timestamp()
        fake.living.tick(now=now, force=True)
        world = world_state.build_world_state(fake, config.load_config(), now=now)
        for q in ("Was macht dich glücklich?", "Kannst du mir ein paar Wörter auf Spanisch beibringen?",
                  "Wie sagt man auf Spanisch: Ich freue mich auf morgen?",
                  "Erzähl mir in drei Sätzen, was du heute erlebt hast.",
                  "Was kochst du heute Abend?", "Was hilft dir persönlich am besten gegen Stress?"):
            self.assertFalse(world_state.is_situational_question(q, world), q)
            self.assertFalse(world_state.is_world_sensitive(q, world), q)
        # Natural answers pass; hypothetical/fictional places stay allowed.
        ok_answers = [
            ("Was macht dich glücklich?", "Freunde, Musik und ein guter Film machen mich glücklich."),
            ("Erzähl mir etwas Aufmunterndes für den Abend.", "Stell dir vor, wir sitzen am Strand und genießen die Sonne."),
            ("Was kochst du heute Abend?", "Ich weiß noch nicht, vielleicht Nudeln mit Gemüse."),
            ("Was hast du heute schon gemacht?", "Ich habe heute schon gefrühstückt und geduscht."),
        ]
        for q, a in ok_answers:
            check = world_state.validate_answer(a, q, world)
            self.assertTrue(check["ok"], (q, check["issues"]))
        # Positive claims of non-existent places / absent residents still fail.
        self.assertFalse(world_state.validate_answer("Ich bin jetzt auf dem Balkon.", "Was machst du gerade?", world)["ok"])
        self.assertFalse(world_state.validate_answer("Johnny kocht gerade in der Küche.", "Was macht Johnny?", world)["ok"])

    def test_station_slots_and_camera_path_stability(self):
        self.assertEqual(living.activity_station_slot("bad_hair", "bad_hair", "bathroom"), "sink")
        self.assertEqual(living.activity_station_slot("bad_bath", "bad_bath", "bathroom"), "tub")
        self.assertEqual(living.activity_station_slot("k70_clean_bathtub", "k70_clean_bathtub", "bathroom"), "tub")
        self.assertEqual(living.activity_station_slot("k70_laptop_desk", "k70_laptop_desk", "study"),
                         living.activity_station_slot("k70_pc_help_b", "k70_pc_help_b", "study"))
        apt = (WEB / "static/avatar3d_apartment.js").read_text(encoding="utf-8")
        for tok in ("this._aptStableRoom = destRoomNow", "post-push speed guard", "destRoomNow || (this._aptRoomAtWorld"):
            self.assertIn(tok, apt, tok)
        # v81: additional residents are full avatar GLBs, never primitive proxies.
        for forbidden in ("new T.CapsuleGeometry", "proxyTint", "_aptCreateProxy", "resident_proxy",
                          "_aptProxyLabel", "_aptResidentRoot", "_aptSyncResidentProxies"):
            self.assertNotIn(forbidden, apt, forbidden)
        self.assertIn("_createCompanionActor", (WEB / "static/avatar3d_companion.js").read_text(encoding="utf-8"))
        self.assertIn("_stepResidentActors", apt)
        self.assertIn("residentActors", apt)
        self.assertIn("if (Array.isArray(msg.residents)) applyServerResidentPlansNow(msg.residents);",
                      (WEB / "app.js").read_text(encoding="utf-8"))
        # Regular living verification with 4 residents has no station conflicts.
        for fn in ("v80_living_morning.json", "v80_living_evening.json"):
            data = json.loads((ROOT / "docs" / fn).read_text(encoding="utf-8"))
            self.assertTrue(data["ok"], fn)
            self.assertEqual(data["seat_conflicts"], [])


class V80ClientQualityContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = (WEB / "static/avatar3d.js").read_text(encoding="utf-8")
        cls.apt = (WEB / "static/avatar3d_apartment.js").read_text(encoding="utf-8")
        cls.props = (WEB / "static/avatar3d_props.js").read_text(encoding="utf-8")
        cls.app = (WEB / "app.js").read_text(encoding="utf-8")

    def test_contact_grounding_full_sets_and_tight_thresholds(self):
        # Full-resolution butt/thigh contact indices (no %2 decimation) and residual <= 8 mm.
        self.assertNotIn("/(Pelvis/.test(bn) && sy >= 0.76 && sy <= 1.08 && !crotch && (k % 2 === 0", self.base)
        for tok in ("while (pen && pen.body && pen.body.depth > 0.007",
                    "while (pen2 && pen2.body && pen2.body.depth > 0.008",
                    "while (pen3 && pen3.body && pen3.body.depth > 0.008",
                    "while (pen4 && pen4.body && pen4.body.depth > 0.008",
                    "while (pen5 && pen5.body && pen5.body.depth > 0.008"):
            self.assertIn(tok, self.base, tok)
        # All scene geometry boxes use strict 6 mm collision margins and floor checks.
        self.assertIn("var b = boxes[bi], m = 0.006;", self.props)
        self.assertIn("furnitureHits: obsHits", self.props)
        self.assertIn("if (v.y < floor - 0.010)", self.props)
        # Fixed geometry sources stay in sync across manifest, JS constants and builder.
        manifest = json.loads((WEB / "static/avatar3d/prop_bindings.json").read_text(encoding="utf-8"))
        k = manifest["scene_geometry"]["kitchen"]
        self.assertEqual(k["dining"]["topY"], 0.757)
        self.assertEqual(k["islandStool"]["z"], 1.15)
        self.assertEqual([c["z"] for c in k["chairs"]], [-0.50, -0.50])
        self.assertEqual(manifest["scene_geometry"]["study"]["desk"]["topY"], 0.722)
        self.assertEqual(manifest["bath_anchors"]["k70_clean_bathtub"]["z"], 0.42)
        self.assertEqual(manifest["scene_geometry"]["study"]["desk"]["thick"], 0.020)
        builder = (ROOT / "tools/build_v70_kitchen.py").read_text(encoding="utf-8")
        self.assertIn('"topY": 0.722', builder)
        self.assertIn('"thick": 0.020', builder)
        self.assertIn('"z": 1.15', builder)
        audit = (ROOT / "tools/audit_contacts_v80.py").read_text(encoding="utf-8")
        for tok in ("SCENES = [\"sofa\", \"bedroom\", \"kitchen\", \"study\", \"sauna\", \"bathroom\"]", "furniture_mm", "scene_collision_mm", "tub_wall_hits"):
            self.assertIn(tok, audit, tok)

    def test_camera_smoothing_guards_and_no_studio_camera_reset(self):
        for tok in ("A.prototype._fitCamera = function", "if (this.apartmentMode) return;",
                    "A.prototype._homeCamera = function", "A.prototype._aptStartCamPath",
                    "aptDoorPointFor", "stepDt = Math.min(dt, 0.022)",
                    "gmax = (walkingNow ? 1.25 : 1.05) * stepDt",
                    "tmax0 = (walkingNow ? 1.25 : 1.35) * stepDt",
                    "var maxRad = (walkingNow ? 38 : 27) * Math.PI / 180",
                    "this._arrivalOrbit = null", "_aptReady", "_aptStableRoom",
                    "_aptLastApplyWall", "if (this._aptCamPos && this._aptLastApplyWall && (now - this._aptLastApplyWall) < 0.008) return;"):
            self.assertIn(tok, self.apt, tok)
        # Studio camera reset during apartment grounding caused per-frame jumps.
        ground = self.apt[self.apt.index("A.prototype._groundPose = function"):self.apt.index("A.prototype._groundCompanionPose = function")]
        self.assertIn("this._aptApplyCamera(false);", ground)
        # Turning walks no longer teleport through instant min-distance pushes.
        self.assertIn("var gpush = Math.min(Math.max(0, minD - gd), (walkingNow ? 0.7 : 0.6) * dt);", self.apt)

    def test_flicker_material_and_quality_stability(self):
        for tok in ("_aptTuneMaterials", "m.depthWrite = false", "_aptTuneMaterials();",
                    "this._qualityLowStreak", "if (this.fps < 24)", "now - (this._qualityLastDown || 0) > 10"):
            self.assertIn(tok, self.base if "fps" in tok or "quality" in tok else self.apt, tok)
        # No automatic upward pixel-ratio oscillation anymore.
        self.assertNotIn("else if (this.fps > 48", self.base)
        self.assertNotIn("_pixelRatio + 0.1", self.base)
        # Solver far plane reduced for settled rooms (better depth precision); overview keeps wide range.
        self.assertIn("want.mode === 'overview' ? Math.max(120, Number(want.far) || 120) : 58", self.apt)

    def test_speech_continuity_buffering_and_diagnostics(self):
        for tok in ("seenChunks", "function speechDiagnostics", "underruns", "rebuffers",
                    "T.underruns++", "T.rebuffers++", "var completeBlock = T.localStreaming === false;",
                    "var reCushion = completeBlock ? 0.05", "var holdMs = completeBlock ? 60",
                    "T.localCursor = ctxNow + (T.isWakeGreeting ? 0.10 : (T.localStreaming ? localStartDelay(T) : 0.15));",
                    "return 0.65;", "isWakeGreeting) return 0.10"):
            self.assertIn(tok, self.app, tok)
        # Old fixed 600ms post-underrun hold would add audible gaps; must be gone.
        self.assertIn("var PLAY_REBUFFER_HOLD_MS = 180;", self.app)
        self.assertNotIn("var PLAY_REBUFFER_HOLD_MS = 600;", self.app)
        # Rate pacing must not delay already-late chunks.
        self.assertIn("prodRate > 0.72", self.app)
        self.assertNotIn("prodRate < 0.80 && prodRate > 0.35", self.app)

    def test_speech_test_tool_and_docs_exist(self):
        tool = (ROOT / "tools/test_speech_v80.py").read_text(encoding="utf-8")
        for tok in ("PROMPTS", "audible_gaps", "first_audible_ms", "underruns", "travel",
                    "llm_network_est_ms", "server_cpu_ms", "barge_in", "interrupt_to_sources_stopped_ms"):
            self.assertIn(tok, tool, tok)
        cam = (ROOT / "tools/test_camera_v80.py").read_text(encoding="utf-8")
        for tok in ("route_doors_direction_changes", "camera_target_switches", "activities_sit_lie_large_motion",
                    "max_angular_speed_dps", "max_target_speed_mps"):
            self.assertIn(tok, cam, tok)


class V80TestBaselineFixes(unittest.TestCase):
    def test_v62_archive_stays_preserved_and_union_with_active_covers_packs(self):
        archive = json.loads((WEB / "static/avatar3d/activities_archive_v62.json").read_text(encoding="utf-8"))
        active = json.loads((WEB / "static/avatar3d/activities.json").read_text(encoding="utf-8"))
        self.assertEqual(len(archive["activities"]), 603)
        self.assertEqual(len(active["activities"]), 709)
        # The v62 archive is historical; later private_123..162 live in active.
        ids_arch = {a["id"] for a in archive["activities"]}
        ids_active = {a["id"] for a in active["activities"]}
        self.assertNotIn("private_162", ids_arch)
        self.assertIn("private_162", ids_active)
        self.assertEqual(len([a for a in active["activities"] if a.get("private")]), 162)

    def test_v74_living_test_no_longer_leaks_active_avatar_into_config(self):
        src = (ROOT / "tests/test_v74_korrektur.py").read_text(encoding="utf-8")
        self.assertIn('with mock.patch.object(living.config, "save_config"):\n            living.apply_living_update({"social_life": False, "companion": ""}, cfg)', src)


if __name__ == "__main__":
    unittest.main()

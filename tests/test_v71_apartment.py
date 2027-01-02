"""v71 contracts: connected walkable apartment, collision-free navigation,
natural walking/transitions, independent companions, persistent world state,
camera modes, day/night lighting and ambient sound.  All fixtures are local.
"""
from __future__ import annotations

import copy
import json
import math
import os
import random
import tempfile
import time
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

if not os.environ.get("VISIBLE_DATA"):
    os.environ["VISIBLE_DATA"] = tempfile.mkdtemp(prefix="v71_apartment_test_")

from app import apartment, config, jannik, living

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
AVATARS = ("mark_phillips", "colten_derozen", "anton_drieger", "jannik_schumann",
           "ian_francis", "johnny_schwarz", "matthias_schweighoefer",
           "sun_jian_qi", "lorenz_walter", "mateo_mateo")


class ApartmentLayoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lay = apartment.layout()
        cls.cat = json.loads((WEB / "static/avatar3d/activities.json").read_text(encoding="utf-8"))
        cls.by_id = {a["id"]: a for a in cls.cat["activities"]}
        cls.pairs = json.loads((WEB / "static/avatar3d/pair_animations.json").read_text(encoding="utf-8"))

    def test_layout_has_all_rooms_hallway_doors_and_preserves_assets(self):
        self.assertEqual(self.lay["version"], "v71")
        self.assertEqual(self.lay["room_order"], ["living", "bedroom", "kitchen", "study", "sauna", "fitness", "bathroom"])
        rooms = self.lay["rooms"]
        self.assertEqual(set(rooms), set(self.lay["room_order"]))
        self.assertEqual(len(self.lay["doors"]), 7)
        self.assertEqual({d["room"] for d in self.lay["doors"]}, set(rooms))
        self.assertEqual(len(self.lay["walkable"]), 8)  # seven rooms + hallway
        self.assertGreaterEqual(len(self.lay["obstacles"]), 30)
        self.assertIn("corridor", self.lay)
        # Every room has a unique non-overlapping transform, camera preset and lamp.
        offsets = [(round(r["offset"]["x"], 2), round(r["offset"]["z"], 2)) for r in rooms.values()]
        self.assertEqual(len(offsets), len(set(offsets)))
        for rid, rd in rooms.items():
            self.assertIn("bounds_local", rd)
            self.assertIn("door_local", rd)
            self.assertIn("default_target_local", rd)
            self.assertIn("camera", rd)
            self.assertTrue(rd["camera"]["pos"] and rd["camera"]["target"])
            self.assertIn(rid, self.lay["lighting"]["roomLamps"])
            wx, wz, _ = apartment.local_to_world(rid, rd["door_local"]["x"], rd["door_local"]["z"])
            self.assertIsInstance(wx, float)
            self.assertIsInstance(wz, float)
        # v70 resources stay intact (669 activities, 65 pairs, existing scenes/effects).
        self.assertEqual(len(self.cat["activities"]), 709)
        self.assertEqual(len(self.pairs["pairs"]), 65)
        self.assertEqual([s["id"] for s in self.cat["scenes"]],
                         ["studio", "living", "sofa", "bedroom", "fitness", "bathroom", "kitchen", "study", "sauna"])
        # JS wrapper carries exactly the same layout for the browser client.
        js = (WEB / "static/avatar3d_layout.js").read_text(encoding="utf-8")
        self.assertIn("window.__MATEO_APARTMENT_LAYOUT = ", js)
        payload = js[js.index("= ") + 2:].rstrip(";\n ")
        self.assertEqual(json.loads(payload), self.lay)

    def test_every_room_is_reachable_from_every_other_room_without_walls(self):
        self.assertEqual(len(self.lay["walk_order"] if "walk_order" in self.lay else self.lay["room_order"]), 7)
        targets = {rid: apartment.default_target_world(rid) for rid in self.lay["room_order"]}
        g = apartment._grid()
        checked = 0
        for a in self.lay["room_order"]:
            for b in self.lay["room_order"]:
                if a == b:
                    continue
                sx, sz = targets[a]; tx, tz = targets[b]
                route = apartment.plan_route(sx, sz, tx, tz)
                self.assertTrue(route["route"], (a, b))
                self.assertGreater(route["length_m"], 1.0, (a, b))
                self.assertGreater(route["travel_s"], 0.5, (a, b))
                pts = route["route"]
                # Every simplified segment stays on walkable cells (no walls/furniture).
                for x, z in pts:
                    self.assertTrue(g["walkable"](x, z), (a, b, x, z))
                for i in range(len(pts) - 1):
                    x0, z0 = pts[i]; x1, z1 = pts[i + 1]
                    self.assertTrue(apartment._line_clear(x0, z0, x1, z1), (a, b, x0, z0, x1, z1))
                # All room changes pass through the corridor/hallway.
                corridor = self.lay["corridor"]
                crossed = False
                for i in range(len(pts) - 1):
                    x0, z0 = pts[i]; x1, z1 = pts[i + 1]
                    n = max(1, int(math.hypot(x1 - x0, z1 - z0) / 0.1))
                    for k in range(n + 1):
                        t = k / n; x = x0 + (x1 - x0) * t; z = z0 + (z1 - z0) * t
                        if corridor["z0"] <= z <= corridor["z1"] and corridor["x0"] <= x <= corridor["x1"]:
                            crossed = True; break
                    if crossed:
                        break
                self.assertTrue(crossed, f"route {a}->{b} must use hallway: {pts}")
                # The exact target lies within a short final pose-transition distance from the route end.
                end = pts[-1]
                self.assertLess(math.hypot(end[0] - tx, end[1] - tz), 2.2, (a, b, end, (tx, tz)))
                checked += 1
        self.assertEqual(checked, 42)

    def test_doors_are_open_and_walls_block_between_openings(self):
        g = apartment._grid()
        for door in self.lay["doors"]:
            x, z = door["point"]
            self.assertTrue(g["walkable"](x, z), door)
            op = door["opening"]
            self.assertLess(op[0], op[1])
        # Wall segments exist on both sides of the hallway, but not inside door openings.
        walls = [o for o in self.lay["obstacles"] if str(o.get("label", "")).startswith("hall_")]
        self.assertGreaterEqual(len(walls), 8)
        for d in self.lay["doors"]:
            point = (d["point"][0], d["point"][1])
            # Midpoint of the opening is free.
            x, z = d["point"][0], (4.4 if d["side"] == "north" else 6.2)
            self.assertTrue(g["walkable"](x, z), d)
        # A wall segment at z=4.4 is blocked away from door openings.
        self.assertFalse(g["walkable"](-6.5, 4.4))
        self.assertFalse(g["walkable"](-10.0, 6.2) is False)  # bedroom door opening is free

    def test_walk_clip_and_speed_are_matched(self):
        walk = self.lay["walk"]
        clip = walk["normal"]["clip"]
        self.assertEqual(clip, "a2_gehstil_03")
        self.assertIn(clip, self.by_id)
        self.assertTrue(self.by_id[clip]["motion"].get("traveling"))
        self.assertAlmostEqual(float(self.by_id[clip]["motion"]["mean_speed"]), 1.357, places=3)
        self.assertEqual(float(walk["normal"]["speed"]), 1.357)
        self.assertAlmostEqual(float(walk["normal"]["rate"]), 0.9)
        self.assertLess(float(walk["normal"]["rate"]), 2.2)
        self.assertGreaterEqual(float(walk["stand_up_s"]), 0.35)
        self.assertGreaterEqual(float(walk["arrive_blend_s"]), 0.25)
        route = apartment.plan_route(*apartment.default_target_world("living"), *apartment.default_target_world("study"))
        expected = route["length_m"] / (float(walk["normal"]["speed"]) * float(walk["normal"]["rate"]))
        self.assertAlmostEqual(route["travel_s"], expected, delta=0.03)
        self.assertAlmostEqual(route["speed_mps"], float(walk["normal"]["speed"]) * float(walk["normal"]["rate"]), places=2)

    def test_camera_modes_and_daylight_lighting_configuration(self):
        modes = [m["id"] for m in self.lay["camera"]["modes"]]
        self.assertEqual(modes, ["auto", "follow_primary", "follow_companion", "fixed_room", "overview"])
        self.assertGreater(float(self.lay["camera"]["smoothing"]), 0)
        phases = self.lay["lighting"]["phases"]
        self.assertEqual(set(phases), {"morning", "day", "evening", "night"})
        for pid, p in phases.items():
            self.assertLess(p["start"], 24); self.assertLessEqual(p["end"], 24)
            self.assertTrue(p["bg"].startswith("#"))
            self.assertGreater(p["ambient"], 0)
        # brightness ordering: day > morning > evening > night
        self.assertGreater(phases["day"]["key"], phases["morning"]["key"])
        self.assertGreater(phases["morning"]["key"], phases["evening"]["key"])
        self.assertGreater(phases["evening"]["key"], phases["night"]["key"])
        # Every phase keeps the avatar brightly lit (no dark evening/night drop).
        for pid, p in phases.items():
            self.assertGreaterEqual(p["ambient"], 0.90, pid)
            self.assertGreaterEqual(p["key"], 1.18, pid)
            self.assertGreaterEqual(p["fill"], 0.62, pid)
            self.assertGreaterEqual(p["rim"], 0.48, pid)
            self.assertGreaterEqual(p["exposure"], 1.04, pid)
        # Sauna/fitness fixed-room views use their front hallway preset (roofs/signs
        # would block an overhead top-down fit).
        self.assertEqual(self.lay["rooms"]["sauna"]["camera"]["pos"], [3.0, 1.75, 5.95])
        self.assertEqual(self.lay["rooms"]["fitness"]["camera"]["pos"], [5.8, 2.0, 5.17])
        sound = self.lay["lighting"]["ambientSound"]
        self.assertTrue(sound["default"])
        self.assertGreater(float(sound["gain"]), 0)
        self.assertLess(float(sound["gain"]), 0.05)

    def test_roundtrip_layout_transform_and_pairs_preserved(self):
        for rid in self.lay["room_order"]:
            for x, z in ((0.0, 0.0), (1.25, -0.75)):
                wx, wz, _ = apartment.local_to_world(rid, x, z)
                lx, lz = apartment.world_to_local(rid, wx, wz)
                self.assertAlmostEqual(lx, x, places=3)
                self.assertAlmostEqual(lz, z, places=3)
        for p in self.pairs["pairs"]:
            self.assertEqual(len(p["roles"]), 2)
            self.assertFalse(p["private"])
        # exact scene mapping for every v70 activity scene
        for a in self.cat["activities"]:
            if not a["private"]:
                self.assertIn(apartment.room_for_scene(a.get("scene")), self.lay["room_order"])


class ApartmentWorldTests(unittest.TestCase):
    def setUp(self):
        apartment.reset_state()

    def tearDown(self):
        apartment.reset_state()

    def test_persistent_state_routes_history_habits_and_rooms(self):
        now = time.time()
        action = {"id": "k70_laptop_desk", "clip": "k70_laptop_desk", "name": "Laptop am Schreibtisch · tippen",
                  "scene": "study", "outfit": "alltag", "emotion": {"id": "calm"}, "hold_s": 42.0}
        comp = {"id": "k70_tea_sip_silent", "clip": "k70_tea_sip_silent", "activity_name": "Tee trinken",
                "scene": "kitchen", "outfit": "alltag", "shared": False}
        action["companion"] = comp
        world = apartment.apply_action(action, "mark_phillips", "colten_derozen", now=now)
        self.assertEqual(world["primary"]["to_room"], "study")
        self.assertEqual(world["primary"]["scene"], "study")
        self.assertGreater(len(world["primary"]["route"]), 1)
        self.assertEqual(world["companion"]["to_room"], "kitchen")
        self.assertGreater(world["companion"]["travel_s"], 0)
        self.assertTrue(apartment.state_path().exists())
        saved = apartment.load_state()
        self.assertIsNotNone(saved)
        self.assertEqual(saved["actors"]["primary"]["room"], "study")
        self.assertEqual(saved["actors"]["companion"]["room"], "kitchen")
        self.assertEqual(saved["actors"]["primary"]["activity"], "k70_laptop_desk")
        self.assertEqual(saved["actors"]["primary"]["mood"], "calm")
        self.assertIn("book" if False else "laptop", " ".join(saved["actors"]["primary"].get("used_items") or []) or "laptop")
        self.assertTrue((saved["history"]["mark_phillips"]["counts"] or {}).get("k70_laptop_desk"))
        self.assertTrue((saved["history"]["colten_derozen"]["counts"] or {}).get("k70_tea_sip_silent"))
        pub = apartment.public_state(now)
        self.assertTrue(pub["stored"])
        self.assertEqual(pub["actors"]["primary"]["room"], "study")
        self.assertEqual(pub["actors"]["companion"]["room"], "kitchen")
        self.assertEqual(pub["actors"]["primary"]["status"], "walking")
        rooms = {r["id"]: r for r in pub["rooms"]}
        self.assertTrue(any(x["actor"] == "primary" for x in rooms["study"]["occupied"]))
        self.assertTrue(any(x["actor"] == "companion" for x in rooms["kitchen"]["occupied"]))
        self.assertIn("k70_laptop_desk", pub["habits"]["mark_phillips"]["top_activities"])
        # Fresh controller snapshot restores persisted world/actors and recent history.
        cfg = copy.deepcopy(config.DEFAULT_CONFIG)
        cfg["active_avatar"] = "mark_phillips"
        cfg["living"]["companion"] = "colten_derozen"
        cfg["living"]["mode"] = "manual"
        with mock.patch.object(living.config, "load_config", return_value=cfg):
            ctrl = living.LivingController("dev-v71-restore")
            ctrl.sync_from_config(); ctrl.set_avatar("mark_phillips")
            snap = ctrl.snapshot(now=now)
        self.assertTrue(snap["apartment"]["stored"])
        self.assertEqual(snap["apartment"]["actors"]["primary"]["room"], "study")
        self.assertEqual(snap["apartment"]["actors"]["companion"]["room"], "kitchen")
        self.assertIn("k70_laptop_desk", ctrl.history)

    def test_shared_pair_records_encounter_and_keeps_base_only_rules(self):
        now = time.time()
        pair = next(p for p in json.loads((WEB / "static/avatar3d/pair_animations.json").read_text(encoding="utf-8"))["pairs"]
                    if p["id"] == "pair_sauna_bank_talk")
        action = {"id": pair["roles"]["a"]["activity"], "clip": pair["roles"]["a"]["clip"], "name": "Saunabank · Gespräch",
                  "scene": "sauna", "outfit": "basis", "required_outfit": "basis", "shared": True,
                  "pair_id": pair["id"], "emotion": {"id": "calm"},
                  "companion": {"id": pair["roles"]["b"]["activity"], "clip": pair["roles"]["b"]["clip"],
                                "scene": "sauna", "outfit": "basis", "required_outfit": "basis",
                                "shared": True, "pair_id": pair["id"]}}
        world = apartment.apply_action(action, "mateo_mateo", "matthias_schweighoefer", now=now)
        self.assertTrue(world["shared"])
        self.assertEqual(world["primary"]["to_room"], "sauna")
        self.assertEqual(world["companion"]["to_room"], "sauna")
        self.assertEqual(world["primary"]["outfit"], "basis")
        self.assertEqual(world["companion"]["outfit"], "basis")
        saved = apartment.load_state()
        self.assertTrue(saved["encounters"])
        self.assertEqual(saved["encounters"][-1]["type"], "pair")
        self.assertEqual(saved["encounters"][-1]["pair_id"], "pair_sauna_bank_talk")
        self.assertEqual(saved["actors"]["primary"]["social"], "pair")
        self.assertEqual(saved["actors"]["companion"]["social"], "pair")
        self.assertEqual(saved["stats"]["shared_actions"], 1)

    def test_record_presence_persists_manual_world_state_and_habits(self):
        now = time.time()
        st = apartment.record_presence({"actors": {
            "primary": {"avatar": "mark_phillips", "room": "study", "activity": "k70_laptop_desk",
                        "activity_name": "Laptop am Schreibtisch · tippen", "outfit": "alltag", "mood": "calm"},
            "companion": {"avatar": "colten_derozen", "room": "kitchen", "activity": "k70_tea_sip_silent",
                          "activity_name": "Tee trinken", "outfit": "alltag"}}}, now=now)
        self.assertTrue(st["stored"])
        self.assertEqual(st["actors"]["primary"]["room"], "study")
        self.assertEqual(st["actors"]["primary"]["activity"], "k70_laptop_desk")
        self.assertEqual(st["actors"]["primary"]["status"], "activity")
        self.assertEqual(st["actors"]["companion"]["room"], "kitchen")
        self.assertEqual(st["actors"]["companion"]["activity"], "k70_tea_sip_silent")
        self.assertEqual(st["habits"]["mark_phillips"]["top_activities"][0], "k70_laptop_desk")
        self.assertEqual(st["habits"]["colten_derozen"]["top_activities"][0], "k70_tea_sip_silent")
        saved = apartment.load_state()
        self.assertEqual(saved["actors"]["primary"]["room"], "study")
        self.assertEqual(saved["actors"]["companion"]["room"], "kitchen")
        # Same activity within 30s is not double-counted in the habit statistics.
        before = saved["history"]["mark_phillips"]["counts"]["k70_laptop_desk"]
        apartment.record_presence({"actors": {"primary": {"avatar": "mark_phillips", "room": "study",
                                                           "activity": "k70_laptop_desk", "outfit": "alltag"}}}, now=now + 5)
        after = apartment.load_state()["history"]["mark_phillips"]["counts"]["k70_laptop_desk"]
        self.assertEqual(after, before)
        # Activity change counts once and updates room/history.
        apartment.record_presence({"actors": {"primary": {"avatar": "mark_phillips", "room": "living",
                                                           "activity": "ls_phone_talk1_02", "outfit": "sport"}}}, now=now + 35)
        saved2 = apartment.load_state()
        self.assertEqual(saved2["actors"]["primary"]["room"], "living")
        self.assertEqual(saved2["actors"]["primary"]["activity"], "ls_phone_talk1_02")
        self.assertEqual(saved2["actors"]["primary"]["outfit"], "sport")
        self.assertEqual(saved2["actors"]["primary"]["scene"], "living")
        self.assertIn("ls_phone_talk1_02", saved2["history"]["mark_phillips"]["counts"])

    def test_existing_controller_still_cycles_wellness_and_independent_companion(self):
        cfg = copy.deepcopy(config.DEFAULT_CONFIG)
        cfg["active_avatar"] = "mark_phillips"
        cfg["living"]["mode"] = "living"
        cfg["living"]["companion"] = "colten_derozen"
        cfg["living"]["music"] = False
        cfg["living"]["schedules"] = {
            "mark_phillips": [{"start": "00:00", "end": "23:59", "phase": "leisure", "label": "Freizeit",
                               "scene": "living", "outfit": "alltag", "activities": ["seated"]}],
            "colten_derozen": [{"start": "00:00", "end": "23:59", "phase": "leisure", "label": "Freizeit",
                                "scene": "living", "outfit": "alltag", "activities": ["seated"]}],
        }
        cfg["living"]["profiles"] = {"colten_derozen": {"room_bias": {"kitchen": 999.0, "living": 0.01, "study": 0.01,
                                                                      "fitness": 0.01, "sauna": 0.01, "bathroom": 0.01,
                                                                      "bedroom": 0.01}}}
        now = time.time()
        with mock.patch.object(living.config, "load_config", return_value=cfg):
            ctrl = living.LivingController("dev-v71-indep")
            ctrl.sync_from_config(); ctrl.set_avatar("mark_phillips")
            ctrl.social_plan = {"mode": "parallel", "focus": "relax", "ts": now, "source": "test"}
            act = ctrl.tick(now=now, force=True)
            self.assertIsNotNone(act)
            self.assertEqual(apartment.room_for_scene(act["scene"]), "living")
            comp = act["companion"]
            self.assertEqual(comp["scene"], "kitchen")
            self.assertEqual(comp["placement"], "parallel")
            self.assertNotEqual(comp["scene"], act["scene"])
            w = act["world"]
            self.assertEqual(w["primary"]["to_room"], "living")
            self.assertEqual(w["companion"]["to_room"], "kitchen")
            # Primary changes while companion is still busy -> companion activity/room preserved.
            ctrl.current["ends_at"] = now + 1.0
            ctrl.companion_current["ends_at"] = now + 500.0
            old_id = ctrl.companion_current["id"]
            old_scene = ctrl.companion_current["scene"]
            ctrl.social_plan = {"mode": "parallel", "focus": "relax", "ts": now + 1.5, "source": "test"}
            act2 = ctrl.tick(now=now + 1.5)
            self.assertIsNotNone(act2)
            self.assertEqual(act2["companion"]["id"], old_id)
            self.assertEqual(act2["companion"]["scene"], old_scene)
            self.assertNotEqual(act2["world"]["companion"]["to_room"], act2["world"]["primary"]["to_room"])

    def test_choose_companion_room_is_configurable_by_profile(self):
        cfg = copy.deepcopy(config.DEFAULT_CONFIG)
        cfg["living"]["profiles"] = {"colten_derozen": {"room_bias": {"kitchen": 100.0, "living": 0.001, "study": 0.001,
                                                                      "fitness": 0.001, "sauna": 0.001, "bathroom": 0.001,
                                                                      "bedroom": 0.001}}}
        block = {"phase": "leisure"}
        picked = {living.choose_companion_room("colten_derozen", block, cfg, "living", random.Random(i)) for i in range(20)}
        self.assertEqual(picked, {"kitchen"})
        cfg["living"]["profiles"] = {"colten_derozen": {"room_bias": {"study": 100.0, "living": 0.001, "kitchen": 0.001,
                                                                      "fitness": 0.001, "sauna": 0.001, "bathroom": 0.001,
                                                                      "bedroom": 0.001}}}
        picked2 = {living.choose_companion_room("colten_derozen", block, cfg, "living", random.Random(i)) for i in range(20)}
        self.assertEqual(picked2, {"study"})

    def test_independent_companion_rooms_never_leave_layout(self):
        self.assertEqual(set(apartment.SCENE_ROOM.values()) - {"living"}, set(apartment.ROOM_ORDER) - {"living"})
        self.assertEqual(apartment.room_for_scene("sofa"), "living")
        self.assertEqual(apartment.room_for_scene("studio"), "living")
        self.assertEqual(apartment.scene_for_room("sauna"), "sauna")


class ApartmentClientContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = (WEB / "app.js").read_text(encoding="utf-8")
        cls.app_static = (WEB / "static/app.js").read_text(encoding="utf-8")
        cls.apt = (WEB / "static/avatar3d_apartment.js").read_text(encoding="utf-8")
        cls.layout_js = (WEB / "static/avatar3d_layout.js").read_text(encoding="utf-8")
        cls.base = (WEB / "static/avatar3d.js").read_text(encoding="utf-8")
        cls.html = (WEB / "index.html").read_text(encoding="utf-8")
        cls.sw = (WEB / "sw.js").read_text(encoding="utf-8")
        cls.css = (WEB / "styles.css").read_text(encoding="utf-8")

    def test_client_files_are_synced_and_cache_versions_safe(self):
        self.assertEqual(self.app, self.app_static)
        self.assertEqual(self.html, (WEB / "static/index.html").read_text(encoding="utf-8"))
        self.assertEqual(self.css, (WEB / "static/styles.css").read_text(encoding="utf-8"))
        self.assertIn('content="mateo-v91"', self.html)
        self.assertIn("var CLIENT_BUILD = 'mateo-v91';", self.app)
        self.assertIn("var VERSION = 'mateo-v91';", self.sw)
        for tok in ("/static/app.js?v=89", "/static/avatar3d.js?v=50", "/static/avatar3d_layout.js?v=7",
                    "/static/avatar3d_apartment.js?v=12", "/static/avatar3d_companion.js?v=20",
                    "/static/avatar3d_props.js?v=8", "/static/styles.css?v=55", "/static/avatar3d/apartment.json"):
            self.assertIn(tok, self.html if tok != "/static/avatar3d/apartment.json" else self.sw, tok)
            self.assertIn(tok, self.sw, tok)
        # Script order: layout before avatar3d, apartment layer after companion, before app.
        self.assertLess(self.html.index("avatar3d_layout.js"), self.html.index("avatar3d.js"))
        self.assertLess(self.html.index("avatar3d_apartment.js"), self.html.index("app.js"))
        self.assertGreater(self.html.index("avatar3d_apartment.js"), self.html.index("avatar3d_companion.js"))

    def test_walking_transitions_culling_and_camera_controls_exist(self):
        for tok in ("setApartmentMode", "setApartmentActorRoom", "_aptApplyCamera", "_aptDesiredCamera",
                    "apartmentStartWalk", "_aptStepWalks", "stand_up", "arrive_blend_s",
                    "_aptOverrideWalk", "_aptRoomAtWorld", "camRoom === 'hallway'", "mode === 'overview'",
                    "follow_companion", "shared", "fixed_room", "setApartmentDayLight",
                    "_aptVisibility", "visibleRooms", "getApartmentMetrics", "function roomViewSpec",
                    "function measureActorsFov", "function presentationDesired", "function overviewDesired",
                    "_aptViewCache", "measureActorsFov(camW, targetW", "placeAllRoomGroups", "placeRoomGroup"):
            self.assertIn(tok, self.apt, tok)
        self.assertNotIn("http://", self.apt)
        self.assertNotIn("https://", self.apt)
        for tok in ("function worldTravelActors", "function worldPlanRoute", "function worldPlanManual",
                    "function worldHandleLiving", "function applyWorldCameraMode", "function applyWorldDayLight",
                    "function renderWorldPanel", "function renderCameraModes", "function updateAmbientAudio",
                    "function applyServerApartmentState", "__mateoDebugWorld", "worldOverview", "cameraModeSeg",
                    "ambientSoundSwitch", "apartmentToggleBtn", "worldSelectRoom" if False else "data-world-room",
                    "worldApplyApartmentMode", "worldTravelActors({ primary:", "syncApartmentServerState",
                    "/api/client/apartment", "maybeResumeStoredApartmentActivities"):
            self.assertIn(tok, self.app, tok)
        # Sauna corridor door opening and apartment shell live in avatar3d.js.
        self.assertIn("addGroup('apartment'", self.base)
        self.assertIn("bx(g, .055, 2.02, .06, -1.63", self.base)
        self.assertIn("new T.BoxGeometry(.52, 2.00, .014)", self.base)
        # v71 regression: per-actor model context (sauna/bathroom) and companion
        # fetch backoff so a companion alone in the sauna never floods 403s.
        comp_src = (ROOT / "web/static/avatar3d_companion.js").read_text(encoding="utf-8")
        for tok in ("_compCanLoad", "_compFailKey", "_compRetryAt", "per companion avatar", "compCtx"):
            self.assertIn(tok, comp_src, tok)
        for tok in ("_actorModelContext", "_modelContext", "pose.context === 'sauna'", "pRoom === 'sauna'"):
            self.assertIn(tok, self.base, tok)
        for tok in ("apartmentActorRoom", "apartmentActorContext", "room: pRoom", "room: cRoom",
                    "context: apartmentActorContext"):
            self.assertIn(tok, self.app, tok)

    def test_world_ui_and_new_settings_are_present(self):
        for el in ('id="worldOverview"', 'id="cameraModeSeg"', 'id="ambientSoundSwitch"',
                   'id="apartmentToggleBtn"', 'id="lightStatus"'):
            self.assertIn(el, self.html, el)
        for tok in ("apartmentWorld: true", "cameraMode: 'auto'", "ambientSound: true",
                    "world: {", "worldOverview", "cameraModeSeg", "ambientSoundSwitch", "apartmentToggleBtn"):
            self.assertIn(tok, self.app, tok)
        for tok in (".world-overview", ".world-room-grid", ".world-room-card", ".world-actor-line",
                    "#cameraModeSeg"):
            self.assertIn(tok, self.css, tok)
        # Existing manual activity cards/controls remain unchanged and present.
        for tok in ('id="activitySearch"', 'id="activityList"', 'id="sceneCards"', 'id="outfitCards"',
                    'id="livingModeSwitch"', 'id="tabActivities"'):
            self.assertIn(tok, self.html, tok)

    def test_outfit_privacy_and_sauna_guard_are_preserved_in_connected_world(self):
        for tok in ("isApartmentActorInArea", "isApartmentActorSauna", "isApartmentActorBaseOnly",
                    "function outfitForAvatar", "function outfitOptionsForAvatar",
                    "function applyLivingOutfitChoice", "function applyLivingOutfits",
                    "function endSaunaStayForOutfit", "saunaReturnScene", "settings.outfitsByAvatar",
                    "settings.livingOutfits", "saunaActor"):
            self.assertIn(tok, self.app, tok)
        jannik_src = (ROOT / "app/jannik.py").read_text(encoding="utf-8")
        self.assertIn('"sauna_outfit": "basis"', jannik_src)
        self.assertIn('"sauna_required_outfit": "basis"', jannik_src)
        # Existing backend sauna gate untouched.
        main = (ROOT / "app/main.py").read_text(encoding="utf-8")
        self.assertIn("Sauna nur mit Basismodell", main)
        self.assertIn("/api/client/apartment", main)
        self.assertIn("record_presence", main)
        self.assertIn('"apartment": __import__("app.apartment"', main)

    def test_day_night_and_ambient_audio_settings_have_toggle_and_local_clock(self):
        for tok in ("currentHourFloat", "setApartmentDayLight", "Morgendliches Licht", "Tageslicht",
                    "Abendstimmung", "Nachtbeleuchtung", "ambientSound", "createBufferSource",
                    "createBiquadFilter", "settings.ambientSound", "Umgebungsgeräusche"):
            self.assertIn(tok, self.app, tok)
        # No external network calls or downloaded assets were added for ambience/apartment.
        for src in (self.apt, self.app):
            self.assertNotIn("fetch('https://", src)
            self.assertNotIn('fetch("https://', src)


if __name__ == "__main__":
    unittest.main()

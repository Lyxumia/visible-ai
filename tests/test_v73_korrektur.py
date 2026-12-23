"""v73 correction contracts: continuous kitchen/wellness routes, safe anchors,
canvas/aspect sync, manual camera presets and simplified main controls."""
from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path

if not os.environ.get("VISIBLE_DATA"):
    os.environ["VISIBLE_DATA"] = tempfile.mkdtemp(prefix="v73_correction_test_")

from app import apartment

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"


class V73NavigationAndAnchorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lay = apartment.layout()
        cls.grid = apartment._grid()
        cls.props = json.loads((WEB / "static/avatar3d/prop_bindings.json").read_text(encoding="utf-8"))

    def test_default_targets_are_walkable_and_routes_stay_continuous(self):
        rooms = self.lay["room_order"]
        for room in rooms:
            sx, sz = apartment.default_target_world(room)
            self.assertTrue(self.grid["walkable"](sx, sz), ("default not walkable", room))
        for a in rooms:
            sx, sz = apartment.default_target_world(a)
            for b in rooms:
                if a == b:
                    continue
                tx, tz = apartment.default_target_world(b)
                route = apartment.plan_route(sx, sz, tx, tz)
                pts = route["route"]
                self.assertTrue(pts, (a, b))
                for i in range(len(pts) - 1):
                    self.assertTrue(apartment._line_clear(*pts[i], *pts[i + 1]), (a, b, pts[i], pts[i + 1]))

    def test_kitchen_wellness_and_bath_approaches_are_reachable(self):
        checked = 0
        for room in ("kitchen", "sauna"):
            sx, sz = apartment.default_target_world(room)
            for key, a in self.props["scene_anchors"][room].items():
                if not isinstance(a, dict):
                    continue
                tx, tz = apartment.local_to_world(room, float(a["x"]), float(a["z"]))[:2]
                ap = a.get("approach")
                aw = apartment.local_to_world(room, float(ap["x"]), float(ap["z"]))[:2] if ap else None
                route = apartment.plan_route(sx, sz, tx, tz, approach=aw, room=room)
                self.assertTrue(route["route"], (room, key))
                for i in range(len(route["route"]) - 1):
                    self.assertTrue(apartment._line_clear(*route["route"][i], *route["route"][i + 1]), (room, key))
                if aw:
                    self.assertLessEqual(abs(route["target"][0] - aw[0]) + abs(route["target"][1] - aw[1]), 0.03, (room, key))
                checked += 1
        sx, sz = apartment.default_target_world("bathroom")
        for key, a in self.props["bath_anchors"].items():
            ap = a.get("approach")
            tx, tz = apartment.local_to_world("bathroom", float(a["x"]), float(a["z"]))[:2]
            aw = apartment.local_to_world("bathroom", float(ap["x"]), float(ap["z"]))[:2] if ap else None
            route = apartment.plan_route(sx, sz, tx, tz, approach=aw, room="bathroom")
            self.assertTrue(route["route"], ("bathroom", key))
            for i in range(len(route["route"]) - 1):
                self.assertTrue(apartment._line_clear(*route["route"][i], *route["route"][i + 1]), ("bathroom", key))
            checked += 1
        self.assertGreaterEqual(checked, 65)


class V73ClientCorrectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.apt = (WEB / "static/avatar3d_apartment.js").read_text(encoding="utf-8")
        cls.base = (WEB / "static/avatar3d.js").read_text(encoding="utf-8")
        cls.app = (WEB / "app.js").read_text(encoding="utf-8")
        cls.html = (WEB / "index.html").read_text(encoding="utf-8")
        cls.css = (WEB / "styles.css").read_text(encoding="utf-8")
        cls.lay = json.loads((WEB / "static/avatar3d/apartment.json").read_text(encoding="utf-8"))
        cls.props = json.loads((WEB / "static/avatar3d/prop_bindings.json").read_text(encoding="utf-8"))

    def test_proportion_canvas_camera_and_simplified_ui_contracts(self):
        # WebGL buffer follows the CSS viewport and camera aspect instead of a fixed 384x576 fallback.
        for tok in ("_syncCanvasSize", "this.renderer.setSize(cw, ch, false)", "this.camera.aspect = aspect"):
            self.assertIn(tok, self.base, tok)
        # Manual room/activity camera presets and body-envelope FOV fit.
        for tok in ("function roomViewSpec", "function measureActorsFov", "kitchen:aisle", "sauna:bench_lower",
                    "bathroom:tub", "presentationDesired"):
            self.assertIn(tok, self.apt, tok)
        # Simplified main bar + one-level activity picker.
        for el in ('id="quickBar"', 'id="quickAvatar"', 'id="quickCompanion"', 'id="quickOutfit"',
                   'id="quickActivityBtn"', 'id="quickActivityModal"', 'id="quickRoom"',
                   'id="quickCamera"', 'id="quickLivingBtn"'):
            self.assertIn(el, self.html, el)
        for tok in ("function renderQuickBar", "function renderQuickActivityList", "function bindQuickBar",
                    "function quickTravelRoom"):
            self.assertIn(tok, self.app, tok)
        self.assertIn(".quick-bar", self.css)
        self.assertIn("#quickActivityLabel", self.css)
        self.assertEqual((WEB / "app.js").read_bytes(), (WEB / "static/app.js").read_bytes())
        self.assertEqual((WEB / "index.html").read_bytes(), (WEB / "static/index.html").read_bytes())
        self.assertEqual((WEB / "styles.css").read_bytes(), (WEB / "static/styles.css").read_bytes())

    def test_corrected_anchor_sauna_and_kitchen_geometry(self):
        rooms = self.lay["rooms"]
        self.assertEqual(rooms["kitchen"]["default_target_local"], {"x": -0.9, "z": 0.95})
        self.assertEqual(rooms["study"]["default_target_local"], {"x": 0.85, "z": 0.95})
        self.assertEqual(rooms["sauna"]["default_target_local"], {"x": -1.0, "z": -0.05})
        self.assertEqual(rooms["bathroom"]["default_target_local"], {"x": 0.20, "z": 1.05})
        cabin = self.props["scene_geometry"]["sauna"]["cabin"]
        self.assertLess(cabin["glassX1"], cabin["doorX0"])
        self.assertLessEqual(cabin["doorX1"] - cabin["doorX0"], 1.45)
        k = self.props["scene_geometry"]["kitchen"]
        # v80: stool 5 cm further from the island so the seated foot never clips the cabinet.
        self.assertEqual(k["islandStool"], {"x": 0.35, "z": 1.15, "seatY": 0.528})
        # v80: chairs pulled back 26 cm so crossed thighs clear the tabletop underside.
        self.assertEqual([c["z"] for c in k["chairs"]], [-0.50, -0.50])
        for aid in ("bad_bath", "bad_shower", "bad_hair", "bad_leg_waxing", "k70_clean_bathtub"):
            self.assertIn(aid, self.props["bath_anchors"], aid)


if __name__ == "__main__":
    unittest.main()

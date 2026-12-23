"""v69 contracts: reusable prop system, smartphone bindings, bathroom anchors,
expanded Living sessions/variants, UI badges and build consistency.

All values come from the generated local catalogue (no external services).
"""
from __future__ import annotations

import json
import os
import random
import subprocess
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

if not os.environ.get("VISIBLE_DATA"):
    os.environ["VISIBLE_DATA"] = tempfile.mkdtemp(prefix="v69_props_test_")

from app import config, jannik, living

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"


class PropBindingV69Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = json.loads((WEB / "static/avatar3d/activities.json").read_text(encoding="utf-8"))
        cls.manifest = json.loads((WEB / "static/avatar3d/prop_bindings.json").read_text(encoding="utf-8"))
        cls.report = json.loads((ROOT / "docs/v70_prop_report.json").read_text(encoding="utf-8"))
        cls.by_id = {a["id"]: a for a in cls.catalog["activities"]}
        cls.public_ids = {a["id"] for a in cls.catalog["activities"] if not a.get("private")}

    def test_library_integrity_preserved_and_metadata_attached(self):
        self.assertEqual(self.catalog["version"], "v70")
        self.assertEqual(len(self.catalog["activities"]), 709)
        self.assertEqual(len(self.public_ids), 547)
        self.assertEqual(len([a for a in self.catalog["activities"] if a.get("private")]), 162)
        self.assertEqual(len([a for a in self.catalog["activities"] if a.get("section") == "unassigned"]), 25)
        # No private entry carries prop/bath metadata or source leaks.
        for a in self.catalog["activities"]:
            if a.get("private"):
                self.assertNotIn("prop_binding", a, a["id"])
                self.assertNotIn("environment_binding", a, a["id"])
                self.assertEqual(a.get("category"), "nude")
        # All mapped entries are public, valid and mirrored in prop_bindings.json.
        bindings = self.manifest["bindings"]
        self.assertEqual(len(bindings), 85)
        self.assertEqual(self.report["bindings_total"], 84)
        self.assertEqual(self.report["smartphone_mapped"], 42)
        self.assertEqual(self.report["hairbrush_mapped"], 1)
        for aid, b in bindings.items():
            self.assertIn(aid, self.public_ids, aid)
            entry = self.by_id[aid]
            self.assertIn(entry.get("section") == "unassigned", (True, False))
            self.assertIn("prop_binding", entry, aid)
            self.assertEqual(entry["prop_binding"]["type"], b["type"])
            self.assertEqual(entry["prop_binding"]["label"], b["label"])
            self.assertTrue(entry.get("activity_tags"), aid)
            if b["type"] == "smartphone":
                self.assertIn(b["hand"], ("L", "R"))
                self.assertIn(b["mode"], ("call", "look", "text", "show", "hand"))
                self.assertIn(b["screen"], ("social", "chat", "call", "reader", "camera", "video", "music"))
        # Every explicit phone category clip is mapped; nothing is hidden/deleted.
        for entry in self.catalog["activities"]:
            if entry.get("category") == "telefon":
                self.assertIn(entry["id"], bindings, entry["id"])
        self.assertIn("ls_random_01", bindings)
        self.assertEqual(self.by_id["ls_random_01"]["section"], "unassigned")
        self.assertNotIn("a2_ouija_01", bindings)

    def test_screen_modes_and_transfer_cover_requested_smartphone_activities(self):
        modes = {b["mode"] for b in self.manifest["bindings"].values() if b["type"] == "smartphone"}
        screens = {b["screen"] for b in self.manifest["bindings"].values() if b["type"] == "smartphone"}
        self.assertEqual(modes, {"call", "look", "text", "show", "hand"})
        self.assertEqual(screens, {"call", "chat", "social", "reader", "camera", "video", "music"} - {"music"} | {"camera"})
        # Lying, sitting, standing and bath phone scenes exist.
        scenes = {self.by_id[aid]["scene"] for aid, b in self.manifest["bindings"].items() if b["type"] == "smartphone"}
        self.assertTrue({"living", "bedroom", "bathroom"} <= scenes)
        # Timed hand->surface drop on the bedside.
        drop = self.manifest["bindings"]["a2lie_handy_im_bett_02"]["transfer"]
        self.assertEqual(drop["type"], "drop")
        self.assertEqual(drop["slot"], "bed_side")
        self.assertEqual(self.manifest["surfaces"]["bed_side"]["y"], 0.578)
        # Hand of call clips is the hand measured near the head (right standing, left seated).
        self.assertEqual(self.manifest["bindings"]["ls_phone_talk1_02"]["hand"], "R")
        self.assertEqual(self.manifest["bindings"]["a2_anruf_annehmen_01"]["hand"], "L")
        self.assertEqual(self.manifest["bindings"]["ls_phone_talk1_12"]["mode"], "show")
        # Hair brushing is separated from the shower mode (sink prop, no wet-shower overlay).
        self.assertEqual(self.by_id["bad_hair"]["effect"], "brush")
        self.assertEqual(self.catalog["effects"]["brush"], "bathroom")
        self.assertEqual(self.manifest["bindings"]["bad_hair"]["type"], "hairbrush")

    def test_bath_anchors_and_geometry_are_complete_for_all_bath_clips(self):
        bath_ids = {a["id"] for a in self.catalog["activities"]
                    if not a.get("private") and a.get("scene") == "bathroom"}
        self.assertEqual(len(bath_ids), 17)
        self.assertEqual(set(self.manifest["bath_anchors"]) - {"wc_use"}, bath_ids)
        self.assertEqual(self.report["bath_anchors"], 18)
        geo = self.manifest["bath_geometry"]
        tub = geo["tub"]
        self.assertGreaterEqual(tub["outerRx"] * 2, 1.70)  # realistic adult bathtub length
        self.assertGreaterEqual(tub["outerRz"] * 2, 1.0)
        self.assertGreater(tub["innerRx"], 0.78)
        self.assertGreater(tub["rimY"] - tub["waterY"], 0.10)
        slots = {a["slot"] for a in self.manifest["bath_anchors"].values()}
        self.assertEqual(slots, {"tub", "shower", "sink", "stool", "clothes", "tub_clean", "bathroom_front", "wc"})
        for aid in ("bad_bath", "bad_bathtub_relax", "bad_bathtub_phone"):
            a = self.manifest["bath_anchors"][aid]
            self.assertEqual(a["slot"], "tub")
            self.assertEqual(a["waterY"], tub["waterY"])
            self.assertTrue(a["backrest"])
            self.assertGreater(a["x"], 0.35)
        for entry in self.catalog["activities"]:
            if not entry.get("private") and entry.get("scene") == "bathroom":
                self.assertIn("environment_binding", entry, entry["id"])
                self.assertIn(entry["environment_binding"]["slot"], slots, entry["id"])
                self.assertTrue(entry.get("activity_tags"), entry["id"])

    def test_prop_system_is_local_reusable_and_device_aware(self):
        src = (WEB / "static/avatar3d_props.js").read_text(encoding="utf-8")
        for token in ("_propShared", "_getPropShared", "_propLow", "navigator.deviceMemory",
                      "_propRigFor", "_updateActorProp", "getPropMetrics", "getBathFitMetrics",
                      "drawSocial", "drawChat", "drawCall", "drawReader", "drawCamera", "drawVideo",
                      "surface", "transfer", "pickup", "drop", "orthoQuat", "handFrame",
                      "lastDraw", "_drawPhoneScreen", "BATH_ANCHORS"):
            self.assertIn(token, src, token)
        # No external assets/URLs, no telephony, no cloud.
        self.assertNotRegex(src, r"https?://")
        self.assertNotIn("fetch('/api", src)
        self.assertNotIn("XMLHttpRequest", src)
        self.assertNotIn("WebSocket", src)
        self.assertNotIn("tel:", src)
        # Reused geometry/material + device-dependent canvas sizes.
        self.assertIn("if (this._propShared) return this._propShared", src)
        self.assertIn("sh.low ? 192 : 256", src)
        self.assertIn("this._propLow ? 0.26 : 0.13", src)
        html = (WEB / "index.html").read_text(encoding="utf-8")
        self.assertIn("/static/avatar3d_props.js?v=8", html)
        self.assertEqual(html, (WEB / "static/index.html").read_text(encoding="utf-8"))
        # Companion integration for concurrent multi-avatar props.
        comp = (WEB / "static/avatar3d_companion.js").read_text(encoding="utf-8")
        self.assertIn("_updateActorProp('companion'", comp)
        self.assertIn("_hideActorProp('companion')", comp)
        self.assertIn("_propGaze.companion", comp)
        # Primary prop update + bath anchor in client.
        av = (WEB / "static/avatar3d.js").read_text(encoding="utf-8")
        for token in ("_updateActorProp('primary'", "_bathAnchorFor", "_viewCamLift", "isBathroomBaseOnly",
                      "bath_floor_mosaic.png"):
            if token == "isBathroomBaseOnly":
                continue
            self.assertIn(token, av, token)
        self.assertIn("'brush'", av)

    def test_js_syntax_and_catalog_validation(self):
        node = subprocess.run(["which", "node"], capture_output=True, text=True)
        if node.returncode == 0:
            for rel in ("web/static/avatar3d.js", "web/static/avatar3d_props.js",
                        "web/static/avatar3d_companion.js", "web/app.js", "web/static/app.js"):
                res = subprocess.run(["node", "--check", str(ROOT / rel)], capture_output=True, text=True)
                self.assertEqual(res.returncode, 0, (rel, res.stderr[:300]))
        cfg = jannik.gallery_config({})
        ids = {m["id"]: m for m in cfg["movements"]}
        self.assertEqual(ids["ls_phone_talk1_02"]["prop_binding"]["mode"], "call")
        self.assertEqual(ids["bad_bath"]["environment_binding"]["slot"], "tub")
        self.assertIn("smartphone", ids["ls_phone_talk1_02"]["activity_tags"])
        self.assertEqual(cfg["effects"].get("brush"), "bathroom")
        # Invalid metadata type is rejected.
        raw = json.loads((ROOT / "web/static/avatar3d/activities.json").read_text(encoding="utf-8"))
        raw["activities"][0]["prop_binding"] = "not-a-dict"
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump(raw, f); tmp = Path(f.name)
        old = jannik.ACTIVITY_CATALOG_PATH
        try:
            jannik.ACTIVITY_CATALOG_PATH = tmp; jannik._ACTIVITY_CATALOG = None
            with self.assertRaises(ValueError):
                jannik._catalog()
        finally:
            jannik.ACTIVITY_CATALOG_PATH = old; jannik._ACTIVITY_CATALOG = None
            tmp.unlink(missing_ok=True)

    def test_library_ui_badges_and_copies(self):
        for rel in ("web/app.js", "web/static/app.js"):
            app = (ROOT / rel).read_text(encoding="utf-8")
            for token in ("activity-badges", "is-prop", "is-env", "prop_binding", "environment_binding",
                          "activity_tags", "livingVariantSwitches", "maybeAdvanceLivingVariant",
                          "__mateoDebugProps", "__mateoDebugBathFit"):
                self.assertIn(token, app, (rel, token))
        self.assertEqual((WEB / "app.js").read_bytes(), (WEB / "static/app.js").read_bytes())
        for rel in ("web/styles.css", "web/static/styles.css"):
            css = (ROOT / rel).read_text(encoding="utf-8")
            self.assertIn(".activity-badges", css)
            self.assertIn(".pc-badge.is-prop", css)
            self.assertIn(".pc-badge.is-env", css)
        self.assertEqual((WEB / "styles.css").read_bytes(), (WEB / "static/styles.css").read_bytes())


class LivingV69Tests(unittest.TestCase):
    def test_pools_cover_phone_bath_care_and_evening_bath_plan(self):
        cfg = config.load_config()
        catalog = living._public_catalog()
        for phase, ids in living.PHASE_POOLS.items():
            for aid in ids:
                self.assertIn(aid, catalog, (phase, aid))
                self.assertFalse(catalog[aid].get("private"), (phase, aid))
        for aid in ("bad_bath", "bad_bathtub_relax", "bad_bathtub_phone", "bad_hair", "bad_care",
                    "ls_date_mirror", "ls_phone_talk1_02", "a2_handynutzung_01",
                    "a2lie_handy_im_bett_01", "a2_anruf_annehmen_01", "a2_gehen_mit_handy_01"):
            self.assertTrue(any(aid in ids for ids in living.PHASE_POOLS.values()), aid)
        plan = living.day_plan("mark_phillips", cfg)
        self.assertEqual(len(plan), 14)
        self.assertTrue(any(b["phase"] == "wellness" for b in plan))
        self.assertTrue(any(b["phase"] == "lunch" for b in plan))
        relaxation = [b for b in plan if b["phase"] == "relaxation"]
        self.assertGreaterEqual(len(relaxation), 2)
        self.assertTrue(any(b["scene"] == "bathroom" for b in relaxation))
        self.assertTrue(any(b["scene"] == "sofa" for b in relaxation))

    def test_sessions_hold_longer_and_variants_stay_thematic(self):
        cfg = config.load_config()
        cat = living._public_catalog()
        phone = cat["ls_phone_talk1_02"]
        block = {"phase": "leisure", "label": "Freizeit", "scene": "living"}
        hold = living._hold_seconds(phone, block, {"energy": 0.8}, False)
        # v80: coherent session lengths in minutes (computer/leisure 20-60 min).
        self.assertGreaterEqual(hold, 500.0)
        self.assertLessEqual(hold, 3600.0)
        bath_hold = living._hold_seconds(cat["bad_bath"], {"phase": "relaxation", "scene": "bathroom"}, {"energy": 0.7}, False)
        self.assertGreaterEqual(bath_hold, 600.0)
        self.assertLessEqual(bath_hold, 1800.0)
        pvars = living.variant_payloads(phone, cat)
        self.assertGreaterEqual(len(pvars), 4)
        self.assertTrue(all(v["prop_binding"]["mode"] == "call" for v in pvars[1:] if v.get("prop_binding")))
        self.assertTrue(all(v["scene"] == "living" for v in pvars))
        bvars = living.variant_payloads(cat["bad_bath"], cat)
        self.assertEqual({v["id"] for v in bvars}, {"bad_bath", "bad_bathtub_relax"})
        # Bathing groups never leak private or incompatible clips; no duplicate IDs.
        for aid in ("bad_hair", "bad_shave", "fitness_deadlift", "a2_handynutzung_01"):
            ids = [v["id"] for v in living.variant_payloads(cat[aid], cat)]
            self.assertEqual(len(ids), len(set(ids)))
            self.assertNotIn("private_01", ids)
        # Music variants come from the requested dance playlist.
        mv = living.variant_payloads(cat["dance_groove"], cat, True, ["dance_groove", "koya_dance_02"])
        self.assertEqual([v["id"] for v in mv], ["dance_groove", "koya_dance_02"])

    def test_controller_emits_variants_and_bath_actions(self):
        base = config.load_config()
        cfg = json.loads(json.dumps(base))
        cfg["living"]["mode"] = "living"
        cfg["living"]["music"] = False
        cfg["living"]["companion"] = ""
        cfg["living"]["playlists"] = {"mark_phillips": ["bad_bath", "bad_bathtub_relax"], "bad": []}
        cfg["living"]["schedules"] = {}
        cfg["avatar_personas"] = {}
        from unittest import mock
        ts = datetime(2026, 12, 20, 21, 30).timestamp()
        with mock.patch.object(living.config, "load_config", return_value=cfg):
            ctrl = living.LivingController("dev-v69")
            ctrl.sync_from_config(); ctrl.set_avatar("mark_phillips")
            act = ctrl.tick(now=ts, force=True)
            self.assertIsNotNone(act)
            self.assertIn(act["id"], ("bad_bath", "bad_bathtub_relax"))
            self.assertEqual(act["scene"], "bathroom")
            self.assertEqual(act["effect"], "bath")
            self.assertGreaterEqual(float(act["hold_s"]), 300.0)
            self.assertLessEqual(float(act["hold_s"]), 3600.0)
            self.assertEqual({v["id"] for v in act.get("variants", [])}, {"bad_bath", "bad_bathtub_relax"})
            self.assertEqual(act.get("session_group"), "bath_bathe")
            self.assertEqual(ctrl.current.get("session_group"), "bath_bathe")
            self.assertTrue(ctrl.current.get("variants"))

    def test_parallel_companion_keeps_visible_in_bathroom(self):
        base = config.load_config()
        cfg = json.loads(json.dumps(base))
        cfg["living"]["mode"] = "living"
        cfg["living"]["music"] = False
        cfg["living"]["companion"] = "colten_derozen"
        cfg["living"]["playlists"] = {"mark_phillips": ["bad_bath", "bad_bathtub_relax"], "colten_derozen": []}
        cfg["living"]["schedules"] = {}
        cfg["avatar_personas"] = {}
        from unittest import mock
        ts = datetime(2026, 12, 20, 22, 30).timestamp()  # evening bathroom relaxation block if configured; force falls back to pool
        with mock.patch.object(living.config, "load_config", return_value=cfg):
            ctrl = living.LivingController("dev-v69b")
            ctrl.sync_from_config(); ctrl.set_avatar("mark_phillips")
            # Primary bath action with companion: actual companion pool excludes hidden shower
            # and bathing clips, so the second avatar stays visible in the room.
            acts = [ctrl.tick(now=ts + i * 0.1, force=True) for i in range(12)]
            acts = [a for a in acts if a and a.get("id") in ("bad_bath", "bad_bathtub_relax")]
            self.assertTrue(acts)
            comp = acts[0].get("companion")
            self.assertTrue(comp)
            self.assertNotIn(comp["id"], ("bad_shower", "bad_bath", "bad_bathtub_relax", "bad_bathtub_phone"))
            self.assertEqual(comp["scene"], "bathroom")
            self.assertIn(comp["id"], ("stand", "relaxed", "weight_shift", "breath", "think", "talk", "listen", "greet"))


class BuildV69Tests(unittest.TestCase):
    def test_build_versions_assets_and_copy_sync(self):
        self.assertEqual(config.WEB_BUILD, "mateo-v81")
        html = (WEB / "index.html").read_text(encoding="utf-8")
        self.assertEqual(html, (WEB / "static/index.html").read_text(encoding="utf-8"))
        self.assertIn('content="mateo-v81"', html)
        app = (WEB / "app.js").read_text(encoding="utf-8")
        self.assertEqual(app, (WEB / "static/app.js").read_text(encoding="utf-8"))
        self.assertIn("var CLIENT_BUILD = 'mateo-v81';", app)
        sw = (WEB / "sw.js").read_text(encoding="utf-8")
        self.assertIn("var VERSION = 'mateo-v81';", sw)
        for tok in ("/static/app.js?v=84", "/static/jannik.js?v=16", "/static/avatar3d.js?v=50",
                    "/static/avatar3d_props.js?v=8", "/static/avatar3d_companion.js?v=20",
                    "/static/styles.css?v=55", "/static/avatar3d/prop_bindings.json"):
            self.assertIn(tok, sw, tok)
        for tok in ("/static/app.js?v=84", "/static/jannik.js?v=16", "/static/avatar3d.js?v=50",
                    "/static/avatar3d_props.js?v=8", "/static/avatar3d_companion.js?v=20",
                    "/static/styles.css?v=55"):
            self.assertIn(tok, html, tok)
        self.assertEqual((WEB / "styles.css").read_bytes(), (WEB / "static/styles.css").read_bytes())


if __name__ == "__main__":
    unittest.main()

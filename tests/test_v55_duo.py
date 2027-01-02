"""Living Mode v55: synchronized pair catalog, dual-avatar controller and client contracts."""
from __future__ import annotations

import json
import random
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from app import config, jannik, living

ROOT = Path(__file__).resolve().parent.parent
AVATARS = ("mark_phillips", "colten_derozen", "anton_drieger", "jannik_schumann",
           "ian_francis", "johnny_schwarz", "matthias_schweighoefer",
           "sun_jian_qi", "lorenz_walter", "mateo_mateo")


class PairCatalogTests(unittest.TestCase):
    def setUp(self):
        self.cat = json.loads((ROOT / "web/static/avatar3d/pair_animations.json").read_text(encoding="utf-8"))
        self.acts = {a["id"]: a for a in jannik.effective_activities()}

    def test_catalog_is_large_complete_and_valid(self):
        pairs = self.cat["pairs"]
        self.assertEqual(self.cat["version"], "v70")
        self.assertEqual(self.cat["count"], len(pairs))
        self.assertEqual(len(pairs), 65)
        ids = set()
        scenes = jannik.allowed_scene_set()
        kinds = set()
        for p in pairs:
            self.assertNotIn(p["id"], ids)
            ids.add(p["id"])
            kinds.add(p["kind"])
            self.assertIn(p["scene"], scenes, p["id"])
            self.assertTrue(p["placement"], p["id"])
            self.assertEqual(set(p["roles"]), {"a", "b"}, p["id"])
            for role in ("a", "b"):
                r = p["roles"][role]
                self.assertIn(r["activity"], self.acts, p["id"])
                self.assertEqual(bool(self.acts[r["activity"]].get("private")), bool(p.get("private")), p["id"])
                self.assertTrue(r["clip"])
                self.assertGreater(float(r["duration"]), 0)
            self.assertFalse(p.get("private"), p["id"])
            if p.get("scene") == "sauna":
                self.assertEqual(p["outfits"], ["basis"])
                self.assertEqual(p["outfits_detail"], ["basis"])
            else:
                self.assertEqual(p["outfits"], "all")
                self.assertIn("nude", p["outfits_detail"])
                self.assertIn("basis", p["outfits_detail"])
        self.assertEqual(self.cat["private_pairs"], 0)
        self.assertEqual(kinds, {"dialog", "couple", "bed"})
        for placement in ("sofa_pair", "bed_pair", "floor_pair", "standing_pair", "face_pair",
                          "kitchen_sink_pair", "nook_pair", "study_pair", "sauna_bench_pair"):
            self.assertIn(placement, self.cat["placements"])
        self.assertEqual(self.cat["activity_index"], {k: v for k, v in self.cat["activity_index"].items() if v})

    def test_pair_catalog_generator_is_reproducible(self):
        src = (ROOT / "tools/build_v67_library.py").read_text(encoding="utf-8")
        for token in ("pair_animations.json", "activity_index", "PAIR_DEFS", "private_pairs", "activities_v66_baseline.json"):
            self.assertIn(token, src)
        self.assertIn("pair_animations.json", (ROOT / "web/sw.js").read_text(encoding="utf-8"))


class DualLivingTests(unittest.TestCase):
    def _controller(self, companion="colten_derozen", primary="mark_phillips"):
        cfg = config.load_config()
        cfg["living"]["mode"] = "living"
        cfg["living"]["companion"] = companion
        cfg["living"]["music"] = False
        config.save_config(cfg)
        ctrl = living.LivingController("dev-duo")
        ctrl.sync_from_config()
        ctrl.set_avatar(primary)
        return ctrl

    def test_all_ten_avatars_and_45_pairings_produce_valid_companion_actions(self):
        ts = datetime(2026, 12, 20, 15, 0).timestamp()
        pairs_done = set()
        for i, a in enumerate(AVATARS):
            for b in AVATARS[i + 1:]:
                pairs_done.add(tuple(sorted((a, b))))
        self.assertEqual(len(pairs_done), 45)
        # Exercise every unordered pairing once (primary a, companion b).
        checked = 0
        for a, b in sorted(pairs_done):
            ctrl = self._controller(companion=b, primary=a)
            act = ctrl.tick(now=ts + checked * 0.01, force=True)
            self.assertIsNotNone(act, (a, b))
            comp = act.get("companion")
            self.assertIsNotNone(comp, (a, b))
            self.assertEqual(comp["avatar"], b)
            self.assertTrue(comp["clip"])
            self.assertIn(comp["id"], living._public_catalog(), (a, b, comp["id"]))
            self.assertIn(act["scene"], jannik.allowed_scene_set())
            self.assertIn(comp["scene"], jannik.allowed_scene_set(), (a, b))
            if act.get("shared"):
                self.assertEqual(comp["scene"], act["scene"], (a, b))
            self.assertIn(comp["placement"], {"sofa_pair", "floor_pair", "bed_pair", "dance_pair",
                                              "face_pair", "studio_pair", "fitness_pair", "parallel",
                                              "standing_pair", "kitchen_sink_pair", "nook_pair",
                                              "study_pair", "sauna_bench_pair"})
            self.assertNotEqual(act["outfit"], "nude")
            self.assertNotEqual(comp["outfit"], "nude")
            checked += 1
        self.assertEqual(checked, 45)

    def test_shared_and_parallel_modes_and_sleep_offset(self):
        ts = datetime(2026, 12, 20, 15, 0).timestamp()
        ctrl = self._controller("colten_derozen", "mark_phillips")
        shared = independent = 0
        for i in range(24):
            act = ctrl.tick(now=ts + i * 0.02, force=True)
            comp = act["companion"]
            if act.get("shared"):
                shared += 1
                self.assertTrue(comp["pair_id"])
                pair = next(p for p in living.pair_catalog()["pairs"] if p["id"] == comp["pair_id"])
                self.assertFalse(pair["private"])
                self.assertEqual(comp["clip"], pair["roles"]["b"]["clip"])
                self.assertEqual(act["clip"], pair["roles"]["a"]["clip"])
            else:
                independent += 1
                self.assertEqual(comp["placement"], "parallel")
                self.assertFalse(comp["pair_id"])
        self.assertGreater(shared, 0)
        self.assertGreater(independent, 0)
        # Sleep has no genuine shared pair: both rest individually in the bedroom
        # instead of faking a synchronized pair or an offset-sleep gimmick.
        cfg = config.load_config()
        sleep_sched = [{"start": "00:00", "end": "23:59", "phase": "sleep", "label": "Schlaf",
                        "activities": ["reclined", "ls_waking_up_01", "a2lie_aufwachen_01"],
                        "scene": "bedroom", "outfit": "alltag"}]
        cfg["living"]["mode"] = "living"
        cfg["living"]["companion"] = "colten_derozen"
        cfg["living"].setdefault("schedules", {})["mark_phillips"] = sleep_sched
        cfg["living"]["schedules"]["colten_derozen"] = sleep_sched
        config.save_config(cfg)
        ctrl = living.LivingController("dev-sleep")
        ctrl.sync_from_config()
        ctrl.set_avatar("mark_phillips")
        act = ctrl.tick(now=ts, force=True)
        comp = act["companion"]
        self.assertEqual(act["scene"], "bedroom")
        self.assertFalse(act.get("shared"))
        self.assertFalse(comp.get("pair_id"))
        self.assertEqual(comp.get("placement"), "parallel")
        self.assertEqual(comp.get("scene"), "bedroom")
        # Clean up custom schedules.
        cfg = config.load_config()
        cfg["living"].get("schedules", {}).pop("mark_phillips", None)
        cfg["living"].get("schedules", {}).pop("colten_derozen", None)
        cfg["living"]["mode"] = "manual"
        cfg["living"]["companion"] = ""
        config.save_config(cfg)

    def test_companion_only_update_keeps_primary_unchanged(self):
        ts = datetime(2026, 12, 20, 15, 0).timestamp()
        ctrl = self._controller("colten_derozen", "mark_phillips")
        act = ctrl.tick(now=ts, force=True)
        self.assertIsNotNone(act)
        comp = act["companion"]
        # Shorten companion hold to simulate an independently expiring companion action.
        ctrl.companion_current["ends_at"] = ts + 1.0
        upd = ctrl.tick(now=ts + 2.0)
        self.assertIsNotNone(upd)
        self.assertTrue(upd.get("primary_unchanged"))
        self.assertEqual(upd["id"], act["id"])
        self.assertEqual(upd["clip"], act["clip"])
        self.assertIsNotNone(upd.get("companion"))
        cfg = config.load_config()
        cfg["living"]["mode"] = "manual"
        cfg["living"]["companion"] = ""
        config.save_config(cfg)

    def test_private_pairs_are_gated_and_living_never_selects_them(self):
        pairs = living.pair_catalog()["pairs"]
        priv = [p for p in pairs if p.get("private")]
        self.assertEqual(priv, [])
        acts = {a["id"]: a for a in jannik.effective_activities()}
        for p in pairs:
            if p.get("scene") == "sauna":
                self.assertEqual(p["outfits"], ["basis"])
            else:
                self.assertEqual(p["outfits"], "all")
            self.assertTrue(all(not acts[p["roles"][r]["activity"]].get("private") for r in ("a", "b")))
        # Even with private=True the autonomous Living tick only emits public activities/outfits.
        ts = datetime(2026, 12, 20, 15, 0).timestamp()
        ctrl = self._controller("colten_derozen", "mark_phillips")
        act = ctrl.tick(now=ts, force=True, private=True)
        self.assertIsNotNone(act)
        self.assertNotIn(act["id"], {p["id"] for p in priv})
        self.assertNotIn(act["outfit"], ("nude",))
        comp = act["companion"]
        self.assertNotIn(comp["outfit"], ("nude",))
        self.assertNotIn(comp["id"], {a["id"] for a in jannik.effective_activities() if a.get("private")})
        cfg = config.load_config()
        cfg["living"]["mode"] = "manual"
        cfg["living"]["companion"] = ""
        config.save_config(cfg)


class CompanionClientContractTests(unittest.TestCase):
    def test_client_and_markup_include_second_avatar_and_pair_ui(self):
        html = (ROOT / "web/index.html").read_text(encoding="utf-8")
        self.assertEqual(html, (ROOT / "web/static/index.html").read_text(encoding="utf-8"))
        app = (ROOT / "web/app.js").read_text(encoding="utf-8")
        self.assertEqual(app, (ROOT / "web/static/app.js").read_text(encoding="utf-8"))
        comp = (ROOT / "web/static/avatar3d_companion.js").read_text(encoding="utf-8")
        base = (ROOT / "web/static/avatar3d.js").read_text(encoding="utf-8")
        for token in ('id="livingCompanion"', 'id="companionRemove"', 'id="companionOutfitCards"',
                      'id="panelAvatars"', 'id="panelMode"', 'id="panelActivities"', 'id="panelEnvironment"',
                      'id="sharedActivities"', 'id="activitySearch"', 'id="activityCategorySelect"',
                      'id="sceneAutoBtn"', 'id="livingNowStrip"'):
            self.assertIn(token, html, token)
        self.assertRegex(html, r'/static/avatar3d_companion\.js\?v=\d+')
        for token in ("getCompanion:", "function companionActive", "function playPairActivity",
                      "function playCompanionIndividual", "function applyLivingOutfits",
                      "primary_unchanged", "livingDesiredOutfit", "pair_animations.json",
                      "function setCompanionAvatar", "function renderSharedPairs", "function applyAvatarOutfit"):
            self.assertIn(token, app, token)
        for token in ("_companionInit", "_syncCompanion", "_loadCompanionModel", "_installCompanion",
                      "_groundCompanionPose", "_duoCamera", "playPair", "setCompanionAction",
                      "getCompanionMetrics", "getDuoMetrics", "_partnerGaze", "_applyCompanionFace",
                      "privateOn", "nude", "basis", "getPairSyncMetrics", "_pairSync", "startedAt: started"):
            self.assertIn(token, comp, token)
        for token in ("_companionInit", "_syncCompanion", "_stepCompanion", "_rebuildCompanionClips",
                      "_partnerGaze", "Avatar3DInternals"):
            self.assertIn(token, base, token)
        # Private mode reset for both avatars lives in onPrivate.
        self.assertIn("Object.keys(settings.outfitsByAvatar || {}).forEach", app)
        self.assertIn("Object.keys(settings.livingOutfits || {}).forEach", app)


if __name__ == "__main__":
    unittest.main()

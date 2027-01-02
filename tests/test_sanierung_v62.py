"""Sanierung v62/v63: curated offering, scene gating, calmer UI, stable Live Mode."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

from app import config, jannik, living

ROOT = Path(__file__).resolve().parent.parent
AVATARS = ("mark_phillips", "colten_derozen", "anton_drieger", "jannik_schumann",
           "ian_francis", "johnny_schwarz", "matthias_schweighoefer",
           "sun_jian_qi", "lorenz_walter", "mateo_mateo")


class CuratedOfferingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.active = json.loads((ROOT / "web/static/avatar3d/activities.json").read_text(encoding="utf-8"))
        cls.archive = json.loads((ROOT / "web/static/avatar3d/activities_archive_v62.json").read_text(encoding="utf-8"))
        cls.manifest = json.loads((ROOT / "web/static/avatar3d/curated_manifest.json").read_text(encoding="utf-8"))
        cls.by_id = {a["id"]: a for a in cls.active["activities"]}

    def test_archive_keeps_full_catalogue_and_active_set_is_reviewed_subset(self):
        self.assertEqual(len(self.archive["activities"]), 603)
        self.assertEqual(len(self.active["activities"]), 709)
        public = [a for a in self.active["activities"] if not a["private"]]
        private = [a for a in self.active["activities"] if a["private"]]
        self.assertEqual(len(public), 547)
        self.assertEqual(len(private), 162)
        self.assertEqual(self.manifest["active_public"], 547)
        self.assertEqual(self.manifest["active_private"], 162)
        self.assertEqual(self.manifest["archived_public"], 0)
        archived_ids = set(self.manifest["archived_public_ids"])
        self.assertEqual(len(archived_ids), 0)
        # v69 archive baseline is fully preserved; v70 adds 66 public activities on top.
        self.assertTrue({a["id"] for a in self.archive["activities"]} <= {a["id"] for a in self.active["activities"]})
        new_public = {a["id"] for a in self.active["activities"] if not a["private"]} - {a["id"] for a in self.archive["activities"] if not a["private"]}
        self.assertEqual(len(new_public), 66)
        # v68 restores every supported public archive clip (including previously
        # archived ones); unclear clips stay available in the unassigned section.
        for restored in ("fitness_dumbbell", "ballet_pose_04", "stormi_idle_01",
                         "a2sit_sitznickerchen_01", "a2lie_aufwachen_04", "a2_ouija_01",
                         "bad_shave", "bad_care", "ls_phone2_04"):
            self.assertIn(restored, self.by_id)
            self.assertFalse(self.by_id[restored]["private"])
        self.assertEqual(self.by_id["a2_ouija_01"]["section"], "unassigned")
        self.assertIn("ls_sit_chair_04", self.by_id)

    def test_every_active_activity_is_scene_gated_and_reachable(self):
        scenes = {s["id"] for s in self.active["scenes"]}
        effects = set(self.active["effects"])
        for item in self.active["activities"]:
            self.assertIn(item["id"], jannik.MOVEMENTS | jannik.PRIVATE_MOVEMENTS)
            self.assertTrue(item["command"].strip())
            if item["private"]:
                self.assertIsNone(item.get("scene"))
                continue
            self.assertIn(item.get("scene"), scenes, item["id"])
            if item.get("effect"):
                self.assertIn(item["effect"], effects, item["id"])
            if item["category"] == "fitness":
                self.assertEqual(item.get("scene"), "fitness")
                self.assertEqual(item.get("effect"), "workout")
            if item["category"] == "bad":
                self.assertEqual(item.get("scene"), "bathroom")
            # Bedroom is reserved for lying/sleeping clips; no standing/dance there.
            if item.get("scene") == "bedroom":
                self.assertTrue(item["id"].startswith(("a2lie_", "ls_waking_up_", "k70_laptop_bed_", "k70_bed_eat_"))
                                or item["id"] == "reclined", item["id"])
        # Active command phrases resolve unambiguously.
        owners = {}
        for item in self.active["activities"]:
            for phrase in [item["command"], *item["alternatives"], item["name"]]:
                key = jannik.phrase_key(phrase)
                if key:
                    self.assertEqual(owners.get(key, item["id"]), item["id"], (phrase, item["id"]))
                    owners[key] = item["id"]

    def test_living_pools_and_pair_catalog_only_reference_active_clips(self):
        public_ids = {a["id"] for a in self.active["activities"] if not a["private"]}
        for pools in (living.PHASE_POOLS, living.SHARED_POOLS):
            for phase, ids in pools.items():
                self.assertTrue(ids, phase)
                for aid in ids:
                    self.assertIn(aid, public_ids, (phase, aid))
        for aid in living.DEFAULT_MUSIC_PLAYLIST:
            self.assertIn(aid, public_ids)
            self.assertEqual(self.by_id[aid]["category"], "tanz")
        pairs = json.loads((ROOT / "web/static/avatar3d/pair_animations.json").read_text(encoding="utf-8"))
        self.assertEqual(pairs["count"], 65)
        self.assertEqual(pairs["version"], "v70")
        pair_roles = set()
        for pair in pairs["pairs"]:
            self.assertFalse(pair["private"], pair["id"])
            if pair.get("scene") == "sauna":
                self.assertEqual(pair["outfits"], ["basis"])
            else:
                self.assertEqual(pair["outfits"], "all")
            self.assertEqual(pair["participants"], 2)
            for role in ("a", "b"):
                aid = pair["roles"][role]["activity"]
                self.assertIn(aid, self.by_id, pair["id"])
                self.assertFalse(bool(self.by_id[aid]["private"]), pair["id"])
                pair_roles.add(aid)
        # Shared pools contain only activity IDs that are genuine curated pair roles.
        for phase, ids in living.SHARED_POOLS.items():
            self.assertTrue(ids, phase)
            for aid in ids:
                self.assertIn(aid, public_ids, (phase, aid))
                self.assertIn(aid, pair_roles, (phase, aid))

    def test_reclined_uses_safe_bed_edge_and_tinisims_uses_both_arms(self):
        js = (ROOT / "web/static/avatar3d.js").read_text(encoding="utf-8")
        self.assertIn("if (name === 'reclined') return {type: 'bed_edge', yaw: 0};", js)
        self.assertIn("/^(seated|arms_behind_head|crossleg|reclined)$/", js)
        self.assertIn("var angles = [-28 * Math.PI / 180, 28 * Math.PI / 180];", js)
        self.assertIn("b__L_UpperArm__", js)

    def test_all_ten_avatar_models_remain_present_and_protected(self):
        for av in AVATARS:
            for outfit in ("alltag", "sport", "nude", "basis"):
                self.assertTrue((ROOT / f"assets/avatar3d/{av}_{outfit}.glb").is_file(), (av, outfit))
        # v62 glans/hair-card cleanup script and trimmed assets are present.
        fix = (ROOT / "Avatare/Skripte/avatar_glans_fix_v62.py").read_text(encoding="utf-8")
        for token in ("NEAR_THRESHOLD", "TRIM_CARDS", "JannikSchumann", "AntonDrieger", "nude_v62"):
            self.assertIn(token, fix)
        self.assertTrue((ROOT / "Avatare/Skripte/avatar_glans_fix_v62.py").is_file())


class UiAndLiveStabilityTests(unittest.TestCase):
    def test_ui_is_simplified_and_copies_are_synced(self):
        for left, right in (("web/app.js", "web/static/app.js"), ("web/index.html", "web/static/index.html"),
                            ("web/styles.css", "web/static/styles.css")):
            self.assertEqual((ROOT / left).read_text(encoding="utf-8"),
                             (ROOT / right).read_text(encoding="utf-8"), left)
        index = (ROOT / "web/index.html").read_text(encoding="utf-8")
        app = (ROOT / "web/app.js").read_text(encoding="utf-8")
        css = (ROOT / "web/styles.css").read_text(encoding="utf-8")
        self.assertIn('class="sheet-details"', index)
        self.assertIn("Erweitert · Gerät, Wiedergabe, Darstellung &amp; Persönlichkeit", index)
        self.assertIn("Erweiterte Living-Einstellungen", index)
        self.assertIn('id="controlFabs"', index)
        self.assertLess(index.index('id="controlFabs"'), index.index('id="btnSettings"'))
        self.assertIn("#activityCategories", css)
        self.assertIn(".top-chips .chip-mode { display: none; }", css)
        # Activity cards stay compact: no command text in the visible meta line.
        self.assertNotIn("meta.push('Befehl: ' + (entry.command || entry.name));", app)
        self.assertIn("var editBtn = makeEl('button', 'activity-edit', editing ? '×' : '⋯');", app)
        self.assertIn("var showEdit = State.ui.activityEditMode || editing;", app)

    def test_live_mode_holds_selected_mode_and_resumes_after_interaction(self):
        app = (ROOT / "web/app.js").read_text(encoding="utf-8")
        for token in ("modeWanted", "modeHoldUntil", "applyServerModePref",
                      "function resumeLivingAfterTurn()", "resumeLivingAfterTurn()",
                      "window.__mateoDebugResumeLiving", "livingNoteInteraction()",
                      "State.living.modeWanted = mode;"):
            self.assertIn(token, app)
        self.assertEqual(config.DEFAULT_CONFIG["living"]["interaction_resume_s"], 8)
        # Service worker no longer force-navigates open tabs; clients update calmly.
        sw = (ROOT / "web/sw.js").read_text(encoding="utf-8")
        self.assertNotIn("client.navigate", sw)
        self.assertIn("sw-activated", sw)
        self.assertIn("VERSION = 'mateo-v92'", sw)


if __name__ == "__main__":
    unittest.main()

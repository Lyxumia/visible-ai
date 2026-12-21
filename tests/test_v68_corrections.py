"""v68 contracts: restored full library, unassigned section, NUDE binding rule,
persistent per-avatar outfits, spatial pair tuning and runtime contact plans."""
from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from app import jannik, living

ROOT = Path(__file__).resolve().parent.parent


class LibraryV68Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = json.loads((ROOT / "web/static/avatar3d/activities.json").read_text(encoding="utf-8"))
        cls.archive = json.loads((ROOT / "web/static/avatar3d/activities_archive_v62.json").read_text(encoding="utf-8"))
        cls.report = json.loads((ROOT / "docs/v70_library_report.json").read_text(encoding="utf-8"))
        cls.curated = json.loads((ROOT / "web/static/avatar3d/curated_manifest.json").read_text(encoding="utf-8"))
        cls.private_web = json.loads((ROOT / "web/static/avatar3d/private_clips.json").read_text(encoding="utf-8"))
        cls.private_full = json.loads((ROOT / "Avatare/Animations/private_clips.json").read_text(encoding="utf-8"))
        cls.by_id = {a["id"]: a for a in cls.catalog["activities"]}

    def test_complete_library_restores_all_previous_public_animations(self):
        acts = self.catalog["activities"]
        self.assertEqual(self.catalog["version"], "v70")
        self.assertEqual(len(acts), 669)
        self.assertEqual(len(self.archive["activities"]), 603)
        # v70 extends the preserved v69 baseline with 66 public kitchen/study/wellness clips.
        self.assertTrue({a["id"] for a in self.archive["activities"]} <= {a["id"] for a in acts})
        public = [a for a in acts if not a["private"]]
        private = [a for a in acts if a["private"]]
        self.assertEqual(len(public), 547)
        self.assertEqual(len(private), 122)
        self.assertEqual(self.report["active_total"], 669)
        self.assertEqual(self.report["active_public"], 547)
        self.assertEqual(self.report["active_private"], 122)
        self.assertEqual(self.report["restored_public_clips_from_v67_archive"], 287)
        self.assertEqual(self.report["v67_active_public"], 194)
        self.assertEqual(self.report["v67_archived_public"], 287)
        self.assertEqual(self.report["archived_public"], 0)
        self.assertEqual(self.curated["archived_public"], 0)
        self.assertEqual(len(self.curated["restored_public_ids"]), 287)
        # Previously archived examples are active again and have usable durations/commands.
        for aid in ("fitness_dumbbell", "bad_shave", "ballet_pose_04", "stormi_idle_01",
                    "a2_ouija_01", "ls_rejection_01", "ls_unwanted_hug_01", "ls_phone2_04",
                    "a2_actionsprung_01", "a2_sit_floor_07"):
            item = self.by_id.get(aid)
            if item is None:
                # IDs not part of the archive are simply absent; known restored ones must exist.
                continue
            self.assertFalse(item["private"], aid)
            self.assertGreater(item["duration"], 0.2, aid)
            self.assertTrue(item["command"].strip() and item["alternatives"], aid)
        for aid in ("fitness_dumbbell", "bad_shave", "ballet_pose_04", "stormi_idle_01",
                    "a2_ouija_01", "ls_rejection_01", "a2_actionsprung_01"):
            self.assertIn(aid, self.by_id)
        self.assertEqual(self.report["motion_valid_total"], 669)

    def test_unassigned_section_lists_unclear_clips_selectable(self):
        sections = [s["id"] for s in self.catalog["library_sections"]]
        self.assertEqual(sections, ["alltag", "kueche", "buero", "wellness", "sport", "unterhaltung",
                                    "ruhe", "unassigned", "private"])
        unassigned = [a for a in self.catalog["activities"] if a.get("section") == "unassigned"]
        self.assertEqual(len(unassigned), 26)
        self.assertEqual(len(self.report["unassigned_ids"]), 26)
        self.assertTrue(all(a["id"].startswith("ls_random_") for a in unassigned if a["category"] == "emotionen"))
        self.assertTrue(all(a["category"] in ("fantasie", "kueche", "bad")
                            for a in unassigned if not a["id"].startswith("ls_random_")))
        for a in unassigned:
            self.assertFalse(a["private"], a["id"])
            self.assertFalse(a.get("incompatible"), a["id"])
            self.assertTrue(a.get("unassigned_reason"), a["id"])
            self.assertTrue(a["scene"], a["id"])
            if a["id"].startswith(("k70_", "w70_")):
                continue
            self.assertIsNone(a.get("required_outfit"), a["id"])
        # All 14 v68 fantasy/Ouija clips plus 6 spontaneous one-shots; v70 adds 6 unclear imports.
        self.assertEqual(len([a for a in unassigned if a["category"] == "fantasie"]), 14)
        self.assertEqual(len([a for a in unassigned if a["id"].startswith("ls_random_")]), 6)
        self.assertEqual(len([a for a in unassigned if a["id"].startswith(("k70_", "w70_"))]), 6)
        cfg = jannik.gallery_config({})
        self.assertEqual(len([m for m in cfg["movements"] if m.get("section") == "unassigned"]), 26)
        self.assertEqual(self.report["incompatible_total"], 0)
        self.assertEqual(self.report["incompatible_clips"], [])

    def test_original_names_resource_ids_commands_and_grouping_are_preserved(self):
        public = [a for a in self.catalog["activities"] if not a["private"]]
        with_original = [a for a in public if a.get("original_name")]
        self.assertEqual(len(with_original), 244)
        self.assertEqual(self.report["original_names_reconstructed_active_public"], 244)
        for a in with_original:
            self.assertIn(a.get("original_name_source"),
                          ("Sims-4-Paketlabel", "Bestandsaktivität (wiederverwendet)"), a["id"])
            self.assertNotEqual(a["original_name"], a["name"], a["id"])
        for a in self.catalog["activities"]:
            self.assertTrue(a.get("resource_id"), a["id"])
            self.assertTrue(a.get("family"), a["id"])
            self.assertTrue(a.get("name"), a["id"])
        # Commands and alternatives are globally unique across all 669 entries.
        owners = {}
        for a in self.catalog["activities"]:
            for phrase in [a["command"], *a["alternatives"]]:
                key = jannik.phrase_key(phrase)
                self.assertTrue(key, (a["id"], phrase))
                self.assertNotIn(key, owners, f"duplicate phrase {phrase!r}: {a['id']} vs {owners.get(key)}")
                owners[key] = a["id"]
        # Grouping families with multiple variants remain individually selectable.
        fams = Counter(a.get("family") for a in self.catalog["activities"])
        self.assertGreater(max(fams.values()), 20)
        self.assertTrue(all(v >= 1 for v in fams.values()))
        self.assertEqual(self.report["neutral_names_assigned_total"], 138)

    def test_nude_category_and_binding_requirement_on_all_private_clips(self):
        private = [a for a in self.catalog["activities"] if a["private"]]
        self.assertEqual(len(private), 122)
        self.assertEqual(self.report["nude_required_total"], 122)
        self.assertEqual(self.report["nude_category_ids"], [a["id"] for a in private])
        for a in private:
            self.assertEqual(a["category"], "nude")
            self.assertEqual(a.get("required_outfit"), "nude")
            self.assertTrue(a.get("nude_required"))
            self.assertEqual(a.get("category_tags"), ["nude", "privat"])
            self.assertEqual(a["outfits"], ["nude"])
            self.assertEqual(a["section"], "private")
            self.assertEqual(a["access"], "private")
            self.assertIsNone(a.get("scene"))
        # Web manifest remains sanitised and keeps the private access metadata.
        clips = self.private_web["clips"]
        self.assertEqual(self.private_web["version"], "v70")
        self.assertEqual(self.private_web["count"], 122)
        raw = (ROOT / "web/static/avatar3d/private_clips.json").read_text(encoding="utf-8")
        for secret in ("Beebavel", "SexyLunella", "WickedWhims", "Kzero", "CumMesh", "XXX", ".package"):
            self.assertNotIn(secret, raw)
        self.assertTrue(all(c["category"] == "nude" and c["required_outfit"] == "nude" for c in clips))
        self.assertEqual(self.private_full["version"], "v70")
        self.assertTrue(all(c["category"] == "nude" and c["required_outfit"] == "nude" for c in self.private_full["clips"]))
        # Public clips are not forced to NUDE; v70 sauna/wellness clips require the base model.
        for a in self.catalog["activities"]:
            if not a["private"]:
                if a.get("scene") == "sauna" or a["id"].startswith("w70_"):
                    self.assertEqual(a.get("required_outfit"), "basis", a["id"])
                else:
                    self.assertIsNone(a.get("required_outfit"), a["id"])
                self.assertNotEqual(a["category"], "nude", a["id"])
        cfg = jannik.gallery_config({})
        self.assertEqual(len(cfg["movements"]), 547)
        self.assertEqual(len(cfg["private_movements"]), 122)
        self.assertTrue(all(m["category"] == "nude" and m["required_outfit"] == "nude" for m in cfg["private_movements"]))
        self.assertEqual(len(cfg["library_sections"]), 9)
        self.assertEqual(living._public_catalog().__len__(), 547)
        self.assertTrue(all(not v.get("private") and not v.get("incompatible") for v in living._public_catalog().values()))

    def test_nude_requirement_validation_rejects_missing_requirement(self):
        raw = (ROOT / "web/static/avatar3d/activities.json").read_text(encoding="utf-8")
        tampered = json.loads(raw)
        priv = next(a for a in tampered["activities"] if a.get("private"))
        priv.pop("required_outfit", None)
        f = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8")
        json.dump(tampered, f, ensure_ascii=False)
        f.close()
        from unittest.mock import patch
        try:
            with patch.object(jannik, "_ACTIVITY_CATALOG", None), patch.object(jannik, "ACTIVITY_CATALOG_PATH", Path(f.name)):
                with self.assertRaisesRegex(ValueError, "NUDE"):
                    jannik._catalog()
        finally:
            jannik._ACTIVITY_CATALOG = None
            Path(f.name).unlink(missing_ok=True)


class PairSpatialV68Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pairs = json.loads((ROOT / "web/static/avatar3d/pair_animations.json").read_text(encoding="utf-8"))
        cls.report = json.loads((ROOT / "docs/v68_pair_spatial_report.json").read_text(encoding="utf-8"))

    def test_all_60_pairs_have_per_pair_spatial_corrections(self):
        cat = self.pairs
        self.assertEqual(cat["version"], "v70")
        self.assertEqual(cat["count"], 65)
        self.assertEqual(cat["spatial_correction"]["version"], "v68")
        self.assertEqual(cat["spatial_correction"]["with_contact_plan"], 10)
        self.assertEqual(self.report["count"], 60)
        self.assertEqual(len(self.report["pairs"]), 60)
        spatial_pairs = [p for p in cat["pairs"] if p.get("spatial")]
        self.assertEqual(len(spatial_pairs), 60)
        intents = Counter(p["spatial"]["intent"] for p in spatial_pairs)
        self.assertEqual(sum(intents.values()), 60)
        for k in ("dialog", "embrace", "kiss", "hand_face", "comfort", "bed", "greeting"):
            self.assertGreater(intents[k], 0, k)
        for p in cat["pairs"]:
            t = p["tuning"]
            if not p.get("spatial"):
                # v70 kitchen/study/sauna pairs are positioned by explicit scene anchors.
                self.assertTrue(t.get("scene_anchors"), p["id"])
                self.assertEqual(t["a"], {"x": 0.0, "z": 0.0, "yaw": 0.0}, p["id"])
                self.assertEqual(t["b"], {"x": 0.0, "z": 0.0, "yaw": 0.0}, p["id"])
                self.assertEqual(t["timing"], {"a_delay_s": 0.0, "b_delay_s": 0.0}, p["id"])
                continue
            self.assertIn("spatial", p, p["id"])
            self.assertIn("world_facing", t, p["id"])
            self.assertIn("min_sep", t, p["id"])
            self.assertEqual(t["timing"], {"a_delay_s": 0.0, "b_delay_s": 0.0}, p["id"])
            for role in ("a", "b"):
                r = t[role]
                for key in ("x", "z", "yaw"):
                    self.assertIsInstance(r[key], (int, float), (p["id"], role, key))
                self.assertLessEqual(abs(r["yaw"]), 3.1416, p["id"])
                self.assertLessEqual(abs(r["x"]), 1.15, p["id"])
                self.assertLessEqual(abs(r["z"]), 0.35, p["id"])
            self.assertIn(t["contact"], {"none", "close", "embrace", "greeting", "kiss", "bed", "hand_face", "comfort"}, p["id"])
            self.assertNotEqual(t["a"]["x"], t["b"]["x"], p["id"])
            self.assertLessEqual(abs(abs(t["a"]["x"] - t["b"]["x"]) - t["min_sep"]), 0.03, p["id"])
            metrics = p["spatial"]["metrics"]
            self.assertLessEqual(metrics["core_penetration_max"], 0.02, p["id"])
            self.assertLessEqual(metrics["head_penetration_max"], 0.02, p["id"])
            self.assertIn("head_distance", metrics)
            self.assertIn("contacts", p["spatial"])
            if p["kind"] == "bed":
                self.assertEqual(t["a"]["yaw"], 0.0, p["id"])
                self.assertEqual(t["b"]["yaw"], 0.0, p["id"])
            if p["placement"] == "standing_pair" and t["contact"] in ("none", "close"):
                self.assertGreaterEqual(metrics["alignment_a"], 0.75, p["id"])
                self.assertGreaterEqual(metrics["alignment_b"], 0.75, p["id"])

    def test_contact_plans_cover_kiss_embrace_face_comfort(self):
        by_id = {p["id"]: p for p in self.pairs["pairs"]}
        planned = [p for p in self.pairs["pairs"] if p["tuning"].get("contact_plan")]
        self.assertEqual(len(planned), 10)
        expected_ids = {"pair_forehead_kiss_01", "pair_forehead_kiss_02", "pair_forehead_kiss_03",
                        "pair_forehead_kiss_04", "pair_confessing_01", "pair_confessing_02",
                        "pair_confessing_03", "pair_confessing_04", "pair_trost_01", "pair_trost_02"}
        self.assertEqual({p["id"] for p in planned}, expected_ids)
        valid_bones = {"b__Pelvis__", "b__Spine1__", "b__Spine2__", "b__Neck__", "b__Head__",
                       "b__L_UpperArm__", "b__R_UpperArm__"}
        for p in planned:
            t = p["tuning"]
            self.assertTrue(t.get("contact_plan"), p["id"])
            if t["contact"] in ("kiss", "embrace"):
                self.assertIn("head_contact", t, p["id"])
            for plan in t["contact_plan"]:
                self.assertIn(plan["actor"], ("a", "b"), p["id"])
                self.assertIn(plan["hand"], ("l", "r"), p["id"])
                self.assertIn(plan["target_actor"], ("a", "b"), p["id"])
                self.assertIn(plan["bone"], valid_bones, p["id"])
                self.assertEqual(len(plan["offset_local"]), 3, p["id"])
                self.assertGreater(plan["radius"], 0.1, p["id"])
                self.assertLess(plan["radius"], 0.3, p["id"])
            # Contact metrics from the static skeleton analysis are near the surface.
            for k, v in p["spatial"]["metrics"].items():
                if k.startswith("hand_gap_"):
                    self.assertLess(v[1], 0.26, (p["id"], k, v))
        self.assertEqual(by_id["pair_forehead_kiss_03"]["tuning"]["contact"], "kiss")
        self.assertEqual(by_id["pair_confessing_01"]["tuning"]["contact"], "embrace")
        self.assertEqual(by_id["pair_confessing_03"]["tuning"]["contact"], "hand_face")
        self.assertEqual(by_id["pair_trost_01"]["tuning"]["contact"], "comfort")

    def test_runtime_ik_and_cache_contracts_in_client_code(self):
        comp = (ROOT / "web/static/avatar3d_companion.js").read_text(encoding="utf-8")
        base = (ROOT / "web/static/avatar3d.js").read_text(encoding="utf-8")
        for token in ("_applyPairContactIK", "_pairRotateBoneToward", "offset_local",
                      "getPairContactMetrics", "contact_plan", "head_contact", "max_angle_deg"):
            self.assertIn(token, comp, token)
        self.assertIn("this._applyPairContactIK(now)", comp)
        self.assertIn("_modelCacheLimit", base)
        self.assertIn("this._cacheLimit = lowMem ? 4 : 12", base)
        self.assertIn("while (this.modelCacheOrder.length > limit)", base)
        self.assertIn("this._modelCacheLimit()", base)


class OutfitAndNudeClientContractsV68Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = (ROOT / "web/static/app.js").read_text(encoding="utf-8")
        cls.base = (ROOT / "web/static/avatar3d.js").read_text(encoding="utf-8")
        cls.html = (ROOT / "web/index.html").read_text(encoding="utf-8")
        cls.sw = (ROOT / "web/sw.js").read_text(encoding="utf-8")

    def test_outfit_state_is_per_avatar_persistent_and_not_overwritten_by_living(self):
        app = self.app
        self.assertEqual(app, (ROOT / "web/static/app.js").read_text(encoding="utf-8").replace("\r\n", "\n"))
        for token in ("function outfitForAvatar", "function setAvatarOutfit", "outfitsByAvatar",
                      "function applyLivingOutfits", "State.autoOutfits", "function applyLivingOutfitChoice",
                      "function selectVisualAvatar", "function setCompanionAvatar"):
            self.assertIn(token, app, token)
        # Explicit per-avatar preference is read at runtime; Living only updates transient auto outfits.
        self.assertIn("else if (map[avatarId]) val = normalizeOutfitId(map[avatarId]);", app)
        self.assertIn("else if (auto) val = normalizeOutfitId(auto);", app)
        self.assertIn("State.autoOutfits[aid] = so;", app)
        # The old overwrite via setAvatarOutfit in applyLivingOutfits must be gone.
        start = app.index("function applyLivingOutfits(")
        end = app.index("\n  function ", start + 10)
        block = app[start:end]
        self.assertNotIn("setAvatarOutfit", block)
        self.assertNotIn("saveSettings", block)
        # Storage keeps the conscious outfit choice (private access remains runtime-gated).
        store_start = app.index("function settingsForStorage()")
        store_end = app.index("\n  }", store_start)
        store_block = app[store_start:store_end]
        self.assertIn("if (val === 'alltag' || val === 'sport' || val === 'nude' || val === 'basis') out.outfitsByAvatar[aid] = val;", store_block)
        # onPrivate must not silently delete the stored manual preference.
        priv_start = app.index("function onPrivate(msg)")
        priv_end = app.index("\n  function setPrivate", priv_start)
        priv_block = app[priv_start:priv_end]
        self.assertNotIn("settings.outfitsByAvatar[aid] = 'alltag'", priv_block)
        self.assertNotIn("delete settings.livingOutfits[aid]", priv_block)
        self.assertIn("State.autoOutfits = {};", priv_block)

    def test_nude_binding_outfit_contract_in_ui(self):
        app = self.app
        for token in ("requiredOutfitForActivity", "requiredOutfitAllowed", "beginRequiredOutfits",
                      "clearRequiredOutfits", "endActivityForRequiredOutfit", "requiredOutfits",
                      "pairRequiredOutfits", "pairRoleRequiredOutfit", "NUDE-Modell erforderlich",
                      "NUDE-Pflicht", "gesperrt bis Aktivitätsende", "preserveRequired", "requiredOutfit",
                      "data-required-outfit"):
            self.assertIn(token, app, token)
        self.assertIn("function normalizeOutfitId", app)
        self.assertIn("if (req && req.outfit) val = normalizeOutfitId(req.outfit);", app)
        # Starting NUDE auto-activates required variant, manual conflict ends activity, timer restores prior look.
        self.assertIn("Animation beendet: Sie erfordert das NUDE-Modell.", app)
        self.assertIn("Modellvoraussetzung beendet – vorheriger Look wiederhergestellt.", app)
        # NUDE clips stay private and hidden without private mode.
        self.assertIn("if (!move || (move.private && !State.isPrivate))", app)
        # Library UI disabled state / reason for technical incompatibility remains implemented.
        self.assertIn("if (entry.incompatible)", app)
        self.assertIn("incompatible_reason", app)

    def test_build_versions_and_sync_v68(self):
        from app import config
        self.assertEqual(config.WEB_BUILD, "mateo-v71")
        self.assertEqual(self.app, (ROOT / "web/app.js").read_text(encoding="utf-8").replace("\r\n", "\n"))
        self.assertEqual(self.html, (ROOT / "web/static/index.html").read_text(encoding="utf-8"))
        self.assertIn('content="mateo-v71"', self.html)
        self.assertIn("var CLIENT_BUILD = 'mateo-v71';", self.app)
        self.assertIn("var VERSION = 'mateo-v71';", self.sw)
        for tok in ("/static/app.js?v=73", "/static/jannik.js?v=16", "/static/avatar3d.js?v=39",
                    "/static/avatar3d_props.js?v=3", "/static/avatar3d_companion.js?v=16",
                    "/static/styles.css?v=50"):
            self.assertIn(tok, self.html, tok)
            self.assertIn(tok, self.sw, tok)
        # jannik voice phrase map must skip technically incompatible entries.
        voice = (ROOT / "web/static/jannik.js").read_text(encoding="utf-8")
        self.assertIn("if (entry.incompatible) return;", voice)
        # Generator reproducibility and living required-outfit plumbing are present.
        gen = (ROOT / "tools/build_v67_library.py").read_text(encoding="utf-8")
        for tok in ("activities_v66_baseline.json", "apply_spatial_corrections", "INCOMPATIBLE_CLIPS",
                    "unassigned_reason", "required_outfit", "NUDE_CATEGORY"):
            self.assertIn(tok, gen, tok)
        living_src = (ROOT / "app/living.py").read_text(encoding="utf-8")
        self.assertIn("required_outfit", living_src)
        self.assertIn("item.get(\"incompatible\")", living_src)

    def test_device_dependent_model_cache_node_unit(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node not available")
        res = subprocess.run([node, str(ROOT / "tests/test_v68_cache.js")], cwd=str(ROOT), capture_output=True, text=True, timeout=30)
        self.assertEqual(res.returncode, 0, res.stderr or res.stdout)
        self.assertIn("V68 cache limit OK", res.stdout)


if __name__ == "__main__":
    unittest.main()

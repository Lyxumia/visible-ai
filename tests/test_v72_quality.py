"""v72 quality contracts: dynamic full-body camera with occlusion search,
sofa/bed contact grounding, sauna PBR, Jannik/overlay cleanup, pair audit,
scene-animation matrix and visual regression evidence.  All fixtures are local.
"""
from __future__ import annotations
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
DOCS = ROOT / "docs"


def _json(name):
    return json.loads((DOCS / name).read_text(encoding="utf-8"))


class CameraQualityContractsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.apt = (WEB / "static/avatar3d_apartment.js").read_text(encoding="utf-8")
        cls.audit = _json("v72_visual_audit.json")

    def test_manual_camera_presets_and_body_fit_are_present(self):
        for tok in ("function measureActorsFov", "function roomViewSpec", "function presentationDesired",
                    "function overviewDesired", "function defaultAnchor", "function localPoint",
                    "worldToLocalPoint", "root.rotation.y = 0", "setApartmentActorRoom",
                    "_aptViewCache", "measureActorsFov(camW, targetW", "sauna:bench_lower",
                    "kitchen:aisle", "bathroom:tub", "presentationMode", "safe UI margins"):
            self.assertIn(tok, self.apt, tok)
        # Shared pair fits both actors and keeps explicit pair views.
        self.assertIn("aptChooseSettledCamera(this, room, 'pair', [this, this.companion]", self.apt)
        self.assertIn("if (shared) {", self.apt)
        # v74: follow camera clamps into the room or recedes through the real door opening,
        # verified against walls/furniture by the settled camera selector.
        self.assertIn("if (lz > bd.z1 - 0.14)", self.apt)
        self.assertIn("lz = okDoor ? allow : (bd.z1 - 0.14);", self.apt)
        self.assertIn("aptChooseSettledCamera(this, room, actorKey, [actor]", self.apt)
        self.assertIn("function aptCountBlocked", self.apt)

    def test_no_public_clip_leaves_full_body_frame_and_no_visible_occlusion(self):
        v = self.audit["camera_viewport_audit"]
        self.assertEqual(v["violations_ndc_gt_1"], 0)
        self.assertLess(v["max_ndc"], 0.90)
        self.assertGreaterEqual(v["scene_clips_checked"], 540)
        o = self.audit["camera_occlusion_audit"]
        self.assertEqual(o["visible_occlusions_confirmed"], 0)
        self.assertLessEqual(o["strict_occluded"], 4)
        # The 4 strict edge cases must be documented as visually inspected, not hidden.
        self.assertEqual(len(o["visually_checked_edge_cases"]), o["strict_occluded"])

    def test_safe_default_standing_targets_and_anchors(self):
        lay = json.loads((WEB / "static/avatar3d/apartment.json").read_text(encoding="utf-8"))
        self.assertEqual(lay["rooms"]["sauna"]["default_target_local"], {"x": -1.0, "z": -0.05})
        self.assertEqual(lay["rooms"]["bedroom"]["default_target_local"], {"x": 0.0, "z": 1.25})
        self.assertEqual(lay["rooms"]["kitchen"]["default_target_local"], {"x": -0.9, "z": 0.95})
        self.assertEqual(lay["rooms"]["study"]["default_target_local"], {"x": 0.85, "z": 0.95})
        self.assertEqual(lay["rooms"]["bathroom"]["default_target_local"], {"x": 0.20, "z": 1.05})
        for room in ("living", "bedroom", "kitchen", "study", "sauna", "fitness", "bathroom"):
            self.assertIn("default_target_local", lay["rooms"][room])
        # safe anchors set both on room switch and on walk arrival
        self.assertIn("_aptAnchors.primary = defaultAnchor(newPrimaryRoom)", self.apt)
        self.assertIn("_aptAnchors[actorKey === 'companion' ? 'companion' : 'primary']", self.apt)


class SofaAndFurnitureGroundingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.av = (WEB / "static/avatar3d.js").read_text(encoding="utf-8")
        cls.comp = (WEB / "static/avatar3d_companion.js").read_text(encoding="utf-8")
        cls.audit = _json("v72_visual_audit.json")

    def test_sofa_seat_uses_whole_contact_set_and_floor_all_vertices(self):
        for tok in ("var contactSet =", "this.seatIndices", "seatShift < 0.88",
                    "guard++ < 16", "w.depth > 0.008", "liftSeat", "var floorIdxAll = this._furnitureIndices()",
                    "pen.floor.depth > 0.012", "bFloor2"):
            self.assertIn(tok, self.av, tok)
        for tok in ("cContactSet", "seatShift < 0.88", "guard++ < 12", "cLift",
                    "cFloorIdx", "pen.floor.depth > 0.012", "bFloor2"):
            self.assertIn(tok, self.comp, tok)

    def test_sofa_scan_all_avatars_and_companion_within_tolerance(self):
        s = self.audit["sofa_contact_scan"]
        self.assertEqual(s["violations_over_25mm"], 0)
        self.assertEqual(s["primary_variants"], 16)
        self.assertEqual(s["companion_violations_over_25mm"], 0)
        for key in ("mark_phillips/alltag", "jannik_schumann/alltag", "matthias_schweighoefer/alltag",
                    "mark_phillips/sport", "jannik_schumann/sport", "matthias_schweighoefer/sport"):
            self.assertEqual(s["details"][key]["bad_over_25mm"], 0, key)
            self.assertEqual(s["details"][key]["clips"], 117)


class OverlayAndSaunaQualityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.av = (WEB / "static/avatar3d.js").read_text(encoding="utf-8")
        cls.comp = (WEB / "static/avatar3d_companion.js").read_text(encoding="utf-8")
        cls.audit = _json("v72_visual_audit.json")

    def test_overlay_pruning_and_visual_mesh_evidence(self):
        self.assertIn("_pruneOverlayMeshes", self.av)
        self.assertIn("_pruneOverlayMeshes", self.comp)
        self.assertIn("AxillaHair", self.av)
        o = self.audit["overlay_audit"]
        for aid, info in o["avatars"].items():
            self.assertLessEqual(info["axilla_meshes"], 1, aid)
            self.assertEqual(info["body_meshes"], 1, aid)
            self.assertEqual(info["roots"], 1, aid)
            self.assertFalse(info.get("errors"), aid)
        self.assertIn("jannik_ui_switch", o)
        for step in o["jannik_ui_switch"]["steps"]:
            self.assertLessEqual(len(step["axilla"]), 1, step["step"])
            self.assertEqual(step["body"], 1, step["step"])

    def test_sauna_has_procedural_pbr_wood_and_clear_glass_header(self):
        for tok in ("woodSet", "bumpMap: set.bump", "roughnessMap: set.rough",
                    "wWallA", "wBenchA", "stonesA", "stonesB", "heatCoreMat",
                    "FY + 2.115", "glassMat"):
            self.assertIn(tok, self.av, tok)
        self.assertNotIn("FY + 1.62, 0.375", self.av)
        self.assertIn("emissiveIntensity: .08", self.av)
        self.assertTrue((DOCS / "v72_visual/sauna_after_environment.png").is_file())
        self.assertTrue((DOCS / "v72_visual/vorher_nachher_sauna.jpg").is_file())


class PairAndMatrixQualityTests(unittest.TestCase):
    def test_all_65_pairs_stay_in_frame_and_documented(self):
        pairs = _json("v72_pairs.json")["pairs"]
        self.assertEqual(len(pairs), 65)
        self.assertTrue(all(p["ok"] for p in pairs))
        self.assertLess(max(p["camera_fit_max_ndc"] for p in pairs), 1.0)
        far = [c for p in pairs for c in p["contacts"] if c["distance_m"] > 0.70]
        self.assertFalse(far)
        self.assertTrue((DOCS / "v72_visual/sofa_seated.mp4").is_file())
        self.assertTrue((DOCS / "v72_visual/kitchen_dishes.mp4").is_file())

    def test_complete_activity_matrix_669_and_required_columns(self):
        doc = _json("v72_activity_matrix.json")
        s = doc["summary"]
        self.assertEqual(s["total_activities"], 709)
        self.assertEqual(s["public"], 547)
        self.assertEqual(s["private"], 162)
        self.assertEqual(s["pairs_total"], 65)
        self.assertEqual(s["incompatible"], 0)
        self.assertEqual(s["unassigned_marked_in_studio"], 26)
        rows = doc["activities"]
        self.assertEqual(len(rows), 709)
        for col in doc["columns"]:
            self.assertIn(col, rows[0])
        for r in rows:
            self.assertTrue(r["id"] and r["name"] and r["clip"])
            self.assertTrue(r["compatible_scene"] and r["posture"])
            self.assertTrue(r["compatible_avatars"])
            self.assertTrue(r["clothing_requirements"])
            self.assertTrue(r["contact_points"])
            self.assertTrue(r["spatial_anchor"] and r["rotation"])
            if not r["private"]:
                self.assertTrue(r["scene"] and r["visual_check"])
        self.assertTrue((DOCS / "v72_activity_matrix.csv").is_file())
        self.assertTrue((DOCS / "v72_visual/kitchen_dishes_fullbody.png").is_file())
        self.assertTrue((DOCS / "v72_visual/study_laptop_fullbody.png").is_file())
        self.assertTrue((DOCS / "v72_visual/vorher_nachher_wohnzimmer.jpg").is_file())


class PerformanceQualityTests(unittest.TestCase):
    def test_v72_performance_records_exist_and_do_not_regress_grossly(self):
        desk = _json("v72_performance.json")["desktop_edge"]
        self.assertEqual(desk["errors"], [])
        cases = desk["cases"]
        for key in ("fixed_living", "fixed_kitchen", "fixed_study", "fixed_sauna", "fixed_bathroom"):
            self.assertGreaterEqual(cases[key]["avg_fps"], 55.0, key)
            self.assertEqual(cases[key]["samples"], 10)
        mob = _json("v72_performance_mobile.json")
        self.assertEqual(mob["layout"]["rooms"], 7)
        self.assertEqual(mob["layout"]["cameraModes"], 5)
        self.assertLessEqual(mob["layout"]["scrollW"], mob["layout"]["clientW"])
        for key in ("fixed_living", "fixed_kitchen", "fixed_sauna", "overview"):
            self.assertGreaterEqual(mob["cases"][key]["avg_fps"], 50.0, key)


if __name__ == "__main__":
    unittest.main()

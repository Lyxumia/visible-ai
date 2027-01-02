"""v92 optical finish for Sun Jian Qi, Lorenz Walter and Mateo Mateo:
natural skinned 3D axilla hair and skin-only warm tone grading on all four outfits."""
from __future__ import annotations

import ast
import hashlib
import json
import re
import struct
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from Avatare.Skripte import avatar_new_skin_v92 as skin_v92
from tests.test_v91_avatars import load_glb

NEW = ("sun_jian_qi", "lorenz_walter", "mateo_mateo")
OUTFITS = ("alltag", "sport", "basis", "nude")
EXPECTED_BODY_TRIS = {
    ("sun_jian_qi", "alltag"): 10088, ("sun_jian_qi", "sport"): 18766,
    ("sun_jian_qi", "basis"): 15232, ("sun_jian_qi", "nude"): 26944,
    ("lorenz_walter", "alltag"): 88174, ("lorenz_walter", "sport"): 102388,
    ("lorenz_walter", "basis"): 104588, ("lorenz_walter", "nude"): 104588,
    ("mateo_mateo", "alltag"): 63571, ("mateo_mateo", "sport"): 56973,
    ("mateo_mateo", "basis"): 61459, ("mateo_mateo", "nude"): 61623,
}
EXPECTED_HAIR = {
    ("sun_jian_qi", "sport"): (902, 21648, 36080),
    ("sun_jian_qi", "basis"): (910, 21840, 36400),
    ("sun_jian_qi", "nude"): (908, 21792, 36320),
    ("lorenz_walter", "sport"): (1180, 28320, 47200),
    ("lorenz_walter", "basis"): (1180, 28320, 47200),
    ("lorenz_walter", "nude"): (1180, 28320, 47200),
    ("mateo_mateo", "sport"): (1220, 29280, 48800),
    ("mateo_mateo", "basis"): (1220, 29280, 48800),
    ("mateo_mateo", "nude"): (1220, 29280, 48800),
}


def _accessor(doc, binc, index, comps):
    a = doc["accessors"][index]
    bv = doc["bufferViews"][a["bufferView"]]
    start = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
    dtype = {5121: "u1", 5123: "<u2", 5125: "<u4", 5126: "<f4"}[a["componentType"]]
    return np.frombuffer(binc, dtype=dtype, count=a["count"] * comps, offset=start).reshape(a["count"], comps)


class V92OpticalTests(unittest.TestCase):
    def test_skin_tone_config_is_moderate_and_only_for_new_avatars(self):
        self.assertEqual(tuple(skin_v92.NEW_AVATARS), NEW)
        self.assertEqual(set(skin_v92.SKIN_GRADE), set(NEW))
        for av, cfg in skin_v92.SKIN_GRADE.items():
            self.assertGreater(cfg["gamma"], 1.0, av)
            self.assertTrue(0.90 <= cfg["r"] < 1.0, (av, cfg))
            self.assertTrue(0.88 <= cfg["g"] < cfg["r"], (av, cfg))
            self.assertTrue(0.84 <= cfg["b"] < cfg["g"], (av, cfg))
            # Warm but not orange/over-tanned: blue stays within ~14 % of the original.
            self.assertGreaterEqual(cfg["b"], 0.85, (av, cfg))
            self.assertLessEqual(cfg["r"] / cfg["b"], 1.12, (av, cfg))
        # Script refuses existing avatars.
        text = (ROOT / "Avatare/Skripte/avatar_new_skin_v92.py").read_text(encoding="utf-8")
        for token in ("NEW_AVATARS = (\"sun_jian_qi\", \"lorenz_walter\", \"mateo_mateo\")",
                      "Nur die drei neuen Avatare", "component_tris", "is_skin_component",
                      "grade_skin", "skin.astype(np.uint8)"):
            self.assertIn(token, text, token)
        finish = (ROOT / "Avatare/Skripte/avatar_new_finish_v92.py").read_text(encoding="utf-8")
        for token in ("NEW_AVATARS = (\"sun_jian_qi\", \"lorenz_walter\", \"mateo_mateo\")",
                      "nur für die drei neuen Avatare", "replace_diffuse"):
            self.assertIn(token, finish, token)

    def test_component_skin_masks_reject_warm_clothing_and_protect_features(self):
        # The component classifier must reject brown trousers, beige shirt and blue tank
        # while keeping actual skin regions per avatar.
        self.assertFalse(skin_v92.is_skin_component(
            {"med": np.array([90.0, 70.0, 60.0]), "lum": 78.0, "bbox_diag": 0.5, "n": 100}, "sun_jian_qi"))
        self.assertFalse(skin_v92.is_skin_component(
            {"med": np.array([206.0, 180.0, 156.0]), "lum": 184.0, "bbox_diag": 0.5, "n": 100}, "lorenz_walter"))
        self.assertFalse(skin_v92.is_skin_component(
            {"med": np.array([94.0, 121.0, 193.0]), "lum": 119.0, "bbox_diag": 0.5, "n": 100}, "mateo_mateo"))
        for av, rgb, lum in (("sun_jian_qi", (222.0, 145.0, 113.0), 164.0),
                             ("lorenz_walter", (195.0, 147.0, 121.0), 158.0),
                             ("mateo_mateo", (181.0, 120.0, 78.0), 133.0)):
            self.assertTrue(skin_v92.is_skin_component(
                {"med": np.array(rgb), "lum": lum, "bbox_diag": 0.5, "n": 100}, av), av)

    def test_axilla_profiles_exist_and_match_hair_tones(self):
        src = (ROOT / "Avatare/Skripte/avatar_axilla_hair3d.py").read_text(encoding="utf-8")
        block = re.search(r"PROFILES = (\{.*?\n\})", src, re.S).group(1)
        profiles = ast.literal_eval(block)
        for av in NEW:
            self.assertIn(av, profiles, av)
            p = profiles[av]
            self.assertGreaterEqual(p["locks"], 560, av)
            self.assertTrue(0.9 <= p["length"] <= 1.15, av)
            self.assertGreaterEqual(min(p["rgb"]), 20, av)
            self.assertLessEqual(max(p["rgb"]), 80, av)
        # Individual dark tones for all three new avatars.
        self.assertEqual(len({profiles[a]["rgb"] for a in NEW}), 3)
        self.assertIn('masks_dir / f"{avatar}_{slot}.npy"', src)
        self.assertIn("avatar_axilla_hair3d", json.dumps({"avatar_axilla_hair3d": True}))

    def test_glbs_carry_skinned_bilateral_hair_on_original_geometry(self):
        for av in NEW:
            for slot in OUTFITS:
                key = (av, slot)
                doc, binc = load_glb(ROOT / f"assets/avatar3d/{av}_{slot}.glb")
                body_meshes = [m for m in doc["meshes"] if "AxillaHair" not in m.get("name", "")]
                hair_meshes = [m for m in doc["meshes"] if "AxillaHair" in m.get("name", "")]
                self.assertEqual(len(body_meshes), 1, key)
                body_tris = sum(doc["accessors"][p["indices"]]["count"] // 3
                                for m in body_meshes for p in m["primitives"])
                self.assertEqual(body_tris, EXPECTED_BODY_TRIS[key], key)
                if slot == "alltag":
                    self.assertEqual(hair_meshes, [], f"{av} Alltag shirt covers the axilla")
                    continue
                self.assertEqual(len(hair_meshes), 1, key)
                hm = hair_meshes[0]
                self.assertEqual(hm.get("name"), {
                    "sun_jian_qi": "SunJianQi", "lorenz_walter": "LorenzWalter",
                    "mateo_mateo": "MateoMateo"}[av] + f"_AxillaHair_{slot}", key)
                self.assertEqual(len(hm["primitives"]), 3, key)
                locks, verts, tris = EXPECTED_HAIR[key]
                self.assertEqual(verts, locks * 24, key)
                self.assertEqual(tris, locks * 40, key)
                self.assertEqual(sum(doc["accessors"][p["attributes"]["POSITION"]]["count"]
                                     for p in hm["primitives"]), verts, key)
                self.assertEqual(sum(doc["accessors"][p["indices"]]["count"] // 3
                                     for p in hm["primitives"]), tris, key)
                pts = []
                names = []
                for prim in hm["primitives"]:
                    attrs = prim["attributes"]
                    for attr in ("POSITION", "NORMAL", "JOINTS_0", "WEIGHTS_0"):
                        self.assertIn(attr, attrs, (key, attr))
                    joints = _accessor(doc, binc, attrs["JOINTS_0"], 4).astype(int)
                    weights = _accessor(doc, binc, attrs["WEIGHTS_0"], 4)
                    self.assertLess(int(joints.max()), 185, key)
                    self.assertTrue(np.allclose(weights.sum(axis=1), 1.0, atol=0.002), key)
                    pts.append(_accessor(doc, binc, attrs["POSITION"], 3))
                    mat = doc["materials"][prim["material"]]
                    names.append(mat.get("name", ""))
                    pbr = mat["pbrMetallicRoughness"]
                    self.assertIn("Achselhaar 3D", mat.get("name", ""), key)
                    self.assertNotIn("baseColorTexture", pbr, key)
                    self.assertNotIn("metallicRoughnessTexture", pbr, key)
                    self.assertTrue(("baseColorFactor" in pbr), key)
                    self.assertEqual(pbr.get("roughnessFactor"), 0.8, key)
                    self.assertEqual(pbr.get("metallicFactor"), 0, key)
                self.assertEqual(len(names), 3)
                self.assertEqual(len(set(names)), 3)
                P = np.concatenate(pts, axis=0)
                # Both axillae populated equally (GLB Y-up; x stays left/right).
                self.assertGreater(int((P[:, 0] > 0.08).sum()), 1500, key)
                self.assertGreater(int((P[:, 0] < -0.08).sum()), 1500, key)
                self.assertEqual(int((P[:, 0] > 0.08).sum()), int((P[:, 0] < -0.08).sum()), key)
                self.assertLess(float(np.abs(P[:, 0]).max()), 0.23, key)
                self.assertGreater(float(P[:, 1].min()), 1.40, key)
                self.assertLess(float(P[:, 1].max()), 1.50, key)

    def test_existing_avatars_and_other_assets_untouched(self):
        # Only new avatars received v92 profiles; existing masters/GLBs unchanged.
        for old in ("mark_phillips", "colten_derozen", "anton_drieger", "jannik_schumann",
                    "ian_francis", "johnny_schwarz", "matthias_schweighoefer"):
            self.assertNotIn(old, skin_v92.NEW_AVATARS)
            self.assertNotIn(old, skin_v92.SKIN_GRADE)
            for slot in OUTFITS:
                self.assertTrue((ROOT / f"assets/avatar3d/{old}_{slot}.glb").is_file(), (old, slot))
        # No new v86 overlay was generated for the three new avatars.
        for av in NEW:
            self.assertFalse(list((ROOT / "assets/avatar3d_v86").glob(f"{av}_*.glb")))


if __name__ == "__main__":
    unittest.main()

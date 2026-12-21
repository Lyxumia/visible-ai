"""Regression checks for the v54 visual/anatomical corrections.

Covers the fixed sofa/bed seating logic, Mark's rebuilt alltag waistband
geometry and Ian's lightened, torso-matched leg skin with preserved leg hair.
"""
from __future__ import annotations

import io
import json
import struct
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent


def _load_glb(path: Path):
    data = path.read_bytes()
    offset = 12
    doc = binary = None
    while offset < len(data):
        length, kind = struct.unpack_from("<II", data, offset)
        offset += 8
        chunk = data[offset:offset + length]
        offset += length
        if kind == 0x4E4F534A:
            doc = json.loads(chunk.decode("utf-8"))
        elif kind == 0x004E4942:
            binary = chunk
    return doc, binary


def _accessor(doc, binary, index):
    acc = doc["accessors"][index]
    view = doc["bufferViews"][acc["bufferView"]]
    offset = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
    comps = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[acc["type"]]
    dtype = {5126: "<f4", 5123: "<u2", 5125: "<u4", 5121: "u1"}[acc["componentType"]]
    data = np.frombuffer(binary, dtype=dtype, count=acc["count"] * comps, offset=offset)
    return data.reshape(-1, comps) if comps > 1 else data


def _base_texture(doc, binary, skip=("Beinhaar", "Achselhaar")):
    for material in doc.get("materials", []):
        if any(key in material.get("name", "") for key in skip):
            continue
        tex = material.get("pbrMetallicRoughness", {}).get("baseColorTexture")
        if not tex:
            continue
        image = doc["images"][doc["textures"][tex["index"]]["source"]]
        view = doc["bufferViews"][image["bufferView"]]
        start = view.get("byteOffset", 0)
        raw = binary[start:start + view["byteLength"]]
        return np.array(Image.open(io.BytesIO(raw)).convert("RGB"))
    raise AssertionError("Keine Basistextur gefunden")


class V54CorrectionTests(unittest.TestCase):
    def test_ian_leg_skin_matches_torso_tone_in_all_outfits(self):
        for slot in ("alltag", "sport", "nude"):
            doc, binary = _load_glb(ROOT / f"assets/avatar3d/ian_francis_{slot}.glb")
            tex = _base_texture(doc, binary)
            mesh_name = f"IanFrancis_{slot}"
            mesh = next(m for m in doc["meshes"] if m.get("name") == mesh_name)
            prim = mesh["primitives"][0]
            pos = _accessor(doc, binary, prim["attributes"]["POSITION"])
            uv = _accessor(doc, binary, prim["attributes"]["TEXCOORD_0"])
            idx = _accessor(doc, binary, prim["indices"]).astype(int)
            tri = pos[idx.reshape(-1, 3)]
            cen = tri.mean(axis=1)
            uvc = uv[idx.reshape(-1, 3)].mean(axis=1)
            h, w = tex.shape[:2]
            px = np.clip((np.mod(uvc[:, 0], 1.0) * w).astype(int), 0, w - 1)
            py = np.clip((np.mod(uvc[:, 1], 1.0) * h).astype(int), 0, h - 1)
            lum_w = np.array([0.299, 0.587, 0.114])

            def region_lum(mask):
                colors = tex[py[mask], px[mask]].astype(float)
                return float((colors @ lum_w).mean())

            torso = region_lum((cen[:, 1] > 1.1) & (cen[:, 1] < 1.45) & (np.abs(cen[:, 0]) < 0.19))
            legs = region_lum((cen[:, 1] > 0.15) & (cen[:, 1] < 0.8)
                              & (np.abs(cen[:, 0]) > 0.03) & (np.abs(cen[:, 0]) < 0.25))
            self.assertGreater(legs, 120.0, f"{slot}: Beinhaut noch zu dunkel ({legs:.1f})")
            ratio = legs / torso
            self.assertGreater(ratio, 0.90, f"{slot}: Beine weichen vom Oberkörper ab ({ratio:.2f})")

    def test_ian_leg_hair_remains_visible_but_lightened(self):
        import re
        import cv2
        src = (ROOT / "Avatare/Skripte/avatar_hair_v66.py").read_text(encoding="utf-8")
        import ast
        profiles = ast.literal_eval(re.search(r"PROFILES = (\{.*?\n\})", src, re.S).group(1))
        profile = profiles["ian_francis"]
        density, opacity = float(profile["leg_density"]), float(profile["opacity"])
        self.assertGreaterEqual(density, 50000.0)
        self.assertLess(density, 70000.0)
        self.assertLess(opacity, 0.85)
        for slot in ("alltag", "sport", "nude", "basis"):
            doc, binary = _load_glb(ROOT / f"assets/avatar3d/ian_francis_{slot}.glb")
            self.assertFalse(any("LegHair" in mesh.get("name", "") for mesh in doc["meshes"]), slot)
            self.assertFalse(any("Beinhaar 3D" in mat.get("name", "") for mat in doc["materials"]), slot)
            tex = _base_texture(doc, binary)
            # Fine hair strokes remain visibly present in the exposed leg panel.
            roi = tex[3000:3900, 0:1024]
            gray = cv2.cvtColor(roi, cv2.COLOR_RGB2GRAY).astype(np.float32)
            med = cv2.medianBlur(gray.astype(np.uint8), 15).astype(np.float32)
            dark = ((med - gray) > 8.0) & (roi.max(axis=2) > 40)
            self.assertGreater(int(dark.sum()), 80000, slot)
            self.assertLess(int(dark.sum()), 400000, slot)

    def test_mark_alltag_waistband_geometry_tucks_torso_under_shorts(self):
        doc, binary = _load_glb(ROOT / "assets/avatar3d/mark_phillips_alltag.glb")
        mesh = next(m for m in doc["meshes"] if m.get("name") == "MarkPhillips_alltag")
        prim = mesh["primitives"][0]
        pos = _accessor(doc, binary, prim["attributes"]["POSITION"])
        uv = _accessor(doc, binary, prim["attributes"]["TEXCOORD_0"])
        top = ((np.abs(uv[:, 1] - 0.6821) < 0.002) & (np.abs(pos[:, 0]) < 0.06)
               & (pos[:, 2] > 0) & (pos[:, 1] > 1.0) & (pos[:, 1] < 1.12))
        self.assertEqual(int(top.sum()), 3)
        ys = pos[top][:, 1]
        radii = np.hypot(pos[top][:, 0], pos[top][:, 2])
        # Front waistband dips naturally and sits outside the torso rim.
        self.assertTrue(np.all((ys > 1.070) & (ys < 1.080)), ys)
        self.assertTrue(np.all((radii > 0.112) & (radii < 0.118)), radii)
        # The torso rim is tucked inside the shorts shell below the waistband.
        waist = ((pos[:, 1] > 1.045) & (pos[:, 1] < 1.07) & (pos[:, 2] > 0)
                 & (np.abs(pos[:, 0]) < 0.04) & (uv[:, 1] > 0.682) & (uv[:, 1] < 0.72))
        self.assertLess(float(np.hypot(pos[waist][:, 0], pos[waist][:, 2]).max()), 0.110)

    def test_mark_waist_script_is_reproducible(self):
        script = (ROOT / "Avatare/Skripte/avatar_mark_waist.py").read_text(encoding="utf-8")
        for needle in ("rebuild_texture", "fix_geometry", "ztop", "key_blocks", "setw(i, getw(src))"):
            self.assertIn(needle, script)

    def test_seating_uses_fixed_furniture_and_per_clip_placement(self):
        js = (ROOT / "web/static/avatar3d.js").read_text(encoding="utf-8")
        self.assertIn("var top = bed ? 0.55 : 0.44;", js)
        self.assertIn("var centerZ = bed ? -1.50 : -1.13;", js)
        self.assertIn("support.scale.set(1, 1, 1);", js)
        for needle in ("_groundFurniturePose", "SEAT_TUNING", "SOFA_LIE", "_applyLegFold",
                       "bed_edge", "bed_hang", "bed_floor", "camZoom"):
            self.assertIn(needle, js)
        # v57: ls_rejection_14 is a standing clip and is placed in front of the sofa instead of inside it.
        self.assertIn("furniturePenetration", js)


if __name__ == "__main__":
    unittest.main()

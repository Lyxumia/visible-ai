"""Regression checks for Mark: clean glans, lighter matching legs, softer waistband transition."""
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


def _base_texture(slot: str) -> np.ndarray:
    doc, binary = _load_glb(ROOT / f"assets/avatar3d/mark_phillips_{slot}.glb")
    for material in doc.get("materials", []):
        name = material.get("name", "")
        if "Achselhaar" in name or "Beinhaar" in name:
            continue
        tex = material.get("pbrMetallicRoughness", {}).get("baseColorTexture")
        if not tex:
            continue
        image = doc["images"][doc["textures"][tex["index"]]["source"]]
        view = doc["bufferViews"][image["bufferView"]]
        start = view.get("byteOffset", 0)
        raw = binary[start:start + view["byteLength"]]
        return np.array(Image.open(io.BytesIO(raw)).convert("RGB"))
    raise AssertionError(f"Keine Basistextur in mark_phillips_{slot}.glb")


def _accessor(doc, binary, index):
    acc = doc["accessors"][index]
    view = doc["bufferViews"][acc["bufferView"]]
    offset = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
    comps = {"SCALAR": 1, "VEC3": 3, "VEC4": 4}[acc["type"]]
    data = np.frombuffer(binary, dtype="<f4", count=acc["count"] * comps, offset=offset)
    return data.reshape(-1, comps) if comps > 1 else data


class MarkCorrectionTests(unittest.TestCase):
    def test_nude_glans_texture_has_no_added_hair_strokes(self):
        from scipy import ndimage
        img = _base_texture("nude")
        self.assertEqual(img.shape[:2], (4096, 2048))
        box = img[3200:3800, 1020:1600]
        bright = box.max(axis=2) > 25
        labels, count = ndimage.label(bright)
        sizes = [(int((labels == i).sum()), i) for i in range(1, count + 1)]
        island = labels == max(sizes)[1]
        lum = box.mean(axis=2)
        glans_tip = np.zeros_like(island)
        glans_tip[40:230, 300:490] = True
        bottom_tip = np.zeros_like(island)
        bottom_tip[350:500, 280:480] = True
        # The former projected leg-hair clusters on glans and tip are gone.
        self.assertEqual(int((island & glans_tip & (lum < 110)).sum()), 0)
        self.assertEqual(int((island & bottom_tip & (lum < 110)).sum()), 0)

    def test_nude_legs_match_torso_tone_and_basis_keeps_original_base_atlas(self):
        nude = _base_texture("nude")
        basis = _base_texture("basis")
        self.assertFalse(np.array_equal(nude, basis), "basis must keep its original first-version base atlas")
        torso = nude[1700:2700, 0:1024].mean(axis=(0, 1))
        legs = nude[3000:3900, 0:1024].mean(axis=(0, 1))
        lum = lambda rgb: float(rgb[0] * 0.299 + rgb[1] * 0.587 + rgb[2] * 0.114)
        ratio = lum(legs) / lum(torso)
        self.assertGreater(ratio, 0.80, f"legs still too dark vs torso: {legs} / {torso}")

    def test_alltag_waistband_is_curved_and_ribbed_not_flat_pasted_edge(self):
        img = _base_texture("alltag")
        def first_fabric_row(x):
            col = img[2760:2880, x].astype(int)
            rows = np.where((col[:, 2] > col[:, 1] + 3) & (col[:, 0] > col[:, 1] + 1))[0]
            return 2760 + int(rows[0]) if len(rows) else None
        side = first_fabric_row(30)
        front_center = first_fabric_row(274)
        self.assertIsNotNone(side)
        self.assertIsNotNone(front_center)
        self.assertGreater(front_center - side, 15, "waistline must dip smoothly at front centre")
        # Elastic waistband ribbing creates local brightness variation along the band.
        band = img[front_center + 8:front_center + 26, 100:900].mean(axis=2)
        self.assertGreater(float(band.std(axis=1).mean()), 1.2)

    def test_3d_leg_hair_has_no_roots_on_penis_or_glans(self):
        for slot in ("basis", "alltag", "sport", "nude"):
            doc, binary = _load_glb(ROOT / f"assets/avatar3d/mark_phillips_{slot}.glb")
            for mesh in doc["meshes"]:
                if "LegHair" not in mesh.get("name", ""):
                    continue
                pos = _accessor(doc, binary, mesh["primitives"][0]["attributes"]["POSITION"])
                # glTF is Y-up: Blender (x,y,z) -> (x,z,-y); penis/glans core box.
                hit = ((np.abs(pos[:, 0]) < 0.040) & (pos[:, 1] > 0.780) & (pos[:, 2] > 0.030)).sum()
                self.assertEqual(int(hit), 0, slot)

    def test_pipeline_scripts_exclude_genitals_from_leg_hair(self):
        skin = (ROOT / "Avatare/Skripte/avatar_matthias_skin.py").read_text(encoding="utf-8")
        leg = (ROOT / "Avatare/Skripte/avatar_leg_hair3d.py").read_text(encoding="utf-8")
        self.assertIn("ax < 0.050 and y < -0.025 and z > 0.780", skin)
        self.assertIn("abs(x) < 0.050 and y < -0.025 and z > 0.780", leg)
        self.assertIn('"mark_phillips": {"rgb": (97, 72, 52)', leg)


if __name__ == "__main__":
    unittest.main()

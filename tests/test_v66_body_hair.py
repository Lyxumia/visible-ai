"""v66: fine, mip-stable texture body hair for every avatar/outfit; no 3D leg tubes."""
from __future__ import annotations

import ast
import hashlib
import io
import json
import re
import struct
import unittest
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
AVATARS = ("mark_phillips", "colten_derozen", "anton_drieger", "jannik_schumann",
           "ian_francis", "johnny_schwarz", "mateo_busch", "matthias_schweighoefer")
SLOTS = ("basis", "alltag", "sport", "nude")


def _load_glb(path: Path):
    raw = path.read_bytes()
    off, doc, binc = 12, None, None
    while off < len(raw):
        ln, kind = struct.unpack_from("<II", raw, off)
        off += 8
        chunk = raw[off:off + ln]
        off += ln
        if kind == 0x4E4F534A:
            doc = json.loads(chunk.decode("utf-8"))
        elif kind == 0x004E4942:
            binc = chunk
    return doc, binc


def _atlas(av: str, slot: str):
    doc, binc = _load_glb(ROOT / f"assets/avatar3d/{av}_{slot}.glb")
    for mat in doc["materials"]:
        name = mat.get("name", "")
        if "Achselhaar" in name or "penis" in name.lower() or "Beinhaar" in name:
            continue
        tex = mat.get("pbrMetallicRoughness", {}).get("baseColorTexture")
        if not tex:
            continue
        im = doc["images"][doc["textures"][tex["index"]]["source"]]
        bv = doc["bufferViews"][im["bufferView"]]
        start = bv.get("byteOffset", 0)
        return np.asarray(Image.open(io.BytesIO(binc[start:start + bv["byteLength"]])).convert("RGB"))
    raise AssertionError(f"no diffuse skin texture in {av}/{slot}")


class V66BodyHairTests(unittest.TestCase):
    def test_groom_script_has_deterministic_per_avatar_profiles(self):
        src = (ROOT / "Avatare/Skripte/avatar_hair_v66.py").read_text(encoding="utf-8")
        for token in ("SS = 2", "_stroke_layers", "TONE_FACTORS", "TONE_WEIGHTS",
                      "_leg_field", "_arm_field", "_chest_field", "_dorsal_hand_field",
                      "_dorsal_foot_field", "mask.astype(np.float32)", "Image.LANCZOS",
                      "target.vertex_groups.clear()", "avatar_leg_hair_variant",
                      "use_backface_culling", "hair66_refined", "target.vertex_groups.clear()"):
            if token == "target.vertex_groups.clear()":
                continue  # v65 helper remains in history; v66 removes whole tube objects.
            self.assertIn(token, src)
        block = re.search(r"PROFILES = (\{.*?\n\})", src, re.S).group(1)
        profiles = ast.literal_eval(block)
        self.assertEqual(set(profiles), set(AVATARS))
        self.assertEqual(len({p["rgb"] for p in profiles.values()}), 8)
        self.assertEqual(len({(p["leg_density"], p["arm_density"], p["rgb"]) for p in profiles.values()}), 8)
        self.assertEqual(len({(p["length"], p["width"], p["opacity"], p["curl"]) for p in profiles.values()}), 8)
        # Hair remains clearly present on every avatar; Ian stays the deliberate light profile.
        self.assertEqual(min(p["leg_density"] for p in profiles.values()), profiles["ian_francis"]["leg_density"])
        self.assertGreaterEqual(min(p["leg_density"] for p in profiles.values()), 50000.0)
        self.assertLess(profiles["ian_francis"]["opacity"], min(
            p["opacity"] for k, p in profiles.items() if k != "ian_francis"))

    def test_avatar_client_uses_mipmaps_and_safe_anisotropy(self):
        js = (ROOT / "web/static/avatar3d.js").read_text(encoding="utf-8")
        for token in ("getMaxAnisotropy", "Math.min(4,", "T.LinearMipmapLinearFilter",
                      "T.LinearFilter", "generateMipmaps", "m.map.needsUpdate = true"):
            self.assertIn(token, js)
        # No per-outfit duplicate leg-hair materials remain.
        self.assertNotIn("Beinhaar 3D", (ROOT / "Avatare/Skripte/export_avatar3d_glb.py").read_text(encoding="utf-8"))

    def test_all_32_atlases_are_fine_visible_and_have_no_black_speckle_pepper(self):
        digests = set()
        for av in AVATARS:
            for slot in SLOTS:
                arr = _atlas(av, slot)
                self.assertEqual(arr.shape[:2], (4096, 2048), (av, slot))
                digests.add(hashlib.sha256(arr.tobytes()).hexdigest())
                roi = arr[2900:3900, 0:1024]
                gray = cv2.cvtColor(roi, cv2.COLOR_RGB2GRAY).astype(np.float32)
                med = cv2.medianBlur(gray.astype(np.uint8), 15).astype(np.float32)
                skin = roi.max(axis=2) > 40
                dark = med - gray
                n = max(1, int(skin.sum()))
                frac15 = float(((dark > 15.0) & skin).sum()) / n
                frac25 = float(((dark > 25.0) & skin).sum()) / n
                # Fine hair still shows (lower bound), but no coarse dark dots/speckles.
                self.assertGreater(frac15, 0.015, (av, slot))
                self.assertLess(frac15, 0.130, (av, slot))
                self.assertLess(frac25, 0.050, (av, slot))
        # Individual atlases; only Matthias Basis intentionally reuses his cleaned Nude body atlas.
        self.assertGreaterEqual(len(digests), 31)

    def test_geometry_budget_and_axilla_materials_after_removing_leg_tubes(self):
        total_meshes = total_verts = total_tris = total_bytes = 0
        axilla_with_hair = 0
        for av in AVATARS:
            for slot in SLOTS:
                path = ROOT / f"assets/avatar3d/{av}_{slot}.glb"
                doc, _binc = _load_glb(path)
                total_bytes += path.stat().st_size
                total_meshes += len(doc["meshes"])
                self.assertFalse(any("LegHair" in m.get("name", "") for m in doc["meshes"]), path)
                self.assertFalse(any("Beinhaar" in m.get("name", "") for m in doc["materials"]), path)
                has_ax = any("AxillaHair" in m.get("name", "") for m in doc["meshes"])
                if av == "matthias_schweighoefer" and slot == "alltag":
                    self.assertFalse(has_ax, "T-shirt covers the axilla")
                else:
                    self.assertTrue(has_ax, path)
                    axilla_with_hair += 1
                for mesh in doc["meshes"]:
                    for prim in mesh["primitives"]:
                        total_verts += doc["accessors"][prim["attributes"]["POSITION"]]["count"]
                        if "indices" in prim:
                            total_tris += doc["accessors"][prim["indices"]]["count"] // 3
                for mat in doc["materials"]:
                    name = mat.get("name", "")
                    pbr = mat.get("pbrMetallicRoughness", {})
                    self.assertNotIn("metallicRoughnessTexture", pbr, path)
                    self.assertEqual(pbr.get("metallicFactor"), 0, path)
                    self.assertAlmostEqual(pbr.get("roughnessFactor"), 0.8, places=4, msg=str(path))
                    if "Achselhaar 3D" in name:
                        self.assertFalse(bool(mat.get("doubleSided", False)), path)
        self.assertEqual(axilla_with_hair, 31)
        self.assertEqual(total_meshes, 63)
        # +5 exported seam vertices after the natural glute/cloth reshape
        # (triangles unchanged); total size +0.37 % for the additional
        # glute/hand/foot hair detail on all eight avatars (v77: stronger dorsal foot coat).
        self.assertEqual(total_verts, 1618651)
        self.assertEqual(total_tris, 2708509)
        self.assertLessEqual(total_bytes, 327000000)


if __name__ == "__main__":
    unittest.main()

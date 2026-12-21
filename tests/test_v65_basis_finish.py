"""v65: Basis glans hair cleanup, Sport axilla hair on Basis/Nude, Jannik/Johnny dorsal hair."""
from __future__ import annotations

import hashlib
import io
import json
import struct
import unittest
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from test_v60_textures import _body_diffuse, _glb_images

ROOT = Path(__file__).resolve().parent.parent
AVATARS = ("mark_phillips", "colten_derozen", "anton_drieger", "jannik_schumann",
           "ian_francis", "johnny_schwarz", "mateo_busch", "matthias_schweighoefer")
GLANS_BOX = {
    "jannik_schumann": (1050, 3385, 1134, 3520),
    "colten_derozen": (1051, 3395, 1146, 3520),
    "mateo_busch": (1051, 3395, 1146, 3515),
    "matthias_schweighoefer": (845, 558, 928, 692),
}
ROIS = {"hand": (1040, 2860, 2048, 3190), "foot": (0, 3750, 1024, 4096)}


def _axilla_signature(path: Path):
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
    mi = next(i for i, m in enumerate(doc["meshes"]) if "AxillaHair" in m.get("name", ""))
    mesh = doc["meshes"][mi]
    node = next(n for n in doc["nodes"] if n.get("mesh") == mi and "skin" in n)
    skin = doc["skins"][node["skin"]]
    joints = [doc["nodes"][j].get("name") for j in skin["joints"]]

    def acc(index):
        a = doc["accessors"][index]
        bv = doc["bufferViews"][a["bufferView"]]
        start = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
        dt = {5121: np.uint8, 5123: np.uint16, 5126: np.float32}[a["componentType"]]
        nc = {"SCALAR": 1, "VEC3": 3, "VEC4": 4}[a["type"]]
        return np.frombuffer(binc, dtype=dt, count=a["count"] * nc, offset=start).reshape(a["count"], nc)

    out = []
    for prim in mesh["primitives"]:
        mat = doc["materials"][prim["material"]]["name"]
        pos = acc(prim["attributes"]["POSITION"])
        j = acc(prim["attributes"]["JOINTS_0"]).astype(int)
        w = acc(prim["attributes"]["WEIGHTS_0"])
        names = tuple(tuple(sorted(joints[i] for i in row)) for row in j)
        out.append((mat, hashlib.sha256(pos.tobytes()).hexdigest(),
                    hashlib.sha256(w.tobytes()).hexdigest(),
                    hashlib.sha256(repr(names).encode()).hexdigest()))
    return out


def _basis_body_image(av: str):
    doc, imgs = _glb_images(ROOT / f"assets/avatar3d/{av}_basis.glb")
    if av == "matthias_schweighoefer":
        mat = next(m for m in doc["materials"] if "penis" in m["name"].lower())
        tex = mat["pbrMetallicRoughness"]["baseColorTexture"]
        src = doc["textures"][tex["index"]]["source"]
        name = doc["images"][src]["name"]
        raw = imgs[name]
    else:
        _name, raw = _body_diffuse(imgs)
    return np.asarray(Image.open(io.BytesIO(raw)).convert("RGBA"))


def _hair_pixels(arr, roi) -> int:
    x0, y0, x1, y1 = roi
    a = arr[y0:y1, x0:x1, :3]
    g = cv2.cvtColor(a, cv2.COLOR_RGB2GRAY).astype(np.float32)
    bg = cv2.medianBlur(g.astype(np.uint8), 15).astype(np.float32)
    return int(((np.clip((bg - g) / np.maximum(bg, 1), 0, 1) > 0.08) & (a.max(2) > 24)).sum())


class V65BasisFinishTests(unittest.TestCase):
    def test_axilla_hair_in_basis_and_nude_matches_sport_for_all_eight(self):
        for av in AVATARS:
            sport = _axilla_signature(ROOT / f"assets/avatar3d/{av}_sport.glb")
            self.assertEqual(_axilla_signature(ROOT / f"assets/avatar3d/{av}_basis.glb"), sport, (av, "basis"))
            self.assertEqual(_axilla_signature(ROOT / f"assets/avatar3d/{av}_nude.glb"), sport, (av, "nude"))
        # Matthias Alltag remains shirt-only (no AxillaHair mesh).
        doc, _ = _glb_images(ROOT / "assets/avatar3d/matthias_schweighoefer_alltag.glb")
        self.assertFalse(any("AxillaHair" in m.get("name", "") for m in doc.get("meshes", [])))

    def test_basis_glans_has_no_ragged_dark_hair_line(self):
        expected = {
            "jannik_schumann": "b7ea66f694dc57c357eaab3e444c2878dbca010a07a4c06a56650c24c0036de9",
            "colten_derozen": "d2658fe62c5ba91e95dcf66f5a243b008a98621cd5bddc6d12e1ed4ba13a0572",
            "mateo_busch": "9dbd4e64d17884de04d46b505f5e04b59acd1d9a29c55f30c783a077284bd299",
            "johnny_schwarz": "ca4439503ed43a82df09e5df07e3dee4e112c4c418e724a22acdce10355ebc1a",
        }
        for av, digest in expected.items():
            arr = _basis_body_image(av)
            self.assertEqual(hashlib.sha256(arr.tobytes()).hexdigest(), digest, av)
        for av, (x0, y0, x1, y1) in GLANS_BOX.items():
            arr = _basis_body_image(av)
            roi = arr[y0:y1, x0:x1, :3]
            g = cv2.cvtColor(roi, cv2.COLOR_RGB2GRAY).astype(np.float32)
            bg = cv2.medianBlur(g.astype(np.uint8), 21).astype(np.float32)
            dark = bg - g
            self.assertLessEqual(int((dark > 8).sum()), 2, av)
            self.assertLessEqual(float(dark.max()), 12.0, av)
        # Nude glans textures stay untouched (only Nude axilla geometry changes).
        nude_hashes = {
            "jannik_schumann": "523e3433d2e231011ab429bc3bf6790a6f94ec27558b3f6aced662e4094537ce",
            "colten_derozen": "1a6ed6d1becead8b52c725d4fd1848c78c2b09b6ecc50a96b48c08c8fee7a364",
            "mateo_busch": "50d51530cba86cbf1ed12f0c5b7f4574567cbf5c1f43252ed999a4172d5c7179",
        }
        for av, digest in nude_hashes.items():
            doc, imgs = _glb_images(ROOT / f"assets/avatar3d/{av}_nude.glb")
            _n, raw = _body_diffuse(imgs)
            arr = np.asarray(Image.open(io.BytesIO(raw)).convert("RGBA"))
            self.assertEqual(hashlib.sha256(arr.tobytes()).hexdigest(), digest, av)

    def test_jannik_and_johnny_dorsal_hair_on_basis_and_nude(self):
        coverage = {
            "jannik_schumann": {"hand": (15000, 30000), "foot": (30000, 50000)},
            "johnny_schwarz": {"hand": (12000, 30000), "foot": (25000, 45000)},
        }
        for av in ("jannik_schumann", "johnny_schwarz"):
            for slot in ("basis", "nude"):
                doc, imgs = _glb_images(ROOT / f"assets/avatar3d/{av}_{slot}.glb")
                _n, raw = _body_diffuse(imgs)
                arr = np.asarray(Image.open(io.BytesIO(raw)).convert("RGBA"))
                for region, roi in ROIS.items():
                    count = _hair_pixels(arr, roi)
                    lo, hi = coverage[av][region]
                    self.assertGreaterEqual(count, lo, (av, slot, region))
                    self.assertLessEqual(count, hi, (av, slot, region))
        # Jannik Basis matches the regenerated Sport/Nude dorsal hair.
        arr = _basis_body_image("jannik_schumann")
        self.assertEqual(hashlib.sha256(arr[2860:3190, 1040:2048].tobytes()).hexdigest(),
                         "4117cd8865b777a7116e22ec1f2470062c21ce6584f1fe9b73b8747fccb858f9")
        self.assertEqual(hashlib.sha256(arr[3750:4096, 0:1024].tobytes()).hexdigest(),
                         "f0bf699ca5b15ed96f7171fc9c2330a61e737e7dea40c07d67be931d48b5e77f")
        arr = _basis_body_image("johnny_schwarz")
        self.assertEqual(hashlib.sha256(arr[2860:3190, 1040:2048].tobytes()).hexdigest(),
                         "df0a620ef3a31b4418c474007e8064ce6a4c10a923d961288a169188979fa1de")
        self.assertEqual(hashlib.sha256(arr[3750:4096, 0:1024].tobytes()).hexdigest(),
                         "b0d071f3738e4d5d9364116cf1926e6aed544bbb902ad368ebea74cfc70c8a65")

    def test_leg_hair_and_documented_materials_stay_present(self):
        src = (ROOT / "Avatare/Skripte/avatar_v65_finish.py").read_text(encoding="utf-8")
        for token in ("GLANS_BOX", "DORSAL_SOURCE", "AxillaHair_sport", "_copy_axilla",
                      "MatthiasSchweighofer_penis_basis_v65", "target.vertex_groups.clear()"):
            self.assertIn(token, src)
        for av in AVATARS:
            for slot in ("basis", "nude", "sport", "alltag"):
                doc, _ = _glb_images(ROOT / f"assets/avatar3d/{av}_{slot}.glb")
                if av == "matthias_schweighoefer" and slot == "alltag":
                    continue
                self.assertTrue(any("AxillaHair" in m.get("name", "") for m in doc["meshes"]), (av, slot))
                self.assertTrue(any("LegHair" in m.get("name", "") for m in doc["meshes"]), (av, slot))


if __name__ == "__main__":
    unittest.main()

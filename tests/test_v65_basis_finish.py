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
            "jannik_schumann": "3825a44962981d4939d9e8d99c09ad9ed12cbaa8b7d7337fb28bc1f8c794dcf3",
            "colten_derozen": "e585d2b413d52d81b6e30a2de01e6ae591c1edfd4e3201216e0096fbd470246b",
            "mateo_busch": "3f1b64876536eed65865d968bbcd4187ea56a4401eb977b0ce854d85327e41bd",
            "johnny_schwarz": "68ce01aaf9f1dcdabca1762dce9b31766ef5b63d0b3ca5709a7be82cce41b668",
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
            "jannik_schumann": "26d14d26605d34998707565879e66597e2b14cdb2a4ddef70baa1d88d91e8f18",
            "colten_derozen": "c254cd255e5a02ef9cc9174299a5b38a7838ab8e2565e339defbdb1c0cc38505",
            "mateo_busch": "85da4ad5eb6b57c72ba15d8ccc8a528792a4238445cb4f90297bfe40b179db1d",
        }
        for av, digest in nude_hashes.items():
            doc, imgs = _glb_images(ROOT / f"assets/avatar3d/{av}_nude.glb")
            _n, raw = _body_diffuse(imgs)
            arr = np.asarray(Image.open(io.BytesIO(raw)).convert("RGBA"))
            self.assertEqual(hashlib.sha256(arr.tobytes()).hexdigest(), digest, av)

    def test_jannik_and_johnny_dorsal_hair_on_basis_and_nude(self):
        coverage = {
            "jannik_schumann": {"hand": (8000, 14000), "foot": (18000, 28000)},
            "johnny_schwarz": {"hand": (6000, 11000), "foot": (14000, 25000)},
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
                         "131bf5c63945b06a5ee3873467334a35b09941756fbeecf9712f7057bc494bcf")
        self.assertEqual(hashlib.sha256(arr[3750:4096, 0:1024].tobytes()).hexdigest(),
                         "30a8e219e107b40cb4599bff20c9d8e557d029ffb826738e9a18c3d621b1caad")
        arr = _basis_body_image("johnny_schwarz")
        self.assertEqual(hashlib.sha256(arr[2860:3190, 1040:2048].tobytes()).hexdigest(),
                         "3df4f3a329ec41ef42cb4035f790e299031747952ab8ca5ef4b626f80a2375dc")
        self.assertEqual(hashlib.sha256(arr[3750:4096, 0:1024].tobytes()).hexdigest(),
                         "4d22d2ea5c523c04dc66a66fa5537a85456d82570d939394fa5bc44760ff6bd8")

    def test_v66_fine_hair_and_axilla_replace_leg_tubes(self):
        v65 = (ROOT / "Avatare/Skripte/avatar_v65_finish.py").read_text(encoding="utf-8")
        for token in ("GLANS_BOX", "DORSAL_SOURCE", "AxillaHair_sport", "_copy_axilla",
                      "MatthiasSchweighofer_penis_basis_v65", "target.vertex_groups.clear()"):
            self.assertIn(token, v65)
        v66 = (ROOT / "Avatare/Skripte/avatar_hair_v66.py").read_text(encoding="utf-8")
        for token in ("SS = 2", "_stroke_layers", "_leg_field", "_arm_field", "_chest_field",
                      "_dorsal_hand_field", "_dorsal_foot_field", "TONE_FACTORS", "mask.astype(np.float32)",
                      "Image.LANCZOS", "avatar_leg_hair_variant"):
            self.assertIn(token, v66)
        for av in AVATARS:
            for slot in ("basis", "nude", "sport", "alltag"):
                doc, _ = _glb_images(ROOT / f"assets/avatar3d/{av}_{slot}.glb")
                self.assertFalse(any("LegHair" in m.get("name", "") for m in doc.get("meshes", [])), (av, slot))
                self.assertFalse(any("Beinhaar 3D" in m.get("name", "") for m in doc.get("materials", [])), (av, slot))
                if av == "matthias_schweighoefer" and slot == "alltag":
                    self.assertFalse(any("AxillaHair" in m.get("name", "") for m in doc.get("meshes", [])), (av, slot))
                    continue
                self.assertTrue(any("AxillaHair" in m.get("name", "") for m in doc.get("meshes", [])), (av, slot))

if __name__ == "__main__":
    unittest.main()

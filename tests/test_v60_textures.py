"""v60: restore original pubic hair, clean penile hair/shadow, verify all 8 base models."""
from __future__ import annotations

import hashlib
import io
import json
import struct
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
RESTORED = ("mateo_busch", "matthias_schweighoefer", "johnny_schwarz",
            "ian_francis", "jannik_schumann", "colten_derozen")
HAIR_TRIMMED = ("jannik_schumann", "ian_francis", "matthias_schweighoefer",
                "colten_derozen", "johnny_schwarz", "mateo_busch")
ALL_AVATARS = RESTORED + ("mark_phillips", "anton_drieger")

EXPECTED_NUDE_ATLAS_PIXEL_SHA256 = {
    "mateo_busch": "50d51530cba86cbf1ed12f0c5b7f4574567cbf5c1f43252ed999a4172d5c7179",
    "matthias_schweighoefer": "d7653e02da17207514150361f118ebdb362c8dcd12d7e76a8561f444ecf8e819",
    "johnny_schwarz": "04e3981db8c1be0972f935d4030da8a5c7171d9361227aaba03a4b58e8cefeac",
    "ian_francis": "e7b46be98b4583f0371a2c3405301fd70e165d06df13505f8b7be60d8f02f4be",
    "jannik_schumann": "523e3433d2e231011ab429bc3bf6790a6f94ec27558b3f6aced662e4094537ce",
    "colten_derozen": "1a6ed6d1becead8b52c725d4fd1848c78c2b09b6ecc50a96b48c08c8fee7a364",
    "mark_phillips": "dba7f099453e33a3c32461b42b649925cfe216170c5cb46952d75dc7ba5db378",
    "anton_drieger": "6bdc000e84c912f233f65200d40a4f4456005fc245fc3576f31743d04fe8703d",
}
EXPECTED_BASIS_ATLAS_PIXEL_SHA256 = {
    "mateo_busch": "9dbd4e64d17884de04d46b505f5e04b59acd1d9a29c55f30c783a077284bd299",
    "matthias_schweighoefer": "d7653e02da17207514150361f118ebdb362c8dcd12d7e76a8561f444ecf8e819",
    "johnny_schwarz": "ca4439503ed43a82df09e5df07e3dee4e112c4c418e724a22acdce10355ebc1a",
    "ian_francis": "cfc7039a0605e41af20aa99e321260412df9573172efa497e93c54aaedd57edf",
    "jannik_schumann": "b7ea66f694dc57c357eaab3e444c2878dbca010a07a4c06a56650c24c0036de9",
    "colten_derozen": "d2658fe62c5ba91e95dcf66f5a243b008a98621cd5bddc6d12e1ed4ba13a0572",
    "mark_phillips": "410f217b0560499ac90874f7fd9e0da43e30c33a7f8e45927a276f2e7d83995d",
    "anton_drieger": "e309e9c20faf16d790e236832aaf6fed1b929ee2af6782f5bf21593d682335a2",
}
EXPECTED_PUBIC_REGION_SHA256 = {
    "mateo_busch": "351d4f29b9dbd5cb249b21dfca636e6aa04caae2400015d8c49a10bf72761a05",
    "matthias_schweighoefer": "346a3b5d5f3f411adf0af9493c52e5c04ec638280b46bff9137bdc6651514d7a",
    "johnny_schwarz": "7541a186d87f9cf22ac8c613048028cea90a69d58ebc261338b7d0a50d910c23",
    "ian_francis": "92b5c20b9f646d32b3f653e317cfb48790922c50262d1725483498661c03d39a",
    "jannik_schumann": "9e826a535b608007c58f719391a14bf5b7d5fea15dade2b311c02df348dde69f",
    "colten_derozen": "8e41ae927b35f6d2ada6a3c4913096538f9df3c7f5e174877dcd9ff968f61c6b",
    "mark_phillips": "4c2a76b4b59451e84b3dc73adac9baed78f720944fb250613ef611fb144fc97d",
    "anton_drieger": "c5cc035bf667346fc36db452f0766f7e90159b8d3bee12414e0d862c79f074ec",
}
EXPECTED_MATTHIAS_PENIS_SHA256 = "0ad0a4d859fefad8b841a9be71a5fb5bfa651c0fd39da5572668f39f0cba0a25"
EXPECTED_MATTHIAS_BASIS_PENIS_SHA256 = "1471cf2fa42afa854c166d4a0357b450925dfdfc7b23299771d79244e68f127c"
EXPECTED_LEGHAIR_VERTS = {
    ("jannik_schumann", "basis"): 64380,
    ("jannik_schumann", "nude"): 66180,
    ("matthias_schweighoefer", "basis"): 64500,
    ("matthias_schweighoefer", "nude"): 64680,
    ("johnny_schwarz", "basis"): 53976,
    ("johnny_schwarz", "nude"): 54036,
    ("ian_francis", "basis"): 23340,
    ("ian_francis", "nude"): 23376,
    ("ian_francis", "alltag"): 22956,
    ("colten_derozen", "basis"): 60816,
    ("colten_derozen", "nude"): 58128,
    ("mateo_busch", "basis"): 56916,
    ("mateo_busch", "nude"): 55548,
    ("mark_phillips", "basis"): 57108,
    ("anton_drieger", "basis"): 51480,
    ("anton_drieger", "nude"): 51444,
}


def _glb(path: Path):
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


def _glb_images(path: Path):
    doc, binc = _glb(path)
    imgs = {}
    for img in doc.get("images", []):
        bv = doc["bufferViews"][img["bufferView"]]
        imgs[img.get("name", "")] = binc[bv.get("byteOffset", 0):bv.get("byteOffset", 0) + bv["byteLength"]]
    return doc, imgs


def _body_diffuse(imgs):
    for name, raw in imgs.items():
        low = name.lower()
        if "normal" not in low and "specular" not in low and "penis" not in low:
            return name, raw
    raise AssertionError("no body diffuse image")


def _accessor(doc, binc, idx):
    a = doc["accessors"][idx]
    bv = doc["bufferViews"][a["bufferView"]]
    start = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
    comps = {"VEC2": 2, "VEC3": 3, "VEC4": 4, "SCALAR": 1}[a["type"]]
    dt = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}[a["componentType"]]
    return np.frombuffer(binc, dtype=dt, count=a["count"] * comps, offset=start).reshape(a["count"], comps)


class TextureV60Tests(unittest.TestCase):
    def test_script_covers_restore_shadow_and_3d_hair_trim(self):
        src = (ROOT / "Avatare/Skripte/avatar_basis_texture_v60.py").read_text(encoding="utf-8")
        for token in ("RESTORE_AVATARS", "ISLAND_CLEAN_AVATARS", "SHADOW_ROI", "HAIR_TRIM_AVATARS",
                      "matthias_schweighoefer", "colten_derozen", "jannik_schumann", "ian_francis",
                      "johnny_schwarz", "mark_phillips", "anton_drieger", "_remove_groin_shadow",
                      "_trim_hair_cards", "Penis", "Testicle", "exporter.export_one(av, slot)"):
            self.assertIn(token, src)

    def test_all_eight_basis_and_nude_models_carry_expected_atlases(self):
        for av in ALL_AVATARS:
            for slot, expected in (("basis", EXPECTED_BASIS_ATLAS_PIXEL_SHA256[av]),
                                   ("nude", EXPECTED_NUDE_ATLAS_PIXEL_SHA256[av])):
                doc, imgs = _glb_images(ROOT / f"assets/avatar3d/{av}_{slot}.glb")
                self.assertEqual(len(doc["meshes"]), 3, (av, slot))
                self.assertGreaterEqual(len(doc["materials"]), 7, (av, slot))
                name, raw = _body_diffuse(imgs)
                img = Image.open(io.BytesIO(raw)).convert("RGBA")
                self.assertEqual(img.size, (2048, 4096), (av, slot))
                arr = np.asarray(img)
                digest = hashlib.sha256(arr.tobytes()).hexdigest()
                self.assertEqual(digest, expected, (av, slot, name))

    def test_pubic_hair_region_matches_original_masters_for_all_eight(self):
        for av in ALL_AVATARS:
            doc, imgs = _glb_images(ROOT / f"assets/avatar3d/{av}_nude.glb")
            _name, raw = _body_diffuse(imgs)
            arr = np.asarray(Image.open(io.BytesIO(raw)).convert("RGBA"))
            region = arr[2840:3010, 180:410]
            digest = hashlib.sha256(region.tobytes()).hexdigest()
            self.assertEqual(digest, EXPECTED_PUBIC_REGION_SHA256[av], av)

    def test_mateo_and_colten_groin_shadow_is_removed(self):
        for av in ("mateo_busch", "colten_derozen"):
            for slot in ("basis", "nude"):
                doc, imgs = _glb_images(ROOT / f"assets/avatar3d/{av}_{slot}.glb")
                _name, raw = _body_diffuse(imgs)
                arr = np.asarray(Image.open(io.BytesIO(raw)).convert("RGB")).astype(np.float32)
                lum = arr.mean(2)
                side = (lum[3060:3320, 160:215].mean() + lum[3060:3320, 320:375].mean()) / 2
                band = lum[3060:3320, 240:295]
                self.assertLess(float((band < 0.65 * side).mean()), 0.01, (av, slot))
                self.assertGreaterEqual(float(band.mean()), float(side) * 0.95, (av, slot))
        # Alltag/Sport atlases also carry the painted crotch shadow below the clothing hem.
        extra_y0 = {
            ("mateo_busch", "alltag"): 3065, ("mateo_busch", "sport"): 3015,
            ("colten_derozen", "alltag"): 3112, ("colten_derozen", "sport"): 3015,
        }
        for (av, slot), y0 in extra_y0.items():
            doc, imgs = _glb_images(ROOT / f"assets/avatar3d/{av}_{slot}.glb")
            _name, raw = _body_diffuse(imgs)
            arr = np.asarray(Image.open(io.BytesIO(raw)).convert("RGB")).astype(np.float32)
            lum = arr.mean(2)
            side = (lum[y0 + 5:3320, 160:215].mean() + lum[y0 + 5:3320, 320:375].mean()) / 2
            band = lum[y0 + 5:3320, 240:295]
            self.assertLess(float((band < 0.65 * side).mean()), 0.02, (av, slot))
            self.assertGreaterEqual(float(band.mean()), float(side) * 0.95, (av, slot))

    def test_matthias_penis_root_texture_is_cleaned_in_both_slots(self):
        for slot, expected in (("basis", EXPECTED_MATTHIAS_BASIS_PENIS_SHA256),
                               ("nude", EXPECTED_MATTHIAS_PENIS_SHA256)):
            doc, imgs = _glb_images(ROOT / f"assets/avatar3d/matthias_schweighoefer_{slot}.glb")
            mat = next(m for m in doc["materials"] if "penis" in m.get("name", "").lower())
            tex = mat["pbrMetallicRoughness"]["baseColorTexture"]
            src = doc["textures"][tex["index"]]["source"]
            name = doc["images"][src].get("name", "")
            arr = np.asarray(Image.open(io.BytesIO(imgs[name])).convert("RGB"))
            digest = hashlib.sha256(arr.tobytes()).hexdigest()
            self.assertEqual(digest, expected, slot)
            # Root area used by the 156 penile polygons is smooth skin, not the dark hair ring.
            self.assertGreater(float(arr[86:170, 44:98].mean()), 110.0, slot)

    def test_penile_3d_hair_cards_removed_for_requested_avatars(self):
        for av in HAIR_TRIMMED:
            slots = ("basis", "nude", "alltag") if av == "ian_francis" else ("basis", "nude")
            for slot in slots:
                path = ROOT / f"assets/avatar3d/{av}_{slot}.glb"
                doc, binc = _glb(path)
                joints = doc["skins"][0]["joints"]
                names = [doc["nodes"][j].get("name", "") for j in joints]
                pen_idx = [i for i, n in enumerate(names) if "Penis" in n or "Testicle" in n]
                leg_verts = 0
                bad = 0
                for mesh in doc["meshes"]:
                    if "LegHair" not in mesh.get("name", ""):
                        continue
                    for prim in mesh["primitives"]:
                        leg_verts += doc["accessors"][prim["attributes"]["POSITION"]]["count"]
                        j = _accessor(doc, binc, prim["attributes"]["JOINTS_0"])
                        w = _accessor(doc, binc, prim["attributes"]["WEIGHTS_0"])
                        pen_weight = np.isin(j, pen_idx) & (w > 0.5)
                        bad += int(pen_weight.any(axis=1).sum())
                self.assertEqual(bad, 0, (av, slot))
                key = (av, slot)
                if key in EXPECTED_LEGHAIR_VERTS:
                    self.assertEqual(leg_verts, EXPECTED_LEGHAIR_VERTS[key], key)

    def test_untouched_avatars_keep_original_hair_and_structure(self):
        for av in ("mark_phillips", "anton_drieger"):
            for slot, expected in (("basis", EXPECTED_BASIS_ATLAS_PIXEL_SHA256[av]),
                                   ("nude", EXPECTED_NUDE_ATLAS_PIXEL_SHA256[av])):
                doc, imgs = _glb_images(ROOT / f"assets/avatar3d/{av}_{slot}.glb")
                self.assertEqual(len(doc["meshes"]), 3, (av, slot))
                _name, raw = _body_diffuse(imgs)
                arr = np.asarray(Image.open(io.BytesIO(raw)).convert("RGBA"))
                self.assertEqual(hashlib.sha256(arr.tobytes()).hexdigest(), expected, (av, slot))


    def test_jannik_hand_and_foot_dorsal_hair(self):
        expected = {
            ("nude", "hand"): "b0a47c91912969c956ff0787246f163deb3bd058b0243bb06dcd79e9a6f234b8",
            ("nude", "foot"): "61e1d835b3c6354cfe83f1f4616f0c8f06cfe321b28cadb29387f07ddf0542c5",
            ("alltag", "hand"): "6856223f2a8db1b2a9a0d98023778ad083207acf40f48469933789ff70ae0b1e",
            ("sport", "hand"): "42b3f14781bcb019319d1a9bd44c8d7b690d10d41467f4872d790ef1fc1aadfb",
            ("sport", "foot"): "fa4071d91bcb003e409af0863467147a0c1f803b37c6c81ccd3a5d852d9fae61",
        }
        rois = {"hand": (1040, 2860, 2048, 3190), "foot": (0, 3750, 1024, 4096)}
        # v65: Basis carries the same dorsal hair as Sport/Nude.
        doc, imgs = _glb_images(ROOT / "assets/avatar3d/jannik_schumann_basis.glb")
        _name, raw = _body_diffuse(imgs)
        basis_arr = np.asarray(Image.open(io.BytesIO(raw)).convert("RGBA"))
        self.assertEqual(hashlib.sha256(basis_arr[2860:3190, 1040:2048].tobytes()).hexdigest(),
                         "4117cd8865b777a7116e22ec1f2470062c21ce6584f1fe9b73b8747fccb858f9")
        self.assertEqual(hashlib.sha256(basis_arr[3750:4096, 0:1024].tobytes()).hexdigest(),
                         "f0bf699ca5b15ed96f7171fc9c2330a61e737e7dea40c07d67be931d48b5e77f")
        for slot in ("nude", "alltag", "sport"):
            doc, imgs = _glb_images(ROOT / f"assets/avatar3d/jannik_schumann_{slot}.glb")
            _name, raw = _body_diffuse(imgs)
            arr = np.asarray(Image.open(io.BytesIO(raw)).convert("RGBA"))
            effective = slot
            for region in ("hand", "foot"):
                if effective == "alltag" and region == "foot":
                    continue  # Alltag trägt Schuhe; Fußrücken bleibt unverändert.
                x0, y0, x1, y1 = rois[region]
                digest = hashlib.sha256(arr[y0:y1, x0:x1].tobytes()).hexdigest()
                self.assertEqual(digest, expected[(effective, region)], (slot, region))
        # Die Alltag-/Sport-GLBs tragen die neuen Jannik-Atlanten.
        for slot, digest in (("alltag", "2380188fb8951f5240158a4f84a8d470784a9b00a82497bef00793046e151550"),
                             ("sport", "a24acbf23f56611dbf657f888c30707496a0869a4403b35af619cdece7463611")):
            doc, imgs = _glb_images(ROOT / f"assets/avatar3d/jannik_schumann_{slot}.glb")
            _name, raw = _body_diffuse(imgs)
            arr = np.asarray(Image.open(io.BytesIO(raw)).convert("RGBA"))
            self.assertEqual(hashlib.sha256(arr.tobytes()).hexdigest(), digest, slot)

    def test_tinisims_gesture_02_right_arm_clearance_fix(self):
        js = (ROOT / "web/static/avatar3d.js").read_text(encoding="utf-8")
        for token in ("_applyClipArmFixes", "tinisims_gesture_02", "-28 * Math.PI / 180",
                      "28 * Math.PI / 180", "b__R_UpperArm__", "b__L_UpperArm__",
                      "_debugArmTorso", "_debugArmTorsoRay"):
            self.assertIn(token, js)
        self.assertIn("cached = this._applyClipArmFixes(name, cached);", js)
        raw = (ROOT / "web/static/avatar3d/animations_extra.glb").read_bytes()
        off, doc = 12, None
        while off < len(raw):
            ln, kind = struct.unpack_from("<II", raw, off)
            off += 8
            chunk = raw[off:off + ln]
            off += ln
            if kind == 0x4E4F534A:
                doc = json.loads(chunk.decode("utf-8"))
        self.assertIn("tinisims_gesture_02", [a.get("name") for a in doc.get("animations", [])])

    def test_build_versions_v60(self):
        from app import config
        self.assertEqual(config.WEB_BUILD, "mateo-v65")
        app = (ROOT / "web/app.js").read_text(encoding="utf-8")
        self.assertEqual(app, (ROOT / "web/static/app.js").read_text(encoding="utf-8"))
        self.assertIn("var CLIENT_BUILD = 'mateo-v65';", app)
        html = (ROOT / "web/index.html").read_text(encoding="utf-8")
        self.assertEqual(html, (ROOT / "web/static/index.html").read_text(encoding="utf-8"))
        self.assertIn('content="mateo-v65"', html)
        sw = (ROOT / "web/sw.js").read_text(encoding="utf-8")
        self.assertIn("var VERSION = 'mateo-v65';", sw)
        for tok in ("/static/app.js?v=66", "/static/avatar3d.js?v=32",
                    "/static/avatar3d_companion.js?v=10", "/static/styles.css?v=45"):
            self.assertIn(tok, html)
            self.assertIn(tok, sw)


if __name__ == "__main__":
    unittest.main()

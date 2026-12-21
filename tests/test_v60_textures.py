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
    "mateo_busch": "014614bc4ad0ff364120593bd6824351c0c497805bdd49e46d7930dd35551c45",
    "matthias_schweighoefer": "7aef1bc1f7750fab33b604cab3b0bc3350374c9caba81199b98af7d75aeb9a2a",
    "johnny_schwarz": "d99645b50baf13db2bd25e798bc6bbd80477c56b2dabc19ddeddef63fbcde46b",
    "ian_francis": "139a04a02571fed78bc1f0c56eff1a1890006399717b39a5962f6f8e92db216e",
    "jannik_schumann": "9d8f3afd7edf445013869e959efeb94cd20fc772bc10a5474dc67314f5d536f7",
    "colten_derozen": "0e3a670bb7cbc5234d454225f588864690062899fe11f43279a1fc280956f127",
    "mark_phillips": "8f44e6a31d975366733cad5467d9bcf207f30f07439b505b5f719887d3348b47",
    "anton_drieger": "d01615907d9ddab75a5a91e11a6222356cf8b4a2f1cfca42da990470a5cc816f",
}
EXPECTED_BASIS_ATLAS_PIXEL_SHA256 = {
    "mateo_busch": "fd6a182613910e40526a489494cfd38fd68bf37e5dddf2e5451656e291eec4d0",
    "matthias_schweighoefer": "7aef1bc1f7750fab33b604cab3b0bc3350374c9caba81199b98af7d75aeb9a2a",
    "johnny_schwarz": "9213e2d1c968052c2e2b812bc95ad34321816beb92c82c9e79da5ee28ccb14cd",
    "ian_francis": "297c6b1bcc2e5c5d7c807fdd1c1cb53a840a64e70dad8db79412812dcc330716",
    "jannik_schumann": "5d29d9a1dc1e0e40f8eff9e5fe01b2d0bf218a36e6f3662eea1200e8c4561149",
    "colten_derozen": "82814e116dd1028565491b0da4b89fe8b3416a6e98b13c6deb56553d166244eb",
    "mark_phillips": "b92e20da7fe7f78c59a1c685f2d81fb3582f992a42324a2192a143dcd9eb6578",
    "anton_drieger": "fa48729fb49fa70af801a9e2938d041c9dd4cfbaf3f35f20dfa7b7debd659ee2",
}
EXPECTED_PUBIC_REGION_SHA256 = {
    "mateo_busch": "633b8b19fd9371e7c4f2ec22936c8524fe3ec51b47e516949f199c59967d8ab9",
    "matthias_schweighoefer": "2beddb30db819ae9b6284a9034b4ed0139f9cda02fd132374e94449e0ca1bf51",
    "johnny_schwarz": "7541a186d87f9cf22ac8c613048028cea90a69d58ebc261338b7d0a50d910c23",
    "ian_francis": "92b5c20b9f646d32b3f653e317cfb48790922c50262d1725483498661c03d39a",
    "jannik_schumann": "07e95ea6d81d12dc1a18e4963064b6f3cceae3a9bb2be06ea6da4fd231856f0e",
    "colten_derozen": "ba556c64aee79f85c91cecb6bceaa2723d090dfc3cc6b33ffa6b407e22942d84",
    "mark_phillips": "349cb36a9324411d1e07cfd6e43e01be987a74edd5567e53cfc4a9d81dc4d8e0",
    "anton_drieger": "c5cc035bf667346fc36db452f0766f7e90159b8d3bee12414e0d862c79f074ec",
}
EXPECTED_MATTHIAS_PENIS_SHA256 = "0ad0a4d859fefad8b841a9be71a5fb5bfa651c0fd39da5572668f39f0cba0a25"
EXPECTED_MATTHIAS_BASIS_PENIS_SHA256 = "1471cf2fa42afa854c166d4a0357b450925dfdfc7b23299771d79244e68f127c"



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
                self.assertEqual(len(doc["meshes"]), 2, (av, slot))
                self.assertGreaterEqual(len(doc["materials"]), 4, (av, slot))
                self.assertFalse(any("LegHair" in m.get("name", "") for m in doc["meshes"]), (av, slot))
                self.assertFalse(any("Beinhaar 3D" in m.get("name", "") for m in doc["materials"]), (av, slot))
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

    def test_3d_leg_hair_tubes_removed_for_all_avatars(self):
        """v66: the aliasing 3D leg-hair tubes/materials are gone from every GLB."""
        for av in ALL_AVATARS:
            for slot in ("basis", "alltag", "sport", "nude"):
                path = ROOT / f"assets/avatar3d/{av}_{slot}.glb"
                doc, binc = _glb(path)
                self.assertFalse(any("LegHair" in m.get("name", "") for m in doc["meshes"]), path)
                self.assertFalse(any("Beinhaar 3D" in m.get("name", "") for m in doc["materials"]), path)
                # Skin/outfit material stays matte without the legacy roughness atlas.
                for material in doc.get("materials", []):
                    if "Achselhaar" in material.get("name", "") or "Beinhaar" in material.get("name", ""):
                        continue
                    pbr = material.get("pbrMetallicRoughness", {})
                    self.assertNotIn("metallicRoughnessTexture", pbr, path)
                    self.assertEqual(pbr.get("metallicFactor"), 0, path)
                    self.assertAlmostEqual(pbr.get("roughnessFactor"), 0.8, places=4, msg=str(path))

    def test_mark_and_anton_keep_new_atlas_and_axilla_structure(self):
        for av in ("mark_phillips", "anton_drieger"):
            for slot, expected in (("basis", EXPECTED_BASIS_ATLAS_PIXEL_SHA256[av]),
                                   ("nude", EXPECTED_NUDE_ATLAS_PIXEL_SHA256[av])):
                doc, imgs = _glb_images(ROOT / f"assets/avatar3d/{av}_{slot}.glb")
                self.assertEqual(len(doc["meshes"]), 2, (av, slot))
                self.assertTrue(any("AxillaHair" in m.get("name", "") for m in doc["meshes"]), (av, slot))
                self.assertFalse(any("LegHair" in m.get("name", "") for m in doc["meshes"]), (av, slot))
                _name, raw = _body_diffuse(imgs)
                arr = np.asarray(Image.open(io.BytesIO(raw)).convert("RGBA"))
                self.assertEqual(hashlib.sha256(arr.tobytes()).hexdigest(), expected, (av, slot))

    def test_jannik_hand_and_foot_dorsal_hair(self):
        expected = {
            ("nude", "hand"): "30f2e17f809c676d2866a0fa1296a603d9a1501b9a5edc6f2b4d69d5bd1cd3ba",
            ("nude", "foot"): "e3350a1b75a85f05122d0d0dfc8cd41ccf851ff69e15cbb341cba6336d0a26a2",
            ("alltag", "hand"): "d119f6c00887a99b27df6e352a79e007537da7e6e6298d6102f2dbed8be0f7ac",
            ("sport", "hand"): "84397363a50714eb09b98aa992ff29b2226d1feb50bbf9e619b5357f40e436b8",
            ("sport", "foot"): "c22229a819c6416c5bd78e0e7820a44218ed3fc474e12970664988a5d151ee3c",
        }
        rois = {"hand": (1040, 2860, 2048, 3190), "foot": (0, 3750, 1024, 4096)}
        # v65: Basis carries the same dorsal hair as Sport/Nude.
        doc, imgs = _glb_images(ROOT / "assets/avatar3d/jannik_schumann_basis.glb")
        _name, raw = _body_diffuse(imgs)
        basis_arr = np.asarray(Image.open(io.BytesIO(raw)).convert("RGBA"))
        self.assertEqual(hashlib.sha256(basis_arr[2860:3190, 1040:2048].tobytes()).hexdigest(),
                         "b89e84a687286383a1e923e95125cc7120775c549ce9734e947e56e45ae298fb")
        self.assertEqual(hashlib.sha256(basis_arr[3750:4096, 0:1024].tobytes()).hexdigest(),
                         "4d936b3c77625f91346618276edde692ec3191d765aba69b425e928cc4fe52bd")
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
        for slot, digest in (("alltag", "4366d02356010ca948942e47281fa71b400246c4c9aec66b050d31a8e2f3e0aa"),
                             ("sport", "4371feaab42275d7d80805c228faf6bd2769be3f69ca0458d4fb8753ef839f8d")):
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
        self.assertEqual(config.WEB_BUILD, "mateo-v68")
        app = (ROOT / "web/app.js").read_text(encoding="utf-8")
        self.assertEqual(app, (ROOT / "web/static/app.js").read_text(encoding="utf-8"))
        self.assertIn("var CLIENT_BUILD = 'mateo-v68';", app)
        html = (ROOT / "web/index.html").read_text(encoding="utf-8")
        self.assertEqual(html, (ROOT / "web/static/index.html").read_text(encoding="utf-8"))
        self.assertIn('content="mateo-v68"', html)
        sw = (ROOT / "web/sw.js").read_text(encoding="utf-8")
        self.assertIn("var VERSION = 'mateo-v68';", sw)
        for tok in ("/static/app.js?v=69", "/static/avatar3d.js?v=35",
                    "/static/avatar3d_companion.js?v=12", "/static/styles.css?v=46"):
            self.assertIn(tok, html)
            self.assertIn(tok, sw)


if __name__ == "__main__":
    unittest.main()

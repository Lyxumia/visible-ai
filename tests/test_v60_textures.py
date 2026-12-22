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
    "mark_phillips": "2e6972ffe9c770ef2fa70de2cad1da23dabf5ad1785b32235988f806d6684004",
    "colten_derozen": "25299cbff8f3edfc08b284e8dd57b6e1edbc175b9ec7388b262c657ae3628a05",
    "anton_drieger": "9bde9ab8b0990f5575a9ec0f1d86350d358312e80d04d4e1a42de23516df5956",
    "jannik_schumann": "5b61b267ab0a69b06405292ad56dd1af3fa58251841b3f9f22aadfb12c663ce1",
    "ian_francis": "57f1821c5e6926b0e380f408a3b1d28d03d87598eb813bf76cb295dac732030f",
    "johnny_schwarz": "df0ca0bc1f8099625cf7d0b6c563da811cb4159a739b62a1712cf4c0fe846872",
    "mateo_busch": "ea214bb15af9c45ebf6224323e549e59005cf596a8d617f14ac22b1ca77e346f",
    "matthias_schweighoefer": "ef614457213bd10d21bcf5ef06e4578abc4441199930672a1e7eade4007ff1ce",
}
EXPECTED_BASIS_ATLAS_PIXEL_SHA256 = {
    "mark_phillips": "fafd2a110cf89ed10e26e1b7f715ada7d2a439d261f1e8cf998397bcf5fd122b",
    "colten_derozen": "e8aa5822d70e4132fa535a5dd69d353c013e5e7475a0be1c319c06920edb8c3e",
    "anton_drieger": "a123436a07d5c5f72cb96b1d2cc75d08151966a818eed2e2078794e5f065d9a5",
    "jannik_schumann": "553c9af3ebb34213bf5ea1aed6d589f7694079e71fd542fb678e43705af63743",
    "ian_francis": "f25654edd16ee76d864836056d788602e22251e1152eb230283301132cf5faee",
    "johnny_schwarz": "18c42bee12fa3695f36535e1b6ff6075f2f3d7ab3b0450993629532704ca1eab",
    "mateo_busch": "7f7af3fa13eeb1817a09030cf36cd97b8753f07b335b9c725faa23205d3afbc9",
    "matthias_schweighoefer": "ef614457213bd10d21bcf5ef06e4578abc4441199930672a1e7eade4007ff1ce",
}
EXPECTED_PUBIC_REGION_SHA256 = {
    "mark_phillips": "78b08d7462741826946bd95b4de63405dd923f01bd7900dccae518522953760a",
    "colten_derozen": "e02f780bbc7c04a5d08f94b1339a76b21dafe4dc5f2d3bd56a207fbe2f8b4a69",
    "anton_drieger": "1746499e10fa00ecff2ec440889149cb54334f5ac2e51bdae28ae1d9b534e14a",
    "jannik_schumann": "88325470a5491cf59356a04291dd48e6e83ebdf0100646b884283606d5d4bb8a",
    "ian_francis": "15eb972139214b3bfb7f496c7c2c3c7a7d8287c030f5ee5f6281e84448639324",
    "johnny_schwarz": "ec795bf4ba534754f19209647f2678488740d5e180ba1dbe95400f1416058f78",
    "mateo_busch": "844ae3eba53486396bbdda4db71960366374712925942f3635077a1ea8fecb6b",
    "matthias_schweighoefer": "302235a6bd85e7953e63a14b0cf663eb7649aed2a05269fefb246a655759372d",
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
            ("nude", "hand"): "36b3e81fbed7548c994adf6874507e3c1d06e333fba17c0ffbfe2dbbc0d73fd8",
            ("nude", "foot"): "b7e719934e67e025fbc90da2def042dc10a50d60722bb128fc1e1fd8aa2ac222",
            ("alltag", "hand"): "8c7c30852b1b65503445fcca69280f973656e1496e6c6559f35a7df0f11e7514",
            ("sport", "hand"): "3cf38fce2d05f4352a449a7a4a1025bfab91525375ae13eedadf1e5a09cc078e",
            ("sport", "foot"): "3f2c1ea0dc24f044f0941c33e048f572629678c9b65e06df127c7ab79319d892",
        }
        rois = {"hand": (1040, 2860, 2048, 3190), "foot": (0, 3750, 1024, 4096)}
        # v65: Basis carries the same dorsal hair as Sport/Nude.
        doc, imgs = _glb_images(ROOT / "assets/avatar3d/jannik_schumann_basis.glb")
        _name, raw = _body_diffuse(imgs)
        basis_arr = np.asarray(Image.open(io.BytesIO(raw)).convert("RGBA"))
        self.assertEqual(hashlib.sha256(basis_arr[2860:3190, 1040:2048].tobytes()).hexdigest(),
                         "956d9b822a834aef39b9a77b1404a5e7d679ef289ce798d4df7b06b62b1a6d07")
        self.assertEqual(hashlib.sha256(basis_arr[3750:4096, 0:1024].tobytes()).hexdigest(),
                         "f0e519cdca5ab904674dc0f3eb9a3696ee9be18f56302b1e21edd2794ddb6607")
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
        for slot, digest in (("alltag", "dd891b69fd8c1d853d0ee6402a05f040ea67d22d506707a4e92d66abb1caa579"),
                             ("sport", "1e1ca4c2fb8c997ca34bb06f39a3b639cdc5a21213afe1ce6cb86c631e9b80e7")):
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
        self.assertEqual(config.WEB_BUILD, "mateo-v77")
        app = (ROOT / "web/app.js").read_text(encoding="utf-8")
        self.assertEqual(app, (ROOT / "web/static/app.js").read_text(encoding="utf-8"))
        self.assertIn("var CLIENT_BUILD = 'mateo-v77';", app)
        html = (ROOT / "web/index.html").read_text(encoding="utf-8")
        self.assertEqual(html, (ROOT / "web/static/index.html").read_text(encoding="utf-8"))
        self.assertIn('content="mateo-v77"', html)
        sw = (ROOT / "web/sw.js").read_text(encoding="utf-8")
        self.assertIn("var VERSION = 'mateo-v77';", sw)
        for tok in ("/static/app.js?v=80", "/static/avatar3d.js?v=46",
                    "/static/avatar3d_companion.js?v=18", "/static/styles.css?v=55"):
            self.assertIn(tok, html)
            self.assertIn(tok, sw)


if __name__ == "__main__":
    unittest.main()

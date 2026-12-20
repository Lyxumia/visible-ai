"""v58: remove painted penis hair (and Mateo/Colten left shadow) from Basis/Nude textures."""
from __future__ import annotations

import hashlib
import io
import json
import struct
import unittest
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
AVATARS = ("mateo_busch", "matthias_schweighoefer", "johnny_schwarz",
           "ian_francis", "jannik_schumann", "colten_derozen")
EXPECTED_CLEAN_PIXEL_SHA256 = {
    "mateo_busch": "6b1d0493716ac90bd4bf0f23f6a1b4877303c7f94fd39ec3579403c4d7de08a0",
    "matthias_schweighoefer": "d0d3274aac1696f2750232f7679bd2037b1e9a8c8c105a537b620558571dd8e8",
    "johnny_schwarz": "db7cc7b9f1def0d5278d4212fa24887731a8217c45d8f2f91fb2654e3e2f74fb",
    "ian_francis": "a1d93e822d67c393ed245ab1d1cce5987642febd7c7889f4a5f264cdd3719a39",
    "jannik_schumann": "2897bf89df972ff86e86cd4ced9f45bc513377fae775b46cbdc198aba9294bae",
    "colten_derozen": "db06e43562f4e4eea55da32bd8a06cbcd0b228b4999ee4ed8a5160a9eb044440",
}


def _glb_images(path: Path):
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
    imgs = {}
    for img in doc.get("images", []):
        bv = doc["bufferViews"][img["bufferView"]]
        imgs[img.get("name", "")] = binc[bv.get("byteOffset", 0):bv.get("byteOffset", 0) + bv["byteLength"]]
    return doc, imgs


def _diffuse_image(imgs):
    for name, raw in imgs.items():
        low = name.lower()
        if "normal" not in low and "specular" not in low:
            return name, raw
    raise AssertionError("no diffuse image")


class PenisCleanScriptContractTests(unittest.TestCase):
    def test_script_is_reproducible_and_covers_requested_avatars(self):
        src = (ROOT / "Avatare/Skripte/avatar_basis_penis_clean.py").read_text(encoding="utf-8")
        for av in AVATARS:
            self.assertIn(av, src)
        for token in ("--extract", "--texture", "--apply", "Avatare", "Master",
                      "NO_ISLAND = {\"matthias_schweighoefer\"}",
                      "SHADOW = {\"mateo_busch\"", "\"colten_derozen\"",
                      "johnny_schwarz\": [(775, 2975, 128, 118), (292, 2958, 112, 110)]",
                      "_fit_surface", "_find_donor_residual", "cv2.inpaint", "exporter.export_one(av, slot)"):
            self.assertIn(token, src)

    def test_exported_basis_and_nude_glbs_carry_the_clean_atlas(self):
        for av in AVATARS:
            basis = ROOT / f"assets/avatar3d/{av}_basis.glb"
            nude = ROOT / f"assets/avatar3d/{av}_nude.glb"
            doc_b, imgs_b = _glb_images(basis)
            doc_n, imgs_n = _glb_images(nude)
            self.assertEqual(len(doc_b["meshes"]), 3, av)
            self.assertEqual(len(doc_n["meshes"]), 3, av)
            self.assertGreaterEqual(len(doc_b["materials"]), 7, av)
            name_b, raw_b = _diffuse_image(imgs_b)
            name_n, raw_n = _diffuse_image(imgs_n)
            self.assertEqual(raw_b, raw_n, av)
            img = Image.open(io.BytesIO(raw_b)).convert("RGBA")
            self.assertEqual(img.size, (2048, 4096), av)
            digest = hashlib.sha256(img.tobytes()).hexdigest()
            self.assertEqual(digest, EXPECTED_CLEAN_PIXEL_SHA256[av], av)

    def test_build_versions_bumped(self):
        from app import config
        self.assertEqual(config.WEB_BUILD, "mateo-v59")
        app = (ROOT / "web/app.js").read_text(encoding="utf-8")
        self.assertEqual(app, (ROOT / "web/static/app.js").read_text(encoding="utf-8"))
        self.assertIn("var CLIENT_BUILD = 'mateo-v59';", app)
        html = (ROOT / "web/index.html").read_text(encoding="utf-8")
        self.assertEqual(html, (ROOT / "web/static/index.html").read_text(encoding="utf-8"))
        self.assertIn('content="mateo-v59"', html)
        sw = (ROOT / "web/sw.js").read_text(encoding="utf-8")
        self.assertIn("var VERSION = 'mateo-v59';", sw)
        for tok in ("/static/app.js?v=60", "/static/avatar3d.js?v=28", "/static/avatar3d_companion.js?v=6", "/static/styles.css?v=41"):
            self.assertIn(tok, html)
            self.assertIn(tok, sw)

    def test_matthias_penis_material_and_others_stay_intact(self):
        doc, imgs = _glb_images(ROOT / "assets/avatar3d/matthias_schweighoefer_basis.glb")
        mats = {m.get("name") for m in doc.get("materials", [])}
        self.assertIn("MatthiasSchweighofer_penis", mats)
        self.assertTrue(any("penis" in n.lower() for n in imgs), list(imgs))
        # Mark and Anton are not part of the request and keep their three-mesh structure.
        for av in ("mark_phillips", "anton_drieger"):
            for slot in ("basis", "nude"):
                doc2, _ = _glb_images(ROOT / f"assets/avatar3d/{av}_{slot}.glb")
                self.assertEqual(len(doc2["meshes"]), 3, (av, slot))


if __name__ == "__main__":
    unittest.main()

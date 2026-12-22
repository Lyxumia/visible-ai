"""v78: avatar loading/selection must not hang on animation packs; cache policy."""
from __future__ import annotations

import json
import struct
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from app import config, main

ROOT = Path(__file__).resolve().parent.parent


class AvatarLoadingV78Tests(unittest.TestCase):
    def test_model_install_does_not_wait_for_animation_packs(self):
        js = (ROOT / "web/static/avatar3d.js").read_text(encoding="utf-8")
        comp = (ROOT / "web/static/avatar3d_companion.js").read_text(encoding="utf-8")
        for token in ("// Start/continue animation loading in parallel, but never block the avatar",
                      "self._loadAnimsPacks().catch(function () {})",
                      "this._loadAnims();",
                      "if (self.anims && !self.currentClip)",
                      "var list = ['sport'];",
                      "setTimeout(schedule, 2200)"):
            self.assertIn(token, js, token)
        self.assertNotIn("return animPromise.then(function () {", js)
        self.assertNotIn("return animPromise.then(function () {", comp)
        self.assertIn("self._installCompanion(gltf, avatar, outfit);", comp)

    def test_animation_base_is_compact_and_keeps_all_clips(self):
        path = ROOT / "web/static/avatar3d/animations.glb"
        self.assertLess(path.stat().st_size, 10_000_000)
        raw = path.read_bytes()
        off, doc = 12, None
        while off < len(raw):
            ln, kind = struct.unpack_from("<II", raw, off)
            off += 8
            chunk = raw[off:off + ln]
            off += ln
            if kind == 0x4E4F534A:
                doc = json.loads(chunk.decode("utf-8"))
        self.assertIsNotNone(doc)
        names = {a["name"] for a in doc["animations"]}
        self.assertEqual(len(names), 36)
        self.assertTrue({"stand", "talk", "listen", "weight_shift"} <= names)
        self.assertFalse(doc.get("meshes"))
        self.assertFalse(doc.get("images"))
        self.assertFalse(doc.get("materials"))

    def test_clear_site_data_only_for_mismatched_build(self):
        client = TestClient(main.app)
        matching = client.get(f"/api/client/config?build={config.WEB_BUILD}")
        self.assertEqual(matching.status_code, 200)
        self.assertNotIn("clear-site-data", {k.lower() for k in matching.headers})
        stale = client.get("/api/client/config?build=mateo-v-old")
        self.assertEqual(stale.headers.get("clear-site-data"), '"cache"')
        missing = client.get("/api/client/config")
        self.assertEqual(missing.headers.get("clear-site-data"), '"cache"')
        app_js = (ROOT / "web/app.js").read_text(encoding="utf-8")
        self.assertIn("'/api/client/config?build=' + encodeURIComponent(CLIENT_BUILD)", app_js)


if __name__ == "__main__":
    unittest.main()

"""v64: curated private animation library from the local XXX package folder."""
from __future__ import annotations

import json
import struct
import unittest
from collections import Counter
from pathlib import Path

from app import jannik

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "web/static/avatar3d/private_clips.json"
FULL_MANIFEST = ROOT / "Avatare/Animations/private_clips.json"
PRIVATE_GLB = ROOT / "assets/avatar3d/animations_private.glb"
ACTIVITIES = ROOT / "web/static/avatar3d/activities.json"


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


class PrivateXxxTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
        cls.full = json.loads(FULL_MANIFEST.read_text(encoding="utf-8"))
        cls.catalog = json.loads(ACTIVITIES.read_text(encoding="utf-8"))
        cls.doc, cls.binc = _glb(PRIVATE_GLB)

    def test_private_library_manifest_and_glb_match(self):
        clips = self.manifest["clips"]
        self.assertEqual(self.manifest["count"], 162)
        self.assertEqual(len(clips), 162)
        self.assertEqual([c["id"] for c in clips], [f"private_{i:02d}" for i in range(1, 163)])
        names = [a.get("name") for a in self.doc.get("animations", [])]
        self.assertEqual(names, [c["id"] for c in clips])
        self.assertTrue(all("Privatclip" not in c["name"] and c["name"].strip() for c in clips))
        self.assertTrue(all(c.get("motion", {}).get("posture") in ("stehend", "sitzend", "liegend") for c in clips))
        self.assertEqual(len({c["name"] for c in clips}), 162)
        self.assertTrue(all(float(c["duration"]) > 0 for c in clips))
        # Web manifest is intentionally free of source/NSFW package names.
        text = MANIFEST.read_text(encoding="utf-8")
        for secret in ("Beebavel", "SexyLunella", "WickedWhims", "Kzero", "CumMesh", "XXX"):
            self.assertNotIn(secret, text)
        # Full internal manifest documents every source package/key for the report.
        full = self.full["clips"]
        self.assertEqual(len(full), 162)
        self.assertEqual(full[41]["id"], "private_42")
        sources = Counter(c["source_package"] for c in full[41:])
        self.assertEqual(sources["Beebavel_WickedWhimsAnimation.package"], 16)
        self.assertEqual(sources["Kzero91Femdom_Foot_Animations.package"], 12)
        self.assertEqual(sources["WW_Anonny_Animations.package"], 15)
        self.assertEqual(sources["WW_CherryPie_Animation.package"], 4)
        self.assertEqual(sources["WW_CherryPie_Animation_CumMesh.package"], 1)
        self.assertEqual(sources["WW_KyleWoohoo_NSFW.package"], 4)
        self.assertEqual(sources["WW_SexyLunella_Animations.package"], 16)
        self.assertEqual(sources["WW_SexyLunella_Rough_Animations.package"], 12)
        self.assertEqual(sources["MaleSoloSelfSuck.package"], 1)
        # 22.12.2026: 40 weitere Clips aus den beiden Download-Paketen.
        self.assertEqual(sources["WW_CherryPie_Animation_Lunar.package"], 10)
        self.assertEqual(sources["WW_CherryPie_Bondage_Animation.package"], 30)
        self.assertEqual(sum(sources.values()), 121)

    def test_new_private_animations_are_valid_glb_channels(self):
        node_count = len(self.doc.get("nodes", []))
        self.assertGreaterEqual(node_count, 185)
        anims = self.doc["animations"]
        self.assertEqual(len(anims), 162)
        total_channels = 0
        for anim in anims[41:]:
            self.assertGreater(len(anim["channels"]), 0, anim["name"])
            self.assertEqual(len(anim["channels"]), len(anim["samplers"]), anim["name"])
            for ch in anim["channels"]:
                node_i = ch["target"]["node"]
                self.assertTrue(0 <= node_i < node_count, anim["name"])
                self.assertIn(ch["target"]["path"], ("translation", "rotation"), anim["name"])
                sampler = anim["samplers"][ch["sampler"]]
                in_acc = self.doc["accessors"][sampler["input"]]
                out_acc = self.doc["accessors"][sampler["output"]]
                self.assertEqual(in_acc["componentType"], 5126)
                self.assertGreaterEqual(in_acc["count"], 2, anim["name"])
                self.assertEqual(out_acc["count"], in_acc["count"], anim["name"])
            total_channels += len(anim["channels"])
        self.assertGreater(total_channels, 5000)
        # Buffer views of all accessors stay inside the binary chunk.
        for view in self.doc.get("bufferViews", []):
            start = view.get("byteOffset", 0)
            self.assertLessEqual(start + view["byteLength"], len(self.binc))

    def test_catalog_private_entries_and_gating(self):
        priv = [a for a in self.catalog["activities"] if a.get("private")]
        pub = [a for a in self.catalog["activities"] if not a.get("private")]
        self.assertEqual(len(priv), 162)
        self.assertEqual(len(pub), 547)
        self.assertEqual({a["id"] for a in priv}, set(jannik.PRIVATE_MOVEMENTS))
        self.assertEqual(len(jannik.PRIVATE_MOVEMENTS), 162)
        for a in priv:
            # v68: explicit private clips are categorised NUDE and carry a binding
            # NUDE model requirement; their private access gate stays intact.
            self.assertEqual(a["category"], "nude")
            self.assertEqual(a.get("required_outfit"), "nude")
            self.assertEqual(a.get("outfits"), ["nude"])
            self.assertTrue(a["private"])
            self.assertIsNone(a.get("scene"))
            self.assertTrue(a["command"].startswith("Zeig "))
            self.assertNotIn("Privatclip", a["name"])
        for pid, (name, dur) in jannik.PRIVATE_MOVEMENTS.items():
            self.assertEqual(jannik.clip_duration(pid), float(dur))
        # Private entries never leak into public gallery/config surfaces.
        cfg = jannik.gallery_config({})
        self.assertEqual(len(cfg["movements"]), 547)
        self.assertEqual(len(cfg["private_movements"]), 162)
        public_ids = {m["id"] for m in cfg["movements"]}
        self.assertTrue(public_ids.isdisjoint(set(jannik.PRIVATE_MOVEMENTS)))

    def test_private_clips_are_not_paired_as_synthetic_shared_activities(self):
        cat = json.loads((ROOT / "web/static/avatar3d/pair_animations.json").read_text(encoding="utf-8"))
        pairs = cat["pairs"]
        self.assertEqual(cat["private_pairs"], 0)
        self.assertEqual([p for p in pairs if p.get("private")], [])
        acts = {a["id"]: a for a in self.catalog["activities"]}
        for pair in pairs:
            if pair.get("scene") == "sauna":
                self.assertEqual(pair["outfits"], ["basis"])
                self.assertEqual(pair["roles"]["a"].get("required_outfit"), "basis")
                self.assertEqual(pair["roles"]["b"].get("required_outfit"), "basis")
            else:
                self.assertEqual(pair["outfits"], "all")
            self.assertEqual(pair["participants"], 2)
            for role in ("a", "b"):
                self.assertFalse(acts[pair["roles"][role]["activity"]]["private"], pair["id"])


if __name__ == "__main__":
    unittest.main()

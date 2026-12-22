"""Regression checks for the 40 private clips imported from the Download packages (22.12.2026)."""
import json
import struct
import unittest
from collections import Counter
from pathlib import Path

from app import jannik

ROOT = Path(__file__).resolve().parent.parent
PRIVATE_GLB = ROOT / "assets/avatar3d/animations_private.glb"
CATALOG = ROOT / "web/static/avatar3d/activities.json"
WEB_MANIFEST = ROOT / "web/static/avatar3d/private_clips.json"
FULL_MANIFEST = ROOT / "Avatare/Animations/private_clips.json"


def read_glb(path: Path):
    data = path.read_bytes()
    magic, version, _length = struct.unpack_from("<III", data, 0)
    assert magic == 0x46546C67 and version == 2
    offset, doc, binary = 12, None, None
    while offset < len(data):
        length, kind = struct.unpack_from("<II", data, offset)
        offset += 8
        chunk = data[offset:offset + length]
        offset += length
        if kind == 0x4E4F534A:
            doc = json.loads(chunk.decode("utf-8"))
        elif kind == 0x004E4942:
            binary = chunk
    assert doc is not None and binary is not None
    return doc, binary


def accessor_values(doc, binary, index, comps):
    acc = doc["accessors"][index]
    view = doc["bufferViews"][acc["bufferView"]]
    start = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
    raw = binary[start:start + view["byteLength"]]
    vals = struct.unpack("<%df" % (len(raw) // 4), raw)
    return [vals[i * comps:(i + 1) * comps] for i in range(acc["count"])]


class PrivateDownloadsImportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc, cls.binary = read_glb(PRIVATE_GLB)
        cls.catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
        cls.web = json.loads(WEB_MANIFEST.read_text(encoding="utf-8"))
        cls.full = json.loads(FULL_MANIFEST.read_text(encoding="utf-8"))
        cls.activities = {a["id"]: a for a in cls.catalog["activities"]}
        cls.anims = {a["name"]: a for a in cls.doc["animations"]}

    def test_all_162_private_clips_are_in_glb_and_manifests(self):
        expected = [f"private_{i:02d}" for i in range(1, 163)]
        self.assertEqual(set(self.anims), set(expected))
        self.assertEqual(len(self.anims), 162)
        self.assertEqual(self.web["count"], 162)
        self.assertEqual([c["id"] for c in self.web["clips"]], expected)
        self.assertEqual(self.full["count"], 162)
        self.assertEqual([c["id"] for c in self.full["clips"]], expected)
        private = [a for a in self.catalog["activities"] if a.get("private")]
        self.assertEqual(len(private), 162)
        self.assertEqual({a["id"] for a in private}, set(expected))
        self.assertEqual(set(jannik.PRIVATE_MOVEMENTS), set(expected))
        sources = Counter(c["source_package"] for c in self.full["clips"][122:])
        self.assertEqual(sources["WW_CherryPie_Animation_Lunar.package"], 10)
        self.assertEqual(sources["WW_CherryPie_Bondage_Animation.package"], 30)

    def test_imported_clips_have_real_tracks_durations_and_neutral_names(self):
        names = set()
        for item in self.full["clips"][122:]:
            pid = item["id"]
            anim = self.anims[pid]
            self.assertGreaterEqual(len(anim["channels"]), 100, pid)
            paths = {c["target"]["path"] for c in anim["channels"]}
            self.assertTrue(paths <= {"translation", "rotation"}, pid)
            duration = max(self.doc["accessors"][anim["samplers"][c["sampler"]]["input"]]["max"][0]
                           for c in anim["channels"])
            self.assertAlmostEqual(duration, item["duration"], delta=0.02, msg=pid)
            entry = self.activities[pid]
            self.assertEqual(entry["clip"], pid)
            self.assertEqual(entry["category"], "nude")
            self.assertEqual(entry["required_outfit"], "nude")
            self.assertEqual(entry["outfits"], ["nude"])
            self.assertTrue(entry["private"])
            self.assertIsNone(entry.get("scene"))
            self.assertNotIn("Privatclip", entry["name"])
            self.assertTrue(entry["command"].startswith("Zeig "))
            self.assertAlmostEqual(jannik.clip_duration(pid), item["duration"], places=3)
            names.add(entry["name"])
            web_item = next(c for c in self.web["clips"] if c["id"] == pid)
            self.assertEqual(web_item["name"], entry["name"])
            self.assertNotIn("source_package", web_item)
            # At least the body must actually move (not a rest/T-pose bake).
            nonconstant = 0
            for channel in anim["channels"]:
                sampler = anim["samplers"][channel["sampler"]]
                comps = 4 if channel["target"]["path"] == "rotation" else 3
                rows = accessor_values(self.doc, self.binary, sampler["output"], comps)
                if max(max(abs(row[k] - rows[0][k]) for k in range(comps)) for row in rows) > 1e-3:
                    nonconstant += 1
            self.assertGreater(nonconstant, 10, pid)
        self.assertEqual(len(names), 40)
        self.assertEqual(len({c["name"] for c in self.web["clips"]}), 162)

    def test_web_manifest_stays_source_neutral_and_commands_unique(self):
        raw = WEB_MANIFEST.read_text(encoding="utf-8")
        for token in ("WickedWhims", "CherryPie", "Lunar", "Bondage", ".package", "source_package"):
            self.assertNotIn(token, raw)
        owners = {}
        for item in self.catalog["activities"]:
            for phrase in [item["command"], *item["alternatives"]]:
                key = jannik.phrase_key(phrase)
                self.assertNotIn(key, owners, (phrase, item["id"], owners.get(key)))
                owners[key] = item["id"]


if __name__ == "__main__":
    unittest.main()

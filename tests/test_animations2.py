"""Regression checks for the audited Animations2 import (v53)."""
import json
import unittest
from pathlib import Path

from app import jannik, living

ROOT = Path(__file__).resolve().parent.parent


class Animations2IntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads((ROOT / "web/static/avatar3d/library_manifest.json").read_text(encoding="utf-8"))
        cls.catalog = json.loads((ROOT / "web/static/avatar3d/activities.json").read_text(encoding="utf-8"))
        cls.archive = json.loads((ROOT / "web/static/avatar3d/activities_archive_v62.json").read_text(encoding="utf-8"))
        cls.new_clips = [c for c in cls.manifest["clips"] if c.get("source") == "animations2"]
        cls.by_id = {a["id"]: a for a in cls.catalog["activities"]}
        cls.archive_by_id = {a["id"]: a for a in cls.archive["activities"]}

    def test_animations2_scan_diagnostics_are_complete(self):
        diag = self.manifest["diagnostics"]["animations2"]
        self.assertEqual(diag["loose_packages"], 188)
        self.assertEqual(diag["archive_packages"], 137)
        self.assertEqual(diag["packages_scanned"], 325)
        self.assertEqual(diag["packages_with_clips"], 203)
        self.assertEqual(diag["duplicate_package_files"], 20)
        self.assertEqual(diag["archives_scanned"], 47)
        self.assertEqual(diag["archives_failed"], [])
        self.assertEqual(diag["clip_resources"], 1258)
        self.assertEqual(diag["parsed_clips"], 1222)
        self.assertEqual(len(diag["static_clips_skipped"]), 24)
        self.assertEqual(len(diag["duplicate_old_clips_skipped"]), 24)
        self.assertEqual(len(diag["duplicate_new_clips_skipped"]), 18)
        self.assertEqual(len(diag["rejected_clips"]), 36)
        self.assertEqual(diag["unique_moving_clips"], 1156)
        self.assertEqual(diag["mapped_library_clips"], 206)
        self.assertEqual(diag["unmapped_compatible_clips_count"], 950)
        self.assertEqual(self.manifest["clip_count"], 394)
        self.assertEqual(len(self.new_clips), 206)
        self.assertEqual(self.manifest["diagnostics"]["legacy_library_clip_count"], 188)
        self.assertEqual(self.manifest["diagnostics"]["animations2_library_clip_count"], 206)

    def test_new_clips_and_activities_are_public_categorized_and_unique(self):
        self.assertEqual(len(self.new_clips), 206)
        self.assertEqual(len({c["name"] for c in self.new_clips}), 206)
        categories = {c["id"] for c in self.catalog["categories"]}
        self.assertEqual(len(categories), 18)
        # All 206 imported clips remain catalogued in the archive; the active
        # catalogue offers only the reviewed subset (105 public incl. 27 new).
        active_new = 0
        for clip in self.new_clips:
            aid = clip["activity_id"]
            self.assertIn(aid, self.archive_by_id)
            archived_entry = self.archive_by_id[aid]
            self.assertEqual(archived_entry["clip"], clip["name"])
            self.assertFalse(archived_entry["private"])
            if aid not in self.by_id:
                continue
            active_new += 1
            entry = self.by_id[aid]
            self.assertEqual(entry["clip"], clip["name"])
            self.assertFalse(entry["private"])
            self.assertNotIn(aid, jannik.PRIVATE_MOVEMENTS)
            self.assertIn(entry["category"], categories)
            self.assertIn(entry.get("scene"), {"studio", "living", "sofa", "bedroom", "fitness", "bathroom", "kitchen", "study", "sauna"})
            if entry["category"] == "fitness":
                self.assertEqual(entry.get("effect"), "workout")
            if aid.startswith("a2sit_"):
                self.assertEqual(entry.get("scene"), "sofa")
            if aid.startswith("a2lie_"):
                self.assertEqual(entry.get("scene"), "bedroom")
        self.assertEqual(active_new, 206)
        # Every new activation phrase is unique across the whole catalog.
        owners = {}
        for item in self.catalog["activities"]:
            for phrase in [item["command"], *item["alternatives"], item["name"]]:
                key = jannik.phrase_key(phrase)
                if key:
                    if key in owners:
                        self.assertEqual(owners[key], item["id"], (phrase, item["id"], owners.get(key)))
                    owners[key] = item["id"]


    def test_library_glb_contains_real_animated_tracks_not_rest_only(self):
        import struct
        data = (ROOT / "web/static/avatar3d/animations_library.glb").read_bytes()
        offset = 12
        doc = binary = None
        while offset < len(data):
            length, kind = struct.unpack_from("<II", data, offset)
            offset += 8
            chunk = data[offset:offset + length]
            offset += length
            if kind == 0x4E4F534A:
                doc = json.loads(chunk.decode("utf-8"))
            elif kind == 0x004E4942:
                binary = chunk
        self.assertIsNotNone(doc)
        self.assertIsNotNone(binary)
        self.assertLessEqual(self.manifest["channels_per_clip"], 200)

        def output_values(accessor_index, comps):
            acc = doc["accessors"][accessor_index]
            view = doc["bufferViews"][acc["bufferView"]]
            start = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
            raw = binary[start:start + view["byteLength"]]
            vals = struct.unpack("<%df" % (len(raw) // 4), raw)
            return [vals[i * comps:(i + 1) * comps] for i in range(acc["count"])]

        for name in ("flether_soft_tease_02", "a2_emotion_01", "a2lie_aufwachen_01"):
            anim = next(a for a in doc["animations"] if a["name"] == name)
            self.assertGreater(len(anim["channels"]), 20, name)
            nonconstant = 0
            for channel in anim["channels"]:
                self.assertIn(channel["target"]["path"], ("translation", "rotation"), name)
                sampler = anim["samplers"][channel["sampler"]]
                acc = doc["accessors"][sampler["output"]]
                comps = 4 if channel["target"]["path"] == "rotation" else 3
                rows = output_values(sampler["output"], comps)
                if max(max(abs(row[k] - rows[0][k]) for k in range(comps)) for row in rows) > 1e-3:
                    nonconstant += 1
            self.assertGreater(nonconstant, 2, name)
            if name != "a2lie_aufwachen_01":
                self.assertGreater(nonconstant, 10, name)

    def test_new_clips_are_in_library_glb_and_living_pools(self):
        import struct
        data = (ROOT / "web/static/avatar3d/animations_library.glb").read_bytes()
        clen, ctype = struct.unpack_from("<II", data, 12)
        self.assertEqual(ctype, 0x4E4F534A)
        doc = json.loads(data[20:20 + clen].decode("utf-8"))
        names = {a["name"] for a in doc["animations"]}
        self.assertEqual(len(doc["animations"]), 394)
        for clip in self.new_clips:
            self.assertIn(clip["name"], names)
        public_ids = {a["id"] for a in self.catalog["activities"] if not a["private"]}
        new_ids = {c["activity_id"] for c in self.new_clips}
        pooled = set()
        for pools in (living.PHASE_POOLS, living.SHARED_POOLS):
            for ids in pools.values():
                for aid in ids:
                    self.assertIn(aid, public_ids)
                    pooled.add(aid)
        for aid in living.DEFAULT_MUSIC_PLAYLIST:
            self.assertIn(aid, public_ids)
            pooled.add(aid)
        self.assertGreaterEqual(len(new_ids & pooled), 20)
        self.assertTrue({"a2_tanzimprovisation_01", "a2_laufstil_01", "a2lie_aufwachen_02",
                         "a2sit_sitzdialog_01", "a2_stehgespraech_01"} <= new_ids & pooled)
        client = (ROOT / "web/static/avatar3d.js").read_text(encoding="utf-8")
        self.assertIn("/^a2lie_/", client)
        self.assertIn("/^a2sit_/", client)


if __name__ == "__main__":
    unittest.main()

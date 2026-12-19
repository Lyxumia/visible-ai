"""Mocap source pinning and pose crossfade tests (run inside Blender's Python)."""

from hashlib import sha256
import importlib.util
from io import BytesIO
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))


@unittest.skipUnless(importlib.util.find_spec("mathutils") is not None,
                     "Benötigt Blenders mathutils (z. B. via Blender --python).")
class MocapModuleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import avatar_jannik_mocap as mocap
        cls.mocap = mocap

    def test_sources_and_exercise_windows_are_consistent(self):
        sources = self.mocap.CMU_SOURCES
        self.assertEqual(len(sources), 16)
        for name, digest in sources.items():
            self.assertRegex(name, r"^\d{2,3}_\d{2}$")
            self.assertRegex(digest, r"^[0-9a-f]{64}$")
        self.assertEqual(len({digest for digest in sources.values()}), len(sources))
        self.assertEqual(tuple(label for label, *_ in self.mocap.EXERCISE_MOCAP),
                         ("yoga", "calisthenics", "stretch", "balance"))
        for label, name, start, end in self.mocap.EXERCISE_MOCAP:
            self.assertIn(name, sources, label)
            self.assertGreaterEqual(start, .01)
            self.assertGreater(end, start)
            self.assertLessEqual(end - start, 7.)

    def test_fetch_cmu_reuses_verified_cache_and_rejects_mismatch(self):
        mocap = self.mocap
        payload = b"HIERARCHY\nROOT Hips\n"
        digest = sha256(payload).hexdigest()
        with tempfile.TemporaryDirectory() as directory, \
                patch.dict(mocap.CMU_SOURCES, {"99_99": digest}):
            cached = Path(directory) / "99_99.bvh"
            cached.write_bytes(payload)
            with patch.object(mocap, "urlopen", side_effect=AssertionError("kein Download")):
                self.assertEqual(mocap.fetch_cmu("99_99", directory), cached)

            cached.write_bytes(b"changed")
            with patch.object(mocap, "urlopen", return_value=BytesIO(payload)) as download:
                self.assertEqual(mocap.fetch_cmu("99_99.bvh", directory), cached)
            download.assert_called_once_with(f"{mocap.CMU_URL}/099/99_99.bvh", timeout=30)
            self.assertEqual(cached.read_bytes(), payload)

            cached.write_bytes(b"changed")
            with patch.object(mocap, "urlopen", return_value=BytesIO(b"wrong")):
                with self.assertRaises(ValueError):
                    mocap.fetch_cmu("99_99", directory)
        with self.assertRaises(ValueError):
            mocap.fetch_cmu("00_00", tempfile.gettempdir())

    def test_blend_local_interpolates_rotation_and_translation(self):
        from mathutils import Matrix, Quaternion, Vector
        a = {"Hips": Matrix.LocRotScale(Vector((0., 0., 1.)),
                                        Quaternion((0., 0., 1.), 0.), Vector((1., 1., 1.)))}
        b = {"Hips": Matrix.LocRotScale(Vector((1., 0., 1.)),
                                        Quaternion((0., 0., 1.), 1.), Vector((1., 1., 1.))),
             "Head": Matrix.Translation((0., 2., 0.))}
        start, end, half = (self.mocap._blend_local(a, b, weight) for weight in (0., 1., .5))
        self.assertAlmostEqual((start["Hips"].translation - a["Hips"].translation).length, 0.)
        self.assertEqual(start["Head"], Matrix.Identity(4))
        self.assertAlmostEqual((end["Hips"].translation - b["Hips"].translation).length, 0.)
        self.assertAlmostEqual(end["Head"].translation.y, 2.)
        self.assertAlmostEqual(half["Hips"].translation.x, .5)
        self.assertAlmostEqual(half["Hips"].to_quaternion().angle, .5, places=5)
        self.assertAlmostEqual(half["Head"].translation.y, 1.)


if __name__ == "__main__":
    unittest.main()

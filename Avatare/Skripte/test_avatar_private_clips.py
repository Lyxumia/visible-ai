import struct
import unittest
from unittest.mock import patch

from avatar_private_clips import MAGIC, REQUIRED, ROTATION, allowed, bone_hash, catalog, parse
from avatar_outfits import PROPERTY


def fixture(first_tick=0):
    stride = struct.calcsize("<IIffHH")
    offset = 48 + stride * len(REQUIRED)
    header = struct.pack("<8sIIfHH6I", MAGIC, 2, 0, 1/30, 2, 0, len(REQUIRED), 0, 48, 0, 0, 0)
    tracks = []
    for i, bone in enumerate(REQUIRED):
        tracks.append(struct.pack("<IIffHH", offset + i*12, bone_hash(bone), 0., 1., 1, ROTATION))
    # x, y, z, w signed 12-bit quantized key.
    frames = [struct.pack("<6H", first_tick if i == 0 else 0, 8, 0, 0, 0, 4095)
              for i in range(len(REQUIRED))]
    return header + b"".join(tracks + frames)


class PrivateClipTests(unittest.TestCase):
    def test_exact_slot_required_and_package_not_read_outside(self):
        self.assertTrue(allowed({PROPERTY: 3}))
        with patch("avatar_private_clips.resources") as read:
            for value in (None, False, "3", 3., 0, 1, 2, 4):
                self.assertEqual(catalog({PROPERTY: value}), {})
            read.assert_not_called()

    def test_quantized_quaternion_and_timing(self):
        clip = parse("test", fixture(), REQUIRED)
        self.assertEqual(clip.channels[REQUIRED[0]][ROTATION].values[0], (0., 0., 0., -1.))
        with self.assertRaisesRegex(ValueError, "Zeitrasters"):
            parse("test", fixture(first_tick=3), REQUIRED)

    def test_missing_humanoid_joint_not_registered(self):
        with self.assertRaisesRegex(ValueError, "humanoiden"):
            parse("test", fixture(), REQUIRED[:-1])

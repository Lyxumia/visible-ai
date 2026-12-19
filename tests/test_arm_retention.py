import unittest

from Avatare.Skripte.avatar_body_hair import ARM_SEGMENTS, arm_retention


class ArmRetentionTests(unittest.TestCase):
    def test_symmetric_smooth_transition(self):
        shoulder, elbow, _ = ARM_SEGMENTS[0]
        samples = []
        for i in range(121):
            x, y, z = [a + (b - a) * i / 100 for a, b in zip(shoulder, elbow)]
            left = arm_retention((x, y, z))
            self.assertEqual(left, arm_retention((-x, y, z)))
            samples.append(left)
        for previous, current in zip(samples, samples[1:]):
            for old, new in zip(previous, current):
                self.assertLessEqual(old, new)
                self.assertLess(new - old, 0.02)
        self.assertLess(samples[0][0], 0.1)
        self.assertLess(samples[50][0], 0.4)
        self.assertEqual(samples[110], (1, 1))
        self.assertEqual(arm_retention(ARM_SEGMENTS[1][1]), (1, 1))

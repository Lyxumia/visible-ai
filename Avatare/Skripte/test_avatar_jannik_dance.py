import unittest

from avatar_jannik_dance import DURATION, _foot, sample_dance


class CaptureRig:
    def apply(self, channels):
        self.channels = channels


class JannikDanceTests(unittest.TestCase):
    def test_planted_foot_does_not_travel(self):
        for beat, planted in enumerate("rllr"):
            start = _foot(planted, beat + .10, 2)
            for phase in (.25, .48, .85, .95):
                self.assertEqual(_foot(planted, beat + phase, 2), start)
                self.assertEqual(start[2], 0.)

    def test_step_shuttles_close_on_their_original_anchors(self):
        for side in "lr":
            for beat in (0., 4., 8., 12.):
                self.assertEqual(_foot(side, beat, 2), (0., 0., 0.))

    def test_tempi_have_no_pose_jumps(self):
        rig = CaptureRig()
        dt = .0002
        for bpm in (45, 70, 95, 110, 150, 200):
            for i in range(round(60 * DURATION)):
                t = i/60
                before = sample_dance(rig, t, bpm)
                after = sample_dance(rig, t+dt, bpm)
                for key in ("pelvis_x", "pelvis_z", "l_foot_x", "r_foot_x"):
                    self.assertLess(abs(after[key]-before[key]), .0003, (bpm, t, key))
                for key in ("spine_roll", "l_shoulder_front", "r_elbow_bend"):
                    self.assertLess(abs(after[key]-before[key]), .12, (bpm, t, key))
            for side in "lr":
                self.assertEqual(rig.channels[side+"_foot_x"], 0.)
                self.assertEqual(rig.channels[side+"_foot_lift"], 0.)


if __name__ == "__main__":
    unittest.main()

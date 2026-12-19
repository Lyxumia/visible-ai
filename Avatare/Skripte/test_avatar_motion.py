import math
import unittest

from avatar_cylinder import CYLINDER
from avatar_motion import CLIPS, CONTROLS, sample


class SharedMotionTests(unittest.TestCase):
    def test_all_clips_have_dense_finite_channels_and_balanced_limits(self):
        for clip, meta in CLIPS.items():
            end = meta["duration"] or 60 * meta["duration_beats"] / 110
            for frame in range(61):
                pose = sample(clip, end * frame / 60)
                self.assertEqual(pose.keys(), dict.fromkeys(CONTROLS).keys())
                self.assertTrue(all(math.isfinite(v) for v in pose.values()))
                self.assertTrue(all(0 <= pose[key] <= 1 for key in
                                    ("blink_l", "blink_r", "smile", "breath", "contact_hand_l", "contact_hand_r")))

    def test_beats_scale_body_timing(self):
        for name in ("dance_groove", "dance_step_touch"):
            fast = sample(name, .6, bpm=120)
            slow = sample(name, .8, bpm=90)
            for key in ("pelvis_x", "pelvis_yaw", "l_hip_flex", "r_shoulder_drop"):
                self.assertAlmostEqual(fast[key], slow[key], delta=.01)

    def test_zero_intensity_keeps_posture_and_exclusive_contact(self):
        s = sample("arms_behind_head", .7, intensity=0)
        self.assertLess(s["pelvis_z"], -.2)
        self.assertEqual((s["contact_hand_l"], s["contact_hand_r"]), (1, 1))
        self.assertEqual(sample("stand", .7)["contact_hand_l"], 0)

    def test_exercise_clips_have_flow_and_return_to_their_start_pose(self):
        exercise = ("yoga_flow", "calisthenics_flow", "stretch_flow", "balance_flow")
        stable = ("l_hip_flex", "r_hip_flex", "l_knee_flex", "r_knee_flex",
                  "l_shoulder_drop", "r_shoulder_drop", "l_shoulder_front",
                  "r_shoulder_front", "l_elbow_bend", "r_elbow_bend",
                  "pelvis_pitch", "pelvis_yaw", "pelvis_roll")
        for clip in exercise:
            meta = CLIPS[clip]
            self.assertEqual((meta["category"], meta["posture"], meta["loop"], meta["duration"]),
                             ("exercise", "standing", True, 12))
            start, end = sample(clip, 0.), sample(clip, meta["duration"])
            for key in stable:
                self.assertAlmostEqual(start[key], end[key], delta=.02, msg=(clip, key))
            peak = max(max(abs(sample(clip, meta["duration"] * f / 60)[key] - start[key])
                           for key in stable) for f in range(61))
            self.assertGreater(peak, 35., clip)
            previous = sample(clip, 0.)
            for f in range(1, 361):
                pose = sample(clip, meta["duration"] * f / 360)
                for key in stable:
                    self.assertLess(abs(pose[key] - previous[key]), 12., (clip, f, key))
                previous = pose

    def test_input_rejection(self):
        with self.assertRaises(KeyError):
            sample("missing", 0)
        for kwargs in ({"bpm": 0}, {"intensity": math.nan}):
            with self.assertRaises(ValueError):
                sample("stand", 0, **kwargs)

    def test_projection_is_portrait_centred_and_floor_safe(self):
        self.assertEqual((CYLINDER.width, CYLINDER.height, CYLINDER.fps), (800, 1280, 30))
        self.assertEqual(CYLINDER.project((0, 0, CYLINDER.centre_z)), (400, 640))
        self.assertTrue(CYLINDER.inside(CYLINDER.project((0, 0, 0))))
        self.assertFalse(CYLINDER.inside((20, 640)))


if __name__ == "__main__":
    unittest.main()

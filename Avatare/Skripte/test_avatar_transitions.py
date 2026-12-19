import math
import unittest

from avatar_motion import CONTROLS, sample
from avatar_transitions import blend_controls, plan_transition


class AvatarTransitionTests(unittest.TestCase):
    def test_scalar_blend_is_dense_clamped_and_c2_at_edges(self):
        a = dict.fromkeys(CONTROLS, 0.)
        b = dict.fromkeys(CONTROLS, 1.)
        self.assertEqual(blend_controls(a, b, -1), a)
        self.assertEqual(blend_controls(a, b, 2), b)
        self.assertEqual(blend_controls(a, b, .25)["pelvis_x"], .103515625)
        self.assertTrue(all(v == .5 for v in blend_controls(a, b, .5).values()))
        # Endpoint deviations shrink cubically, not linearly or quadratically.
        for edge, sign in ((0., 1.), (1., -1.)):
            deltas = [abs(blend_controls(a, b, edge + sign * h)["contact_hand_l"] - edge)
                      for h in (.002, .001)]
            self.assertAlmostEqual(deltas[0] / deltas[1], 8., delta=.03)

    def test_dance_fade_uses_both_live_clocks_and_exact_clip_endpoints(self):
        plan = plan_transition("relaxed", "dance_step_touch", duration=.8,
                               source_time=1.2, target_time=.32, bpm=96, intensity=.7)
        options = {"bpm": 96, "intensity": .7}
        self.assertEqual(plan.sample(-.1).controls, sample("relaxed", 1.2 - .1, **options))
        self.assertEqual(plan.sample(0.).controls, sample("relaxed", 1.2, **options))
        self.assertEqual(plan.sample(.8).controls, sample("dance_step_touch", .32 + .8, **options))
        self.assertEqual(plan.sample(1.).controls, sample("dance_step_touch", .32 + 1., **options))
        frame = plan.sample(.4)
        self.assertEqual(frame.stage, "crossfade")
        self.assertEqual((frame.source_weight, frame.target_weight), (.5, .5))
        self.assertEqual(frame.support_weights, {"floor_feet": .5, "alternating_feet": .5})
        self.assertEqual(frame.controls, blend_controls(sample("relaxed", 1.2 + .4, **options),
                                                        sample("dance_step_touch", .32 + .4, **options), .5))
        frame.controls["pelvis_x"] = 100
        self.assertNotEqual(plan.sample(.4).controls["pelvis_x"], 100)

    def test_contact_fades_with_no_target_jump_under_load(self):
        plan = plan_transition("hands_hips", "think", duration=1, target_time=2.)
        start, release, off, acquire = (plan.sample(t) for t in (0., .25, .5, .75))
        self.assertEqual(start.hand_targets, {"l": "hip_side_l", "r": "hip_side_r"})
        self.assertEqual(release.hand_targets["r"], "hip_side_r")
        self.assertEqual(release.controls["contact_hand_r"], .5)
        self.assertEqual(off.controls["contact_hand_r"], 0.)
        self.assertNotIn("r", off.hand_targets)
        self.assertEqual(off.controls["contact_hand_l"], .5)
        self.assertEqual(acquire.hand_targets["r"], "chin")
        self.assertAlmostEqual(acquire.controls["contact_hand_r"],
                               .5 * sample("think", 2.75)["contact_hand_r"])
        self.assertEqual(plan.sample(1.).hand_targets, {"r": "chin"})
        shared = plan_transition("hands_hips", "hands_hips").sample(.4)
        self.assertEqual(shared.controls["contact_hand_r"], 1.)
        self.assertEqual(shared.hand_targets["r"], "hip_side_r")

    def test_exercise_flows_crossfade_from_standing_clips(self):
        for name in ("yoga_flow", "calisthenics_flow", "stretch_flow", "balance_flow"):
            for source, target in (("relaxed", name), (name, "dance_groove")):
                plan = plan_transition(source, target, duration=1.0,
                                       source_time=1.0, target_time=2.0, intensity=.8)
                self.assertEqual(plan.sample(.5).stage, "crossfade")
                self.assertEqual(plan.sample(.5).support_weights, {"floor_feet": 1.})
                self.assertEqual(plan.sample(0.).controls,
                                 sample(source, 1.0, intensity=.8))
                self.assertEqual(plan.sample(1.).controls,
                                 sample(target, 3.0, intensity=.8))
                before, at, after = (plan.sample(t) for t in (.999, 1., 1.001))
                for key in CONTROLS:
                    self.assertLess(abs(at.controls[key] - before.controls[key]), .25)
                    self.assertLess(abs(after.controls[key] - at.controls[key]), .25)

    def test_chair_stages_reverse_with_support_transfer_at_seat_height(self):
        sit = plan_transition("stand", "seated", duration=1., intensity=0.)
        rise = plan_transition("seated", "stand", duration=1., intensity=0.)
        times = (.12, .5, .88)
        self.assertEqual([sit.sample(t).stage for t in times], ["prepare_sit", "lower", "settle"])
        self.assertEqual([rise.sample(t).stage for t in times], ["lean_forward", "rise", "recover"])
        self.assertLess(sit.sample(.24).controls["pelvis_y"], 0.)
        self.assertGreater(sit.sample(.24).controls["pelvis_z"], sit.sample(.5).controls["pelvis_z"])
        self.assertEqual(sit.sample(.76).controls["pelvis_z"], sit.sample(1.).controls["pelvis_z"])
        self.assertEqual(sit.sample(.5).support_weights, {"floor_feet": 1.})
        self.assertAlmostEqual(sit.sample(.88).support_weights["seat_feet"], .5)
        for t in (0., *times, 1.):
            down, up = sit.sample(t), rise.sample(1. - t)
            for key in CONTROLS:
                self.assertAlmostEqual(down.controls[key], up.controls[key])
            self.assertEqual(down.support_weights.keys(), up.support_weights.keys())
            for key in down.support_weights:
                self.assertAlmostEqual(down.support_weights[key], up.support_weights[key])

    def test_transition_joins_have_cubic_deviation_from_intermediate_pose(self):
        plan = plan_transition("hands_hips", "seated", duration=1.)
        for boundary, channel in ((.24, "l_knee_flex"), (.76, "spine_pitch")):
            at_join = plan.sample(boundary).controls[channel]
            for sign in (-1, 1):
                deltas = [abs(plan.sample(boundary + sign * h).controls[channel] - at_join)
                          for h in (.002, .001)]
                self.assertAlmostEqual(deltas[0] / deltas[1], 8., delta=.06)
        self.assertGreater(plan.sample(.12).controls["contact_hand_l"], 0.)
        self.assertEqual(plan.sample(.24).controls["contact_hand_l"], 0.)
        self.assertEqual(plan.sample(.24).hand_targets, {})

    def test_invalid_inputs_and_unsupported_postures(self):
        with self.assertRaises(KeyError):
            plan_transition("stand", "missing")
        with self.assertRaisesRegex(ValueError, "unsupported posture transition"):
            plan_transition("stand", "crossleg")
        for kwargs in ({"duration": 0.}, {"duration": math.inf}, {"bpm": -1.},
                       {"target_time": math.nan}, {"source_time": math.inf}, {"intensity": math.nan}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                plan_transition("stand", "seated", **kwargs)
        with self.assertRaises(ValueError):
            plan_transition("stand", "seated").sample(math.nan)
        with self.assertRaises(ValueError):
            blend_controls({}, {}, math.inf)


if __name__ == "__main__":
    unittest.main()

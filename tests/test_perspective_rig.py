"""Regression tests for the full-frame perspective rig atlases (face / upper / seated / standing)."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPEC = json.loads((ROOT / "tools/mateo_rig_spec.json").read_text())
VISEMES = {c["id"] for c in SPEC["clips"]}


class PerspectiveRigTests(unittest.TestCase):
    def _atlas_path(self, persp):
        return (ROOT / "web/static/rig/atlas.json") if persp == "face" else (ROOT / f"web/static/rig/{persp}/atlas.json")

    def test_all_perspectives_have_complete_atlases(self):
        for persp in ("face", "upper", "seated", "standing", "leaning", "side", "shirtless", "relaxed", "boxers", "swim", "sleep", "artistic"):
            path = self._atlas_path(persp)
            self.assertTrue(path.exists(), f"missing atlas: {path}")
            atlas = json.loads(path.read_text(encoding="utf-8"))
            W, H = int(atlas["width"]), int(atlas["height"])
            self.assertEqual(set(atlas["sprites"].keys()), VISEMES, persp)
            eye_names = ("blink", "blink_30", "blink_55", "blink_80", "gaze_left", "gaze_right", "brow_up")
            self.assertTrue(atlas.get("eye_motion"), f"{persp}: eye_motion metadata missing")
            self.assertLessEqual(float(atlas["eye_motion"].get("gaze_dx", 99)), 3.0, persp)
            self.assertEqual(atlas["eye_motion"].get("blink_stages"), ["blink_30", "blink_55", "blink_80", "blink"], persp)
            for name, sp in {**atlas["sprites"], **{k: atlas.get(k) for k in eye_names}}.items():
                self.assertIsNotNone(sp, f"{persp}:{name}")
                self.assertGreaterEqual(sp["x"], 0, f"{persp}:{name}")
                self.assertGreaterEqual(sp["y"], 0, f"{persp}:{name}")
                self.assertLessEqual(sp["x"] + sp["w"], W + 2, f"{persp}:{name}")
                self.assertLessEqual(sp["y"] + sp["h"], H + 2, f"{persp}:{name}")
                self.assertGreater(sp["w"], 2)
                self.assertGreater(sp["h"], 2)
            if persp == "face":
                self.assertEqual((W, H), (1024, 1024))
            else:
                self.assertEqual(H * 2, W * 3, f"{persp}: expected 2:3 portrait atlas")
                self.assertTrue(atlas.get("env"), f"{persp}: environment layer missing")
                self.assertTrue(atlas.get("char"), f"{persp}: character layer missing")
                for key in ("env", "char"):
                    local = ROOT / "web" / atlas[key].lstrip("/")
                    self.assertTrue(local.exists(), f"{persp}: {local}")
                self.assertIsInstance(atlas.get("motion"), dict)

    def test_server_renderer_draws_moving_layered_frames(self):
        import numpy as np
        from app.video import rig_renderer

        timeline = {
            "duration": 0.4,
            "amp": [0.0] * 20,
            "visemes": [{"v": "A", "t0": 0.0, "t1": 0.2}, {"v": "O", "t0": 0.2, "t1": 0.4}],
        }
        for persp in ("face", "standing", "leaning", "side", "shirtless", "relaxed", "boxers", "swim", "sleep", "artistic"):
            frames = list(rig_renderer.render_frames(timeline, fps=5, perspective=persp, size=384))
            self.assertEqual(len(frames), 2)
            self.assertEqual(frames[0][1].shape[2], 3)
            self.assertEqual(frames[0][1].dtype, np.uint8)
            if persp == "standing":
                self.assertEqual(frames[0][1].shape[0], 384)
                self.assertEqual(frames[0][1].shape[1], 256)
            # subtle breathing/motion changes the frame between two points in time
            self.assertGreater(int(np.abs(frames[0][1].astype(int) - frames[1][1].astype(int)).sum()), 0)


if __name__ == "__main__":
    unittest.main()

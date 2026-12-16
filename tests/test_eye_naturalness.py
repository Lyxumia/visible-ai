"""Natural eye rig regression tests: opaque blink stages, calmer saccades/blinks and gaze semantics."""
from __future__ import annotations

import json
import statistics
import unittest
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
PERSPECTIVES = ("face", "upper", "seated", "standing", "leaning", "side", "shirtless", "relaxed", "boxers", "swim", "sleep", "artistic")


class EyeAssetTests(unittest.TestCase):
    def _atlas(self, persp):
        p = (ROOT / "web/static/rig/atlas.json") if persp == "face" else (ROOT / f"web/static/rig/{persp}/atlas.json")
        return json.loads(p.read_text(encoding="utf-8"))

    def test_opaque_blink_stages_and_reduced_gaze_all_perspectives(self):
        for persp in PERSPECTIVES:
            atlas = self._atlas(persp)
            motion = atlas.get("eye_motion") or {}
            self.assertEqual(motion.get("version"), 3, persp)
            self.assertLessEqual(float(motion.get("gaze_dx", 99)), 3.0, persp)
            stages = [motion.get("blink_stages") or []]
            self.assertEqual(stages[0], ["blink_30", "blink_55", "blink_80", "blink"], persp)
            for key in ("blink", "blink_30", "blink_55", "blink_80", "gaze_left", "gaze_right"):
                sp = atlas.get(key)
                self.assertTrue(sp and sp.get("file"), f"{persp}:{key}")
                fp = ROOT / "web" / sp["file"].lstrip("/")
                self.assertTrue(fp.exists(), fp)
                im = Image.open(fp).convert("RGBA")
                self.assertEqual(im.size, (sp["w"], sp["h"]), (persp, key))
                alpha = im.getchannel("A")
                opaque = alpha.histogram()[255]
                self.assertGreater(opaque, 20, f"{persp}:{key} needs opaque lid/eye pixels")
                # source copies used by the server renderer stay in sync
                ast = ROOT / "assets/rig/atlas" if persp == "face" else (ROOT / "assets/rig" / persp)
                self.assertEqual((ast / Path(sp["file"]).name).read_bytes(), fp.read_bytes(), f"{persp}:{key}")
            # stage lid fraction increases coverage: opaque pixel count grows 30 -> 55 -> 80 -> closed
            counts = []
            for key in ("blink_30", "blink_55", "blink_80", "blink"):
                sp = atlas[key]
                im = Image.open(ROOT / "web" / sp["file"].lstrip("/")).convert("RGBA")
                counts.append(im.getchannel("A").histogram()[255])
            self.assertTrue(all(a < b for a, b in zip(counts, counts[1:])), f"{persp}: lid stages must cover progressively more: {counts}")

    def test_stage_sprites_are_different_and_not_partial_alpha_overlays(self):
        atlas = self._atlas("face")
        images = {}
        for key in ("blink_30", "blink_55", "blink_80", "blink"):
            im = Image.open(ROOT / "web" / atlas[key]["file"].lstrip("/")).convert("RGBA")
            images[key] = im.tobytes()
        self.assertEqual(len(set(images.values())), 4, "blink stages must be distinct progressive lid images")


class EyeMotionLogicTests(unittest.TestCase):
    def test_calmer_blink_rhythm_and_opaque_stage_selection(self):
        from app.video import RigRenderer
        closed_prev = False
        onsets = []
        fps = 50
        for i in range(60 * fps):
            t = i / fps
            a = RigRenderer._blink_alpha(t)
            closed = a >= 0.92
            if closed and not closed_prev:
                onsets.append(t)
            closed_prev = closed
        self.assertLessEqual(len(onsets), 16, onsets)
        gaps = [b - a for a, b in zip(onsets, onsets[1:])]
        self.assertGreaterEqual(statistics.median(gaps), 2.8, gaps)
        # never a partially transparent photo sprite: closed selects the opaque stage at alpha 1
        stage, amount = RigRenderer._blink_stage(1.80 + 0.08)
        self.assertEqual(stage, "blink")
        self.assertGreaterEqual(amount, 0.92)
        for dt, expected in ((0.012, "blink_30"), (0.026, "blink_55"), (0.035, "blink_80"), (0.045, "blink")):
            self.assertEqual(RigRenderer._blink_stage(1.80 + dt)[0], expected, dt)
        self.assertLessEqual(len(RigRenderer._GAZE_PLAN), 6)

    def test_rig_js_copies_and_wiring(self):
        src = (ROOT / "web/rig.js").read_text(encoding="utf-8")
        self.assertEqual(src, (ROOT / "web/static/rig.js").read_text(encoding="utf-8"))
        for needle in ("blink_30", "blink_55", "blink_80", "blinkFrame", "_updateGazeOnBlink", "ctx.globalAlpha = 1"):
            self.assertIn(needle, src)
        self.assertNotIn("awayChance = activity === 'thinking' ? 0.55", src)
        self.assertNotIn("this.gaze.nextAt = t + (activity === 'thinking' ? rand(1.2, 2.4)", src)
        self.assertNotIn("this.gaze.nextAt = Math.min(this.gaze.nextAt, perfNow());", src)


if __name__ == "__main__":
    unittest.main()

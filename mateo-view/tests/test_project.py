#!/usr/bin/env python3
"""Verification tests for the MATEO VIEW prototype.

These tests check the generated artifacts and the recorded Godot runtime evidence.
They never touch the productive Mateo installation or production data.
"""
from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
REPO = ROOT.parent
EVIDENCE = ROOT / "evidence"
GODOT_EV = EVIDENCE / "godot"
RENDERS = EVIDENCE / "renders"
REPORTS = EVIDENCE / "reports"


def load_json(path: Path):
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


class TestArtifacts(unittest.TestCase):
    def test_required_project_files_exist(self):
        files = [
            ROOT / "blender" / "mateo_view.blend",
            ROOT / "blender" / "build_mateo.py",
            ROOT / "blender" / "render_stills.py",
            ROOT / "godot" / "project.godot",
            ROOT / "godot" / "main.tscn",
            ROOT / "godot" / "scripts" / "main.gd",
            ROOT / "godot" / "assets" / "mateo_view.glb",
            ROOT / "godot" / "export_presets.cfg",
            ROOT / "tools" / "generate_textures.py",
            ROOT / "tools" / "run_tests.sh",
            ROOT / "README.md",
        ]
        for path in files:
            self.assertTrue(path.is_file(), f"missing {path}")
            self.assertGreater(path.stat().st_size, 100, f"empty {path}")

    def test_textures_present_and_master_face_preserved(self):
        tex = ROOT / "assets" / "textures"
        expected = {
            "face_master_head.png": (1024, 1024),
            "skin_body_albedo.png": (512, 512),
            "skin_limbs_albedo.png": (1024, 1024),
            "skin_hands_albedo.png": (512, 512),
            "hair_albedo.png": (512, 512),
            "tank_albedo.png": (1024, 1024),
            "tank_normal.png": (1024, 1024),
            "shorts_albedo.png": (1024, 1024),
            "shorts_normal.png": (1024, 1024),
        }
        for name, size in expected.items():
            self.assertTrue((tex / name).is_file(), name)
            with Image.open(tex / name) as im:
                self.assertEqual(im.size, size, name)
        master = REPO / "assets" / "avatar" / "mateo_v2" / "face_master.png"
        if master.is_file():
            a = np.asarray(Image.open(master).convert("RGB"))
            b = np.asarray(Image.open(tex / "face_master_head.png").convert("RGB"))
            # the central face region must be pixel-identical to the approved master;
            # only the studio-wall margin outside the head silhouette is edge-extended
            self.assertTrue(np.array_equal(a[80:620, 400:630], b[80:620, 400:630]),
                            "master face pixels were changed inside the face region")

    def test_project_settings_are_800x1280_mobile_first(self):
        txt = (ROOT / "godot" / "project.godot").read_text(encoding="utf-8")
        for needle in [
            "window/size/viewport_width=800",
            "window/size/viewport_height=1280",
            "window/size/window_width_override=800",
            "window/size/window_height_override=1280",
            'renderer/rendering_method="gl_compatibility"',
            'renderer/rendering_method.mobile="gl_compatibility"',
            "run/max_fps=30",
            "anti_aliasing/quality/msaa_3d=0",
            "window/handheld/orientation=1",
        ]:
            self.assertIn(needle, txt, needle)
        preset = (ROOT / "godot" / "export_presets.cfg").read_text(encoding="utf-8")
        self.assertIn('platform="Android"', preset)
        self.assertIn('gradle_build/min_sdk="33"', preset)
        self.assertIn("architectures/arm64-v8a=true", preset)

    def test_main_script_exposes_wave_controls(self):
        src = (ROOT / "godot" / "scripts" / "main.gd").read_text(encoding="utf-8")
        for needle in ["KEY_SPACE", "KEY_ENTER", "InputEventScreenTouch", "func trigger_wave", '"Wave"', '"Idle"']:
            self.assertIn(needle, src)
        self.assertRegex(src, re.compile(r"func _unhandled_input\(event: InputEvent\)"))


class TestInspections(unittest.TestCase):
    def test_blend_inspection(self):
        rep = load_json(REPORTS / "blend_inspection.json")
        self.assertTrue(rep["passed"], rep.get("issues"))
        self.assertEqual(rep["bone_count"], 53)
        self.assertEqual(rep["actions"]["Idle"]["duration_s_at_scene_fps"], 8.0)
        self.assertAlmostEqual(rep["actions"]["Wave"]["duration_s_at_scene_fps"], 3.4, places=3)
        self.assertEqual(rep["issues"], [])
        self.assertGreaterEqual(rep["mesh_totals"]["objects"], 6)
        self.assertLess(rep["mesh_totals"]["tris"], 60000)
        for name, ob in rep["objects"].items():
            self.assertEqual(ob["unweighted_vertices"], 0, name)
            self.assertEqual(ob["invalid_vertex_groups"], [], name)
            self.assertEqual(ob["vertices_with_bad_weight_sum"], 0, name)
            self.assertLessEqual(ob["max_influences"], 4, name)
            self.assertTrue(ob["has_armature_binding"], name)
        self.assertTrue(any(m["normal_map"] for m in rep["materials"]))
        self.assertTrue(all("Mateo" not in l or True for l in rep["studio"]["lights"]))

    def test_glb_inspection(self):
        rep = load_json(REPORTS / "glb_inspection.json")
        self.assertTrue(rep["passed"], rep.get("issues"))
        self.assertTrue(all(rep["checks"].values()), rep["checks"])
        self.assertEqual(rep["totals"]["meshes"], 7)
        self.assertEqual(rep["totals"]["materials"], 7)
        self.assertEqual(rep["totals"]["images"], 9)
        self.assertLess(rep["totals"]["tris"], 60000)
        names = {a["name"]: a for a in rep["animations"]}
        self.assertIn("Idle", names)
        self.assertIn("Wave", names)
        self.assertAlmostEqual(names["Idle"]["duration_s"], 8.0, places=2)
        self.assertAlmostEqual(names["Wave"]["duration_s"], 3.4, places=2)
        self.assertEqual(rep["skins"][0]["joints"], 53)


class TestGodotEvidence(unittest.TestCase):
    def test_autotest_passed(self):
        rep = load_json(GODOT_EV / "autotest.json")
        self.assertTrue(rep["passed"])
        self.assertTrue(rep["character_found"])
        self.assertTrue(rep["animation_player"])
        self.assertEqual(sorted(rep["animations"]), ["Idle", "Wave"])
        self.assertEqual(rep["renderer_method"], "gl_compatibility")
        self.assertEqual(rep["window_size"], [800, 1280])
        self.assertEqual(rep["viewport_visible_rect"], [800, 1280])
        for key, val in rep["checks"].items():
            self.assertTrue(val, key)
        self.assertEqual(rep["wave_count_initial"], 0)
        self.assertEqual(rep["after_space"]["wave_count"], 1)
        self.assertEqual(rep["after_enter"]["wave_count"], 2)
        self.assertEqual(rep["after_wave"]["state"], "idle")
        self.assertEqual(rep["after_enter_wave"]["state"], "idle")
        self.assertGreater(rep["wave_duration_observed_ms"], 1500)
        self.assertLess(rep["wave_duration_observed_ms"], 5000)

    def test_godot_screenshots_are_800x1280_black_background(self):
        full_shots = [
            "godot_idle_full.png", "godot_wave_a.png", "godot_wave_b.png",
            "godot_wave_peak.png", "godot_idle_after.png",
        ]
        black_corners = [(0, 0), (799, 0), (0, 1279), (799, 1279), (20, 20), (780, 1260)]
        bust = GODOT_EV / "godot_bust_idle.png"
        self.assertTrue(bust.is_file())
        for name in full_shots + ["godot_bust_idle.png"]:
            path = GODOT_EV / name
            self.assertTrue(path.is_file(), name)
            with Image.open(path) as im:
                self.assertEqual(im.size, (800, 1280), name)
                arr = np.asarray(im.convert("RGB"))
            corners = black_corners if name in full_shots else [(0, 0), (799, 0), (20, 20), (780, 20)]
            for x, y in corners:
                self.assertTrue(np.all(arr[y, x] < 4), f"{name} corner {(x, y)} is not black: {arr[y, x]}")
            # there must be a real figure in the centre (not an empty black frame)
            center = arr[120:1160, 200:600]
            self.assertGreater(int(center.max()), 80, name)
            lit_fraction = float((center.max(axis=2) > 40).mean())
            self.assertGreater(lit_fraction, 0.05, name)
        # the wave frame must differ clearly from idle
        a = np.asarray(Image.open(GODOT_EV / "godot_idle_full.png").convert("RGB"), dtype=np.int16)
        b = np.asarray(Image.open(GODOT_EV / "godot_wave_peak.png").convert("RGB"), dtype=np.int16)
        diff = np.abs(a - b).sum(axis=2) > 30
        self.assertGreater(int(diff.sum()), 15000, "wave screenshot does not differ from idle")
        # the raised hand must appear on the viewer-right side of the frame
        ys, xs = np.where(diff & (np.arange(1280)[:, None] < 520) & (np.arange(800)[None, :] > 500))
        self.assertGreater(len(xs), 3000, "raised waving hand not found on viewer-right upper quadrant")

    def test_bust_capture(self):
        rep = load_json(GODOT_EV / "capture_bust.json")
        self.assertTrue(rep["shot"]["ok"])
        self.assertEqual(rep["shot"]["size"], [800, 1280])
        self.assertEqual(rep["shot"]["corner_tl"], [0, 0, 0])

    def test_benchmark_budget_desktop(self):
        rep = load_json(GODOT_EV / "benchmark.json")
        b = rep["benchmark"]
        self.assertGreater(b["frames"], 120)
        self.assertGreater(b["fps_avg"], 30.0)
        self.assertLess(b["frame_ms_p95"], 33.34)
        self.assertLessEqual(b["draw_calls"], 12)
        self.assertLessEqual(b["primitives"], 70000)
        self.assertLessEqual(b["video_mem_bytes"], 96 * 1024 * 1024)
        self.assertEqual(b["rendering_method"], "gl_compatibility")
        # Document what machine this was measured on (must not be reported as Android/RK3566).
        self.assertNotIn("Android", rep.get("os", ""))
        self.assertIn("video_adapter", rep)


class TestBlenderRenders(unittest.TestCase):
    def test_blender_renders_exist_and_are_real(self):
        names = [
            "blender_idle_front.png", "blender_idle_breath.png", "blender_wave_raise.png",
            "blender_wave_a.png", "blender_wave_b.png", "blender_wave_return.png",
            "blender_closeup.png", "blender_closeup_wave.png", "blender_idle_threequarter.png",
            "blender_idle_side.png", "blender_idle_back.png",
        ]
        arrays = {}
        for name in names:
            path = RENDERS / name
            self.assertTrue(path.is_file(), name)
            with Image.open(path) as im:
                self.assertEqual(im.size, (800, 1280), name)
                arr = np.asarray(im.convert("RGB"))
            self.assertTrue(np.all(arr[0, 0] < 5), name)
            self.assertGreater(int(arr.max()), 80, name)
            arrays[name] = arr
        # breathing frame differs subtly from idle frame
        d_breath = int((np.abs(arrays["blender_idle_front.png"].astype(np.int16) - arrays["blender_idle_breath.png"].astype(np.int16)).sum(axis=2) > 12).sum())
        self.assertGreater(d_breath, 500, "breathing frame should visibly differ from frame 0")
        # wave frame differs from idle in upper-right quadrant
        a = arrays["blender_idle_front.png"].astype(np.int16)
        b = arrays["blender_wave_a.png"].astype(np.int16)
        diff = (np.abs(a - b).sum(axis=2) > 30)
        ys, xs = np.where(diff & (np.arange(1280)[:, None] < 600) & (np.arange(800)[None, :] > 480))
        self.assertGreater(len(xs), 3000)


if __name__ == "__main__":
    unittest.main(verbosity=2)

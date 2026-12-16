#!/usr/bin/env python3
"""Verification tests for the MATEO VIEW MPFB2 prototype.

Checks the generated artifacts (MPFB2-based Blender model, derived textures, GLB)
and the recorded Godot runtime evidence. It never touches the productive Mateo
installation or production data.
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

EXPECTED_MATERIALS = {"M_Body_Skin", "M_Eyes", "M_Eyebrows", "M_Hair", "M_TankTop", "M_Shorts"}
EXPECTED_MESHES = {"Mateo_Body", "Mateo_Eyes", "Mateo_Brows", "Mateo_Hair", "Mateo_TankTop", "Mateo_Shorts"}


def load_json(path: Path):
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


class TestArtifacts(unittest.TestCase):
    def test_required_project_files_exist(self):
        files = [
            ROOT / "README.md",
            ROOT / "THIRD_PARTY_NOTICES.md",
            ROOT / "blender" / "mateo_view.blend",
            ROOT / "blender" / "build_mpfb_mateo.py",
            ROOT / "blender" / "mpfb_animations.py",
            ROOT / "blender" / "mpfb_targets.json",
            ROOT / "blender" / "render_stills.py",
            ROOT / "godot" / "project.godot",
            ROOT / "godot" / "main.tscn",
            ROOT / "godot" / "scripts" / "main.gd",
            ROOT / "godot" / "assets" / "mateo_view.glb",
            ROOT / "godot" / "export_presets.cfg",
            ROOT / "tools" / "install_mpfb.sh",
            ROOT / "tools" / "prepare_mpfb_textures.py",
            ROOT / "tools" / "beard_uv_polys.json",
            ROOT / "tools" / "verify_blend.py",
            ROOT / "tools" / "verify_glb.py",
            ROOT / "tools" / "rebuild_all.sh",
            ROOT / "tools" / "run_tests.sh",
            ROOT / "tools" / "run_demo.sh",
        ]
        for path in files:
            self.assertTrue(path.is_file(), f"missing {path}")
            self.assertGreater(path.stat().st_size, 100, f"empty {path}")

    def test_mpfb_used_and_no_photo_mask(self):
        build_src = (ROOT / "blender" / "build_mpfb_mateo.py").read_text(encoding="utf-8")
        self.assertIn("from bl_ext.user_default.mpfb.services import", build_src)
        self.assertIn("HumanService.create_human", build_src)
        self.assertIn("HumanService.add_mhclo_asset", build_src)
        self.assertIn('"game_engine"', build_src)
        # the face must be modelled/sculpted + textured - the old photo-projected face mask is gone
        self.assertNotIn("face_master", build_src.lower())
        self.assertNotIn("FACE_SCALE", build_src)
        self.assertFalse((ROOT / "assets" / "textures" / "face_master_head.png").exists())
        targets = load_json(ROOT / "blender" / "mpfb_targets.json")
        self.assertGreaterEqual(len(targets["targets"]), 30)
        self.assertEqual(targets["macro"]["gender"], 1.0)
        self.assertIn("race", targets["macro"])

    def test_derived_texture_set(self):
        tex = ROOT / "assets" / "mpfb_textures"
        expected = {
            "skin_tan.png": ((2048, 2048), "RGB"),
            "skin_tan_hairy.png": ((1024, 1024), "RGB"),
            "skin_hair_mask.png": ((2048, 2048), "L"),
            "hair_dark.png": ((1024, 1024), "RGBA"),
            "eyebrow_dark.png": ((512, 512), "RGBA"),
            "eyes_brown.png": ((1024, 1024), "RGBA"),
            "tank_white.png": ((1024, 1024), "RGBA"),
            "tank_normal.png": ((1024, 1024), None),
            "shorts_cream.png": ((1024, 1024), None),
            "shorts_normal.png": ((1024, 1024), None),
        }
        for name, (size, mode) in expected.items():
            path = tex / name
            self.assertTrue(path.is_file(), name)
            with Image.open(path) as im:
                self.assertEqual(im.size, size, name)
                if mode is not None:
                    self.assertEqual(im.mode, mode, name)
        # alpha channels required for hair cards and eyebrows
        for name in ("hair_dark.png", "eyebrow_dark.png"):
            a = np.asarray(Image.open(tex / name).convert("RGBA"))
            self.assertLess(float(a[..., 3].min()), 30, name)
            self.assertGreater(float(a[..., 3].max()), 200, name)
        # shorts must be plain cream (not colourful swim pattern)
        s = np.asarray(Image.open(tex / "shorts_cream.png").convert("RGB")).astype(np.float32)
        self.assertGreater(float(s[..., 0].mean()), float(s[..., 2].mean()) + 15)
        self.assertLess(float((s[..., 0] - s[..., 2]).std()), 25.0)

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
        for needle in ["KEY_SPACE", "KEY_ENTER", "InputEventScreenTouch", "func trigger_wave",
                       '"Wave"', '"Idle"', "M_Body_Skin", "M_Hair", "M_TankTop", "M_Shorts",
                       "TRANSPARENCY_ALPHA_SCISSOR", "alpha_scissor_threshold"]:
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
        self.assertTrue(any(m["double_sided"] for m in rep["materials"]))

    def test_glb_inspection(self):
        rep = load_json(REPORTS / "glb_inspection.json")
        self.assertTrue(rep["passed"], rep.get("issues"))
        self.assertTrue(all(rep["checks"].values()), rep["checks"])
        self.assertEqual(rep["totals"]["meshes"], 6)
        self.assertEqual(rep["totals"]["materials"], 6)
        self.assertEqual(rep["totals"]["images"], 8)
        self.assertLess(rep["totals"]["tris"], 60000)
        self.assertEqual({m["name"] for m in rep["meshes"]}, EXPECTED_MESHES)
        self.assertEqual({m["name"] for m in rep["materials"]}, EXPECTED_MATERIALS)
        image_names = {i["name"] for i in rep["images"]}
        self.assertIn("skin_tan_hairy", image_names)
        self.assertIn("hair_dark", image_names)
        self.assertFalse(any("face_master" in (n or "") for n in image_names), image_names)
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
        self.assertEqual(set(rep["materials"]), EXPECTED_MATERIALS)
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
        self.assertTrue((GODOT_EV / "godot_bust_idle.png").is_file())
        for name in full_shots + ["godot_bust_idle.png"]:
            path = GODOT_EV / name
            self.assertTrue(path.is_file(), name)
            with Image.open(path) as im:
                self.assertEqual(im.size, (800, 1280), name)
                arr = np.asarray(im.convert("RGB"))
            corners = black_corners if name in full_shots else [(0, 0), (799, 0), (20, 20), (780, 20)]
            for x, y in corners:
                self.assertTrue(np.all(arr[y, x] < 4), f"{name} corner {(x, y)} is not black: {arr[y, x]}")
            center = arr[100:1170, 180:620]
            self.assertGreater(int(center.max()), 80, name)
            lit_fraction = float((center.max(axis=2) > 40).mean())
            self.assertGreater(lit_fraction, 0.05, name)
        a = np.asarray(Image.open(GODOT_EV / "godot_idle_full.png").convert("RGB"), dtype=np.int16)
        b = np.asarray(Image.open(GODOT_EV / "godot_wave_peak.png").convert("RGB"), dtype=np.int16)
        diff = np.abs(a - b).sum(axis=2) > 30
        self.assertGreater(int(diff.sum()), 15000, "wave screenshot does not differ from idle")
        ys, xs = np.where(diff & (np.arange(1280)[:, None] < 520) & (np.arange(800)[None, :] > 480))
        self.assertGreater(len(xs), 2500, "raised waving hand not found on viewer-right upper quadrant")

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
        self.assertLessEqual(b["primitives"], 60000)
        self.assertLessEqual(b["video_mem_bytes"], 128 * 1024 * 1024)
        self.assertEqual(b["rendering_method"], "gl_compatibility")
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
        d_breath = int((np.abs(arrays["blender_idle_front.png"].astype(np.int16)
                                - arrays["blender_idle_breath.png"].astype(np.int16)).sum(axis=2) > 12).sum())
        self.assertGreater(d_breath, 300, "breathing frame should visibly differ from frame 0")
        a = arrays["blender_idle_front.png"].astype(np.int16)
        best = 0
        for name in ("blender_wave_raise.png", "blender_wave_a.png", "blender_wave_b.png"):
            diff = (np.abs(a - arrays[name].astype(np.int16)).sum(axis=2) > 30)
            ys, xs = np.where(diff & (np.arange(1280)[:, None] < 600) & (np.arange(800)[None, :] > 480))
            best = max(best, len(xs))
        self.assertGreater(best, 2500, "no raised waving hand found in wave stills")


if __name__ == "__main__":
    unittest.main(verbosity=2)

#!/usr/bin/env python3
"""Verification tests for the MATEO VIEW MPFB2 prototype.

Checks generated artifacts (MPFB2 model, derived textures, facial shape keys, GLB),
the real Godot runtime evidence (black game scene + separate neutral face-QC studio)
and the documented reference comparisons. It never touches the productive Mateo
installation or production data.
"""
from __future__ import annotations

import json
import re
import struct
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
AGENTS = EVIDENCE / "agents"

EXPECTED_MATERIALS = {"M_Body_Skin", "M_Eyebrows", "M_Eyes", "M_Hair", "M_Hair_Base",
                      "M_Mouth", "M_Shorts", "M_TankTop"}
EXPECTED_MESHES = {"Mateo_Body", "Mateo_Brows", "Mateo_Eyes", "Mateo_Hair", "Mateo_Mouth",
                   "Mateo_Shorts", "Mateo_TankTop"}
BODY_TARGETS = ["identity_mateo", "blink_L", "blink_R", "smile_L", "smile_R",
                "brow_up_L", "brow_up_R", "jaw_open", "mouth_wide", "mouth_round"]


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
            ROOT / "blender" / "mpfb_identity.py",
            ROOT / "blender" / "mpfb_face_shapes.py",
            ROOT / "blender" / "mpfb_curly_hair.py",
            ROOT / "blender" / "transfer_identity_shape.py",
            ROOT / "blender" / "render_stills.py",
            ROOT / "godot" / "project.godot",
            ROOT / "godot" / "main.tscn",
            ROOT / "godot" / "qc_face.tscn",
            ROOT / "godot" / "qc_body.tscn",
            ROOT / "godot" / "qc_shirtless.tscn",
            ROOT / "godot" / "scripts" / "main.gd",
            ROOT / "godot" / "scripts" / "qc_face.gd",
            ROOT / "godot" / "scripts" / "qc_body.gd",
            ROOT / "godot" / "scripts" / "qc_shirtless.gd",
            ROOT / "godot" / "assets" / "mateo_view.glb",
            ROOT / "godot" / "assets" / "mateo_view_shirtless.glb",
            ROOT / "godot" / "export_presets.cfg",
            ROOT / "tools" / "install_mpfb.sh",
            ROOT / "tools" / "prepare_mpfb_textures.py",
            ROOT / "tools" / "head_uv_polys.json",
            ROOT / "tools" / "export_uv_polys.py",
            ROOT / "tools" / "verify_blend.py",
            ROOT / "tools" / "verify_glb.py",
            ROOT / "tools" / "make_face_compare.py",
            ROOT / "tools" / "make_fullbody_compare.py",
            ROOT / "tools" / "rebuild_all.sh",
            ROOT / "tools" / "run_tests.sh",
            ROOT / "tools" / "run_demo.sh",
            AGENTS / "face_recon" / "README.md",
            AGENTS / "modeling" / "findings.md",
            AGENTS / "texturing" / "preview_sheet.png",
            AGENTS / "rigging" / "report.md",
            REPORTS / "character_compare_fullbody.png",
        ]
        for path in files:
            self.assertTrue(path.is_file(), f"missing {path}")
            self.assertGreater(path.stat().st_size, 100, f"empty {path}")
        # stale procedural / earlier-round files must stay removed
        for stale in ("blender/build_mateo.py", "tools/generate_textures.py", "tools/beard_uv_polys.json",
                      "tools/apply_body_hair.py", "assets/textures/face_master_head.png",
                      "assets/mpfb_textures/hair_dark.png", "assets/mpfb_textures/hair_curls.png",
                      "assets/mpfb_textures/skin_normal.png", "assets/mpfb_textures/eyelashes_dark.png",
                      "assets/mpfb_textures/beard_soft.png"):
            self.assertFalse((ROOT / stale).exists(), f"stale file present: {stale}")

    def test_mpfb_used_and_approved_reference_projection(self):
        build_src = (ROOT / "blender" / "build_mpfb_mateo.py").read_text(encoding="utf-8")
        self.assertIn("from bl_ext.user_default.mpfb.services import", build_src)
        self.assertIn("HumanService.create_human", build_src)
        self.assertIn("HumanService.add_mhclo_asset", build_src)
        self.assertIn('"game_engine"', build_src)
        self.assertNotIn("face_master", build_src.lower())
        self.assertNotIn("FACE_SCALE", build_src)
        self.assertFalse((ROOT / "assets" / "textures" / "face_master_head.png").exists())
        # Round 5: the approved reference photo is projected read-only into the derived
        # skin texture (no raw reference image is embedded in the GLB).
        prep_src = (ROOT / "tools" / "prepare_mpfb_textures.py").read_text(encoding="utf-8")
        self.assertIn("apply_reference_face", prep_src)
        self.assertIn("face_master.png", prep_src)
        self.assertIn("apply_reference_face(base, masks)", prep_src)
        targets = load_json(ROOT / "blender" / "mpfb_targets.json")
        self.assertGreaterEqual(len(targets["targets"]), 55)
        self.assertEqual(targets["macro"]["gender"], 1.0)
        self.assertIn("race", targets["macro"])
        # identity/brow/shape modules are real project modules, not just documentation
        ident = (ROOT / "blender" / "mpfb_identity.py").read_text(encoding="utf-8")
        for needle in ("sculpt_identity", "build_brows", "EYE_CENTER_X", "cheek", "gonion"):
            self.assertIn(needle, ident)
        shapes = (ROOT / "blender" / "mpfb_face_shapes.py").read_text(encoding="utf-8")
        for needle in ("blink_L", "smile_L", "brow_up_L", "jaw_open", "mouth_wide", "mouth_round",
                       "build_mouth_interior", "Mateo_Mouth"):
            self.assertIn(needle, shapes)

    def test_supplied_shape_key_script_adapted_for_mpfb_topology(self):
        src = (ROOT / "blender" / "transfer_identity_shape.py").read_text(encoding="utf-8")
        for needle in ("Mateo_Body", "Mateo_Body_EDIT", "identity_mateo",
                       "len(bm.vertices) != len(em.vertices)",
                       "len(bm.polygons) != len(em.polygons)",
                       "len(bm.edges) != len(em.edges)",
                       "tuple(a.vertices) != tuple(b.vertices)",
                       "existiert bereits", "matrix_world.inverted() @ edited.matrix_world",
                       "base.shape_key_add(name=\"Basis\", from_mix=False)"):
            self.assertIn(needle, src, needle)
        # actual transfer ran in the final build on 13k+ MPFB vertices
        meta = load_json(REPORTS / "build_meta.json")
        tr = meta["identity_transfer"]
        self.assertEqual(tr["key"], "identity_mateo")
        self.assertGreater(tr["vertices"], 13000)
        self.assertGreater(tr["polygons"], 13000)
        self.assertEqual(tr["basis_created"], True)

    def test_derived_texture_set(self):
        tex = ROOT / "assets" / "mpfb_textures"
        expected = {
            "skin_tan.png": ((2048, 2048), "RGB"),
            "skin_tan_hairy.png": ((2048, 2048), "RGB"),
            "skin_hair_mask.png": ((2048, 2048), "L"),
            "skin_roughness.png": ((1024, 1024), "RGB"),
            "eyebrow_dark.png": ((512, 128), "RGBA"),
            "eyes_brown.png": ((1024, 1024), "RGBA"),
            "hair_strands.png": ((512, 512), "RGB"),
            "mouth_interior.png": ((512, 256), "RGB"),
            "tank_white.png": ((1024, 1024), "RGBA"),
            "tank_normal.png": ((1024, 1024), "RGBA"),
            "shorts_cream.png": ((1024, 1024), "RGBA"),
            "shorts_normal.png": ((1024, 1024), "RGB"),
        }
        self.assertEqual({p.name for p in tex.glob("*.png")}, set(expected))
        for name, (size, mode) in expected.items():
            path = tex / name
            self.assertTrue(path.is_file(), name)
            with Image.open(path) as im:
                self.assertEqual(im.size, size, name)
                self.assertEqual(im.mode, mode, name)
        # eyebrow alpha is sparse/wispy (not a solid sticker)
        a = np.asarray(Image.open(tex / "eyebrow_dark.png").convert("RGBA"))
        self.assertLess(float(a[..., 3].min()), 30)
        self.assertGreater(float(a[..., 3].max()), 200)
        self.assertLess(float((a[..., 3] > 128).mean()), 0.48)
        # iris texture must be warm brown (R > G > B) in the iris region
        e = np.asarray(Image.open(tex / "eyes_brown.png").convert("RGB")).astype(float)
        iris = e[180:430, 600:850]
        self.assertGreater(float(iris[..., 0].mean()), float(iris[..., 1].mean()) + 12)
        self.assertGreater(float(iris[..., 1].mean()), float(iris[..., 2].mean()) + 8)
        # dark espresso hair texture (mean luminance well below skin)
        h = np.asarray(Image.open(tex / "hair_strands.png").convert("RGB")).astype(float)
        self.assertLess(float(h.mean()), 80.0)
        self.assertGreater(float(h[..., 0].mean()), float(h[..., 2].mean()) + 8)
        # shorts plain cream, not a coloured swim print
        s = np.asarray(Image.open(tex / "shorts_cream.png").convert("RGB")).astype(float)
        self.assertGreater(float(s[..., 0].mean()), float(s[..., 2].mean()) + 15)
        self.assertLess(float((s[..., 0] - s[..., 2]).std()), 25.0)
        # roughness map is data variation around matte skin (not flat/pure black)
        r = np.asarray(Image.open(tex / "skin_roughness.png").convert("L")).astype(float)
        self.assertGreater(float(r.mean()), 100.0)
        self.assertLess(float(r.mean()), 190.0)
        self.assertGreater(float(r.std()), 2.0)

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

    def test_godot_scripts_expose_wave_face_and_qc_controls(self):
        src = (ROOT / "godot" / "scripts" / "main.gd").read_text(encoding="utf-8")
        for needle in ["KEY_SPACE", "KEY_ENTER", "InputEventScreenTouch", "func trigger_wave",
                       '"Wave"', '"Idle"', "M_Body_Skin", "M_Hair", "M_Hair_Base", "M_TankTop",
                       "M_Shorts", "M_Mouth", "TRANSPARENCY_ALPHA_SCISSOR", "alpha_scissor_threshold",
                       "find_blend_shape_by_name", "SMILE_IDLE", "smile_L", "blink_L", "identity_mateo"]:
            self.assertIn(needle, src, needle)
        self.assertRegex(src, re.compile(r"func _unhandled_input\(event: InputEvent\)"))
        self.assertRegex(src, re.compile(r"func _process\(delta: float\)"))
        qc = (ROOT / "godot" / "scripts" / "qc_face.gd").read_text(encoding="utf-8")
        for needle in ["faceqc", "front_neutral", "front_smile", "front_blink", "front_jaw_open",
                       "tq_smile", "profile_neutral", "find_blend_shape_by_name", "faceqc_report.json"]:
            self.assertIn(needle, qc, needle)
        qcs = (ROOT / "godot" / "scripts" / "qc_shirtless.gd").read_text(encoding="utf-8")
        for needle in ["shirtlessqc", "ArmsBehindHead", "shirtless_idle_front", "shirtless_arms_behind_head_upper",
                       "shirtlessqc_report.json", "AnimationPlayer"]:
            self.assertIn(needle, qcs, needle)
        scene = (ROOT / "godot" / "qc_shirtless.tscn").read_text(encoding="utf-8")
        self.assertIn("mateo_view_shirtless.glb", scene)


class TestInspections(unittest.TestCase):
    def test_blend_inspection(self):
        rep = load_json(REPORTS / "blend_inspection.json")
        self.assertTrue(rep["passed"], rep.get("issues"))
        self.assertEqual(rep["bone_count"], 53)
        self.assertEqual(rep["actions"]["Idle"]["duration_s_at_scene_fps"], 8.0)
        self.assertAlmostEqual(rep["actions"]["Wave"]["duration_s_at_scene_fps"], 3.4, places=3)
        self.assertAlmostEqual(rep["actions"]["ArmsBehindHead"]["duration_s_at_scene_fps"], 4.0, places=3)
        self.assertEqual(rep["issues"], [])
        self.assertEqual(rep["mesh_totals"]["objects"], 7)
        self.assertEqual(rep["mesh_totals"]["tris"], 76241)
        self.assertLess(rep["mesh_totals"]["tris"], 120000)
        for name, ob in rep["objects"].items():
            self.assertEqual(ob["unweighted_vertices"], 0, name)
            self.assertEqual(ob["invalid_vertex_groups"], [], name)
            self.assertEqual(ob["vertices_with_bad_weight_sum"], 0, name)
            self.assertLessEqual(ob["max_influences"], 4, name)
            self.assertTrue(ob["has_armature_binding"], name)
        sk = rep["objects"]["Mateo_Body"]["shape_keys"]
        self.assertEqual(sk["keys"], BODY_TARGETS)
        self.assertEqual(sk["defaults"]["identity_mateo"], 1.0)
        self.assertTrue(all(v == 0.0 for k, v in sk["defaults"].items() if k != "identity_mateo"))
        self.assertEqual(rep["objects"]["Mateo_Brows"]["shape_keys"]["keys"], ["brow_up_L", "brow_up_R"])
        mat_names = {m["name"] for m in rep["materials"]}
        self.assertEqual(mat_names, EXPECTED_MATERIALS)
        self.assertTrue(any(m["normal_map"] for m in rep["materials"] if m["name"] in ("M_TankTop", "M_Shorts")))
        self.assertFalse(any(m["name"] == "M_Body_Skin" and m["normal_map"] for m in rep["materials"]))
        self.assertTrue(any(m["double_sided"] for m in rep["materials"]))

    def test_glb_inspection(self):
        rep = load_json(REPORTS / "glb_inspection.json")
        self.assertTrue(rep["passed"], rep.get("issues"))
        self.assertTrue(all(rep["checks"].values()), rep["checks"])
        self.assertEqual(rep["totals"]["meshes"], 7)
        self.assertEqual(rep["totals"]["materials"], 8)
        self.assertEqual(rep["totals"]["images"], 10)
        self.assertEqual(rep["totals"]["tris"], 76241)
        self.assertEqual(rep["totals"]["joints"], 53)
        self.assertEqual({m["name"] for m in rep["meshes"]}, EXPECTED_MESHES)
        self.assertEqual({m["name"] for m in rep["materials"]}, EXPECTED_MATERIALS)
        image_names = {i["name"] for i in rep["images"]}
        self.assertNotIn("face_master", image_names)
        self.assertNotIn("hair_dark", image_names)
        self.assertNotIn("skin_normal", image_names)
        by_mesh = {m["name"]: m for m in rep["meshes"]}
        self.assertEqual(by_mesh["Mateo_Body"]["morph_targets"], BODY_TARGETS)
        self.assertEqual(by_mesh["Mateo_Brows"]["morph_targets"], ["brow_up_L", "brow_up_R"])
        self.assertEqual(by_mesh["Mateo_Hair"]["primitive_count"], 2)
        by_mat = {m["name"]: m for m in rep["materials"]}
        self.assertEqual(by_mat["M_Hair"]["alpha_mode"], "OPAQUE")
        self.assertEqual(by_mat["M_Hair_Base"]["alpha_mode"], "OPAQUE")
        self.assertTrue(by_mat["M_Body_Skin"]["has_roughness_texture"])
        self.assertFalse(by_mat["M_Body_Skin"]["has_normal_texture"])
        names = {a["name"]: a for a in rep["animations"]}
        self.assertEqual(sorted(names), ["ArmsBehindHead", "Idle", "Wave"])
        self.assertAlmostEqual(names["Idle"]["duration_s"], 8.0, places=2)
        self.assertAlmostEqual(names["Wave"]["duration_s"], 3.4, places=2)
        self.assertAlmostEqual(names["ArmsBehindHead"]["duration_s"], 4.0, places=2)


class TestGodotEvidence(unittest.TestCase):
    def test_autotest_passed(self):
        rep = load_json(GODOT_EV / "autotest.json")
        self.assertTrue(rep["passed"])
        self.assertTrue(rep["character_found"])
        self.assertTrue(rep["animation_player"])
        self.assertEqual(sorted(rep["animations"]), ["ArmsBehindHead", "Idle", "Wave"])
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
        self.assertGreaterEqual(rep["face_meshes"], 2)
        for shape in BODY_TARGETS:
            self.assertTrue(rep["face_shapes"].get(shape), shape)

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

    def test_face_qc_captures_and_expression_shapes(self):
        report = load_json(GODOT_EV / "faceqc_report.json")
        names = report["shape_names"]
        self.assertEqual(names["Mateo_Body"], ["identity_mateo"] + BODY_TARGETS[1:])
        self.assertEqual(names["Mateo_Brows"], ["brow_up_L", "brow_up_R"])
        caps = report["captures"]
        for required in ["front_neutral", "front_smile", "front_blink", "front_jaw_open",
                         "front_mouth_wide", "front_mouth_round", "tq_smile", "profile_neutral"]:
            self.assertIn(required, caps, required)
            self.assertTrue(caps[required]["ok"], required)
            self.assertEqual(caps[required]["size"], [800, 800], required)
        arrs = {}
        for name in ["front_neutral", "front_smile", "front_blink", "front_jaw_open",
                     "front_mouth_wide", "front_mouth_round", "tq_smile", "profile_neutral"]:
            path = GODOT_EV / f"face_{name}.png"
            self.assertTrue(path.is_file(), name)
            with Image.open(path) as im:
                self.assertEqual(im.size, (800, 800), name)
                arr = np.asarray(im.convert("RGB"))
            # neutral warm studio background (not the black game scene)
            self.assertGreater(int(arr[10, 10].sum()), 120, name)
            self.assertGreater(float(arr.mean()), 40.0, name)
            arrs[name] = arr
        neutral = arrs["front_neutral"].astype(np.int16)
        smile = arrs["front_smile"].astype(np.int16)
        blink = arrs["front_blink"].astype(np.int16)
        jaw = arrs["front_jaw_open"].astype(np.int16)
        face = (slice(250, 620), slice(240, 560))
        self.assertGreater(int((np.abs(neutral[face] - smile[face]).sum(axis=2) > 25).sum()), 1200,
                           "smile shape does not visibly change the face")
        eyes = (slice(270, 350), slice(270, 530))
        self.assertGreater(int((np.abs(smile[eyes] - blink[eyes]).sum(axis=2) > 25).sum()), 250,
                           "blink shape does not visibly close the eyes")
        mouth = (slice(400, 540), slice(300, 500))
        self.assertGreater(int((np.abs(neutral[mouth] - jaw[mouth]).sum(axis=2) > 25).sum()), 400,
                           "jaw_open does not visibly open the mouth")
        self.assertTrue((GODOT_EV / "face_expression_sheet.png").is_file())
        compare = REPORTS / "face_compare_master_vs_model.png"
        self.assertTrue(compare.is_file())
        self.assertGreater(compare.stat().st_size, 100_000)

    def test_body_qc_captures_exist(self):
        report = load_json(GODOT_EV / "bodyqc_report.json")
        for view in ["front", "threequarter", "side", "back"]:
            self.assertIn(view, report["captures"], view)
            self.assertTrue(report["captures"][view]["ok"], view)
            self.assertEqual(report["captures"][view]["size"], [800, 1280], view)
            path = GODOT_EV / f"body_{view}.png"
            self.assertTrue(path.is_file(), f"body_{view}.png")
            with Image.open(path) as im:
                self.assertEqual(im.size, (800, 1280), view)
                arr = np.asarray(im.convert("RGB"))
            # neutral studio background, not the black game scene
            self.assertGreater(int(arr[8, 8].sum()), 100, view)
            self.assertGreater(int(arr[40:1200, 200:600].max()), 80, view)
        # direct fullbody comparison sheet with master must exist
        sheet = REPORTS / "character_compare_fullbody.png"
        self.assertTrue(sheet.is_file())
        self.assertGreater(sheet.stat().st_size, 100_000)

    def test_shirtless_and_arms_behind_head_captures(self):
        report = load_json(GODOT_EV / "shirtlessqc_report.json")
        self.assertIn("ArmsBehindHead", report["animations"])
        required = ["shirtless_idle_front", "shirtless_arms_behind_head_front",
                    "shirtless_arms_behind_head_upper", "shirtless_arms_behind_head_upper_tq",
                    "shirtless_arms_behind_head_side", "shirtless_idle_back"]
        arrays = {}
        for name in required:
            self.assertTrue(report["captures"][name]["ok"], name)
            self.assertEqual(report["captures"][name]["size"], [800, 1280], name)
            path = GODOT_EV / f"{name}.png"
            self.assertTrue(path.is_file(), name)
            with Image.open(path) as im:
                self.assertEqual(im.size, (800, 1280), name)
                arr = np.asarray(im.convert("RGB"))
            self.assertGreater(int(arr[10, 10].sum()), 100, name)
            self.assertGreater(int(arr.max()), 80, name)
            arrays[name] = arr
        a = arrays["shirtless_idle_front"].astype(np.int16)
        b = arrays["shirtless_arms_behind_head_front"].astype(np.int16)
        self.assertGreater(int((np.abs(a - b).sum(axis=2) > 30).sum()), 12000,
                           "arms-behind-head pose must visibly differ from idle")
        self.assertTrue((GODOT_EV / "contact_shirtless.png").is_file())
        # shirtless GLB must not contain the tank top mesh/material and must carry all 3 actions
        raw = (ROOT / "godot" / "assets" / "mateo_view_shirtless.glb").read_bytes()
        magic, version, _length = struct.unpack_from("<III", raw, 0)
        self.assertEqual((magic, version), (0x46546C67, 2))
        jlen = struct.unpack_from("<I", raw, 12)[0]
        g = json.loads(raw[20:20 + jlen])
        self.assertNotIn("Mateo_TankTop", [m.get("name") for m in g.get("meshes", [])])
        self.assertNotIn("M_TankTop", [m.get("name") for m in g.get("materials", [])])
        self.assertEqual(sorted(a.get("name") for a in g.get("animations", [])), ["ArmsBehindHead", "Idle", "Wave"])

    def test_benchmark_budget_desktop(self):
        rep = load_json(GODOT_EV / "benchmark.json")
        b = rep["benchmark"]
        self.assertGreater(b["frames"], 120)
        self.assertGreater(b["fps_avg"], 30.0)
        self.assertLess(b["frame_ms_p95"], 33.34)
        self.assertLessEqual(b["draw_calls"], 12)
        self.assertLessEqual(b["primitives"], 120000)
        self.assertLessEqual(b["video_mem_bytes"], 128 * 1024 * 1024)
        self.assertLessEqual(b["texture_mem_bytes"], 128 * 1024 * 1024)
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

    def test_docs_honest_about_open_limits(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for needle in ["MPFB2", "identity_mateo", "DECA", "3DDFA", "RK3566", "Blender",
                       "Shape Keys", "Blinzeln", "Lippen", "offen"]:
            self.assertIn(needle, readme, needle)
        notices = (ROOT / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
        for needle in ("MPFB2", "GPL-3.0-or-later", "CC0", "CC-BY", "Elvaerwyn", "3DDFA", "DECA"):
            self.assertIn(needle, notices, needle)


if __name__ == "__main__":
    unittest.main(verbosity=2)

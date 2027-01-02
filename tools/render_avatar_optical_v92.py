#!/usr/bin/env python3
"""v92 optical evidence renderer (before/after) for the three new avatars.

Run Blender background with a master (or a backup copy) and an output directory:
    Blender -b --factory-startup --disable-autoexec --python-exit-code 1 \
      --python tools/render_avatar_optical_v92.py -- \
      --master Avatare/Master/sun_jian_qi.blend --avatar sun_jian_qi \
      --out-dir /tmp/v92_render/after --outfit sport --samples 12

Renders identical camera/pose views: full body (stand), face, upper body,
armpits raised (custom raise), relaxed stand, arms behind head, overhead stretch.
Only in-memory studio objects are created; the master is never saved.
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Avatare" / "Skripte"))
from avatar_outfits import SLOTS  # noqa: E402
from avatar_rig import SimsRig, rest_pair  # noqa: E402


def add_light(scene, name, loc, target, energy, color, size):
    data = bpy.data.lights.new(name, "AREA")
    data.energy = energy
    data.color = color
    data.size = size
    ob = bpy.data.objects.new(name, data)
    scene.collection.objects.link(ob)
    ob.location = Vector(loc)
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return ob


def setup_studio(scene):
    world = bpy.data.worlds.new("V92_Studio_World")
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.025, 0.023, 0.021, 1.0)
    bg.inputs[1].default_value = 0.16
    scene.world = world
    mat = bpy.data.materials.new("V92_Studio_Floor")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.16, 0.14, 0.12, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.9
    bpy.ops.mesh.primitive_plane_add(size=20.0, location=(0.0, 0.0, 0.0))
    floor = bpy.context.active_object
    floor.name = "V92_Studio_Floor"
    floor.data.materials.append(mat)
    add_light(scene, "V92_Key", (-2.2, -2.8, 2.6), (0, 0, 1.1), 320, (1.0, 0.93, 0.85), 2.3)
    add_light(scene, "V92_Fill", (2.3, -2.5, 1.65), (0, 0, 1.1), 70, (0.87, 0.92, 1.0), 3.2)
    add_light(scene, "V92_RimR", (1.5, 1.55, 2.45), (0, 0, 1.3), 190, (1.0, 0.87, 0.72), 1.3)
    add_light(scene, "V92_RimL", (-1.55, 1.45, 2.25), (0, 0, 1.3), 75, (0.93, 0.93, 1.0), 1.4)
    add_light(scene, "V92_Low", (0, -2.8, 0.35), (0, 0, 0.55), 35, (1.0, 0.92, 0.84), 2.4)
    scene.render.engine = "CYCLES"
    scene.cycles.use_denoising = True
    scene.cycles.device = "CPU"
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 94
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass


def select_outfit(scene, armature, outfit):
    slot = SLOTS.index(outfit) if outfit in SLOTS else 0
    armature["visible_outfit"] = slot
    for obj in scene.objects:
        if obj.type != "MESH" or obj.name.startswith("V92_Studio"):
            continue
        variant = obj.get("visible_outfit_variant")
        if variant is None and obj.get("avatar_hair_variant") is not None:
            variant = obj.get("avatar_hair_variant")
        match = (variant == outfit) if outfit != "basis" else (not variant)
        if variant is None and outfit != "basis" and not obj.get("avatar_hair_variant"):
            match = False
        obj.hide_render = not match
        obj.hide_viewport = not match
    bpy.context.view_layer.update()


def set_pose(solver, kind):
    solver.clear()
    if kind == "raised":
        # Arms raised overhead/forward like a natural reach: both axillary
        # hollows face the camera while the shoulders are elevated.
        channels, _meta = solver.channels_for_clip("stand", 0.5)
        channels["spine_pitch"] = -8.0
        channels["root_z"] = 0.006
        for side in "lr":
            channels[f"{side}_shoulder_drop"] = -42.0
            channels[f"{side}_shoulder_front"] = 48.0
            channels[f"{side}_clavicle_elevate"] = 12.0
            channels[f"{side}_elbow_bend"] = 28.0
            channels[f"{side}_shoulder_twist"] = 0.0
        solver.apply(channels)
    elif kind == "arms_behind_head":
        channels, meta = solver.channels_for_clip("arms_behind_head", 2.2)
        # Keep a natural standing lower body (the clip is authored as a pose
        # reference with a seat hint; the upper-body/arm targets are identical).
        for k in ("pelvis_x", "pelvis_y", "pelvis_z", "pelvis_pitch", "spine_pitch"):
            channels[k] = 0.0
        solver.apply(channels, hands=meta["hand_targets"])
    elif kind == "stretch":
        solver.pose_clip("stretch", 2.15)
    elif kind == "relaxed":
        solver.pose_clip("relaxed", 1.4)
    else:
        solver.pose_clip("stand", 0.6)
    bpy.context.view_layer.update()


def render(scene, solver, cam, cam_data, out_path: Path, pose_kind, loc, target, lens, rx, ry):
    set_pose(solver, pose_kind)
    cam.location = Vector(loc)
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    cam_data.lens = lens
    scene.render.resolution_x = rx
    scene.render.resolution_y = ry
    scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)
    print(f"OPTICAL_RENDER {out_path.name} pose={pose_kind} size={rx}x{ry}", flush=True)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--master", type=Path, required=True)
    ap.add_argument("--avatar", required=True)
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--outfit", default="sport", choices=list(SLOTS))
    ap.add_argument("--samples", type=int, default=12)
    ap.add_argument("--views", default="all")
    args = ap.parse_args(argv)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(args.master), load_ui=False, use_scripts=False)
    scene = bpy.context.scene
    body, armature = rest_pair(scene)
    select_outfit(scene, armature, args.outfit)
    setup_studio(scene)
    scene.cycles.samples = max(4, args.samples)
    solver = SimsRig(body, armature)
    cam_data = bpy.data.cameras.new("V92_Cam")
    cam = bpy.data.objects.new("V92_Cam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam_data.sensor_fit = "VERTICAL"
    cam_data.sensor_height = 24.0
    cam_data.dof.use_dof = False

    views = {
        "full": ("stand", (0.0, -6.75, 0.98), (0.0, 0.0, 0.92), 70.0, 560, 840),
        "face": ("stand", (0.0, -1.55, 1.76), (0.0, -0.02, 1.705), 85.0, 560, 640),
        "upper": ("stand", (0.0, -3.0, 1.45), (0.0, 0.0, 1.36), 70.0, 560, 700),
        "armpits_raised": ("raised", (0.0, -2.45, 1.64), (0.0, 0.0, 1.61), 52.0, 700, 800),
        "relaxed_stand": ("relaxed", (0.0, -6.75, 0.98), (0.0, 0.0, 0.92), 70.0, 560, 840),
        "arms_behind_head": ("arms_behind_head", (0.0, -6.75, 0.98), (0.0, 0.0, 0.92), 70.0, 560, 840),
        "stretch": ("stretch", (0.0, -7.4, 1.15), (0.0, 0.0, 1.05), 70.0, 560, 840),
    }
    for name, (pose, loc, target, lens, rx, ry) in views.items():
        if args.views != "all" and name not in args.views.split(","):
            continue
        render(scene, solver, cam, cam_data, args.out_dir / f"{args.avatar}_{name}.jpg",
               pose, loc, target, lens, rx, ry)


if __name__ == "__main__":
    main()

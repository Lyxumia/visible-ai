#!/usr/bin/env python3
"""Render verification stills from mateo_view.blend with EEVEE (local, free).

Usage:
  Blender -b mateo-view/blender/mateo_view.blend --python mateo-view/blender/render_stills.py -- \
      --out mateo-view/evidence/renders
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--out", default=str(Path(__file__).resolve().parent.parent / "evidence" / "renders"))
ap.add_argument("--res", default="800x1280")
ap.add_argument("--only", default="")
ap.add_argument("--samples", type=int, default=48)
ap.add_argument("--exposure", type=float, default=-0.9)
ap.add_argument("--view-transform", default="AgX")
args = ap.parse_args(argv)
OUT = Path(args.out)
OUT.mkdir(parents=True, exist_ok=True)
W, H = map(int, args.res.split("x"))

scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE"
scene.render.resolution_x = W
scene.render.resolution_y = H
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"
scene.render.film_transparent = False
scene.view_settings.view_transform = args.view_transform
scene.view_settings.exposure = args.exposure
try:
    scene.eevee.taa_render_samples = args.samples
except Exception:
    pass

arm = bpy.data.objects["Mateo_Rig"]
cam = bpy.data.objects["Studio_Camera"]


def set_action(name):
    act = bpy.data.actions[name]
    ad = arm.animation_data
    ad.action = act
    if act.slots:
        ad.action_slot = act.slots[0]


def look_at(loc, target, lens=42.0):
    cam.location = Vector(loc)
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens
    cam.data.sensor_fit = "VERTICAL"
    cam.data.sensor_height = 24.0


def render(name, action, frame):
    set_action(action)
    scene.frame_set(frame)
    bpy.context.view_layer.update()
    scene.render.filepath = str(OUT / name)
    bpy.ops.render.render(write_still=True)
    print(f"[render] {name} action={action} frame={frame}")


# default studio framing
look_at((0.02, -3.85, 1.02), (0.0, 0.0, 0.95), 42.0)

shots = [
    ("blender_idle_front.png", "Idle", 0),
    ("blender_idle_breath.png", "Idle", 60),
    ("blender_wave_raise.png", "Wave", 56),
    ("blender_wave_a.png", "Wave", 88),
    ("blender_wave_b.png", "Wave", 124),
    ("blender_wave_return.png", "Wave", 218),
]
only = set(args.only.split(",")) if args.only else None
for name, action, frame in shots:
    if only and name not in only:
        continue
    render(name, action, frame)

# extra review angles
extra = [
    ("blender_closeup.png", "Idle", 0, (0.0, -2.3, 1.33), (0.0, 0.0, 1.34), 46.0),
    ("blender_closeup_wave.png", "Wave", 88, (0.0, -2.5, 1.33), (0.10, 0.0, 1.34), 44.0),
    ("blender_idle_threequarter.png", "Idle", 0, (1.15, -3.55, 1.10), (0.0, 0.0, 0.98), 42.0),
    ("blender_idle_side.png", "Idle", 0, (3.85, 0.0, 1.02), (0.0, 0.0, 0.95), 42.0),
    ("blender_idle_back.png", "Idle", 0, (-0.05, 3.85, 1.02), (0.0, 0.0, 0.95), 42.0),
]
for name, action, frame, loc, target, lens in extra:
    if only and name not in only:
        continue
    look_at(loc, target, lens)
    render(name, action, frame)

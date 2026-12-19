"""Headless, read-only pilot of one private clip on the evaluated Nude rig."""
from hashlib import sha256
from pathlib import Path
import sys

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from avatar_outfits import VARIANT, select_outfit
from avatar_private_clips import PACKAGE, parse, resources
from avatar_private_pose import PrivatePose
from avatar_rig import AVATARS, SimsRig, b, rest_pair

PILOT = (0, 0x2127D029, 0x17769C08)


def audit():
    key = "jannik_schumann"
    master = AVATARS[key][1]
    original = sha256(master.read_bytes()).digest()
    bpy.ops.wm.open_mainfile(filepath=str(master), load_ui=False, use_scripts=False)
    body, rig = rest_pair(bpy.context.scene)
    solver = PrivatePose(key, rig)
    clip = parse("pilot", resources(PACKAGE)[PILOT], tuple(rig.data.bones.keys()))
    assert not solver.apply(clip, 0)
    select_outfit(rig, "nude")
    bpy.context.view_layer.update()
    nude = next(obj for obj in rig.children if obj.get(VARIANT) == "nude")
    assert not nude.hide_viewport and body.hide_viewport
    names = tuple(b(name) for name in ("Head", "L_Hand", "R_Hand", "L_Foot", "R_Foot"))
    previous = first = None
    previous_mesh = None
    error = turn_error = step = excursion = mesh_motion = 0.
    for frame in range(clip.ticks):
        t = frame * clip.tick
        _, expected = solver._sample(clip, t)
        assert solver.apply(clip, t)
        graph = bpy.context.evaluated_depsgraph_get()
        got = rig.evaluated_get(graph)
        coords = [got.pose.bones[name].matrix.translation.copy() for name in names]
        error = max(error, max((got.pose.bones[n].matrix.translation-m.translation).length
                               for n,m in expected.items()))
        # Compare unit quaternion dot products (q and -q denote the same orientation).
        turn_error = max(turn_error, max(abs(1 - abs(m.to_quaternion().dot(
            got.pose.bones[n].matrix.to_quaternion()))) for n, m in expected.items()))
        assert all(-.7 < co.z < 2.4 for co in coords)
        if previous is not None:
            step = max(step, *((x-y).length for x, y in zip(coords, previous)))
        else:
            first = coords
        excursion = max(excursion, *((x-y).length for x,y in zip(coords, first)))
        previous = coords
        skin = nude.evaluated_get(graph).data.vertices
        mesh_points = [skin[i].co.copy() for i in range(0, len(skin), 97)]
        if previous_mesh is not None:
            mesh_motion = max(mesh_motion, *((x-y).length for x,y in zip(mesh_points, previous_mesh)))
        previous_mesh = mesh_points
    assert error < .00005 and turn_error < .00001 and step < .2 and excursion > .02 and mesh_motion > .0005, (
        error, turn_error, step, excursion, mesh_motion)
    select_outfit(rig, "basis")
    assert not solver.apply(clip, 1)
    solver.clear()
    SimsRig(body, rig).pose_clip("stand", 0)
    bpy.context.view_layer.update()
    assert nude.hide_viewport and not body.hide_viewport
    assert sha256(master.read_bytes()).digest() == original
    print("PRIVATE_PILOT_OK", clip.ticks, "frames", len(clip.channels), "bones",
          "pose_error_mm", round(error*1000, 4), "max_joint_step_mm", round(step*1000, 2),
          "max_joint_excursion_mm", round(excursion*1000, 2), "mesh_step_mm", round(mesh_motion*1000, 2))


if __name__ == "__main__":
    audit()

"""Headless evaluated-geometry audit for the Jannik recipes on all seven masters."""

from hashlib import sha256
import json
from pathlib import Path
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from avatar_cylinder import CYLINDER
from avatar_rig import AVATARS, SimsRig, b, rest_pair
from avatar_textured_preview import camera_setup, sample_case


CASES = {"crossleg": 3.9, "arms": 7.45, "dance": 11.3}


def points(body):
    evaluated = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
    verts = evaluated.data.vertices
    snapshot = np.empty((len(verts), 3), dtype=np.float32)
    verts.foreach_get("co", snapshot.ravel())
    return snapshot


def foot_indices(body):
    groups = {g.index for g in body.vertex_groups
              if g.name.startswith(("b__L_Foot", "b__R_Foot", "b__L_Toe", "b__R_Toe"))}
    return np.array([v.index for v in body.data.vertices if
                     sum(g.weight for g in v.groups if g.group in groups) >= .9])


def screen(positions, cam):
    view = np.array(cam.matrix_world.inverted())
    xy = positions @ view[:2, :3].T + view[:2, 3]
    return np.column_stack((CYLINDER.width*.5 + xy[:, 0]*CYLINDER.height / cam.data.ortho_scale,
                            CYLINDER.height*.5 - xy[:, 1]*CYLINDER.height / cam.data.ortho_scale))


def audit(fps=15):
    report = {}
    hashes = {k: sha256(path.read_bytes()).digest() for k, (_, path) in AVATARS.items()}
    for key, (label, path) in AVATARS.items():
        bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
        scene = bpy.context.scene
        mover = SimsRig(*rest_pair(scene))
        assert len(mover.bones) in (165, 185)
        cam_data = bpy.data.cameras.new("Prüfkamera")
        cam = bpy.data.objects.new("Prüfkamera", cam_data)
        scene.collection.objects.link(cam)
        indices = foot_indices(mover.body)
        assert len(indices) > 0
        rest = points(mover.body)
        edges = np.empty((len(mover.body.data.edges), 2), dtype=np.int32)
        mover.body.data.edges.foreach_get("vertices", edges.ravel())
        lengths = np.linalg.norm(rest[edges[:, 0]] - rest[edges[:, 1]], axis=1)
        keep = lengths > .003
        edges, lengths = edges[keep], lengths[keep]
        result = {}
        for case, duration in CASES.items():
            frame_count = round(duration*fps)
            body_z, feet_z = np.inf, np.inf
            border_frames = clipping_frames = 0
            strain_q99 = frame_speed_q99 = 0
            positions_last = None
            mover.deformation_preview(preserve_volume=case != "crossleg")
            for f in range(frame_count):
                posture, angle = sample_case(mover, case, f/fps, 110)
                camera_setup(cam, posture, angle)
                bpy.context.view_layer.update()
                positions = points(mover.body)
                assert positions.shape == rest.shape and np.isfinite(positions).all()
                body_z = min(body_z, float(positions[:, 2].min()) - mover.floor)
                feet_z = min(feet_z, float(positions[indices, 2].min()) - mover.floor)
                xy = screen(positions, cam)
                lo, hi = xy.min(0), xy.max(0)
                border_frames += not (CYLINDER.inside(lo) and CYLINDER.inside(hi))
                clipping_frames += not (lo[0] >= 0 and lo[1] >= 0 and
                                        hi[0] <= CYLINDER.width and hi[1] <= CYLINDER.height)
                if f % 6 == 0:
                    deformed_lengths = np.linalg.norm(positions[edges[:, 0]] - positions[edges[:, 1]], axis=1)
                    strain_q99 = max(strain_q99, float(np.quantile(deformed_lengths / lengths, .99)))
                if positions_last is not None:
                    change = np.linalg.norm(positions - positions_last, axis=1)
                    frame_speed_q99 = max(frame_speed_q99, float(np.quantile(change, .99))*fps)
                positions_last = positions
                if f % 23 == 0:
                    for side in "LR":
                        for a, end in (("UpperArm", "Forearm"), ("Forearm", "Hand"),
                                       ("Thigh", "Calf"), ("Calf", "Foot")):
                            a, end = b(side + "_" + a), b(side + "_" + end)
                            actual = (mover.bones[a].head - mover.bones[end].head).length
                            expected = (mover.rest[a].translation - mover.rest[end].translation).length
                            assert abs(actual-expected) < .0001, (key, case)
            result[case] = dict(frames=frame_count, safe_margin_frames=border_frames,
                                clipping_frames=clipping_frames, min_ground_mm=round(body_z*1000, 1),
                                min_feet_mm=round(feet_z*1000, 1),
                                max_frame_edge_ratio_p99=round(strain_q99, 3),
                                max_frame_vertex_speed_p99_m_s=round(frame_speed_q99, 3))
        assert sha256(path.read_bytes()).digest() == hashes[key], label
        report[key] = result
        print(label, json.dumps(result, sort_keys=True), flush=True)
    print("Alle sieben Masterdateien byteidentisch.")
    return report


if __name__ == "__main__":
    audit()

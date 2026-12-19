"""Sample Jannik's evaluated contact surfaces, not just joint positions."""

import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from avatar_jannik_pose import JannikRig
from avatar_rig import AVATARS, b, rest_pair


def frontal_crossing(rig):
    a, b, c, d = (np.array(rig._solved(joint).translation)
                  for side in "LR" for joint in rig.legs[side][1:])
    u, v = b-a, d-c
    front = [0, 2]
    system = np.column_stack((u[front], -v[front]))
    if abs(np.linalg.det(system)) < 1e-8:
        raise ValueError("Die frontalen Unterschenkelachsen verlaufen parallel.")
    l, r = np.linalg.solve(system, (c-a)[front])
    near, far = a + l*u, c + r*v
    return l, r, near[0], far[1] - near[1]


def audit_axilla(rig):
    """Measure root centres against evaluated skin through the arm lift."""
    from avatar_jannik_hair import attach_hair

    groom = attach_hair(rig, still_finish=True)
    side_counts = tuple(groom.obj[f"fibres_axilla_{side}"] for side in ("left", "right"))
    if getattr(rig, "axilla_finish", False) and side_counts[0] != side_counts[1]:
        raise ValueError(f"Achseldichte ist nicht ausgeglichen: {side_counts}.")
    roots = groom.smooth_roots
    corners = groom.corners[roots]
    root_uv = groom.roots[roots]
    _, starts = np.unique(groom.strand_ids, return_index=True)
    first_rings = starts[roots, None] + np.arange(3)
    positions = np.empty(3*len(groom.obj.data.vertices), dtype=np.float32)
    source, max_error, max_travel = None, 0., 0.
    for t in (0., 1.5, 2.2, 3.9, 5.4, 6.4, 7.4):
        rig.recline_pose(t, 110.)
        rig.update_shoulder_fairing(rig._solved)
        bpy.context.view_layer.update()
        groom.sync(bpy.context.evaluated_depsgraph_get())
        groom.obj.data.vertices.foreach_get("co", positions)
        centres = positions.reshape(-1, 3)[first_rings].mean(axis=1)
        p0, p1, p2 = groom.skin_coords[corners].transpose(1, 0, 2)
        anchor = p0 + (p1-p0)*root_uv[:, :1] + (p2-p0)*root_uv[:, 1:]
        max_error = max(max_error, np.linalg.norm(centres-anchor, axis=1).max())
        if source is None:
            source = centres
        max_travel = max(max_travel, np.linalg.norm(centres-source, axis=1).max())
    print("axilla_root_count", len(roots), "side_counts", side_counts,
          "max_root_gap_mm", round(float(max_error*1000), 5),
          "max_root_travel_mm", round(float(max_travel*1000), 2), flush=True)
    if max_error > 1e-5 or max_travel < .010:
        raise ValueError("Achselhaarwurzeln folgen der verformten Haut nicht.")


def audit(mocap_paths=(), *, still_finish=False, exercises=None):
    bpy.ops.wm.open_mainfile(filepath=str(AVATARS["jannik_schumann"][1]), load_ui=False,
                            use_scripts=False)
    rig = JannikRig(*rest_pair(bpy.context.scene))
    rig.still_finish = still_finish
    rig.axilla_finish = still_finish
    rig.armature.data.pose_position = "POSE"
    corrective = rig.soften_skin()
    rig.deformation_preview()
    mesh = rig.body.data
    mesh.calc_loop_triangles()
    coords = np.empty(3*len(mesh.vertices), dtype=np.float32)
    mesh.vertices.foreach_get("co", coords)
    x, y, z = coords.reshape(-1, 3).T
    masks = {
        "seat": (.755 < z) & (z < 1.10) & (y > .05) & (abs(x) < .17),
        "head": (z > 1.635) & (abs(x) < .14),
    }
    for side, sign in (("l", 1), ("r", -1)):
        masks["leg_"+side] = (z < .93) & ((sign*x > .045) | ((z < .77) & (sign*x > 0)))
        masks["foot_"+side] = (z < .120) & (sign*x > 0)
        masks["hand_"+side] = sign*x > .584
        masks["forearm_"+side] = (.401 < sign*x) & (sign*x < .580)
    regions = {}
    for name, mask in masks.items():
        ids = np.flatnonzero(mask)
        lut = {int(v): i for i, v in enumerate(ids)}
        triangles = [tuple(lut[v] for v in tri.vertices) for tri in mesh.loop_triangles
                     if all(mask[v] for v in tri.vertices)] if name not in ("seat", "foot_l", "foot_r") else None
        regions[name] = ids, triangles

    for pose, frames, seat_height, pairs in (
        ("floor", 117, rig.floor + rig.cushion_height,
         (("leg_l", "leg_r"), ("hand_l", "leg_l"), ("hand_r", "leg_r"))),
        ("recline", 223, rig.floor + .347, (("head", "hand_l"), ("head", "hand_r"),
                                            ("hand_l", "hand_r"), ("hand_l", "forearm_r"),
                                            ("hand_r", "forearm_l"), ("hand_l", "leg_l"),
                                            ("hand_r", "leg_r"))),
    ):
        corrective.value = float(pose == "floor")
        n_hits = dict.fromkeys(pairs, 0)
        clearance = {label: [float("inf"), -float("inf")] for label in ("seat", "foot_l", "foot_r")}
        for i in range(frames):
            getattr(rig, pose+"_pose")(i/30, 110.)
            rig.update_shoulder_fairing(rig._solved)
            if pose == "floor" and i == 0:
                l, r, x, depth = frontal_crossing(rig)
                print("frontal_shin_crossing", round(l, 3), round(r, 3),
                      "x_offset_mm", round(x*1000, 1),
                      "front_back_axis_spacing_mm", round(depth*1000, 1), flush=True)
                if still_finish:
                    toe = np.array(rig._solved(b("L_Toe")).translation)
                    start, end = [np.array(rig._solved(joint).translation) for joint in rig.legs["R"][1:]]
                    axis = end-start
                    t = np.dot((toe-start)[:2], axis[:2])/np.dot(axis[:2], axis[:2])
                    error = toe-start-np.clip(t, 0., 1.)*axis
                    print("left_forefoot_under_right_shin", "shin_fraction", round(float(t), 3),
                          "horizontal_axis_offset_mm", round(float(1000*np.linalg.norm(error[:2])), 1),
                          "vertical_axis_offset_mm", round(float(error[2]*1000), 1), flush=True)
            bpy.context.view_layer.update()
            evaluated = rig.body.evaluated_get(bpy.context.evaluated_depsgraph_get())
            evaluated.data.vertices.foreach_get("co", coords)
            points = coords.reshape(-1, 3)
            for label, heights in clearance.items():
                support = seat_height if label == "seat" else rig.floor
                gap = (points[regions[label][0], 2].min()-support)*1000
                heights[0], heights[1] = min(heights[0], gap), max(heights[1], gap)
            trees = {name: BVHTree.FromPolygons(points[regions[name][0]].tolist(), regions[name][1],
                                              all_triangles=True)
                     for name in set().union(*pairs)}
            for pair in pairs:
                n_hits[pair] += bool(trees[pair[0]].overlap(trees[pair[1]]))
        print(pose, frames, "frames;", "support_gap_mm",
              {k: [round(float(h), 2) for h in hs] for k, hs in clearance.items()},
              "intersecting_frames", {"/".join(k): v for k, v in n_hits.items()}, flush=True)
    if still_finish:
        audit_axilla(rig)
    if mocap_paths or exercises is not None:
        feet = np.flatnonzero(masks["foot_l"] | masks["foot_r"])
        segments = [(a, c, (rig.rest[a].translation-rig.rest[c].translation).length)
                    for chain in (*rig.arms.values(), *rig.legs.values())
                    for a, c in zip(chain, chain[1:])]
    if mocap_paths:
        from avatar_jannik_mocap import CMUMotion

        corrective.value = 0.
        for path in mocap_paths:
            motion = CMUMotion(path, rig, start=.01)
            samples = round(motion.duration*30)
            lowest, max_step, max_length_error, previous = [], 0., 0., None
            for i in range(samples):
                motion.apply(i/30)
                max_length_error = max(max_length_error, *(
                    abs((rig._solved(a).translation-rig._solved(c).translation).length-length)
                    for a, c, length in segments))
                rig.update_shoulder_fairing(rig._solved)
                bpy.context.view_layer.update()
                rig.body.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.vertices.foreach_get("co", coords)
                lowest.append((coords.reshape(-1, 3)[feet, 2].min()-rig.floor)*1000)
                joints = [rig._solved(b(side + "_" + joint)).translation.copy()
                          for side in "LR" for joint in ("Foot", "Hand")]
                if previous is not None:
                    max_step = max(max_step, *((a-prev).length for a, prev in zip(joints, previous)))
                previous = joints
            print(Path(path).name, samples, "frames;",
                  "lowest_sole_mm_min_median_max", np.round(np.percentile(lowest, [0, 50, 100]), 1).tolist(),
                  "max_wrist_or_ankle_displacement_mm", round(max_step*1000, 1),
                  "max_limb_length_error_mm", round(max_length_error*1000, 5), flush=True)
            if max_length_error > .00005:
                raise ValueError(f"{path}: Mocap hat Janniks Gliedmaßenlängen verändert.")
    if exercises is not None:
        from avatar_jannik_mocap import EXERCISE_MOCAP, MocapSequence

        corrective.value = 0.
        clips = [(Path(exercises)/f"{name}.bvh", start, end)
                 for _, name, start, end in EXERCISE_MOCAP]
        sequence = MocapSequence(clips, rig, crossfade=1.2)
        samples = round(sequence.duration*30)
        lowest, max_length_error, max_step, previous = [], 0., 0., None
        for i in range(samples):
            sequence.apply(i/30)
            max_length_error = max(max_length_error, *(
                abs((rig._solved(a).translation-rig._solved(c).translation).length-length)
                for a, c, length in segments))
            rig.update_shoulder_fairing(rig._solved)
            bpy.context.view_layer.update()
            rig.body.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.vertices.foreach_get("co", coords)
            lowest.append((coords.reshape(-1, 3)[feet, 2].min()-rig.floor)*1000)
            joints = [rig._solved(b(side + "_" + joint)).translation.copy()
                      for side in "LR" for joint in ("Foot", "Hand")]
            if previous is not None:
                max_step = max(max_step, *((a-prev).length for a, prev in zip(joints, previous)))
            previous = joints
        print("exercise_sequence", samples, "frames;",
              "clips", [f"{label}:{name}@{start:.2f}-{end:.2f}" for label, name, start, end in EXERCISE_MOCAP],
              "crossfade_s", sequence.crossfade,
              "lowest_sole_mm_min_median_max", np.round(np.percentile(lowest, [0, 50, 100]), 1).tolist(),
              "max_wrist_or_ankle_step_mm", round(max_step*1000, 1),
              "max_limb_length_error_mm", round(max_length_error*1000, 5), flush=True)
        if max_length_error > .00005:
            raise ValueError("Übungssequenz hat Janniks Gliedmaßenlängen verändert.")


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ()
    exercise_dir = None
    if "--exercises" in args:
        index = args.index("--exercises")
        if index + 1 >= len(args):
            raise SystemExit("--exercises erwartet ein BVH-Verzeichnis.")
        exercise_dir = args[index + 1]
        del args[index:index + 2]
    audit([arg for arg in args if arg != "--still-finish"],
          still_finish="--still-finish" in args, exercises=exercise_dir)

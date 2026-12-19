"""Probe the bare evaluated axilla mesh at several points of the arm lift."""

import argparse
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from avatar_jannik_pose import JannikRig
from avatar_rig import AVATARS, rest_pair


def _topology(mesh):
    coord = np.array([v.co[:] for v in mesh.vertices])
    x, y, z = coord.T
    pocket = ((.115 < abs(x)) & (abs(x) < .275) & (-.067 < y) & (y < .124)
              & (1.355 < z) & (z < 1.518))
    region = np.where(pocket, np.where(x < 0, "R", "L"), "")
    mesh.calc_loop_triangles()
    triangles = np.array([tri.vertices[:] for tri in mesh.loop_triangles], dtype=np.intp)
    _, welded = np.unique(coord.round(5), axis=0, return_inverse=True)
    weld_groups = defaultdict(list)
    for i, representative in enumerate(welded):
        weld_groups[representative].append(i)
    by_edge = defaultdict(list)
    for i, (a, b, c) in enumerate(triangles):
        if not any(pocket[[a, b, c]]):
            continue
        for u, v in ((a, b), (b, c), (c, a)):
            if pocket[u] and pocket[v] and welded[u] != welded[v]:
                by_edge[tuple(sorted((welded[u], welded[v])))].append((i, region[u]))
    edges = {s: np.array([(a, b) for pairs in by_edge.values() if len(pairs) == 2
                          for (a, side), (b, _) in [pairs] if side == s]).reshape(-1, 2)
             for s in ("L", "R")}
    seams = {s: np.array([(ids[0], i) for ids in weld_groups.values()
                          if region[ids[0]] == s for i in ids[1:]], dtype=np.intp).reshape(-1, 2)
             for s in ("L", "R")}
    pockets = {s: triangles[np.sum(region[triangles] == s, axis=1) >= 2] for s in ("L", "R")}
    loop_weld = welded[np.array([loop.vertex_index for loop in mesh.loops])]
    split_loops = {s: [np.flatnonzero(loop_weld == welded[ids[0]]) for ids in weld_groups.values()
                       if len(ids) > 1 and region[ids[0]] == s] for s in ("L", "R")}
    return triangles, edges, seams, pockets, welded, split_loops


def _intersections(positions, triangles, welded):
    tree = BVHTree.FromPolygons(positions.tolist(), triangles.tolist(), all_triangles=True)
    if tree is None:
        return 0
    # Adjacent surfaces share a point by construction, including UV duplicates.
    corners = [set(welded[tri]) for tri in triangles]
    return sum(i < j and corners[i].isdisjoint(corners[j]) for i, j in tree.overlap(tree))


def _rig_from_master(master, *, legacy):
    bpy.ops.wm.open_mainfile(filepath=str(master), load_ui=False, use_scripts=False)
    rig = JannikRig(*rest_pair(bpy.context.scene))
    rig.still_finish = not legacy
    rig.axilla_finish = not legacy
    rig.armature.data.pose_position = "POSE"
    rig.soften_skin()
    rig.deformation_preview()
    return rig


def _evaluate(rig, t, positions, rest_loops=None):
    rig.recline_pose(t, 110.)
    rig.update_shoulder_fairing(rig._solved)
    bpy.context.view_layer.update()
    skin = rig.body.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    if len(skin.vertices) != len(positions):
        raise AssertionError("Die Korrektur darf keine Vertex-IDs ändern.")
    if rest_loops is not None:
        evaluated_loops = np.empty(len(skin.loops), dtype=np.int32)
        skin.loops.foreach_get("vertex_index", evaluated_loops)
        if not np.array_equal(evaluated_loops, rest_loops):
            raise AssertionError("Die Korrektur darf keine Flächenecken umsortieren.")
    skin.vertices.foreach_get("co", positions.ravel())
    if not np.isfinite(positions).all():
        raise AssertionError("Nicht-endliche verformte Vertex-Position.")
    return skin


def _bone_matrices(rig):
    return np.array([bone.matrix for bone in rig.armature.pose.bones], dtype=np.float64)


def audit(*, legacy=False, compare=False, dense=False):
    master = AVATARS["jannik_schumann"][1]
    digest = sha256(master.read_bytes()).digest()
    times = tuple(i/30 for i in range(223))+(0.,) if dense else (0., 1.6, 2.2, 3.9, 5.6, 6.4, 7.4, 0.)
    references = []
    if compare:
        old = _rig_from_master(master, legacy=True)
        for t in times:
            data = np.empty((len(old.body.data.vertices), 3), dtype=np.float32)
            _evaluate(old, t, data)
            references.append((data, _bone_matrices(old)))
    rig = _rig_from_master(master, legacy=legacy)
    mesh = rig.body.data
    triangles, edges, seams, pockets, welded, split_loops = _topology(mesh)
    positions = np.empty((len(mesh.vertices), 3), dtype=np.float32)
    rest_loops = np.empty(len(mesh.loops), dtype=np.int32)
    mesh.loops.foreach_get("vertex_index", rest_loops)
    x, _, z = np.array([v.co[:] for v in mesh.vertices]).T
    outside = (abs(x) < .080) | (abs(x) >= .332) | (z < 1.28) | (z > 1.60)
    initial = None
    for k, t in enumerate(times):
        skin = _evaluate(rig, t, positions, rest_loops)
        time_label = f"{t:5.3f}s" if dense else f"{t:3.1f}s"
        if compare:
            ref_positions, ref_bones = references[k]
            if not np.allclose(_bone_matrices(rig), ref_bones, rtol=0., atol=2e-6):
                raise AssertionError("Die Achselkorrektur darf keine Knochenpose ändern.")
            delta = np.linalg.norm(positions-ref_positions, axis=1)*1000
            outside_max = delta[outside].max()
            print(f"{time_label} delta_max_mm={delta.max():.4f} "
                  f"outside_shoulder_max_mm={outside_max:.4f}", flush=True)
            if outside_max > .05:
                raise AssertionError("Die Achselkorrektur verschiebt Punkte außerhalb der Schulterzone.")
        a, b, c = positions[triangles].transpose(1, 0, 2)
        normal = np.cross(b-a, c-a)
        length = np.linalg.norm(normal, axis=1)
        normal /= np.maximum(length[:, None], 1e-10)
        corner_normals = np.array([n.vector[:] for n in skin.corner_normals])
        corner_normals /= np.maximum(np.linalg.norm(corner_normals, axis=1, keepdims=True), 1e-10)
        for side in ("L", "R"):
            i, j = edges[side].T
            valid = (length[i] > 1e-9) & (length[j] > 1e-9)
            dots = np.sum(normal[i[valid]]*normal[j[valid]], axis=1)
            angle = np.degrees(np.arccos(np.clip(dots, -1., 1.)))
            u, v = seams[side].T
            gap = np.linalg.norm(positions[u]-positions[v], axis=1).max(initial=0.)*1000
            weld_normal_dips = [np.min(corner_normals[ids] @ corner_normals[ids].T)
                                for ids in split_loops[side] if len(ids)]
            weld_normal_delta = np.degrees(np.arccos(np.clip(min(weld_normal_dips, default=1.), -1., 1.)))
            print(f"{time_label} {side} seam_mm={gap:.4f} "
                  f"edge_angles_p95_max={np.percentile(angle, 95):.2f}/{angle.max():.2f} "
                  f"over_65_deg={np.count_nonzero(angle > 65)}/{len(angle)} "
                  f"split_normal_max_deg={weld_normal_delta:.2f} "
                  f"nonadjacent_intersections={_intersections(positions, pockets[side], welded)}",
                  flush=True)
        if initial is None:
            initial = positions.copy()
    if not np.allclose(initial, positions, rtol=0., atol=1e-6):
        raise AssertionError("Die Standbildkorrektur hängt von der Abspielrichtung ab.")
    if sha256(master.read_bytes()).digest() != digest:
        raise AssertionError("Die Masterdatei darf nicht geändert werden.")
    print("axilla_mesh_roundtrip_ok")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--legacy", action="store_true", help="Vorhandener Videopfad als interne Referenz")
    mode.add_argument("--compare", action="store_true", help="Abweichungen vom Videopfad messen")
    parser.add_argument("--dense", action="store_true", help="Alle 223 Vorschauframes prüfen")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    audit(legacy=args.legacy, compare=args.compare, dense=args.dense)

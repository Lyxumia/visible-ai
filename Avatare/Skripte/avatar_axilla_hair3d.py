"""Grow real skinned 3D axilla hair on all eight masters and keep it in the GLBs.

The painted axilla strokes are replaced: each outfit material receives the
arm-only painted atlas, and every outfit variant gets its own skinned hair
geometry sampled on the bare axillary skin. The locks are tapered 3D tubes
with natural flow, curl and volume, rooted on the skin triangles; every lock
vertex inherits the top-four skin weights of its root triangle so the GLB
skeleton deforms the hair with the body in the mobile WebGL client.

    .venv/bin/python Avatare/Skripte/avatar_body_hair.py \
        --out-dir /tmp/avatar_hair_textures --masks-dir /tmp/avatar_hair_masks \
        --original-sources
    Blender -b --factory-startup --disable-autoexec --python-exit-code 1 \
        --python Avatare/Skripte/avatar_axilla_hair3d.py -- --write \
        --textures-dir /tmp/avatar_hair_textures --masks-dir /tmp/avatar_hair_masks

For every avatar and every outfit the growth surface is derived from that
variant's own mesh geometry: arm-weighted and torso-weighted skin vertices
near the shoulder are separated, their closest opposing pair defines the
axillary crease floor. A soft oval bridges the hollow to the adjoining
torso skin. Interpolated normals exclude the inner upper arm. Omit
--textures-dir when rebuilding existing masters with finished atlases.

The script updates the existing registered master in place, adds no second
master or model file, and leaves the base body, bone hierarchy, outfit
weights and material slots unchanged. The hair object is a separate skinned
mesh per outfit hidden/shown by the existing `visible_outfit` driver.
"""

from __future__ import annotations

import argparse
import hashlib
import heapq
import math
import random
import sys
from collections import defaultdict
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix

sys.path.insert(0, str(Path(__file__).resolve().parent))
from avatar_outfits import SLOTS, available_outfits
from avatar_registry import AVATARS
from avatar_rig import rest_pair
from avatar_universal_finish import replace_diffuse
from avatar_jannik_shoulder import _welded_graph

# Individual natural hair profiles per avatar (sRGB base, density/locks per side,
# length/curl/radius/lift scales and outward flow). Colours follow each avatar's
# own scalp/body hair tone; the geometry is always fitted to that avatar's/outfit's
# detected axilla hollow below.
PROFILES = {
    "mark_phillips": {"rgb": (56, 40, 27), "locks": 620, "length": 1.00, "curl": 1.04, "radius": 1.00, "lift": 1.00, "out": 0.44},
    "colten_derozen": {"rgb": (42, 31, 23), "locks": 580, "length": 0.97, "curl": 1.02, "radius": 0.96, "lift": 0.98, "out": 0.44},
    "anton_drieger": {"rgb": (78, 56, 36), "locks": 540, "length": 1.02, "curl": 1.05, "radius": 1.02, "lift": 1.02, "out": 0.46},
    "jannik_schumann": {"rgb": (62, 43, 28), "locks": 600, "length": 1.00, "curl": 1.06, "radius": 1.00, "lift": 1.00, "out": 0.44},
    "ian_francis": {"rgb": (34, 26, 20), "locks": 620, "length": 0.98, "curl": 1.00, "radius": 1.00, "lift": 1.00, "out": 0.42},
    "johnny_schwarz": {"rgb": (102, 72, 43), "locks": 520, "length": 1.02, "curl": 1.08, "radius": 0.98, "lift": 1.03, "out": 0.46},
    "matthias_schweighoefer": {"rgb": (70, 49, 31), "locks": 520, "length": 0.98, "curl": 1.03, "radius": 0.96, "lift": 1.00, "out": 0.44},
    # v92: three new avatars, individual dark hair tones matched to their heads/body hair.
    "sun_jian_qi": {"rgb": (38, 29, 23), "locks": 620, "length": 1.04, "curl": 1.05, "radius": 1.02, "lift": 1.03, "out": 0.45},
    "lorenz_walter": {"rgb": (55, 40, 29), "locks": 590, "length": 0.99, "curl": 1.07, "radius": 1.00, "lift": 1.01, "out": 0.44},
    "mateo_mateo": {"rgb": (46, 33, 24), "locks": 610, "length": 1.02, "curl": 1.09, "radius": 1.02, "lift": 1.02, "out": 0.45},
}
OUTFITS = SLOTS
SLOT_INDEX = {slot: i for i, slot in enumerate(SLOTS)}
RINGS = 6
SIDES = 4
PALETTE_SHADES = (0.62, 0.98, 1.42)
PALETTE_WEIGHTS = (0.34, 0.44, 0.22)
EDGE_SCALE = (0.0, 0.62, 0.78, 0.90, 1.00)


def _smooth(lo, hi, x):
    a = np.clip((x - lo) / (hi - lo), 0.0, 1.0)
    return a * a * (3.0 - 2.0 * a)


def seed_for(avatar, outfit, salt=""):
    return int(hashlib.sha256(f"axilla3d-v3:{avatar}:{outfit}:{salt}".encode()).hexdigest()[:8], 16)


def linear_palette(avatar):
    rgb = PROFILES[avatar]["rgb"]

    def lin(c):
        v = c / 255.0
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4

    base = [lin(c) * 0.62 for c in rgb]
    out = []
    for shade in PALETTE_SHADES:
        out.append(tuple(min(0.45, c * shade) for c in base))
    return out


def make_hair_materials(avatar, label):
    prefix = f"{avatar} – Achselhaar 3D"
    existing = [m for m in bpy.data.materials if m.name.startswith(prefix)]
    for mat in existing:
        if mat.users == 0:
            bpy.data.materials.remove(mat)
    mats = []
    names = ("dunkel", "mittel", "hell")
    for name, colour in zip(names, linear_palette(avatar)):
        mat_name = f"{prefix} {name}"
        mat = bpy.data.materials.get(mat_name)
        if mat is None:
            mat = bpy.data.materials.new(mat_name)
        mat.use_nodes = True
        mat.diffuse_color = (*colour, 1.0)
        bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf is not None:
            bsdf.inputs["Base Color"].default_value = (*colour, 1.0)
            bsdf.inputs["Roughness"].default_value = 0.72
            bsdf.inputs["Metallic"].default_value = 0.0
            if "Specular IOR Level" in bsdf.inputs:
                bsdf.inputs["Specular IOR Level"].default_value = 0.28
        mats.append(mat)
    return mats


def mesh_arrays(obj):
    mesh = obj.data
    n = len(mesh.vertices)
    co = np.empty(n * 3, dtype=np.float32)
    normals = np.empty(n * 3, dtype=np.float32)
    mesh.vertices.foreach_get("co", co)
    mesh.vertices.foreach_get("normal", normals)
    co = co.reshape(n, 3).astype(np.float64)
    normals = normals.reshape(n, 3).astype(np.float64)
    mw = np.array(obj.matrix_world, dtype=np.float64)
    if not np.allclose(mw, np.eye(4), atol=1e-5):
        rot = mw[:3, :3]
        co = co @ rot.T + mw[:3, 3]
        normals = normals @ np.linalg.inv(rot).T
    norms = np.linalg.norm(normals, axis=1, keepdims=True)
    normals /= np.maximum(norms, 1e-9)
    mesh.calc_loop_triangles()
    nt = len(mesh.loop_triangles)
    tv = np.empty(nt * 3, dtype=np.int32)
    tl = np.empty(nt * 3, dtype=np.int32)
    mesh.loop_triangles.foreach_get("vertices", tv)
    mesh.loop_triangles.foreach_get("loops", tl)
    tv = tv.reshape(nt, 3)
    tl = tl.reshape(nt, 3)
    uv_raw = np.empty(len(mesh.loops) * 2, dtype=np.float32)
    mesh.uv_layers[0].data.foreach_get("uv", uv_raw)
    uv = uv_raw.reshape(-1, 2).astype(np.float64)
    uv_tri = uv[tl]
    return co, normals, tv, uv_tri


def vertex_weight_table(obj):
    names = [g.name for g in obj.vertex_groups]
    table = []
    for v in obj.data.vertices:
        items = [(names[g.group], float(g.weight)) for g in v.groups if g.weight > 1e-5]
        table.append(items)
    return table


def _axilla_geometry_field(obj, armature, sign):
    """Define this avatar's continuous anatomical growth oval inside the axilla.

    The oval is anchored on the mesh's own torso-wall width (torso skin node
    closest to the arm-weighted skin) and anchored on the mesh's own concave axillary-hollow
    floor (inward/downward-facing skin nodes below the shoulder joint).
    It is evaluated on arbitrary points of each skin triangle, so sparse or
    asymmetric meshes get a continuous soft oval.  Arm/shoulder bounds exclude
    the upper arm, shoulder cap and lateral chest wall.
    """
    co, normals, tv, uv_tri = mesh_arrays(obj)
    regions, sample, adjacency = _welded_graph(obj.data)
    sample = np.asarray(sample, dtype=np.float64)
    n_nodes = len(sample)
    names = [g.name for g in obj.vertex_groups]
    side = "L" if sign > 0 else "R"
    prefix = f"b__{side}_"
    arm_keys = ("UpperArm", "ShoulderTwist", "Forearm", "ForearmTwist", "Hand",
                "Thumb", "Index", "Mid", "Ring", "Pinky")
    torso_keys = ("Spine0", "Spine1", "Spine2", "Pelvis", "Clavicle", "Neck", "Head",
                  "Belly", "backBelly", "lowBack", "chest")
    node_weights = [defaultdict(float) for _ in range(n_nodes)]
    for u, ids in enumerate(regions):
        inv = 1.0 / len(ids)
        for vi in ids:
            for g in obj.data.vertices[vi].groups:
                node_weights[u][names[g.group]] += g.weight * inv
    arm_w = np.zeros(n_nodes)
    torso_w = np.zeros(n_nodes)
    spine_w = np.zeros(n_nodes)
    for u, weights in enumerate(node_weights):
        for bone_name, weight in weights.items():
            if bone_name.startswith(prefix) and any(k in bone_name for k in arm_keys):
                arm_w[u] += weight
            elif any(k in bone_name for k in torso_keys):
                torso_w[u] += weight
            if any(k in bone_name for k in ("Spine", "Belly", "chest", "Pelvis")):
                spine_w[u] += weight
    share = arm_w / np.maximum(arm_w + torso_w, 1e-9)
    upper_name = f"b__{side}_UpperArm__"
    fore_name = f"b__{side}_Forearm__"
    if upper_name not in armature.data.bones or fore_name not in armature.data.bones:
        return None, np.zeros(3), None, np.zeros(len(co), dtype=bool)
    S = np.array(armature.matrix_world @ armature.data.bones[upper_name].head_local, dtype=np.float64)
    x, y, z = sample[:, 0], sample[:, 1], sample[:, 2]
    dist_s = np.linalg.norm(sample - S, axis=1)
    broad = ((x * sign > 0.06) & (np.abs(x) < 0.30) & (y > -0.14) & (y < 0.15)
             & (z > 1.34) & (z < 1.58) & (dist_s < 0.18))
    arm_nodes = np.flatnonzero(broad & (share > 0.55) & (arm_w > 0.15))
    z_cap = S[2] - 0.032
    z_min = S[2] - 0.110
    wall_mask = (broad & (share < 0.45) & (torso_w > 0.13)
                 & (z <= z_cap) & (z >= z_min)
                 & (x * sign > 0.10) & (np.abs(x) < 0.24)
                 & (y >= S[1] - 0.085) & (y <= S[1] + 0.040))
    wall_idx = np.flatnonzero(wall_mask)
    if not len(arm_nodes) or not len(wall_idx):
        return None, np.zeros(3), None, np.zeros(len(co), dtype=bool)
    arm_pts = sample[arm_nodes]
    d_arm = np.full(n_nodes, np.inf)
    for i0 in range(0, len(wall_idx), 256):
        ids = wall_idx[i0:i0 + 256]
        q = sample[ids]
        dd = ((q[:, None, :] - arm_pts[None, :, :]) ** 2).sum(axis=2).min(axis=1)
        d_arm[ids] = np.sqrt(dd)
    anchor_i = int(wall_idx[int(np.argmin(d_arm[wall_idx]))])
    x_anchor = float(sample[anchor_i, 0])
    node_normals = np.zeros((n_nodes, 3), dtype=np.float64)
    for u, ids in enumerate(regions):
        node_normals[u] = normals[ids].mean(axis=0)
    x_limit = x_anchor * sign + 0.034
    # First isolate the clavicle interface. The adjacent wall is added
    # only after the individual fold height is known.
    safe_node = (broad & (share < 0.70) & (torso_w > 0.05) & (spine_w < 0.28)
                 & (z <= z_cap + 0.020) & (z >= z_min - 0.020)
                 & (x * sign > 0.085) & (x * sign <= x_limit)
                 & (y >= S[1] - 0.075) & (y <= S[1] + 0.050))
    # Locate the true axillary-hollow floor directly from the mesh: the
    # downward/inward-facing concave skin cup near the torso-arm weight
    # transition (torso-side shoulder/clavicle weights, low UpperArm share).
    # These nodes lie behind the front upper-arm surface in the fold and
    # rotate with the shoulder/clavicle rather than protruding on the arm.
    cavity_nodes = (safe_node
                    & (share > 0.28) & (share < 0.68)
                    & (node_normals[:, 2] < -0.45)
                    & (sample[:, 1] >= S[1] - 0.030)
                    & (sample[:, 2] >= S[2] - 0.115)
                    & (sample[:, 2] <= S[2] - 0.060)
                    & (sample[:, 0] * sign >= 0.120)
                    & (sample[:, 0] * sign <= sign * S[0] + 0.055))
    if np.any(cavity_nodes):
        target = sample[cavity_nodes].mean(axis=0).astype(np.float64)
    else:
        target = np.array([x_anchor + sign * 0.008, S[1] + 0.003, S[2] - 0.082], dtype=np.float64)
    # The downward normal selects the arm side. Bridge to the adjoining
    # torso wall, following the fold towards the anterior skin seam.
    target[0] = x_anchor - sign * 0.004
    target[1] = 0.50 * (target[1] + S[1]) - 0.011
    target[2] = 0.50 * (target[2] + sample[anchor_i, 2]) + 0.007
    radii = np.array([0.021, 0.041, 0.024], dtype=np.float64)

    def field_at(p):
        """Soft oval: 1 in the hollow core, falling smoothly to 0 at rr=1."""
        p = np.asarray(p, dtype=np.float64)
        dx = (p[..., 0] - target[0]) * sign
        dy = p[..., 1] - target[1]
        dz = p[..., 2] - target[2]
        rr = np.sqrt((dx / radii[0]) ** 2 + (dy / radii[1]) ** 2 + (dz / radii[2]) ** 2)
        return np.where(rr < 1.00, 1.0 - _smooth(0.06, 1.00, rr), 0.0)

    fold_wall = (broad & (node_normals[:, 0] * sign > 0.45)
                 & (spine_w < 0.72) & (share > 0.12) & (share < 0.45)
                 & (np.abs(x - x_anchor) < 0.026) & (np.abs(z - target[2]) < 0.027))
    safe_node |= fold_wall
    safe_v = np.zeros(len(co), dtype=bool)
    for u, ids in enumerate(regions):
        safe_v[ids] = bool(safe_node[u])
    w_node = np.where(safe_node, field_at(sample), 0.0)
    core_w = w_node[w_node > 0.04]
    core_nodes = sample[w_node > 0.04]
    wsum = float(core_w.sum())
    center = ((core_nodes * core_w[:, None]).sum(axis=0) / wsum
              if wsum > 1e-8 and len(core_nodes) else target)
    stats = {"gmin_mm": round(float(d_arm[anchor_i]) * 1000, 1),
             "core": int(np.count_nonzero(w_node > 0.05)),
             "anchor": np.round(sample[anchor_i], 3).tolist(),
             "center": np.round(center, 3).tolist(), "target": np.round(target, 3).tolist(),
             "z_cap": round(float(z_cap), 3), "sum_w": round(wsum, 3),
             "support": int(np.count_nonzero(w_node > 0.05)),
             "bbox": (np.round(core_nodes, 3).min(0).tolist()
                      + np.round(core_nodes, 3).max(0).tolist()) if len(core_nodes) else []}
    return field_at, center, stats, safe_v


def _erode3(mask):
    out = mask.copy()
    out[1:, :] &= mask[:-1, :]
    out[:-1, :] &= mask[1:, :]
    out[:, 1:] &= mask[:, :-1]
    out[:, :-1] &= mask[:, 1:]
    out[1:, 1:] &= mask[:-1, :-1]
    out[:-1, :-1] &= mask[1:, 1:]
    out[1:, :-1] &= mask[:-1, 1:]
    out[:-1, 1:] &= mask[1:, :-1]
    return out


def collect_roots(obj, armature, mask, target_per_side, seed):
    """Sample balanced bare torso-skin roots from the detected hollow of each side."""
    co, normals, tv, uv_tri = mesh_arrays(obj)
    mask = np.asarray(mask)
    if mask.ndim == 3:
        mask = mask[..., 0]
    mask = mask.astype(bool)
    H, W = mask.shape
    m1 = _erode3(mask)
    m2 = _erode3(m1)
    m3 = _erode3(m2)
    m4 = _erode3(m3)
    layer_map = (m1.astype(np.uint8) + m2.astype(np.uint8) + m3.astype(np.uint8) + m4.astype(np.uint8))
    vert_w = vertex_weight_table(obj)

    def layer_at(uvp):
        rows = (np.floor(((1.0 - uvp[..., 1]) % 1.0) * H).astype(np.int64)) % H
        cols = (np.floor((uvp[..., 0] % 1.0) * W).astype(np.int64)) % W
        return layer_map[rows, cols]

    tri_all = co[tv]
    tri_centers = tri_all.mean(axis=1, keepdims=True)
    edge_mids = (tri_all[:, [0, 1, 2]] * 0.5 + tri_all[:, [1, 2, 0]] * 0.5)
    sample_pts = np.concatenate([tri_all, tri_centers, edge_mids], axis=1)

    outputs = []
    side_stats = {}
    total_attempts = 0
    for sign, label in ((1.0, "L"), (-1.0, "R")):
        field_at, center, geo, safe_v = _axilla_geometry_field(obj, armature, sign)
        if field_at is None or geo is None:
            outputs.append([])
            side_stats[label] = {"roots": 0}
            continue
        # Evaluate the continuous oval on each triangle's corners, centroid
        # and edge midpoints.  Large sparse triangles get their whole hollow
        # area sampled instead of one weighted vertex.
        w_tri_pts = field_at(sample_pts)
        wmax_tri = np.power(np.clip(w_tri_pts.max(axis=1), 0.0, 1.0), 1.25)
        torso_tri = safe_v[tv].any(axis=1)
        cand = np.flatnonzero((wmax_tri > 0.02) & torso_tri)
        if not len(cand):
            outputs.append([])
            side_stats[label] = {**geo, "roots": 0, "attempts": 0}
            continue
        tri = co[tv[cand]]
        uv_cand = uv_tri[cand]
        wmax = wmax_tri[cand]
        e1 = tri[:, 1] - tri[:, 0]
        e2 = tri[:, 2] - tri[:, 0]
        areas = 0.5 * np.linalg.norm(np.cross(e1, e2), axis=1)
        weight = areas * wmax
        total_w = float(weight.sum())
        if total_w <= 1e-12:
            outputs.append([])
            side_stats[label] = {**geo, "roots": 0, "attempts": 0}
            continue
        cdf = np.cumsum(weight)
        cdf /= cdf[-1]
        rng = random.Random(seed_for(seed[0], seed[1], ("l" if sign > 0 else "r")))
        roots = []
        grid = defaultdict(list)
        spacing = 0.00058
        spacing2 = spacing * spacing
        attempts = 0
        max_attempts = max(240000, target_per_side * 600)
        while len(roots) < target_per_side and attempts < max_attempts:
            attempts += 1
            pick = int(np.searchsorted(cdf, rng.random()))
            r1, r2 = rng.random(), rng.random()
            if r1 + r2 > 1.0:
                r1, r2 = 1.0 - r1, 1.0 - r2
            b0, b1, b2 = 1.0 - r1 - r2, r1, r2
            i0, i1, i2 = tv[cand[pick]]
            p = b0 * co[i0] + b1 * co[i1] + b2 * co[i2]
            w_point = float(np.power(max(0.0, float(field_at(p))), 1.25))
            if w_point <= 0.025 or rng.random() * wmax[pick] > w_point:
                continue
            uv = b0 * uv_cand[pick, 0] + b1 * uv_cand[pick, 1] + b2 * uv_cand[pick, 2]
            row = int(((1.0 - uv[1]) % 1.0) * H) % H
            col = int((uv[0] % 1.0) * W) % W
            layer = int(layer_map[row, col])
            if layer < 1:
                continue
            cell_key = (int(math.floor(p[0] / spacing)),
                        int(math.floor(p[1] / spacing)),
                        int(math.floor(p[2] / spacing)))
            too_close = False
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for dz in (-1, 0, 1):
                        for q in grid.get((cell_key[0] + dx, cell_key[1] + dy, cell_key[2] + dz), ()):
                            dv = p - q
                            if dv @ dv < spacing2:
                                too_close = True
                                break
                        if too_close:
                            break
                    if too_close:
                        break
                if too_close:
                    break
            if too_close:
                continue
            n = b0 * normals[i0] + b1 * normals[i1] + b2 * normals[i2]
            n_norm = np.linalg.norm(n)
            if n_norm < 1e-8:
                continue
            n = n / n_norm
            # Keep roots on the outward-facing fold, not the inner upper arm.
            if n[0] * sign < 0.04:
                continue
            acc = defaultdict(float)
            for vi, bc in ((i0, b0), (i1, b1), (i2, b2)):
                for name, ww in vert_w[vi]:
                    acc[name] += bc * ww
            top = sorted(acc.items(), key=lambda kv: -kv[1])[:4]
            total = sum(v for _, v in top)
            if total <= 1e-8:
                continue
            top = [(name, v / total) for name, v in top]
            roots.append((p, n, uv, min(1.0, float(w_point) / 0.62), top, center, EDGE_SCALE[layer]))
            grid[cell_key].append(p)
        total_attempts += attempts
        outputs.append(roots)
        side_stats[label] = {**geo, "roots": len(roots), "attempts": attempts}
    left, right = outputs
    n = min(len(left), len(right))
    if n == 0:
        return [], [], total_attempts, side_stats
    return left[:n], right[:n], total_attempts, side_stats


def _lock_style(rng, layer, profile):
    # Shorter, finer and more numerous curls: a dense axillary patch rather
    # than long protruding tufts.  Lengths 5-23 mm, shaft radii 0.28-0.55 mm.
    if layer < 0.40:
        length = rng.triangular(0.0035, 0.0085, 0.0058)
        r0 = rng.uniform(0.00038, 0.00062)
        lift = rng.uniform(0.0011, 0.0025)
        turns = rng.uniform(0.60, 1.20)
        rad = rng.uniform(0.0008, 0.0016)
    elif layer < 0.84:
        length = rng.triangular(0.0060, 0.0130, 0.0092)
        r0 = rng.uniform(0.00042, 0.00070)
        lift = rng.uniform(0.0015, 0.0036)
        turns = rng.uniform(1.00, 1.85)
        rad = rng.uniform(0.0011, 0.0021)
    else:
        length = rng.triangular(0.0090, 0.0165, 0.0122)
        r0 = rng.uniform(0.00040, 0.00066)
        lift = rng.uniform(0.0020, 0.0044)
        turns = rng.uniform(1.25, 2.25)
        rad = rng.uniform(0.0012, 0.0023)
    return (length * profile["length"], r0 * profile["radius"], lift * profile["lift"],
            turns * 0.76 * profile["curl"], rad * profile["length"])


def build_locks(roots, rng_seed, profile):
    rng = random.Random(rng_seed)
    verts = []
    faces = []
    materials = []
    lock_meta = []  # (start_vertex, vertex_count, weights)
    t_profile = np.linspace(0.0, 1.0, RINGS)
    ease = t_profile * t_profile * (3.0 - 2.0 * t_profile)
    radius_profile = (1.0 - t_profile ** 2.4) ** 0.62
    hide = np.clip(1.0 - _smooth(0.0, 0.22, t_profile), 0.0, 1.0)
    embed_depth = 0.0013
    lift_profile = np.sin(np.pi * t_profile * 0.60) + 0.10 * t_profile
    for p, n, uv, weight, top, center, edge_scale in roots:
        sign = 1.0 if p[0] >= 0.0 else -1.0
        layer = rng.random()
        length, r0, lift, turns, rad = _lock_style(rng, layer, profile)
        wscale = max(0.0, min(1.0, float(weight)))
        length *= (0.36 + 0.76 * wscale) * edge_scale
        r0 *= 0.55 + 0.45 * wscale
        lift *= (0.55 + 0.55 * wscale) * edge_scale
        rad *= 0.58 + 0.42 * wscale
        if rng.random() < 0.28:
            turns = -turns
        phase = rng.uniform(0.0, 2.0 * math.pi)
        wave = rng.uniform(0.00035, 0.00125) * (0.70 + 0.30 * wscale)
        wave_cycles = rng.uniform(1.15, 2.15)
        wave_phase = rng.uniform(0.0, 2.0 * math.pi)
        # Project the flow onto the local skin tangent, with loose curls.
        radial = p - center
        radial = radial - n * float(np.dot(radial, n))
        rn = np.linalg.norm(radial)
        radial = radial / rn if rn > 1e-5 else np.zeros(3)
        d = np.array([sign * profile["out"], -0.18, -0.45]) + 0.32 * radial + np.array(
            [rng.gauss(0.0, 0.24), rng.gauss(0.0, 0.24), rng.gauss(0.0, 0.18)])
        tvec = d - n * float(np.dot(d, n))
        tn = np.linalg.norm(tvec)
        if tn < 0.06:
            tvec = np.cross(n, np.array([0.0, 0.0, 1.0]))
            tn = np.linalg.norm(tvec)
            if tn < 0.06:
                tvec = np.cross(n, np.array([1.0, 0.0, 0.0]))
                tn = np.linalg.norm(tvec)
        tvec /= max(tn, 1e-9)
        avec = np.cross(n, tvec)
        avec /= max(np.linalg.norm(avec), 1e-9)
        rn_amp = rad * rng.uniform(0.32, 0.56)
        angle = phase + turns * 2.0 * math.pi * (t_profile ** 1.06)
        curl_a = rad * ease * (np.sin(angle) - math.sin(phase))
        curl_n = rn_amp * ease * (np.cos(angle) - math.cos(phase))
        wave_a = wave * np.sin(math.pi * wave_cycles * t_profile + wave_phase) * np.minimum(1.0, t_profile * 4.0)
        wave2 = 0.42 * wave * np.sin(math.pi * wave_cycles * 2.15 * t_profile + phase * 1.7) * np.minimum(1.0, t_profile * 4.0)
        # Centerline: root embedded in the skin, curves up to the surface and
        # never dips back through it after leaving the root.
        normal_off = -embed_depth * hide + lift * lift_profile + curl_n
        min_off = r0 * radius_profile * 1.05 + 0.00012
        rise = _smooth(0.05, 0.30, t_profile)
        normal_off = np.where(t_profile > 0.06,
                              np.maximum(normal_off, min_off * rise),
                              normal_off)
        centers = (p[None, :] + tvec[None, :] * (length * t_profile[:, None])
                   + avec[None, :] * (curl_a + wave_a + wave2)[:, None]
                   + n[None, :] * normal_off[:, None])
        radius = r0 * radius_profile
        tang = np.gradient(centers, axis=0)
        tang /= np.maximum(np.linalg.norm(tang, axis=1, keepdims=True), 1e-9)
        u = np.cross(tang[0], n)
        un = np.linalg.norm(u)
        if un < 1e-5:
            u = np.cross(tang[0], np.array([0.0, 0.0, 1.0]))
            un = np.linalg.norm(u)
        u /= max(un, 1e-9)
        ring_verts = []
        for k in range(RINGS):
            tk = tang[k]
            up = u - tk * float(np.dot(u, tk))
            upl = np.linalg.norm(up)
            if upl < 1e-6:
                up = np.cross(tk, np.array([0.0, 1.0, 0.0]))
                upl = max(np.linalg.norm(up), 1e-9)
            u = up / upl
            v = np.cross(tk, u)
            for j in range(SIDES):
                th = 2.0 * math.pi * j / SIDES
                ring_verts.append(centers[k] + radius[k] * (math.cos(th) * u + math.sin(th) * v))
        start = len(verts)
        verts.extend(ring_verts)
        for k in range(RINGS - 1):
            base0 = start + k * SIDES
            base1 = base0 + SIDES
            for j in range(SIDES):
                j2 = (j + 1) % SIDES
                a, b = base0 + j, base0 + j2
                d2, c = base1 + j, base1 + j2
                faces.append((a, b, c))
                faces.append((a, c, d2))
        mat_choice = rng.random()
        m = 0 if mat_choice < PALETTE_WEIGHTS[0] else (1 if mat_choice < PALETTE_WEIGHTS[0] + PALETTE_WEIGHTS[1] else 2)
        materials.extend([m] * ((RINGS - 1) * SIDES * 2))
        lock_meta.append((start, RINGS * SIDES, top))
    return verts, faces, materials, lock_meta


def remove_existing_hair(armature):
    for obj in list(armature.children):
        if obj.get("avatar_hair_variant"):
            bpy.data.objects.remove(obj, do_unlink=True)


def attach_visibility_driver(obj, armature, slot):
    index = SLOT_INDEX[slot]
    for prop in ("hide_render", "hide_viewport"):
        existing = obj.animation_data.drivers.find(prop) if obj.animation_data else None
        if existing is not None:
            try:
                obj.animation_data.drivers.remove(existing)
            except Exception:
                pass
        driver = obj.driver_add(prop).driver
        var = driver.variables.new()
        var.name = "slot"
        var.type = "SINGLE_PROP"
        var.targets[0].id = armature
        var.targets[0].data_path = '["visible_outfit"]'
        driver.type = "SCRIPTED"
        driver.expression = f"slot != {index}"
    current = int(armature.get("visible_outfit", 0) or 0)
    obj.hide_render = current != index
    obj.hide_viewport = current != index


def add_hair_object(avatar, master_label, armature, src_obj, slot, roots, mats, seed, profile):
    if not roots:
        return None
    verts, faces, mats_idx, lock_meta = build_locks(roots, seed, profile)
    name = f"{master_label}_AxillaHair_{slot}"
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(map(float, v)) for v in verts], [], faces)
    if len(mesh.polygons) != len(mats_idx):
        raise RuntimeError("Unexpected hair face/material count")
    for m in mats:
        mesh.materials.append(m)
    mesh.polygons.foreach_set("material_index", mats_idx)
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = armature
    obj.matrix_parent_inverse = Matrix.Identity(4)
    obj.matrix_world = Matrix.Identity(4)
    obj.location = (0.0, 0.0, 0.0)
    obj.rotation_euler = (0.0, 0.0, 0.0)
    obj.scale = (1.0, 1.0, 1.0)
    groups = {}
    for start, count, top in lock_meta:
        ids = list(range(start, start + count))
        for bname, weight in top:
            if weight <= 1e-6:
                continue
            vg = groups.get(bname)
            if vg is None:
                vg = obj.vertex_groups.new(name=bname)
                groups[bname] = vg
            vg.add(ids, float(weight), "REPLACE")
    modifier = obj.modifiers.new("Armature", "ARMATURE")
    modifier.object = armature
    src_mod = next((m for m in src_obj.modifiers if m.type == "ARMATURE" and m.object == armature), None)
    if src_mod is not None:
        modifier.use_deform_preserve_volume = bool(src_mod.use_deform_preserve_volume)
    attach_visibility_driver(obj, armature, slot)
    obj["avatar_hair_variant"] = slot
    obj["hair_locks"] = len(lock_meta)
    obj["hair_vertices"] = len(verts)
    obj["hair_triangles"] = len(faces)
    print(f"AXILLA3D {avatar}/{slot}: {len(lock_meta)} Locks, {len(verts)} Vertices, "
          f"{len(faces)} Dreiecke, {len(groups)} Knochen", flush=True)
    return obj


def finish_avatar(avatar, textures_dir, masks_dir, locks_per_side, write):
    label, master = AVATARS[avatar]
    profile = PROFILES[avatar]
    target_locks = int(locks_per_side) if locks_per_side else int(profile["locks"])
    if not master.is_file():
        raise FileNotFoundError(master)
    bpy.ops.wm.open_mainfile(filepath=str(master), load_ui=False, use_scripts=False)
    body, armature = rest_pair(bpy.context.scene)
    variants = {o.get("visible_outfit_variant"): o for o in armature.children
                if o.type == "MESH" and o.get("visible_outfit_variant")}
    remove_existing_hair(armature)
    mats = make_hair_materials(avatar, label)
    stats = {}
    for slot in available_outfits(armature):
        src_obj = body if slot == "basis" else variants.get(slot)
        if src_obj is None:
            continue
        mask_path = masks_dir / f"{avatar}_{slot}.npy"
        if not mask_path.is_file() and slot == "basis":
            mask_path = masks_dir / f"{avatar}_nude.npy"
        if not mask_path.is_file():
            raise FileNotFoundError(f"Textur/Maske fehlt: {avatar}/{slot}")
        # Body skin material is the single non-penile material; the Nude
        # variant additionally carries the appended penile material slot.
        if textures_dir is not None and slot != "basis":
            material_list = [m for m in src_obj.data.materials if m and "penis" not in m.name.lower()]
            if len(material_list) != 1:
                raise ValueError(f"{avatar}/{slot}: erwartet ein Hautmaterial, gefunden {len(material_list)}")
            replace_diffuse(material_list[0], textures_dir / f"{avatar}_{slot}.png")
            src_obj["avatar_body_hair"] = "painted_arm_only_v2"
        mask = np.load(mask_path)
        left, right, attempts, side_stats = collect_roots(src_obj, armature, mask, target_locks, (avatar, slot))
        roots = left + right
        # blend roots on both sides before deterministic styling
        obj = add_hair_object(avatar, label.replace(" ", ""), armature, src_obj, slot, roots, mats,
                              seed_for(avatar, slot, "locks"), profile)
        stats[slot] = {"roots_left": len(left), "roots_right": len(right),
                       "locks": len(roots), "attempts": attempts, "geo": side_stats}
        print(f"AXILLA3D_GEO {avatar}/{slot}: L={side_stats.get('L')} R={side_stats.get('R')}", flush=True)
        if obj is None:
            print(f"AXILLA3D {avatar}/{slot}: 0 Locks (Achsel im Outfit bedeckt)", flush=True)
    armature["axilla_hair3d"] = "v5_bilateral_fold"
    body["axilla_hair3d"] = "v5_bilateral_fold"
    bpy.context.preferences.filepaths.save_version = 0
    if write:
        bpy.ops.wm.save_as_mainfile(filepath=str(master), check_existing=False)
        print(f"AXILLA3D_SAVED {avatar}: {master}", flush=True)
    else:
        print(f"AXILLA3D_DRY_RUN {avatar}: {master}", flush=True)
    return stats


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--avatar", action="append", choices=list(AVATARS))
    ap.add_argument("--textures-dir", type=Path, help="Omit to preserve finished skin atlases")
    ap.add_argument("--masks-dir", type=Path, required=True)
    ap.add_argument("--locks-per-side", type=int, default=None)
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args(argv)
    for avatar in args.avatar or list(AVATARS):
        finish_avatar(avatar, args.textures_dir, args.masks_dir, args.locks_per_side, args.write)


if __name__ == "__main__":
    main()

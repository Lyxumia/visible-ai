#!/usr/bin/env python3
"""Export per-polygon body-hair region weight + UV flow direction for the skin.

Reads the final Mateo_Body mesh (UV + vertex weights + Mateo_Rig bone axes) and
writes body_hair_map.json. Consumed by tools/prepare_mpfb_textures.py to rasterize
a refined, direction-aware body-hair mask (no reference pixels are copied).

Run inside Blender on the final blend:
  Blender -b mateo-view/blender/mateo_view.blend --python \
      mateo-view/tools/export_body_hair_map.py -- mateo-view/tools/body_hair_map.json
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

out = Path(sys.argv[sys.argv.index("--") + 1]) if "--" in sys.argv else Path("body_hair_map.json")

rig = bpy.data.objects["Mateo_Rig"]
body = bpy.data.objects["Mateo_Body"]
me = body.data
uv_layer = me.uv_layers.active.data
mat = body.matrix_world
imat = mat.to_3x3()

# bone world axis (head -> tail) in armature space (rest pose = arms down)
bone_axis = {}
for b in rig.data.bones:
    ax = (Vector(b.tail_local) - Vector(b.head_local))
    if ax.length > 1e-6:
        bone_axis[b.name] = ax.normalized()

# per-vertex dominant bone (highest deform weight)
gnames = {g.index: g.name for g in body.vertex_groups}
vertex_bone = [""] * len(me.vertices)
for v in me.vertices:
    best, bw = "", 0.0
    for g in v.groups:
        if g.weight > bw:
            bw = g.weight
            best = gnames.get(g.group, "")
    vertex_bone[v.index] = best

# bone -> (region, density_weight)
BONE_REGION = {}
for side in ("l", "r"):
    BONE_REGION[f"lowerarm_{side}"] = ("forearm", 0.85)
    BONE_REGION[f"upperarm_{side}"] = ("upperarm", 0.62)
    BONE_REGION[f"thigh_{side}"] = ("thigh", 0.42)
    BONE_REGION[f"calf_{side}"] = ("calf", 0.55)
    BONE_REGION[f"clavicle_{side}"] = ("shoulder", 0.12)
# everything else (hands, feet, fingers, head, neck, pelvis, spine, root) excluded by default

CHEST_FRONT = ("chest", 0.52)
ARMPIT = ("armpit", 0.95)


def _sstep(x, a, b):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3.0 - 2.0 * t)


def region_of(center, dominant):
    """Classify a polygon into (region, soft weight) in world space."""
    x, y, z = center
    ax = abs(x)
    if dominant in BONE_REGION:
        region, base_w = BONE_REGION[dominant]
        if region == "forearm":
            # hang down: sparse near elbow, denser mid/lower forearm, soft elbow transition
            t = max(0.0, min(1.0, (1.23 - z) / 0.30))
            w = 0.85 * (0.20 + 0.80 * _sstep(t, 0.05, 0.45))
            return region, max(0.16, w)
        if region == "thigh":
            t = max(0.0, min(1.0, (0.98 - z) / 0.46))
            w = 0.66 * (0.50 + 0.50 * math.sin(math.pi * t))
            return region, max(0.22, w)
        if region == "calf":
            knee_fade = 1.0 - 0.32 * _sstep(z, 0.44, 0.56)
            ankle_fade = _sstep(z, 0.06, 0.20)
            w = 0.72 * (0.14 + 0.86 * ankle_fade) * knee_fade
            return region, max(0.10, w)
        return region, base_w
    # armpit tuft: axilla pocket under the shoulder, in front of the arm root
    if 1.38 <= z <= 1.49 and 0.135 <= ax <= 0.205 and y < 0.06:
        return ARMPIT
    # chest: dense over lower/central pecs, softly thinning upward toward the clavicles
    if 1.16 <= z <= 1.50 and ax < 0.145 and y < -0.015:
        upper_fade = 1.0 - 0.80 * _sstep(z, 1.34, 1.50)
        side_fade = 1.0 - 0.55 * _sstep(ax, 0.070, 0.145)
        lower_fade = _sstep(z, 1.16, 1.20)
        w = CHEST_FRONT[1] * (0.25 + 0.75 * lower_fade) * upper_fade * side_fade
        return CHEST_FRONT[0], max(0.04, w)
    # pubic region and central happy trail up to the navel (soft edges)
    if 0.86 <= z < 1.16 and y < -0.015 and ax < 0.125:
        if z <= 1.01 and ax < 0.105:
            edge = 1.0 - _sstep(ax, 0.060, 0.105)
            return ("pubic", 0.92 * (0.20 + 0.80 * edge))
        if 1.00 < z <= 1.14:
            halfw = 0.016 + 0.034 * max(0.0, min(1.0, (1.12 - z) / 0.12))
            if ax < halfw * 1.25:
                ratio = ax / max(1e-4, halfw)
                w = 0.74 * (1.0 - 0.70 * _sstep(ratio, 0.45, 1.25))
                return ("belly", max(0.12, w))
        return ("exclude", 0.0)
    return ("exclude", 0.0)


# 3d flow direction per region (hair points distally along the limb)
def flow3d_of(region, dominant, center):
    x, y, z = center
    if region in ("forearm", "upperarm", "thigh", "calf", "shoulder"):
        # dominant bone axis already points distally (head -> tail)
        return bone_axis.get(dominant, Vector((0, 0, -1)))
    if region == "chest":
        # chest hair: gentle outward + downward from the sternum
        sx = 1.0 if x >= 0 else -1.0
        return Vector((sx * 0.85, -0.15, -0.55)).normalized()
    if region == "belly":
        # central trail: mostly downward toward the navel/pubic area
        return Vector((0.0, -0.12, -1.0)).normalized()
    if region == "pubic":
        sx = 1.0 if x >= 0 else -1.0
        return Vector((sx * 0.30, -0.12, -0.90)).normalized()
    return None  # armpit / exclude -> random or none


def project_to_uv(world_dir, poly):
    """Project a 3D direction into UV space via the polygon's affine map."""
    uvs = [uv_layer[li].uv for li in poly.loop_indices]
    verts = [mat @ me.vertices[v].co for v in poly.vertices]
    n = len(uvs)
    if n < 3:
        return None
    # use first 3 corners for a linear map UV -> world
    d1 = uvs[1] - uvs[0]
    d2 = uvs[2] - uvs[0]
    e1 = verts[1] - verts[0]
    e2 = verts[2] - verts[0]
    # solve A (3x2) with A @ [d1 d2] = [e1 e2]  ->  A = [e1 e2] @ inv(D)
    det = d1.x * d2.y - d1.y * d2.x
    if abs(det) < 1e-8:
        return None
    # inv(D) applied to a row vector: for world_dir (3d), uv_dir = A^T @ world_dir
    # A^T = inv(D)^T @ [e1;e2]^T
    invD = Vector((d2.y / det, -d1.y / det))
    invD2 = Vector((-d2.x / det, d1.x / det))
    # A^T @ w : rows of A are (invD·E, invD2·E) where E=(e1,e2) columns
    # uv_dir.x = invD · (e1, e2) @ w  ->  uv_dir = (invD·w1, invD·w2) with w1=e1·w, w2=e2·w
    w1 = e1.dot(world_dir)
    w2 = e2.dot(world_dir)
    uv = Vector((invD.x * w1 + invD2.x * w2, invD.y * w1 + invD2.y * w2))
    if uv.length < 1e-6:
        return None
    return uv.normalized()


rows = []
for poly in me.polygons:
    c = mat @ poly.center
    n = (imat @ poly.normal).normalized()
    # dominant bone by summed vertex weight
    tally = {}
    for v in poly.vertices:
        tally[vertex_bone[v]] = tally.get(vertex_bone[v], 0) + 1
    dominant = max(tally, key=tally.get)
    region, weight = region_of(c, dominant)
    if weight <= 0.0 and region != "armpit":
        # keep excluded polys out entirely (no hair)
        continue
    f3 = flow3d_of(region, dominant, c)
    fuv = project_to_uv(f3, poly) if f3 is not None else None
    rows.append({
        "c": [round(float(c.x), 5), round(float(c.y), 5), round(float(c.z), 5)],
        "n": [round(float(n.x), 5), round(float(n.y), 5), round(float(n.z), 5)],
        "uv": [[round(float(uv_layer[li].uv[0]), 6), round(float(uv_layer[li].uv[1]), 6)] for li in poly.loop_indices],
        "region": region,
        "w": round(weight, 4),
        "f": [round(float(fuv.x), 5), round(float(fuv.y), 5)] if fuv is not None else None,
    })

out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps({"polys": rows}, separators=(",", ":")))
print(f"WROTE {out} polys={len(rows)}")
from collections import Counter
cnt = Counter(r["region"] for r in rows)
print("regions:", dict(cnt))

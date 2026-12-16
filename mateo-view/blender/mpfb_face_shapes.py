"""MATEO facial shape keys v2 (natural smile, hooded-eye-compatible blink, jaw/mouth).

Drop-in replacement for blender/mpfb_face_shapes.py with the same API and key set:
    create_face_shapes(body, brows, neutral_body_co, neutral_brow_co)
    build_mouth_interior(rig, material, body_obj)
    9 body keys (blink_L/R, smile_L/R, brow_up_L/R, jaw_open, mouth_wide, mouth_round)
    2 brow keys (brow_up_L/R)
Topology/shape-key structure is unchanged (identity_mateo + 9 + brows).

Changes vs v1:
  * smile: stronger, more natural mouth-corner lift (measured smile lift was ~0.030 IPD
    vs master ~0.062), slightly more lateral widen and cheek-apple rise.
  * blink: unchanged lid mechanics (compatible with the hooded v2 resting eye).
  * jaw_open / mouth_wide / mouth_round: unchanged seam geometry.
"""
from __future__ import annotations

import math

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from mpfb_identity import EYE_CENTER_X, EYE_CENTER_Z

BODY_KEYS = [
    "blink_L", "blink_R", "smile_L", "smile_R", "brow_up_L", "brow_up_R",
    "jaw_open", "mouth_wide", "mouth_round",
]
BROW_KEYS = ["brow_up_L", "brow_up_R"]


def _ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _g(x, sigma):
    return np.exp(-0.5 * (x / sigma) ** 2)


def _side_weight(x, side):
    return _ss(-0.006, 0.006, x * side)


def _front_weight(y):
    return 1.0 - _ss(-0.085, -0.025, y)


# --------------------------------------------------------------------------- fields
def _blink_delta(co, side):
    x, y, z = co[:, 0], co[:, 1], co[:, 2]
    d = np.zeros_like(co)
    ax = np.abs(x)
    ex = (ax - EYE_CENTER_X) / 0.0145
    dxw = _g(ex, 0.85) * _side_weight(x, side)
    front = 1.0 - _ss(-0.075, -0.030, y)
    in_x = np.abs(ex) < 1.35
    up_w = _ss(1.7338, 1.7372, z) * (1.0 - _ss(1.7438, 1.7520, z))
    opening = np.sqrt(np.clip(1.0 - (np.minimum(1.10, np.abs(ex)) / 1.10) ** 2, 0.0, 1.0))
    wu = np.where(in_x, up_w * dxw * front, 0.0)
    d[:, 2] -= (0.0030 + 0.0046 * opening) * wu
    d[:, 1] -= 0.0024 * wu
    lo_w = _ss(1.7288, 1.7316, z) * (1.0 - _ss(1.7348, 1.7363, z))
    wl = np.where(in_x, lo_w * dxw * front, 0.0)
    d[:, 2] += 0.0011 * wl
    d[:, 1] -= 0.0004 * wl
    return d


def _smile_delta(co, side):
    x, y, z = co[:, 0], co[:, 1], co[:, 2]
    ax = np.abs(x)
    sw = _side_weight(x, side)
    front = _front_weight(y)
    d = np.zeros_like(co)
    # mouth corner: stronger lift, wider, tuck back into the cheek (natural smile)
    wc = _g(ax - 0.0360, 0.0125) * _g(z - 1.6600, 0.0095) * front * sw
    d[:, 0] += side * 0.0033 * wc
    d[:, 2] += 0.0065 * wc
    d[:, 1] += 0.0026 * wc
    # cheek lift (apple of the cheek) + nasolabial softness
    wch = _g(ax - 0.0450, 0.0220) * _g(z - 1.6730, 0.0200) * front * sw
    d[:, 2] += 0.0030 * wch
    d[:, 1] += 0.0016 * wch
    d[:, 0] += side * 0.0010 * wch
    # upper lip elevation and widening
    wup = _g(ax - 0.0180, 0.0160) * _g(z - 1.6720, 0.0070) * front * sw
    d[:, 2] += 0.0014 * wup
    d[:, 0] += side * 0.0008 * wup
    # lower lid / crow's-feet squint
    wl = _g(ax - 0.0340, 0.0135) * _g(z - 1.7290, 0.0052) * front * sw
    d[:, 2] += 0.0012 * wl
    d[:, 1] -= 0.0003 * wl
    return d


def _brow_up_body_delta(co, side):
    x, y, z = co[:, 0], co[:, 1], co[:, 2]
    ax = np.abs(x)
    sw = _side_weight(x, side)
    front = _front_weight(y)
    w = _g(ax - 0.0360, 0.0230) * _g(z - 1.7520, 0.0085) * front * sw
    d = np.zeros_like(co)
    d[:, 2] += 0.0034 * w
    d[:, 1] -= 0.0004 * w
    return d


def _jaw_open_delta(co):
    x, y, z = co[:, 0], co[:, 1], co[:, 2]
    ax = np.abs(x)
    sx = np.where(x >= 0.0, 1.0, -1.0)
    front = 1.0 - _ss(-0.100, -0.055, y)
    seam_z = 1.6645
    below = 1.0 - _ss(seam_z + 0.0002, seam_z + 0.0040, z)
    bottom = 0.42 + 0.58 * _ss(1.6060, 1.6250, z)
    jaw_x = 1.0 - _ss(0.040, 0.074, ax)
    open_x = 1.0 - _ss(0.008, 0.030, ax)
    base_w = below * bottom * front * jaw_x
    d = np.zeros_like(co)
    d[:, 2] -= (0.0004 + 0.0070 * open_x) * base_w
    seam_band = np.exp(-0.5 * ((z - seam_z) / 0.0022) ** 2)
    d[:, 1] += (0.0006 + 0.0115 * seam_band * open_x) * base_w * (0.5 + 0.5 * open_x)
    d[:, 0] -= sx * 0.0007 * open_x * base_w
    return d


def _mouth_wide_delta(co):
    x, y, z = co[:, 0], co[:, 1], co[:, 2]
    ax = np.abs(x)
    sx = np.where(x >= 0.0, 1.0, -1.0)
    front = _front_weight(y)
    d = np.zeros_like(co)
    wc = _g(ax - 0.0360, 0.0130) * _g(z - 1.6600, 0.0100) * front
    d[:, 0] += sx * 0.0045 * wc
    d[:, 1] += 0.0015 * wc
    wl = _g((z - 1.6600) / 0.0110, 1.0) * _g((ax - 0.0120) / 0.0240, 1.0) * front
    d[:, 0] += sx * 0.0012 * wl
    d[:, 2] += -(z - 1.6600) * 0.12 * wl
    return d


def _mouth_round_delta(co):
    x, y, z = co[:, 0], co[:, 1], co[:, 2]
    ax = np.abs(x)
    sx = np.where(x >= 0.0, 1.0, -1.0)
    front = _front_weight(y)
    d = np.zeros_like(co)
    wc = _g(ax - 0.0330, 0.0135) * _g(z - 1.6600, 0.0105) * front
    d[:, 0] += -sx * 0.0032 * wc
    d[:, 1] -= 0.0004 * wc
    wl = _g((z - 1.6600) / 0.0105, 1.0) * _g((ax - 0.0140) / 0.0200, 1.0) * front
    d[:, 1] -= 0.0018 * wl
    d[:, 0] += -sx * 0.0008 * wl
    return d


def _brow_up_brows_delta(brow_co, side):
    x = brow_co[:, 0]
    sw = _side_weight(x, side)
    d = np.zeros_like(brow_co)
    d[:, 2] += 0.0034 * sw
    d[:, 1] -= 0.0004 * sw
    return d


_BODY_FUNCS = {
    "blink_L": lambda c: _blink_delta(c, +1.0),
    "blink_R": lambda c: _blink_delta(c, -1.0),
    "smile_L": lambda c: _smile_delta(c, +1.0),
    "smile_R": lambda c: _smile_delta(c, -1.0),
    "brow_up_L": lambda c: _brow_up_body_delta(c, +1.0),
    "brow_up_R": lambda c: _brow_up_body_delta(c, -1.0),
    "jaw_open": _jaw_open_delta,
    "mouth_wide": _mouth_wide_delta,
    "mouth_round": _mouth_round_delta,
}
_BROW_FUNCS = {
    "brow_up_L": lambda c: _brow_up_brows_delta(c, +1.0),
    "brow_up_R": lambda c: _brow_up_brows_delta(c, -1.0),
}


def _add_relative_key(obj, name, basis_co, delta):
    if obj.data.shape_keys is None:
        obj.shape_key_add(name="Basis", from_mix=False)
    kb = obj.data.shape_keys.key_blocks
    if name in kb:
        raise RuntimeError(f"shape key {name} already exists on {obj.name}")
    key = obj.shape_key_add(name=name, from_mix=False)
    for i in range(len(basis_co)):
        key.data[i].co = Vector((float(basis_co[i, 0] + delta[i, 0]),
                                 float(basis_co[i, 1] + delta[i, 1]),
                                 float(basis_co[i, 2] + delta[i, 2])))
    key.value = 0.0
    return key


def create_face_shapes(body, brows, neutral_body_co, neutral_brow_co):
    """Create all expression shape keys. Returns metadata dict with vertex counts."""
    if body.data.shape_keys is None or body.data.shape_keys.key_blocks[0].name != "Basis":
        raise RuntimeError("identity shape key must be created before expression keys")
    basis_body = np.array([list(kb.co) for kb in body.data.shape_keys.key_blocks[0].data], dtype=np.float64)
    neutral_body = np.asarray(neutral_body_co, dtype=np.float64)
    if neutral_body.shape != basis_body.shape:
        raise RuntimeError(f"neutral_body_co shape mismatch: {neutral_body.shape} vs {basis_body.shape}")
    if body.data.shape_keys.key_blocks.get("identity_mateo") is None:
        raise RuntimeError("identity_mateo key missing on body")
    body.data.shape_keys.key_blocks["identity_mateo"].value = 1.0

    for name in BODY_KEYS:
        delta = _BODY_FUNCS[name](neutral_body)
        _add_relative_key(body, name, basis_body, delta)

    if brows is not None:
        basis_brow = np.asarray(neutral_brow_co, dtype=np.float64)
        for name in BROW_KEYS:
            delta = _BROW_FUNCS[name](basis_brow)
            _add_relative_key(brows, name, basis_brow, delta)

    info = {
        "body_keys": list(BODY_KEYS),
        "brow_keys": list(BROW_KEYS) if brows is not None else [],
        "body_key_count": len(BODY_KEYS),
        "brow_key_count": len(BROW_KEYS) if brows is not None else 0,
    }
    print(f"[shapes_v2] created {info['body_key_count']} face keys on body, {info['brow_key_count']} on brows")
    return info


# --------------------------------------------------------------------------- mouth interior
def build_mouth_interior(rig, material, body_obj, name="Mateo_Mouth"):
    """Curved interior panel tucked ~2 mm behind the closed lip seam (same as v1)."""
    me = body_obj.data
    verts = [body_obj.matrix_world @ v.co for v in me.vertices]
    polys = [tuple(p.vertices) for p in me.polygons]
    bvh = BVHTree.FromPolygons(verts, polys)

    xs = np.linspace(-0.0260, 0.0260, 19)
    zs = np.linspace(1.6560, 1.6730, 13)
    grid = []
    for z in zs:
        row = []
        for x in xs:
            loc, _n, _i, _d = bvh.ray_cast(Vector((float(x), -0.4, float(z))), Vector((0.0, 1.0, 0.0)), 0.7)
            if loc is not None:
                row.append((float(x), float(loc.y) + 0.0040, float(z)))
            else:
                row.append(None)
        grid.append(row)
    for j in range(len(zs)):
        for i in range(len(xs)):
            if grid[j][i] is None:
                cand = [grid[jj][ii] for jj in range(max(0, j - 1), min(len(zs), j + 2))
                        for ii in range(max(0, i - 1), min(len(xs), i + 2)) if grid[jj][ii] is not None]
                grid[j][i] = cand[0] if cand else (float(xs[i]), -0.165, float(zs[j]))

    vlist, faces, uvs = [], [], []
    nz, nx = len(zs), len(xs)
    for j in range(nz):
        for i in range(nx):
            x, y, z = grid[j][i]
            vlist.append((x, y, z))
            uvs.append(((x + 0.0260) / 0.0520, (z - 1.6560) / 0.0170))
    for j in range(nz - 1):
        for i in range(nx - 1):
            a = j * nx + i
            b = a + 1
            c = (j + 1) * nx + i + 1
            d = (j + 1) * nx + i
            faces.append((a, b, c, d))
    mm = bpy.data.meshes.new(name)
    mm.from_pydata(vlist, [], faces)
    mm.update()
    uv = mm.uv_layers.new(name="UVMap")
    for poly in mm.polygons:
        for li in poly.loop_indices:
            uv.data[li].uv = uvs[mm.loops[li].vertex_index]
        poly.use_smooth = True
        poly.material_index = 0
    ob = bpy.data.objects.new(name, mm)
    bpy.context.scene.collection.objects.link(ob)
    mm.materials.append(material)
    vg = ob.vertex_groups.new(name="head")
    vg.add(list(range(len(mm.vertices))), 1.0, "REPLACE")
    mod = ob.modifiers.new("Armature", "ARMATURE")
    mod.object = rig
    ob.parent = rig
    print(f"[shapes_v2] built mouth interior panel: {len(vlist)} verts, "
          f"{sum(len(p.vertices) - 2 for p in mm.polygons)} tris")
    return ob

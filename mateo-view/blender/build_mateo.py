#!/usr/bin/env python3
"""MATEO VIEW – procedural, fully rigged 3D prototype character.

Run with Blender 5.x:
  /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup \
      --python mateo-view/blender/build_mateo.py

Builds:
  mateo-view/blender/mateo_view.blend          editable rig + meshes + studio
  mateo-view/godot/assets/mateo_view.glb       skinned GLB with Idle/Wave clips
  mateo-view/evidence/renders/*.png            verification stills (via render script)

All geometry, rig and animation are generated locally. Textures come from
tools/generate_textures.py (master face + local procedural skin/fabric).
"""
from __future__ import annotations

import json
import math
import os
import sys
import time
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent
TEX = PROJECT / "assets" / "textures"
BLEND_PATH = HERE / "mateo_view.blend"
GLB_PATH = PROJECT / "godot" / "assets" / "mateo_view.glb"
GLB_PATH.parent.mkdir(parents=True, exist_ok=True)

FPS = 30
UP = Vector((0, 0, 1))
FRONT = Vector((0, -1, 0))
X_AXIS = Vector((1, 0, 0))

# master face projection calibration (face_master.png 1024² -> metres)
FACE_SCALE = 0.000415
FACE_CHIN_Z = 1.570
FACE_CHIN_PX = 704.0
FACE_CX_PX = 512.0

rng = np.random.default_rng(20261216)


# ============================================================================
#  small math helpers
# ============================================================================
def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def smoothstep(t):
    t = clamp(t)
    return t * t * (3.0 - 2.0 * t)


def smootherstep(t):
    t = clamp(t)
    return t * t * t * (t * (t * 6 - 15) + 10)


def lerp(a, b, t):
    return a + (b - a) * t


def vlerp(a, b, t):
    return Vector(a).lerp(Vector(b), t)


def interp_table(table, x):
    """table: sorted list of (x, v0, v1, ...) -> tuple of interpolated values."""
    xs = [r[0] for r in table]
    cols = list(zip(*[r[1:] for r in table]))
    return tuple(float(np.interp(x, xs, c)) for c in cols)


def gauss(x, mu, sigma):
    return math.exp(-0.5 * ((x - mu) / sigma) ** 2)


def chain_weights_ascend(param, initial, zones):
    """initial: {bone: w}; zones: list of (joint, band, upper, lower).  z increases."""
    w = dict(initial)
    for joint, band, upper, lower in zones:
        t = smoothstep((param - (joint - band)) / (2.0 * band))
        moved = w.get(upper, 0.0) * t
        if moved:
            w[upper] = w.get(upper, 0.0) - moved
            w[lower] = w.get(lower, 0.0) + moved
    w = {k: v for k, v in w.items() if v > 1e-5}
    tot = sum(w.values())
    return {k: v / tot for k, v in w.items()}


# ============================================================================
#  rig specification
# ============================================================================
def build_rig_spec():
    bones = []  # (name, head, tail, parent, connected)

    def add(name, head, tail, parent=None, connected=False):
        bones.append((name, Vector(head), Vector(tail), parent, connected))

    add("root", (0, 0, 0), (0, 0, 0.20))
    add("hips", (0, 0, 0.985), (0, 0, 1.075), "root")
    add("spine", (0, 0, 1.075), (0, 0, 1.230), "hips", True)
    add("spine1", (0, 0, 1.230), (0, 0, 1.370), "spine", True)
    add("chest", (0, 0, 1.370), (0, 0, 1.520), "spine1", True)
    add("neck", (0, 0, 1.520), (0, 0, 1.585), "chest", True)
    add("head", (0, 0, 1.585), (0, 0, 1.855), "neck", True)

    joints = {}
    for sfx, sx in (("L", 1.0), ("R", -1.0)):
        S = Vector((sx * 0.196, 0.0, 1.470))
        E = S + Vector((sx * 0.225, 0.0, -0.974)).normalized() * 0.31
        W = E + Vector((sx * 0.105, -0.05, -0.993)).normalized() * 0.27
        du = (E - S).normalized()
        df = (W - E).normalized()
        K = W + Vector((sx * 0.105, -0.05, -0.993)).normalized() * 0.095
        D_h = (K - W).normalized()
        e_front = (FRONT - D_h * FRONT.dot(D_h)).normalized()
        e_out = e_front.cross(D_h).normalized()
        if sx < 0:
            # mirror the lateral hand axis so palm/thumb/curl directions are anatomical on both hands
            e_out = -e_out

        sh_head = Vector((sx * 0.025, 0.0, 1.478))
        sh_tail = Vector((sx * 0.170, 0.0, 1.478))
        add(f"shoulder.{sfx}", sh_head, sh_tail, "chest")
        add(f"upper_arm.{sfx}", S, E, f"shoulder.{sfx}")
        add(f"forearm.{sfx}", E, W, f"upper_arm.{sfx}", True)
        add(f"hand.{sfx}", W, K, f"forearm.{sfx}", True)

        fingers = []
        # four long fingers: (name, front offset, fan, length offset, seg lens, radius)
        long_specs = [
            ("index", 0.031, 0.045, 0.000, (0.034, 0.024, 0.020), 0.0092),
            ("middle", 0.010, 0.006, 0.003, (0.037, 0.027, 0.021), 0.0098),
            ("ring", -0.011, -0.025, 0.000, (0.034, 0.025, 0.020), 0.0090),
            ("pinky", -0.031, -0.075, -0.008, (0.027, 0.020, 0.017), 0.0079),
        ]
        for fname, foff, fan, loff, lens, rad in long_specs:
            base = K + e_front * foff + D_h * loff
            d0 = (D_h + e_front * fan - e_out * 0.07).normalized()
            d1 = (d0 - e_out * 0.16 + e_front * (fan * 0.02)).normalized()
            d2 = (d1 - e_out * 0.22).normalized()
            chain = [base]
            dirs = []
            p = base
            for d, ln in zip((d0, d1, d2), lens):
                dirs.append(d)
                p = p + d * ln
                chain.append(p.copy())
            fingers.append({"name": fname, "joints": chain, "dirs": dirs, "lens": lens,
                            "rad": rad, "kind": "finger"})
            for i in range(3):
                add(f"{fname}.{i + 1:02d}.{sfx}", chain[i], chain[i + 1],
                    f"{fname}.{i:02d}.{sfx}" if i else f"hand.{sfx}", i > 0)

        # thumb
        tb = W + D_h * 0.028 + e_front * 0.036 - e_out * 0.016
        t0 = (D_h * 0.55 + e_front * 0.72 - e_out * 0.28).normalized()
        t1 = (t0 + D_h * 0.15 + e_front * 0.10 - e_out * 0.10).normalized()
        t2 = (t1 + D_h * 0.10 - e_out * 0.08).normalized()
        tl = (0.040, 0.032, 0.025)
        tchain = [tb]
        p = tb
        for d, ln in zip((t0, t1, t2), tl):
            p = p + d * ln
            tchain.append(p.copy())
        fingers.append({"name": "thumb", "joints": tchain, "dirs": [t0, t1, t2],
                        "lens": tl, "rad": 0.0118, "kind": "thumb"})
        for i in range(3):
            add(f"thumb.{i + 1:02d}.{sfx}", tchain[i], tchain[i + 1],
                f"thumb.{i:02d}.{sfx}" if i else f"hand.{sfx}", i > 0)

        # leg chain
        H = Vector((sx * 0.093, 0.0, 0.965))
        Kn = Vector((sx * 0.105, 0.005, 0.515))
        A = Vector((sx * 0.108, 0.015, 0.095))
        F_dir = Vector((sx * 0.10, -1.0, 0.0)).normalized()
        O_dir = Vector((sx * 1.0, 0.10, 0.0)).normalized()
        ball = A + F_dir * 0.125
        ball.z = 0.040
        toe_tip = A + F_dir * 0.195 + O_dir * (-0.015)
        toe_tip.z = 0.028
        add(f"thigh.{sfx}", H, Kn, "hips")
        add(f"shin.{sfx}", Kn, A, f"thigh.{sfx}", True)
        add(f"foot.{sfx}", A, ball, f"shin.{sfx}", True)
        add(f"toe.{sfx}", ball, toe_tip, f"foot.{sfx}", True)

        joints[sfx] = {
            "S": S, "E": E, "W": W, "K": K, "du": du, "df": df, "D_h": D_h,
            "e_front": e_front, "e_out": e_out, "fingers": fingers,
            "H": H, "Kn": Kn, "A": A, "F": F_dir, "O": O_dir,
        }
    return bones, joints


BONE_SPEC, JOINTS = build_rig_spec()
BONE_NAMES = [b[0] for b in BONE_SPEC]


# ============================================================================
#  mesh builder
# ============================================================================
class MeshBuilder:
    def __init__(self, name):
        self.name = name
        self.verts: list[Vector] = []
        self.faces: list[tuple[int, ...]] = []
        self.uvs: list[list[tuple[float, float]]] = []
        self.mats: list[int] = []
        self.weights: list[dict[str, float]] = []
        self.vmat: list[int] = []

    def add_vertex(self, p, w, mat=0):
        p = Vector(p)
        self.verts.append(p)
        self.weights.append(w)
        self.vmat.append(mat)
        return len(self.verts) - 1

    def add_face(self, idx, uv, mat=0):
        self.faces.append(tuple(idx))
        self.uvs.append([(float(u), float(v)) for u, v in uv])
        self.mats.append(mat)

    def add_quad(self, idxs, uvs, outward, mat=0):
        idxs = list(idxs)
        uvs = list(uvs)
        p = [self.verts[i] for i in idxs]
        n = (p[1] - p[0]).cross(p[2] - p[0]) + (p[2] - p[0]).cross(p[3] - p[0])
        if n.dot(Vector(outward)) < 0:
            idxs.reverse()
            uvs.reverse()
        self.add_face(idxs, uvs, mat)

    def add_tri(self, idxs, uvs, outward, mat=0):
        idxs = list(idxs)
        uvs = list(uvs)
        p = [self.verts[i] for i in idxs]
        n = (p[1] - p[0]).cross(p[2] - p[0])
        if n.dot(Vector(outward)) < 0:
            idxs.reverse()
            uvs.reverse()
        self.add_face(idxs, uvs, mat)

    # ------------------------------------------------------------------ lofts
    def add_loft(self, rings, weights, *, mat=0, u_rep=1.0, v_values=None,
                 cap_start=False, cap_end=False, u_offset=0.0, ring_uvs=None):
        """rings: list of (sides, 3) arrays; weights: list of dict per ring."""
        nr = len(rings)
        sides = len(rings[0])
        if v_values is None:
            v_values = np.linspace(0, 1, nr)
        idx = []
        for i in range(nr):
            idx.append([self.add_vertex(rings[i][j], weights[i], mat) for j in range(sides)])

        def uv_of(i, j):
            if ring_uvs is not None:
                return ring_uvs[i][j % sides]
            return ((j / sides) * u_rep + u_offset, float(v_values[i]))

        centers = [Vector(np.mean(rings[i], axis=0)) for i in range(nr)]
        for i in range(nr - 1):
            for j in range(sides):
                j2 = (j + 1) % sides
                a, b = idx[i][j], idx[i][j2]
                c, d = idx[i + 1][j2], idx[i + 1][j]
                mid_out = (Vector(rings[i][j]) + Vector(rings[i][j2])
                           + Vector(rings[i + 1][j]) + Vector(rings[i + 1][j2])) * 0.25
                axis_mid = (centers[i] + centers[i + 1]) * 0.5
                outward = mid_out - axis_mid
                self.add_quad([a, b, c, d],
                              [uv_of(i, j), uv_of(i, j2), uv_of(i + 1, j2), uv_of(i + 1, j)],
                              outward, mat)
        # caps
        if cap_start:
            c = centers[0]
            nrm = (centers[0] - centers[1]).normalized()
            wc = _avg_weights(weights[0])
            ci = self.add_vertex(Vector(np.mean(rings[0], axis=0)), wc, mat)
            uvc = (u_offset + 0.5 * u_rep, float(v_values[0]))
            for j in range(sides):
                j2 = (j + 1) % sides
                self.add_tri([ci, idx[0][j], idx[0][j2]], [uvc, uv_of(0, j), uv_of(0, j2)], nrm, mat)
        if cap_end:
            c = centers[-1]
            nrm = (centers[-1] - centers[-2]).normalized()
            wc = _avg_weights(weights[-1])
            ci = self.add_vertex(Vector(np.mean(rings[-1], axis=0)), wc, mat)
            uvc = (u_offset + 0.5 * u_rep, float(v_values[-1]))
            for j in range(sides):
                j2 = (j + 1) % sides
                self.add_tri([ci, idx[-1][j], idx[-1][j2]], [uvc, uv_of(-1, j), uv_of(-1, j2)], nrm, mat)
        return idx

    # ------------------------------------------------------------------ grids
    def add_grid(self, P, UV, W, *, mat=0, closed_u=False, cap_start=False, cap_end=False,
                 flip_hint=None, center_axis=None):
        """Generic rows x cols surface with per-vertex UV and weights."""
        nr, nc = P.shape[0], P.shape[1]
        idx = np.zeros((nr, nc), dtype=int)
        for i in range(nr):
            for j in range(nc):
                idx[i, j] = self.add_vertex(P[i, j], W[i][j], mat)
        cu = nc if closed_u else nc - 1
        for i in range(nr - 1):
            for j in range(cu):
                j2 = (j + 1) % nc
                a, b = idx[i, j], idx[i, j2]
                c, d = idx[i + 1, j2], idx[i + 1, j]
                uvs = [UV[i, j], UV[i, j2], UV[i + 1, j2], UV[i + 1, j]]
                if flip_hint is not None:
                    out = flip_hint(i, j, j2)
                    self.add_quad([a, b, c, d], uvs, out, mat)
                else:
                    p = [self.verts[a], self.verts[b], self.verts[c], self.verts[d]]
                    n = (p[1] - p[0]).cross(p[2] - p[0]) + (p[2] - p[0]).cross(p[3] - p[0])
                    mid = (p[0] + p[1] + p[2] + p[3]) * 0.25
                    if center_axis is not None:
                        axis_mid = Vector(center_axis(i, j, j2))
                    else:
                        axis_mid = Vector((0, mid.y, mid.z))
                    out = mid - axis_mid
                    if n.dot(out) >= 0:
                        self.add_face([a, b, c, d], uvs, mat)
                    else:
                        self.add_face([a, d, c, b], [uvs[0], uvs[3], uvs[2], uvs[1]], mat)

    # ------------------------------------------------------------------ build
    def build(self, materials, collection, arm_obj):
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata([tuple(v) for v in self.verts], [], [list(f) for f in self.faces])
        mesh.update()
        for m in materials:
            mesh.materials.append(m)
        uv_layer = mesh.uv_layers.new(name="UVMap")
        for poly in mesh.polygons:
            poly.material_index = self.mats[poly.index]
            poly.use_smooth = True
        # write loop UVs
        for poly in mesh.polygons:
            uvs = self.uvs[poly.index]
            for k, li in enumerate(poly.loop_indices):
                uv_layer.data[li].uv = uvs[k]
        mesh.update()
        obj = bpy.data.objects.new(self.name, mesh)
        collection.objects.link(obj)

        # vertex groups
        group_names = sorted({b for w in self.weights for b in w})
        groups = {b: obj.vertex_groups.new(name=b) for b in group_names}
        for vi, w in enumerate(self.weights):
            tot = sum(w.values())
            if tot <= 0:
                raise RuntimeError(f"unweighted vertex {vi} in {self.name}")
            for b, val in w.items():
                if val > 1e-6:
                    groups[b].add([vi], val / tot, "REPLACE")

        obj.parent = arm_obj
        mod = obj.modifiers.new("Armature", "ARMATURE")
        mod.object = arm_obj
        mod.use_vertex_groups = True
        return obj


def _avg_weights(weights):
    if isinstance(weights, dict):
        weights = [weights]
    out = {}
    n = max(1, len(weights))
    for w in weights:
        for k, v in w.items():
            out[k] = out.get(k, 0.0) + v / n
    return out


# ============================================================================
#  torso / neck
# ============================================================================
TORSO_PROFILE = [
    # z, rx, ry, cy
    (0.900, 0.146, 0.102, 0.014),
    (0.950, 0.158, 0.108, 0.012),
    (0.990, 0.154, 0.106, 0.010),
    (1.030, 0.142, 0.100, 0.006),
    (1.070, 0.136, 0.096, 0.003),
    (1.110, 0.133, 0.095, 0.001),
    (1.160, 0.136, 0.098, 0.000),
    (1.210, 0.144, 0.103, -0.002),
    (1.270, 0.156, 0.110, -0.004),
    (1.320, 0.170, 0.119, -0.006),
    (1.370, 0.182, 0.126, -0.007),
    (1.415, 0.188, 0.128, -0.006),
    (1.455, 0.190, 0.124, -0.003),
    (1.485, 0.184, 0.116, 0.000),
    (1.510, 0.160, 0.104, 0.004),
    (1.530, 0.126, 0.091, 0.007),
    (1.545, 0.090, 0.077, 0.009),
    (1.558, 0.069, 0.066, 0.010),
]

TORSO_WEIGHT_ZONES = [
    (1.075, 0.035, "hips", "spine"),
    (1.230, 0.050, "spine", "spine1"),
    (1.370, 0.050, "spine1", "chest"),
    (1.520, 0.032, "chest", "neck"),
    (1.585, 0.025, "neck", "head"),
]


def torso_at(z):
    return interp_table(TORSO_PROFILE, z)


def torso_weights(z):
    return chain_weights_ascend(z, {"hips": 1.0}, TORSO_WEIGHT_ZONES)


def make_ring_z(center, rx, ry, sides, phase=0.0):
    th = np.linspace(0, 2 * np.pi, sides, endpoint=False) + phase
    cx, cy, cz = center
    return np.stack([cx + rx * np.sin(th), cy - ry * np.cos(th), np.full_like(th, cz)], axis=1)


def add_torso(mb):
    sides = 36
    zs = np.linspace(0.90, 1.558, 30)
    rings = []
    weights = []
    for z in zs:
        rx, ry, cy = torso_at(z)
        # subtle front chest fullness (hidden by tank) & back flattening
        rings.append(make_ring_z((0, cy, z), rx, ry, sides))
        # superellipse-ish torso: push the sides slightly squarer
        th = np.linspace(0, 2 * np.pi, sides, endpoint=False)
        rings[-1][:, 0] += 0.006 * np.sign(np.sin(th)) * np.abs(np.sin(th)) ** 3
        weights.append(torso_weights(z))
    v = (zs - 0.90) / 0.33
    mb.add_loft(rings, weights, mat=0, u_rep=2.0, v_values=v, cap_start=True, cap_end=True)


def add_neck(mb):
    sides = 24
    prof = [
        (1.505, 0.070, 0.068, 0.010),
        (1.525, 0.065, 0.064, 0.009),
        (1.550, 0.061, 0.061, 0.008),
        (1.580, 0.060, 0.061, 0.006),
        (1.610, 0.061, 0.062, 0.004),
        (1.640, 0.062, 0.064, 0.002),
    ]
    zs = [r[0] for r in prof]
    rings, weights = [], []
    for z in zs:
        rx, ry, cy = interp_table(prof, z)
        rings.append(make_ring_z((0, cy, z), rx, ry, sides))
        weights.append(chain_weights_ascend(
            z, {"chest": 1.0},
            [(1.525, 0.032, "chest", "neck"), (1.590, 0.028, "neck", "head")]))
    mb.add_loft(rings, weights, mat=0, u_rep=1.0,
                v_values=[(z - 1.50) / 0.28 for z in zs], cap_start=False, cap_end=True)


# ============================================================================
#  limbs: arms, hands, fingers
# ============================================================================
def frame_axes(d, front=Vector((0, -1, 0))):
    d = Vector(d).normalized()
    e2 = front - d * front.dot(d)
    if e2.length < 1e-4:
        e2 = Vector((1, 0, 0)) - d * d.x
    e2.normalize()
    e1 = e2.cross(d).normalized()
    return e1, e2, d


def elliptical_ring(center, rx, ry, d, sides, front=Vector((0, -1, 0))):
    e1, e2, d = frame_axes(d, front)
    th = np.linspace(0, 2 * np.pi, sides, endpoint=False)
    c = Vector(center)
    return np.array([c + e1 * (rx * math.sin(t)) + e2 * (ry * math.cos(t)) for t in th])


def arm_weights(s, L1, L2, sfx):
    sh, up, fo, ha = f"shoulder.{sfx}", f"upper_arm.{sfx}", f"forearm.{sfx}", f"hand.{sfx}"
    w = {sh: 0.55, up: 0.45}
    t = smoothstep((s + 0.03) / 0.06)
    moved = w[sh] * t
    w[sh] -= moved
    w[up] += moved
    # upper arm -> forearm at elbow
    t = smoothstep((s - (L1 - 0.05)) / 0.10)
    moved = w[up] * t
    w[up] -= moved
    w[fo] = w.get(fo, 0.0) + moved
    # forearm -> hand at wrist (transition centred on the wrist joint)
    t = smoothstep((s - (L1 + L2 - 0.038)) / 0.076)
    moved = w[fo] * t
    w[fo] -= moved
    w[ha] = w.get(ha, 0.0) + moved
    w = {k: v for k, v in w.items() if v > 1e-5}
    tot = sum(w.values())
    return {k: v * (1.0 / tot) for k, v in w.items()}


def add_arm(mb, sfx, mat=1):
    J = JOINTS[sfx]
    S, E, W, du, df = J["S"], J["E"], J["W"], J["du"], J["df"]
    L1 = (E - S).length
    L2 = (W - E).length
    sides = 22
    # (t, rx, ry)
    upper_prof = [
        (-0.040, 0.030, 0.034), (-0.020, 0.046, 0.050),
        (0.00, 0.055, 0.057), (0.10, 0.061, 0.063), (0.25, 0.059, 0.063),
        (0.45, 0.054, 0.060), (0.65, 0.050, 0.056), (0.82, 0.045, 0.050),
        (0.95, 0.042, 0.046),
    ]
    fore_prof = [
        (0.12, 0.047, 0.051), (0.30, 0.049, 0.054), (0.50, 0.044, 0.049),
        (0.70, 0.037, 0.042), (0.85, 0.029, 0.035), (1.00, 0.0225, 0.030),
    ]
    samples = []
    for t, rx, ry in upper_prof:
        samples.append({"c": S + du * (t * L1), "d": du, "rx": rx, "ry": ry, "s": t * L1})
    # elbow ring with averaged direction
    samples.append({"c": E, "d": (du + df).normalized(), "rx": 0.043, "ry": 0.047, "s": L1})
    for t, rx, ry in fore_prof:
        samples.append({"c": E + df * (t * L2), "d": df, "rx": rx, "ry": ry, "s": L1 + t * L2})
    rings, ws, vs = [], [], []
    for sm in samples:
        rings.append(elliptical_ring(sm["c"], sm["rx"], sm["ry"], sm["d"], sides))
        ws.append(arm_weights(sm["s"], L1, L2, sfx))
        vs.append(sm["s"] / 0.40)
    mb.add_loft(rings, ws, mat=mat, u_rep=1.0, v_values=vs, cap_start=True, cap_end=True)


def add_hand(mb, sfx, mat=2):
    J = JOINTS[sfx]
    W, K, D_h, e_front, e_out = J["W"], J["K"], J["D_h"], J["e_front"], J["e_out"]
    sides = 18
    # palm as a flattened loft
    palm = [
        (-0.034, 0.020, 0.028), (-0.020, 0.023, 0.031), (0.000, 0.0245, 0.032),
        (0.020, 0.024, 0.037), (0.045, 0.023, 0.041), (0.070, 0.021, 0.044),
        (0.088, 0.018, 0.044), (0.100, 0.013, 0.038), (0.106, 0.006, 0.026),
    ]
    rings, ws, vs = [], [], []
    for s, rx, ry in palm:
        c = W + D_h * s
        rings.append(elliptical_ring(c, rx, ry, D_h, sides, front=e_front))
        t = smoothstep((s + 0.036) / 0.072)
        ws.append({f"forearm.{sfx}": 1.0 - t, f"hand.{sfx}": t})
        vs.append((s + 0.04) / 0.16)
    mb.add_loft(rings, ws, mat=mat, u_rep=1.0, v_values=vs, cap_start=True, cap_end=True)

    # fingers
    for f in J["fingers"]:
        joints = f["joints"]
        dirs = f["dirs"]
        lens = f["lens"]
        r0 = f["rad"]
        is_thumb = f["kind"] == "thumb"
        name = f["name"]
        # build centerline rings
        centers, ring_dirs, ts, radii, wts = [], [], [], [], []
        cum = 0.0
        total = sum(lens)
        # distance fractions for the three phalanges
        for ph in range(3):
            d_prev = dirs[ph - 1] if ph > 0 else dirs[ph]
            d_cur = dirs[ph]
            p0, p1 = joints[ph], joints[ph + 1]
            if ph == 0:
                centers.append(p0.copy()); ring_dirs.append(d_cur.copy())
                q = 0.0
            else:
                # smooth joint ring
                centers.append(p0.copy())
                ring_dirs.append((d_prev + d_cur).normalized())
                q = cum / total
            radii.append(r0 * (1.0 - 0.20 * q))
            ts.append(cum)
            wb1 = f"{name}.{ph + 1:02d}.{sfx}"
            if ph == 0:
                wts.append({f"hand.{sfx}": 0.25, wb1: 0.75})
            else:
                wb0 = f"{name}.{ph:02d}.{sfx}"
                wts.append({wb0: 0.5, wb1: 0.5})
            # mid ring
            mid = (p0 + p1) * 0.5
            centers.append(mid.copy()); ring_dirs.append(d_cur.copy())
            qm = (cum + lens[ph] * 0.5) / total
            radii.append(r0 * (1.0 - 0.20 * qm) * (1.0 - 0.02 * (ph + 1)))
            ts.append(cum + lens[ph] * 0.5)
            wts.append({wb1: 1.0})
            cum += lens[ph]
        # tip ring + cap
        last_w = f"{name}.03.{sfx}"
        tipc = joints[3] - dirs[2] * (0.002)
        centers.append(tipc); ring_dirs.append(dirs[2].copy())
        radii.append(r0 * 0.62); ts.append(cum); wts.append({last_w: 1.0})
        # slightly rounder fingertip ring
        rings = []
        for c, d, r in zip(centers, ring_dirs, radii):
            rings.append(elliptical_ring(c, r, r * 0.94, d, 10, front=e_front))
        vv = [t / 0.06 for t in ts]
        mb.add_loft(rings, wts, mat=mat, u_rep=1.0, v_values=vv, cap_start=True, cap_end=True)


def add_deltoid(mb, sfx, mat=1):
    """Rounded deltoid cap that visually merges the arm tube with the torso."""
    J = JOINTS[sfx]
    sx = 1.0 if sfx == "L" else -1.0
    S = J["S"]
    cx, cy, cz = S.x + sx * 0.001, S.y + 0.002, S.z + 0.010
    rings, ws, vs = [], [], []
    nlat = 14
    sides = 20
    for i in range(nlat):
        ph = lerp(-math.pi / 2 * 0.97, math.pi / 2 * 0.97, i / (nlat - 1))
        sp = math.sin(ph)
        cp = max(0.02, math.cos(ph)) ** 0.86
        z = cz + sp * (0.118 if sp < 0 else 0.038)
        rx = 0.056 * cp
        ry = 0.066 * cp
        # slight front/back fullness of the shoulder muscle
        ring = make_ring_z((cx, cy, z), rx, ry, sides)
        rings.append(ring)
        ws.append({f"upper_arm.{sfx}": 0.82, f"shoulder.{sfx}": 0.18})
        vs.append((i / (nlat - 1)) * 0.28 + 0.2)
    mb.add_loft(rings, ws, mat=mat, u_rep=1.0, v_values=vs, cap_start=True, cap_end=True)


# ============================================================================
#  legs and feet
# ============================================================================
def leg_weights(z, sfx):
    # z descends from hip to ankle
    w = {"hips": 1.0}
    for joint, band, upper, lower in [
        (0.965, 0.040, "hips", f"thigh.{sfx}"),
        (0.515, 0.055, f"thigh.{sfx}", f"shin.{sfx}"),
        (0.095, 0.040, f"shin.{sfx}", f"foot.{sfx}"),
    ]:
        t = smoothstep(((joint + band) - z) / (2.0 * band))
        moved = w.get(upper, 0.0) * t
        if moved:
            w[upper] = w.get(upper, 0.0) - moved
            w[lower] = w.get(lower, 0.0) + moved
    w = {k: v for k, v in w.items() if v > 1e-5}
    tot = sum(w.values())
    return {k: v / tot for k, v in w.items()}


def add_leg(mb, sfx, mat=1):
    J = JOINTS[sfx]
    H, Kn, A = J["H"], J["Kn"], J["A"]
    du = (Kn - H).normalized()
    df = (A - Kn).normalized()
    L1 = (Kn - H).length
    L2 = (A - Kn).length
    sides = 26
    upper_prof = [
        (0.00, 0.074, 0.088), (0.12, 0.076, 0.090), (0.28, 0.075, 0.088),
        (0.45, 0.070, 0.082), (0.62, 0.064, 0.075), (0.78, 0.057, 0.066),
        (0.90, 0.053, 0.060), (0.97, 0.052, 0.058),
    ]
    lower_prof = [
        (0.08, 0.053, 0.059), (0.18, 0.056, 0.064), (0.32, 0.060, 0.068),
        (0.48, 0.053, 0.060), (0.64, 0.043, 0.050), (0.80, 0.035, 0.042),
        (0.92, 0.029, 0.036), (1.00, 0.026, 0.034),
    ]
    samples = []
    for t, rx, ry in upper_prof:
        samples.append({"c": H + du * (t * L1), "d": du, "rx": rx, "ry": ry, "s": t * L1})
    samples.append({"c": Kn, "d": (du + df).normalized(), "rx": 0.052, "ry": 0.057, "s": L1})
    for t, rx, ry in lower_prof:
        samples.append({"c": Kn + df * (t * L2), "d": df, "rx": rx, "ry": ry, "s": L1 + t * L2})
    rings, ws, vs = [], [], []
    for sm in samples:
        rings.append(elliptical_ring(sm["c"], sm["rx"], sm["ry"], sm["d"], sides))
        # weights keyed on z for simplicity
        z = sm["c"].z
        ws.append(leg_weights(z, sfx))
        vs.append(sm["s"] / 0.42)
    mb.add_loft(rings, ws, mat=mat, u_rep=1.0, v_values=vs, cap_start=True, cap_end=True)


def add_foot(mb, sfx, mat=2):
    J = JOINTS[sfx]
    A, F, O = J["A"], J["F"], J["O"]
    base = Vector((A.x, A.y, 0.0))
    sides = 22
    foot_prof = [
        # s, half width, half height, center z
        (-0.086, 0.010, 0.010, 0.018),
        (-0.078, 0.026, 0.020, 0.028),
        (-0.058, 0.031, 0.030, 0.038),
        (-0.030, 0.035, 0.041, 0.048),
        (-0.002, 0.039, 0.047, 0.052),
        (0.025, 0.043, 0.044, 0.049),
        (0.055, 0.048, 0.036, 0.041),
        (0.085, 0.052, 0.030, 0.035),
        (0.112, 0.054, 0.025, 0.030),
        (0.132, 0.052, 0.020, 0.025),
        (0.142, 0.041, 0.014, 0.019),
    ]

    def ring(s, w, hh, zc, scale=1.0):
        th = np.linspace(0, 2 * np.pi, sides, endpoint=False)
        p = base + F * s
        return np.array([p + O * (w * scale * math.sin(t)) + UP * (zc - hh * scale * math.cos(t))
                         for t in th])

    rings, ws, vs = [], [], []
    for s, w, hh, zc in foot_prof:
        rings.append(ring(s, w, hh, zc))
        ws.append({f"foot.{sfx}": 1.0})
        vs.append((s + 0.09) / 0.16)
    mb.add_loft(rings, ws, mat=mat, u_rep=1.0, v_values=vs, cap_start=True, cap_end=True)

    # toes: (lateral offset, base s, length, half width, half height, z centre, fan)
    toes = [
        (-0.036, 0.128, 0.070, 0.0145, 0.0155, 0.026, -0.025),
        (-0.013, 0.132, 0.064, 0.0115, 0.0125, 0.023, 0.000),
        (0.007, 0.130, 0.058, 0.0108, 0.0115, 0.021, 0.025),
        (0.025, 0.126, 0.050, 0.0100, 0.0105, 0.019, 0.055),
        (0.041, 0.120, 0.040, 0.0090, 0.0095, 0.017, 0.095),
    ]
    for off, s0, ln, w, hh, zc, fan in toes:
        dt = (F + O * fan).normalized()
        tprof = [(0.0, 0.92), (0.25, 1.0), (0.55, 0.95), (0.80, 0.85), (0.94, 0.66), (1.0, 0.34)]
        trings, tws, tvs = [], [], []
        for t, sc in tprof:
            c = base + F * (s0 + t * ln) + O * (off + fan * ln * t * 0.4)
            c.z = zc + 0.003 * t
            th = np.linspace(0, 2 * np.pi, 12, endpoint=False)
            # cross-section perpendicular to toe direction (local lateral O, up Z)
            trings.append(np.array([c + O * (w * sc * math.sin(a)) + UP * (-hh * sc * math.cos(a))
                                    for a in th]))
            tws.append({f"toe.{sfx}": 1.0})
            tvs.append(t * ln / 0.10)
        mb.add_loft(trings, tws, mat=mat, u_rep=1.0, v_values=tvs, cap_start=True, cap_end=True)


def build_fused_body(collection, arm_obj, mat_body, mat_limb, mat_hands, mat_face,
                     voxel=0.0050, target_tris=9600):
    """Fuse torso, neck, arms, deltoids and legs into one organic skin mesh.

    The source volumes are voxel-unioned, softened, decimated, and then receive
    UVs + skin weights from the original parametric source via Data Transfer.
    Hands, feet and the back-of-head shell remain a separate skinned mesh.
    """
    core = MeshBuilder("Mateo_Body")
    add_torso(core)
    add_neck(core)
    for sfx, sx in (("L", 1.0), ("R", -1.0)):
        add_arm(core, sfx, mat=1)
        add_deltoid(core, sfx, mat=1)
        add_leg(core, sfx, mat=1)
    src = core.build([mat_body, mat_limb], collection, arm_obj)

    # rest-pose source copy for UV + weight transfer
    helper = bpy.data.objects.new("Body_Source_Helper", src.data.copy())
    collection.objects.link(helper)
    helper.hide_render = True
    helper.hide_viewport = True
    for m in list(helper.modifiers):
        helper.modifiers.remove(m)

    for m in list(src.modifiers):
        src.modifiers.remove(m)
    bpy.ops.object.select_all(action="DESELECT")
    src.select_set(True)
    bpy.context.view_layer.objects.active = src

    rem = src.modifiers.new("VoxelUnion", "REMESH")
    rem.mode = "VOXEL"
    rem.voxel_size = voxel
    rem.adaptivity = 0.0
    rem.use_smooth_shade = True
    bpy.ops.object.modifier_apply(modifier=rem.name)
    n_rem = len(src.data.polygons)

    sm = src.modifiers.new("Soften", "SMOOTH")
    sm.factor = 0.55
    sm.iterations = 2
    bpy.ops.object.modifier_apply(modifier=sm.name)

    tris = sum(len(p.vertices) - 2 for p in src.data.polygons)
    dec = src.modifiers.new("GameReady", "DECIMATE")
    dec.decimate_type = "COLLAPSE"
    dec.ratio = min(1.0, (target_tris * 1.02) / max(1, tris))
    dec.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier=dec.name)
    print(f"[body] remesh polys={n_rem} -> tris={tris} -> {len(src.data.polygons)}")

    # destination needs matching material slots, a UV layer and named groups
    src.data.materials.clear()
    src.data.materials.append(mat_body)
    src.data.materials.append(mat_limb)
    while src.data.uv_layers:
        src.data.uv_layers.remove(src.data.uv_layers[0])
    src.data.uv_layers.new(name="UVMap")
    while src.vertex_groups:
        src.vertex_groups.remove(src.vertex_groups[0])
    for g in helper.vertex_groups:
        src.vertex_groups.new(name=g.name)

    dt = src.modifiers.new("SourceDataTransfer", "DATA_TRANSFER")
    dt.object = helper
    dt.use_vert_data = True
    dt.data_types_verts = {"VGROUP_WEIGHTS"}
    dt.vert_mapping = "POLYINTERP_NEAREST"
    dt.layers_vgroup_select_src = "ALL"
    dt.layers_vgroup_select_dst = "NAME"
    dt.use_loop_data = False
    dt.mix_mode = "REPLACE"
    dt.mix_factor = 1.0
    bpy.ops.object.modifier_apply(modifier=dt.name)

    # analytic material split: torso/neck = body skin, arms/legs = hairy limb skin
    mesh = src.data
    mesh.materials.clear()
    mesh.materials.append(mat_body)
    mesh.materials.append(mat_limb)
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.update()
    for p in mesh.polygons:
        c = p.center
        is_limb = (c.z < 0.995) or (abs(c.x) > 0.158 and c.z > 1.10)
        p.material_index = 1 if is_limb else 0
    mesh.update()
    # seamless periodic box-projected UVs for the tileable skin textures (no UV seams/stretching)
    uv_layer = mesh.uv_layers.active
    scale = 1.0 / 0.36
    for p in mesh.polygons:
        n = p.normal
        ax = max(range(3), key=lambda k: abs(n[k]))
        for li in p.loop_indices:
            v = mesh.vertices[mesh.loops[li].vertex_index].co
            if ax == 0:
                uv = (v.y * scale + 3.7, v.z * scale + 1.9)
            elif ax == 1:
                uv = (v.x * scale + 3.7, v.z * scale + 1.9)
            else:
                uv = (v.x * scale + 3.7, v.y * scale + 1.9)
            uv_layer.data[li].uv = uv

    # smooth transferred weights over the fused topology (softens shoulder / armpit deformation)
    n_v = len(mesh.vertices)
    n_g = len(src.vertex_groups)
    W = np.zeros((n_v, n_g), dtype=np.float64)
    for v in mesh.vertices:
        for g in v.groups:
            W[v.index, g.group] = g.weight
    nbrs = [[] for _ in range(n_v)]
    for e in mesh.edges:
        a, b = e.vertices
        nbrs[a].append(b)
        nbrs[b].append(a)
    for _ in range(2):
        W2 = W.copy()
        for i in range(n_v):
            if nbrs[i]:
                W2[i] = 0.52 * W[i] + 0.48 * W[nbrs[i]].mean(axis=0)
        W = W2
    # keep the four strongest influences and normalise
    for i in range(n_v):
        row = W[i]
        if row.max() <= 0:
            continue
        keep = np.argsort(row)[-4:]
        mask = np.zeros(n_g, dtype=bool)
        mask[keep] = True
        row[~mask] = 0.0
        row[row < 0.01] = 0.0
        total = row.sum()
        if total > 0:
            row /= total
    # write smoothed weights back (re-create groups in the same order)
    names = [g.name for g in src.vertex_groups]
    while src.vertex_groups:
        src.vertex_groups.remove(src.vertex_groups[0])
    groups = [src.vertex_groups.new(name=nm) for nm in names]
    bad = 0
    for i in range(n_v):
        row = W[i]
        s = row.sum()
        if s <= 0:
            bad += 1
            continue
        for gi in np.nonzero(row > 1e-5)[0]:
            groups[int(gi)].add([i], float(row[gi] / s), "REPLACE")
    if bad:
        print(f"[body] WARNING: {bad} fused vertices without weights")

    mod = src.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_obj
    src.parent = arm_obj
    bpy.data.objects.remove(helper, do_unlink=True)

    # remaining parts: hands, feet and the back-of-head skin shell
    ext = MeshBuilder("Mateo_Extremities")
    for sfx in ("L", "R"):
        add_hand(ext, sfx, mat=2)
        add_foot(ext, sfx, mat=2)
    add_head_back(ext, mat=0)
    ext_obj = ext.build([mat_body, mat_limb, mat_hands], collection, arm_obj)
    return src, ext_obj


# ============================================================================
#  head (master face front) + hair cap + curls
# ============================================================================
HEAD_RX = [
    (1.570, 0.008), (1.574, 0.020), (1.580, 0.030), (1.590, 0.044),
    (1.606, 0.056), (1.626, 0.067), (1.650, 0.075), (1.675, 0.080),
    (1.7045, 0.085), (1.735, 0.090), (1.765, 0.095), (1.795, 0.097),
    (1.822, 0.094), (1.842, 0.078), (1.855, 0.050), (1.862, 0.012),
]
HEAD_DF = [
    (1.570, 0.070), (1.580, 0.086), (1.600, 0.092), (1.630, 0.097),
    (1.660, 0.100), (1.7045, 0.100), (1.735, 0.101), (1.765, 0.099),
    (1.795, 0.096), (1.822, 0.092), (1.842, 0.080), (1.855, 0.060), (1.862, 0.030),
]
HEAD_DB = [
    (1.590, 0.050), (1.610, 0.070), (1.640, 0.088), (1.680, 0.100),
    (1.720, 0.105), (1.760, 0.108), (1.800, 0.108), (1.825, 0.103),
    (1.845, 0.090), (1.858, 0.066), (1.866, 0.025),
]
HEAD_CY = 0.012


def face_relief(x, z):
    r = 0.0
    r += 0.0205 * gauss(x, 0.0, 0.016) * gauss(z, 1.661, 0.026)       # nose tip
    r += 0.0080 * gauss(x, 0.0, 0.010) * gauss(z, 1.690, 0.032)       # bridge
    r += 0.0048 * gauss(abs(x), 0.034, 0.022) * gauss(z, 1.729, 0.010)  # brow ridge
    r += -0.0042 * gauss(abs(x), 0.034, 0.018) * gauss(z, 1.704, 0.012) # eye socket
    r += 0.0032 * gauss(abs(x), 0.052, 0.025) * gauss(z, 1.663, 0.022)  # cheekbones
    r += 0.0040 * gauss(x, 0.0, 0.028) * gauss(z, 1.623, 0.010)       # lips
    r += 0.0055 * gauss(x, 0.0, 0.022) * gauss(z, 1.588, 0.014)       # chin
    r += 0.0018 * gauss(x, 0.0, 0.050) * gauss(z, 1.765, 0.030)       # forehead
    return r


def add_face(mb):
    sides = 39  # front half theta -pi/2 .. +pi/2
    thetas = np.linspace(-np.pi / 2, np.pi / 2, sides)
    zs = np.linspace(1.570, 1.862, 36)
    P = np.zeros((len(zs), sides, 3))
    UV = np.zeros((len(zs), sides, 2))
    W = [[{"head": 1.0} for _ in range(sides)] for _ in range(len(zs))]
    for i, z in enumerate(zs):
        (rx,) = interp_table(HEAD_RX, z)
        (df,) = interp_table(HEAD_DF, z)
        for j, th in enumerate(thetas):
            x = rx * math.sin(th)
            c = max(0.0, math.cos(th))
            y = HEAD_CY - df * c
            rel = face_relief(x, z) * (c ** 1.3)
            y -= rel
            P[i, j] = (x, y, z)
            px = FACE_CX_PX + x / FACE_SCALE
            py = FACE_CHIN_PX - (z - FACE_CHIN_Z) / FACE_SCALE
            UV[i, j] = (px / 1024.0, 1.0 - py / 1024.0)

    def outward(i, j, j2):
        mid = (Vector(P[i, j]) + Vector(P[i, j2]) + Vector(P[i + 1, j]) + Vector(P[i + 1, j2])) / 4
        zmid = (zs[i] + zs[i + 1]) * 0.5
        return Vector((mid.x, mid.y - HEAD_CY, (mid.z - zmid) * 0.2)) * Vector((1, 1, 1)) + Vector((0, -0.01, 0))

    mb.add_grid(P, UV, W, mat=0, flip_hint=outward)


def add_head_back(mb, mat=0):
    """Closes the skull behind the projected face so side/back views are solid."""
    cols = 35
    rows = 34
    a_s = np.linspace(math.pi / 2, 3 * math.pi / 2, cols)
    z_s = np.linspace(1.572, 1.862, rows)
    P = np.zeros((rows, cols, 3))
    UV = np.zeros((rows, cols, 2))
    W = [[{"head": 1.0} for _ in range(cols)] for _ in range(rows)]
    db_table = [(1.570, 0.030), (1.580, 0.042)] + list(HEAD_DB)
    for i, z in enumerate(z_s):
        rx = interp_table(HEAD_RX, z)[0]
        db = interp_table(db_table, z)[0]
        for j, a in enumerate(a_s):
            x = rx * math.sin(a)
            y = HEAD_CY + db * (-math.cos(a))
            # occipital fullness
            y -= 0.006 * max(0.0, -math.cos(a)) * gauss(z, 1.77, 0.04)
            P[i, j] = (x, y, z)
            UV[i, j] = ((a - math.pi / 2) / math.pi * 2.0, (z - 1.57) / 0.30 * 0.7)

    def outward(i, j, j2):
        mid = (Vector(P[i, j]) + Vector(P[i, j2]) + Vector(P[i + 1, j]) + Vector(P[i + 1, j2])) / 4
        return Vector((mid.x, mid.y - HEAD_CY, (mid.z - 1.74) * 0.5))

    mb.add_grid(P, UV, W, mat=mat, flip_hint=outward)


def add_ear(mb, sfx, mat=2):
    sx = 1.0 if sfx == "L" else -1.0
    zs = np.linspace(-1.0, 1.0, 11)
    rings, ws, vs = [], [], []
    for u in zs:
        c = max(0.03, 1.0 - u * u) ** 0.55
        cz = 1.700 + u * 0.031
        cx = sx * (0.0865 + 0.0065 * c)
        cy = 0.010 + 0.004 * u
        th = np.linspace(0, 2 * np.pi, 14, endpoint=False)
        # ear is a flattened vertical lobe, slightly wider at the top
        rx = 0.0105 * c
        ry = 0.0170 * c * (0.9 + 0.12 * u)
        # shift centre outward toward the back so the ear protrudes from the skull side
        ring = np.stack([cx + sx * rx * (np.cos(th) * 0.6 + 0.4), cy + ry * np.sin(th),
                         np.full_like(th, cz)], axis=1)
        rings.append(ring)
        ws.append({"head": 1.0})
        vs.append((u + 1) * 0.5 * 0.25 + 0.1)
    mb.add_loft(rings, ws, mat=mat, u_rep=1.0, v_values=vs, cap_start=True, cap_end=True)


def hair_scalp_point(a, z):
    rx = interp_table(HEAD_RX, z)[0] + 0.011
    df = interp_table(HEAD_DF, z)[0] + 0.009
    xs = math.sin(a)
    c = math.cos(a)
    if c >= 0:
        db = interp_table(HEAD_DF, z)[0] + 0.012
        y = HEAD_CY - (df) * c
    else:
        (dbv,) = interp_table(HEAD_DB, z)
        y = HEAD_CY + (dbv + 0.014) * (-c)
    return Vector((rx * xs, y, z))


def hair_bottom_z(a):
    aa = abs(((a + math.pi) % (2 * math.pi)) - math.pi)
    anchors = [(0.00, 1.795), (0.50, 1.790), (0.90, 1.774), (1.20, 1.742),
               (1.57, 1.715), (1.95, 1.670), (2.45, 1.625), (3.142, 1.600)]
    return float(np.interp(aa, [x[0] for x in anchors], [x[1] for x in anchors]))


def add_hair_cap(mb):
    cols = 48
    rows = 14
    a_s = np.linspace(-math.pi, math.pi, cols, endpoint=False)
    z_top = 1.866
    P = np.zeros((rows, cols, 3))
    UV = np.zeros((rows, cols, 2))
    W = [[{"head": 1.0} for _ in range(cols)] for _ in range(rows)]
    for i in range(rows):
        t = i / (rows - 1)
        for j, a in enumerate(a_s):
            zb = hair_bottom_z(a)
            z = zb + (z_top - zb) * (t ** 0.92)
            p = hair_scalp_point(a, z)
            # cap slightly inside the curl halo
            if t > 0.88:
                k = (t - 0.88) / 0.12
                p.z = lerp(p.z, 1.872, k)
            P[i, j] = p
            UV[i, j] = ((a + math.pi) / (2 * math.pi) * 3.0, 0.3 + t * 1.6)

    def outward(i, j, j2):
        mid = (Vector(P[i, j]) + Vector(P[i, j2]) + Vector(P[i + 1, j]) + Vector(P[i + 1, j2])) / 4
        return Vector((mid.x, mid.y - HEAD_CY, (mid.z - 1.75) * 0.6))

    mb.add_grid(P, UV, W, mat=0, closed_u=True, flip_hint=outward)


def add_curl(mb, anchor_a, anchor_z, R, turns, direction, bulge, thick, phase, squash=0.86,
             drift=0.0, mat=0, lift=0.0, tilt=0.0, wobble=0.0):
    """One wavy curly clump (tapered tube arc) anchored on the scalp."""
    C = hair_scalp_point(anchor_a, anchor_z)
    eps = 0.012
    p_a1 = hair_scalp_point(anchor_a + eps, anchor_z)
    p_a0 = hair_scalp_point(anchor_a - eps, anchor_z)
    zz1 = min(1.852, anchor_z + 0.006)
    zz0 = max(hair_bottom_z(anchor_a) + 0.004, anchor_z - 0.006)
    p_z1 = hair_scalp_point(anchor_a, zz1)
    p_z0 = hair_scalp_point(anchor_a, zz0)
    T_a = (p_a1 - p_a0).normalized()
    T_z = (p_z1 - p_z0).normalized()
    N = T_a.cross(T_z)
    if N.dot(C - Vector((0, HEAD_CY, 1.74))) < 0:
        N = -N
    N.normalize()
    if abs(tilt) > 1e-5:
        q = Quaternion(T_z, tilt)
        T_a = (q @ T_a).normalized()
    T_z = N.cross(T_a).normalized()
    T_a = T_z.cross(N).normalized()

    nsegs = 10
    centers, radii = [], []
    for k in range(nsegs):
        t = k / (nsegs - 1)
        phi = phase + direction * 2.0 * math.pi * turns * t
        rr = R * (1.0 - 0.14 * t + wobble * math.sin(phi * 1.7 + 0.8))
        offset = (T_a * (rr * math.cos(phi)) +
                  T_z * (squash * rr * math.sin(phi)) +
                  T_a * (drift * (t - 0.5)))
        off_n = (thick * 0.62 + lift + bulge * math.sin(math.pi * t) ** 0.80 +
                 0.0022 * math.sin(phi * 2.0 + 1.3))
        centers.append(C + offset + N * off_n)
        radii.append(thick * (0.42 + 0.62 * (math.sin(math.pi * clamp(t * 0.92 + 0.04)) ** 0.42)))
    rings = []
    for k, (c, r) in enumerate(zip(centers, radii)):
        if k == 0:
            tang = centers[1] - centers[0]
        elif k == nsegs - 1:
            tang = centers[-1] - centers[-2]
        else:
            tang = centers[k + 1] - centers[k - 1]
        tang.normalize()
        e1 = (N - tang * N.dot(tang))
        if e1.length < 1e-4:
            e1 = Vector((1, 0, 0))
        e1.normalize()
        e2 = tang.cross(e1).normalized()
        sides = 6
        th = np.linspace(0, 2 * np.pi, sides, endpoint=False)
        rings.append(np.array([c + e1 * (r * math.cos(t)) + e2 * (r * 0.86 * math.sin(t)) for t in th]))
    ws = [{"head": 1.0}] * nsegs
    vs = [k / (nsegs - 1) * 1.3 for k in range(nsegs)]
    mb.add_loft(rings, ws, mat=mat, u_rep=1.0, v_values=vs, cap_start=True, cap_end=True)


def add_hair_curls(mb):
    r = np.random.default_rng(4242)
    curls = []

    def push(a, z, R, turns, direction, bulge, thick, phase, lift=0.0, tilt=0.0, drift=0.0, wobble=0.10):
        curls.append((a, z, R, turns, direction, bulge, thick, phase, lift, tilt, drift, wobble))

    # 1) crown layer (top, full azimuth)
    for k in range(24):
        a = -math.pi + (k + 0.5) * 2 * math.pi / 24 + r.normal(0, 0.05)
        z = 1.842 + r.normal(0, 0.006)
        push(a, z, r.uniform(0.0135, 0.0185), r.uniform(0.68, 0.98), r.choice([-1, 1]),
             r.uniform(0.009, 0.014), r.uniform(0.0066, 0.0086), r.uniform(0, 6.28),
             lift=r.uniform(0.004, 0.008), tilt=r.uniform(-0.65, 0.65), wobble=r.uniform(0.08, 0.18))
    # 2) upper cap layer
    for k in range(30):
        a = -math.pi + (k + 0.2) * 2 * math.pi / 30 + r.normal(0, 0.05)
        z = 1.820 + r.normal(0, 0.005)
        push(a, z, r.uniform(0.0125, 0.0175), r.uniform(0.62, 0.95), r.choice([-1, 1]),
             r.uniform(0.008, 0.012), r.uniform(0.0063, 0.0082), r.uniform(0, 6.28),
             lift=r.uniform(0.002, 0.005), tilt=r.uniform(-0.7, 0.7), wobble=r.uniform(0.08, 0.18))
    # 3) fringe along the forehead hairline
    for k in range(18):
        a = lerp(-1.0, 1.0, k / 17.0) + r.normal(0, 0.035)
        z = 1.800 + 0.004 * math.cos(a * 1.5) + r.normal(0, 0.003)
        push(a, z, r.uniform(0.0085, 0.0125), r.uniform(0.62, 0.95), r.choice([-1, 1]),
             r.uniform(0.006, 0.010), r.uniform(0.0050, 0.0066), r.uniform(0, 6.28),
             lift=r.uniform(0.0, 0.002), tilt=r.uniform(-0.45, 0.45), wobble=r.uniform(0.06, 0.15))
    # 4) upper sides & back band
    for k in range(32):
        a = r.uniform(-math.pi, math.pi)
        if abs(a) < 0.78:
            a = math.copysign(r.uniform(0.78, math.pi), a)
        z = r.uniform(1.785, 1.812)
        push(a, z, r.uniform(0.012, 0.017), r.uniform(0.62, 0.95), r.choice([-1, 1]),
             r.uniform(0.007, 0.012), r.uniform(0.0062, 0.0080), r.uniform(0, 6.28),
             lift=r.uniform(0.001, 0.004), tilt=r.uniform(-0.55, 0.55), wobble=r.uniform(0.08, 0.17))
    # 5) mid sides & back band
    for k in range(32):
        a = r.uniform(-math.pi, math.pi)
        if abs(a) < 0.98:
            a = math.copysign(r.uniform(0.98, math.pi), a)
        z = r.uniform(1.756, 1.792)
        push(a, z, r.uniform(0.0115, 0.016), r.uniform(0.62, 0.95), r.choice([-1, 1]),
             r.uniform(0.006, 0.011), r.uniform(0.0060, 0.0077), r.uniform(0, 6.28),
             lift=r.uniform(0.0, 0.003), tilt=r.uniform(-0.5, 0.5), wobble=r.uniform(0.08, 0.17))
    # 6) lower band
    for k in range(28):
        a = r.uniform(-math.pi, math.pi)
        if abs(a) < 1.08:
            a = math.copysign(r.uniform(1.08, math.pi), a)
        zb = hair_bottom_z(a)
        lo = zb + 0.024
        hi = min(1.762, lo + 0.046)
        if hi <= lo + 0.004:
            lo = zb + 0.010
            hi = lo + 0.032
        z = r.uniform(lo, hi)
        push(a, z, r.uniform(0.0105, 0.015), r.uniform(0.6, 0.92), r.choice([-1, 1]),
             r.uniform(0.0055, 0.0095), r.uniform(0.0057, 0.0074), r.uniform(0, 6.28),
             lift=r.uniform(0.0, 0.002), tilt=r.uniform(-0.45, 0.45), wobble=r.uniform(0.07, 0.16))
    # 7) nape
    for k in range(20):
        a = math.copysign(r.uniform(1.50, math.pi), r.choice([-1, 1]))
        zb = hair_bottom_z(a)
        z = r.uniform(zb + 0.018, zb + 0.060)
        push(a, z, r.uniform(0.0095, 0.0135), r.uniform(0.58, 0.9), r.choice([-1, 1]),
             r.uniform(0.005, 0.0085), r.uniform(0.0053, 0.0068), r.uniform(0, 6.28),
             tilt=r.uniform(-0.35, 0.35), wobble=r.uniform(0.06, 0.14))
    # 8) temple / sideburn accents
    for sx in (-1, 1):
        for k in range(5):
            push(sx * (1.09 + 0.07 * k), 1.746 - 0.008 * k + r.normal(0, 0.003),
                 r.uniform(0.0075, 0.0105), r.uniform(0.58, 0.88), r.choice([-1, 1]),
                 r.uniform(0.0045, 0.0075), r.uniform(0.0048, 0.0062), r.uniform(0, 6.28),
                 wobble=r.uniform(0.05, 0.12))
    # 9) small loose tips to break the silhouette
    for k in range(20):
        a = r.uniform(-math.pi, math.pi)
        if abs(a) < 0.85:
            a = math.copysign(r.uniform(0.85, 1.05), a)
        z = r.uniform(1.792, 1.85)
        push(a, z, r.uniform(0.0065, 0.0105), r.uniform(0.55, 0.85), r.choice([-1, 1]),
             r.uniform(0.007, 0.012), r.uniform(0.0042, 0.0058), r.uniform(0, 6.28),
             lift=r.uniform(0.005, 0.011), tilt=r.uniform(-0.8, 0.8), wobble=r.uniform(0.06, 0.14))
    # 10) central back fill
    for k in range(28):
        a = math.copysign(r.uniform(2.05, math.pi), r.choice([-1, 1]))
        zb = hair_bottom_z(a)
        lo = zb + 0.028
        hi = min(1.800, lo + 0.120)
        z = r.uniform(lo, hi)
        push(a, z, r.uniform(0.0105, 0.015), r.uniform(0.62, 0.95), r.choice([-1, 1]),
             r.uniform(0.0055, 0.010), r.uniform(0.0058, 0.0076), r.uniform(0, 6.28),
             lift=r.uniform(0.0, 0.003), tilt=r.uniform(-0.45, 0.45), wobble=r.uniform(0.07, 0.16))

    for (a, z, R, turns, direction, bulge, thick, phase, lift, tilt, drift, wobble) in curls:
        add_curl(mb, a, z, R, turns, direction, bulge, thick, phase, lift=lift, tilt=tilt,
                 drift=drift, wobble=wobble)
    return len(curls)


# ============================================================================
#  tank top
# ============================================================================
TANK_BOTTOM = 1.030
TANK_FRONT_BOTTOM = 1.466
TANK_FRONT_AIN = 0.55
_TANK_OUTER = [(TANK_FRONT_AIN, 1.541), (0.78, 1.543), (0.92, 1.533), (1.02, 1.502),
               (1.14, 1.452), (1.30, 1.413), (1.5708, 1.394)]
_TANK_BACK_OUTER = [(0.48, 1.541), (0.78, 1.543), (0.92, 1.533), (1.02, 1.502),
                    (1.14, 1.452), (1.30, 1.413), (1.5708, 1.394)]
_SMOOTH_T = np.linspace(0.0, 1.0, 201)
_SMOOTH_Y = _SMOOTH_T * _SMOOTH_T * (3.0 - 2.0 * _SMOOTH_T)


def inv_smoothstep(y):
    return float(np.interp(clamp(y), _SMOOTH_Y, _SMOOTH_T))


def tank_cutout_halfwidth(z):
    if z <= TANK_FRONT_BOTTOM or z >= 1.541:
        return 0.0
    s = (z - TANK_FRONT_BOTTOM) / (1.541 - TANK_FRONT_BOTTOM)
    a = inv_smoothstep(s) * TANK_FRONT_AIN
    rx, _, _ = torso_at(z)
    return rx * math.sin(a)


def tank_top_z(a, front=True):
    aa = abs(a)
    if front:
        if aa <= TANK_FRONT_AIN:
            return TANK_FRONT_BOTTOM + (1.541 - TANK_FRONT_BOTTOM) * smoothstep(aa / TANK_FRONT_AIN)
        return float(np.interp(aa, [p[0] for p in _TANK_OUTER], [p[1] for p in _TANK_OUTER]))
    if aa <= 0.48:
        return 1.518 + (1.541 - 1.518) * smoothstep(aa / 0.48)
    return float(np.interp(aa, [p[0] for p in _TANK_BACK_OUTER], [p[1] for p in _TANK_BACK_OUTER]))


def tank_point(a, z, front=True, offset=0.0, wrinkle=True):
    rx, ry, cy = torso_at(z)
    x = rx * math.sin(a)
    c = math.cos(a)
    y = cy + (-ry * c if front else ry * c)
    off = 0.0105 + offset
    if wrinkle:
        # gathered folds near the lower hem, diagonal drape tension (kept small vs. fabric offset)
        off += 0.0026 * math.sin(a * 6.0 + (z - 1.038) * 24.0) * math.exp(-((z - 1.085) / 0.060) ** 2)
        off += 0.0016 * math.sin(a * 4.0 - z * 19.0 + 1.2) * (0.45 + 0.55 * math.exp(-((z - 1.20) / 0.16) ** 2))
        off += 0.0009 * math.sin(a * 9.0 + z * 28.0)
        off += 0.0006 * math.sin(a * 3.0 + 0.4)
    # soft blousing where the tank settles over the shorts waistband
    off += 0.0036 * math.exp(-((z - (TANK_BOTTOM + 0.010)) / 0.032) ** 2)
    p = Vector((x, y, z))
    n = Vector((x, y - cy, 0.0))
    if n.length > 1e-5:
        n.normalize()
    return p + n * off


def tank_weights(p):
    x, y, z = p
    w = torso_weights(z)
    # straps follow the shoulders a little
    if z > 1.445 and abs(x) > 0.048:
        sfx = "L" if x > 0 else "R"
        f = clamp((z - 1.445) / 0.07) * clamp((abs(x) - 0.048) / 0.05) * 0.62
        w = {k: v * (1 - f) for k, v in w.items()}
        w[f"shoulder.{sfx}"] = w.get(f"shoulder.{sfx}", 0.0) + f
    tot = sum(w.values())
    return {k: v / tot for k, v in w.items()}


def add_tank(mb):
    cols = 49
    rows = 24
    a_s = np.linspace(-math.pi / 2, math.pi / 2, cols)
    # front panel (atlas left half)
    for front in (True, False):
        P = np.zeros((rows, cols, 3))
        UV = np.zeros((rows, cols, 2))
        W = [[None] * cols for _ in range(rows)]
        zt = np.zeros(cols)
        zb = np.zeros(cols)
        for j, a in enumerate(a_s):
            zt[j] = tank_top_z(a, front)
            zb[j] = TANK_BOTTOM + 0.0022 * math.sin(a * 5.0 + (0.0 if front else 1.1))
        for i in range(rows):
            t = i / (rows - 1)
            for j, a in enumerate(a_s):
                z = lerp(zb[j], zt[j], t)
                p = tank_point(a, z, front, offset=0.0, wrinkle=True)
                P[i, j] = p
                W[i][j] = tank_weights(p)
                u_local = (a + math.pi / 2) / math.pi  # 0..1 across panel
                if front:
                    u = 0.02 + 0.46 * u_local
                else:
                    # back panel wraps from +X side to -X side
                    u = 0.52 + 0.46 * (1.0 - u_local)
                UV[i, j] = (u, 0.02 + t * 0.96)

        def outward(i, j, j2, front=front):
            mid = (Vector(P[i, j]) + Vector(P[i, j2])) / 2
            _, _, cy = torso_at(mid.z)
            return Vector((mid.x, mid.y - cy, 0.0))

        mb.add_grid(P, UV, W, mat=0, flip_hint=outward)

    # reinforcements: neckline / armhole binding + bottom hem ribbon
    def add_ribbon(boundary_pts, inner_pts, uvs_outer, uvs_inner, outward_fn):
        n = len(boundary_pts)
        outer_i = [mb.add_vertex(Vector(p), tank_weights(Vector(p)), 0) for p in boundary_pts]
        inner_i = [mb.add_vertex(Vector(p), tank_weights(Vector(p)), 0) for p in inner_pts]
        for k in range(n - 1):
            out = outward_fn(Vector(boundary_pts[k]), k)
            mb.add_quad([outer_i[k], outer_i[k + 1], inner_i[k + 1], inner_i[k]],
                        [uvs_outer[k], uvs_outer[k + 1], uvs_inner[k + 1], uvs_inner[k]], out, 0)

    def boundary_loop():
        pts_out, pts_in, uo, ui = [], [], [], []
        # top loop: front panel left->right, then back panel (left->right in world)
        for front_pass in (True, False):
            a_iter = a_s if front_pass else a_s[::-1]
            for jj, a in enumerate(a_iter):
                if not front_pass:
                    pass
                zt = tank_top_z(a, front_pass)
                p0 = tank_point(a, zt - 0.0015, front_pass, offset=0.0035, wrinkle=True)
                p1 = tank_point(a, zt - 0.0105, front_pass, offset=0.0028, wrinkle=True)
                pts_out.append(p0)
                pts_in.append(p1)
                u_local = (a + math.pi / 2) / math.pi
                if front_pass:
                    u = 0.02 + 0.46 * u_local
                else:
                    u = 0.52 + 0.46 * (1.0 - u_local)
                uo.append((u, 0.975))
                ui.append((u, 0.93))
        return pts_out, pts_in, uo, ui

    bo, bi, uo, ui = boundary_loop()
    # choose outward side for ribbon: reuse torso-normal of boundary point
    def out_boundary(p, k):
        _, _, cy = torso_at(p.z)
        n = Vector((p.x, p.y - cy, 0.0))
        if n.length < 1e-5:
            n = Vector((0, -1, 0))
        return n.normalized() + Vector((0, 0, 0.35))
    add_ribbon(bo, bi, uo, ui, out_boundary)

    # bottom hem ribbon (front + back separately)
    for front in (True, False):
        pts_o, pts_i, uo2, ui2 = [], [], [], []
        for j, a in enumerate(a_s):
            zb = TANK_BOTTOM + 0.0022 * math.sin(a * 5.0 + (0.0 if front else 1.1))
            pts_o.append(tank_point(a, zb - 0.001, front, offset=0.0030, wrinkle=True))
            pts_i.append(tank_point(a, zb + 0.0095, front, offset=0.0024, wrinkle=True))
            u_local = (a + math.pi / 2) / math.pi
            u = (0.02 + 0.46 * u_local) if front else (0.52 + 0.46 * (1 - u_local))
            uo2.append((u, 0.008))
            ui2.append((u, 0.045))
        add_ribbon(pts_o, pts_i, uo2, ui2, out_boundary)


# ============================================================================
#  shorts
# ============================================================================
SHORTS_HIP_PROFILE = [
    # z, rx, ry
    (0.884, 0.174, 0.119),
    (0.905, 0.182, 0.124),
    (0.930, 0.185, 0.126),
    (0.965, 0.180, 0.122),
    (1.000, 0.165, 0.113),
    (1.035, 0.148, 0.104),
    (1.070, 0.138, 0.098),
    (1.100, 0.134, 0.096),
]
SHORTS_CY = 0.008
SHORTS_EXP = 2.4


def super_ring(cx, cy, z, rx, ry, sides, n=SHORTS_EXP):
    th = np.linspace(0, 2 * np.pi, sides, endpoint=False)
    s, c = np.sin(th), np.cos(th)
    x = cx + rx * np.sign(s) * np.abs(s) ** (2.0 / n)
    y = cy - ry * np.sign(c) * np.abs(c) ** (2.0 / n)
    return np.stack([x, y, np.full_like(th, z)], axis=1)


def shorts_waist_weights(z, x=0.0):
    w = chain_weights_ascend(z, {"hips": 1.0}, [(1.075, 0.035, "hips", "spine")])
    return w


def shorts_leg_weights(z, sfx):
    w = {"hips": 1.0}
    # move into thigh below z~0.94
    t = smoothstep((0.955 - z) / 0.085)
    moved = w["hips"] * t
    w["hips"] -= moved
    w[f"thigh.{sfx}"] = moved
    w = {k: v for k, v in w.items() if v > 1e-5}
    tot = sum(w.values())
    return {k: v / tot for k, v in w.items()}


def _shorts_source(mb, mat=0):
    """Closed source volumes (hip shell + two leg tubes) for the voxel union."""
    sides = 44
    zs = np.linspace(0.882, 1.100, 24)
    rings, ws, vs = [], [], []
    for z in zs:
        rx, ry = interp_table(SHORTS_HIP_PROFILE, z)
        th = np.linspace(0, 2 * np.pi, sides, endpoint=False)
        fold = 1.0 + 0.010 * np.sin(th * 4.0 + z * 30.0) * math.exp(-((z - 0.94) / 0.055) ** 2)
        fold += 0.004 * np.sin(th * 7.0 - z * 22.0 + 0.7) * math.exp(-((z - 0.99) / 0.08) ** 2)
        rings.append(super_ring(0.0, SHORTS_CY, z, rx * fold, ry * fold, sides))
        ws.append({"hips": 1.0})
        vs.append(z / 0.20)
    mb.add_loft(rings, ws, mat=mat, u_rep=1.0, v_values=vs, cap_start=True, cap_end=True)

    # soft crotch/gusset volume: bridges the hip front to the inner thighs without an overhang
    gx, gy, gz = 0.0, -0.020, 0.890
    grx, gry, grz = 0.076, 0.078, 0.058
    grings, gws, gvs = [], [], []
    ngl = 16
    for i in range(ngl):
        ph = lerp(-math.pi / 2 * 0.97, math.pi / 2 * 0.97, i / (ngl - 1))
        cp = max(0.03, math.cos(ph))
        z = gz + grz * math.sin(ph)
        grings.append(make_ring_z((gx, gy, z), grx * cp, gry * cp, 30))
        gws.append({"hips": 1.0})
        gvs.append(i / (ngl - 1))
    mb.add_loft(grings, gws, mat=mat, u_rep=1.0, v_values=gvs, cap_start=True, cap_end=True)

    for sfx, sx in (("L", 1.0), ("R", -1.0)):
        cols, rows = 40, 18
        th = np.linspace(0, 2 * np.pi, cols, endpoint=False)
        P = np.zeros((rows, cols, 3))
        for i in range(rows):
            t = i / (rows - 1)  # 0 = hem, 1 = top (inside the hip volume)
            for j, a in enumerate(th):
                hem_z = 0.735 + 0.008 * math.sin(3.0 * a + (0.6 if sx > 0 else 2.1)) - 0.005 * math.cos(a)
                z = lerp(hem_z, 0.968, t)
                if t < 0.62:
                    q = t / 0.62
                    cx = sx * lerp(0.102, 0.091, q)
                    rx = lerp(0.091, 0.094, q)
                    ry = lerp(0.114, 0.115, q)
                else:
                    q = (t - 0.62) / 0.38
                    cx = sx * lerp(0.091, 0.087, q)
                    rx = lerp(0.094, 0.093, q)
                    ry = lerp(0.115, 0.116, q)
                amp = 0.015 * (1.0 - t) ** 1.35 + 0.003
                fold = 1.0 + amp * math.sin(a * 5.0 + (0.4 if sx > 0 else 1.9) + t * 2.0)
                fold += 0.0055 * math.sin(a * 8.5 - t * 7.0 + (1.1 if sx > 0 else 0.0))
                fold += 0.0025 * math.sin(a * 3.0 + t * 11.0 + (0.0 if sx > 0 else 1.3)) * (1.0 - t)
                P[i, j] = (cx + rx * fold * math.sin(a),
                           SHORTS_CY + 0.004 - ry * fold * math.cos(a),
                           z)
        mb.add_loft([P[i] for i in range(rows)], [{"hips": 1.0}] * rows, mat=mat,
                    u_rep=1.0, v_values=[i / (rows - 1) * 1.2 for i in range(rows)],
                    cap_start=True, cap_end=True)


def _cloth_weights(co):
    z, x = co.z, co.x
    w = {"hips": 1.0}
    t = smoothstep((z - 1.045) / 0.06) * 0.45
    if t > 0:
        w["hips"] -= t
        w["spine"] = t
    f = smoothstep((0.962 - z) / 0.085) * smoothstep(abs(x) / 0.032) * 0.96
    if f > 0:
        moved = w["hips"] * f
        w["hips"] -= moved
        sfx = "L" if x >= 0 else "R"
        w[f"thigh.{sfx}"] = moved
    w = {k: v for k, v in w.items() if v > 1e-5}
    tot = sum(w.values())
    return {k: v / tot for k, v in w.items()}


def build_unified_shorts(collection, arm_obj, mat_shorts, voxel=0.0050, target_tris=4200):
    """Watertight shorts: closed hip/leg volumes -> voxel union -> smooth -> decimate."""
    src = MeshBuilder("Mateo_Shorts")
    _shorts_source(src)
    obj = src.build([mat_shorts], collection, arm_obj)
    # detach for modifier work
    for m in list(obj.modifiers):
        obj.modifiers.remove(m)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    rem = obj.modifiers.new("VoxelUnion", "REMESH")
    rem.mode = "VOXEL"
    rem.voxel_size = voxel
    rem.adaptivity = 0.0
    rem.use_smooth_shade = True
    bpy.ops.object.modifier_apply(modifier=rem.name)
    n_rem = len(obj.data.polygons)

    sm = obj.modifiers.new("Soften", "SMOOTH")
    sm.factor = 0.62
    sm.iterations = 6
    bpy.ops.object.modifier_apply(modifier=sm.name)

    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    dec = obj.modifiers.new("GameReady", "DECIMATE")
    dec.decimate_type = "COLLAPSE"
    dec.ratio = min(1.0, (target_tris * 1.02) / max(1, tris))
    dec.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier=dec.name)
    mesh = obj.data
    print(f"[shorts] remesh polys={n_rem} -> tris={tris} -> {len(mesh.polygons)}")

    # clean materials, smooth shading, box-projected periodic twill UVs
    mesh.materials.clear()
    mesh.materials.append(mat_shorts)
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    for p in mesh.polygons:
        p.material_index = 0
    while mesh.uv_layers:
        mesh.uv_layers.remove(mesh.uv_layers[0])
    uv = mesh.uv_layers.new(name="UVMap")
    scale = 1.0 / 0.24
    for p in mesh.polygons:
        n = p.normal
        ax = max(range(3), key=lambda k: abs(n[k]))
        for li in p.loop_indices:
            v = mesh.vertices[mesh.loops[li].vertex_index].co
            if ax == 0:
                u, vv = v.y * scale + 4.1, v.z * scale + 2.3
            elif ax == 1:
                u, vv = v.x * scale + 4.1, v.z * scale + 2.3
            else:
                u, vv = v.x * scale + 4.1, v.y * scale + 2.3
            uv.data[li].uv = (u, vv)

    # procedural rig weights (overwrite the pre-union single-group data)
    while obj.vertex_groups:
        obj.vertex_groups.remove(obj.vertex_groups[0])
    groups = {n: obj.vertex_groups.new(name=n) for n in ("hips", "spine", "thigh.L", "thigh.R")}
    for v in mesh.vertices:
        for bn, wv in _cloth_weights(v.co).items():
            groups[bn].add([v.index], wv, "REPLACE")

    mod = obj.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_obj
    obj.parent = arm_obj
    mesh.update()
    return obj


def build_drawstrings(collection, arm_obj, mat_shorts, shorts_obj):
    """Drawstring cords + subtle geometric fly/pocket seams hugging the unified shorts."""
    mb = MeshBuilder("Mateo_Drawstrings")

    def add_round_tube(pts, rad, weight_fn, mat=0, sides=8, vscale=0.25):
        centers, dirs, radii, vs = [], [], [], []
        n = len(pts)
        for k, p in enumerate(pts):
            if k == 0:
                d = pts[1] - pts[0]
            elif k == n - 1:
                d = pts[-1] - pts[-2]
            else:
                d = pts[k + 1] - pts[k - 1]
            d.normalize()
            centers.append(p)
            dirs.append(d)
            radii.append(rad * (1.0 if k < n - 2 else 1.15))
            vs.append(k / (n - 1) * vscale * 4.0)
        rings = [elliptical_ring(c, rr, rr, d, sides, front=Vector((0, -1, 0)))
                 for c, rr, d in zip(centers, radii, dirs)]
        mb.add_loft(rings, [weight_fn(p) for p in pts], mat=mat, u_rep=0.25, v_values=vs,
                    cap_start=True, cap_end=True)

    # drawstring cords
    for sx in (-1, 1):
        pts = []
        n = 11
        for k in range(n):
            t = k / (n - 1)
            z = lerp(1.036, 0.958 + (0.006 if sx > 0 else 0.0), t)
            x = sx * lerp(0.010, 0.027, t ** 0.85)
            _, ry = interp_table(SHORTS_HIP_PROFILE, max(z, 0.892))
            y = SHORTS_CY - ry - 0.012 - 0.004 * math.sin(math.pi * t)
            pts.append(Vector((x, y, z)))
        add_round_tube(pts, 0.0028, lambda p: {"hips": 1.0}, sides=8)

    # surface-following seams (raycast onto the decimated shorts from the front)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    bvh = BVHTree.FromObject(shorts_obj, dg)

    def project(x, z):
        hit = bvh.ray_cast(Vector((x, -1.0, z)), Vector((0, 1, 0)))
        if hit[0] is None:
            return None
        loc, nrm = hit[0], hit[1]
        if nrm.y > 0:
            nrm = -nrm
        return loc + nrm * 0.0014

    def seam_curve(xz):
        pts = []
        for x, z in xz:
            p = project(x, z)
            if p is not None:
                pts.append(p)
        return pts

    # fly seam: gently J-curved line from below the waistband to the crotch
    fly = []
    for k in range(15):
        t = k / 14.0
        fly.append((0.008 + 0.006 * math.sin(math.pi * t * 0.9), lerp(1.010, 0.892, t)))
    pts = seam_curve(fly)
    if len(pts) > 2:
        add_round_tube(pts, 0.0017, lambda p: _cloth_weights(p), sides=7)

    # slanted side-pocket openings on both hips
    for side in (-1, 1):
        pocket = []
        for k in range(14):
            t = k / 13.0
            x = side * (lerp(0.134, 0.094, t) + 0.010 * math.sin(math.pi * t))
            z = lerp(1.012, 0.905, t) - 0.006 * math.sin(math.pi * t)
            pocket.append((x, z))
        pts = seam_curve(pocket)
        if len(pts) > 2:
            add_round_tube(pts, 0.0018, lambda p: _cloth_weights(p), sides=7)

    return mb.build([mat_shorts], collection, arm_obj)


# ============================================================================
#  materials
# ============================================================================
def load_image(name, colorspace="sRGB"):
    path = TEX / name
    img = bpy.data.images.load(str(path), check_existing=True)
    img.colorspace_settings.name = colorspace
    return img


def make_material(name, base_color=(0.8, 0.8, 0.8, 1.0), texture=None, normal_tex=None,
                  normal_strength=1.0, roughness=0.7, specular=0.35, metallic=0.0,
                  double_sided=False, emission=None):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.use_backface_culling = not double_sided
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = base_color
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = specular
    elif "Specular" in bsdf.inputs:
        bsdf.inputs["Specular"].default_value = specular
    if texture is not None:
        img = load_image(texture, "sRGB")
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img
        tex.interpolation = "Linear"
        tex.location = (-450, 250)
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    if normal_tex is not None:
        nimg = load_image(normal_tex, "Non-Color")
        ntex = nt.nodes.new("ShaderNodeTexImage")
        ntex.image = nimg
        ntex.interpolation = "Linear"
        ntex.location = (-700, -150)
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = normal_strength
        nmap.location = (-350, -150)
        nt.links.new(ntex.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    if emission is not None:
        bsdf.inputs["Emission Color"].default_value = emission[0]
        bsdf.inputs["Emission Strength"].default_value = emission[1]
    return mat


MAT_FACE = "M_Face_Master"
MAT_BODY = "M_Skin_Body"
MAT_LIMB = "M_Skin_Limbs"
MAT_HANDS = "M_Skin_Hands"
MAT_HAIR = "M_Hair_Curls"
MAT_TANK = "M_TankTop"
MAT_SHORTS = "M_Shorts"


def create_materials():
    mats = {}
    mats[MAT_BODY] = make_material(MAT_BODY, texture="skin_body_albedo.png", roughness=0.62, specular=0.28)
    mats[MAT_LIMB] = make_material(MAT_LIMB, texture="skin_limbs_albedo.png", roughness=0.64, specular=0.26)
    mats[MAT_HANDS] = make_material(MAT_HANDS, texture="skin_hands_albedo.png", roughness=0.62, specular=0.28)
    mats[MAT_FACE] = make_material(MAT_FACE, texture="face_master_head.png", roughness=0.58, specular=0.25)
    mats[MAT_HAIR] = make_material(MAT_HAIR, texture="hair_albedo.png", roughness=0.60, specular=0.26)
    mats[MAT_TANK] = make_material(MAT_TANK, texture="tank_albedo.png", normal_tex="tank_normal.png",
                                   normal_strength=0.32, roughness=0.95, specular=0.12, double_sided=True)
    mats[MAT_SHORTS] = make_material(MAT_SHORTS, texture="shorts_albedo.png", normal_tex="shorts_normal.png",
                                     normal_strength=0.36, roughness=0.93, specular=0.12, double_sided=True)
    return mats


# ============================================================================
#  armature
# ============================================================================
def create_armature(collection):
    arm_data = bpy.data.armatures.new("Mateo_Rig")
    arm_obj = bpy.data.objects.new("Mateo_Rig", arm_data)
    collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    arm_obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    ebs = arm_data.edit_bones
    created = {}
    for name, head, tail, parent, connected in BONE_SPEC:
        eb = ebs.new(name)
        eb.head = head
        eb.tail = tail
        eb.roll = 0.0
        if parent:
            eb.parent = created[parent]
            eb.use_connect = bool(connected)
        created[name] = eb
    bpy.ops.object.mode_set(mode="OBJECT")
    arm_data.display_type = "OCTAHEDRAL"
    arm_obj.show_in_front = False
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "QUATERNION"
    return arm_obj


# ============================================================================
#  animation helpers
# ============================================================================
REST = {name: arm_data_matrix.copy() for name, arm_data_matrix in []}  # placeholder


def rest_rotations(arm_obj):
    out = {}
    for b in arm_obj.data.bones:
        out[b.name] = b.matrix_local.to_3x3().to_quaternion()
    return out


REST_Q = {}


def axis_angle(axis, angle):
    return Quaternion(Vector(axis).normalized(), angle)


def q_total_to_basis(bone, q_total, parent_total):
    """Local pose-bone quaternion for a desired cumulative armature-space delta rotation."""
    r = REST_Q[bone].to_matrix()
    m = r.transposed() @ parent_total.to_matrix().transposed() @ q_total.to_matrix() @ r
    return m.to_quaternion().normalized()


def align_to_direction(bone, q_parent, rest_dir, target_dir, twist=0.0):
    cur = q_parent @ rest_dir
    cur.normalize()
    tgt = Vector(target_dir).normalized()
    q_align = cur.rotation_difference(tgt)
    q_total = q_align @ q_parent
    if abs(twist) > 1e-8:
        q_total = Quaternion(tgt, twist) @ q_total
    return q_total, tgt


def idle_state(t):
    """Return dict of cumulative rotations for torso chain + arm extras at time t (loop 8 s)."""
    wb = 2 * math.pi / 4.0
    ws = 2 * math.pi / 8.0
    # breathing curve: inhale over ~1.7 s, exhale over ~2.3 s (smooth, periodic)
    br = 0.5 - 0.5 * math.cos(wb * t)
    br = br ** 1.15
    sway = math.sin(ws * t + 0.5)
    sway2 = math.sin(ws * t + 1.9)
    twist = math.sin(ws * t - 0.4)

    deg = math.radians
    # local deltas in armature/world axes, relative to parent
    d_spine = axis_angle((1, 0, 0), deg(-0.25) * br) @ axis_angle((0, 1, 0), deg(0.35) * sway + deg(0.12) * sway2)
    d_spine1 = axis_angle((1, 0, 0), deg(-0.42) * br) @ axis_angle((0, 1, 0), deg(-0.26) * sway) @ axis_angle((0, 0, 1), deg(0.45) * twist)
    d_chest = axis_angle((1, 0, 0), deg(-0.62) * br) @ axis_angle((0, 1, 0), deg(-0.30) * sway) @ axis_angle((0, 0, 1), deg(-0.75) * twist)
    d_neck = axis_angle((1, 0, 0), deg(0.42) * br + deg(0.22) * math.sin(ws * t + 2.6)) @ axis_angle((0, 0, 1), deg(0.85) * twist)
    d_head = axis_angle((1, 0, 0), deg(0.22) * br + deg(0.40) * math.sin(ws * t + 2.9)) @ axis_angle((0, 1, 0), deg(0.55) * math.sin(ws * t + 0.2)) @ axis_angle((0, 0, 1), deg(1.1) * math.sin(ws * t - 1.1))
    # shoulders rise slightly on inhale
    d_shL = axis_angle((0, 1, 0), deg(-0.65) * br) @ axis_angle((0, 0, 1), deg(-0.25) * br)
    d_shR = axis_angle((0, 1, 0), deg(0.65) * br) @ axis_angle((0, 0, 1), deg(0.25) * br)

    q = {"hips": Quaternion((1, 0, 0, 0))}
    q["spine"] = d_spine @ q["hips"]
    q["spine1"] = d_spine1 @ q["spine"]
    q["chest"] = d_chest @ q["spine1"]
    q["neck"] = d_neck @ q["chest"]
    q["head"] = d_head @ q["neck"]
    q["shoulder.L"] = d_shL @ q["chest"]
    q["shoulder.R"] = d_shR @ q["chest"]

    # arms: inherited motion plus a tiny relaxed local swing
    for sfx, sx in (("L", 1.0), ("R", -1.0)):
        J = JOINTS[sfx]
        qp = q[f"shoulder.{sfx}"]
        swing = deg(0.55) * math.sin(ws * t + (0.9 if sfx == "L" else 2.4)) + deg(0.25) * br
        extra = axis_angle((1, 0, 0), swing * sx * 0.7) @ axis_angle((0, 1, 0), deg(-0.35) * br * sx)
        q_up = extra @ qp
        q[f"upper_arm.{sfx}"] = q_up
        q[f"forearm.{sfx}"] = q_up
        q[f"hand.{sfx}"] = q_up
        for f in J["fingers"]:
            for i in (1, 2, 3):
                q[f"{f['name']}.{i:02d}.{sfx}"] = q_up
    return q


def wave_state(t, duration=3.4):
    """Wave with viewer-right arm (character left, .L).  t in seconds [0, duration]."""
    base = idle_state(t * 0.0)  # neutral baseline (avoid breathing drift in retarget)
    # neutral torso with a small lean towards the waving arm
    raise_e = smootherstep(clamp(t / 0.62)) * (1.0 - smootherstep(clamp((t - (duration - 0.64)) / 0.62)))
    wave_env = smoothstep(clamp((t - 0.58) / 0.28)) * (1.0 - smoothstep(clamp((t - (duration - 0.86)) / 0.30)))
    ph = 2.0 * math.pi * 1.75 * (t - 0.70)
    wsin = math.sin(ph) * wave_env
    wlead = math.sin(ph + 0.62) * wave_env
    settle = smoothstep(clamp((t - (duration - 0.55)) / 0.45))

    deg = math.radians
    e = raise_e
    # torso balances the raised arm, chest opens
    d_spine = axis_angle((0, 1, 0), deg(0.45) * e) @ axis_angle((1, 0, 0), deg(-0.15) * e)
    d_spine1 = axis_angle((0, 1, 0), deg(0.75) * e + deg(0.25) * wsin) @ axis_angle((0, 0, 1), deg(-0.9) * e)
    d_chest = axis_angle((0, 1, 0), deg(0.95) * e + deg(0.35) * wsin) @ axis_angle((1, 0, 0), deg(-0.35) * e) @ axis_angle((0, 0, 1), deg(-1.6) * e)
    d_neck = axis_angle((0, 1, 0), deg(0.4) * e) @ axis_angle((0, 0, 1), deg(0.8) * e) @ axis_angle((1, 0, 0), deg(0.2) * e)
    d_head = axis_angle((0, 1, 0), deg(-1.7) * e + deg(0.55) * wsin) @ axis_angle((0, 0, 1), deg(1.4) * e) @ axis_angle((1, 0, 0), deg(0.7) * e)

    q = {"hips": Quaternion((1, 0, 0, 0))}
    q["spine"] = d_spine @ q["hips"]
    q["spine1"] = d_spine1 @ q["spine"]
    q["chest"] = d_chest @ q["spine1"]
    q["neck"] = d_neck @ q["chest"]
    q["head"] = d_head @ q["neck"]
    q["shoulder.L"] = (axis_angle((0, 1, 0), deg(-3.2) * e) @ axis_angle((0, 0, 1), deg(1.6) * e)) @ q["chest"]
    q["shoulder.R"] = (axis_angle((0, 1, 0), deg(0.4) * e)) @ q["chest"]

    # --- right arm stays relaxed (inherits torso, tiny counter swing)
    J_R = JOINTS["R"]
    qp = q["shoulder.R"]
    q_up_R = axis_angle((1, 0, 0), deg(-0.4) * e) @ qp
    q["upper_arm.R"] = q_up_R
    q["forearm.R"] = q_up_R
    q["hand.R"] = q_up_R
    for f in J_R["fingers"]:
        for i in (1, 2, 3):
            q[f"{f['name']}.{i:02d}.R"] = q_up_R

    # --- left arm: raise sideways in the frontal plane, elbow bent, forearm/hand wave
    J = JOINTS["L"]
    rest_u = J["du"]
    rest_f = J["df"]
    rest_h = J["D_h"]
    qp = q["shoulder.L"]
    # direction targets, blended from the (chest-inherited) rest direction
    d_cur = (qp @ rest_u).normalized()
    d_u_target = Vector((0.74, -0.12, -0.66)).normalized()
    d_u = d_cur.slerp(d_u_target, e).normalized()
    q_up, d_u_actual = align_to_direction("upper_arm.L", qp, rest_u, d_u, twist=0.0)
    q["upper_arm.L"] = q_up

    # forearm target: from nearly vertical down, up to a raised, tilted-up forearm
    phi_base = 0.28
    phi_fore = phi_base + 0.24 * wsin
    d_f_wave = Vector((math.sin(phi_fore), -0.20, math.cos(phi_fore))).normalized()
    d_cur_f = (q_up @ rest_f).normalized()
    # interpolate the relaxed direction to the wave direction
    d_f = d_cur_f.slerp(d_f_wave, e).normalized()
    q_fore, _ = align_to_direction("forearm.L", q_up, rest_f, d_f, twist=deg(15.0) * e)
    q["forearm.L"] = q_fore

    # hand: continues from the wrist with extra lead/flick
    phi_hand = phi_fore + 0.06 + 0.20 * wlead
    d_h_wave = Vector((math.sin(phi_hand), -0.22, math.cos(phi_hand))).normalized()
    d_cur_h = (q_fore @ rest_h).normalized()
    d_h = d_cur_h.slerp(d_h_wave, e).normalized()
    q_hand, d_h_actual = align_to_direction("hand.L", q_fore, rest_h, d_h, twist=deg(-10.0) * e)
    q["hand.L"] = q_hand

    # fingers follow the hand (slightly opened when waving: rotate proximal joints around hand axis)
    for f in J["fingers"]:
        for i in (1, 2, 3):
            q[f"{f['name']}.{i:02d}.L"] = q_hand

    return q


def apply_pose(arm_obj, q_map):
    """Compute local basis quaternions from cumulative rotations and assign to pose bones."""
    # parent cumulative rotations, in hierarchy order
    parents = {b[0]: b[3] for b in BONE_SPEC}
    totals = {}
    for name in BONE_NAMES:
        q_tot = q_map.get(name)
        if q_tot is None:
            # inherit parent if not specified (legs, fingers, toes, root)
            par = parents[name]
            q_tot = totals[par] if par else Quaternion((1, 0, 0, 0))
        totals[name] = q_tot
    for name in BONE_NAMES:
        par = parents[name]
        qp = totals[par] if par else Quaternion((1, 0, 0, 0))
        basis = q_total_to_basis(name, totals[name], qp)
        arm_obj.pose.bones[name].rotation_quaternion = basis


def key_all_bones(arm_obj, frame):
    for pb in arm_obj.pose.bones:
        pb.keyframe_insert(data_path="rotation_quaternion", frame=frame)


def make_idle_action(arm_obj):
    act = bpy.data.actions.new("Idle")
    act.use_fake_user = True
    arm_obj.animation_data.action = act
    frames = 240  # 8.0 s at 30 fps
    for f in range(frames + 1):
        t = f / FPS
        q = idle_state(t)
        apply_pose(arm_obj, q)
        key_all_bones(arm_obj, f)
    # set linear interpolation (every frame is sampled anyway)
    _set_linear(act)
    arm_obj.animation_data.action = None
    return act


def make_wave_action(arm_obj, duration=3.4):
    act = bpy.data.actions.new("Wave")
    act.use_fake_user = True
    arm_obj.animation_data.action = act
    frames = int(round(duration * FPS))
    for f in range(frames + 1):
        t = f / FPS
        q = wave_state(t, duration)
        apply_pose(arm_obj, q)
        key_all_bones(arm_obj, f)
    _set_linear(act)
    arm_obj.animation_data.action = None
    return act


def _set_linear(act):
    """Set all keyframes in a layered action to LINEAR interpolation."""
    for layer in act.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for fc in bag.fcurves:
                    for kp in fc.keyframe_points:
                        kp.interpolation = "LINEAR"


# ============================================================================
#  studio (in .blend only; not exported)
# ============================================================================
def build_studio(collection):
    # world: pure black
    world = bpy.data.worlds.new("Studio_Black")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.0, 0.0, 0.0, 1.0)
    bg.inputs[1].default_value = 0.0
    bpy.context.scene.world = world

    def add_area(name, loc, target, energy, color, size):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy
        ld.color = color
        ld.shape = "DISK"
        ld.size = size
        ob = bpy.data.objects.new(name, ld)
        ob.location = loc
        d = Vector(target) - Vector(loc)
        ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        collection.objects.link(ob)
        return ob

    # key from camera-left/front, matching the master photo's soft sunlight
    add_area("Studio_Key", (-1.9, -3.0, 2.6), (0, 0, 1.25), 520, (1.0, 0.86, 0.72), 2.2)
    # gentle neutral fill from the right
    add_area("Studio_Fill", (2.4, -2.4, 1.5), (0, 0, 1.15), 150, (0.78, 0.86, 1.0), 2.8)
    # warm rim from behind-right to separate hair/shoulder from black
    add_area("Studio_Rim", (1.5, 2.0, 2.4), (0, 0, 1.4), 420, (1.0, 0.72, 0.48), 1.4)
    add_area("Studio_RimL", (-1.8, 1.6, 1.9), (0, 0, 1.2), 140, (0.65, 0.78, 1.0), 2.0)

    cam_data = bpy.data.cameras.new("Studio_Camera")
    cam = bpy.data.objects.new("Studio_Camera", cam_data)
    collection.objects.link(cam)
    cam.location = (0.02, -3.85, 1.02)
    target = Vector((0.0, 0.0, 0.95))
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam_data.lens = 70
    cam_data.sensor_fit = "VERTICAL"
    cam_data.sensor_height = 24.0
    # vertical FOV ~ 2*atan(12/70) -> ~19.5°: too tight at 3.85m? visible height = 2*3.85*tan(9.7°)=1.31m.
    cam_data.lens = 42
    bpy.context.scene.camera = cam
    return cam


# ============================================================================
#  main build
# ============================================================================
def build():
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = FPS
    scene.frame_start = 0
    scene.frame_end = 240
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0

    col_char = bpy.data.collections.new("MATEO")
    scene.collection.children.link(col_char)
    col_sub = {}
    for nm in ("Rig", "Body", "Clothing", "Hair"):
        c = bpy.data.collections.new(nm)
        col_char.children.link(c)
        col_sub[nm] = c

    arm_obj = create_armature(col_sub["Rig"])

    mats = create_materials()
    # materials for each builder
    mat_face = mats[MAT_FACE]
    mat_body_list = [mats[MAT_BODY], mats[MAT_LIMB], mats[MAT_HANDS]]
    mat_hair = mats[MAT_HAIR]
    mat_tank = mats[MAT_TANK]
    mat_shorts = mats[MAT_SHORTS]

    # --- fused organic body core (torso, neck, arms, deltoids, legs) + hands/feet/head-back
    body_obj, ext_obj = build_fused_body(col_sub["Body"], arm_obj,
                                         mats[MAT_BODY], mats[MAT_LIMB], mats[MAT_HANDS], mats[MAT_FACE])
    print(f"[build] body verts={len(body_obj.data.vertices)} faces={len(body_obj.data.polygons)}")
    print(f"[build] extremities verts={len(ext_obj.data.vertices)} faces={len(ext_obj.data.polygons)}")

    # --- face
    face = MeshBuilder("Mateo_Face")
    add_face(face)
    face_obj = face.build([mat_face], col_sub["Body"], arm_obj)
    print(f"[build] face verts={len(face.verts)} faces={len(face.faces)}")

    # --- hair cap + curls
    hair = MeshBuilder("Mateo_Hair")
    add_hair_cap(hair)
    ncurls = add_hair_curls(hair)
    hair_obj = hair.build([mat_hair], col_sub["Hair"], arm_obj)
    print(f"[build] hair curls={ncurls} verts={len(hair.verts)} faces={len(hair.faces)}")

    # --- tank
    tank = MeshBuilder("Mateo_TankTop")
    add_tank(tank)
    tank_obj = tank.build([mat_tank], col_sub["Clothing"], arm_obj)
    print(f"[build] tank verts={len(tank.verts)} faces={len(tank.faces)}")

    # --- unified, watertight shorts + separate drawstring cords
    shorts_obj = build_unified_shorts(col_sub["Clothing"], arm_obj, mat_shorts)
    draw_obj = build_drawstrings(col_sub["Clothing"], arm_obj, mat_shorts, shorts_obj)
    print(f"[build] shorts verts={len(shorts_obj.data.vertices)} faces={len(shorts_obj.data.polygons)}")

    # --- rest matrices for animation helpers
    global REST_Q
    REST_Q = rest_rotations(arm_obj)

    arm_obj.animation_data_create()
    idle = make_idle_action(arm_obj)
    wave = make_wave_action(arm_obj)
    # leave Idle assigned on the armature
    arm_obj.animation_data.action = idle
    if idle.slots:
        arm_obj.animation_data.action_slot = idle.slots[0]
    scene.frame_set(0)

    # --- studio
    col_studio = bpy.data.collections.new("Studio")
    scene.collection.children.link(col_studio)
    cam = build_studio(col_studio)

    # EEVEE settings for verification stills
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 800
    scene.render.resolution_y = 1280
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = -0.9
    try:
        scene.eevee.taa_render_samples = 48
    except Exception:
        pass
    try:
        scene.render.image_settings.color_mode = "RGB"
    except Exception:
        pass

    # pack textures into the .blend for a portable editable file
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH))
    print(f"[build] saved {BLEND_PATH}")

    # --- export selected character to GLB
    bpy.ops.object.select_all(action="DESELECT")
    export_objs = [arm_obj, body_obj, ext_obj, face_obj, hair_obj, tank_obj, shorts_obj, draw_obj]
    for ob in export_objs:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    scene.frame_set(0)
    kwargs = dict(
        filepath=str(GLB_PATH),
        export_format="GLB",
        use_selection=True,
        export_apply=False,
        export_yup=True,
        export_animations=True,
        export_animation_mode="ACTIONS",
        export_nla_strips=False,
        export_force_sampling=True,
        export_frame_range=False,
        export_frame_step=1,
        export_bake_animation=True,
        export_optimize_animation_size=False,
        export_anim_single_armature=True,
        export_reset_pose_bones=True,
        export_skins=True,
        export_all_influences=False,
        export_def_bones=False,
        export_tangents=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
        export_extras=False,
        export_cameras=False,
        export_lights=False,
        export_apply_modifiers=False if False else True,
    )
    # filter kwargs against operator properties to be robust across Blender 5.x point releases
    props = set(bpy.ops.export_scene.gltf.get_rna_type().properties.keys())
    kwargs = {k: v for k, v in kwargs.items() if k in props}
    bpy.ops.export_scene.gltf(**kwargs)
    print(f"[build] exported {GLB_PATH} ({GLB_PATH.stat().st_size / 1e6:.1f} MB)")

    meta = {
        "generated": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "blender": bpy.app.version_string,
        "fps": FPS,
        "actions": {"Idle": 8.0, "Wave": 3.4},
        "bones": len(BONE_SPEC),
        "objects": {
            "Mateo_Body": {"verts": len(body_obj.data.vertices), "faces": len(body_obj.data.polygons)},
            "Mateo_Extremities": {"verts": len(ext_obj.data.vertices), "faces": len(ext_obj.data.polygons)},
            "Mateo_Face": {"verts": len(face.verts), "faces": len(face.faces)},
            "Mateo_Hair": {"verts": len(hair.verts), "faces": len(hair.faces), "curls": ncurls},
            "Mateo_TankTop": {"verts": len(tank.verts), "faces": len(tank.faces)},
            "Mateo_Shorts": {"verts": len(shorts_obj.data.vertices), "faces": len(shorts_obj.data.polygons)},
            "Mateo_Drawstrings": {"verts": len(draw_obj.data.vertices), "faces": len(draw_obj.data.polygons)},
        },
        "height_m": 1.89,
        "glb_bytes": GLB_PATH.stat().st_size,
    }
    (PROJECT / "work").mkdir(exist_ok=True)
    (PROJECT / "work" / "build_meta.json").write_text(json.dumps(meta, indent=2))
    print(f"[build] done in {time.time() - t0:.1f}s; bones={len(BONE_SPEC)}")


if __name__ == "__main__":
    build()

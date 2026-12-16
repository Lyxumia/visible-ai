"""MATEO identity sculpting + individual brow geometry for the MPFB2 character.

The MPFB2 body/head topology stays untouched; this module applies smooth,
deterministic vertex fields to the rest-pose head (eye aperture, cheekbones,
buccal hollow, jaw angle, chin, temples, brow ridge), reshapes the fitted eyeballs
accordingly and builds individual eyebrow ribbons that follow the sculpted brow.
Run inside Blender (bpy/mathutils only).
"""
from __future__ import annotations

import math

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

# Landmarks of the final MPFB v10 base head (metres, rest pose).
EYE_CENTER_X = 0.0336
EYE_CENTER_Z = 1.7365


def _smoothstep(a: float, b: float, x: float) -> float:
    if b == a:
        return 1.0 if x >= b else 0.0
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3.0 - 2.0 * t)


def _gauss(x: float, sigma: float) -> float:
    return math.exp(-0.5 * (x / sigma) ** 2)


def sculpt_identity(body_obj, eye_scale_x: float = 1.18, eye_scale_z: float = 0.85,
                    canthal_tilt: float = 0.0003):
    """Sculpt the individual MATEO face into the MPFB body vertices (in place).

    Keeps the topology, UVs and vertex groups identical (important for the
    shape-key transfer tool and for skinning). Returns a dict of moved vertices.
    """
    me = body_obj.data
    moved = 0
    max_disp = 0.0
    for v in me.vertices:
        x, y, z = v.co
        ax = abs(x)
        s = 1.0 if x >= 0.0 else -1.0
        dx = dy = dz = 0.0
        # frontness mask: 1 on the face, fades out toward the sides/back
        front = 1.0 - _smoothstep(-0.085, -0.015, y)

        # ---- eye aperture: almond widening, slightly hooded vertically, positive canthal tilt
        if y < 0.02 and ax > 0.006:
            ex = ax - EYE_CENTER_X
            ez = z - EYE_CENTER_Z
            w = math.exp(-0.5 * ((ex / 0.0195) ** 2 + (ez / 0.0145) ** 2))
            w *= _smoothstep(0.007, 0.015, ax)
            if w > 1e-5:
                dx += s * ex * (eye_scale_x - 1.0) * w
                dz += ez * (eye_scale_z - 1.0) * w
                dz += canthal_tilt * max(-1.0, min(1.0, ex / 0.015)) * w

        if front > 1e-4 and ax > 0.010:
            # ---- buccal hollow: lean cheeks under the cheekbone
            w = _gauss(ax - 0.053, 0.018) * _gauss(z - 1.677, 0.0150) * front
            dx += -s * 0.0054 * w
            dy += 0.0042 * w

            # ---- lean lower cheek / jowl area between mouth and jaw angle
            w = _gauss(ax - 0.052, 0.016) * _gauss(z - 1.651, 0.0125) * front
            dx += -s * 0.0028 * w
            dy += 0.0018 * w

            # ---- zygomatic arch: high, defined cheekbones
            w = _gauss(ax - 0.063, 0.017) * _gauss(z - 1.708, 0.0115) * front
            dx += s * 0.0023 * w
            dy += -0.0010 * w
            dz += 0.0012 * w

            # ---- mandibular angle (gonion): stronger, squarer jaw corner
            w = _gauss(ax - 0.071, 0.017) * _gauss(z - 1.633, 0.0165) * front
            dx += s * 0.0018 * w
            dz += -0.0006 * w

            # ---- chin: slight forward projection and squarer lower corners
            w = _gauss(ax - 0.022, 0.018) * _gauss(z - 1.604, 0.0115) * front
            dx += s * 0.0008 * w
            dz += -0.0010 * w
            dy += -0.0014 * _gauss(ax, 0.024) * _gauss(z - 1.606, 0.012) * front

            # ---- temples: narrower upper face -> stronger diamond silhouette
            w = _gauss(ax - 0.070, 0.014) * _gauss(z - 1.777, 0.018) * front
            dx += -s * 0.0028 * w

            # ---- brow ridge: subtle projection above the eyes (brow shadow)
            w = _gauss(ax - 0.034, 0.022) * _gauss(z - 1.7535, 0.0065) * front
            dy += -0.0011 * w
            dz += -0.0003 * w

        if dx or dy or dz:
            v.co.x += dx
            v.co.y += dy
            v.co.z += dz
            moved += 1
            max_disp = max(max_disp, math.sqrt(dx * dx + dy * dy + dz * dz))
    me.update()
    print(f"[identity] sculpted {moved} head vertices (max delta {max_disp * 1000:.2f} mm)")
    return {"moved": moved, "max_delta_m": max_disp}


def reshape_eyes(eyes_obj, eye_scale_x: float = 1.0, eye_scale_z: float = 1.0,
                 depth_scale: float = 1.0):
    """Keep the fitted MPFB eyeball spheres round while the lid aperture is sculpted.

    Uniform 1.0 is intentional: the iris texture must not be stretched; only the
    surrounding eyelids change. (Optional non-uniform scales remain available for tests.)
    """
    me = eyes_obj.data
    if (abs(eye_scale_x - 1.0) < 1e-6 and abs(eye_scale_z - 1.0) < 1e-6
            and abs(depth_scale - 1.0) < 1e-6):
        print("[identity] eyeballs kept round (uniform 1.00) to preserve iris proportions")
        return
    for v in me.vertices:
        x, y, z = v.co
        cx = 0.0314 if x >= 0 else -0.0314
        cy = -0.1430
        cz = EYE_CENTER_Z
        v.co.x = cx + (x - cx) * eye_scale_x
        v.co.y = cy + (y - cy) * depth_scale
        v.co.z = cz + (z - cz) * eye_scale_z
    me.update()
    print(f"[identity] eyeballs reshaped: scale=({eye_scale_x:.2f}, {eye_scale_z:.2f})")

# --------------------------------------------------------------------------- eyebrows
BROW_X_INNER = 0.0115
BROW_X_OUTER = 0.0625
BROW_HEIGHT = 0.0100      # ribbon height in metres; alpha texture tapers the visible shape
BROW_SEGMENTS = 30


def _brow_center_z(t: float) -> float:
    # inner head -> arched body (peak ~55%) -> tapered outer tail
    return 1.7456 + 0.0063 * (math.sin(math.pi * t) ** 1.15) - 0.0023 * (t ** 1.6)


def _body_bvh(body_obj):
    me = body_obj.data
    verts = [body_obj.matrix_world @ v.co for v in me.vertices]
    polys = [tuple(p.vertices) for p in me.polygons]
    return BVHTree.FromPolygons(verts, polys)


def _skin_y(bvh, x: float, z: float) -> float:
    loc, _n, _i, _d = bvh.ray_cast(Vector((x, -0.4, z)), Vector((0.0, 1.0, 0.0)), 0.7)
    if loc is None:
        return -0.15
    return float(loc.y)


def build_brows(rig, material, body_obj):
    """Create fitted eyebrow ribbon cards `Mateo_Brows` following the sculpted brow ridge."""
    bvh = _body_bvh(body_obj)
    verts = []
    faces = []
    uvs = []
    for side in (-1.0, 1.0):
        base = len(verts)
        rows = 4
        for i in range(BROW_SEGMENTS + 1):
            t = i / BROW_SEGMENTS
            x_abs = BROW_X_INNER + (BROW_X_OUTER - BROW_X_INNER) * t
            x = side * x_abs
            zc = _brow_center_z(t)
            for j in range(rows):
                fv = j / (rows - 1)          # 0 bottom .. 1 top
                z = zc + (fv - 0.5) * BROW_HEIGHT
                skin = _skin_y(bvh, x, z)
                # floats ~1.2 mm off the skin, slightly more over the arch for volume
                offset = 0.0011 + 0.0005 * math.sin(math.pi * t) + 0.00025 * (1.0 - abs(fv - 0.5) * 2.0)
                verts.append((x, skin - offset, z))
                uvs.append((t, fv))
        for i in range(BROW_SEGMENTS):
            for j in range(rows - 1):
                a = base + i * rows + j
                b = base + (i + 1) * rows + j
                c = base + (i + 1) * rows + (j + 1)
                d = base + i * rows + (j + 1)
                faces.append((a, b, c, d))

    me = bpy.data.meshes.new("Mateo_Brows")
    me.from_pydata(verts, [], faces)
    me.update()
    uv_layer = me.uv_layers.new(name="UVMap")
    for poly in me.polygons:
        for li in poly.loop_indices:
            uv_layer.data[li].uv = uvs[me.loops[li].vertex_index]
    ob = bpy.data.objects.new("Mateo_Brows", me)
    bpy.context.scene.collection.objects.link(ob)
    ob.data.materials.append(material)
    for poly in me.polygons:
        poly.use_smooth = True
        poly.material_index = 0
    vg = ob.vertex_groups.new(name="head")
    vg.add(list(range(len(me.vertices))), 1.0, "REPLACE")
    mod = ob.modifiers.new("Armature", "ARMATURE")
    mod.object = rig
    ob.parent = rig
    print(f"[identity] built custom brows: {len(verts)} verts, {sum(len(p.vertices) - 2 for p in me.polygons)} tris")
    return ob

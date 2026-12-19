"""Softening der Normalen im Axilla-Bereich (Zeilen 69–72) in bpy-FORM."""

import bpy
from math import cos, degrees, radians, sqrt
from collections import defaultdict

try:
    import numpy as np
    HAVE_NUMPY = True
except ImportError:
    HAVE_NUMPY = False
    print("WARN: numpy nicht verfügbar.")


def _axilla_mask(mesh):
    """Axilla-Maske für Vertex und loop_triangles (Bbox-Triangelfacetten)."""
    mask = np.zeros(len(mesh.vertices), dtype=bool)
    mask_uv = np.zeros(len(mesh.loop_triangles), dtype=bool)
    for tri in mesh.loop_triangles:
        x_min, x_max = tri.co[:, 0].min(), tri.co[:, 0].max()
        y_min, y_max = tri.co[:, 1].min(), tri.co[:, 1].max()
        z_min, z_max = tri.co[:, 2].min(), tri.co[:, 2].max()
        if HAVE_NUMPY:
            if abs(x_min) > 0.10 and abs(x_min) < 0.20 and abs(y_min) < 0.15 and z_min > 1.1 and abs(x_max) < abs(x_min) + 0.06:
                mask_uv[tri.index] = True
                for v_idx in tri.vertices:
                    mask[v_idx] = True
        else:
            # numpy-frei: alle 3 Eckpunkte prüfen
            if z_min > 1.1 and abs(x_min) > 0.10 and abs(x_min) < 0.20 and abs(y_min) < 0.15:
                mask_uv[tri.index] = True
                if all(mask.get(v, False) for v in tri.vertices):
                    pass
                else:
                    mask_uv[tri.index] = False
    return mask, mask_uv


def _compute_normal_conflict(mesh):
    """Winkel zwischen Normalen bei triangulierten Paaren."""
    conflicting = []
    for tri in mesh.loop_triangles:
        if not _axilla_mask(mesh)[0][tri.vertices[0]] and not _axilla_mask(mesh)[0][tri.vertices[1]] and not _axilla_mask(mesh)[0][tri.vertices[2]]:
            continue
        n1 = tri.normals[0]
        n2 = tri.normals[1]
        n3 = tri.normals[2]
        for a, b in [(n1, n2), (n2, n3), (n1, n3)]:
            if a and b:
                dot = np.dot(a, b) if HAVE_NUMPY else (a[0]*b[0] + a[1]*b[1] + a[2]*b[2])
                if dot < -0.1:
                    conflicting.append((tri.index, max(tri.vertices), dot))
    return conflicting


def _soften_shoulder_normals(mesh, angle_thresh=65.0, radius=300, factor=50):
    """Blendende Normalen-Mittelung nur in Axilla-Zone."""
    conflicting = _compute_normal_conflict(mesh)
    filtered = [(t, v, d) for (t, v, d) in conflicting if degrees(np.arccos(d)) < angle_thresh if HAVE_NUMPY else (lambda a: degrees(a.rad if hasattr(a, 'rad') else np.arccos(a)))(d)]
    filtered_pairs = defaultdict(list)
    for t, v, d in filtered:
        t2 = mesh.loop_triangles[t]
        neighbors = [n for n in t2.neighbors if n != t and mesh.loop_triangles[n] is not None]
        for nb in neighbors:
            if nb in filtered_pairs:
                filtered_pairs[nb].append((t, d))
            else:
                filtered_pairs[nb] = [(t, d)]
    count = defaultdict(int)
    normals_data = mesh.normals
    for tri, v, d in filtered:
        neighbors = [n for n in tri.neighbors if n != -1 and mesh.loop_triangles[n] is not None]
        for nb in neighbors:
            if nb in filtered_pairs and (t, nb) not in [(i, j) for (i, j, _) in filtered if i == nb]:
                continue
            n1 = mesh.loop_triangles[tri].normals[0]
            n2 = mesh.loop_triangles[nb].normals[0]
            dist = np.linalg.norm(np.array(n1) - np.array(n2)) if HAVE_NUMPY else 0.0
            if dist > 0.01:
                n_blended = ((n1 + n2) * (radius - dist)) / (factor * radius + dist)
                normals_data.set_value(tri.vertices[0], n_blended)
                normals_data.set_value(tri.vertices[1], n_blended)
                normals_data.set_value(tri.vertices[2], n_blended)


def compute_normal_conflict(mesh):
    return _compute_normal_conflict(mesh)


def soften_shoulder_normals(mesh, angle_thresh=65.0, radius=300, factor=50):
    return _soften_shoulder_normals(mesh, angle_thresh, radius, factor)


def update_shoulder_fairing(pose_bone, target_angle=80.0):
    pass


class FairingNode(bpy.types.Node):
    bl_idname = "NODES.FairingNode"
    bl_label = "Fairing Node"
    bl_rtype = {'NAMESPACE', 'GLOBAL'}

    def __init__(self):
        super().__init__()
        self.outputs.new("ATTR", "Output")

    def process(self):
        pass


class SoftenNormalsNode(bpy.types.Node):
    bl_idname = "NODES.SoftlenNode"
    bl_label = "Soft Len Normals"
    bl_rtype = {'NAMESPACE', 'GLOBAL'}

    pass


def register():
    bpy.utils.register_class(FairingNode)
    bpy.utils.register_class(SoftlenNode)


def unregister():
    bpy.utils.unregister_class(FairingNode)
    bpy.utils.unregister_class(SoftlenNode)

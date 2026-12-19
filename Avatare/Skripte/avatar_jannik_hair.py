"""Jannik-only 3D groom: seeded skin roots, tapered fibres, evaluated-mesh binding."""

from math import cos, pi, sin
from random import Random

import bpy
import numpy as np
from mathutils import Vector


# Rest-space dimensions of Jannik's imported A-pose, in metres. Only the
# axillary fold needs a high sampling ceiling; don't oversample legs/arms at it.
_AXILLA_MAX = 340000
_ARM_MAX = 64900
_LEG_MAX = 57000
_FOOT_MAX = 18000
_RINGS = (0., .34, .68, 1.)
_CURL_RINGS = tuple(k/8 for k in range(9))
_BANDS = (  # Highest ceiling first if a triangle straddles two bands.
    # |x| min/max, y min/max, z min/max, proposal density ceiling
    (.155, .214, -.029, .081, 1.400, 1.496, _AXILLA_MAX),
    (0., 1., -1., 1., .145, .914, _LEG_MAX),
    (.332, .574, -1., 1., 1.09, 1.50, _ARM_MAX),
    (.060, .158, -.096, -.012, .032, .113, _FOOT_MAX),
)


def _smooth(lo, hi, x):
    a = max(0., min(1., (x-lo)/(hi-lo)))
    return a*a*(3-2*a)


def _axilla_radius(x, y, z):
    return ((x-.1845)/.0295)**2 + ((y-.026)/.055)**2 + ((z-1.448 + .84*(x-.1845))/.023)**2


def _region(p, n):
    x, y, z = p
    sign = 1 if x >= 0 else -1
    x = abs(x)
    if .155 < x < .214 and -.029 < y < .081 and 1.400 < z < 1.496:
        # Ellipse along the sloping roof of the actual hollow. The underside
        # and inward-normal gates reject the chest wall and front/rear lips.
        fold = _axilla_radius(x, y, z)
        hollow = _smooth(.36, .72, -n.z)*_smooth(.44, .84, -.60*n.x*sign - .80*n.z)
        if fold < 1. and hollow > 0.:
            return "axilla", _AXILLA_MAX*(1-_smooth(.24, 1., fold))*hollow
    if .332 < x < .574 and 1.09 < z < 1.50:
        # Bare proximal upper arm, then a soft start near the elbow (.387).
        t = _smooth(.332, .405, x)*(1-_smooth(.535, .574, x))
        arm = t*(39500 + (_ARM_MAX-39500)*_smooth(.385, .49, x))*(.76 + .24*abs(n.y))
        return "arm", arm
    if .145 < z < .91 and (.056 < x < .235 or z < .72):
        taper = _smooth(.15, .235, z)*(1-_smooth(.77, .914, z))
        taper *= _smooth(.015, .068, x) if z > .69 else 1
        return "leg", (48000 + (_LEG_MAX-48000)*abs(n.y))*taper
    if .060 < x < .158 and -.096 < y < -.012 and .032 < z < .113 and n.z > .34:
        # Both insteps only: positive-Z faces above the sole, behind the
        # forefoot/toe joint (y = -.106). Feather into bare skin at each edge.
        instep = ((x-.109)/.049)**2 + ((y+.054)/.042)**2
        density = _FOOT_MAX*(1-_smooth(.10, 1., instep))*_smooth(.34, .82, n.z)
        density *= _smooth(.032, .046, z)*(1-_smooth(.094, .113, z))
        if density > 0.:
            return "foot", density
    return None, 0.


def _proposal_density(p0, p1, p2):
    a, b = min(p0.x, p1.x, p2.x), max(p0.x, p1.x, p2.x)
    xlo = 0. if a <= 0. <= b else min(abs(a), abs(b))
    xhi = max(abs(a), abs(b))
    ylo, yhi = min(p0.y, p1.y, p2.y), max(p0.y, p1.y, p2.y)
    zlo, zhi = min(p0.z, p1.z, p2.z), max(p0.z, p1.z, p2.z)
    for xmin, xmax, ymin, ymax, zmin, zmax, density in _BANDS:
        if xlo < xmax and xhi > xmin and ylo < ymax and yhi > ymin and zlo < zmax and zhi > zmin:
            return density
    return 0.


def _strand_style(kind, root, rng):
    sign = 1 if root.x >= 0 else -1
    if kind == "axilla":
        # Follow the crease rather than combing the tuft down the upper arm.
        # Turn back into the hollow near the outer edge, and use short wisps.
        direction = Vector((sign*(.20 - 24*(abs(root.x)-.181)), .84 - 20*(root.y-.008), -.08))
        length, radius, lift = rng.triangular(.009, .021, .015), rng.uniform(.00022, .00035), rng.uniform(.19, .32)
        wave = rng.uniform(-.27, .27)
        weights = (.10, .22, .53, .15)
    elif kind == "arm":
        direction = Vector((sign*.72, -.07, -.76))
        length, radius, lift = rng.triangular(.007, .023, .014), rng.uniform(.00016, .00029), rng.uniform(.15, .28)
        wave = rng.uniform(-.14, .14)
        weights = (.25, .48, .24, .03)
    elif kind == "foot":
        direction = Vector((sign*.08, -1., -.30))
        length, radius, lift = rng.triangular(.004, .011, .007), rng.uniform(.00013, .00022), rng.uniform(.13, .23)
        wave = rng.uniform(-.11, .11)
        weights = (.32, .48, .18, .02)
    else:
        direction = Vector((sign*(.09 + .24*sin(19*root.z)), -.11, -1.))
        length, radius, lift = rng.triangular(.008, .028, .017), rng.uniform(.00017, .00030), rng.uniform(.13, .25)
        wave = rng.uniform(-.14, .14)
        weights = (.20, .49, .27, .04)
    sample = rng.random()
    palette = 0
    while palette < len(weights)-1 and sample >= weights[palette]:
        sample -= weights[palette]
        palette += 1
    direction += Vector(tuple(rng.uniform(-.26, .26) for _ in range(3)))
    return direction, length, radius, lift, wave, palette


def _material(name, colour):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*colour, 1)
    mat.use_nodes = True
    surface = mat.node_tree.nodes.get("Principled BSDF")
    surface.inputs["Base Color"].default_value = mat.diffuse_color
    surface.inputs["Roughness"].default_value = .73
    surface.inputs["Specular IOR Level"].default_value = .24
    return mat


class Groom:
    """Rebuild strand vertices in evaluated skin frames, once per strand."""
    def __init__(self, obj, body, corners, roots, offsets, sizes=None, smooth_roots=()):
        self.obj, self.body = obj, body
        self.corners = np.asarray(corners, dtype=np.int32)
        self.roots = np.asarray(roots, dtype=np.float32)
        self.strand_ids = None if sizes is None else np.repeat(np.arange(len(roots)), sizes)
        self.offsets = np.asarray(offsets, dtype=np.float32)
        if self.strand_ids is None:
            self.offsets = self.offsets.reshape(len(roots), -1, 3)
        self.skin_coords = np.empty((len(body.data.vertices), 3), dtype=np.float32)
        self.smooth_roots = np.asarray(smooth_roots, dtype=np.intp)
        self.skin_normals = np.empty_like(self.skin_coords) if len(self.smooth_roots) else None

    def sync(self, depsgraph):
        evaluated = self.body.evaluated_get(depsgraph)
        if len(evaluated.data.vertices) != len(self.skin_coords):
            raise ValueError("Janniks Haare benötigen unveränderte Vertex-Indizes.")
        evaluated.data.vertices.foreach_get("co", self.skin_coords.ravel())
        p0, p1, p2 = self.skin_coords[self.corners].transpose(1, 0, 2)
        e1, e2 = p1-p0, p2-p0

        def unit(v):
            return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-10)

        anchor = p0 + e1*self.roots[:, :1] + e2*self.roots[:, 1:]
        tangent, normal = unit(e1), unit(np.cross(e1, e2))
        if self.skin_normals is not None:
            # The root follows the evaluated triangle; the strand frame
            # follows the interpolated skin normal instead of a flat facet.
            evaluated.data.vertices.foreach_get("normal", self.skin_normals.ravel())
            ids = self.smooth_roots
            u, v = self.roots[ids].T[:, :, None]
            n0, n1, n2 = self.skin_normals[self.corners[ids]].transpose(1, 0, 2)
            n = unit(n0*(1.-u-v) + n1*u + n2*v)
            along = e1[ids]
            normal[ids] = n
            tangent[ids] = unit(along - n*np.sum(n*along, axis=1, keepdims=True))
        across = np.cross(normal, tangent)
        if self.strand_ids is None:
            result = anchor[:, None, :] + sum(
                axis[:, None, :] * self.offsets[:, :, i:i+1]
                for i, axis in enumerate((tangent, across, normal))
            )
        else:
            result = anchor[self.strand_ids]
            for i, axis in enumerate((tangent, across, normal)):
                result += axis[self.strand_ids] * self.offsets[:, i:i+1]
        self.obj.data.vertices.foreach_set("co", result.ravel())
        self.obj.data.update()


def _fibre_faces(ring_count):
    return tuple((a0, a1, a1+3, a0+3)
                 for step in range(ring_count-1) for side in range(3)
                 for a0, a1 in [(3*step+side, 3*step+(side+1)%3)])


def _curl(root, n, length, lift, wave, phase):
    # Short fine wisps at the edge, longer lifting fibres in the hollow.
    core = 1 - _smooth(.13, .94, _axilla_radius(abs(root.x), root.y, root.z))
    sign = 1 if root.x >= 0 else -1
    core *= _smooth(.30, .67, -n.z)*_smooth(.32, .78, -.60*n.x*sign-.80*n.z)
    length *= .30 + 1.04*core
    lift *= .42 + .79*core
    curl = (.066 + .062*core) * (1 + abs(wave))
    stations = []
    for t in _CURL_RINGS:
        angle = 2*pi*.84*t
        grow = _smooth(0., .40, t)
        bend = wave*sin(t*pi*.90)*t + curl*grow*(sin(phase+angle) - sin(phase))
        height = lift*sin(t*pi*.73) + .64*curl*grow*(cos(phase+angle) - cos(phase))
        taper = (.10 + .90*_smooth(0., .14, t))*(1-.98*t**1.45)
        stations.append((t, bend, max(0., height), taper))
    return length, .32 + .68*core, stations


def _candidates(skin):
    sampler, styling = Random(934183), Random(934184)
    for tri in skin.loop_triangles:
        ids = tuple(tri.vertices)
        p0, p1, p2 = (skin.vertices[i].co for i in ids)
        # Bounds only select a proposal; the actual density is tested at each
        # root. Even triangles crossing a region boundary are sampled fairly.
        proposal = _proposal_density(p0, p1, p2)
        if not proposal:
            continue
        a, c = p1-p0, p2-p0
        cross = a.cross(c)
        if cross.length < 1e-8:
            continue
        n = cross.normalized()
        expected = .5*cross.length*proposal
        num = int(expected) + (sampler.random() < expected % 1)
        face_axis = a.normalized()
        for _ in range(num):
            u, v = sampler.random(), sampler.random()
            if u+v > 1:
                u, v = 1-u, 1-v
            root = p0+a*u+c*v
            kind, density = _region(root, n)
            if sampler.random()*proposal >= density:
                continue
            yield kind, root, ids, u, v, n, a, face_axis, _strand_style(kind, root, styling), styling.uniform(0., 2*pi)


def _balanced_axilla(candidates):
    """Keep the same local population on both sides, without mirroring strands."""
    pockets = {}
    for candidate in candidates:
        kind, root, *_ = candidate
        if kind != "axilla":
            yield candidate
            continue
        # Anatomical strata, not image coordinates or lighting-dependent density.
        pocket = (int((abs(root.x)-.155)/.014), int((root.y+.029)/.023))
        pair = pockets.setdefault(pocket, ([], []))
        pair[int(root.x < 0)].append(candidate)
    for left, right in pockets.values():
        target = min(len(left), len(right))
        for side in (left, right):
            # Use the random phase as a stable rank so thinning does not favour a triangle.
            yield from sorted(side, key=lambda fibre: fibre[-1])[:target]


def attach_hair(solver, *, still_finish=False, include_axilla=True):
    body = solver.body
    if body.name.split(".")[0] != "JannikSchumann_Body":
        raise ValueError("Dieser Groom ist ausschließlich für Janniks Basismodell.")
    allowed_fairing = getattr(solver, "axilla_fairing", (None,))[0]
    if any(mod.type not in {"ARMATURE", "CORRECTIVE_SMOOTH"} and mod != allowed_fairing
           for mod in body.modifiers):
        raise ValueError("Janniks Haare benötigen eine topologieerhaltende Hautdeformation.")
    skin = body.data
    skin.calc_loop_triangles()
    verts, faces, corner_ids, coords, offsets, materials = [], [], [], [], [], []
    sizes = [] if still_finish else None
    smooth_roots = []
    skin_normals = [vertex.normal.copy() for vertex in skin.vertices] if still_finish else None
    counts = dict(arm=0, leg=0, axilla=0, foot=0)
    axilla_counts = [0, 0]
    stations = tuple((t, sin(t*pi*.90)*t, sin(t*pi*.73), 1-.98*t**1.45) for t in _RINGS)
    short_faces, curl_faces = _fibre_faces(len(_RINGS)), _fibre_faces(len(_CURL_RINGS))
    candidates = _candidates(skin)
    if include_axilla and getattr(solver, "axilla_finish", False):
        candidates = _balanced_axilla(candidates)
    for kind, root, ids, u, v, n, a, face_axis, style, phase in candidates:
        if kind == "axilla" and not include_axilla:
            continue
        direction, length, radius, lift, wave, palette = style
        if kind == "axilla":
            axilla_counts[int(root.x < 0)] += 1
        counts[kind] += 1
        curly = still_finish and kind == "axilla"
        normal, axis = n, face_axis
        if curly:
            n0, n1, n2 = (skin_normals[i] for i in ids)
            normal = (n0*(1-u-v) + n1*u + n2*v).normalized()
            axis = (a - normal*a.dot(normal)).normalized()
            length, feather, path = _curl(root, normal, length, lift, wave, phase)
            radius *= feather
            smooth_roots.append(len(coords))
        else:
            path = tuple((t, wave*bend, lift*height, taper) for t, bend, height, taper in stations)
        across_axis = normal.cross(axis)
        tangent = direction - normal*direction.dot(normal)
        tangent = tangent.normalized() if tangent.length > 1e-5 else axis
        across = normal.cross(tangent)
        if kind == "axilla":
            # Bound the whole fibre, including its section radius.
            sign = 1 if root.x >= 0 else -1
            drift = max(sign*(tangent.x*t + across.x*bend + normal.x*height)
                        for t, bend, height, _ in path)
            if drift > 0.:
                length = min(length, (.215 - abs(root.x) - radius - .00020)/drift)
        start = len(verts)
        corner_ids.append(ids)
        coords.append((u, v))
        section = tuple(across*cos(phase + 2*pi*side/3) + normal*sin(phase + 2*pi*side/3)
                        for side in range(3))
        for t, bend, height, taper in path:
            delta_center = length*(tangent*t + across*bend + normal*height)
            if not curly:
                delta_center -= normal*.00020
            for radial in section:
                delta = delta_center + radius*taper*radial
                offsets.append((delta.dot(axis), delta.dot(across_axis), delta.dot(normal)))
                verts.append(root + delta)
        if sizes is not None:
            sizes.append(3*len(path))
        faces_per_fibre = curl_faces if curly else short_faces
        faces.extend((start+i, start+j, start+k, start+l) for i, j, k, l in faces_per_fibre)
        materials.extend([palette]*len(faces_per_fibre))
    if not all(counts[region] for region in counts if include_axilla or region != "axilla"):
        raise ValueError("Janniks Basisgeometrie liefert nicht alle angeforderten Haarregionen.")
    mesh = bpy.data.meshes.new("Jannik – einzelne 3D-Körperhaare")
    mesh.from_pydata(verts, [], faces)
    shades = (((.055, .032, .016), (.033, .018, .0085), (.021, .011, .005), (.014, .007, .003))
               if still_finish else
               ((.096, .074, .043), (.055, .042, .023), (.032, .024, .013), (.022, .016, .009)))
    for i, colour in enumerate(shades):
        mesh.materials.append(_material(f"Jannik – Melanin {i+1}", colour))
    mesh.polygons.foreach_set("material_index", materials)
    mesh.polygons.foreach_set("use_smooth", np.ones(len(faces), dtype=np.bool_))
    mesh.update()
    obj = bpy.data.objects.new(mesh.name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.matrix_world = body.matrix_world.copy()
    for zone, count in counts.items():
        obj[f"fibres_{zone}"] = count
    obj["fibres_axilla_left"], obj["fibres_axilla_right"] = axilla_counts
    print("JANNIK_HAIR", counts, flush=True)
    return Groom(obj, body, corner_ids, coords, offsets, sizes, smooth_roots)

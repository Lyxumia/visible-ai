#!/usr/bin/env python3
"""Mateo procedural curly hair — hundreds of thin 3D lock strands over a scalp core.

Pure opaque geometry for FYD-09 / Android / Godot GL Compatibility (no alpha cards,
no blended transparency, one material, one mesh):
* one closed dark-brown scalp shell that follows the real head shape with lifted
  crown/front volume, short sides over the ears and a tucked hairline rim;
* ~380 thin strand tubes grouped into wavy curl locks:
  - a full-length base layer flowing from the crown to the hairline,
  - a shorter lifted top layer producing visible S-curls and a broken silhouette,
  - a few curling fringe/temple locks at the hairline (kept well above eyebrows).

Everything derives from the body mesh (BVHTree ray casts) and the rig's `head`
bone. Deterministic seed, only bpy/mathutils. No dependency on Short02.

API:
    import mpfb_curly_hair as ch
    mat = ch.create_curly_hair_material(TEX / "hair_strands.png")   # M_Hair (opaque)
    hair = ch.build_curly_hair(rig, mat, seed=17, body=body)        # -> Mateo_Hair
"""
from __future__ import annotations

import math
import random

import bpy
from mathutils import Quaternion, Vector
from mathutils.bvhtree import BVHTree

SEED_DEFAULT = 17
HAIR_OBJECT = "Mateo_Hair"
HEAD_GROUP = "head"

CAP_RINGS = 14
CAP_SEGMENTS = 44
CAP_TUCK = -0.0015

STRAND_SIDES = 3
STRAND_RINGS = 5                     # 5 ring samples + tapered tip (dense fine curls)
BASE_LOCK_TARGET = 80
CROWN_LOCK_TARGET = 98
TOP_LOCK_TARGET = 108
FRINGE_LOCK_TARGET = 28
FRONT_FILL_TARGET = 46
EDGE_LOCK_TARGET = 470

CENTER = Vector((0.0, -0.045, 1.755))


def _clamp01(x):
    return 0.0 if x < 0.0 else (1.0 if x > 1.0 else x)


def _smoothstep(x, a, b):
    if a == b:
        return 1.0 if x >= b else 0.0
    t = _clamp01((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def _lerp(a, b, t):
    return a + (b - a) * t


def _dir(theta, phi):
    s = math.sin(theta)
    return Vector((s * math.sin(phi), -s * math.cos(phi), math.cos(theta)))


def _azimuth(v):
    return math.atan2(v.x, -v.y)


def _hairline_z(az):
    """Hairline height by azimuth (0 = front, ±pi = back). Short sides over the ears.

    The front edge is slightly lower and broken up by a small asymmetric wobble so it
    reads as a natural curly hairline instead of a straight "swim-cap" rim.
    """
    a = abs(az)
    if a <= math.radians(50.0):
        base = _lerp(1.797, 1.775, _smoothstep(a / math.radians(50.0), 0.0, 1.0))
    elif a <= math.radians(74.0):
        base = _lerp(1.775, 1.745, _smoothstep((a - math.radians(50.0)) / math.radians(24.0), 0.0, 1.0))
    elif a <= math.radians(112.0):
        base = _lerp(1.745, 1.735, _smoothstep((a - math.radians(74.0)) / math.radians(38.0), 0.0, 1.0))
    elif a <= math.radians(152.0):
        u = (a - math.radians(112.0)) / math.radians(40.0)
        base = _lerp(1.735, 1.668, _smoothstep(u, 0.0, 1.0))
    else:
        u = (a - math.radians(152.0)) / math.radians(28.0)
        base = _lerp(1.668, 1.642, _smoothstep(u, 0.0, 1.0))
    if a < math.radians(100.0):
        front = 1.0 - _smoothstep(a, math.radians(70.0), math.radians(100.0))
        base += front * (0.0030 * math.cos(az * 6.0 + 0.4)
                         + 0.0018 * math.cos(az * 13.0 - 1.0)
                         + 0.0010 * math.cos(az * 19.0 + 0.7))
    return base


def _shell_offset(p, n, az=None):
    if az is None:
        az = _azimuth(p - CENTER)
    z = p.z
    hl = _hairline_z(az)
    extent = z - hl
    if extent < -0.002:
        return CAP_TUCK
    # low-profile root layer: the visible hair silhouette should come from the curls, not a cap
    top = _smoothstep(z, 1.70, 1.79) * 0.002 + _smoothstep(z, 1.775, 1.845) * 0.004
    front_lift = 0.0015 * _smoothstep(max(0.0, -n.y), 0.25, 0.80) * _smoothstep(extent, 0.0, 0.030)
    core = 0.0018 + top + front_lift
    rim = _smoothstep(extent, -0.001, 0.012)
    return _lerp(CAP_TUCK, core, rim)


# --------------------------------------------------------------------------- scalp rays
def _head_tree(body):
    me = body.data
    verts = [tuple(v.co) for v in me.vertices]
    polys = []
    for poly in me.polygons:
        idx = tuple(poly.vertices)
        if all(me.vertices[i].co.z >= 1.58 for i in idx):
            polys.append(idx)
    return BVHTree.FromPolygons(verts, polys) if polys else None


def _ray(tree, direction, reach=0.40):
    d = direction.normalized()
    hit = tree.ray_cast(CENTER + d * reach, -d)
    if hit is None:
        return None
    loc, normal, _i, _d = hit
    return Vector(loc), Vector(normal)


def _oriented_face(verts, faces, ids, ref):
    ids = list(ids)
    p0, p1, p2 = verts[ids[0]], verts[ids[1]], verts[ids[2]]
    n = (p1 - p0).cross(p2 - p0)
    centroid = sum((verts[i] for i in ids), Vector()) / len(ids)
    if n.dot(centroid - ref) < 0.0:
        ids.reverse()
    faces.append(tuple(ids))


# --------------------------------------------------------------------------- shell
def _build_shell(verts, faces, uvs, tree):
    phi_count = CAP_SEGMENTS
    rim_cache = []
    for j in range(phi_count):
        phi = 2.0 * math.pi * j / phi_count
        lo, hi = 0.0, math.radians(146.0)
        for _ in range(18):
            mid = 0.5 * (lo + hi)
            hit = _ray(tree, _dir(mid, phi))
            if hit is None:
                hi = mid
                continue
            p, _n = hit
            if p.z > _hairline_z(_azimuth(p - CENTER)):
                lo = mid
            else:
                hi = mid
        rim_cache.append(lo)
    pole_hit = _ray(tree, _dir(0.0, 0.0))
    if pole_hit is None:
        raise RuntimeError("hair shell pole raycast failed")
    pole_p, pole_n = pole_hit
    verts.append(pole_p + pole_n * _shell_offset(pole_p, pole_n, 0.0))
    uvs.append((0.5, 0.25))
    ring_ids = []
    for i in range(1, CAP_RINGS + 1):
        row = []
        for j in range(phi_count):
            phi = 2.0 * math.pi * j / phi_count
            theta = rim_cache[j] * (i / CAP_RINGS)
            hit = _ray(tree, _dir(theta, phi))
            if hit is None:
                row.append(None)
                continue
            p, n = hit
            az = _azimuth(p - CENTER)
            off = _shell_offset(p, n, az)
            ext = p.z - _hairline_z(az)
            bump = 0.0022 * _smoothstep(ext, 0.002, 0.030) * (
                math.sin(phi * 7.0 + theta * 11.0) * 0.50
                + math.sin(phi * 13.0 - theta * 7.0 + 1.3) * 0.32
                + math.sin(phi * 3.0 + theta * 19.0 + 2.1) * 0.18
            )
            row.append(len(verts))
            verts.append(p + n * (off + bump))
            uvs.append(((phi / (2.0 * math.pi)) * 6.5, 0.10 + 2.40 * (theta / max(1e-5, rim_cache[j]))))
        ring_ids.append(row)
    for j in range(phi_count):
        jn = (j + 1) % phi_count
        a, b = ring_ids[0][j], ring_ids[0][jn]
        if a is not None and b is not None:
            _oriented_face(verts, faces, [0, a, b], CENTER)
    for i in range(CAP_RINGS - 1):
        for j in range(phi_count):
            jn = (j + 1) % phi_count
            a, b = ring_ids[i][j], ring_ids[i][jn]
            c, d = ring_ids[i + 1][jn], ring_ids[i + 1][j]
            if None in (a, b, c, d):
                continue
            _oriented_face(verts, faces, [a, b, c, d], CENTER)


# --------------------------------------------------------------------------- lock paths
def _flow_dir(p, n, swirl0, step_i):
    r = p - CENTER
    rl = max(1e-5, r.length)
    theta = math.acos(max(-1.0, min(1.0, r.z / rl)))
    phi = math.atan2(r.x, -r.y)
    south = Vector((math.cos(theta) * math.sin(phi), -math.cos(theta) * math.cos(phi), -math.sin(theta)))
    east = Vector((math.cos(phi), math.sin(phi), 0.0))
    ang = swirl0 + 0.28 * math.sin(phi * 2.4 + step_i * 0.22 + 0.8) + 0.16 * math.sin(step_i * 0.55 + swirl0 * 2.0)
    T = south * math.cos(ang) + east * math.sin(ang)
    T = T - n * T.dot(n)
    if T.length < 0.2:
        T = south - n * south.dot(n)
    if T.length < 0.1:
        T = Vector((1.0, 0.0, 0.0)) - n * n.x
    T.normalize()
    B = n.cross(T)
    if B.length < 0.1:
        B = n.cross(Vector((0.0, 1.0, 0.0)))
    B.normalize()
    return T, B


def _trace_lock(tree, p0, n0, swirl0, length_max, stop_at_hairline, dip_front, step=0.0055):
    """March a lock centreline over the scalp (optionally stopping at the hairline)."""
    p, n = p0, n0
    samples = []
    for step_i in range(48):
        if (len(samples) * step) >= length_max:
            break
        T, B = _flow_dir(p, n, swirl0, step_i)
        samples.append((p.copy(), n.copy(), T.copy(), B.copy()))
        raw = p + T * step
        hit = _ray(tree, raw - CENTER)
        if hit is None:
            break
        ps, ns = hit
        az = _azimuth(ps - CENTER)
        if stop_at_hairline:
            front_w = 1.0 - _smoothstep(abs(az), math.radians(36.0), math.radians(64.0))
            if ps.z < _hairline_z(az) - dip_front * front_w:
                break
        p, n = ps, ns
    if len(samples) < 4:
        return None, None
    pts = [s[0] for s in samples]
    cum = [0.0]
    for i in range(1, len(pts)):
        cum.append(cum[-1] + (pts[i] - pts[i - 1]).length)
    if cum[-1] < 0.018:
        return None, None
    return samples, cum


def _sample(samples, cum, f):
    total = cum[-1]
    target = max(0.0, min(total, total * f))
    if target <= 0.0:
        return samples[0]
    if target >= total:
        return samples[-1]
    lo, hi = 0, len(cum) - 1
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        if cum[mid] <= target:
            lo = mid
        else:
            hi = mid
    seg = max(1e-6, cum[hi] - cum[lo])
    fseg = (target - cum[lo]) / seg
    a, b = samples[lo], samples[hi]
    return tuple((a[k] * (1.0 - fseg) + b[k] * fseg) for k in range(4))


def _lock_ring_samples(tree, samples, cum, wave_amp, wave_freq, phase, topness, tip_lift,
                       lift_base, curl_twist=0.0, n_rings=STRAND_RINGS):
    """Evaluate RINGS cluster-centre samples along the lock with lateral S-wave and shell lift."""
    rings = []
    for i in range(n_rings + 1):            # include t=1.0 sample for the tip
        t = i / n_rings
        base_p, base_n, T0, B0 = _sample(samples, cum, min(1.0, t))
        env = 0.25 + 0.75 * _smoothstep(t, 0.0, 0.22)
        wave = wave_amp * math.sin(2.0 * math.pi * wave_freq * t + phase) * env
        # curl twist adds a perpendicular loop near the tip for curly ends
        twist = curl_twist * math.sin(math.pi * max(0.0, (t - 0.45) / 0.55)) * _smoothstep(t, 0.45, 0.85)
        # secondary in/out normal wave gives the locks a rounder 3D curl instead of flat ribbons
        normal_curl = 0.0010 * math.sin(2.0 * math.pi * wave_freq * 1.15 * t + phase * 1.3) * env
        raw = base_p + B0 * wave + T0 * twist
        hit = _ray(tree, raw - CENTER)
        ps, ns = hit if hit is not None else (base_p, base_n)
        az = _azimuth(ps - CENTER)
        off = _shell_offset(ps, ns, az)
        # minimum clearance above the skin near the hairline so strands never sink into forehead
        core_off = max(off, 0.0010)
        root_embed = -0.0018 * (1.0 - _smoothstep(t, 0.0, 0.16))
        extra = (root_embed + lift_base * _smoothstep(t, 0.0, 0.15)
                 + 0.0020 * math.sin(math.pi * t) + normal_curl + tip_lift * (t ** 2.4))
        center = ps + ns * max(0.0009, core_off + extra)
        tang = T0 - ns * T0.dot(ns)
        if tang.length < 0.15:
            tang = T0
        tang.normalize()
        side = ns.cross(tang)
        if side.length < 0.1:
            side = B0
        side.normalize()
        rings.append((center, ns.copy(), side.copy(), max(0.0009, core_off + extra), t))
    return rings


def _add_strand(verts, faces, uvs, points, radii, base_ns, sides=STRAND_SIDES):
    """Append a tapered K-sided tube along `points` (rings + tip point)."""
    n = len(points) - 1                   # last point is the tip
    if n < 2:
        return
    K = sides
    first = len(verts)
    rings_ids = []
    for i in range(n):
        t = i / max(1, n - 1)
        p = points[i]
        prev_p = points[max(0, i - 1)]
        next_p = points[min(n, i + 1)]
        tang = next_p - prev_p
        if tang.length < 1e-7:
            tang = Vector((0.0, 0.0, -1.0))
        tang.normalize()
        ref = base_ns[min(i, len(base_ns) - 1)]
        U = ref - tang * ref.dot(tang)
        if U.length < 0.15:
            U = tang.cross(Vector((1.0, 0.0, 0.0)))
            if U.length < 0.15:
                U = tang.cross(Vector((0.0, 1.0, 0.0)))
        U.normalize()
        V = tang.cross(U).normalized()
        r = radii[i]
        ids = []
        for k in range(K):
            a = 2.0 * math.pi * k / K
            pt = p + U * (math.cos(a) * r) + V * (math.sin(a) * r * 0.82)
            ids.append(len(verts))
            verts.append(pt)
            uvs.append((0.5 + 0.35 * math.cos(a), 0.35 + 0.55 * t))
        rings_ids.append(ids)
    # side quads
    for i in range(n - 1):
        ref = (points[i] + points[i + 1]) * 0.5
        for k in range(K):
            kn = (k + 1) % K
            a, b = rings_ids[i][k], rings_ids[i][kn]
            c, d = rings_ids[i + 1][kn], rings_ids[i + 1][k]
            _oriented_face(verts, faces, [a, b, c, d], ref)
    # tip fan
    tip_id = len(verts)
    verts.append(points[n])
    uvs.append((0.5, 0.96))
    last = rings_ids[-1]
    ref = (points[n - 1] + points[n]) * 0.5
    for k in range(K):
        kn = (k + 1) % K
        _oriented_face(verts, faces, [last[k], last[kn], tip_id], ref)


def _build_lock_cluster(verts, faces, uvs, tree, rng, p0, n0, params,
                        n_rings=STRAND_RINGS, sides=STRAND_SIDES):
    swirl0, length, stop_hairline, dip_front, wave_amp, wave_freq, lift_base, tip_lift, \
        cluster_width, cluster_depth, n_strands, topness, curl_twist = params
    samples, cum = _trace_lock(tree, p0, n0, swirl0, length, stop_hairline, dip_front)
    if samples is None:
        return 0
    phase = rng.uniform(0.0, 2.0 * math.pi)
    rings = _lock_ring_samples(tree, samples, cum, wave_amp, wave_freq, phase, topness,
                               tip_lift, lift_base, curl_twist, n_rings=n_rings)
    if len(rings) < n_rings + 1:
        return 0
    made = 0
    for sj in range(n_strands):
        frac = ((sj + 0.5) / n_strands - 0.5)          # -0.5 .. +0.5 across lock width
        lat0 = frac * cluster_width * rng.uniform(0.82, 1.15) + rng.gauss(0.0, 0.0012)
        rad0 = rng.uniform(-0.35, 0.35) * cluster_depth
        pmix = rng.uniform(0.0, 2.0 * math.pi)
        w_amp = rng.uniform(0.0006, 0.0013)
        w_freq = rng.uniform(0.70, 1.35)
        base_r = (0.00172 + 0.00050 * topness) * rng.uniform(0.86, 1.15)
        base_ns = []
        points = []
        radii = []
        for i, (c, ns, side, total_off, t) in enumerate(rings):
            lat = lat0 * (1.0 - 0.28 * t)
            wiggle = w_amp * math.sin(2.0 * math.pi * w_freq * t + pmix) * (0.25 + 0.75 * t)
            rad = rad0 * (1.0 - 0.25 * t) + wiggle
            base_skin_point = c - ns * total_off
            total = max(0.0011, total_off + rad)
            points.append(base_skin_point + ns * total + side * lat)
            base_ns.append(ns)
        # tapered tip: continue from the last ring along the local flow with a small curl offset
        c_last, ns_last, side_last, off_last, t_last = rings[-1]
        last_pt = points[-2]
        tip_dir = (last_pt - points[-3]).normalized() if len(points) >= 3 else Vector((0, 0, -1))
        tip_len = rng.uniform(0.0016, 0.0035)
        tip = last_pt + tip_dir * tip_len + side_last * (lat0 * 0.15) + ns_last * (0.0005 * rng.uniform(-1.0, 1.2))
        points[-1] = tip
        # one smoothing pass removes ring-step kinks while preserving the lock curl
        for _pass in range(1):
            for pi in range(1, len(points) - 1):
                points[pi] = points[pi - 1] * 0.22 + points[pi] * 0.56 + points[pi + 1] * 0.22
        radii = [base_r * (0.70 + 0.30 * _smoothstep(i / n_rings, 0.0, 0.15))
                 * (1.0 - 0.50 * _smoothstep(i / n_rings, 0.55, 0.95))
                 for i in range(n_rings)]
        _add_strand(verts, faces, uvs, points, radii, base_ns, sides=sides)
        made += 1
    return made


# --------------------------------------------------------------------------- material
def create_hair_base_material(texture_path=None, name="M_Hair_Base"):
    """Matte under-layer visible in the gaps between locks; textured like the strands so
    exposed hairline patches read as dense dark roots, not a flat swim-cap band."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.use_backface_culling = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.030, 0.020, 0.013, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.84
    bsdf.inputs["Metallic"].default_value = 0.0
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.10
    if texture_path is not None:
        t = nt.nodes.new("ShaderNodeTexImage")
        im = bpy.data.images.load(str(texture_path), check_existing=True)
        im.colorspace_settings.name = "sRGB"
        t.image = im
        nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


def create_curly_hair_material(texture_path=None, name="M_Hair"):
    """Opaque dark-brown hair material (no alpha, backface culling, mild sheen)."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.use_backface_culling = True
    try:
        mat.blend_method = "OPAQUE"
    except Exception:
        pass
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = 0.66
    bsdf.inputs["Metallic"].default_value = 0.0
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.20
    if texture_path is not None:
        t = nt.nodes.new("ShaderNodeTexImage")
        im = bpy.data.images.load(str(texture_path), check_existing=True)
        im.colorspace_settings.name = "sRGB"
        t.image = im
        nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = (0.025, 0.014, 0.008, 1.0)
    return mat


def _material_texture(material):
    """Return the image path/texture of a strand material (for the matte base)."""
    try:
        for node in material.node_tree.nodes:
            if node.type == "TEX_IMAGE" and node.image is not None:
                return node.image.filepath_from_user() or node.image.filepath
    except Exception:
        pass
    return None


# --------------------------------------------------------------------------- main entry
def build_curly_hair(rig, material, seed=SEED_DEFAULT, body=None, base_material=None):
    """Build and return `Mateo_Hair` (opaque strand locks + scalp shell, one material)."""
    rng = random.Random(seed)
    if body is None:
        for ob in bpy.data.objects:
            if ob.type == "MESH" and ob.parent == rig and ob.name.startswith("Mateo_Body"):
                body = ob
                break
    if body is None:
        raise RuntimeError("no body mesh found for the hair build")
    tree = _head_tree(body)
    if tree is None:
        raise RuntimeError("empty head BVH for hair build")

    for ob in list(bpy.data.objects):
        if ob.name == HAIR_OBJECT:
            m = ob.data
            bpy.data.objects.remove(ob, do_unlink=True)
            if m is not None and m.users == 0:
                bpy.data.meshes.remove(m)
    for m in list(bpy.data.meshes):
        if m.name == HAIR_OBJECT and m.users == 0:
            bpy.data.meshes.remove(m)

    if base_material is None:
        # dark matte root layer: gaps between curls should read as shadowed roots, not a painted cap
        base_material = create_hair_base_material(None)
    verts, faces, uvs = [], [], []
    _build_shell(verts, faces, uvs, tree)
    shell_face_count = len(faces)
    shell_tris = sum(len(f) - 2 for f in faces)

    locks = 0
    strands = 0

    def seeded_anchor(max_theta, min_hairline_margin):
        for _ in range(30):
            theta = math.acos(1.0 - rng.random() * (1.0 - math.cos(max_theta)))
            phi = rng.uniform(0.0, 2.0 * math.pi)
            hit = _ray(tree, _dir(theta, phi))
            if hit is None:
                continue
            p, n = hit
            if p.z < _hairline_z(_azimuth(p - CENTER)) + min_hairline_margin:
                continue
            return p, n
        return None, None

    # A) full-length base locks: upper crown -> hairline, layered around all sides
    for _ in range(BASE_LOCK_TARGET):
        p, n = seeded_anchor(math.radians(48.0), 0.009)
        if p is None:
            continue
        topness = _smoothstep(p.z, 1.80, 1.845)
        params = (
            rng.uniform(-0.42, 0.42),
            rng.uniform(0.075, 0.112),
            True, 0.004,
            rng.uniform(0.0090, 0.0150),
            rng.uniform(0.75, 1.25),
            rng.uniform(0.0040, 0.0070),
            rng.uniform(0.0070, 0.0140),
            rng.uniform(0.013, 0.020),
            rng.uniform(0.0018, 0.0040),
            5,
            topness,
            rng.uniform(-0.007, 0.007),
        )
        got = _build_lock_cluster(verts, faces, uvs, tree, rng, p, n, params)
        strands += got
        locks += 1 if got else 0

    # A2) crown whorl layer: short curls radiating from the top so the core never looks bare
    for _ in range(CROWN_LOCK_TARGET):
        p, n = seeded_anchor(math.radians(34.0), 0.014)
        if p is None:
            continue
        params = (
            rng.uniform(-0.75, 0.75),
            rng.uniform(0.022, 0.042),
            False, 0.0,
            rng.uniform(0.0065, 0.0110),
            rng.uniform(1.05, 1.70),
            rng.uniform(0.0040, 0.0068),
            rng.uniform(0.0055, 0.0105),
            rng.uniform(0.011, 0.018),
            rng.uniform(0.0018, 0.0036),
            4,
            1.0,
            rng.uniform(-0.008, 0.008),
        )
        got = _build_lock_cluster(verts, faces, uvs, tree, rng, p, n, params)
        strands += got
        locks += 1 if got else 0

    # B) shorter, lifted top/side curl locks: broken, wavy silhouette
    for _ in range(TOP_LOCK_TARGET):
        p, n = seeded_anchor(math.radians(82.0), 0.018)
        if p is None:
            continue
        topness = _smoothstep(p.z, 1.78, 1.845)
        params = (
            rng.uniform(-0.68, 0.68),
            rng.uniform(0.028, 0.050),
            False, 0.0,
            rng.uniform(0.0070, 0.0120),
            rng.uniform(1.05, 1.75),
            rng.uniform(0.0048, 0.0085),
            rng.uniform(0.0065, 0.0115),
            rng.uniform(0.011, 0.019),
            rng.uniform(0.0022, 0.0048),
            4,
            topness,
            rng.uniform(-0.008, 0.008),
        )
        got = _build_lock_cluster(verts, faces, uvs, tree, rng, p, n, params)
        strands += got
        locks += 1 if got else 0

    # C) curling fringe/temple locks around the hairline (kept well above the brows)
    for k in range(FRINGE_LOCK_TARGET):
        if k % 2 == 0:
            half = math.radians(rng.uniform(4.0, 52.0))
        else:
            half = -math.radians(rng.uniform(4.0, 52.0))
        theta = math.radians(rng.uniform(50.0, 76.0))
        phi0 = half
        hit = None
        for _ in range(24):
            hit = _ray(tree, _dir(theta, phi0))
            if hit is None:
                break
            p, n = hit
            az = _azimuth(p - CENTER)
            if p.z >= _hairline_z(az) + 0.005:
                break
            theta -= math.radians(2.0)
            hit = None
        if hit is None:
            continue
        p, n = hit
        params = (
            (1.0 if k % 2 == 0 else -1.0) * rng.uniform(0.35, 0.85),
            rng.uniform(0.020, 0.032),
            True, 0.004,
            rng.uniform(0.0040, 0.0068),
            rng.uniform(0.90, 1.40),
            rng.uniform(0.0030, 0.0052),
            rng.uniform(0.0040, 0.0080),
            rng.uniform(0.009, 0.015),
            rng.uniform(0.0016, 0.0034),
            4,
            0.55,
            rng.uniform(0.0005, 0.0045),
        )
        got = _build_lock_cluster(verts, faces, uvs, tree, rng, p, n, params)
        strands += got
        locks += 1 if got else 0

    # D) frontal/crown filler curls covering any shell gaps above the forehead
    for _ in range(FRONT_FILL_TARGET):
        p = n = None
        for _try in range(26):
            theta = math.acos(1.0 - rng.random() * (1.0 - math.cos(math.radians(62.0))))
            phi = rng.uniform(-math.radians(112.0), math.radians(112.0))
            hit = _ray(tree, _dir(theta, phi))
            if hit is None:
                continue
            pp, nn = hit
            if pp.z >= _hairline_z(_azimuth(pp - CENTER)) + 0.006:
                p, n = pp, nn
                break
        if p is None:
            continue
        topness = _smoothstep(p.z, 1.78, 1.845)
        params = (
            rng.uniform(-0.36, 0.36),
            rng.uniform(0.028, 0.050),
            True, 0.001,
            rng.uniform(0.0050, 0.0090),
            rng.uniform(0.90, 1.40),
            rng.uniform(0.0040, 0.0070),
            rng.uniform(0.0060, 0.0110),
            rng.uniform(0.011, 0.018),
            rng.uniform(0.0018, 0.0034),
            4,
            topness,
            rng.uniform(-0.005, 0.005),
        )
        got = _build_lock_cluster(verts, faces, uvs, tree, rng, p, n, params)
        strands += got
        locks += 1 if got else 0

    # E) short hairline/edge curls: small rounded clumps draped over the rim all around
    #    the head so the shell edge never shows as a smooth "helmet band".
    for k in range(EDGE_LOCK_TARGET):
        # bias slightly toward the front and temples, still covering sides/back
        if k % 3 == 0:
            phi = rng.uniform(-math.radians(70.0), math.radians(70.0))
        else:
            phi = rng.uniform(-math.pi, math.pi)
        margin = rng.uniform(0.006, 0.026)
        lo, hi = 0.0, math.radians(130.0)
        hit = None
        for _ in range(16):
            mid = 0.5 * (lo + hi)
            h = _ray(tree, _dir(mid, phi))
            if h is None:
                hi = mid
                continue
            pp, nn = h
            az = _azimuth(pp - CENTER)
            if pp.z > _hairline_z(az) + margin:
                lo = mid
            else:
                hi = mid
        h = _ray(tree, _dir(0.5 * (lo + hi), phi))
        if h is None:
            continue
        p, n = h
        az = _azimuth(p - CENTER)
        if p.z < _hairline_z(az) - 0.002:
            continue
        # front locks dip a little below the rim; side/back locks stop just under it
        front_bias = 1.0 - _smoothstep(abs(az), math.radians(55.0), math.radians(95.0))
        params = (
            rng.uniform(-0.62, 0.62),
            rng.uniform(0.026, 0.046),
            True,
            rng.uniform(0.006, 0.012) * front_bias + 0.003,
            rng.uniform(0.0055, 0.0095),
            rng.uniform(1.10, 1.85),
            rng.uniform(0.0018, 0.0036),
            rng.uniform(0.0035, 0.0070),
            rng.uniform(0.0080, 0.0130),
            rng.uniform(0.0012, 0.0026),
            3,
            0.35,
            rng.uniform(-0.0050, 0.0050),
        )
        got = _build_lock_cluster(verts, faces, uvs, tree, rng, p, n, params,
                                  n_rings=3, sides=3)
        strands += got
        locks += 1 if got else 0

    mesh = bpy.data.meshes.new(HAIR_OBJECT)
    mesh.from_pydata([tuple(v) for v in verts], [], faces)
    mesh.update()
    for poly in mesh.polygons:
        poly.use_smooth = True
    uv_layer = mesh.uv_layers.new(name="UVMap")
    for poly in mesh.polygons:
        for li, vi in zip(poly.loop_indices, poly.vertices):
            uv_layer.data[li].uv = uvs[vi]
    mesh.materials.append(material)        # slot 0: strand locks (textured M_Hair)
    mesh.materials.append(base_material)   # slot 1: dark matte scalp core (M_Hair_Base)
    for poly in mesh.polygons:
        poly.material_index = 1 if poly.index < shell_face_count else 0

    ob = bpy.data.objects.new(HAIR_OBJECT, mesh)
    vg = ob.vertex_groups.new(name=HEAD_GROUP)
    vg.add(list(range(len(mesh.vertices))), 1.0, "REPLACE")
    mod = ob.modifiers.new("Armature", "ARMATURE")
    mod.object = rig
    ob.parent = rig
    bpy.context.scene.collection.objects.link(ob)
    tris = sum(len(p.vertices) - 2 for p in mesh.polygons)
    print(f"[hair] strand locks built: {len(mesh.vertices)} verts, {tris} tris "
          f"(shell {shell_tris} tris, {locks} locks / {strands} strand tubes)")
    return ob

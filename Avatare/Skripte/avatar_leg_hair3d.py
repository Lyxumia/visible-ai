"""Grow two-tone skinned 3D leg hair for Jannik Schümann and Matthias Schweighöfer.

The v45 texture-only strokes were too subtle in normal full-body WebGL views.
This script adds a second, performant 3D layer on top of the denser skin
textures: short tapered, slightly curved hair stems rooted on exposed leg
skin (thigh, knee, shin, calf) in every model/outfit variant, including the
private Basis look.  Every stem inherits the top-four skin weights of its
root triangle, so sitting, dancing and all other animations deform it with
the leg.  No hair is placed under shorts/clothing: roots are accepted only on
texels of the pre-hair leg-skin mask produced by ``avatar_matthias_skin.py
--masks-out``.

Usage (after the texture atlases and leg masks have been generated)::

    Blender -b --factory-startup --disable-autoexec --python-exit-code 1 \
      --python Avatare/Skripte/avatar_leg_hair3d.py -- \
      --masks-dir /tmp/hair_masks --write

The script updates the existing Jannik and Matthias masters in place and adds
no second master or model copy.  Four ring × three side tapered stems keep the
vertex budget small (12 vertices / 18 triangles per strand); the three matte
brown tones follow the avatar's own hair colour.
"""

from __future__ import annotations

import argparse
import hashlib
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
from avatar_axilla_hair3d import _erode3, mesh_arrays, vertex_weight_table

AVATARS_LEG = ("mark_phillips", "colten_derozen", "anton_drieger", "jannik_schumann",
               "ian_francis", "johnny_schwarz", "mateo_busch", "matthias_schweighoefer")
OUTFITS = ("basis", "alltag", "sport", "nude")
RINGS = 4
SIDES = 3
PALETTE_SHADES = (0.66, 1.00, 1.34)
PALETTE_WEIGHTS = (0.26, 0.46, 0.28)
# Individual, dense leg-hair profiles for all eight avatars (denser, longer,
# varied growth flow by thigh/knee/calf; hair colour follows the avatar).
PROFILES = {
    "mark_phillips": {"rgb": (97, 72, 52), "density": 8800.0, "length": 1.16, "curl": 1.12, "radius": 1.08},
    "colten_derozen": {"rgb": (42, 31, 23), "density": 9300.0, "length": 1.20, "curl": 1.18, "radius": 1.10},
    "anton_drieger": {"rgb": (78, 56, 36), "density": 9000.0, "length": 1.14, "curl": 1.06, "radius": 1.07},
    "jannik_schumann": {"rgb": (70, 49, 32), "density": 9600.0, "length": 1.22, "curl": 1.20, "radius": 1.12},
    "ian_francis": {"rgb": (34, 26, 20), "density": 9400.0, "length": 1.18, "curl": 1.16, "radius": 1.10},
    "johnny_schwarz": {"rgb": (102, 72, 43), "density": 8600.0, "length": 1.15, "curl": 1.10, "radius": 1.06},
    "mateo_busch": {"rgb": (58, 40, 27), "density": 8700.0, "length": 1.18, "curl": 1.14, "radius": 1.08},
    "matthias_schweighoefer": {"rgb": (88, 62, 38), "density": 9900.0, "length": 1.20, "curl": 1.12, "radius": 1.11},
}


def _smooth(lo, hi, x):
    a = np.clip((x - lo) / (hi - lo), 0.0, 1.0)
    return a * a * (3.0 - 2.0 * a)


def seed_for(avatar, outfit, salt=""):
    return int(hashlib.sha256(f"leg-hair3d-v1:{avatar}:{outfit}:{salt}".encode()).hexdigest()[:8], 16)


def linear_palette(avatar):
    rgb = PROFILES[avatar]["rgb"]

    def lin(c):
        v = c / 255.0
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4

    base = [lin(c) * 0.72 for c in rgb]
    return [tuple(min(0.42, c * shade) for c in base) for shade in PALETTE_SHADES]


def make_leg_materials(avatar, label):
    prefix = f"{avatar} – Beinhaar 3D"
    for mat in list(bpy.data.materials):
        if mat.name.startswith(prefix) and mat.users == 0:
            bpy.data.materials.remove(mat)
    mats = []
    for name, colour in zip(("dunkel", "mittel", "hell"), linear_palette(avatar)):
        mat = bpy.data.materials.get(f"{prefix} {name}")
        if mat is None:
            mat = bpy.data.materials.new(f"{prefix} {name}")
        mat.use_nodes = True
        mat.diffuse_color = (*colour, 1.0)
        bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf is not None:
            bsdf.inputs["Base Color"].default_value = (*colour, 1.0)
            bsdf.inputs["Roughness"].default_value = 0.78
            bsdf.inputs["Metallic"].default_value = 0.0
            if "Specular IOR Level" in bsdf.inputs:
                bsdf.inputs["Specular IOR Level"].default_value = 0.25
        mats.append(mat)
    return mats


def leg_weight(p):
    x, y, z = p
    if abs(x) > 0.245 or z < 0.050 or z > 0.895:
        return 0.0
    # Never grow leg hair on the genitals (penis/shaft/glans region in rest pose).
    if abs(x) < 0.050 and y < -0.025 and z > 0.780:
        return 0.0
    return float(_smooth(0.055, 0.120, z) * (1.0 - _smooth(0.760, 0.895, z)))


def collect_leg_roots(obj, mask, target_count, seed, sign):
    co, normals, tv, uv_tri = mesh_arrays(obj)
    mask = np.asarray(mask).astype(bool)
    if mask.ndim == 3:
        mask = mask[..., 0]
    # Slightly erode the eligibility mask so stems never sit on a cloth border.
    mask = _erode3(mask)
    H, W = mask.shape
    vert_w = vertex_weight_table(obj)

    def mask_at(uv):
        u = np.clip(uv[..., 0] % 1.0, 0.0, 0.999999)
        gv = np.clip((1.0 - uv[..., 1]) % 1.0, 0.0, 0.999999)
        return mask[(gv * H).astype(np.int64), (u * W).astype(np.int64)]

    tri = co[tv]
    cen = tri.mean(axis=1)
    w_tri = np.array([leg_weight(p) for p in cen])
    side_ok = (cen[:, 0] * sign) > 0.0
    e1 = tri[:, 1] - tri[:, 0]
    e2 = tri[:, 2] - tri[:, 0]
    areas = 0.5 * np.linalg.norm(np.cross(e1, e2), axis=1)
    cand = np.flatnonzero((w_tri > 0.0) & side_ok & (areas > 1e-10))
    if not len(cand):
        return []
    # Estimate exposed-skin area per triangle (mask coverage) so roots have a
    # consistent density on clothing-covered outfits too.
    rng = random.Random(seed)
    area_eff = np.zeros(len(cand))
    probe_uv = uv_tri[cand]  # (N,3,2) Blender UV
    bc_samples = [(1 / 3, 1 / 3, 1 / 3),
                  (0.62, 0.19, 0.19), (0.19, 0.62, 0.19), (0.19, 0.19, 0.62),
                  (0.45, 0.45, 0.10), (0.10, 0.45, 0.45), (0.45, 0.10, 0.45)]
    for k, (a0, a1, a2) in enumerate(bc_samples):
        uv_p = probe_uv[:, 0] * a0 + probe_uv[:, 1] * a1 + probe_uv[:, 2] * a2
        if k == 0:
            ok = mask_at(uv_p)
        else:
            ok = ok | mask_at(uv_p)
    coverage = np.clip(ok.astype(np.float64) + 0.12, 0.0, 1.0) * ok.astype(np.float64)
    area_eff = areas[cand] * w_tri[cand] * np.maximum(coverage, 0.0)
    total_weight = float(area_eff.sum())
    if total_weight <= 1e-10:
        return []
    # target_count is total for this side at density profile; scale by this
    # side's eligible weighted area relative to the two-side run.
    cdf = np.cumsum(area_eff)
    cdf /= cdf[-1]
    roots = []
    attempts = 0
    max_attempts = max(160000, target_count * 500)
    spacing = 0.00065
    grid = defaultdict(list)
    while len(roots) < target_count and attempts < max_attempts:
        attempts += 1
        pick = int(np.searchsorted(cdf, rng.random()))
        ci = cand[pick]
        r1, r2 = rng.random(), rng.random()
        if r1 + r2 > 1.0:
            r1, r2 = 1.0 - r1, 1.0 - r2
        b0, b1, b2 = 1.0 - r1 - r2, r1, r2
        uv = b0 * uv_tri[ci, 0] + b1 * uv_tri[ci, 1] + b2 * uv_tri[ci, 2]
        if not bool(mask_at(uv)):
            continue
        p = b0 * co[tv[ci, 0]] + b1 * co[tv[ci, 1]] + b2 * co[tv[ci, 2]]
        if leg_weight(p) <= 0.02:
            continue
        x, y, z = np.floor(p / spacing).astype(int)
        if any((p - q) @ (p - q) < spacing ** 2
               for i in range(x-1, x+2) for j in range(y-1, y+2) for k in range(z-1, z+2)
               for q in grid.get((i, j, k), ())):
            continue
        n = b0 * normals[tv[ci, 0]] + b1 * normals[tv[ci, 1]] + b2 * normals[tv[ci, 2]]
        nn = np.linalg.norm(n)
        if nn < 1e-8:
            continue
        n = n / nn
        acc = defaultdict(float)
        for vi, bc in ((int(tv[ci, 0]), b0), (int(tv[ci, 1]), b1), (int(tv[ci, 2]), b2)):
            for name, ww in vert_w[vi]:
                acc[name] += bc * ww
        top = sorted(acc.items(), key=lambda kv: -kv[1])[:4]
        total = sum(v for _, v in top)
        if total <= 1e-8:
            continue
        grid[x, y, z].append(p)
        roots.append((p, n, top))
    return roots


def build_hairs(roots, seed, profile):
    rng = random.Random(seed)
    t_prof = np.linspace(0.0, 1.0, RINGS)
    ease = t_prof * t_prof * (3.0 - 2.0 * t_prof)
    radius_profile = 0.10 + 0.90 * (1.0 - t_prof) ** 0.85
    hide = np.clip(1.0 - _smooth(0.0, 0.20, t_prof), 0.0, 1.0)
    embed = 0.00045
    verts, faces, mats_idx, meta = [], [], [], []
    for p, n, top in roots:
        sign = 1.0 if p[0] >= 0.0 else -1.0
        length = rng.triangular(0.0072, 0.0245, 0.0152) * profile["length"]
        r0 = rng.uniform(0.00048, 0.00088) * profile["radius"]
        lift = rng.uniform(0.0010, 0.0024)
        amp = rng.uniform(0.00012, 0.00052)
        cycles = rng.uniform(0.45, 0.95) * profile["curl"]
        phase = rng.uniform(0.0, 2.0 * math.pi)
        # Anatomically flowing growth: thigh fans slightly outward, knee turns
        # gently inward/anterior, shin/calf sweeps posterior-down; per-strand
        # variation and deterministic seeds produce natural individual patterns.
        if p[2] > 0.62:
            flow_x, flow_y = sign * 0.17, 0.01
        elif p[2] > 0.44:
            flow_x, flow_y = sign * 0.07, 0.04
        else:
            flow_x, flow_y = sign * 0.035, 0.065
        target = np.array([flow_x + rng.gauss(0.0, 0.17),
                           flow_y + rng.gauss(0.0, 0.15),
                           -1.0 + rng.gauss(0.0, 0.11)])
        tvec = target - n * float(np.dot(target, n))
        tn = np.linalg.norm(tvec)
        if tn < 0.08:
            tvec = np.cross(n, np.array([0.0, 0.0, 1.0]))
            tn = max(np.linalg.norm(tvec), 1e-9)
        tvec /= tn
        avec = np.cross(n, tvec)
        avec /= max(np.linalg.norm(avec), 1e-9)
        # leave the root almost perpendicular, then curve into the limb flow
        normal_prof = np.sin(np.pi * t_prof * 0.62) + 0.10 * t_prof
        wave = amp * ease * np.sin(2.0 * math.pi * cycles * t_prof + phase)
        curl = 0.35 * amp * ease * np.cos(2.0 * math.pi * cycles * 1.7 * t_prof + phase * 0.7)
        normal_off = -embed * hide + lift * normal_prof
        min_off = r0 * radius_profile * 1.05 + 0.00010
        rise = _smooth(0.05, 0.35, t_prof)
        normal_off = np.where(t_prof > 0.06, np.maximum(normal_off, min_off * rise), normal_off)
        centers = (p[None, :] + tvec[None, :] * (length * t_prof[:, None])
                   + avec[None, :] * (wave + curl)[:, None]
                   + n[None, :] * normal_off[:, None])
        radius = r0 * radius_profile
        tang = np.gradient(centers, axis=0)
        tang /= np.maximum(np.linalg.norm(tang, axis=1, keepdims=True), 1e-9)
        u = np.cross(tang[0], n)
        un = np.linalg.norm(u)
        if un < 1e-5:
            u = np.cross(tang[0], np.array([0.0, 0.0, 1.0]))
            un = max(np.linalg.norm(u), 1e-9)
        u /= un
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
            b0 = start + k * SIDES
            b1 = b0 + SIDES
            for j in range(SIDES):
                j2 = (j + 1) % SIDES
                a, b = b0 + j, b0 + j2
                d, c = b1 + j, b1 + j2
                faces.append((a, b, c))
                faces.append((a, c, d))
        mr = rng.random()
        mi = 0 if mr < PALETTE_WEIGHTS[0] else (1 if mr < PALETTE_WEIGHTS[0] + PALETTE_WEIGHTS[1] else 2)
        mats_idx.extend([mi] * ((RINGS - 1) * SIDES * 2))
        meta.append((start, RINGS * SIDES, top))
    return verts, faces, mats_idx, meta


def remove_existing_leg_hair(armature):
    for obj in list(armature.children):
        if obj.get("avatar_leg_hair_variant"):
            bpy.data.objects.remove(obj, do_unlink=True)


def attach_visibility_driver(obj, armature, slot_index):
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
        driver.expression = f"slot != {slot_index}"
    current = int(armature.get("visible_outfit", 0) or 0)
    obj.hide_render = current != slot_index
    obj.hide_viewport = current != slot_index


def add_leg_hair_object(avatar, master_label, armature, src_obj, slot, roots, mats, seed, profile):
    if not roots:
        return None
    verts, faces, mats_idx, meta = build_hairs(roots, seed, profile)
    name = f"{master_label}_LegHair_{slot}"
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(map(float, v)) for v in verts], [], faces)
    if len(mesh.polygons) != len(mats_idx):
        raise RuntimeError("Unexpected leg-hair face/material count")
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
    obj.location = (0, 0, 0)
    obj.rotation_euler = (0, 0, 0)
    obj.scale = (1, 1, 1)
    groups = {}
    for start, count, top in meta:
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
    attach_visibility_driver(obj, armature, SLOTS.index(slot))
    obj["avatar_leg_hair_variant"] = slot
    obj["leg_hair_strands"] = len(meta)
    obj["leg_hair_vertices"] = len(verts)
    obj["leg_hair_triangles"] = len(faces)
    print(f"LEGHAIR3D {avatar}/{slot}: {len(meta)} Haare, {len(verts)} Vertices, {len(faces)} Dreiecke", flush=True)
    return obj


def finish_avatar(avatar, masks_dir, write):
    label, master = AVATARS[avatar]
    profile = PROFILES[avatar]
    if not master.is_file():
        raise FileNotFoundError(master)
    bpy.ops.wm.open_mainfile(filepath=str(master), load_ui=False, use_scripts=False)
    body, armature = rest_pair(bpy.context.scene)
    variants = {o.get("visible_outfit_variant"): o for o in armature.children
                if o.type == "MESH" and o.get("visible_outfit_variant")}
    remove_existing_leg_hair(armature)
    mats = make_leg_materials(avatar, label)
    targets = [("basis", body)] + [(slot, variants.get(slot)) for slot in available_outfits(armature)[1:]]
    for slot, src_obj in targets:
        if src_obj is None:
            continue
        mask_path = masks_dir / f"{avatar}_{'nude' if slot == 'basis' else slot}.npy"
        if not mask_path.is_file():
            raise FileNotFoundError(f"Legmaske fehlt: {mask_path}")
        mask = np.load(mask_path)
        # Estimate density on both legs separately; use the profile density and
        # the eligible weighted area computed inside collect_leg_roots.
        # Compute an area-scaled target per side.
        co, normals, tv, uv_tri = mesh_arrays(src_obj)
        tri = co[tv]
        cen = tri.mean(axis=1)
        areas = 0.5 * np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1)
        w_tri = np.array([leg_weight(p) for p in cen])
        mask_b = np.asarray(mask).astype(bool)
        if mask_b.ndim == 3:
            mask_b = mask_b[..., 0]
        er = _erode3(mask_b)
        H, W = mask_b.shape

        def mask_at(uv):
            u = np.clip(uv[..., 0] % 1.0, 0.0, 0.999999)
            gv = np.clip((1.0 - uv[..., 1]) % 1.0, 0.0, 0.999999)
            return er[(gv * H).astype(np.int64), (u * W).astype(np.int64)]

        area_by_side = {}
        for sign in (1.0, -1.0):
            sel = np.flatnonzero((w_tri > 0) & ((cen[:, 0] * sign) > 0) & (areas > 1e-10))
            if not len(sel):
                area_by_side[sign] = 0.0
                continue
            bc = uv_tri[sel]
            uv_p = bc[:, 0] * 0.5 + bc[:, 1] * 0.3 + bc[:, 2] * 0.2
            ok = mask_at(uv_p)
            area_by_side[sign] = float((areas[sel] * w_tri[sel] * ok).sum())
        total_area = sum(area_by_side.values())
        roots = []
        for sign in (1.0, -1.0):
            target = int(round(profile["density"] * area_by_side[sign])) if total_area > 0 else 0
            if target <= 0:
                continue
            side_roots = collect_leg_roots(src_obj, mask, target, seed_for(avatar, slot, "L" if sign > 0 else "R"), sign)
            roots.extend(side_roots)
        obj = add_leg_hair_object(avatar, label.replace(" ", ""), armature, src_obj, slot, roots, mats,
                                  seed_for(avatar, slot, "build"), profile)
        print(f"LEGHAIR3D_GEO {avatar}/{slot}: areaL={area_by_side.get(1.0,0):.4f} areaR={area_by_side.get(-1.0,0):.4f} roots={len(roots)}", flush=True)
    armature["leg_hair3d"] = "v3_night"
    bpy.context.preferences.filepaths.save_version = 0
    if write:
        bpy.ops.wm.save_as_mainfile(filepath=str(master), check_existing=False)
        print(f"LEGHAIR3D_SAVED {avatar}: {master}", flush=True)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--masks-dir", type=Path, required=True)
    ap.add_argument("--avatar", action="append", choices=list(AVATARS_LEG))
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args(argv)
    for avatar in args.avatar or list(AVATARS_LEG):
        finish_avatar(avatar, args.masks_dir, args.write)


if __name__ == "__main__":
    main()

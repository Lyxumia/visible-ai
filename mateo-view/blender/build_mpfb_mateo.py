#!/usr/bin/env python3
"""MATEO VIEW – MPFB2 (MakeHuman for Blender) character build.

Builds the MATEO VIEW character on an anatomically realistic MPFB2 human
(CC0/CC-BY assets installed locally in the Blender user profile), reconstructs
the individual face proportions as an `identity_mateo` shape key (adapted
topology-safe transfer script), fits procedural brows/eyes/skin stubble and
opaque 3D curly strand-lock hair, and exports a 53-bone rig with Idle/Wave
animations plus facial expression shape keys. No reference pixels are projected
into the model (no photo-mask).

Run (Blender 5.3 with MPFB2 extension + asset packs installed, NOT --factory-startup):
  /Applications/Blender.app/Contents/MacOS/Blender -b --python mateo-view/blender/build_mpfb_mateo.py

Inputs inside mateo-view/:
  blender/mpfb_targets.json       macro + detailed MPFB shape targets
  assets/mpfb_textures/*.png      derived skin/eyes/brows/hair/mouth/cloth textures
  blender/mpfb_animations.py      Idle / Wave actions for the game_engine rig
  blender/mpfb_identity.py        individual face/eye sculpt + custom brow ribbons
  blender/mpfb_face_shapes.py     blink/smile/brow/jaw/mouth shape keys + mouth interior
  blender/mpfb_curly_hair.py      opaque 3D strand-lock hair (no alpha cards)
  blender/transfer_identity_shape.py  topology-safe duplicate -> shape-key transfer

Outputs:
  blender/mateo_view.blend        editable model, rig, actions, studio (packed textures)
  godot/assets/mateo_view.glb     skinned GLB with Idle/Wave
  evidence/reports/build_meta.json
"""
from __future__ import annotations

import json
import math
import os
import sys
import time
from pathlib import Path

import bpy
from mathutils import Quaternion, Vector

from bl_ext.user_default.mpfb.services import AssetService, LocationService, TargetService, HumanService, RigService

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent
TEX = PROJECT / "assets" / "mpfb_textures"
TARGETS_JSON = HERE / "mpfb_targets.json"
BLEND_PATH = HERE / "mateo_view.blend"
GLB_PATH = PROJECT / "godot" / "assets" / "mateo_view.glb"
GLB_SHIRTLESS_PATH = PROJECT / "godot" / "assets" / "mateo_view_shirtless.glb"
META_PATH = PROJECT / "evidence" / "reports" / "build_meta.json"

sys.path.insert(0, str(HERE))
import mpfb_animations as anim  # noqa: E402
import mpfb_identity as ident  # noqa: E402
import mpfb_curly_hair as curly  # noqa: E402
import mpfb_face_shapes as fshapes  # noqa: E402
import transfer_identity_shape as tshape  # noqa: E402

FPS = 30
TANK_TARGET_TRIS = 4600

# asset selection: (mpfb asset subdir, asset_type for add_mhclo_asset, label in AssetService, our slot name)
ASSET_PLAN = [
    ("eyes", "Eyes", "Low-poly", "eyes"),
    ("clothes", "Clothes", "Elvs male athletic tank1", "tank"),
    ("clothes", "Clothes", "Elvs male swim shorts1", "shorts"),
]

OBJECT_NAMES = {
    "body": ("Mateo_Body", "Mateo_Body"),
    "eyes": ("Mateo_Eyes", "Mateo_Eyes"),
    "brows": ("Mateo_Brows", "Mateo_Brows"),
    "mouth": ("Mateo_Mouth", "Mateo_Mouth"),
    "hair": ("Mateo_Hair", "Mateo_Hair"),
    "tank": ("Mateo_TankTop", "Mateo_TankTop"),
    "shorts": ("Mateo_Shorts", "Mateo_Shorts"),
}

SOURCE_NOTES = {
    "skin": "MPFB system assets (CC0): skins/young_caucasian_male/young_lightskinned_male_diffuse.png -> skin_tan.png / skin_tan_hairy.png",
    "eyes": "MPFB system assets (CC0): eyes/materials/brown_eye.png -> eyes_brown.png (iris re-authored)",
    "tank": "MPFB shirts03 (CC-BY, Elvaerwyn): clothes/elvs_male_athletic_tank1/wb_tex3.png -> tank_white.png + wb_normals.png",
    "shorts": "MPFB pants03 (CC-BY, Elvaerwyn): clothes/elvs_male_swim_shorts1 -> reshape/cream texture + normal map",
}


# --------------------------------------------------------------------------- helpers
def resolve_asset(sub: str, label: str) -> str:
    listing = AssetService.get_asset_list(sub, "mhmat" if sub == "skins" else "mhclo")
    if label not in listing:
        raise RuntimeError(f"MPFB asset not found: {sub}/{label}; available sample={sorted(listing.keys())[:8]}")
    return listing[label]["full_path"]


def _align(q_parent, rest_dir, target_dir):
    cur = (q_parent @ rest_dir).normalized()
    tgt = Vector(target_dir).normalized()
    return cur.rotation_difference(tgt) @ q_parent


def _basis(rest_q, q_total, q_parent):
    r = rest_q.to_matrix()
    return (r.transposed() @ q_parent.to_matrix().transposed() @ q_total.to_matrix() @ r).to_quaternion().normalized()


def pose_arms_down(rig):
    """Bring the MPFB A-pose rest into a natural relaxed standing pose (baked as rest)."""
    restq = {b.name: b.matrix_local.to_3x3().to_quaternion() for b in rig.data.bones}
    for sfx, sx in (("l", 1.0), ("r", -1.0)):
        names = [f"upperarm_{sfx}", f"lowerarm_{sfx}", f"hand_{sfx}"]
        targets = [
            Vector((sx * 0.16, -0.05, -0.985)),
            Vector((sx * 0.09, -0.17, -0.98)),
            Vector((sx * 0.07, -0.10, -0.99)),
        ]
        qp = Quaternion((1, 0, 0, 0))
        for bn, tgt in zip(names, targets):
            b = rig.data.bones[bn]
            rest_dir = (b.tail_local - b.head_local).normalized()
            qt = _align(qp, rest_dir, tgt)
            pb = rig.pose.bones[bn]
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = _basis(restq[bn], qt, qp)
            qp = qt


def active_only(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def apply_mask_modifiers_and_keep_armature(obj, rig, label):
    active_only(obj)
    for m in list(obj.modifiers):
        if m.type == "MASK":
            if label == "body" and m.name.startswith("Delete."):
                # keep the body complete under clothes (garments are reshaped/fitted separately)
                obj.modifiers.remove(m)
                continue
            bpy.ops.object.modifier_apply(modifier=m.name)
            print(f"[{label}] applied mask {m.name}: verts={len(obj.data.vertices)} tris={sum(len(p.vertices) - 2 for p in obj.data.polygons)}")
    for m in list(obj.modifiers):
        if m.type == "MASK":
            obj.modifiers.remove(m)
    # keep exactly one armature modifier bound to rig
    arm_mods = [m for m in obj.modifiers if m.type == "ARMATURE"]
    for m in list(obj.modifiers):
        if m.type not in ("ARMATURE",):
            obj.modifiers.remove(m)
    if not arm_mods:
        m = obj.modifiers.new("Armature", "ARMATURE")
        m.object = rig
    else:
        for extra in arm_mods[1:]:
            obj.modifiers.remove(extra)
        arm_mods[0].object = rig
    obj.parent = rig


def decimate_to(obj, target_tris, label):
    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    if tris <= target_tris:
        print(f"[{label}] decimate skipped ({tris} tris <= {target_tris})")
        return tris
    active_only(obj)
    dec = obj.modifiers.new("GameReady", "DECIMATE")
    dec.decimate_type = "COLLAPSE"
    dec.ratio = float(target_tris) / float(tris)
    dec.use_collapse_triangulate = True
    bpy.ops.object.modifier_move_to_index(modifier=dec.name, index=0)
    bpy.ops.object.modifier_apply(modifier=dec.name)
    after = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    print(f"[{label}] decimated {tris} -> {after} tris ({len(obj.data.vertices)} verts)")
    return after


def keep_largest_component(obj, label):
    """Keep only the main garment body (drops accessory components such as belt, buckle, chain, loose pockets)."""
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    seen = set()
    comps = []
    for v in bm.verts:
        if v.index in seen:
            continue
        stack = [v]
        seen.add(v.index)
        vs = []
        while stack:
            x = stack.pop()
            vs.append(x)
            for e in x.link_edges:
                y = e.other_vert(x)
                if y.index not in seen:
                    seen.add(y.index)
                    stack.append(y)
        comps.append(vs)
    comps.sort(key=len, reverse=True)
    keep = {v.index for v in comps[0]}
    removed_verts = len(bm.verts) - len(keep)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.index not in keep], context="VERTS")
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    print(f"[{label}] kept main garment component: {len(obj.data.vertices)} verts, dropped {len(comps) - 1} accessory components ({removed_verts} verts)")


def reshape_shorts(obj, length_scale=0.74, radial_grow=0.035, normal_offset=0.006, hem_taper=0.16):
    """Shorten the swim-shorts asset to mid-thigh; only a gentle uniform ease, no local bulges."""
    zs = [v.co.z for v in obj.data.vertices]
    pivot, zmin = 0.985, min(zs)
    span = max(1e-4, pivot - zmin)
    normals = [v.normal.copy() for v in obj.data.vertices]

    def sm(t):
        t = max(0.0, min(1.0, t))
        return t * t * (3.0 - 2.0 * t)

    for i, v in enumerate(obj.data.vertices):
        p = v.co
        t = max(0.0, min(1.0, (pivot - p.z) / span))
        e = sm(t * 2.2)
        grow = 1.0 + radial_grow * e
        # taper the bell-shaped swim-short hem inwards toward a straight casual-shorts cut
        taper = 1.0 - hem_taper * sm((t - 0.45) / 0.55)
        p.x *= grow * taper
        p.y = 0.02 + (p.y - 0.02) * grow * (1.0 - 0.04 * sm((t - 0.45) / 0.55))
        if p.z < pivot:
            p.z = pivot - (pivot - p.z) * length_scale
        v.co += normals[i] * (normal_offset * e)
    obj.data.update()
    print(f"[shorts] reshaped to mid-thigh (len={length_scale}, grow={radial_grow}, normal={normal_offset}, hem_taper={hem_taper}, zmin {zmin:.3f} -> {min(v.co.z for v in obj.data.vertices):.3f})")


def slim_body_under_shorts(body, hem_z, top_z=0.935, factor=0.87):
    """Gently slim the hidden upper-leg/pelvis volume under the shortened shorts so the cloth fits cleanly."""
    def sm(t):
        t = max(0.0, min(1.0, t))
        return t * t * (3.0 - 2.0 * t)

    moved = 0
    for v in body.data.vertices:
        p = v.co
        z = p.z
        if z < hem_z - 0.016 or z > top_z or abs(p.x) > 0.195:
            continue
        w_in = sm((z - (hem_z - 0.016)) / 0.030)
        w_out = 1.0 - sm((z - (top_z - 0.050)) / 0.050)
        w = w_in * w_out
        if w <= 1e-4:
            continue
        cx = 0.095 if p.x >= 0 else -0.095
        f = 1.0 - (1.0 - factor) * w
        p.x = cx + (p.x - cx) * f
        p.y = p.y * f
        moved += 1
    body.data.update()
    print(f"[body] slimmed {moved} hidden vertices under shorts (hem={hem_z:.3f}, factor={factor})")


def fit_tank_torso(tank, body, shorts, clearance=0.0085, shorts_clearance=0.0065):
    """Flatten the oversized navel fold of the tank by radial-fitting its torso band.

    Only vertices in the torso band are moved (the neckline, straps and armholes keep
    their original cut). Each vertex is projected onto a smooth vertical-cylinder shell
    just outside the torso (and outside the shorts waistband in the overlap zone), then
    relaxed and re-clamped so nothing clips through the skin or shorts.
    """
    import bmesh
    from mathutils.bvhtree import BVHTree

    def ss(a, b, x):
        t = max(0.0, min(1.0, (x - a) / (b - a)))
        return t * t * (3.0 - 2.0 * t)

    torso_bones = {"Root", "pelvis", "spine_01", "spine_02", "spine_03", "clavicle_l", "clavicle_r"}
    gnames = {g.index: g.name for g in body.vertex_groups}
    dominant = []
    for v in body.data.vertices:
        best, bw = "", 0.0
        for g in v.groups:
            if g.weight > bw:
                bw, best = g.weight, gnames.get(g.group, "")
        dominant.append(best)
    bm_w = body.matrix_world
    bverts = [bm_w @ v.co for v in body.data.vertices]
    torso_polys = [tuple(p.vertices) for p in body.data.polygons if all(dominant[i] in torso_bones for i in p.vertices)]
    torso_bvh = BVHTree.FromPolygons(bverts, torso_polys)
    sm_w = shorts.matrix_world
    sverts = [sm_w @ v.co for v in shorts.data.vertices]
    shorts_bvh = BVHTree.FromPolygons(sverts, [tuple(p.vertices) for p in shorts.data.polygons])

    axis_x, axis_y = 0.0, -0.015
    me = tank.data
    tw = tank.matrix_world
    pos = {v.index: tw @ v.co for v in me.vertices}
    nb = {}
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    for v in bm.verts:
        nb[v.index] = [e.other_vert(v).index for e in v.link_edges]
    bm.free()

    def surface_radius(p):
        d = Vector((p.x - axis_x, p.y - axis_y, 0.0))
        if d.length < 1e-5:
            return None
        d.normalize()
        C = Vector((axis_x, axis_y, p.z))
        r = None
        hit = torso_bvh.ray_cast(C + d * 1.2, -d, 1.6)
        if hit[0] is not None:
            r = (Vector(hit[0]) - C).dot(d) + clearance
        h2 = shorts_bvh.ray_cast(C + d * 1.2, -d, 1.6)
        if h2[0] is not None:
            r2 = (Vector(h2[0]) - C).dot(d) + shorts_clearance
            r = r2 if r is None else max(r, r2)
        return r

    ramp = {i: ss(0.955, 0.990, p.z) * (1.0 - ss(1.285, 1.375, p.z)) for i, p in pos.items()}
    targets = {}
    for i, p in pos.items():
        w = ramp[i]
        if w <= 1e-4:
            targets[i] = p.copy()
            continue
        r = surface_radius(p)
        if r is None:
            targets[i] = p.copy()
            continue
        d = Vector((p.x - axis_x, p.y - axis_y, 0.0))
        d.normalize()
        # ease grows slightly toward the hem so the tank hangs straight over the shorts
        ease = 0.0025 * (1.0 - ss(0.960, 1.040, p.z))
        q = Vector((axis_x, axis_y, p.z)) + d * (r + ease)
        targets[i] = p.lerp(q, w)
    # Laplacian relaxation in the fitted band, then re-clamp to the shell to avoid clipping.
    for _ in range(16):
        new = {}
        for i, p in pos.items():
            w = ramp[i]
            if w <= 1e-4:
                new[i] = p
                continue
            ns = [pos[j] for j in nb.get(i, [])]
            if ns:
                avg = sum(ns, Vector()) / len(ns)
                p = p.lerp(avg, 0.42 * w)
            # tangential smoothing drags vertices inward; re-project radially onto the shell
            r = surface_radius(p)
            if r is not None:
                d = Vector((p.x - axis_x, p.y - axis_y, 0.0))
                if d.length > 1e-5:
                    d.normalize()
                    ease = 0.0025 * (1.0 - ss(0.960, 1.040, p.z))
                    q = Vector((axis_x, axis_y, p.z)) + d * (r + ease)
                    p = p.lerp(q, w)
            new[i] = p
        pos = new
    inv = tw.inverted()
    for i, p in pos.items():
        me.vertices[i].co = inv @ p
    me.update()
    print(f"[tank] torso band fitted (clearance={clearance*1000:.1f} mm, shorts={shorts_clearance*1000:.1f} mm)")


def limit_normalize_weights(obj, rig, label):
    """Keep the 4 strongest deform weights per vertex and normalise them to 1.0."""
    bone_names = {b.name for b in rig.data.bones}
    gnames = {g.index: g.name for g in obj.vertex_groups}
    per_vertex = []
    fixed = 0
    empty = 0
    for v in obj.data.vertices:
        ws = []
        for g in v.groups:
            nm = gnames.get(g.group)
            if nm in bone_names and g.weight > 1e-6:
                ws.append((nm, float(g.weight)))
        ws.sort(key=lambda x: -x[1])
        keep = ws[:4]
        tot = sum(w for _, w in keep)
        if tot <= 0.0:
            empty += 1
            # fallback: parent the stray vertex rigidly to the root/pelvis bone
            keep = [("pelvis" if "pelvis" in bone_names else next(iter(bone_names)), 1.0)]
            tot = 1.0
        norm = [(nm, w / tot) for nm, w in keep]
        if len(ws) > 4 or abs(sum(w for _, w in ws) - 1.0) > 1e-4:
            fixed += 1
        per_vertex.append(norm)
    while obj.vertex_groups:
        obj.vertex_groups.remove(obj.vertex_groups[0])
    used = sorted({nm for ws in per_vertex for nm, _ in ws})
    groups = {nm: obj.vertex_groups.new(name=nm) for nm in used}
    for vi, ws in enumerate(per_vertex):
        for nm, w in ws:
            groups[nm].add([vi], w, "REPLACE")
    print(f"[{label}] weights: limited/normalised {fixed} vertices, fallback {empty}, groups={len(used)}")


# --------------------------------------------------------------------------- materials
def _img(path: Path, colorspace="sRGB"):
    im = bpy.data.images.load(str(path), check_existing=True)
    im.colorspace_settings.name = colorspace
    return im


def make_simple_material(name, tex, *, alpha=False, roughness=0.6, specular=0.25, normal=None,
                         normal_strength=0.6, double_sided=False, roughness_tex=None):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.use_backface_culling = not double_sided
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = 1.0 if roughness_tex is not None else roughness
    bsdf.inputs["Metallic"].default_value = 0.0
    if roughness_tex is not None:
        rt = nt.nodes.new("ShaderNodeTexImage")
        rt.image = _img(roughness_tex, "Non-Color")
        rt.location = (-650, -420)
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        sep.location = (-350, -420)
        nt.links.new(rt.outputs["Color"], sep.inputs["Color"])
        nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = specular
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = _img(tex)
    t.location = (-450, 200)
    nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
    if alpha:
        nt.links.new(t.outputs["Alpha"], bsdf.inputs["Alpha"])
        try:
            mat.blend_method = "HASHED"
            mat.surface_render_method = "DITHERED"
            mat.use_transparency_overlap = True
        except Exception:
            pass
    else:
        try:
            mat.blend_method = "OPAQUE"
            mat.surface_render_method = "DITHERED"
        except Exception:
            pass
    if normal is not None:
        ntimg = nt.nodes.new("ShaderNodeTexImage")
        ntimg.image = _img(normal, "Non-Color")
        ntimg.location = (-650, -150)
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = normal_strength
        nm.location = (-350, -150)
        nt.links.new(ntimg.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def assign_material(obj, mat):
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    for p in obj.data.polygons:
        p.material_index = 0


def create_materials():
    skin_tex = TEX / "skin_tan_hairy.png"
    if not skin_tex.is_file():
        skin_tex = TEX / "skin_tan.png"
    mats = {
        "skin": make_simple_material("M_Body_Skin", skin_tex, roughness=0.56, specular=0.28,
                                     roughness_tex=TEX / "skin_roughness.png"),
        "eyes": make_simple_material("M_Eyes", TEX / "eyes_brown.png", roughness=0.14, specular=0.65),
        "brows": make_simple_material("M_Eyebrows", TEX / "eyebrow_dark.png", alpha=True, roughness=0.82, specular=0.10, double_sided=True),
        "tank": make_simple_material("M_TankTop", TEX / "tank_white.png", roughness=0.92, specular=0.12,
                                     normal=TEX / "tank_normal.png", normal_strength=0.55, double_sided=True),
        "shorts": make_simple_material("M_Shorts", TEX / "shorts_cream.png", roughness=0.90, specular=0.12,
                                       normal=TEX / "shorts_normal.png", normal_strength=0.55, double_sided=True),
        "mouth": make_simple_material("M_Mouth", TEX / "mouth_interior.png", roughness=0.74, specular=0.20),
    }
    return mats


# --------------------------------------------------------------------------- studio
def build_studio(collection, scene):
    world = bpy.data.worlds.new("Studio_Black")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.0, 0.0, 0.0, 1.0)
    bg.inputs[1].default_value = 0.0
    scene.world = world

    def add_area(name, loc, target, energy, color, size):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy
        ld.color = color
        ld.shape = "DISK"
        ld.size = size
        ob = bpy.data.objects.new(name, ld)
        ob.location = loc
        ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        collection.objects.link(ob)
        return ob

    add_area("Studio_Key", (-1.85, -3.0, 2.65), (0.0, 0.0, 1.32), 380, (1.0, 0.88, 0.76), 2.2)
    add_area("Studio_Fill", (2.4, -2.4, 1.55), (0.0, 0.0, 1.20), 110, (0.80, 0.88, 1.0), 2.8)
    add_area("Studio_Rim", (1.5, 2.1, 2.35), (0.0, 0.0, 1.45), 300, (1.0, 0.74, 0.52), 1.5)
    add_area("Studio_RimL", (-1.8, 1.7, 1.9), (0.0, 0.0, 1.20), 80, (0.66, 0.80, 1.0), 2.0)

    cam_data = bpy.data.cameras.new("Studio_Camera")
    cam_data.lens = 44.0
    cam_data.sensor_fit = "VERTICAL"
    cam_data.sensor_height = 24.0
    cam = bpy.data.objects.new("Studio_Camera", cam_data)
    collection.objects.link(cam)
    cam.location = (0.02, -4.05, 1.03)
    target = Vector((0.0, 0.0, 0.925))
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam
    return cam


# --------------------------------------------------------------------------- main
def build():
    t0 = time.time()
    if not TARGETS_JSON.is_file():
        raise RuntimeError(f"missing {TARGETS_JSON}")
    for p in ("skin_tan_hairy.png", "skin_roughness.png", "hair_strands.png", "eyebrow_dark.png",
              "tank_white.png", "tank_normal.png", "shorts_cream.png", "shorts_normal.png", "eyes_brown.png",
              "mouth_interior.png"):
        if not (TEX / p).is_file():
            raise RuntimeError(f"missing derived texture {TEX / p}")

    spec = json.loads(TARGETS_JSON.read_text())
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = "MATEO_VIEW"
    scene.render.fps = FPS
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    AssetService.update_all_asset_lists()

    # 1) create MPFB human with macro shape + detailed face/body targets
    macro = TargetService.get_default_macro_info_dict()
    for k, v in spec.get("macro", {}).items():
        if k == "race":
            macro["race"] = {rk: float(rv) for rk, rv in v.items()}
        else:
            macro[k] = float(v)
    basemesh = HumanService.create_human(mask_helpers=True, detailed_helpers=True, extra_vertex_groups=True,
                                         feet_on_ground=True, scale=0.1, macro_detail_dict=macro)
    print(f"[mpfb] human created: {len(basemesh.data.vertices)} verts, dims={tuple(round(v, 3) for v in basemesh.dimensions)}")

    tdir = LocationService.get_mpfb_data("targets")
    applied_targets = {}
    for rel, weight in spec.get("targets", {}).items():
        full = os.path.join(tdir, rel + ".target.gz")
        if not os.path.exists(full):
            raise RuntimeError(f"MPFB target not found: {rel}")
        TargetService.load_target(basemesh, full, weight=float(weight))
        applied_targets[rel] = float(weight)
    print(f"[mpfb] detailed targets loaded: {len(applied_targets)}")

    # 2) game_engine rig, relaxed arms-down rest pose, bake targets
    rig = HumanService.add_builtin_rig(basemesh, "game_engine")
    pose_arms_down(rig)
    RigService.apply_pose_as_rest_pose(rig)
    print(f"[mpfb] rig={rig.name} bones={len(rig.data.bones)} rest pose=arms-down; dims={tuple(round(v, 3) for v in basemesh.dimensions)}")

    # 3) add free MPFB assets (fitted + rigged to the baked human)
    parts = {"body": basemesh}
    for sub, atype, label, slot in ASSET_PLAN:
        path = resolve_asset(sub, label)
        ob = HumanService.add_mhclo_asset(path, basemesh, asset_type=atype, subdiv_levels=0,
                                          material_type="MAKESKIN", import_subrig=False)
        parts[slot] = ob
        print(f"[asset] {slot}: {ob.name} verts={len(ob.data.vertices)} tris={sum(len(p.vertices) - 2 for p in ob.data.polygons)}")

    # 4) clean geometry: apply helper/delete masks, decimate oversized tank, strip helper modifiers
    apply_mask_modifiers_and_keep_armature(parts["body"], rig, "body")
    decimate_to(parts["tank"], TANK_TARGET_TRIS, "tank")
    for slot in ("eyes", "tank", "shorts"):
        apply_mask_modifiers_and_keep_armature(parts[slot], rig, slot)

    # 4b) drop helper/joint vertex groups so every group maps to a deform bone
    bone_names = {b.name for b in rig.data.bones}
    for slot, ob in parts.items():
        removed = 0
        for g in list(ob.vertex_groups):
            if g.name not in bone_names:
                ob.vertex_groups.remove(g)
                removed += 1
        if removed:
            print(f"[{slot}] removed {removed} non-bone vertex groups")

    # 4b2) shorten the swim shorts to mid-thigh and slim the hidden upper-leg volume for a clean fit
    reshape_shorts(parts["shorts"], length_scale=0.72, radial_grow=0.018, normal_offset=0.008, hem_taper=0.08)
    slim_body_under_shorts(parts["body"], min(v.co.z for v in parts["shorts"].data.vertices),
                           top_z=0.935, factor=0.82)
    fit_tank_torso(parts["tank"], parts["body"], parts["shorts"])

    # 4b3) individual MATEO identity sculpt on a topology-identical head duplicate
    #      (Mateo_Body_EDIT) and validated transfer into the MPFB2 body shape key.
    ident.reshape_eyes(parts["eyes"])
    edited = parts["body"].copy()
    edited.data = parts["body"].data.copy()
    edited.name = "Mateo_Body_EDIT"
    edited.data.name = "Mateo_Body_EDIT"
    scene.collection.objects.link(edited)
    ident.sculpt_identity(edited)
    identity_transfer = tshape.transfer_shape_key(parts["body"], edited, "identity_mateo", initial_value=1.0)
    hair_mat = curly.create_curly_hair_material(TEX / "hair_strands.png", name="M_Hair")
    parts["hair"] = curly.build_curly_hair(rig, hair_mat, seed=curly.SEED_DEFAULT, body=edited)

    # 4c) game-ready skinning: max 4 influences per vertex, weight sum exactly 1.0
    for slot in ("body", "eyes", "hair", "tank", "shorts"):
        limit_normalize_weights(parts[slot], rig, slot)

    # 5) simplified, export-friendly PBR materials using derived textures
    mats = create_materials()
    parts["brows"] = ident.build_brows(rig, mats["brows"], edited)
    # The photo-projected face skin now carries the visible reference eyebrows
    # (including hair strokes and shading); keep the rigged brow mesh as an internal
    # placeholder for the existing shape-key/API contract without a second visual pair.
    for _bv in parts["brows"].data.vertices:
        _bv.co.y += 0.025
    parts["brows"].data.update()
    limit_normalize_weights(parts["brows"], rig, "brows")
    assign_material(parts["body"], mats["skin"])
    for slot in ("eyes", "tank", "shorts"):
        assign_material(parts[slot], mats[slot])

    # 5b) facial expression shape keys (relative to Basis, identity_mateo stays active)
    neutral_body = [[v.co.x, v.co.y, v.co.z] for v in edited.data.vertices]
    neutral_brows = [[v.co.x, v.co.y, v.co.z] for v in parts["brows"].data.vertices]
    shape_info = fshapes.create_face_shapes(parts["body"], parts["brows"], neutral_body, neutral_brows)
    parts["mouth"] = fshapes.build_mouth_interior(rig, mats["mouth"], edited)
    limit_normalize_weights(parts["mouth"], rig, "mouth")
    bpy.data.objects.remove(edited, do_unlink=True)

    # 6) rename objects/mesh data for a clean editable + exported hierarchy
    for slot, (oname, mname) in OBJECT_NAMES.items():
        ob = parts[slot]
        ob.name = oname
        ob.data.name = mname
    rig.name = "Mateo_Rig"
    rig.data.name = "Mateo_Rig"
    body = parts["body"]
    body.data.name = "Mateo_Body"

    # 7) procedural Idle + Wave actions on the MPFB game_engine rig
    for pb in rig.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = (1, 0, 0, 0)
    idle, wave, arms = anim.create_actions(rig, fps=FPS)
    idle_rng, wave_rng, arms_rng = tuple(idle.frame_range), tuple(wave.frame_range), tuple(arms.frame_range)
    print(f"[anim] Idle={idle_rng} ({idle_rng[1] / FPS:.2f}s) Wave={wave_rng} ({wave_rng[1] / FPS:.2f}s) "
          f"ArmsBehindHead={arms_rng} ({arms_rng[1] / FPS:.2f}s)")

    # 8) studio for the editable .blend + verification stills
    col_studio = bpy.data.collections.new("Studio")
    scene.collection.children.link(col_studio)
    build_studio(col_studio, scene)

    # scene render defaults for Blender stills
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 800
    scene.render.resolution_y = 1280
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = -0.65
    try:
        scene.eevee.taa_render_samples = 48
    except Exception:
        pass

    # remove unused data-blocks (old MPFB materials, assets objects etc.)
    try:
        bpy.data.orphans_purge(do_recursive=True)
    except Exception:
        pass
    scene.frame_set(0)
    rig.animation_data.action = idle
    if idle.slots:
        rig.animation_data.action_slot = idle.slots[0]

    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH))
    print(f"[build] saved {BLEND_PATH} ({BLEND_PATH.stat().st_size / 1e6:.2f} MB)")

    # 9) export GLBs (main with tank + shirtless variant; 3 actions, embedded textures)
    props = set(bpy.ops.export_scene.gltf.get_rna_type().properties.keys())

    def export_glb(path, slots):
        bpy.ops.object.select_all(action="DESELECT")
        export_objs = [rig] + [parts[s] for s in slots]
        for ob in export_objs:
            ob.select_set(True)
        bpy.context.view_layer.objects.active = rig
        scene.frame_set(0)
        kwargs = dict(
            filepath=str(path), export_format="GLB", use_selection=True, export_apply=False,
            export_yup=True, export_animations=True, export_animation_mode="ACTIONS",
            export_nla_strips=False, export_force_sampling=True, export_frame_range=False,
            export_frame_step=1, export_bake_animation=True, export_optimize_animation_size=False,
            export_anim_single_armature=True, export_reset_pose_bones=True, export_skins=True,
            export_all_influences=False, export_def_bones=False, export_tangents=True,
            export_materials="EXPORT", export_image_format="AUTO", export_extras=False,
            export_cameras=False, export_lights=False,
            export_morph=True, export_morph_normal=True, export_morph_tangent=False,
            export_morph_animation=False,
        )
        kwargs = {k: v for k, v in kwargs.items() if k in props}
        bpy.ops.export_scene.gltf(**kwargs)
        print(f"[build] exported {path} ({path.stat().st_size / 1e6:.2f} MB)")

    export_glb(GLB_PATH, ("body", "eyes", "brows", "mouth", "hair", "tank", "shorts"))
    export_glb(GLB_SHIRTLESS_PATH, ("body", "eyes", "brows", "mouth", "hair", "shorts"))

    # 10) machine-readable metadata
    mesh_info = {}
    for s in ("body", "eyes", "brows", "mouth", "hair", "tank", "shorts"):
        ob = parts[s]
        mesh_info[ob.name] = {
            "verts": len(ob.data.vertices),
            "tris": sum(len(p.vertices) - 2 for p in ob.data.polygons),
            "material": ob.data.materials[0].name if ob.data.materials else None,
            "modifiers": [m.type for m in ob.modifiers],
        }
    meta = {
        "generated": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "builder": "MPFB2 2.0.18 (MakeHuman for Blender) + MATEO VIEW derived textures",
        "blender": bpy.app.version_string,
        "mpfb_extension": "bl_ext.user_default.mpfb",
        "fps": FPS,
        "height_m": round(float(basemesh.dimensions.z), 3),
        "bones": len(rig.data.bones),
        "actions": {"Idle": {"frames": [idle_rng[0], idle_rng[1]], "duration_s": idle_rng[1] / FPS},
                    "Wave": {"frames": [wave_rng[0], wave_rng[1]], "duration_s": wave_rng[1] / FPS},
                    "ArmsBehindHead": {"frames": [arms_rng[0], arms_rng[1]], "duration_s": arms_rng[1] / FPS}},
        "macro": macro,
        "targets": applied_targets,
        "assets": {
            "mpfb": [{"subdir": sub, "type": at, "label": label, "slot": slot,
                      "source": SOURCE_NOTES.get(slot, "")} for sub, at, label, slot in ASSET_PLAN],
            "procedural": {
                "hair": {"module": "blender/mpfb_curly_hair.py", "texture": "assets/mpfb_textures/hair_strands.png", "seed": curly.SEED_DEFAULT},
                "brows": {"module": "blender/mpfb_identity.py", "texture": "assets/mpfb_textures/eyebrow_dark.png"},
                "identity": {"module": "blender/mpfb_identity.py", "transfer": "blender/transfer_identity_shape.py"},
                "face_shapes": {"module": "blender/mpfb_face_shapes.py", "texture": "assets/mpfb_textures/mouth_interior.png"},
            },
        },
        "texture_sources": SOURCE_NOTES,
        "meshes": mesh_info,
        "identity_transfer": identity_transfer,
        "shape_keys": {
            "body": [kb.name for kb in body.data.shape_keys.key_blocks] if body.data.shape_keys else [],
            "brows": [kb.name for kb in parts["brows"].data.shape_keys.key_blocks] if parts["brows"].data.shape_keys else [],
            "defaults": {kb.name: float(kb.value) for kb in body.data.shape_keys.key_blocks if kb.name != "Basis"} if body.data.shape_keys else {},
            **shape_info,
        },
        "totals": {"verts": sum(v["verts"] for v in mesh_info.values()),
                   "tris": sum(v["tris"] for v in mesh_info.values())},
        "glb_bytes": GLB_PATH.stat().st_size,
        "glb_shirtless_bytes": GLB_SHIRTLESS_PATH.stat().st_size,
        "blend_bytes": BLEND_PATH.stat().st_size,
    }
    META_PATH.parent.mkdir(parents=True, exist_ok=True)
    META_PATH.write_text(json.dumps(meta, indent=2))
    print(f"[build] done in {time.time() - t0:.1f}s bones={meta['bones']} tris={meta['totals']['tris']} verts={meta['totals']['verts']}")


if __name__ == "__main__":
    build()

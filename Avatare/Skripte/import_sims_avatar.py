#!/usr/bin/env python3
"""Faithful Sims-4 DAE importer for the three additional avatars (Sons/Lorenz/Mateo Mateo).

Only a staged copy of the original source folder is read; original files remain
unchanged. The persistent rigged master is written once to `Avatare/Master/<id>.blend`
(textures packed, original 185-joint skeleton and 98-joint skin preserved). The
basis body is imported from the source `Basis/` slot; Alltag, Sport and Nude are
added afterwards via `avatar_import_outfits.py --source-dir`.

Run from the repository root (with the staged source folder extracted):
    Blender -b --factory-startup --disable-autoexec --python-exit-code 1 \
        --python Avatare/Skripte/import_sims_avatar.py -- \
        --avatar sun_jian_qi --source-dir "/tmp/avatar_import_src/Sun Jian Qi"
"""
from __future__ import annotations

import argparse
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from avatar_import_outfits import material, read_mesh  # noqa: E402

NS = {"c": "http://www.collada.org/2005/11/COLLADASchema"}
AVATARS = {
    "sun_jian_qi": {"label": "Sun Jian Qi", "folder": "Sun Jian Qi", "stem": "SunJianQi", "body": "SunJianQi_Body", "rig": "SunJianQi_Rig"},
    "lorenz_walter": {"label": "Lorenz Walter", "folder": "Lorenz Walter", "stem": "LorenzWalter", "body": "LorenzWalter_Body", "rig": "LorenzWalter_Rig"},
    "mateo_mateo": {"label": "Mateo Mateo", "folder": "Mateo Mateo", "stem": "MateoMateo", "body": "MateoMateo_Body", "rig": "MateoMateo_Rig"},
}


def nums(text: str, dtype=float) -> np.ndarray:
    return np.fromstring(text.strip(), sep=" ", dtype=dtype)


def local_matrix(node) -> np.ndarray:
    for child in node:
        if child.tag.split("}")[-1] == "matrix":
            return nums(child.text).reshape(4, 4)
    return np.eye(4)


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--avatar", required=True, choices=sorted(AVATARS))
    ap.add_argument("--source-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path)
    args = ap.parse_args(argv)
    meta = AVATARS[args.avatar]
    src = args.source_dir.resolve()
    dae = src / "Basis" / f"{meta['stem']}.dae"
    out = args.out or (ROOT / "Avatare" / "Master" / f"{args.avatar}.blend")
    if not dae.is_file():
        raise FileNotFoundError(dae)
    if out.exists():
        raise FileExistsError(f"Master existiert bereits: {out}")
    for key in ("diffuse", "normalmap", "specular"):
        tex = src / "Basis" / f"{meta['stem']}_{key}.png"
        if not tex.is_file():
            raise FileNotFoundError(tex)

    bpy.context.preferences.filepaths.save_version = 0
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for col in list(bpy.data.collections):
        bpy.data.collections.remove(col)

    root = ET.parse(dae).getroot()
    asset = root.find("c:asset", NS)
    assert asset.find("c:up_axis", NS).text.strip() == "Z_UP"
    assert float(asset.find("c:unit", NS).get("meter")) == 1.0

    # ---------------------------------------------------------------- skeleton nodes
    scene = root.find("c:library_visual_scenes/c:visual_scene", NS)
    nodes = {}

    def walk(node, parent=None):
        nid = node.attrib.get("id")
        nodes[nid] = {"parent": parent, "M": local_matrix(node), "type": node.attrib.get("type"),
                      "children": []}
        if parent is not None:
            nodes[parent]["children"].append(nid)
        for child in node.findall("c:node", NS):
            walk(child, nid)

    walk(scene)
    cache = {}

    def world(nid):
        if nid in cache:
            return cache[nid]
        p = nodes[nid]["parent"]
        mat = (world(p) @ nodes[nid]["M"]) if p is not None else nodes[nid]["M"]
        cache[nid] = mat
        return mat

    joint_ids = [nid for nid, node in nodes.items() if node["type"] == "JOINT"]

    def depth(nid):
        value, p = 0, nodes[nid]["parent"]
        while p is not None:
            if nodes[p]["type"] == "JOINT":
                value += 1
            p = nodes[p]["parent"]
        return value

    joint_ids.sort(key=lambda nid: (depth(nid), nid))

    # ---------------------------------------------------------------- geometry
    geometry = root.find("c:library_geometries/c:geometry", NS)
    source_fn, inputs, corners, pos, indices = read_mesh(geometry)

    data = bpy.data.meshes.new(f"{meta['stem']}_Mesh")
    data.from_pydata(pos.tolist(), [], indices.reshape(-1, 3).tolist())
    data.update()
    data.polygons.foreach_set("use_smooth", [True] * len(data.polygons))
    for set_id in ("0", "1"):
        identifier, offset = inputs["TEXCOORD", set_id]
        layer = data.uv_layers.new(name=f"UVMap_{set_id}")
        layer.uv.foreach_set("vector", source_fn(identifier, 2)[corners[:, offset]].ravel())
    data.uv_layers.active_index = 0
    data.uv_layers[0].active_render = True
    identifier, offset = inputs["NORMAL", "0"]
    data.normals_split_custom_set(source_fn(identifier, 3)[corners[:, offset]].tolist())
    if ("COLOR", "0") in inputs:
        identifier, offset = inputs["COLOR", "0"]
        color = data.color_attributes.new(name="DAEColor", type="FLOAT_COLOR", domain="CORNER")
        rgb = source_fn(identifier, 3)[corners[:, offset]]
        color.data.foreach_set("color", np.column_stack((rgb, np.ones(len(rgb)))).ravel())

    mat = material(src / "Basis" / meta["stem"])
    mat.name = f"{meta['stem']}_Material_001"
    data.materials.append(mat)
    body = bpy.data.objects.new(meta["body"], data)
    bpy.context.scene.collection.objects.link(body)

    # ---------------------------------------------------------------- skin
    skin = root.find(".//c:library_controllers/c:controller/c:skin", NS)
    assert skin.get("source") == "#" + geometry.get("id")
    assert np.array_equal(nums(skin.find("c:bind_shape_matrix", NS).text).reshape(4, 4), np.eye(4))
    vw = skin.find("c:vertex_weights", NS)
    vw_inputs = {(i.get("semantic"), i.get("set", "0")):
                 (i.get("source").removeprefix("#"), int(i.get("offset", "0")))
                 for i in vw.findall("c:input", NS)}
    width = max(off for _, off in vw_inputs.values()) + 1
    joint_id, joint_off = vw_inputs["JOINT", "0"]
    weight_id, weight_off = vw_inputs["WEIGHT", "0"]
    names = skin.find(f'c:source[@id="{joint_id}"]/c:Name_array', NS).text.split()
    assert len(names) == len(set(names)), "Doppelte Skin-Joints"
    skin_inputs = {(i.attrib["semantic"], i.get("set", "0")):
                   i.attrib["source"].removeprefix("#")
                   for i in skin.findall("c:joints/c:input", NS)}
    bind_id = skin_inputs["INV_BIND_MATRIX", "0"]
    bind = nums(skin.find(f'c:source[@id="{bind_id}"]/c:float_array', NS).text).reshape(-1, 4, 4)
    assert len(bind) == len(names)
    bind_err = max(float(np.abs(world(nm) @ b - np.eye(4)).max()) for nm, b in zip(names, bind))
    assert bind_err < 1e-3, bind_err
    weights = nums(skin.find(f'c:source[@id="{weight_id}"]/c:float_array', NS).text)
    counts = nums(vw.find("c:vcount", NS).text, int)
    pairs = nums(vw.find("c:v", NS).text, int).reshape(-1, width)
    assert len(counts) == len(pos) and int(counts.sum()) == len(pairs)
    groups = {n: body.vertex_groups.new(name=n) for n in names}
    wsum = np.zeros(len(pos), dtype=np.float64)
    row = 0
    for vi, count in enumerate(counts):
        for _ in range(int(count)):
            joint_index = int(pairs[row, joint_off])
            weight_index = int(pairs[row, weight_off])
            w = float(weights[weight_index])
            wsum[vi] += w
            if w > 0:
                groups[names[joint_index]].add([vi], w, "REPLACE")
            row += 1
    assert abs(float(wsum.min()) - 1.0) < 1e-3 and abs(float(wsum.max()) - 1.0) < 1e-3, (wsum.min(), wsum.max())

    # ---------------------------------------------------------------- armature
    arm_data = bpy.data.armatures.new(f"{meta['stem']}_Armature")
    rig = bpy.data.objects.new(meta["rig"], arm_data)
    bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    edit_bones = {}
    for nid in joint_ids:
        eb = arm_data.edit_bones.new(nid)
        W = world(nid)
        head = Vector(W[:3, 3])
        child_vec, child_dist = None, None
        for child in nodes[nid]["children"]:
            if nodes[child]["type"] != "JOINT":
                continue
            cw = world(child)
            direction = Vector(cw[:3, 3]) - head
            if direction.length > 1e-4 and (child_dist is None or direction.length < child_dist):
                child_dist, child_vec = direction.length, direction.normalized()
        if child_vec is None:
            axis = Vector(W[:3, 0])
            child_vec = axis.normalized() if axis.length >= 1e-5 else Vector((0.0, 0.0, 1.0))
            length = 0.04
        else:
            length = max(0.012, min(float(child_dist), 0.45))
        eb.head = head
        eb.tail = head + child_vec * length
        try:
            zaxis = Vector(W[:3, 2])
            if zaxis.length > 1e-5 and abs(zaxis.normalized().dot(child_vec)) < 0.98:
                eb.align_roll(zaxis)
        except Exception:
            pass
        edit_bones[nid] = eb
    for nid in joint_ids:
        p = nodes[nid]["parent"]
        while p is not None and nodes[p]["type"] != "JOINT":
            p = nodes[p]["parent"]
        if p is not None and p in edit_bones:
            edit_bones[nid].parent = edit_bones[p]
            edit_bones[nid].use_connect = False
    bpy.ops.object.mode_set(mode="OBJECT")
    assert len(arm_data.bones) == len(joint_ids), len(arm_data.bones)
    for name in names:
        assert name in arm_data.bones, name
    arm_data.display_type = "STICK"
    rig.show_in_front = False

    body.parent = rig
    body.matrix_parent_inverse = rig.matrix_world.inverted()
    mod = body.modifiers.new("Armature", "ARMATURE")
    mod.object = rig
    mod.use_vertex_groups = True

    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    evaluated = body.evaluated_get(depsgraph)
    evaluated_mesh = evaluated.to_mesh()
    got = np.array([tuple(evaluated.matrix_world @ v.co) for v in evaluated_mesh.vertices])
    err = float(np.abs(got - pos).max())
    evaluated.to_mesh_clear()
    assert err < 1e-4, err
    assert len(body.vertex_groups) == len(names)

    for image in bpy.data.images:
        if image.filepath and not image.packed_file and image.type == "IMAGE":
            image.pack()
    rig["visible_outfit"] = 0
    rig.id_properties_ui("visible_outfit").update(min=0, max=3,
        description="0: Basis, 1: Alltag, 2: Sport, 3: Nude")
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0
    out.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(out), check_existing=False)
    print(f"AVATAR_IMPORT_OK {args.avatar} verts={len(pos)} tris={len(indices)} bones={len(arm_data.bones)} "
          f"skin_joints={len(names)} bind_err={bind_err:.6f} rest_err={err*1000:.4f}mm -> {out}", flush=True)


if __name__ == "__main__":
    main()

"""Validate and embed existing DAE variants in the registered masters, never creating another master.

Run in Blender background with --disable-autoexec. Default is a read-only audit;
pass --write after reviewing it. Existing outfits are never silently overwritten.
"""
import argparse
from hashlib import sha256
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import bpy
from mathutils import Matrix
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from avatar_outfits import PROPERTY, SLOTS, VARIANT, available_outfits, select_outfit
from avatar_motion import CLIPS
from avatar_rig import AVATARS, SimsRig, _SIMS, rest_pair

NS = {"c": "http://www.collada.org/2005/11/COLLADASchema"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def one(node, path):
    items = node.findall(path, NS)
    require(len(items) == 1, f"Expected exactly one {path}, got {len(items)}")
    return items[0]


def array(text, dtype=float):
    return np.fromstring(text, sep=" ", dtype=dtype)


def input_map(element):
    return {(i.attrib["semantic"], i.get("set", "0")):
            (i.attrib["source"].removeprefix("#"), int(i.get("offset", "0")))
            for i in element.findall("c:input", NS)}


def width(inputs):
    return max(offset for _, offset in inputs.values()) + 1


def bind_heads(root, armature, skin, names):
    scene = one(root, "c:library_visual_scenes/c:visual_scene")
    joints = {}

    def walk(node, transform, parent_joint):
        mat = node.find("c:matrix", NS)
        if mat is not None:
            transform = transform @ array(mat.text).reshape(4, 4)
        if node.get("type") == "JOINT":
            name = node.attrib["id"]
            require(name not in joints, f"Duplicate joint: {name}")
            joints[name] = transform, parent_joint
            parent_joint = name
        for ch in node.findall("c:node", NS):
            walk(ch, transform, parent_joint)

    walk(scene, np.eye(4), None)
    require(set(joints) == set(armature.data.bones.keys()), "Variant uses a different skeleton")
    for name, (transform, parent) in joints.items():
        bone = armature.data.bones[name]
        require(parent == (bone.parent.name if bone.parent else None), f"Hierarchy differs: {name}")
        if name in names:
            error = np.max(np.abs(transform[:3, 3] - tuple(bone.head_local)))
            require(error < .001, f"Skin rest joint differs: {name}: {error * 1000:.3f} mm")
    bind_id, _ = input_map(one(skin, "c:joints"))["INV_BIND_MATRIX", "0"]
    inv = array(one(skin, f'c:source[@id="{bind_id}"]/c:float_array').text).reshape(-1, 4, 4)
    require(len(inv) == len(names), "Skin inverse bind count differs")
    for name, inverse in zip(names, inv):
        require(np.max(np.abs(joints[name][0] @ inverse - np.eye(4))) < .001,
                f"Invalid inverse bind for {name}")


def material(path):
    mat = bpy.data.materials.new(path.stem)
    mat.use_nodes = True
    mat.surface_render_method = "DITHERED"
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    bsdf = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["IOR"].default_value = 1.45
    uv = nodes.new("ShaderNodeUVMap")
    uv.uv_map = "UVMap_0"
    textures = {}
    for key in ("diffuse", "normalmap", "specular"):
        image = bpy.data.images.load(str(path.with_name(f"{path.stem}_{key}.png")), check_existing=False)
        image.colorspace_settings.name = "sRGB" if key == "diffuse" else "Non-Color"
        image.pack()
        tex = textures[key] = nodes.new("ShaderNodeTexImage")
        tex.image = image
        links.new(uv.outputs["UV"], tex.inputs["Vector"])
    links.new(textures["diffuse"].outputs["Color"], bsdf.inputs["Base Color"])
    links.new(textures["diffuse"].outputs["Alpha"], bsdf.inputs["Alpha"])
    normal = nodes.new("ShaderNodeNormalMap")
    normal.uv_map = "UVMap_0"
    links.new(textures["normalmap"].outputs["Color"], normal.inputs["Color"])
    links.new(normal.outputs["Normal"], bsdf.inputs["Normal"])
    rough = nodes.new("ShaderNodeMapRange")
    for key, value in (("From Max", .5), ("To Min", .48), ("To Max", .16)):
        rough.inputs[key].default_value = value
    links.new(textures["specular"].outputs["Color"], rough.inputs["Value"])
    links.new(rough.outputs["Result"], bsdf.inputs["Roughness"])
    return mat


def read_mesh(geometry):
    mesh = one(geometry, "c:mesh")
    poly = one(mesh, "c:polylist")
    inputs = input_map(poly)
    corners = array(one(poly, "c:p").text, int).reshape(-1, width(inputs))
    require(np.all(array(one(poly, "c:vcount").text, int) == 3) and len(corners) == 3 * int(poly.get("count")),
            "Expected triangle polylist")

    def source(name, dim):
        return array(one(mesh, f'c:source[@id="{name}"]/c:float_array').text).reshape(-1, dim)

    vertices_id, vertex_offset = inputs["VERTEX", "0"]
    pos_id, _ = input_map(one(mesh, f'c:vertices[@id="{vertices_id}"]'))["POSITION", "0"]
    pos = source(pos_id, 3)
    indices = corners[:, vertex_offset]
    require(np.all((indices >= 0) & (indices < len(pos))), "Vertex index outside source")
    require(np.all(np.isfinite(pos)), "Non-finite vertex")
    return source, inputs, corners, pos, indices


def verify_geometry(data, pos, indices):
    actual = np.empty(pos.size, dtype=np.float32)
    require(len(data.vertices) == len(pos), "Vertex count changed")
    data.vertices.foreach_get("co", actual)
    require(np.array_equal(actual, pos.astype(np.float32).ravel()), "Vertex coordinates changed")
    require(np.array_equal(np.array([i.vertex_index for i in data.loops]), indices), "Triangle winding changed")


def import_variant(path, base, armature, slot):
    raw = path.read_bytes()
    root = ET.fromstring(raw)
    asset = one(root, "c:asset")
    require(one(asset, "c:up_axis").text.strip() == "Z_UP", "Unexpected axis")
    require(float(one(asset, "c:unit").get("meter")) == 1, "Unexpected units")
    geometry = one(root, "c:library_geometries/c:geometry")
    source, inputs, corners, pos, indices = read_mesh(geometry)
    skin = one(root, "c:library_controllers/c:controller/c:skin")
    require(skin.get("source") == "#" + geometry.get("id"), "Skin geometry differs")
    require(np.array_equal(array(one(skin, "c:bind_shape_matrix").text).reshape(4, 4), np.eye(4)),
            "Non-identity bind shape")

    vw = one(skin, "c:vertex_weights")
    weights_map = input_map(vw)
    joint_id, joint_offset = weights_map["JOINT", "0"]
    weight_id, weight_offset = weights_map["WEIGHT", "0"]
    names = one(skin, f'c:source[@id="{joint_id}"]/c:Name_array').text.split()
    require(len(names) == len(set(names)), "Repeated skin joints")
    require(input_map(one(skin, "c:joints"))["JOINT", "0"][0] == joint_id, "Skin joint sources disagree")
    bind_heads(root, armature, skin, names)
    require(all(armature.data.bones[name].use_deform for name in names), "Disabled deform bone")
    weight = array(one(skin, f'c:source[@id="{weight_id}"]/c:float_array').text)
    counts = array(one(vw, "c:vcount").text, int)
    pairs = array(one(vw, "c:v").text, int).reshape(-1, width(weights_map))
    require(len(counts) == len(pos) and np.all(counts > 0) and counts.sum() == len(pairs),
            "Invalid weight counts")
    require(np.all((pairs[:, joint_offset] >= 0) & (pairs[:, joint_offset] < len(names))) and
            np.all((pairs[:, weight_offset] >= 0) & (pairs[:, weight_offset] < len(weight))),
            "Weight index outside source")
    w = weight[pairs[:, weight_offset]]
    require(np.all(np.isfinite(w) & (w >= 0) & (w <= 1.00001)), "Invalid weight")
    starts = np.concatenate(([0], np.cumsum(counts)))
    require(np.max(np.abs(np.add.reduceat(w, starts[:-1]) - 1)) < .001, "Weights are not normalized")

    data = bpy.data.meshes.new(path.stem)
    data.from_pydata(pos.tolist(), [], indices.reshape(-1, 3).tolist())
    data.update()
    require(len(data.loops) == len(corners), "Blender changed corner count")
    data.polygons.foreach_set("use_smooth", [True] * len(data.polygons))
    for set_id in ("0", "1"):
        identifier, offset = inputs["TEXCOORD", set_id]
        uv = data.uv_layers.new(name=f"UVMap_{set_id}")
        uv.uv.foreach_set("vector", source(identifier, 2)[corners[:, offset]].ravel())
    data.uv_layers.active_index = 0
    data.uv_layers[0].active_render = True
    identifier, offset = inputs["NORMAL", "0"]
    data.normals_split_custom_set(source(identifier, 3)[corners[:, offset]].tolist())
    if ("COLOR", "0") in inputs:
        identifier, offset = inputs["COLOR", "0"]
        color = data.color_attributes.new(name="DAEColor", type="FLOAT_COLOR", domain="CORNER")
        rgb = source(identifier, 3)[corners[:, offset]]
        color.data.foreach_set("color", np.column_stack((rgb, np.ones(len(rgb)))).ravel())
    data.materials.append(material(path))
    obj = bpy.data.objects.new(base.name + " · " + slot.capitalize(), data)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = armature
    obj.matrix_parent_inverse = Matrix.Identity(4)
    obj[VARIANT] = slot
    obj["visible_outfit_source_sha256"] = sha256(raw).hexdigest()
    groups = [obj.vertex_groups.new(name=n) for n in names]
    for v in range(len(pos)):
        for i in range(starts[v], starts[v + 1]):
            if w[i] > 0:
                groups[pairs[i, joint_offset]].add([v], float(w[i]), "REPLACE")
    arm = obj.modifiers.new("Armature", "ARMATURE")
    arm.object = armature
    arm.use_deform_preserve_volume = next(m for m in base.modifiers if m.type == "ARMATURE").use_deform_preserve_volume
    # No weld, retopology, morph or mesh transfer: every source triangle is kept.
    verify_geometry(data, pos, indices)
    return obj


def install_switch(base, armature, objects):
    armature[PROPERTY] = 0
    armature.id_properties_ui(PROPERTY).update(min=0, max=3,
        description="0: Basis (optimiert), 1: Alltag, 2: Sport, 3: Nude. Nicht installierte Slots bleiben bei Basis.")
    available = tuple(SLOTS.index(o[VARIANT]) for o in objects)
    for slot, obj in ((0, base), *((SLOTS.index(o[VARIANT]), o) for o in objects)):
        for prop in ("hide_render", "hide_viewport"):
            path = f'["{PROPERTY}"]'
            expression = " or ".join(f"slot == {i}" for i in available) if slot == 0 else f"slot != {slot}"
            existing = obj.animation_data.drivers.find(prop) if obj.animation_data else None
            if existing is not None:
                driver = existing.driver
                variables = list(driver.variables)
                terms = driver.expression.split(" or ")
                managed = (set(terms) <= {f"slot == {i}" for i in range(1, len(SLOTS))}
                           if slot == 0 else driver.expression == expression)
                require(driver.type == "SCRIPTED" and managed and len(variables) == 1 and
                        variables[0].name == "slot" and variables[0].type == "SINGLE_PROP" and
                        variables[0].targets[0].id == armature and variables[0].targets[0].data_path == path,
                        f"Unexpected visibility driver: {obj.name}/{prop} (not overwriting)")
            else:
                driver = obj.driver_add(prop).driver
                variable = driver.variables.new()
                variable.name = "slot"
                variable.type = "SINGLE_PROP"
                variable.targets[0].id = armature
                variable.targets[0].data_path = path
            # Use only simple driver expressions (work with auto-execution disabled).
            driver.expression = expression


def exercise(base, armature, variants):
    scene_objects = [base, *variants]
    solver = SimsRig(base, armature)
    for slot in available_outfits(armature):
        select_outfit(armature, slot)
        bpy.context.view_layer.update()
        visible = [ob for ob in scene_objects if not ob.hide_render and not ob.hide_viewport]
        require(len(visible) == 1 and visible[0].get(VARIANT, "basis") == slot,
                f"Visibility driver did not isolate {slot}")
        ob = visible[0]
        deformed = False
        rest = np.empty(len(ob.data.vertices) * 3, dtype=np.float32)
        ob.data.vertices.foreach_get("co", rest)
        for clip, meta in CLIPS.items():
            solver.pose_clip(clip, (meta["duration"] or 4) * .43)
            dg = bpy.context.evaluated_depsgraph_get()
            evaluated = ob.evaluated_get(dg)
            coords = np.empty(len(evaluated.data.vertices) * 3, dtype=np.float32)
            evaluated.data.vertices.foreach_get("co", coords)
            require(len(coords) > 0 and np.all(np.isfinite(coords)), f"Invalid mesh: {slot}/{clip}")
            if len(coords) == len(rest):
                deformed |= bool(np.max(np.abs(coords - rest)) > .001)
        require(deformed, f"Outfit did not follow the rig: {slot}")
        solver.clear()
    select_outfit(armature, "basis")
    bpy.context.view_layer.update()


def process(avatar, write, source_dir=None):
    name, master = AVATARS[avatar]
    bpy.ops.wm.open_mainfile(filepath=str(master), load_ui=False, use_scripts=False)
    base, armature = rest_pair(bpy.context.scene)
    if source_dir:
        directory = Path(source_dir)
    else:
        directory = _SIMS / "Mark Phillips" if avatar == "mark_phillips" else master.parent
    variants = [o for o in armature.children if o.get(VARIANT)]
    installed = {o[VARIANT]: o for o in variants}
    require(len(installed) == len(variants), f"Duplicate outfit slot: {avatar}")
    changed = False
    for slot in SLOTS[1:]:
        candidates = sorted((directory / slot.capitalize()).glob("*.dae"))
        if not candidates:
            print(f"OUTFITS_MISSING {avatar}/{slot}", flush=True)
            continue
        require(len(candidates) == 1, f"Ambiguous source: {avatar}/{slot}")
        if slot in installed:
            raw = candidates[0].read_bytes()
            obj = installed[slot]
            require(obj["visible_outfit_source_sha256"] == sha256(raw).hexdigest(),
                    f"Existing source changed: {avatar}/{slot} (not overwriting)")
            _, _, _, pos, indices = read_mesh(one(ET.fromstring(raw), "c:library_geometries/c:geometry"))
            verify_geometry(obj.data, pos, indices)
            require(all(n.image.packed_file for mat in obj.data.materials for n in mat.node_tree.nodes
                        if n.type == "TEX_IMAGE" and n.image), f"Unpacked texture: {avatar}/{slot}")
            continue
        obj = import_variant(candidates[0], base, armature, slot)
        variants.append(obj)
        changed = True
        print(f"OUTFITS_SOURCE {avatar}/{slot} {len(obj.data.vertices)} vertices {len(obj.data.polygons)} triangles", flush=True)
    require(bool(variants), f"No outfits for {name}")
    # Restore the exact preceding pose after checking all variants against all clips.
    pose = {p.name: p.matrix_basis.copy() for p in armature.pose.bones}
    if changed:
        install_switch(base, armature, variants)
    exercise(base, armature, variants)
    for bone in armature.pose.bones:
        bone.matrix_basis = pose[bone.name]
    if write and changed:
        bpy.context.preferences.filepaths.save_version = 0
        status = bpy.ops.wm.save_as_mainfile(filepath=str(master), check_existing=False)
        require(status == {"FINISHED"}, "Master save failed")
    print(f"OUTFITS_OK {avatar} {len(variants)} variants × {len(CLIPS)} clips saved={write and changed}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--avatar", choices=AVATARS, action="append")
    parser.add_argument("--source-dir", type=Path,
                        help="Quellordner mit Alltag/Sport/Nude (Standard: neben dem Master)")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    for key in args.avatar or AVATARS:
        process(key, args.write, args.source_dir)

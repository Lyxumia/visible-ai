"""Jannik's preview grade: mask the local atlas without editing its packed maps."""

from hashlib import sha256

import bpy
import numpy as np


_ATLAS = (2048, 4096)
_DIFFUSE_SHA = "21798783d7b89e77d06d2e13f1f9f13e0b923c6cd51ce603e026464e4d11cc07"
_UV_SHA = "4cb69ec9be181b15a36ab036c87b291e436f5fb0cabb2e598a76b6fcd6c5336a"
_PREVIEW = "Jannik colour preview"
# About half a stop in scene-linear light, with only a mild warm bias.
_SKIN = (.675, .638, .566)
_HAIR = (.44, .41, .35)
_HAIR_DESATURATION = .10
# Scene-linear multipliers for the still finish. Retain the source shading
# and keep the red/green balance closer than a uniform orange overlay.
_STILL_SKIN = (.365, .303, .244)
_STILL_HAIR = (.176, .126, .084)

# Local samples from the baked axillary seams (top-origin 640×1280 atlas
# reference). The offset samples nearby clean skin on the same UV island.
_AXILLA_SEAMS = (
    (8, 735, 13, 30, 15), (154, 735, 13, 30, -15),
    (166, 738, 16, 33, 18), (311, 737, 14, 31, -15),
    (332, 651, 13, 23, 15), (442, 651, 15, 25, -16),
    (531, 651, 15, 25, 16), (633, 651, 14, 23, -15),
)

# Top-origin native atlas pixels. Above y=1024 only hair cards are sampled.
# Below that, the same field serves the scalp AND more cards around the face.
# This outline only locates the transition; the diffuse keys the actual wisps.
_SCALP = (
    (385, 1024), (1644, 1024), (1799, 1140), (2051, 1504),
    (2051, 1882), (1940, 1871), (1810, 1802), (1690, 1735),
    (1678, 1717), (1713, 1570), (1705, 1510), (1625, 1422),
    (1536, 1400), (1470, 1400), (1460, 1460), (1420, 1572),
    (1405, 1545), (1410, 1473), (1454, 1402), (1380, 1363),
    (1271, 1314), (1199, 1272), (1100, 1285), (1000, 1285),
    (892, 1287), (842, 1293), (794, 1310), (794, 1276),
    (711, 1330), (573, 1395), (616, 1474), (626, 1533),
    (602, 1572), (571, 1513), (563, 1451), (423, 1409),
    (325, 1559), (365, 1720), (279, 1773), (171, 1830),
    (43, 1867), (-4, 1876), (-4, 1468), (238, 1135),
)


def _smooth(lo, hi, value):
    t = np.clip((value - lo) / (hi - lo), 0., 1.)
    return t * t * (3. - 2. * t)


def _scalp_outline(x, y):
    inside = np.zeros((y.size, x.size), dtype=bool)
    for (x0, y0), (x1, y1) in zip(_SCALP, _SCALP[1:] + _SCALP[:1]):
        if y0 == y1:
            continue
        rows = (y >= min(y0, y1)) & (y < max(y0, y1))
        edge = x0 + (y[rows] - y0) * (x1 - x0) / (y1 - y0)
        inside[rows] ^= x < edge[:, None]
    return inside


def _expand(mask, radius):
    """Dilate a Boolean mask with a square neighbourhood, extending atlas edges."""
    for axis in (0, 1):
        rows = mask if axis == 1 else mask.T
        rows = np.pad(rows, ((0, 0), (radius, radius)), mode="edge")
        sums = np.cumsum(np.pad(rows, ((0, 0), (1, 0))), axis=1, dtype=np.int32)
        span = 2 * radius + 1
        expanded = sums[:, span:] != sums[:, :-span]
        mask = expanded if axis == 1 else expanded.T
    return mask


def _baked_body_hair(green):
    """Key fine, dark hairs only in the painted groom areas of the lower atlas."""
    h, w = green.shape
    x = (np.arange(w, dtype=np.float32)[None, :] + .5)*640/w
    y = (np.arange(h, dtype=np.float32)[:, None] + .5)*640/h + 640
    coverage = np.zeros_like(green)
    for cx, cy, rx, ry in (
        (87, 732, 60, 38), (86, 830, 25, 115), (88, 913, 37, 24),
        (74, 1065, 68, 191), (238, 1066, 79, 186),
        (388, 831, 54, 91), (594, 830, 49, 91),
    ):
        np.maximum(coverage, 1.-_smooth(.46, 1., ((x-cx)/rx)**2 + ((y-cy)/ry)**2), out=coverage)
    smooth = green
    radius = 5
    for axis in (0, 1):
        pads = [(0, 0), (0, 0)]
        pads[axis] = (radius, radius)
        padded = np.pad(smooth, pads, mode="edge")
        pads[axis] = (1, 0)
        cumulative = np.cumsum(np.pad(padded, pads), axis=axis, dtype=np.float32)
        rows = np.moveaxis(cumulative, axis, 0)
        span = 2*radius+1
        smooth = np.moveaxis((rows[span:] - rows[:-span])/span, 0, axis)
    return coverage * _smooth(.013, .047, smooth - green)


def _iris_weights(rgb):
    """Native atlas patch, keyed so sclera, pupil and catchlights stay intact."""
    y = np.arange(1080, 1178, dtype=np.float32)[:, None] + .5
    x = np.arange(54, 150, dtype=np.float32)[None, :] + .5
    r, g, b = rgb[1080:1178, 54:150, :3].transpose(2, 0, 1)
    radius = np.sqrt(((x-102.)/42.)**2 + ((y-1129.)/43.)**2)
    return ((1.-_smooth(.91, 1.02, radius)) * _smooth(.022, .095, b-r)
            * _smooth(.014, .062, b-g) * _smooth(.075, .19, b))


def _atlas_weights(atlas, still_finish):
    """Return diffuse coverage and hair weights without changing atlas pixels."""
    width, height = _ATLAS
    half = height // 2
    # Packed 8-bit sRGB image pixels are exposed by Blender as encoded floats,
    # bottom-to-top. The shader still samples the original using sRGB decoding.
    pixels = np.empty((height, width, 4), dtype=np.float32)
    atlas.pixels.foreach_get(pixels.ravel())
    r, g, b = pixels[::-1][1024:half, :, :3].transpose(2, 0, 1)
    rg = 255. * (r - g)
    tone = 255. * (g - b) - .63 * rg
    x = np.arange(width, dtype=np.float32) + .5
    y = np.arange(1024, half, dtype=np.float32) + .5
    outline = _scalp_outline(x, y)
    core = ~_expand(~outline, 28)
    guard = _expand(outline, 22)
    scalp = guard * np.maximum(core, _smooth(-3., 6., tone) * (1. - _smooth(25., 34., rg)))

    xx, yy = x[None, :], y[:, None]
    # Painted brows, not brow mesh islands. The colour key retains the tapered
    # ends and antialiasing without picking up eyelids or the bridge of the nose.
    brow_windows = (((xx >= 801) & (xx < 988)) | ((xx >= 1059) & (xx < 1244))) & (
        (yy >= 1393) & (yy < 1448))
    brows = brow_windows * _smooth(-3., 9., tone)

    # Separate eye, lash, teeth and inner-mouth islands in the shared atlas.
    untouched = (((xx < 212) & (yy < 1244)) |
                 ((xx < 118) & (yy >= 1244) & (yy < 1307)) |
                 ((xx >= 1810) & (yy < 1240)) |
                 ((xx >= 1940) & (yy < 1326)))
    mask = np.ones((height if still_finish else half, width, 4), dtype=np.float32)
    mask[1024:half, :, 0] = ~untouched
    mask[1024:half, :, 1] = np.maximum(scalp, brows)
    mask[:, :, 2] = 0.
    if still_finish:
        mask[half:, :, 1] = 0.
        mask[half:, :, 2] = _baked_body_hair(pixels[::-1][half:, :, 1])
        mask[:, :, 3] = 0.
        mask[1080:1178, 54:150, 3] = _iris_weights(pixels[::-1])
    return mask


def _axilla_weights():
    x = np.arange(640, dtype=np.float32)[None, :] + .5
    y = np.arange(640, 1280, dtype=np.float32)[:, None] + .5
    weights = np.zeros((640, 640, 4), dtype=np.float32)
    weights[:, :, 3] = 1.
    for cx, cy, rx, ry, shift in _AXILLA_SEAMS:
        radius = ((x-cx)/rx)**2 + ((y-cy)/ry)**2
        weight = 1. - _smooth(.30, 1., radius)
        pick = weight > weights[:, :, 0]
        weights[:, :, 0][pick] = weight[pick]
        weights[:, :, 1][pick] = .5 + shift/64.
    return weights


def _axilla_skin_attributes(body, uv, image):
    """Interpolate clean skin across UV splits, on welded rest-space points."""
    from avatar_jannik_shoulder import _welded_graph

    mesh = body.data
    regions, points, neighbours = _welded_graph(mesh)
    x, y, z = np.asarray(points).T
    radius = np.sqrt(((np.abs(x)-.177)/.090)**2 + ((y-.038)/.164)**2 + ((z-1.429)/.127)**2)
    coverage = 1.-_smooth(.63, 1., radius)
    active = np.flatnonzero(coverage)
    group_id = np.empty(len(mesh.vertices), dtype=np.intp)
    for i, ids in enumerate(regions):
        group_id[ids] = i
    needed = set(active)
    needed.update(k for i in active for k in neighbours[i])
    samples = {i: [] for i in needed}
    width, height = image.size
    pixels = np.empty((height, width, 4), dtype=np.float32)
    image.pixels.foreach_get(pixels.ravel())
    scale = np.array((width, height))
    for face in mesh.polygons:
        groups = group_id[list(face.vertices)]
        if not any(i in needed for i in groups):
            continue
        st = np.array([uv.uv[j].vector[:] for j in face.loop_indices])*scale
        inward = st.mean(axis=0)-st
        # Sample just inside the polygon, never across an atlas island border.
        xy = np.clip(np.floor(st+inward*np.minimum(.22, 4./np.maximum(1., np.linalg.norm(
            inward, axis=1)))[:, None]).astype(int), (0, 0), (width-1, height-1))
        for i, (u, v) in zip(groups, xy):
            if i in needed:
                samples[i].append(pixels[v, u, :3])
    srgb = np.zeros((len(regions), 3), dtype=np.float32)
    for i in needed:
        if samples[i]:
            srgb[i] = np.median(samples[i], axis=0)
    # Harmonic interpolation removes baked strands and shade jumps in the
    # centre; the unchanged material supplies the edge of the local patch.
    boundary = [i for i in needed if coverage[i] < .11 and samples[i]]
    for side in (-1, 1):
        good = [i for i in boundary if x[i]*side > 0]
        initial = np.median(srgb[good], axis=0)
        srgb[active[x[active]*side > 0]] = initial
    fixed = srgb.copy()
    xyz = np.asarray(points)
    rows = []
    for i in active:
        ids = np.array(sorted(neighbours[i]), dtype=np.intp)
        if not len(ids):
            continue
        weight = 1./np.maximum(.009, np.linalg.norm(xyz[ids]-xyz[i], axis=1))
        rows.append((i, ids, weight/weight.sum()))
    # Keep a softly varying rim rather than replacing it with a flat swatch.
    for i in active:
        if samples[i] and coverage[i] < .45:
            fixed[i] = np.median(samples[i], axis=0)
    for _ in range(32):
        new = srgb.copy()
        for i, ids, weights in rows:
            mix = min(1., coverage[i]*2.8)
            new[i] = (1.-mix)*fixed[i] + mix*(weights @ srgb[ids])
        srgb = new
    rgb = np.where(srgb > .04045, ((srgb+.055)/1.055)**2.4, srgb/12.92)
    colours = np.column_stack((rgb[group_id]*_STILL_SKIN, np.ones(len(group_id))))
    mesh.color_attributes.new(name="j_axilla_skin", type="FLOAT_COLOR",
                              domain="POINT").data.foreach_set("color", colours.astype("f4").ravel())
    mesh.attributes.new("j_axilla_skin_mask", "FLOAT", "POINT").data.foreach_set(
        "value", coverage[group_id].astype("f4"))


def _grade(tree, source, mask, axilla, still_finish):
    nodes, links = tree.nodes, tree.links

    def node(kind, label, x, y):
        result = nodes.new(kind)
        result.label = label
        result.location = x, y
        return result

    def mix(label, factor, a, b, x, y, blend="MIX"):
        result = node("ShaderNodeMixRGB", label, x, y)
        result.blend_type = blend
        for socket, value in zip(result.inputs, (factor, a, b)):
            if isinstance(value, bpy.types.NodeSocket):
                links.new(value, socket)
            else:
                socket.default_value = value
        return result.outputs[0]

    uv = node("ShaderNodeUVMap", "Original render UV", -1020, -420)
    uv.uv_map = "UVMap_0"
    mask_uv = uv.outputs[0]
    if not still_finish:
        coords = node("ShaderNodeVectorMath", "Upper atlas; extend skin toward body", -820, -420)
        coords.operation = "MULTIPLY_ADD"
        coords.inputs[1].default_value = (1., 2., 1.)
        coords.inputs[2].default_value = (0., -1., 0.)
        links.new(mask_uv, coords.inputs[0])
        mask_uv = coords.outputs[0]
    mask_node = node("ShaderNodeTexImage", "Jannik scalp, brow and detail coverage", -610, -420)
    mask_node.image = mask
    mask_node.extension = "EXTEND"
    links.new(mask_uv, mask_node.inputs["Vector"])
    split = node("ShaderNodeSeparateColor", "Coverage / hair", -350, -420)
    links.new(mask_node.outputs["Color"], split.inputs[0])

    base = source.outputs["Color"]
    torso_uv = node("ShaderNodeVectorMath", "Lower atlas", -820, -720)
    torso_uv.operation = "MULTIPLY"
    torso_uv.inputs[1].default_value = (1., 2., 1.)
    links.new(uv.outputs[0], torso_uv.inputs[0])
    cleanup = node("ShaderNodeTexImage", "Painted armpit flyaways", -620, -720)
    cleanup.image, cleanup.extension = axilla, "CLIP"
    links.new(torso_uv.outputs[0], cleanup.inputs["Vector"])
    separate = node("ShaderNodeSeparateColor", "Coverage / nearby skin offset", -360, -720)
    links.new(cleanup.outputs["Color"], separate.inputs[0])
    offset = node("ShaderNodeMath", "Clean skin beside seam", -140, -810)
    offset.operation = "MULTIPLY_ADD"
    offset.inputs[1].default_value = .10
    offset.inputs[2].default_value = -.05
    links.new(separate.outputs["Green"], offset.inputs[0])
    delta = node("ShaderNodeCombineXYZ", "Horizontal atlas shift", 40, -810)
    links.new(offset.outputs[0], delta.inputs["X"])
    neighbour_uv = node("ShaderNodeVectorMath", "Same UV island", 220, -810)
    neighbour_uv.operation = "ADD"
    links.new(uv.outputs[0], neighbour_uv.inputs[0])
    links.new(delta.outputs[0], neighbour_uv.inputs[1])
    neighbour = node("ShaderNodeTexImage", "Original skin sample", 400, -760)
    neighbour.image, neighbour.extension = source.image, "EXTEND"
    links.new(neighbour_uv.outputs[0], neighbour.inputs["Vector"])
    base = mix("Reduce baked stray hairs, keep anatomy", separate.outputs["Red"],
               base, neighbour.outputs["Color"], 660, -650, "LIGHTEN")

    grey = node("ShaderNodeRGBToBW", "Keep strand shading", -800, -70)
    links.new(base, grey.inputs[0])
    neutral = mix("Reduce gold saturation", .19 if still_finish else _HAIR_DESATURATION,
                  base, grey.outputs[0], -600, -70)
    hair = mix("Warm dark brown" if still_finish else "Dark blond", 1., neutral,
               (*(_STILL_HAIR if still_finish else _HAIR), 1.), -370, -70, "MULTIPLY")
    tan = mix("Sunkissed skin", 1., base, (*(_STILL_SKIN if still_finish else _SKIN), 1.),
              -370, 150, "MULTIPLY")
    if still_finish:
        body_hair = mix("Warm baked fibres", 1., tan, (.73, .67, .59, 1.),
                        -380, 400, "MULTIPLY")
        tan = mix("Tint fine texture fibres, not skin", split.outputs["Blue"],
                  tan, body_hair, -110, 150)
    colour = mix("Skin / hair", split.outputs["Green"], tan, hair, -140, -70)
    spec = node("ShaderNodeMath", "Softer highlights on hair", 60, -280)
    spec.operation = "MULTIPLY_ADD"
    spec.inputs[1].default_value = -.28 if still_finish else -.22
    spec.inputs[2].default_value = .37 if still_finish else .50
    links.new(split.outputs["Green"], spec.inputs[0])
    specular = spec.outputs[0]
    if still_finish:
        detail_spec = node("ShaderNodeMix", "Preserve eye and mouth specular", 260, -260)
        detail_spec.data_type = "FLOAT"
        detail_spec.inputs["A"].default_value = .50
        links.new(specular, detail_spec.inputs["B"])
        links.new(split.outputs["Red"], detail_spec.inputs["Factor"])
        specular = detail_spec.outputs["Result"]
    graded = mix("Preserve eye and mouth islands", split.outputs["Red"], base, colour, 60, -70)
    if still_finish:
        iris = mix("Natural deep blue iris", 1., base, (.055, .090, .22, 1.), 310, 160, "MULTIPLY")
        graded = mix("Iris only – preserve pupil and catchlights",
                     mask_node.outputs["Alpha"], graded, iris, 550, -70)
        iris_spec = node("ShaderNodeMix", "Avoid washed-out iris under studio light", 500, -260)
        iris_spec.data_type = "FLOAT"
        iris_spec.inputs["B"].default_value = .12
        links.new(specular, iris_spec.inputs["A"])
        links.new(mask_node.outputs["Alpha"], iris_spec.inputs["Factor"])
        specular = iris_spec.outputs["Result"]
    return graded, specular


def apply_colour(solver, *, still_finish=False):
    """Attach the verified in-memory preview material and return it (idempotent)."""
    body = solver.body
    if body.name.split(".")[0] != "JannikSchumann_Body" or len(body.material_slots) != 1:
        raise ValueError("Janniks Farbvorschau benötigt das originale Jannik-Basismesh.")
    slot = body.material_slots[0]
    original = slot.material
    if original and original.get(_PREVIEW):
        return original
    tree = original.node_tree if original else None
    surface = tree.nodes.get("Principled BSDF") if tree else None
    base = surface.inputs["Base Color"] if surface else None
    link = base.links[0] if base and base.is_linked else None
    source = link.from_node if link else None
    image = source.image if source and source.type == "TEX_IMAGE" else None
    uv = body.data.uv_layers.get("UVMap_0")
    if (image is None or tuple(image.size) != _ATLAS or image.is_float or
            image.colorspace_settings.name != "sRGB" or not image.packed_file or
            sha256(image.packed_file.data).hexdigest() != _DIFFUSE_SHA or
            source.inputs["Vector"].is_linked or link.from_socket.name != "Color" or
            not uv or not uv.active_render):
        raise ValueError("Janniks Farbvorschau passt nicht zum aktiven Diffusatlas.")
    coords = np.empty(len(uv.uv) * 2, dtype="<f4")
    uv.uv.foreach_get("vector", coords)
    if sha256(coords).hexdigest() != _UV_SHA:
        raise ValueError("Janniks Farbvorschau benötigt die geprüften Atlas-UVs.")

    weights = _atlas_weights(image, still_finish)
    width, height = _ATLAS
    mask = bpy.data.images.new("Jannik – diffuse grading mask", width, weights.shape[0],
                               alpha=still_finish)
    mask.colorspace_settings.name = "Non-Color"
    if still_finish:
        mask.alpha_mode = "CHANNEL_PACKED"
    mask.pixels.foreach_set(np.ascontiguousarray(weights[::-1]).ravel())
    mask.update()
    axilla = bpy.data.images.new("Jannik – baked axilla edge mask", 640, 640)
    axilla.colorspace_settings.name = "Non-Color"
    axilla.pixels.foreach_set(np.ascontiguousarray(_axilla_weights()[::-1]).ravel())
    axilla.update()
    material = original.copy()
    material.name = f"{original.name} – colour preview"
    material[_PREVIEW] = True
    tree = material.node_tree
    base = tree.nodes[surface.name].inputs["Base Color"]
    output, spec = _grade(tree, tree.nodes[source.name], mask, axilla, still_finish)
    if still_finish and getattr(solver, "axilla_finish", False):
        _axilla_skin_attributes(body, uv, image)
        nodes, links = tree.nodes, tree.links
        shader = tree.nodes[surface.name]
        area = nodes.new("ShaderNodeAttribute")
        area.attribute_name, area.label = "j_axilla_skin_mask", "Axilla-only seam mask"
        skin = nodes.new("ShaderNodeVertexColor")
        skin.layer_name = "j_axilla_skin"
        merge = nodes.new("ShaderNodeMixRGB")
        links.new(area.outputs["Fac"], merge.inputs[0])
        links.new(output, merge.inputs[1])
        links.new(skin.outputs["Color"], merge.inputs[2])
        output = merge.outputs[0]
        normal_link = shader.inputs["Normal"].links
        if normal_link and normal_link[0].from_node.type == "NORMAL_MAP":
            normal_map = normal_link[0].from_node
            strength = normal_map.inputs["Strength"]
            if not strength.is_linked:
                diminish = nodes.new("ShaderNodeMath")
                diminish.operation = "MULTIPLY_ADD"
                diminish.inputs[1].default_value = -strength.default_value
                diminish.inputs[2].default_value = strength.default_value
                links.new(area.outputs["Fac"], diminish.inputs[0])
                links.new(diminish.outputs[0], strength)
        rough = shader.inputs["Roughness"]
        if rough.is_linked:
            smooth = nodes.new("ShaderNodeMix")
            smooth.data_type = "FLOAT"
            smooth.inputs[3].default_value = .58
            links.new(rough.links[0].from_socket, smooth.inputs[2])
            links.new(area.outputs["Fac"], smooth.inputs[0])
            links.new(smooth.outputs[0], rough)
    tree.links.new(output, base)
    specular = tree.nodes[surface.name].inputs["Specular IOR Level"]
    if not specular.is_linked and abs(specular.default_value-.50) < 1e-6:
        tree.links.new(spec, specular)
    # Object-level override leaves the original material and mesh data alone.
    slot.link = "OBJECT"
    slot.material = material
    return material

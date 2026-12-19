"""Blend the imported shoulder weights across the skin, including UV seams."""

from collections import defaultdict
from math import exp

import bpy
import numpy as np


def _welded_graph(mesh):
    regions = []
    key_to_id = {}
    class_id = []
    for v in mesh.vertices:
        key = tuple(round(q, 5) for q in v.co)
        if key not in key_to_id:
            key_to_id[key] = len(regions)
            regions.append([])
        i = key_to_id[key]
        class_id.append(i)
        regions[i].append(v.index)
    sample = [mesh.vertices[v[0]].co for v in regions]
    adj = defaultdict(set)
    for edge in mesh.edges:
        u, v = (class_id[i] for i in edge.vertices)
        if u != v:
            adj[u].add(v)
            adj[v].add(u)
    return regions, sample, adj


def soften_shoulder_weights(body, bone_names, *, axilla_finish=False):
    """Local diffusion on rest neighbours; doesn't relocate a vertex or joint."""
    mesh = body.data
    deform = {g.index for g in body.vertex_groups if g.name in bone_names}
    regions, sample, adj = _welded_graph(mesh)
    strength = []
    for x, y, z in sample:
        r = ((abs(x)-.212)/.138)**2 + ((y-.018)/.178)**2 + ((z-1.430)/.162)**2
        w = .66*exp(-1.5*r)*(1-r)**2 if r < 1 else 0.
        if axilla_finish:
            fold = ((abs(x)-.180)/.077)**2 + ((y-.026)/.125)**2 + ((z-1.451)/.105)**2
            # Broaden the transition between upper arm and chest around the
            # narrow fold; leave the wrist, elbow and upper deltoid weights alone.
            w = max(w, .79*max(0., 1.-fold)**1.4)
        strength.append(w)
    adj = {u: ns for u, ns in adj.items() if strength[u] or any(strength[v] for v in ns)}
    weights = {}
    for u in adj:
        vals = defaultdict(float)
        for i in regions[u]:
            for g in mesh.vertices[i].groups:
                if g.group in deform:
                    vals[g.group] += g.weight/len(regions[u])
        weights[u] = dict(vals)
    # Diffuse across anatomical neighbours only. UV-island duplicates have
    # the same result and therefore cannot open a seam under the arm.
    for _ in range(7):
        nxt = weights.copy()
        for u, neighbours in adj.items():
            influence = strength[u]
            if not influence:
                continue
            accum = defaultdict(float, {b: w*(1-influence) for b, w in weights[u].items()})
            dist = {v: 1/max(.005, (sample[u]-sample[v]).length) for v in neighbours}
            total = sum(dist.values())
            for v, inv in dist.items():
                for b, w in weights[v].items():
                    accum[b] += influence*inv/total*w
            nxt[u] = dict(accum)
        weights = nxt
    groups = list(body.vertex_groups)
    for u, values in weights.items():
        if not strength[u]:
            continue
        values = {bone: w for bone, w in values.items() if w > .0005}
        total = sum(values.values())
        if not total:
            continue
        ids = regions[u]
        original = {g.group for i in ids for g in mesh.vertices[i].groups if g.group in deform}
        for g in original - values.keys():
            groups[g].remove(ids)
        for b, w in values.items():
            groups[b].add(ids, w/total, "REPLACE")


def add_axilla_fairing(body, *, axilla_finish=False):
    """Pose-local smoothing stencil across welded arm/torso UV boundaries."""
    mesh = body.data
    regions, sample, adj = _welded_graph(mesh)
    count = len(mesh.vertices)
    width = 14 if axilla_finish else 10
    corners = np.broadcast_to(np.arange(count, dtype=np.int32)[:, None], (count, width)).copy()
    weights = np.zeros((count, width), dtype=np.float32)
    weights[:, 0] = 1.
    masks = np.zeros((count, 2), dtype=np.float32)
    sigma = .031 if axilla_finish else .025
    tip_width = 8
    tip_ids = np.broadcast_to(np.arange(count, dtype=np.int32)[:, None], (count, tip_width)).copy()
    tip_weights = np.zeros((count, tip_width), dtype=np.float32)
    tip_weights[:, 0] = 1.
    tip_mask = np.zeros(count, dtype=np.float32)
    for u, (x, y, z) in enumerate(sample):
        radius = ((abs(x)-.181)/.125)**2 + ((y-.039)/.181)**2 + ((z-1.437)/.138)**2
        if radius >= 1 or not adj[u]:
            continue
        # A two-ring distance-weighted stencil avoids a hard length scale
        # at the change in tessellation between chest and upper arm.
        ids = sorted(set(adj[u]).union(*(adj[v] for v in adj[u])),
                     key=lambda v: ((sample[u]-sample[v]).length_squared, v))[:width]
        w = np.array([exp(-(sample[u]-sample[v]).length_squared/(2*sigma**2)) for v in ids])
        for i in regions[u]:
            corners[i, :len(ids)] = [regions[v][0] for v in ids]
            weights[i] = 0.
            weights[i, :len(ids)] = w/w.sum()
            masks[i, int(x < 0)] = min(1., (1.-radius)*1.6)**1.55
        if axilla_finish:
            fold = ((abs(x)-.178)/.066)**2 + ((y-.056)/.142)**2 + ((z-1.452)/.090)**2
            if fold < 1:
                # Relax the short edge across the fold tip on the already
                # faired mesh. Identical stencils on the two UV charts keep it closed.
                near = sorted(adj[u], key=lambda v: ((sample[u]-sample[v]).length_squared, v))[:tip_width]
                dist = np.array([max(.008, (sample[u]-sample[v]).length) for v in near])
                w = 1./dist
                tip_ids[regions[u], :len(near)] = [regions[v][0] for v in near]
                tip_weights[regions[u]] = 0.
                tip_weights[regions[u], :len(near)] = w/w.sum()
                tip_mask[regions[u]] = .86*(1.-fold)**1.35
    group = bpy.data.node_groups.new("Jannik – Achselfläche über UV-Nähte entspannen", "GeometryNodeTree")
    for label, values in (("l", masks[:, 0]), ("r", masks[:, 1])):
        attr = mesh.attributes.get(f"j_axilla_mask_{label}") or mesh.attributes.new(
            f"j_axilla_mask_{label}", "FLOAT", "POINT")
        attr.data.foreach_set("value", np.ascontiguousarray(values, dtype=np.float32))
    group.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    group.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    nodes, links = group.nodes, group.links
    entry, exit_ = nodes.new("NodeGroupInput"), nodes.new("NodeGroupOutput")
    source = nodes.new("GeometryNodeInputPosition").outputs["Position"]

    def attribute(name, kind, array):
        attr = mesh.attributes.new(name, kind, "POINT")
        attr.data.foreach_set("value", np.ascontiguousarray(array))
        node = nodes.new("GeometryNodeInputNamedAttribute")
        node.data_type = kind
        node.inputs["Name"].default_value = name
        return node.outputs["Attribute"]

    def vec(op, a, b):
        node = nodes.new("ShaderNodeVectorMath")
        node.operation = op
        links.new(a, node.inputs[0])
        links.new(b, node.inputs["Scale"] if op == "SCALE" else node.inputs[1])
        return node.outputs["Vector"]

    gain_name = "j_axilla_fairing"
    gain = attribute(gain_name, "FLOAT", np.zeros(count, dtype=np.float32))
    geo = entry.outputs["Geometry"]
    arrays = [(attribute(f"j_axilla_v{i}", "INT", corners[:, i]),
               attribute(f"j_axilla_w{i}", "FLOAT", weights[:, i])) for i in range(width)]
    result = None
    for index, value in arrays:
        stencil = nodes.new("GeometryNodeSampleIndex")
        stencil.domain, stencil.data_type = "POINT", "FLOAT_VECTOR"
        for out, key in ((geo, "Geometry"), (source, "Value"), (index, "Index")):
            links.new(out, stencil.inputs[key])
        weighted = vec("SCALE", stencil.outputs["Value"], value)
        result = weighted if result is None else vec("ADD", result, weighted)
    place = nodes.new("GeometryNodeSetPosition")
    links.new(geo, place.inputs["Geometry"])
    position_gain = gain
    if axilla_finish:
        shape_strength = nodes.new("ShaderNodeMath")
        shape_strength.operation = "MULTIPLY"
        shape_strength.use_clamp = True
        shape_strength.inputs[1].default_value = 1.35
        links.new(gain, shape_strength.inputs[0])
        position_gain = shape_strength.outputs[0]
    links.new(vec("SCALE", vec("SUBTRACT", result, source), position_gain), place.inputs["Offset"])
    output = place.outputs["Geometry"]
    if axilla_finish:
        tips = None
        for i in range(tip_width):
            index = attribute(f"j_axilla_tip_v{i}", "INT", tip_ids[:, i])
            value = attribute(f"j_axilla_tip_w{i}", "FLOAT", tip_weights[:, i])
            stencil = nodes.new("GeometryNodeSampleIndex")
            stencil.domain, stencil.data_type = "POINT", "FLOAT_VECTOR"
            for out, key in ((output, "Geometry"), (source, "Value"), (index, "Index")):
                links.new(out, stencil.inputs[key])
            weighted = vec("SCALE", stencil.outputs["Value"], value)
            tips = weighted if tips is None else vec("ADD", tips, weighted)
        amount = nodes.new("ShaderNodeMath")
        amount.operation = "MULTIPLY"
        links.new(gain, amount.inputs[0])
        links.new(attribute("j_axilla_tip_mask", "FLOAT", tip_mask), amount.inputs[1])
        relax = nodes.new("GeometryNodeSetPosition")
        links.new(output, relax.inputs["Geometry"])
        links.new(vec("SCALE", vec("SUBTRACT", tips, source), amount.outputs[0]), relax.inputs["Offset"])
        output = relax.outputs["Geometry"]
        # UV vertices stay separate for the texture and the groom, but use the
        # same pose-dependent normal at the fold instead of two imported normals.
        reverse = np.repeat(np.arange(count, dtype=np.int32)[:, None], 4, axis=1)
        shares = np.zeros((count, 4), dtype=np.float32)
        shares[:, 0] = 1.
        for ids, (x, y, z) in zip(regions, sample):
            if not (.095 < abs(x) < .30 and -.14 < y < .20 and 1.31 < z < 1.58):
                continue
            representatives = ids[:4]
            reverse[ids, :len(representatives)] = representatives
            shares[ids] = 0.
            shares[ids, :len(representatives)] = 1./len(representatives)
        normal = nodes.new("GeometryNodeInputNormal").outputs["Normal"]
        common = None
        for i in range(reverse.shape[1]):
            lookup = nodes.new("GeometryNodeSampleIndex")
            lookup.domain, lookup.data_type = "POINT", "FLOAT_VECTOR"
            links.new(output, lookup.inputs["Geometry"])
            links.new(normal, lookup.inputs["Value"])
            links.new(attribute(f"j_axilla_normal_v{i}", "INT", reverse[:, i]), lookup.inputs["Index"])
            weight = attribute(f"j_axilla_normal_w{i}", "FLOAT", shares[:, i])
            term = vec("SCALE", lookup.outputs["Value"], weight)
            common = term if common is None else vec("ADD", common, term)
        blend = nodes.new("ShaderNodeMix")
        blend.data_type = "VECTOR"
        feather = nodes.new("ShaderNodeMapRange")
        feather.interpolation_type = "SMOOTHSTEP"
        feather.inputs["From Max"].default_value = .43
        links.new(gain, feather.inputs["Value"])
        links.new(feather.outputs["Result"], blend.inputs[0])
        links.new(normal, blend.inputs[4])
        links.new(common, blend.inputs[5])
        normalized = nodes.new("ShaderNodeVectorMath")
        normalized.operation = "NORMALIZE"
        links.new(blend.outputs[1], normalized.inputs[0])
        set_normal = nodes.new("GeometryNodeSetMeshNormal")
        set_normal.mode, set_normal.domain = "FREE", "CORNER"
        links.new(output, set_normal.inputs["Mesh"])
        links.new(normalized.outputs["Vector"], set_normal.inputs["Custom Normal"])
        output = set_normal.outputs["Mesh"]
    links.new(output, exit_.inputs["Geometry"])
    mod = body.modifiers.new(group.name, "NODES")
    mod.node_group = group
    return mod, gain_name, masks

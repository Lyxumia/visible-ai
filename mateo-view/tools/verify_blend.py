"""Headless inspection of mateo_view.blend (run with Blender --python)."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import bpy

OUT = Path(sys.argv[sys.argv.index("--") + 1]) if "--" in sys.argv else None
arm = bpy.data.objects.get("Mateo_Rig")
report = {
    "inspected_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    "blend": "blender/" + Path(bpy.data.filepath).name,
    "blender_version": bpy.app.version_string,
    "objects": {},
    "bones": [],
    "actions": {},
    "materials": [],
    "issues": [],
}

if arm is None or arm.type != "ARMATURE":
    report["issues"].append("Mateo_Rig armature missing")
else:
    bone_names = [b.name for b in arm.data.bones]
    report["bones"] = bone_names
    report["bone_count"] = len(bone_names)
    report["deform_bone_count"] = sum(1 for b in arm.data.bones if b.use_deform)
    # every bone has a parent chain to root except root itself
    report["root_bones"] = [b.name for b in arm.data.bones if b.parent is None]
    for act in bpy.data.actions:
        fr = act.frame_range
        report["actions"][act.name] = {
            "frame_range": [float(fr[0]), float(fr[1])],
            "frame_count": int(round(fr[1] - fr[0])),
            "duration_s_at_scene_fps": float(fr[1] - fr[0]) / float(bpy.context.scene.render.fps),
            "slots": len(act.slots),
            "layers": len(act.layers),
        }

for ob in bpy.data.objects:
    if ob.type != "MESH":
        continue
    me = ob.data
    tris = sum(len(p.vertices) - 2 for p in me.polygons)
    mods = [(m.name, m.type, getattr(m, "object", None).name if getattr(m, "object", None) else None) for m in ob.modifiers]
    vg_names = [g.name for g in ob.vertex_groups]
    invalid_groups = [g for g in vg_names if arm is not None and g not in arm.data.bones]
    unweighted = 0
    max_infl = 0
    bad_sum = 0
    for v in me.vertices:
        ws = [g.weight for g in v.groups if g.weight > 1e-6]
        if not ws:
            unweighted += 1
            continue
        max_infl = max(max_infl, len(ws))
        if abs(sum(ws) - 1.0) > 1e-3:
            bad_sum += 1
    sk_info = None
    if me.shape_keys is not None:
        blocks = me.shape_keys.key_blocks
        sk_info = {
            "basis": blocks[0].name if blocks else None,
            "keys": [kb.name for kb in blocks[1:]],
            "defaults": {kb.name: round(float(kb.value), 6) for kb in blocks[1:]},
        }
    info = {
        "verts": len(me.vertices),
        "tris": tris,
        "materials": [m.name if m else None for m in me.materials],
        "shape_keys": sk_info,
        "vertex_groups": len(vg_names),
        "invalid_vertex_groups": invalid_groups,
        "unweighted_vertices": unweighted,
        "vertices_with_bad_weight_sum": bad_sum,
        "max_influences": max_infl,
        "modifiers": mods,
        "uv_layers": [uv.name for uv in me.uv_layers],
        "has_armature_binding": any(m[1] == "ARMATURE" and m[2] == "Mateo_Rig" for m in mods),
    }
    report["objects"][ob.name] = info
    if invalid_groups:
        report["issues"].append(f"{ob.name}: invalid vertex groups {invalid_groups}")
    if unweighted:
        report["issues"].append(f"{ob.name}: {unweighted} unweighted vertices")
    if bad_sum:
        report["issues"].append(f"{ob.name}: {bad_sum} vertices with weight sum != 1")
    if max_infl > 4:
        report["issues"].append(f"{ob.name}: {max_infl} influences > 4")
    if not info["has_armature_binding"]:
        report["issues"].append(f"{ob.name}: no armature modifier bound to Mateo_Rig")

for mat in bpy.data.materials:
    if not mat.use_nodes:
        continue
    tex = []
    for n in mat.node_tree.nodes:
        if n.type == "TEX_IMAGE" and n.image is not None:
            img = n.image
            tex.append({
                "image": img.name,
                "size": list(img.size),
                "packed": img.packed_file is not None,
                "filepath": img.filepath,
            })
            if img.size[0] == 0:
                report["issues"].append(f"material {mat.name}: empty texture {img.name}")
    report["materials"].append({
        "name": mat.name,
        "double_sided": not mat.use_backface_culling,
        "textures": tex,
        "principled": any(n.type == "BSDF_PRINCIPLED" for n in mat.node_tree.nodes),
        "normal_map": any(n.type == "NORMAL_MAP" for n in mat.node_tree.nodes),
    })

report["mesh_totals"] = {
    "objects": len(report["objects"]),
    "verts": sum(v["verts"] for v in report["objects"].values()),
    "tris": sum(v["tris"] for v in report["objects"].values()),
}
report["studio"] = {
    "cameras": [o.name for o in bpy.data.objects if o.type == "CAMERA"],
    "lights": [o.name for o in bpy.data.objects if o.type == "LIGHT"],
    "world": bpy.context.scene.world.name if bpy.context.scene.world else None,
    "render_engine": bpy.context.scene.render.engine,
    "view_transform": bpy.context.scene.view_settings.view_transform,
    "exposure": bpy.context.scene.view_settings.exposure,
}
body = report["objects"].get("Mateo_Body", {})
brows = report["objects"].get("Mateo_Brows", {})
body_sk = body.get("shape_keys") or {}
brow_sk = brows.get("shape_keys") or {}
expected_body_keys = ["identity_mateo", "blink_L", "blink_R", "smile_L", "smile_R",
                      "brow_up_L", "brow_up_R", "jaw_open", "mouth_wide", "mouth_round"]
if body_sk.get("keys") != expected_body_keys:
    report["issues"].append(f"Mateo_Body shape keys mismatch: {body_sk.get('keys')}")
if abs((body_sk.get("defaults") or {}).get("identity_mateo", 0.0) - 1.0) > 1e-4:
    report["issues"].append("identity_mateo default value is not 1.0")
if any(abs(v) > 1e-4 for k, v in (body_sk.get("defaults") or {}).items() if k != "identity_mateo"):
    report["issues"].append("expression shape key default is not 0.0")
if brow_sk.get("keys") != ["brow_up_L", "brow_up_R"]:
    report["issues"].append(f"Mateo_Brows shape keys mismatch: {brow_sk.get('keys')}")
if len(report["objects"]) != 7:
    report["issues"].append(f"expected 7 mesh objects, got {len(report['objects'])}")
if "M_Mouth" not in [m["name"] for m in report["materials"]] or "M_Hair_Base" not in [m["name"] for m in report["materials"]]:
    report["issues"].append("M_Mouth or M_Hair_Base material missing")

report["passed"] = len(report["issues"]) == 0 and report.get("bone_count", 0) >= 50 \
    and "Idle" in report["actions"] and "Wave" in report["actions"] and "ArmsBehindHead" in report["actions"]
text = json.dumps(report, indent=2)
if OUT is not None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text)
print("BLEND_INSPECTION_OK" if report["passed"] else "BLEND_INSPECTION_FAILED")
print(json.dumps({k: report[k] for k in ("bone_count", "actions", "mesh_totals", "issues", "passed")}, indent=1))

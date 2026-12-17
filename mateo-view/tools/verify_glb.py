#!/usr/bin/env python3
"""Static inspection of godot/assets/mateo_view.glb (stdlib only)."""
from __future__ import annotations

import json
import struct
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
GLB = HERE / "godot" / "assets" / "mateo_view.glb"
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "evidence" / "reports" / "glb_inspection.json"

EXPECTED_MESHES = ["Mateo_Body", "Mateo_Brows", "Mateo_Eyes", "Mateo_Hair", "Mateo_Mouth", "Mateo_Shorts", "Mateo_TankTop"]
EXPECTED_MATERIALS = ["M_Body_Skin", "M_Eyebrows", "M_Eyes", "M_Hair", "M_Hair_Base", "M_Mouth", "M_Shorts", "M_TankTop"]
EXPECTED_IMAGES = {"skin_tan_hairy", "skin_roughness", "eyebrow_dark", "eyes_brown", "hair_strands",
                   "mouth_interior", "shorts_normal", "shorts_cream", "tank_normal", "tank_white"}
BODY_TARGETS = ["identity_mateo", "blink_L", "blink_R", "smile_L", "smile_R",
                "brow_up_L", "brow_up_R", "jaw_open", "mouth_wide", "mouth_round"]
BROW_TARGETS = ["brow_up_L", "brow_up_R"]

data = GLB.read_bytes()
magic, version, length = struct.unpack_from("<III", data, 0)
assert magic == 0x46546C67 and version == 2 and length == len(data), "invalid GLB header"
off = 12
jlen, jtype = struct.unpack_from("<II", data, off)
gltf = json.loads(data[off + 8: off + 8 + jlen])
off2 = off + 8 + jlen
blen, btype = struct.unpack_from("<II", data, off2)
acc = gltf.get("accessors", [])

report = {
    "inspected_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    "file": str(GLB.relative_to(HERE)),
    "bytes": len(data),
    "generator": gltf.get("asset", {}).get("generator"),
    "meshes": [],
    "materials": [],
    "images": [],
    "animations": [],
    "skins": [],
    "issues": [],
}

tri_total = 0
vert_total = 0
for mesh in gltf.get("meshes", []):
    m = {
        "name": mesh.get("name"),
        "primitives": [],
        "tris": 0,
        "verts": 0,
        "morph_targets": mesh.get("extras", {}).get("targetNames", []),
        "weights": mesh.get("weights", []),
        "primitive_count": len(mesh.get("primitives", [])),
    }
    for prim in mesh.get("primitives", []):
        pos = acc[prim["attributes"]["POSITION"]]
        idx = acc[prim["indices"]] if "indices" in prim else None
        tris = (idx["count"] // 3) if idx else (pos["count"] // 3)
        m["tris"] += tris
        m["verts"] += pos["count"]
        m["primitives"].append({
            "material": gltf["materials"][prim["material"]]["name"] if "material" in prim else None,
            "tris": tris,
            "verts": pos["count"],
            "attributes": sorted(prim["attributes"].keys()),
            "morph_target_count": len(prim.get("targets", [])),
            "target_attributes": sorted(prim["targets"][0].keys()) if prim.get("targets") else [],
        })
        for req in ("NORMAL", "POSITION"):
            if req not in prim["attributes"]:
                report["issues"].append(f"{mesh.get('name')}: primitive without {req}")
        if any(k.startswith("JOINTS_1") for k in prim["attributes"]):
            report["issues"].append(f"{mesh.get('name')}: more than 4 joint influences exported")
    tri_total += m["tris"]
    vert_total += m["verts"]
    report["meshes"].append(m)

for mat in gltf.get("materials", []):
    pbr = mat.get("pbrMetallicRoughness", {})
    report["materials"].append({
        "name": mat.get("name"),
        "double_sided": mat.get("doubleSided", False),
        "has_base_color_texture": "baseColorTexture" in pbr,
        "base_color_factor": pbr.get("baseColorFactor"),
        "roughness": pbr.get("roughnessFactor"),
        "metallic": pbr.get("metallicFactor", 1.0),
        "has_roughness_texture": "metallicRoughnessTexture" in pbr,
        "has_normal_texture": "normalTexture" in mat,
        "normal_scale": mat.get("normalTexture", {}).get("scale", 1.0) if "normalTexture" in mat else None,
        "alpha_mode": mat.get("alphaMode", "OPAQUE"),
        "extensions": sorted(mat.get("extensions", {}).keys()),
    })

for img in gltf.get("images", []):
    bv = gltf["bufferViews"][img["bufferView"]] if "bufferView" in img else {}
    report["images"].append({
        "name": img.get("name"),
        "mime": img.get("mimeType"),
        "bytes": bv.get("byteLength", 0),
    })

for skin in gltf.get("skins", []):
    report["skins"].append({"name": skin.get("name"), "joints": len(skin.get("joints", []))})

for anim in gltf.get("animations", []):
    duration = 0.0
    key_count = 0
    for smp in anim.get("samplers", []):
        inp = acc[smp["input"]]
        if "max" in inp:
            duration = max(duration, float(inp["max"][0]))
        key_count += inp["count"]
    report["animations"].append({
        "name": anim.get("name"),
        "channels": len(anim.get("channels", [])),
        "samplers": len(anim.get("samplers", [])),
        "duration_s": round(duration, 4),
        "keyframes_total": key_count,
    })

mesh_by_name = {m["name"]: m for m in report["meshes"]}
mat_by_name = {m["name"]: m for m in report["materials"]}
image_names = {i["name"] for i in report["images"]}
anim_by_name = {a["name"]: a for a in report["animations"]}

report["totals"] = {
    "meshes": len(report["meshes"]), "verts": vert_total, "tris": tri_total,
    "materials": len(report["materials"]), "images": len(report["images"]),
    "joints": report["skins"][0]["joints"] if report["skins"] else 0,
}
report["checks"] = {
    "mesh_manifest": sorted(mesh_by_name) == sorted(EXPECTED_MESHES),
    "material_manifest": sorted(mat_by_name) == sorted(EXPECTED_MATERIALS),
    "images_manifest": image_names == EXPECTED_IMAGES,
    "no_photo_mask_or_legacy_images": not any(n in image_names for n in ("face_master", "hair_dark", "hair_curls", "skin_normal")),
    "has_armature_nodes": any(s.get("name") == "Mateo_Rig" for s in gltf.get("skins", [])),
    "joint_count_53": report["totals"]["joints"] == 53,
    "animations_expected": sorted(anim_by_name) == ["ArmsBehindHead", "Idle", "Wave"],
    "idle_8s_wave_3_4s_arms_4s": ("Idle" in anim_by_name and abs(anim_by_name["Idle"]["duration_s"] - 8.0) < 0.05
                                  and "Wave" in anim_by_name and abs(anim_by_name["Wave"]["duration_s"] - 3.4) < 0.05
                                  and "ArmsBehindHead" in anim_by_name and abs(anim_by_name["ArmsBehindHead"]["duration_s"] - 4.0) < 0.05),
    "embedded_images": len(report["images"]) == 10 and all(i["bytes"] > 1000 for i in report["images"]),
    "no_external_uris": not any("uri" in b for b in gltf.get("buffers", [])) and not any("uri" in i for i in gltf.get("images", [])),
    "low_poly_budget_under_120k_tris": tri_total < 120000,
    "max_4_influences": not any(k.startswith("JOINTS_1") for m in mesh_by_name.values() for p in m["primitives"] for k in p["attributes"]),
    "body_face_morph_targets": mesh_by_name.get("Mateo_Body", {}).get("morph_targets") == BODY_TARGETS,
    "body_identity_default_active": bool(mesh_by_name.get("Mateo_Body", {}).get("weights", [])[:1]) and abs(mesh_by_name["Mateo_Body"]["weights"][0] - 1.0) < 1e-4
                                     and all(abs(w) < 1e-4 for w in mesh_by_name["Mateo_Body"]["weights"][1:]),
    "brow_morph_targets": mesh_by_name.get("Mateo_Brows", {}).get("morph_targets") == BROW_TARGETS,
    "brow_weights_zero": all(abs(w) < 1e-4 for w in mesh_by_name.get("Mateo_Brows", {}).get("weights", [1.0])),
    "hair_two_opaque_primitives": mesh_by_name.get("Mateo_Hair", {}).get("primitive_count") == 2
                                  and all(mat_by_name.get(n, {}).get("alpha_mode", "OPAQUE") == "OPAQUE" for n in ("M_Hair", "M_Hair_Base")),
    "skin_roughness_texture_no_normal": mat_by_name.get("M_Body_Skin", {}).get("has_roughness_texture", False)
                                         and not mat_by_name.get("M_Body_Skin", {}).get("has_normal_texture", True),
    "cloth_normal_maps": mat_by_name.get("M_TankTop", {}).get("has_normal_texture", False)
                         and mat_by_name.get("M_Shorts", {}).get("has_normal_texture", False),
    "no_issues": not report["issues"],
}
report["passed"] = all(report["checks"].values()) and not report["issues"]

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(report, indent=2))
print("GLB_INSPECTION_OK" if report["passed"] else "GLB_INSPECTION_FAILED")
print(json.dumps({k: report[k] for k in ("totals", "animations", "checks", "issues", "passed")}, indent=1))
sys.exit(0 if report["passed"] else 1)

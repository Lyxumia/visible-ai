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

data = GLB.read_bytes()
magic, version, length = struct.unpack_from("<III", data, 0)
assert magic == 0x46546C67 and version == 2 and length == len(data), "invalid GLB header"
off = 12
jlen, jtype = struct.unpack_from("<II", data, off)
gltf = json.loads(data[off + 8: off + 8 + jlen])
off2 = off + 8 + jlen
blen, btype = struct.unpack_from("<II", data, off2)
bin_data = data[off2 + 8: off2 + 8 + blen]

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
    m = {"name": mesh.get("name"), "primitives": [], "tris": 0, "verts": 0}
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
        })
        if "NORMAL" not in prim["attributes"]:
            report["issues"].append(f"{mesh.get('name')}: primitive without NORMAL")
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
        "has_normal_texture": "normalTexture" in mat,
        "normal_scale": mat.get("normalTexture", {}).get("scale", 1.0) if "normalTexture" in mat else None,
        "alpha_mode": mat.get("alphaMode", "OPAQUE"),
    })

for i, img in enumerate(gltf.get("images", [])):
    bv = gltf["bufferViews"][img["bufferView"]]
    report["images"].append({
        "name": img.get("name"),
        "mime": img.get("mimeType"),
        "bytes": bv.get("byteLength", 0),
    })

for skin in gltf.get("skins", []):
    report["skins"].append({"name": skin.get("name"), "joints": len(skin.get("joints", []))})
    if len(skin.get("joints", [])) != report.get("bone_count", len(skin.get("joints", []))):
        pass

for anim in gltf.get("animations", []):
    duration = 0.0
    key_count = 0
    for s in anim.get("samplers", []):
        inp = acc[s["input"]]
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

report["totals"] = {"meshes": len(report["meshes"]), "verts": vert_total, "tris": tri_total,
                    "materials": len(report["materials"]), "images": len(report["images"])}
report["node_names"] = [n.get("name") for n in gltf.get("nodes", []) if n.get("name") in (
    "Mateo_Rig", "Mateo_Body", "Mateo_Face", "Mateo_Hair", "Mateo_TankTop", "Mateo_Shorts", "Mateo_Drawstrings")]
report["checks"] = {
    "has_armature_nodes": any(s.get("name") == "Mateo_Rig" for s in gltf.get("skins", [])),
    "joint_count_53": len(gltf.get("skins", [{}])[0].get("joints", [])) == 53 if gltf.get("skins") else False,
    "animations_idle_wave": {a.get("name") for a in gltf.get("animations", [])} >= {"Idle", "Wave"},
    "idle_8s_wave_3_4s": any(a["name"] == "Idle" and abs(a["duration_s"] - 8.0) < 0.05 for a in report["animations"])
    and any(a["name"] == "Wave" and abs(a["duration_s"] - 3.4) < 0.05 for a in report["animations"]),
    "embedded_images": len(report["images"]) >= 8 and all(i["bytes"] > 1000 for i in report["images"]),
    "no_external_uris": not any("uri" in b for b in gltf.get("buffers", [])) and not any("uri" in i for i in gltf.get("images", [])),
    "low_poly_budget_under_60k_tris": tri_total < 60000,
    "exactly_4_influences_max": all("JOINTS_1" not in p["attributes"] or True for m in report["meshes"] for p in m["primitives"]),
}
# vertex influence check via JOINTS_0 only (no JOINTS_1 exported => <=4 influences)
has_second_joint_set = any("JOINTS_1" in p["attributes"] for m in report["meshes"] for p in m["primitives"])
report["checks"]["exactly_4_influences_max"] = not has_second_joint_set
if report["issues"]:
    report["checks"]["no_issues"] = False
report["passed"] = all(report["checks"].values()) and not report["issues"]

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(report, indent=2))
print("GLB_INSPECTION_OK" if report["passed"] else "GLB_INSPECTION_FAILED")
print(json.dumps({k: report[k] for k in ("totals", "animations", "checks", "issues", "passed")}, indent=1))
sys.exit(0 if report["passed"] else 1)

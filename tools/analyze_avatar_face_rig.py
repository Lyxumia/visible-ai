#!/usr/bin/env python3
"""Inspect facial rig capabilities of all real avatar GLBs (bones, morph targets, skin weights).

Usage: .venv/bin/python tools/analyze_avatar_face_rig.py --out docs/cylinder_v83/face_rig_analysis.json
"""
from __future__ import annotations

import argparse
import json
import struct
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
AVATAR_DIR = ROOT / "assets" / "avatar3d"

FACE_KEYWORDS = ("Jaw", "Mouth", "Lip", "Cheek", "Squint", "Eye", "Brow", "Lid", "Tounge", "Tongue", "CAS_")
COMPONENT = {5120: ("b", 1), 5121: ("B", 1), 5122: ("h", 2), 5123: ("H", 2), 5125: ("I", 4), 5126: ("f", 4)}
NCOMP = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def read_glb(path: Path):
    raw = path.read_bytes()
    magic, ver, _ = struct.unpack_from("<III", raw, 0)
    if magic != 0x46546C67 or ver != 2:
        raise ValueError(path)
    off, doc, binary = 12, None, b""
    while off < len(raw):
        ln, kind = struct.unpack_from("<II", raw, off)
        off += 8
        chunk = raw[off:off + ln]
        off += ln
        if kind == 0x4E4F534A:
            doc = json.loads(chunk.decode("utf-8"))
        elif kind == 0x004E4942:
            binary = chunk
    return doc, binary


def accessor(doc, binary, idx):
    acc = doc["accessors"][idx]
    bv = doc["bufferViews"][acc["bufferView"]]
    fmt, size = COMPONENT[acc["componentType"]]
    n = NCOMP[acc["type"]]
    count = acc["count"]
    start = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    stride = bv.get("byteStride") or size * n
    out = np.zeros((count, n), dtype=np.float64)
    mv = memoryview(binary)
    for i in range(count):
        out[i] = struct.unpack_from("<" + fmt * n, mv, start + i * stride)
    return out


def analyze(path: Path) -> dict:
    doc, binary = read_glb(path)
    nodes = doc.get("nodes", [])
    names = [str(n.get("name") or "") for n in nodes]
    morph = set()
    mesh_info = []
    for mesh in doc.get("meshes", []):
        ex = (mesh.get("extras") or {}).get("targetNames")
        if ex:
            morph.update(str(x) for x in ex)
        for prim in mesh.get("primitives", []):
            pex = (prim.get("extras") or {}).get("targetNames")
            if pex:
                morph.update(str(x) for x in pex)
            targets = prim.get("targets") or []
            if targets and not ex and not pex:
                morph.update(f"target_{k}" for k in range(len(targets)))
        mesh_info.append({"name": mesh.get("name"), "primitives": len(mesh.get("primitives", [])),
                          "targets": len((mesh.get("primitives") or [{}])[0].get("targets") or []),
                          "targetNames": (mesh.get("extras") or {}).get("targetNames")})
    face_bones = [n for n in names if any(k in n for k in FACE_KEYWORDS)]
    # skin weight analysis: total weights per face bone across all skinned primitives
    skin_totals: dict[str, float] = {b: 0.0 for b in face_bones}
    dominant_counts: dict[str, int] = {b: 0 for b in face_bones}
    for mesh in doc.get("meshes", []):
        for prim in mesh.get("primitives", []):
            attrs = prim.get("attributes") or {}
            if "JOINTS_0" not in attrs or "WEIGHTS_0" not in attrs:
                continue
            joints = accessor(doc, binary, attrs["JOINTS_0"]).astype(int)
            weights = accessor(doc, binary, attrs["WEIGHTS_0"]).astype(float)
            # normalize weights to 0..1 if stored as unsigned normalized ints
            if weights.max() > 1.5:
                weights = weights / 65535.0
            skin = doc.get("skins", [])[0] if doc.get("skins") else {}
            jnodes = skin.get("joints", [])
            for vi in range(joints.shape[0]):
                best_w, best_name = -1.0, ""
                for k in range(joints.shape[1]):
                    w = weights[vi, k]
                    if w <= 0:
                        continue
                    ji = joints[vi, k]
                    if 0 <= ji < len(jnodes):
                        bn = names[jnodes[ji]] if jnodes[ji] < len(names) else ""
                        if bn in skin_totals:
                            skin_totals[bn] += float(w)
                        if w > best_w:
                            best_w, best_name = float(w), bn
                if best_name in dominant_counts:
                    dominant_counts[best_name] += 1
    face_weighted = {b: {"total_weight": round(v, 1), "dominant_vertices": dominant_counts[b]}
                     for b, v in skin_totals.items() if v > 0.01}
    return {
        "file": path.name,
        "morph_targets": sorted(morph),
        "has_lip_morph_targets": any(any(k in m.lower() for k in ("lip", "mouth", "jaw", "viseme", "vrc")) for m in morph),
        "face_bones": sorted(face_bones),
        "face_bones_weighted": face_weighted,
        "face_bones_without_weight": sorted(b for b in face_bones if skin_totals.get(b, 0) <= 0.01),
        "meshes": mesh_info,
        "images": len(doc.get("images", [])),
        "joints": len((doc.get("skins") or [{}])[0].get("joints", [])),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="docs/cylinder_v83/face_rig_analysis.json")
    args = ap.parse_args()
    out = {"version": "v83", "method": "GLB JSON/binary inspection of all 8 avatars (alltag; basis/nude/sport share rig/geometry), morph targets + skin weights.", "avatars": []}
    for f in sorted(AVATAR_DIR.glob("*_alltag.glb")):
        out["avatars"].append(analyze(f))
    # also verify outfits share face bone list / morph targets
    outfit_check = {}
    for av in sorted({a["file"].replace("_alltag.glb", "") for a in out["avatars"]}):
        rows = {}
        for outfit in ("alltag", "sport", "basis", "nude"):
            p = AVATAR_DIR / f"{av}_{outfit}.glb"
            if p.is_file():
                d, _ = read_glb(p)
                names = [str(n.get("name") or "") for n in d.get("nodes", [])]
                rows[outfit] = {
                    "bytes": p.stat().st_size,
                    "face_bones": len([n for n in names if any(k in n for k in FACE_KEYWORDS)]),
                    "morph_targets": sorted({str(x) for m in d.get("meshes", []) for x in ((m.get("extras") or {}).get("targetNames") or [])}),
                }
        outfit_check[av] = rows
    out["outfit_consistency"] = outfit_check
    p = ROOT / args.out
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for a in out["avatars"]:
        print(a["file"], "morph=", a["morph_targets"], "facebones=", len(a["face_bones"]),
              "weighted=", sorted(a["face_bones_weighted"].keys()))
    print("wrote", p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

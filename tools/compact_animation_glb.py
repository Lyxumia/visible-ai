#!/usr/bin/env python3
"""Compact animation-only GLB packs for the web client.

The legacy animation exports carry large unused mesh/image payloads
(animations.glb) and thousands of redundant accessor min/max fields.  This
script keeps the full node hierarchy and every animation track byte-identical
while dropping mesh/image/material/skin data and unused buffer views, and
removes optional min/max metadata from animation accessors.  Output is still a
standard glTF 2.0 binary parseable by THREE.GLTFLoader.

Usage:
  python3 tools/compact_animation_glb.py web/static/avatar3d/animations*.glb \
      assets/avatar3d/animations_private.glb --in-place
"""
from __future__ import annotations

import argparse
import json
import struct
from pathlib import Path

COMPONENT_SIZE = {5120: 1, 5121: 1, 5122: 2, 5123: 2, 5125: 4, 5126: 4}
TYPE_COUNT = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT2": 4, "MAT3": 9, "MAT4": 16}


def read_glb(path: Path):
    raw = path.read_bytes()
    magic, version, _length = struct.unpack_from("<III", raw, 0)
    if magic != 0x46546C67 or version != 2:
        raise ValueError(f"not a GLB v2 file: {path}")
    off, doc, binary = 12, None, b""
    while off < len(raw):
        ln, kind = struct.unpack_from("<II", raw, off)
        off += 8
        chunk = raw[off:off + ln]
        off += ln
        if kind == 0x4E4F534A and doc is None:
            doc = json.loads(chunk.decode("utf-8"))
        elif kind == 0x004E4942 and not binary:
            binary = chunk
    if doc is None:
        raise ValueError(f"missing JSON chunk: {path}")
    return doc, binary


def write_glb(path: Path, doc: dict, binary: bytes) -> None:
    js = json.dumps(doc, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    js += b" " * ((4 - len(js) % 4) % 4)
    binary = binary + b"\0" * ((4 - len(binary) % 4) % 4)
    total = 12 + 8 + len(js) + 8 + len(binary)
    path.write_bytes(
        struct.pack("<III", 0x46546C67, 2, total)
        + struct.pack("<II", len(js), 0x4E4F534A) + js
        + struct.pack("<II", len(binary), 0x004E4942) + binary
    )


def compact(path: Path) -> tuple[int, int, int]:
    doc, binary = read_glb(path)
    old_accessors = doc.get("accessors", [])
    old_views = doc.get("bufferViews", [])

    used_accessors = set()
    for anim in doc.get("animations", []):
        for sampler in anim.get("samplers", []):
            used_accessors.add(sampler["input"])
            used_accessors.add(sampler["output"])

    acc_map = {}
    view_map = {}
    new_accessors = []
    new_views = []
    new_bin = bytearray()
    for old_idx in sorted(used_accessors):
        acc = old_accessors[old_idx]
        bv_idx = acc.get("bufferView")
        if bv_idx is None:
            raise ValueError(f"animation accessor without bufferView in {path}")
        if bv_idx not in view_map:
            old_view = old_views[bv_idx]
            start = old_view.get("byteOffset", 0)
            length = old_view["byteLength"]
            while len(new_bin) % 4:
                new_bin.append(0)
            new_offset = len(new_bin)
            new_bin.extend(binary[start:start + length])
            view = {"buffer": 0, "byteLength": length}
            if new_offset:
                view["byteOffset"] = new_offset
            new_views.append(view)
            view_map[bv_idx] = len(new_views) - 1
        new_acc = {
            "bufferView": view_map[bv_idx],
            "componentType": acc["componentType"],
            "count": acc["count"],
            "type": acc["type"],
        }
        if acc.get("byteOffset", 0):
            new_acc["byteOffset"] = acc["byteOffset"]
        if acc.get("normalized"):
            new_acc["normalized"] = True
        # Animation accessors never need min/max (only POSITION requires them).
        acc_map[old_idx] = len(new_accessors)
        new_accessors.append(new_acc)

    new_anims = []
    for anim in doc.get("animations", []):
        samplers = []
        for sampler in anim.get("samplers", []):
            s = {
                "input": acc_map[sampler["input"]],
                "output": acc_map[sampler["output"]],
                "interpolation": sampler.get("interpolation", "LINEAR"),
            }
            samplers.append(s)
        new_anims.append({
            "name": anim.get("name", ""),
            "channels": anim.get("channels", []),
            "samplers": samplers,
        })

    new_nodes = []
    for node in doc.get("nodes", []):
        n = {k: v for k, v in node.items() if k not in ("mesh", "skin", "camera", "extensions", "extras")}
        new_nodes.append(n)

    out = {
        "asset": doc.get("asset", {"version": "2.0"}),
        "scene": doc.get("scene", 0),
        "scenes": doc.get("scenes", [{"nodes": [0]}]),
        "nodes": new_nodes,
        "animations": new_anims,
        "accessors": new_accessors,
        "bufferViews": new_views,
        "buffers": [{"byteLength": len(new_bin)}],
    }
    # Keep only names consumed by the client; no mesh/image/material/skin.
    before = path.stat().st_size
    if not new_bin:
        raise ValueError(f"no animation data in {path}")
    write_glb(path, out, bytes(new_bin))
    after = path.stat().st_size
    return before, after, len(new_anims)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("files", nargs="+", type=Path)
    ap.add_argument("--in-place", action="store_true")
    args = ap.parse_args()
    if not args.in_place:
        ap.error("pass --in-place to rewrite the animation GLBs")
    for path in args.files:
        before, after, count = compact(path)
        print(f"{path}: {before} -> {after} bytes ({after / before * 100:.1f}%), {count} clips")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

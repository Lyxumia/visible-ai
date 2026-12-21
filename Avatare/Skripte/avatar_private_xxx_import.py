"""Audit and import compatible Sims 4 private clips from the local ``Avatare/XXX`` folder.

Source packages remain untouched and are never copied into the repository.  The
audit scans every ``*.package`` below the local folder (including subfolders),
extracts humanoid S3CLIP tracks, skips static/duplicate/incompatible items and
reports the counts.  ``--apply`` appends the clips documented in
``Avatare/Animations/private_clips.json`` to ``assets/avatar3d/animations_private.glb``
(sparse GLB tracks, canonical Jannik rig, names ``private_XX``).

Run:
    .venv/bin/python Avatare/Skripte/avatar_private_xxx_import.py --audit
    .venv/bin/python Avatare/Skripte/avatar_private_xxx_import.py --apply
"""
from __future__ import annotations

import argparse
import gzip
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from avatar_animation_library import _clip_hash, _conversion_table, _convert_clip_tracks, _glb_load, _glb_save  # noqa: E402
from avatar_private_clips import ROTATION, TRANSLATION, parse, resources  # noqa: E402

DEFAULT_SOURCE = Path.home() / "Documents/Electronic Arts/Die Sims 4/Avatare/XXX"
FULL_MANIFEST = ROOT / "Avatare/Animations/private_clips.json"
PRIVATE_GLB = ROOT / "assets/avatar3d/animations_private.glb"
REFERENCE = ROOT / "Avatare/Animations/ballet01.json.gz"


def _names() -> tuple[str, ...]:
    reference = json.load(gzip.open(REFERENCE, "rt", encoding="utf-8"))
    return tuple(reference["rest_local"]["jannik_schumann"].keys())


def audit(source: Path) -> dict:
    names = _names()
    seen: dict[str, str] = {}
    summary: dict[str, dict] = {}
    for path in sorted(source.rglob("*.package")):
        rel = path.relative_to(source).as_posix()
        record = {"packages": 1, "clip_resources": 0, "parsed": 0, "rejected": 0,
                  "static": 0, "moving": 0, "unique_moving": 0, "errors": []}
        try:
            res = resources(path)
        except Exception as exc:
            record["errors"].append(str(exc)[:120])
            summary[rel] = record
            continue
        record["clip_resources"] = len(res)
        for key, raw in sorted(res.items(), key=lambda kv: kv[0][2]):
            try:
                clip = parse(f"{key[2]:08x}_{key[1]:08x}", raw, names)
            except Exception:
                record["rejected"] += 1
                continue
            record["parsed"] += 1
            if clip.ticks <= 2:
                record["static"] += 1
                continue
            record["moving"] += 1
            digest = _clip_hash(clip)
            if digest in seen:
                continue
            seen[digest] = f"{rel}:{key[2]:08x}"
            record["unique_moving"] += 1
        summary[rel] = record
    return summary


def apply(source: Path) -> dict:
    manifest = json.loads(FULL_MANIFEST.read_text(encoding="utf-8"))
    doc, binc = _glb_load(PRIVATE_GLB)
    names = _names()
    nodes = doc["nodes"]
    bone_index = {n.get("name"): i for i, n in enumerate(nodes) if n.get("name", "").startswith("b__")}
    bone_names = tuple(n.get("name") for n in nodes if n.get("name", "").startswith("b__"))
    reference = json.load(gzip.open(REFERENCE, "rt", encoding="utf-8"))
    conversion, _ = _conversion_table(reference, nodes)
    existing = {a.get("name") for a in doc.get("animations", [])}
    accessors, views = doc["accessors"], doc["bufferViews"]
    binary = bytearray(binc)

    def add_accessor(values, gltf_type, comps, with_bounds=False):
        while len(binary) % 4:
            binary.append(0)
        start = len(binary)
        raw = struct.pack("<%df" % len(values), *values)
        binary.extend(raw)
        views.append({"buffer": 0, "byteOffset": start, "byteLength": len(raw)})
        acc = {"bufferView": len(views) - 1, "componentType": 5126,
               "count": len(values) // comps, "type": gltf_type}
        if with_bounds:
            acc["min"], acc["max"] = [min(values)], [max(values)]
        accessors.append(acc)
        return len(accessors) - 1

    added = 0
    by_pkg: dict[str, dict] = {}
    for item in manifest.get("clips", []):
        pid = item.get("id")
        if not pid or pid in existing:
            continue
        pkg_rel = item["source_package"]
        pkg = source / pkg_rel
        if not pkg.is_file():
            raise FileNotFoundError(pkg)
        cache = by_pkg.setdefault(pkg_rel, resources(pkg))
        low, high = int(item["source_low"], 16), int(item["source_high"], 16)
        raw = next((r for (g, h, l), r in cache.items() if l == low and h == high), None)
        if raw is None:
            raise KeyError((pid, pkg_rel, item["source_low"], item["source_high"]))
        clip = parse(f"{item['source_low']}_{item['source_high']}", raw, names)
        anim = {"name": pid, "channels": [], "samplers": []}
        for bname, entry in _convert_clip_tracks(clip, conversion, bone_names).items():
            node_i = bone_index.get(bname)
            if node_i is None:
                continue
            for path, width in (("translation", 3), ("rotation", 4)):
                if path not in entry:
                    continue
                times, rows = entry[path]
                in_acc = add_accessor(list(times), "SCALAR", 1, True)
                out_acc = add_accessor([v for row in rows for v in row],
                                       "VEC3" if width == 3 else "VEC4", width)
                anim["samplers"].append({"input": in_acc, "output": out_acc, "interpolation": "LINEAR"})
                anim["channels"].append({"sampler": len(anim["samplers"]) - 1,
                                         "target": {"node": node_i, "path": path}})
        doc["animations"].append(anim)
        existing.add(pid)
        added += 1
    if added:
        _glb_save(PRIVATE_GLB, doc, bytes(binary))
    return {"added": added, "total": len(doc["animations"])}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    ap.add_argument("--audit", action="store_true")
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    if args.audit:
        summary = audit(args.source)
        totals = {k: sum(v[k] for v in summary.values())
                  for k in ("packages", "clip_resources", "parsed", "rejected", "static", "moving", "unique_moving")}
        print(json.dumps({"source_packages": len(summary), "totals": totals,
                          "packages": summary}, ensure_ascii=False, indent=1))
    if args.apply:
        print(json.dumps(apply(args.source), ensure_ascii=False))


if __name__ == "__main__":
    main()

"""Build web/static/avatar3d/animations_library.glb from audited local Sims 4 clips.

The script scans every package below the local Electronic Arts Animations folder,
keeps the real humanoid clips that are not already covered by the original runtime
assets or the new library mapping, removes static and duplicate clips, and bakes a
separate GLB with full-bone tracks (default rest tracks for absent bones). Existing
runtime GLBs and Blender masters are read-only inputs.

Run from the repository root:
    .venv/bin/python Avatare/Skripte/avatar_animation_library.py
"""
from __future__ import annotations

import gzip
import hashlib
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))

from avatar_private_clips import parse, resources as clip_resources  # noqa: E402

SOURCE = Path.home() / "Documents/Electronic Arts/Die Sims 4/Avatare/Animations"
SPEC = ROOT / "Avatare/Animations/library_clips.json"
EXTRA = ROOT / "web/static/avatar3d/animations_extra.glb"
OUT = ROOT / "web/static/avatar3d/animations_library.glb"
MANIFEST = ROOT / "web/static/avatar3d/library_manifest.json"
REF = ROOT / "Avatare/Animations/ballet01.json.gz"

# Packages whose compatible clips are already covered by animations.glb,
# animations_extra.glb, animations_scenes.glb or animations_private.glb.
EXISTING_PACKAGES = {
    "WW_Desireee_Animations.package",
    "[KOYA SIMS] DANCE ANIMATION #1.package",
    "[KS] DANCE PACK 3 (SHORT ANIMATION).package",
    "[RASCGAL] SITTING Animation Pack (UPDATED!).package",
    "[STORMI] Idle Animations.package",
    "[STORMI] Sitting Animations.package",
    "[TINISIMS] Random Male Animations.package",
    "Simsation_Ballet01.package",
    "[RASCGAL] WORKOUT Animation Pack.package",
}
# Three DS Get Ready clips were already baked into animations_scenes.glb; the
# remaining three (two I NEED TO SHAVE + SHOWER) are part of the new library.
EXISTING_KEYS = {
    ("DS_GETREADYANIMATIONPACK.package.crdownload", 0x92D18140),
    ("DS_GETREADYANIMATIONPACK.package.crdownload", 0x92D18142),
    ("DS_GETREADYANIMATIONPACK.package.crdownload", 0x92D18143),
}


def _glb_load(path: Path) -> tuple[dict, bytes]:
    data = path.read_bytes()
    offset = 12
    doc = binary = None
    while offset < len(data):
        length, kind = struct.unpack_from("<II", data, offset)
        offset += 8
        chunk = data[offset:offset + length]
        offset += length
        if kind == 0x4E4F534A:
            doc = json.loads(chunk.decode("utf-8"))
        elif kind == 0x004E4942:
            binary = chunk
    if doc is None or binary is None:
        raise ValueError(f"Ungültiges GLB: {path}")
    return doc, binary


def _glb_save(path: Path, doc: dict, binary: bytes) -> None:
    while len(binary) % 4:
        binary += b"\0"
    doc["buffers"] = [{"byteLength": len(binary)}]
    encoded = json.dumps(doc, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    while len(encoded) % 4:
        encoded += b" "
    total = 12 + 8 + len(encoded) + 8 + len(binary)
    path.write_bytes(
        struct.pack("<III", 0x46546C67, 2, total)
        + struct.pack("<II", len(encoded), 0x4E4F534A) + encoded
        + struct.pack("<II", len(binary), 0x004E4942) + binary
    )


def _package_index() -> dict[str, Path]:
    found: dict[str, Path] = {}
    if not SOURCE.is_dir():
        return found
    for path in sorted(SOURCE.rglob("*")):
        if path.is_file() and (path.name.endswith(".package") or path.name.endswith(".package.crdownload")):
            found.setdefault(path.name, path)
    return found


def _clip_hash(clip) -> str:
    """Stable full-channel hash over quantized joint tracks and timing."""
    digest = hashlib.sha256()
    digest.update(f"{clip.tick:.6f}:{clip.ticks}".encode("ascii"))
    for name in sorted(clip.channels):
        digest.update(b"|" + name.encode("ascii"))
        for form in sorted(clip.channels[name]):
            track = clip.channels[name][form]
            digest.update(f":{form}:{','.join(str(f) for f in track.frames)}".encode("ascii"))
            for values in track.values:
                digest.update(b";" + b",".join(f"{v:.5f}".encode("ascii") for v in values))
    return digest.hexdigest()


def _scan_reference_and_sources(names: tuple[str, ...], wanted: dict[tuple[str, int], dict]):
    packages = _package_index()
    diagnostics = {
        "source_root": "local Electronic Arts Animations folder",
        "packages_scanned": 0,
        "package_errors": [],
        "clip_resources": 0,
        "parsed_clips": 0,
        "existing_clips_skipped": 0,
        "static_clips_skipped": [],
        "duplicate_clips_skipped": [],
        "rejected_clips": [],
        "unmapped_compatible_clips": [],
    }
    candidate_by_key: dict[tuple[str, int], object] = {}
    hash_seen: dict[str, tuple[str, str]] = {}
    parsed_records = []
    for pkg_name, path in packages.items():
        try:
            resources = clip_resources(path)
        except Exception as exc:
            diagnostics["package_errors"].append({"package": pkg_name, "reason": str(exc)[:160]})
            continue
        diagnostics["packages_scanned"] += 1
        for key, raw in sorted(resources.items(), key=lambda item: item[0][2]):
            diagnostics["clip_resources"] += 1
            low = key[2]
            low_hex = f"0x{low:x}"
            marker = (pkg_name, low)
            try:
                clip = parse(f"{low_hex}_{key[1]:08x}", raw, names)
            except Exception as exc:
                # Static or structurally incompatible item: keep diagnostics for audit.
                diagnostics["rejected_clips"].append(
                    {"package": pkg_name, "low": low_hex, "reason": str(exc)[:120]})
                continue
            diagnostics["parsed_clips"] += 1
            if clip.ticks <= 2:
                diagnostics["static_clips_skipped"].append(
                    {"package": pkg_name, "low": low_hex, "ticks": clip.ticks})
                continue
            digest = _clip_hash(clip)
            if digest in hash_seen:
                diagnostics["duplicate_clips_skipped"].append(
                    {"package": pkg_name, "low": low_hex,
                     "duplicate_of": {"package": hash_seen[digest][0], "low": hash_seen[digest][1]}})
                continue
            hash_seen[digest] = (pkg_name, low_hex)
            parsed_records.append((marker, pkg_name, low_hex, clip, digest))
            if marker in wanted:
                candidate_by_key[marker] = clip
            elif pkg_name in EXISTING_PACKAGES or marker in EXISTING_KEYS:
                diagnostics["existing_clips_skipped"] += 1
            else:
                diagnostics["unmapped_compatible_clips"].append(
                    {"package": pkg_name, "low": low_hex, "ticks": clip.ticks})
    return candidate_by_key, diagnostics


def build() -> None:
    spec = json.loads(SPEC.read_text(encoding="utf-8"))
    wanted = {(item["pkg"], int(item["low"], 16)): item for item in spec}
    if len(wanted) != len(spec):
        raise ValueError("Doppelte Quelleinträge in library_clips.json")
    if len({item["clip"] for item in spec}) != len(spec):
        raise ValueError("Doppelte Clip-Namen in library_clips.json")

    reference = json.load(gzip.open(REF, "rt", encoding="utf-8"))
    names = tuple(reference["rest_local"]["jannik_schumann"].keys())
    clips, diagnostics = _scan_reference_and_sources(names, wanted)
    missing = [f"{pkg}/{low:#x}" for (pkg, low) in wanted if (pkg, low) not in clips]
    if missing:
        raise RuntimeError(f"Erwartete Clips fehlen in den Quellen: {missing[:8]}")
    if diagnostics["unmapped_compatible_clips"]:
        extra = diagnostics["unmapped_compatible_clips"]
        raise RuntimeError(f"Neue kompatible Clips ohne Katalogeintrag: {extra[:5]}")

    extra_doc, _ = _glb_load(EXTRA)
    nodes = extra_doc["nodes"]
    bone_nodes = [(i, n["name"]) for i, n in enumerate(nodes) if n.get("name", "").startswith("b__")]
    doc = {
        "asset": {"version": "2.0", "generator": "avatar_animation_library.py"},
        "scene": 0,
        "scenes": extra_doc.get("scenes", [{"nodes": [len(nodes) - 1]}]),
        "nodes": nodes,
        "animations": [],
        "accessors": [],
        "bufferViews": [],
        "buffers": [],
    }
    binary = bytearray()
    accessors, views = doc["accessors"], doc["bufferViews"]

    def add_accessor(values: list[float], gltf_type: str, comps: int,
                     with_bounds: bool = False) -> int:
        while len(binary) % 4:
            binary.append(0)
        start = len(binary)
        raw = struct.pack("<%df" % len(values), *values)
        binary.extend(raw)
        views.append({"buffer": 0, "byteOffset": start, "byteLength": len(raw)})
        accessor = {
            "bufferView": len(views) - 1,
            "componentType": 5126,
            "count": len(values) // comps,
            "type": gltf_type,
        }
        if with_bounds:
            accessor["min"] = [min(values)]
            accessor["max"] = [max(values)]
        accessors.append(accessor)
        return len(accessors) - 1

    rest = {
        name: {
            "translation": nodes[i].get("translation", [0, 0, 0]),
            "rotation": nodes[i].get("rotation", [0, 0, 0, 1]),
            "scale": nodes[i].get("scale", [1, 1, 1]),
        }
        for i, name in bone_nodes
    }
    manifest_clips = []
    allowed_categories = {"grundhaltungen", "gesten", "sitzen", "gespraech", "beziehung", "telefon", "emotionen", "unterwegs", "alltag", "fitness", "tanz", "ballett", "privat", "bad"}
    for item in spec:
        marker = (item["pkg"], int(item["low"], 16))
        clip = clips[marker]
        duration = round(clip.tick * clip.ticks, 3)
        if abs(duration - float(item["dur"])) > 0.02:
            raise ValueError(f"Dauer weicht ab für {item['clip']}: {duration} vs {item['dur']}")
        if item["category"] not in allowed_categories:
            raise ValueError(f"Unbekannte Kategorie: {item['category']}")
        anim = {"name": item["clip"], "channels": [], "samplers": []}
        for node_i, name in bone_nodes:
            channel = clip.channels.get(name, {})
            for path, form, width, default in (
                ("translation", "lf", 3, rest[name]["translation"]),
                ("rotation", "rf", 4, rest[name]["rotation"]),
                ("scale", None, 3, rest[name]["scale"]),
            ):
                frames = channel.get(form) if form else None
                vals = channel.get(form.replace("lf", "lv").replace("rf", "rv")) if form else None
                if frames and vals:
                    times = [f * clip.tick for f in frames]
                    rows = [tuple(vals[i * width:(i + 1) * width]) for i in range(len(frames))]
                    if times[0] > 1e-7:
                        times.insert(0, 0.0)
                        rows.insert(0, rows[0])
                    if times[-1] < duration - 1e-6:
                        times.append(duration)
                        rows.append(rows[-1])
                    flat_rows = [v for row in rows for v in row]
                else:
                    times = [0.0, duration]
                    flat_rows = list(default) * 2
                in_acc = add_accessor(times, "SCALAR", 1, True)
                out_acc = add_accessor(flat_rows, "VEC3" if width == 3 else "VEC4", width)
                anim["samplers"].append({
                    "input": in_acc, "output": out_acc,
                    "interpolation": "LINEAR" if (form and frames and vals) else "STEP",
                })
                anim["channels"].append({
                    "sampler": len(anim["samplers"]) - 1,
                    "target": {"node": node_i, "path": path},
                })
        doc["animations"].append(anim)
        manifest_clips.append({
            "name": item["clip"], "activity_id": item["id"], "activity_name": item.get("name", ""),
            "label": item["label"],
            "category": item["category"], "duration": duration,
            "ticks": clip.ticks, "bones_with_tracks": len(clip.channels),
            "source_package": item["pkg"], "source_key": item["low"], "pose": item.get("pose", ""),
        })
    _glb_save(OUT, doc, bytes(binary))
    diagnostics.update({
        "library_clip_count": len(manifest_clips),
        "static_skipped_count": len(diagnostics["static_clips_skipped"]),
        "duplicate_skipped_count": len(diagnostics["duplicate_clips_skipped"]),
        "rejected_count": len(diagnostics["rejected_clips"]),
        "all_planned_clips_found": True,
    })
    manifest = {
        "version": 1,
        "generated": "local",
        "file": OUT.name,
        "bytes": OUT.stat().st_size,
        "sha256": hashlib.sha256(OUT.read_bytes()).hexdigest(),
        "clip_count": len(manifest_clips),
        "channels_per_clip": len(doc["animations"][0]["channels"]),
        "source_policies": {
            "scan_recursive": True,
            "dedupe_normalized_full_channel_hash": True,
            "skip_static_ticks_le_2": True,
            "existing_runtime_glbs_untouched": True,
            "no_private_or_production_data": True,
        },
        "clips": manifest_clips,
        "diagnostics": diagnostics,
    }
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("ANIMATION_LIBRARY_OK", len(manifest_clips), "clips", OUT.stat().st_size, "bytes",
          "channels/each", manifest["channels_per_clip"])
    print("ANIMATION_LIBRARY_DIAG", {k: v for k, v in diagnostics.items()
                                     if k not in ("static_clips_skipped", "rejected_clips",
                                                  "duplicate_clips_skipped", "package_errors")})


if __name__ == "__main__":
    build()

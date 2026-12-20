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
import math
import shutil
import struct
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))

from avatar_private_clips import parse, resources as clip_resources, ROTATION, TRANSLATION  # noqa: E402

SOURCE = Path.home() / "Documents/Electronic Arts/Die Sims 4/Avatare/Animations"
SOURCE2 = Path.home() / "Documents/Electronic Arts/Die Sims 4/Avatare/Animations2"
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


def _simplify_track(times: list[float], rows: list[tuple], width: int, rotation: bool,
                    tol_rotation: float = 0.006, tol_translation: float = 0.0015):
    """Reduce redundant keys while keeping the interpolated pose within tolerance.

    Rotations are compared as normalized quaternion lerps (radian error);
    translations in metres. Endpoints are always kept so clip duration and loop
    boundaries remain exact.
    """
    count = len(times)
    if count <= 2:
        return times, rows

    def error(a: int, b: int, j: int) -> float:
        span = times[b] - times[a]
        alpha = (times[j] - times[a]) / span if span > 1e-9 else 0.0
        ra, rb, rj = rows[a], rows[b], rows[j]
        if rotation:
            vals = [ra[k] * (1.0 - alpha) + rb[k] * alpha for k in range(4)]
            norm = math.sqrt(sum(v * v for v in vals))
            if norm < 1e-9:
                return 0.0
            dot = abs(sum((vals[k] / norm) * rj[k] for k in range(4)))
            return 2.0 * math.acos(min(1.0, dot))
        return math.sqrt(sum(
            (ra[k] * (1.0 - alpha) + rb[k] * alpha - rj[k]) ** 2 for k in range(width)
        ))

    tolerance = tol_rotation if rotation else tol_translation
    keep = [False] * count
    keep[0] = keep[-1] = True
    stack = [(0, count - 1)]
    while stack:
        a, b = stack.pop()
        if b <= a + 1:
            continue
        worst_error, worst_index = -1.0, -1
        for j in range(a + 1, b):
            value = error(a, b, j)
            if value > worst_error:
                worst_error, worst_index = value, j
        if worst_error > tolerance:
            keep[worst_index] = True
            stack.append((a, worst_index))
            stack.append((worst_index, b))
    return (
        [times[i] for i in range(count) if keep[i]],
        [rows[i] for i in range(count) if keep[i]],
    )


def _sample_raw_track(frames, values, query, rotation: bool):
    """Sample raw S3CLIP track values at tick positions (linear or quaternion slerp)."""
    frame_array = np.asarray(frames, dtype=float)
    value_array = np.asarray(values, dtype=float)
    query_array = np.asarray(query, dtype=float)
    if len(frame_array) == 1 or np.all(frame_array == frame_array[0]):
        return np.repeat(value_array[:1], len(query_array), axis=0)
    idx = np.searchsorted(frame_array, query_array, side="right") - 1
    idx = np.clip(idx, 0, len(frame_array) - 2)
    f0 = frame_array[idx]
    f1 = frame_array[idx + 1]
    alpha = np.clip((query_array - f0) / np.maximum(f1 - f0, 1e-9), 0.0, 1.0)
    alpha = np.where(query_array <= frame_array[0], 0.0, alpha)
    alpha = np.where(query_array >= frame_array[-1], 1.0, alpha)
    a = value_array[idx]
    b = value_array[idx + 1]
    if not rotation:
        return a * (1.0 - alpha)[:, None] + b * alpha[:, None]
    dot = np.sum(a * b, axis=1)
    b = b * np.where(dot < 0.0, -1.0, 1.0)[:, None]
    dot = np.clip(np.abs(dot), -1.0, 1.0)
    theta = np.arccos(dot)
    sin_theta = np.sin(theta)
    safe = sin_theta > 1e-6
    divisor = np.where(safe, sin_theta, 1.0)
    w0 = np.where(safe, np.sin((1.0 - alpha) * theta) / divisor, 1.0 - alpha)
    w1 = np.where(safe, np.sin(alpha * theta) / divisor, alpha)
    out = w0[:, None] * a + w1[:, None] * b
    out /= np.linalg.norm(out, axis=1, keepdims=True)
    return out


def _conversion_table(reference: dict, nodes: list[dict]) -> tuple[dict, dict]:
    """Conjugation data from Sims source rest to the canonical web rig (Jannik)."""
    avatar = "jannik_schumann"
    rest_local = reference["rest_local"][avatar]
    offset = reference["rest_offset"][avatar]
    parents: dict[str, str] = {}
    node_rest: dict[str, dict] = {}
    for node in nodes:
        name = node.get("name", "")
        if not name:
            continue
        node_rest[name] = {
            "translation": np.array(node.get("translation", [0.0, 0.0, 0.0]), dtype=float),
            "rotation": np.array(node.get("rotation", [0.0, 0.0, 0.0, 1.0]), dtype=float),
        }
        for child in node.get("children", []):
            child_name = nodes[child].get("name", "")
            if child_name:
                parents[child_name] = name

    def matrix(flat):
        return np.array(flat, dtype=float).reshape(4, 4)

    conversion = {}
    for bone in rest_local:
        if bone == "b__ROOT__":
            continue
        parent = parents.get(bone)
        left = np.linalg.inv(matrix(offset[parent])) if parent in offset else np.eye(4)
        right = matrix(offset[bone])
        source = matrix(rest_local[bone])
        conversion[bone] = {
            "left": left,
            "right": right,
            "rest_pos": source[:3, 3].copy(),
            "rest_rot": Rotation.from_matrix(source[:3, :3]).as_quat(),
            "target_pos": node_rest.get(bone, {}).get("translation", np.zeros(3)),
            "target_rot": node_rest.get(bone, {}).get("rotation", np.array([0.0, 0.0, 0.0, 1.0])),
        }
    return conversion, parents


def _convert_clip_tracks(clip, conversion: dict, bone_names: tuple[str, ...]):
    """Convert raw S3CLIP local tracks to canonical web local tracks for one clip."""
    tracks = {}
    for bone in bone_names:
        if bone == "b__ROOT__":
            continue
        channel = clip.channels.get(bone, {})
        translation = channel.get(TRANSLATION)
        rotation = channel.get(ROTATION)
        if not translation and not rotation:
            continue
        info = conversion.get(bone)
        if info is None:
            continue
        frames = {0, clip.ticks}
        if translation:
            frames.update(translation.frames)
        if rotation:
            frames.update(rotation.frames)
        query = np.array(sorted(frames), dtype=float)
        if translation:
            loc = _sample_raw_track(translation.frames, translation.values, query, False)
        else:
            loc = np.repeat(info["rest_pos"][None, :], len(query), axis=0)
        if rotation:
            rot = _sample_raw_track(rotation.frames, rotation.values, query, True)
        else:
            rot = np.repeat(info["rest_rot"][None, :], len(query), axis=0)
        matrices = np.repeat(np.eye(4)[None, :, :], len(query), axis=0)
        matrices[:, :3, :3] = Rotation.from_quat(rot).as_matrix()
        matrices[:, :3, 3] = loc
        converted = np.matmul(np.matmul(info["left"][None, :, :], matrices), info["right"][None, :, :])
        target_t = converted[:, :3, 3]
        target_r = Rotation.from_matrix(converted[:, :3, :3]).as_quat()
        for index in range(1, len(target_r)):
            if np.dot(target_r[index], target_r[index - 1]) < 0.0:
                target_r[index] *= -1.0
        seconds = query * clip.tick
        entry = {}
        if np.max(np.abs(target_t - info["target_pos"])) > 1e-4:
            times, rows = _simplify_track(seconds.tolist(), [tuple(row) for row in target_t], 3, False)
            entry["translation"] = (times, rows)
        if np.min(np.abs(np.sum(target_r * info["target_rot"][None, :], axis=1))) < 1.0 - 1e-7:
            times, rows = _simplify_track(seconds.tolist(), [tuple(row) for row in target_r], 4, True)
            entry["rotation"] = (times, rows)
        if entry:
            tracks[bone] = entry
    return tracks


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
    all_hashes: dict[str, tuple[str, str]] = {}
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
            digest = _clip_hash(clip)
            all_hashes.setdefault(digest, (pkg_name, low_hex))
            if clip.ticks <= 2:
                diagnostics["static_clips_skipped"].append(
                    {"package": pkg_name, "low": low_hex, "ticks": clip.ticks})
                continue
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
    return candidate_by_key, diagnostics, all_hashes


def _extract_animations2_archives(root: Path, target: Path) -> list[dict]:
    """Extract zip/rar archives below Animations2 into a temporary directory.

    The deterministic folder names match the audited Animations2 inventory and
    are only used as source identifiers (``ARCHIVE:<relative package>``); no
    archive content is copied into the repository.
    """
    if not root.is_dir():
        return []
    archives = sorted(
        p for p in root.rglob("*")
        if p.is_file() and p.suffix.lower() in (".zip", ".rar")
    )
    report = []
    for index, archive in enumerate(archives):
        safe = f"{index:03d}_" + "".join(
            ch if ch.isalnum() or ch in "-_" else "_" for ch in archive.stem
        )[:60]
        destination = target / safe
        destination.mkdir(parents=True, exist_ok=True)
        error = ""
        try:
            if archive.suffix.lower() == ".zip":
                with zipfile.ZipFile(archive) as zipped:
                    zipped.extractall(destination)
            else:
                binary = "/usr/bin/bsdtar" if Path("/usr/bin/bsdtar").is_file() else "bsdtar"
                result = subprocess.run(
                    [binary, "-xf", str(archive), "-C", str(destination)],
                    capture_output=True, text=True, timeout=120,
                )
                if result.returncode != 0:
                    error = (result.stderr or "Entpacken fehlgeschlagen")[-200:]
        except Exception as exc:  # pragma: no cover - local archive edge cases
            error = str(exc)[:200]
        report.append({
            "archive": archive.relative_to(root).as_posix(),
            "ok": not error,
            "error": error,
        })
    return report


def _scan_animations2(names: tuple[str, ...], wanted: dict[tuple[str, int], dict],
                      old_hashes: dict[str, tuple[str, str]]):
    """Audit all recursive Animations2 packages and resolve mapped library clips."""
    diagnostics = {
        "source_root": "local Electronic Arts Animations2 folder (recursive incl. zip/rar)",
        "loose_packages": 0,
        "archive_packages": 0,
        "packages_scanned": 0,
        "packages_with_clips": 0,
        "duplicate_package_files": 0,
        "archives_scanned": 0,
        "archives_failed": [],
        "package_errors": [],
        "clip_resources": 0,
        "parsed_clips": 0,
        "static_clips_skipped": [],
        "duplicate_old_clips_skipped": [],
        "duplicate_new_clips_skipped": [],
        "rejected_clips": [],
        "unique_moving_clips": 0,
        "mapped_library_clips": 0,
        "unmapped_compatible_clips_count": 0,
        "unmapped_compatible_clips_sample": [],
    }
    candidate_by_key: dict[tuple[str, int], object] = {}
    if not SOURCE2.is_dir():
        return candidate_by_key, diagnostics
    temp_root = Path(tempfile.mkdtemp(prefix="animations2_archives_"))
    try:
        archive_report = _extract_animations2_archives(SOURCE2, temp_root)
        diagnostics["archives_scanned"] = len(archive_report)
        diagnostics["archives_failed"] = [item for item in archive_report if not item["ok"]]

        package_sources: list[tuple[str, Path, str]] = []
        for path in sorted(SOURCE2.rglob("*.package")):
            if path.is_file():
                rel = path.relative_to(SOURCE2).as_posix()
                package_sources.append((rel, path, "loose"))
        for path in sorted(temp_root.rglob("*.package")):
            if path.is_file():
                rel = path.relative_to(temp_root).as_posix()
                package_sources.append(("ARCHIVE:" + rel, path, "archive"))
        diagnostics["loose_packages"] = sum(1 for _, _, kind in package_sources if kind == "loose")
        diagnostics["archive_packages"] = sum(1 for _, _, kind in package_sources if kind == "archive")

        package_hash_seen: set[str] = set()
        new_hash_seen: dict[str, tuple[str, str]] = {}
        for pkg_id, path, _kind in package_sources:
            try:
                pkg_digest = hashlib.sha256(path.read_bytes()).hexdigest()
                if pkg_digest in package_hash_seen:
                    diagnostics["duplicate_package_files"] += 1
                else:
                    package_hash_seen.add(pkg_digest)
                resources = clip_resources(path)
            except Exception as exc:
                diagnostics["package_errors"].append({"package": pkg_id, "reason": str(exc)[:160]})
                continue
            diagnostics["packages_scanned"] += 1
            if resources:
                diagnostics["packages_with_clips"] += 1
            for key, raw in sorted(resources.items(), key=lambda item: item[0][2]):
                diagnostics["clip_resources"] += 1
                low = key[2]
                low_hex = f"0x{low:x}"
                marker = (pkg_id, low)
                try:
                    clip = parse(f"{low_hex}_{key[1]:08x}", raw, names)
                except Exception as exc:
                    diagnostics["rejected_clips"].append(
                        {"package": pkg_id, "low": low_hex, "reason": str(exc)[:120]})
                    continue
                diagnostics["parsed_clips"] += 1
                if clip.ticks <= 2:
                    diagnostics["static_clips_skipped"].append(
                        {"package": pkg_id, "low": low_hex, "ticks": clip.ticks})
                    continue
                digest = _clip_hash(clip)
                if digest in old_hashes:
                    diagnostics["duplicate_old_clips_skipped"].append(
                        {"package": pkg_id, "low": low_hex,
                         "duplicate_of": {"package": old_hashes[digest][0], "low": old_hashes[digest][1]}})
                    continue
                if digest in new_hash_seen:
                    diagnostics["duplicate_new_clips_skipped"].append(
                        {"package": pkg_id, "low": low_hex,
                         "duplicate_of": {"package": new_hash_seen[digest][0], "low": new_hash_seen[digest][1]}})
                    continue
                new_hash_seen[digest] = (pkg_id, low_hex)
                diagnostics["unique_moving_clips"] += 1
                if marker in wanted:
                    candidate_by_key[marker] = clip
                    diagnostics["mapped_library_clips"] += 1
                else:
                    diagnostics["unmapped_compatible_clips_count"] += 1
                    if len(diagnostics["unmapped_compatible_clips_sample"]) < 25:
                        diagnostics["unmapped_compatible_clips_sample"].append(
                            {"package": pkg_id, "low": low_hex, "ticks": clip.ticks})
    finally:
        shutil.rmtree(temp_root, ignore_errors=True)
    return candidate_by_key, diagnostics


def build() -> None:
    spec = json.loads(SPEC.read_text(encoding="utf-8"))
    wanted_old = {(item["pkg"], int(item["low"], 16)): item for item in spec
                  if item.get("source", "animations") == "animations"}
    wanted_new = {(item["pkg"], int(item["low"], 16)): item for item in spec
                  if item.get("source") == "animations2"}
    if len(wanted_old) + len(wanted_new) != len(spec):
        raise ValueError("Doppelte Quelleinträge in library_clips.json")
    if len({item["clip"] for item in spec}) != len(spec):
        raise ValueError("Doppelte Clip-Namen in library_clips.json")

    reference = json.load(gzip.open(REF, "rt", encoding="utf-8"))
    names = tuple(reference["rest_local"]["jannik_schumann"].keys())
    clips_old, diagnostics, old_hashes = _scan_reference_and_sources(names, wanted_old)
    clips_new, diagnostics2 = _scan_animations2(names, wanted_new, old_hashes)
    missing_old = [f"{pkg}/{low:#x}" for (pkg, low) in wanted_old if (pkg, low) not in clips_old]
    missing_new = [f"{pkg}/{low:#x}" for (pkg, low) in wanted_new if (pkg, low) not in clips_new]
    if missing_old or missing_new:
        raise RuntimeError(f"Erwartete Clips fehlen in den Quellen: {(missing_old + missing_new)[:8]}")
    if diagnostics["unmapped_compatible_clips"]:
        extra = diagnostics["unmapped_compatible_clips"]
        raise RuntimeError(f"Neue kompatible Clips ohne Katalogeintrag: {extra[:5]}")
    if diagnostics2["archives_failed"]:
        raise RuntimeError(f"Animations2-Archive nicht lesbar: {diagnostics2['archives_failed'][:3]}")
    clips = {
        **{("animations", pkg, low): clip for (pkg, low), clip in clips_old.items()},
        **{("animations2", pkg, low): clip for (pkg, low), clip in clips_new.items()},
    }

    extra_doc, _ = _glb_load(EXTRA)
    nodes = extra_doc["nodes"]
    bone_nodes = [(i, n["name"]) for i, n in enumerate(nodes) if n.get("name", "").startswith("b__")]
    bone_index = {name: i for i, name in bone_nodes}
    bone_names = tuple(name for _, name in bone_nodes)
    conversion, _ = _conversion_table(reference, nodes)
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

    manifest_clips = []
    time_cache: dict[tuple, int] = {}
    allowed_categories = {"grundhaltungen", "gesten", "sitzen", "gespraech", "beziehung", "telefon", "emotionen", "unterwegs", "alltag", "fitness", "tanz", "ballett", "privat", "bad", "fantasie"}
    for item in spec:
        source = item.get("source", "animations")
        marker = (source, item["pkg"], int(item["low"], 16))
        clip = clips[marker]
        duration = round(clip.tick * clip.ticks, 3)
        if abs(duration - float(item["dur"])) > 0.02:
            raise ValueError(f"Dauer weicht ab für {item['clip']}: {duration} vs {item['dur']}")
        if item["category"] not in allowed_categories:
            raise ValueError(f"Unbekannte Kategorie: {item['category']}")
        anim = {"name": item["clip"], "channels": [], "samplers": []}
        tracks = _convert_clip_tracks(clip, conversion, bone_names)
        for name, entry in tracks.items():
            node_i = bone_index[name]
            for path, width in (("translation", 3), ("rotation", 4)):
                if path not in entry:
                    continue
                times, rows = entry[path]
                time_key = tuple(round(t, 6) for t in times)
                in_acc = time_cache.get(time_key)
                if in_acc is None:
                    in_acc = add_accessor(times, "SCALAR", 1, True)
                    time_cache[time_key] = in_acc
                flat_rows = [v for row in rows for v in row]
                out_acc = add_accessor(flat_rows, "VEC3" if width == 3 else "VEC4", width)
                anim["samplers"].append({
                    "input": in_acc, "output": out_acc,
                    "interpolation": "LINEAR",
                })
                anim["channels"].append({
                    "sampler": len(anim["samplers"]) - 1,
                    "target": {"node": node_i, "path": path},
                })
        doc["animations"].append(anim)
        manifest_clips.append({
            "name": item["clip"], "activity_id": item["id"], "activity_name": item.get("name", ""),
            "label": item["label"], "source": source,
            "category": item["category"], "duration": duration,
            "ticks": clip.ticks, "bones_with_tracks": len(clip.channels),
            "source_package": item["pkg"], "source_key": item["low"], "pose": item.get("pose", ""),
        })
    _glb_save(OUT, doc, bytes(binary))
    diagnostics.update({
        "library_clip_count": len(manifest_clips),
        "legacy_library_clip_count": len(wanted_old),
        "animations2_library_clip_count": len(wanted_new),
        "static_skipped_count": len(diagnostics["static_clips_skipped"]),
        "duplicate_skipped_count": len(diagnostics["duplicate_clips_skipped"]),
        "rejected_count": len(diagnostics["rejected_clips"]),
        "all_planned_clips_found": True,
        "animations2": diagnostics2,
    })
    manifest = {
        "version": 1,
        "generated": "local",
        "file": OUT.name,
        "bytes": OUT.stat().st_size,
        "sha256": hashlib.sha256(OUT.read_bytes()).hexdigest(),
        "clip_count": len(manifest_clips),
        "channels_per_clip": max(len(a["channels"]) for a in doc["animations"]),
        "channels_min_per_clip": min(len(a["channels"]) for a in doc["animations"]),
        "source_policies": {
            "scan_recursive": True,
            "scan_animations2_recursive_including_archives": True,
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
                                                  "duplicate_clips_skipped", "package_errors",
                                                  "animations2")})
    print("ANIMATION_LIBRARY_ANIMATIONS2", {k: v for k, v in diagnostics2.items()
                                             if k not in ("static_clips_skipped", "rejected_clips",
                                                          "duplicate_old_clips_skipped",
                                                          "duplicate_new_clips_skipped",
                                                          "package_errors",
                                                          "unmapped_compatible_clips_sample")})


if __name__ == "__main__":
    build()

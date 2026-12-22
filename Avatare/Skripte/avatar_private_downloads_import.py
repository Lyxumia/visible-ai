"""Prüft und importiert passende Privat-Clips aus lokalen Download-Packages (v75-Bibliothek).

Die Quellpakete werden ausschließlich lesend geöffnet und nie ins Repository
kopiert.  ``--audit`` listet pro Package die gefundenen S3CLIP-Ressourcen und
die humanoid kompatiblen Clips.  ``--apply`` hängt alle noch nicht integrierten
humanoid kompatiblen Clips als ``private_XX`` an ``assets/avatar3d/animations_private.glb``
an (kanonisches Jannik-Rig, sparse Translation-/Rotationsspuren) und ergänzt
beide Privatmanifeste sowie den neutralen Aktivitätskatalog der v75-Bibliothek.

Run:
    .venv/bin/python Avatare/Skripte/avatar_private_downloads_import.py --audit
    .venv/bin/python Avatare/Skripte/avatar_private_downloads_import.py --apply
"""
from __future__ import annotations

import argparse
import gzip
import json
import struct
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT / "tools"))

from avatar_animation_library import (  # noqa: E402
    _clip_hash, _conversion_table, _convert_clip_tracks, _glb_load, _glb_save,
)
from avatar_private_clips import parse, resources  # noqa: E402

DEFAULT_SOURCE = Path.home() / "Downloads"
REFERENCE = ROOT / "Avatare/Animations/ballet01.json.gz"
PRIVATE_GLB = ROOT / "assets/avatar3d/animations_private.glb"
FULL_MANIFEST = ROOT / "Avatare/Animations/private_clips.json"
WEB_MANIFEST = ROOT / "web/static/avatar3d/private_clips.json"
CATALOG = ROOT / "web/static/avatar3d/activities.json"

PRIVATE_POSTURE_ADJ = {"stehend": "Stehende", "sitzend": "Sitzende", "liegend": "Liegende"}
PRIVATE_ARM_LABEL = {"unten": "Arme tief", "Bauch": "Hände am Körper", "Brust": "Hände vor der Brust",
                     "erhoben": "Arme erhoben", "Kopf": "Hand am Kopf"}


def _names() -> tuple[str, ...]:
    reference = json.load(gzip.open(REFERENCE, "rt", encoding="utf-8"))
    return tuple(reference["rest_local"]["jannik_schumann"].keys())


def _candidates(source: Path):
    """Liefert (paketname, key, clip, digest, tick, ticks, channels) für humanoid kompatible bewegte Clips."""
    names = _names()
    out, seen = [], set()
    for pkg in sorted(source.glob("*.package")):
        res = resources(pkg)
        for key, raw in sorted(res.items(), key=lambda kv: (kv[0][1], kv[0][2])):
            try:
                clip = parse(f"{key[2]:08x}_{key[1]:08x}", raw, names)
            except Exception:
                continue
            if clip.ticks <= 2:
                continue
            digest = _clip_hash(clip)
            if digest in seen:
                continue
            seen.add(digest)
            out.append((pkg.name, key, clip, digest, clip.tick, clip.ticks, len(clip.channels)))
    return out


def _norm_hex(value: str) -> str:
    return str(value or "").strip().lower().removeprefix("0x")


def _source_key(pkg: str, key) -> tuple[str, str, str]:
    return (pkg, _norm_hex(f"{key[1]:08x}"), _norm_hex(f"{key[2]:08x}"))


def _manifest_source_key(item: dict) -> tuple[str, str, str]:
    return (item.get("source_package"), _norm_hex(item.get("source_high", "")),
            _norm_hex(item.get("source_low", "")))


def audit(source: Path) -> dict:
    names = _names()
    packages = {}
    for pkg in sorted(source.glob("*.package")):
        rec = {"clip_resources": 0, "parsed": 0, "rejected": 0, "static": 0, "moving": 0}
        res = resources(pkg)
        rec["clip_resources"] = len(res)
        for key, raw in sorted(res.items(), key=lambda kv: (kv[0][1], kv[0][2])):
            try:
                clip = parse(f"{key[2]:08x}_{key[1]:08x}", raw, names)
            except Exception:
                rec["rejected"] += 1
                continue
            rec["parsed"] += 1
            if clip.ticks <= 2:
                rec["static"] += 1
            else:
                rec["moving"] += 1
        packages[pkg.name] = rec
    candidates = _candidates(source)
    full = json.loads(FULL_MANIFEST.read_text(encoding="utf-8"))
    known = {_manifest_source_key(c) for c in full.get("clips", [])}
    return {
        "source": str(source),
        "packages": packages,
        "totals": {k: sum(p[k] for p in packages.values())
                   for k in ("clip_resources", "parsed", "rejected", "static", "moving")},
        "unique_humanoid_moving": len(candidates),
        "already_in_library": sum(1 for pkg, key, *_ in candidates if _source_key(pkg, key) in known),
        "new_to_import": sum(1 for pkg, key, *_ in candidates if _source_key(pkg, key) not in known),
        "library_private_total": len(full.get("clips", [])),
    }


def _display_name(motion: dict, ordinal: int) -> str:
    posture = motion.get("posture") or "sitzend"
    intensity = motion.get("intensity") or "ruhig"
    arm = motion.get("arm") or "unten"
    kind = "Bewegung" if not motion.get("static_pose") else "Pose"
    adj = PRIVATE_POSTURE_ADJ.get(posture, "Sitzende")
    return f"{adj} {intensity}e {kind} {ordinal} · {PRIVATE_ARM_LABEL.get(arm, 'Arme tief')}"


def _motion_fields(motion: dict) -> dict:
    return {k: motion.get(k) for k in ("posture", "intensity", "arm", "static_pose",
                                       "mean_speed", "root_travel", "traveling") if k in motion}


def apply(source: Path) -> dict:
    reference = json.load(gzip.open(REFERENCE, "rt", encoding="utf-8"))
    names = tuple(reference["rest_local"]["jannik_schumann"].keys())
    doc, binc = _glb_load(PRIVATE_GLB)
    nodes = doc["nodes"]
    bone_index = {n.get("name"): i for i, n in enumerate(nodes) if n.get("name", "").startswith("b__")}
    bone_names = tuple(n.get("name") for n in nodes if n.get("name", "").startswith("b__"))
    conversion, _ = _conversion_table(reference, nodes)
    existing = {a.get("name") for a in doc.get("animations", [])}
    full = json.loads(FULL_MANIFEST.read_text(encoding="utf-8"))
    web = json.loads(WEB_MANIFEST.read_text(encoding="utf-8"))
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    known_sources = {_manifest_source_key(c) for c in full.get("clips", [])}
    accessors, views = doc["accessors"], doc["bufferViews"]
    binary = bytearray(binc)
    changed = False

    def add_accessor(values, gltf_type: str, comps: int, with_bounds: bool = False):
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

    def append_clip(pid: str, clip):
        nonlocal changed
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
        changed = True

    existing_numbers = [int(name.split("_", 1)[1]) for name in existing if name.startswith("private_")]
    next_number = max(existing_numbers, default=0) + 1
    pending = []
    for pkg_name, key, clip, digest, tick, ticks, channels in _candidates(source):
        if _source_key(pkg_name, key) in known_sources:
            continue
        pid = f"private_{next_number:02d}"
        next_number += 1
        append_clip(pid, clip)
        pending.append({
            "id": pid, "source_package": pkg_name,
            "source_low": f"{key[2]:08x}", "source_high": f"{key[1]:08x}",
            "source_key": f"{key[2]:08x}_{key[1]:08x}",
            "ticks": int(ticks), "tick": round(float(tick), 6),
            "duration": round(float(tick) * ticks, 3), "digest": digest,
            "bones": int(channels),
        })
    if not pending:
        return {"added": 0, "new_ids": [], "total_private_clips": len(full.get("clips", [])),
                "glb_animations": len(doc["animations"]), "glb_bytes": PRIVATE_GLB.stat().st_size}
    _glb_save(PRIVATE_GLB, doc, bytes(binary))

    # Motion analysis after saving: read-only FK analysis of the real baked GLB.
    from motion_analyze_v67 import analyze_glbs
    analyzed = analyze_glbs(("animations_private",))

    # Group counts among existing web clips determine unique ordinal names.
    group_counts = Counter()
    used_names = set()
    for item in web.get("clips", []):
        m = item.get("motion") or {}
        group_counts[(m.get("posture"), m.get("intensity"), m.get("arm"), bool(m.get("static_pose")))] += 1
        used_names.add(item.get("name"))
    activities = catalog.setdefault("activities", [])
    by_id = {a.get("id"): a for a in activities}
    for item in pending:
        pid = item["id"]
        n = int(pid.split("_", 1)[1])
        m = analyzed.get(pid) or {}
        if not m.get("valid"):
            raise RuntimeError(f"Bewegungsanalyse fehlgeschlagen für {pid}: {m.get('error')}")
        posture, intensity, arm = m.get("posture") or "sitzend", m.get("intensity") or "ruhig", m.get("arm") or "unten"
        static = bool(m.get("static_pose"))
        key = (posture, intensity, arm, static)
        group_counts[key] += 1
        ordinal = group_counts[key]
        name = _display_name(m, ordinal)
        if name in used_names:
            name = f"{name} #{n}"
        used_names.add(name)
        motion = _motion_fields(m)
        duration = float(item["duration"])
        full_entry = {
            "id": pid, "name": f"Privatclip {n}", "duration": duration,
            "source_package": item["source_package"], "source_low": item["source_low"],
            "source_high": item["source_high"], "source_key": item["source_key"],
            "ticks": item["ticks"], "bones": item["bones"], "source_clip_name": "",
            "display_name": name, "original_name": None, "category": "nude", "motion": motion,
            "category_tags": ["nude", "privat"], "required_outfit": "nude", "nude_required": True,
        }
        web_entry = {
            "id": pid, "name": name, "duration": duration, "category": "nude",
            "category_tags": ["nude", "privat"], "required_outfit": "nude", "nude_required": True,
            "section": "private", "group": "solo", "participants": 1, "outfits": ["nude"],
            "neutral_name_assigned": True, "motion": motion,
        }
        activity = {
            "id": pid, "clip": pid, "name": name, "category": "nude",
            "category_tags": ["nude", "privat"], "required_outfit": "nude", "nude_required": True,
            "duration": duration, "command": f"Zeig Privatvorführung {n}",
            "alternatives": [name, f"Aktiviere {name}", f"Starte {name}"], "private": True,
            "section": "private", "original_name": None,
            "original_name_source": "intern (nicht im Web-Manifest)",
            "source": "Lokale Privatbibliothek", "resource_id": pid,
            "participants": 1, "group": "solo", "furniture": [], "outfits": ["nude"],
            "access": "private", "motion": motion, "family": "private_" + posture,
        }
        full.setdefault("clips", []).append(full_entry)
        web.setdefault("clips", []).append(web_entry)
        if pid in by_id:
            by_id[pid].update(activity)
        else:
            activities.append(activity)
            by_id[pid] = activity
    full["count"] = len(full["clips"])
    web["count"] = len(web["clips"])
    FULL_MANIFEST.write_text(json.dumps(full, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    WEB_MANIFEST.write_text(json.dumps(web, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    CATALOG.write_text(json.dumps(catalog, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return {"added": len(pending), "new_ids": [p["id"] for p in pending],
            "total_private_clips": len(full["clips"]),
            "glb_animations": len(doc["animations"]), "glb_bytes": PRIVATE_GLB.stat().st_size}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    ap.add_argument("--audit", action="store_true")
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    if not args.source.is_dir():
        raise SystemExit(f"Quellordner fehlt: {args.source}")
    if args.audit:
        print(json.dumps(audit(args.source), ensure_ascii=False, indent=1))
    if args.apply:
        print(json.dumps(apply(args.source), ensure_ascii=False, indent=1))
    if not args.audit and not args.apply:
        ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

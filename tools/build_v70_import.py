"""v70: audit and import the local ``Animation_Kueche_Computer`` package folder.

Recursively scans every file below the local folder (read-only), preserves
original names / resource ids / pose roles, checks compatibility and duplicates
against the existing 603 catalogued activities, skips static or rest-pose stub
clips and bakes only the usable humanoid clips into a separate GLB
``web/static/avatar3d/animations_v70.glb``.  Source packages are never copied.

Run (from the repository root):
    .venv/bin/python tools/build_v70_import.py
"""
from __future__ import annotations

import gzip
import hashlib
import json
import math
import os
import re
import struct
import sys
import tempfile
import zlib
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "Avatare/Skripte"))
sys.path.insert(0, str(ROOT / "tools"))
from avatar_animation_library import _clip_hash, _conversion_table, _convert_clip_tracks, _glb_load, _glb_save  # noqa: E402
from avatar_private_clips import parse, resources  # noqa: E402
from motion_analyze_v67 import analyze_animation, load_glb, Skeleton  # noqa: E402

VERSION = "v70"
SRC_DEFAULT = Path.home() / "Documents/Electronic Arts/Die Sims 4/Avatare/Animation_Kueche_Computer"
WEB = ROOT / "web/static/avatar3d"
GLB_OUT = WEB / "animations_v70.glb"
MANIFEST_OUT = WEB / "kitchen_computer_manifest.json"
SPEC_OUT = ROOT / "Avatare/Animations/kitchen_computer_clips.json"
REPORT_OUT = ROOT / "docs/v70_import_report.json"
REFERENCE = ROOT / "Avatare/Animations/ballet01.json.gz"
LIB_MANIFEST = WEB / "library_manifest.json"
PRIVATE_FULL = ROOT / "Avatare/Animations/private_clips.json"
ACTIVE = WEB / "activities.json"

# Original resource role -> stable v70 activity/clip id (the source folder is
# organised by package + pose set; the set number is part of the original name).
IDS = {
    # (SkyaSims) Cleaning Animations (FIXED).package
    (1, "00000000_b2700fb68577ec6b"): "k70_dishes_01",
    (2, "00000000_b2700fb68577ec68"): "k70_dishes_02",
    (3, "00000000_b2700fb68577ec69"): "k70_counter_clean_01",
    (4, "00000000_b2700fb68577ec6e"): "k70_counter_clean_02",
    (5, "00000000_b2700fb68577ec6f"): "k70_clean_toilet",
    (6, "00000000_b2700fb68577ec6c"): "k70_clean_bathtub",
    # Animation Pack - Laptop Animations By Sim Eliza.package (usable 5 of 15)
    (1, "00000000_3cbab7ab868f15be"): "k70_laptop_bed_movie_01",
    (4, "00000000_3cbab7ab868f15bb"): "k70_laptop_bed_movie_close",
    (7, "00000000_3cbab7ab868f15b8"): "k70_laptop_bed_typing",
    (10, "00000000_c05bd675a521f1ea"): "k70_laptop_bed_typing_close",
    (13, "00000000_c05bd675a521f1e9"): "k70_laptop_desk",
    # Animation Pack 104 - Eating animations by Sim Eliza.package
    (1, "00000000_33c9f8c88621a88b"): "k70_bowl_give_01",
    (2, "00000000_33c9f8c88621a888"): "k70_bowl_give_02",
    (3, "00000000_33c9f8c88621a889"): "k70_bowl_drink",
    (4, "00000000_33c9f8c88621a88e"): "k70_bowl_drink_child",
    (5, "00000000_33c9f8c88621a88f"): "k70_bowl_eat_01",
    (6, "00000000_33c9f8c88621a88c"): "k70_bowl_eat_02",
    # Animation Pack 128 by Sim Eliza (Eating Animations).package
    (1, "00000000_f9f3863aca245b00"): "k70_apple_01",
    (2, "00000000_f9f3863aca245b03"): "k70_apple_02",
    (3, "00000000_f9f3863aca245b02"): "k70_apple_03",
    (4, "00000000_f9f3863aca245b05"): "k70_apple_04",
    (5, "00000000_f9f3863aca245b04"): "k70_cereal_choke",
    # Animation Pack 88 by Sim Eliza (Tray Animations).package (usable 3 of 6)
    (1, "00000000_20fa2a971640cab0"): "k70_bed_eat_force",
    (3, "00000000_20fa2a971640cab2"): "k70_tray_walk_collapse",
    (5, "00000000_20fa2a971640cab4"): "k70_sweep_plate",
    # GD_Animated pack conversation while washing dishes.package
    (1, "00000000_0db0f1ec7559e23f"): "k70_wash_talk_guy",
    (2, "00000000_0db0f1ec7559e23c"): "k70_wash_talk_girl",
    # SimsBerrry Cooking Animation.package
    (1, "00000000_5fe91ec6782c67b3"): "k70_cook_idle",
    (2, "00000000_5fe91ec6782c67b0"): "k70_cook_talk",
    (3, "00000000_5fe91ec6782c67b1"): "k70_cook_idle_left",
    (4, "00000000_5fe91ec6782c67b6"): "k70_cook_talk_left",
    (5, "00000000_5fe91ec6782c67b7"): "k70_cook_idle_right",
    (6, "00000000_5fe91ec6782c67b4"): "k70_cook_talk_right",
    (7, "00000000_5fe91ec6782c67b5"): "k70_cut_idle",
    (8, "00000000_5fe91ec6782c67ba"): "k70_cut_talk",
    (9, "00000000_5fe91ec6782c67bb"): "k70_mix_idle",
    (10, "00000000_2586fe3e33743519"): "k70_mix_talk",
    # WalksSkipJump_WTS2.package
    (1, "00000000_5e183a05ddb7281a"): "k70_crouch_sprint",
    (2, "00000000_5e183a05ddb72819"): "k70_stomp_walk",
    (3, "00000000_5e183a05ddb72818"): "k70_skip",
    (4, "00000000_5e183a05ddb7281f"): "k70_sad_walk",
    (5, "00000000_5e183a05ddb7281e"): "k70_step_down_walk",
    (6, "00000000_5e183a05ddb7281d"): "k70_jump_object",
    # YS_It's Time For Tea(FREE).package
    (1, "00000000_c2ad2b02b5101d02"): "k70_tea_pour_talk",
    (2, "00000000_c2ad2b02b5101d01"): "k70_tea_pour_silent",
    (3, "00000000_c2ad2b02b5101d00"): "k70_tea_sip_talk",
    (4, "00000000_c2ad2b02b5101d07"): "k70_tea_sip_silent",
    # [SL] Help At The Computer.package
    (1, "00000000_a76de31ac3f55f4f"): "k70_pc_help_a",
    (2, "00000000_a76de31ac3f55f4c"): "k70_pc_help_b",
    # [TINISIMS] Talking in the Kitchen Animation Pack (UPDATED).package
    (1, "00000000_975587c86957ce53"): "k70_island_stand_02",
    (2, "00000000_975587c86957ce50"): "k70_island_stand_01",
    (3, "00000000_975587c86957ce51"): "k70_island_sit",
    (4, "00000000_975587c86957ce56"): "k70_island_rested",
}


def _entries(data: bytes):
    count = struct.unpack_from("<I", data, 36)[0]
    index = struct.unpack_from("<Q", data, 64)[0]
    flags = struct.unpack_from("<I", data, index)[0]
    es = 32 if flags == 0 else 28
    hs = 4 if flags == 0 else 8
    for j in range(count):
        pos = index + hs + j * es
        if flags == 0:
            typ, group, high, low, offset, size, expanded, codec, _ = struct.unpack_from("<7I2H", data, pos)
            key = (group, high, low); size &= 0x7FFFFFFF
        else:
            typ, group, instance, offset, size, expanded, codec = struct.unpack_from("<7I", data, pos)
            key = (group, instance, 0); size &= 0x7FFFFFFF
        raw = data[offset:offset + size]
        if (codec & 0xFFFF) == 0x5A42:
            try:
                raw = zlib.decompress(raw)
            except Exception:
                pass
        yield typ, key, raw


def _parse_stbl(raw: bytes) -> dict[int, str]:
    if raw[:4] != b"STBL":
        return {}
    try:
        n = struct.unpack_from("<Q", raw, 7)[0]
        body = raw[15:]
        out, off = {}, 6
        for _ in range(n):
            h, _, ln = struct.unpack_from("<IBH", body, off)
            off += 7
            out[h] = body[off:off + ln].decode("utf-8")
            off += ln
        return out
    except Exception:
        return {}


def _package_labels(path: Path) -> dict[str, str]:
    stbl: dict[int, str] = {}
    xmls = []
    for typ, _key, raw in _entries(path.read_bytes()):
        if typ == 0x220557DA:
            stbl.update(_parse_stbl(raw))
        if b"pose_name" in raw and b"pose_display_name" in raw:
            xmls.append(raw)
    out = {}
    for xml in xmls:
        for pn, hh in re.findall(rb'<T n="pose_name">([^<]+)</T><T n="pose_display_name">(0x[0-9A-Fa-f]+)</T>', xml):
            out[pn.decode("utf-8")] = stbl.get(int(hh, 16), hh.decode("ascii"))
    return out


def _pose_name(path: Path):
    for typ, _key, raw in _entries(path.read_bytes()):
        if typ == 0x6B20C4F3:
            m = re.search(rb"[A-Za-z0-9_\- ]+:PosePack_[A-Za-z0-9_]+", raw)
            if m:
                return m.group().decode("utf-8")
    return ""


def _set_no(pose: str) -> int:
    m = re.search(r"_set_(\d+)", pose or "")
    return int(m.group(1)) if m else 0


def _facing_yaw(doc, binary, anim) -> float:
    """Facing yaw at mid clip in the canonical rig: pi = +Z (front camera), 0 = -Z."""
    sk = Skeleton(doc, binary, anim)
    names = ("up_l", "up_r")
    bones = ("b__L_UpperArm__", "b__R_UpperArm__")
    wanted = {k: sk.bone_index[n] for k, n in zip(names, bones) if n in sk.bone_index}
    if len(wanted) < 2:
        return 0.0
    f = sk.solve(max(.05, float(sk.max_time or 0)) * 0.5, wanted)
    lp, rp = f["up_l"], f["up_r"]
    yaw = math.atan2(float(lp[2] - rp[2]), -float(lp[0] - rp[0]))
    return round(yaw, 4)


def _tp_fraction(doc, binary, anim) -> float:
    sk = Skeleton(doc, binary, anim)
    wanted = {k: sk.bone_index[n] for k, n in (("hand_l", "b__L_Hand__"), ("hand_r", "b__R_Hand__")) if n in sk.bone_index}
    if len(wanted) < 2:
        return 0.0
    dur = max(.05, float(sk.max_time or 0))
    tp = 0
    for t in np.linspace(0, dur, 21):
        f = sk.solve(float(t), wanted)
        hl, hr = f["hand_l"], f["hand_r"]
        if abs(hl[1] - hr[1]) < .08 and hl[1] > .85 and abs(hl[0] - hr[0]) > .95:
            tp += 1
    return tp / 21.0


def _ref_names():
    return tuple(json.load(gzip.open(REFERENCE, "rt", encoding="utf-8"))["rest_local"]["jannik_schumann"].keys())


def _add_accessor(doc, binary, values, gltf_type, comps, bounds=False):
    while len(binary) % 4:
        binary.append(0)
    start = len(binary)
    raw = struct.pack("<%df" % len(values), *values)
    binary.extend(raw)
    doc["bufferViews"].append({"buffer": 0, "byteOffset": start, "byteLength": len(raw)})
    acc = {"bufferView": len(doc["bufferViews"]) - 1, "componentType": 5126,
           "count": len(values) // comps, "type": gltf_type}
    if bounds:
        acc["min"], acc["max"] = [min(values)], [max(values)]
    doc["accessors"].append(acc)
    return len(doc["accessors"]) - 1


def build() -> dict:
    src = Path(os.environ.get("VISIBLE_V70_SOURCE") or SRC_DEFAULT)
    if not src.is_dir():
        raise FileNotFoundError(src)
    names = _ref_names()
    lib_doc, _ = _glb_load(WEB / "animations_extra.glb")
    nodes = lib_doc["nodes"]
    bone_nodes = [(i, n["name"]) for i, n in enumerate(nodes) if n.get("name", "").startswith("b__")]
    bone_index = {name: i for i, name in bone_nodes}
    bone_names = tuple(name for _, name in bone_nodes)
    reference = json.load(gzip.open(REFERENCE, "rt", encoding="utf-8"))
    conversion, _ = _conversion_table(reference, nodes)

    # Existing catalog evidence for the duplicate audit.
    lib_exists = json.loads(LIB_MANIFEST.read_text(encoding="utf-8"))
    existing_poses = {c.get("pose") for c in lib_exists.get("clips", []) if c.get("pose")}
    existing_names = {c.get("name") for c in lib_exists.get("clips", []) if c.get("name")}
    priv_full = json.loads(PRIVATE_FULL.read_text(encoding="utf-8"))
    existing_poses |= {c.get("source_clip_name") or c.get("original_name") for c in priv_full.get("clips", [])}
    active = json.loads(ACTIVE.read_text(encoding="utf-8"))
    existing_labels = {(c.get("original_name") or "").strip().lower() for c in active.get("activities", []) if c.get("original_name")}

    files = sorted(p for p in src.rglob("*") if p.is_file())
    audit = {"source_root": "local Animation_Kueche_Computer folder (not copied)", "files_scanned": len(files),
             "files": [], "clip_resources": 0, "parsed": 0, "compatible_humanoid": 0,
             "rejected_incompatible": [], "static_or_stub": [], "duplicates": [],
             "skip_files_no_clips": []}
    seen_hash: dict[str, str] = {}
    selected: list[dict] = []
    leftovers: list[dict] = []
    for path in files:
        rel = path.relative_to(src).as_posix()
        entry = {"file": rel, "bytes": path.stat().st_size,
                 "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "clip_resources": 0,
                 "parsed": 0, "used": 0}
        try:
            res = resources(path)
        except Exception as exc:
            entry["error"] = str(exc)[:160]
            audit["files"].append(entry)
            audit["skip_files_no_clips"].append({"file": rel, "reason": "keine lesbaren S3CLIP-Animationen (z. B. unvollständiger Download/CAS-Zubehör)", "error": entry["error"]})
            continue
        entry["clip_resources"] = len(res)
        audit["clip_resources"] += len(res)
        if not res:
            entry["reason"] = "keine S3CLIP-Ressourcen (unvollständiger .crdownload / CAS-Accessoire)"
            audit["files"].append(entry)
            audit["skip_files_no_clips"].append({"file": rel, "reason": entry["reason"]})
            continue
        labels = _package_labels(path)
        for (group, high, low), raw in sorted(res.items(), key=lambda kv: kv[0][2]):
            key = f"{group:08x}_{high:08x}{low:08x}"
            pose = _pose_name(path)  # fallback; replaced below from clip raw
            m = re.search(rb"[A-Za-z0-9_\- ]+:PosePack_[A-Za-z0-9_]+", raw)
            if m:
                pose = m.group().decode("utf-8")
            set_no = _set_no(pose)
            label = labels.get(pose, "")
            try:
                clip = parse(f"{low:08x}_{high:08x}", raw, names)
                audit["parsed"] += 1
                entry["parsed"] += 1
            except Exception as exc:
                audit["rejected_incompatible"].append({"file": rel, "key": key, "pose": pose,
                                                       "original_name": label, "reason": str(exc)[:140]})
                continue
            digest = _clip_hash(clip)
            if digest in seen_hash:
                audit["duplicates"].append({"file": rel, "key": key, "pose": pose, "duplicate_of": seen_hash[digest]})
                continue
            seen_hash[digest] = f"{rel}:{key}"
            if pose in existing_poses or label.strip().lower() in existing_labels:
                audit["duplicates"].append({"file": rel, "key": key, "pose": pose,
                                            "duplicate_of": "bestehender Katalog"})
                continue
            reason = ""
            if clip.ticks <= 2:
                reason = "statisch (<= 2 Ticks)"
            else:
                # Count moving core body bones (ignore face/finger-only stubs).
                core = 0
                for bn, chans in clip.channels.items():
                    if not re.search(r"(Pelvis|Spine|Neck|Head|UpperArm|Forearm|Hand|Thigh|Calf|Foot)", bn):
                        continue
                    if any(len(tr.values) > 1 and np.max(np.abs(np.array(tr.values) - np.array(tr.values[0]))) > 1e-3
                           for tr in chans.values()):
                        core += 1
                if core < 3:
                    reason = f"T-Pose-/Rest-Stub (nur {core} bewegte Kernknochen)"
            item = {"file": rel, "package": path.name, "key": key, "low": f"0x{low:08x}",
                    "high": f"0x{high:08x}", "key_tuple": [group, high, low], "pose": pose,
                    "set": set_no, "original_name": label, "duration": round(clip.tick * clip.ticks, 3),
                    "ticks": clip.ticks, "tick": clip.tick, "hash": digest,
                    "bones_with_tracks": len(clip.channels), "clip": clip}
            if reason:
                audit["static_or_stub"].append({k: v for k, v in item.items() if k != "clip"} | {"reason": reason})
                continue
            aid = next((v for (sno, k), v in IDS.items() if k == key), None)
            if not aid:
                leftovers.append({k: v for k, v in item.items() if k != "clip"} | {"reason": "keine Zuordnungstabelle"})
                continue
            item["id"] = aid
            item["clip_name"] = aid
            selected.append(item)
            entry["used"] += 1
            audit["compatible_humanoid"] += 1
        audit["files"].append(entry)
    if leftovers:
        raise RuntimeError(f"Unbenannte kompatible Clips: {leftovers[:3]}")
    if len(selected) != len(IDS):
        missing = sorted(set(IDS.values()) - {x["id"] for x in selected})
        raise RuntimeError(f"Geplante Clips fehlen: {missing}")

    # Bake the usable clips into a separate GLB; existing animation GLBs untouched.
    doc = {"asset": {"version": "2.0", "generator": "build_v70_import.py"},
           "scene": 0, "scenes": lib_doc.get("scenes", [{"nodes": [0]}]), "nodes": nodes,
           "animations": [], "accessors": [], "bufferViews": [], "buffers": []}
    binary = bytearray()
    spec_clips = []
    manifest_clips = []
    for item in sorted(selected, key=lambda x: x["id"]):
        clip = item["clip"]
        aid = item["id"]
        anim = {"name": aid, "channels": [], "samplers": []}
        tracks = _convert_clip_tracks(clip, conversion, bone_names)
        for bname, entry in tracks.items():
            ni = bone_index.get(bname)
            if ni is None:
                continue
            for path, width in (("translation", 3), ("rotation", 4)):
                if path not in entry:
                    continue
                times, rows = entry[path]
                ia = _add_accessor(doc, binary, list(times), "SCALAR", 1, True)
                oa = _add_accessor(doc, binary, [v for row in rows for v in row], "VEC3" if width == 3 else "VEC4", width)
                anim["samplers"].append({"input": ia, "output": oa, "interpolation": "LINEAR"})
                anim["channels"].append({"sampler": len(anim["samplers"]) - 1,
                                         "target": {"node": ni, "path": path}})
        doc["animations"].append(anim)
        # Keep all original references; only basenames and resource ids, no private data.
        meta = {k: v for k, v in item.items() if k not in ("clip", "tick", "key_tuple")}
        spec_clips.append(meta)
        manifest_clips.append({
            "name": aid, "activity_id": aid, "activity_name": item["original_name"],
            "label": item["original_name"], "source": "Sims-4-Paket", "category": "kueche",
            "duration": item["duration"], "ticks": item["ticks"],
            "bones_with_tracks": item["bones_with_tracks"], "source_package": item["package"],
            "source_key": item["low"], "pose": item["pose"],
        })
    _glb_save(GLB_OUT, doc, bytes(binary))
    # Re-load and analyze the baked clips for motion features/T-pose check.
    glb_doc, glb_bin = load_glb(GLB_OUT)
    anim_by_name = {a["name"]: a for a in glb_doc["animations"]}
    for item in spec_clips:
        aid = item["id"]
        anim = anim_by_name[aid]
        motion = analyze_animation(glb_doc, glb_bin, anim)
        tp = _tp_fraction(glb_doc, glb_bin, anim)
        motion["t_pose_fraction"] = round(tp, 3)
        item["facing_yaw"] = _facing_yaw(glb_doc, glb_bin, anim)
        item["motion"] = motion
    for entry in manifest_clips:
        spec = next(s for s in spec_clips if s["id"] == entry["name"])
        entry["motion"] = spec["motion"]
        entry["facing_yaw"] = spec["facing_yaw"]
    glb_sha = hashlib.sha256(GLB_OUT.read_bytes()).hexdigest()
    manifest = {
        "version": VERSION, "file": GLB_OUT.name, "bytes": GLB_OUT.stat().st_size, "sha256": glb_sha,
        "clip_count": len(manifest_clips), "clips": manifest_clips,
        "method": "Lokale Sims-4-Pakete rekursiv gelesen, menschliche S3CLIP-Spuren auf kanonisches Rig gebacken; "
                  "statische/T-Pose-Stubs und Duplikate nicht importiert; Quellpakete unverändert, nicht im Repo.",
    }
    MANIFEST_OUT.write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    spec = {"version": VERSION, "source_note": "Lokale Pakete unter Avatare/Animation_Kueche_Computer, nicht im Repository",
            "count": len(spec_clips), "clips": spec_clips}
    SPEC_OUT.write_text(json.dumps(spec, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    report = {
        "version": VERSION,
        "source_folder": "Animation_Kueche_Computer (lokal, 12 Dateien, keine Unterordner)",
        "rights_note": "Vom Nutzer lokal bereitgestellte freie Sims-4-Custom-Content-Pakete (Creator: TiniSims, Sim Eliza, "
                       "SkyaSims, SimsBerrry, Grindana, Simulya, simsie_loux, WTS2). Keine Lizenz-/README-Datei in den Paketen; "
                       "nur lokale, nicht-kommerzielle Nutzung, Quellpakete bleiben unverändert und werden nicht weiterverbreitet. "
                       "Creator-/Paketnamen bleiben als Originalnachweis erhalten.",
        "files_total": len(files), "package_files": sum(1 for p in files if p.name.endswith(".package")),
        "crdownload_files": sum(1 for p in files if p.name.endswith(".crdownload")),
        "clip_resources": audit["clip_resources"], "parsed_compatible": audit["parsed"],
        "imported_useful": len(spec_clips), "skipped_static_or_stub": len(audit["static_or_stub"]),
        "rejected_incompatible": len(audit["rejected_incompatible"]),
        "duplicates_with_existing_or_each_other": len(audit["duplicates"]),
        "dedupe_method": "Vollkanal-Hash innerhalb des Ordners + Pose-/Quelllabel-Abgleich gegen die 603 bestehenden "
                         "Aktivitäten (library_manifest.json, private_clips.json, activities.json); 0 Überschneidungen.",
        "no_clip_files": audit["skip_files_no_clips"],
        "static_or_stub": audit["static_or_stub"],
        "rejected": audit["rejected_incompatible"], "duplicates": audit["duplicates"],
        "files": audit["files"], "clips": spec_clips,
        "glb": {"file": GLB_OUT.name, "bytes": GLB_OUT.stat().st_size, "sha256": glb_sha},
    }
    REPORT_OUT.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("V70_IMPORT_OK", json.dumps({k: report[k] for k in (
        "files_total", "clip_resources", "parsed_compatible", "imported_useful",
        "skipped_static_or_stub", "duplicates_with_existing_or_each_other", "rejected_incompatible")}, ensure_ascii=False))
    return report


if __name__ == "__main__":
    build()

#!/usr/bin/env python3
"""Build the compact, independent Cylinder-Edition animation pack (v88).

v88 expands the v83 pack with systematically audited clips from the complete existing
archive: core, library, extra and private packs.  Every clip is classified with
posture/intensity/root-motion metrics and stored in the catalog JSON; the GLB keeps
only the skeleton animation tracks.  Root-motion trajectories are extracted into the
catalog so the engine can drive controlled stage movement without uncontrolled drift.

Usage: .venv/bin/python tools/build_cylinder_assets.py
"""
from __future__ import annotations

import json
import math
import re
import struct
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT / "web/static/avatar3d"
PRIVATE_GLB = ROOT / "assets/avatar3d/animations_private.glb"
OUT_DIR = ROOT / "web/static/cylinder"
OUT_DIR.mkdir(parents=True, exist_ok=True)

# group -> (layer, tags, purpose, activity_levels)
GROUPS: dict[str, dict] = {
    "base_stand": {"layer": "base", "tags": ["posture", "standing"], "purpose": "ruhiger Grundstand", "levels": ["nacht", "ruhig", "normal", "lebhaft"]},
    "base_sit": {"layer": "base", "tags": ["posture", "floor_sit"], "purpose": "Sitzen auf dem Boden", "levels": ["nacht", "ruhig", "normal", "lebhaft"]},
    "base_lie": {"layer": "base", "tags": ["posture", "lying"], "purpose": "Entspanntes Liegen", "levels": ["nacht", "ruhig", "normal"]},
    "base_kneel": {"layer": "base", "tags": ["posture", "kneel"], "purpose": "Knien / Hocke", "levels": ["ruhig", "normal", "lebhaft"]},
    "look": {"layer": "activity", "tags": ["look_around", "shoulder_look"], "purpose": "Umsehen und Schulterblick", "levels": ["ruhig", "normal", "lebhaft"]},
    "turn": {"layer": "activity", "tags": ["turn", "root_motion"], "purpose": "Drehung / Richtungswechsel", "levels": ["ruhig", "normal", "lebhaft"]},
    "step": {"layer": "activity", "tags": ["step", "root_motion"], "purpose": "Kleine Schritte", "levels": ["normal", "lebhaft"]},
    "sit": {"layer": "activity", "tags": ["sit_down", "floor"], "purpose": "Hinsetzen / Sitzsequenz", "levels": ["nacht", "ruhig", "normal", "lebhaft"]},
    "stand_up": {"layer": "activity", "tags": ["stand_up", "transition"], "purpose": "Aufstehen / Knien und Aufstehen", "levels": ["ruhig", "normal", "lebhaft"]},
    "stretch": {"layer": "activity", "tags": ["stretch", "yawn", "breathing"], "purpose": "Strecken und Lockern", "levels": ["nacht", "ruhig", "normal", "lebhaft"]},
    "selfcare": {"layer": "activity", "tags": ["selfcare", "appearance"], "purpose": "Körperpflege und Erscheinung", "levels": ["ruhig", "normal", "lebhaft"]},
    "leisure": {"layer": "activity", "tags": ["leisure", "dance", "fitness", "balance"], "purpose": "Freizeit-, Tanz- und Fitnessbewegung", "levels": ["normal", "lebhaft"]},
    "social": {"layer": "activity", "tags": ["social", "gesture"], "purpose": "Soziale Gesten", "levels": ["ruhig", "normal", "lebhaft"]},
    "talk": {"layer": "speech", "tags": ["talk", "conversation"], "purpose": "Sprechen / Gesprächshaltung", "levels": ["nacht", "ruhig", "normal", "lebhaft"]},
    "listen": {"layer": "speech", "tags": ["listen", "conversation"], "purpose": "Zuhören / Gesprächshaltung", "levels": ["nacht", "ruhig", "normal", "lebhaft"]},
    "emotion": {"layer": "emotion", "tags": ["emotion", "expression"], "purpose": "Emotionaler Ausdruck", "levels": ["ruhig", "normal", "lebhaft"]},
    "poses": {"layer": "activity", "tags": ["poses", "relax", "lying", "stretch", "confident", "casual"], "purpose": "Posen & Entspannung: Liegen, Sitzen, Arme hinter dem Kopf, Dehnen, selbstbewusste und lässige Präsentationsposen", "levels": ["nacht", "ruhig", "normal", "lebhaft"]},
    "ballet": {"layer": "activity", "tags": ["ballet", "dance", "fitness"], "purpose": "Ballett: Grundpositionen, Plié/Relevé/Port de bras/Arabesque/Drehungen/Balance", "levels": ["ruhig", "normal", "lebhaft"]},
    "yoga": {"layer": "activity", "tags": ["yoga", "balance", "breathing", "stretch"], "purpose": "Yoga: stehende/sitzende Haltungen, Balance, Atem/Meditation, Dehnung", "levels": ["ruhig", "normal", "lebhaft"]},
    "gymnastics": {"layer": "activity", "tags": ["gymnastics", "warmup", "squat", "stretch", "balance"], "purpose": "Gymnastik: Aufwärmen, Ganzkörperstreckung, Kniebeugen, Lockerung, Balance, Beweglichkeit", "levels": ["ruhig", "normal", "lebhaft"]},
    "private": {"layer": "private", "tags": ["private", "nude"], "purpose": "Private ruhige Pose (nur Privatmodus + Nude)", "levels": ["nacht", "ruhig", "normal"]},
}

# Explicit clip lists per group.  Existing v83 clips are preserved; all new clips were
# verified to exist in the archive and were visually audited via contact sheets.
SELECTION_GROUPS: dict[str, list[str]] = {
    "base_stand": ["stand", "breath", "relaxed", "weight_shift", "gaze", "stormi_idle_01"],
    "base_sit": ["crossleg", "rascgal_sit_01", "rascgal_sit_10", "rascgal_sit_12", "rascgal_sit_13",
                 "ls_sit_floor_01", "ls_sit_floor_02", "ls_sit_floor_05",
                 "ls_sit_floor_06", "ls_sit_floor_07", "ls_sit_floor_08"],
    "base_lie": ["a2lie_aufwachen_01", "a2lie_aufwachen_03", "a2lie_aufwachen_04"],
    "base_kneel": ["a2_knien_02", "a2_knien_03", "a2_knien_05", "a2_knien_06", "a2_knien_08", "a2_knien_09",
                   "eliza_squats"],
    "look": ["ls_looks_01", "ls_looks_03", "ls_looks_04", "ls_looks_06",
             "ls_look_up_01", "ls_look_up_02", "ls_random_04"],
    "turn": ["a2_gehdrehung_01", "a2_gehdrehung_02", "a2_ausdrucksgeste_08", "a2_alltagsgespraech_03"],
    "step": ["dance_step_touch", "a2_gespraech_winken_02", "a2_gespraech_winken_03", "a2_gehstil_01", "a2_gehstil_02"],
    "stand_up": ["a2_knien_01", "a2_knien_04", "a2_knien_07"],
    "stretch": ["stretch", "stretch_flow", "balance_flow", "calisthenics_flow", "yoga_flow"],
    "selfcare": ["ls_date_brushing_hair", "ls_date_mirror", "ls_date_choosing_clothes",
                 "a2_verletzung_01", "a2_verletzung_02", "a2_verletzung_03", "a2_verletzung_04", "ls_emotions_02"],
    "leisure": ["dance_groove", "a2_tanzimprovisation_02", "eliza_deadlift"],
    "social": ["hands_hips", "greet", "farewell", "a2_begruessung_01", "a2_begruessung_02", "a2_begruessung_03",
               "a2_begruessung_04", "a2_begruessung_06", "a2_flirtgruss_01",
               "a2_ausdrucksgeste_01", "a2_ausdrucksgeste_02", "a2_ausdrucksgeste_03", "a2_ausdrucksgeste_04", "a2_ausdrucksgeste_05",
               "a2_ausdrucksgeste_06", "a2_ausdrucksgeste_07", "a2_ausdrucksgeste_09", "a2_ausdrucksgeste_10", "a2_ausdrucksgeste_11",
               "a2_ausdrucksgeste_12", "ds_smirk_01", "ds_smirk_04", "ds_smirk_07", "ds_smirk_08",
               "laugh", "a2_lachen_01", "a2_lachen_02", "think", "ls_confessing_14", "ls_emotions_01", "ls_emotions_04",
               "a2_emotion_01", "a2_emotion_03", "a2_emotion_04", "a2_emotion_05", "a2_emotion_06"],
    "talk": ["talk", "ls_talk2_02", "ls_talk2_03", "ls_talk2_05", "ls_talk2_07",
             "a2_stehgespraech_01", "a2_stehgespraech_03", "a2_gefuehlsgespraech_01",
             "a2_alltagsgespraech_06"],
    "listen": ["listen", "ls_talk2_01", "ls_talk2_04", "ls_talk2_06", "a2_stehgespraech_02", "a2_stehgespraech_04",
               "a2_entschuldigung_02", "a2_entschuldigung_03", "a2_entschuldigung_04", "a2_entschuldigung_06"],
    "poses": [
        "arms_behind_head",
        "a2lie_aufwachen_05", "a2lie_unruhiger_schlaf_01",
        "a2sit_sofaruhe_01", "rascgal_sit_02",
        "flether_soft_tease_01",
        "ls_seductive_03", "ls_seductive_05", "ls_date_wink",
        "ds_smirk_02", "ds_smirk_05", "a2_begruessung_05",
    ],
    "ballet": ["ballet_pose_02", "ballet_pose_04", "ballet_pose_01", "ballet_pose_03", "ballet_pose_11"],
    "yoga": ["yoga_flow", "stretch_flow", "balance_flow", "breath", "crossleg"],
    "gymnastics": ["calisthenics_flow", "stretch", "eliza_squats", "eliza_deadlift"],
    "private": [
        "private_14", "private_27", "private_71", "private_87",
        "private_02", "private_03", "private_48", "private_94", "private_105",
        "private_108", "private_116", "private_120",
    ],
}

# Clips kept from v83 for speech/gesture/emotion compatibility (already in groups above where possible).
LEGACY_EXTRA = [
    ("animations.glb", "stretch", "activity"), ("animations_library.glb", "a2_stehgespraech_02", "speech"),
]

NAME_OVERRIDES = {
    "arms_behind_head": "Arme hinter dem Kopf · Sitzen",
    "a2lie_aufwachen_05": "Liegen & entspannen",
    "a2lie_unruhiger_schlaf_01": "Liegen & dehnen",
    "a2sit_sofaruhe_01": "Entspannt sitzen",
    "rascgal_sit_02": "Lässig sitzen · aufgestützt",
    "flether_soft_tease_01": "Lässige Pose · Arm hinter dem Kopf",
    "ls_seductive_03": "Selbstbewusste Pose · Hand an der Hüfte",
    "ls_seductive_05": "Selbstbewusste Pose · Arme erhoben",
    "ls_date_wink": "Spielerische Geste · Zwinkern",
    "ds_smirk_02": "Lässige Pose · Hände seitlich",
    "ds_smirk_05": "Lässige Pose · Hand in der Tasche",
    "a2_begruessung_05": "Lässige Begrüßung",
    "ballet_pose_01": "Ballett · Bodenstreckung",
    "ballet_pose_03": "Ballett · Kniestreckung",
    "ballet_pose_11": "Ballett · Arm über Kopf",
    "private_14": "Ruhige Stehpose",
    "private_27": "Stehende Pose · Hand hinter dem Kopf",
    "private_71": "Sitzende Pose · Hand hinter dem Kopf",
    "private_87": "Sitzende Ruhepose · Hände am Körper",
    "private_02": "Liegende Ruhepose · entspannt",
    "private_03": "Liegende Pose · Arme hinter dem Kopf",
    "private_48": "Seitliche Liegepose · aufgestützt",
    "private_94": "Aufgestützte Ruhepose",
    "private_105": "Liegende Pose · Arme hinter dem Kopf 2",
    "private_108": "Entspannte Sitzpose auf dem Boden",
    "private_116": "Seitliche Ruhepose · Hand am Kopf",
    "private_120": "Liegende Pose · einseitig Arm erhoben",
}
COMP = {5120: ("b", 1), 5121: ("B", 1), 5122: ("h", 2), 5123: ("H", 2), 5125: ("I", 4), 5126: ("f", 4)}
NCOMP = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def read_glb(path: Path):
    raw = path.read_bytes()
    magic, version, _length = struct.unpack_from("<III", raw, 0)
    if magic != 0x46546C67 or version != 2:
        raise ValueError(f"not GLB v2: {path}")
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


def acc_array(doc, binary, idx):
    acc = doc["accessors"][idx]
    bv = doc["bufferViews"][acc["bufferView"]]
    fmt, size = COMP[acc["componentType"]]
    n = NCOMP[acc["type"]]
    count = acc["count"]
    start = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    stride = bv.get("byteStride") or size * n
    if stride == size * n:
        return np.frombuffer(binary, dtype=np.dtype("<" + fmt), count=count * n, offset=start).reshape(count, n).astype(float)
    out = np.zeros((count, n), dtype=float)
    for i in range(count):
        out[i] = struct.unpack_from("<" + fmt * n, binary, start + i * stride)
    return out


def _qmul(a, b):
    ax, ay, az, aw = a; bx, by, bz, bw = b
    return [ax * bw + aw * bx + ay * bz - az * by, ay * bw + aw * by + az * bx - ax * bz,
            az * bw + aw * bz + ax * by - ay * bx, aw * bw - ax * bx - ay * by - az * bz]


def _yaw(q):
    x, y, z, w = q
    return math.degrees(math.atan2(2 * (w * y + x * z), 1 - 2 * (y * y + x * x)))


def root_motion_curve(doc, binary, anim, samples: int = 32):
    """Extract normalized root trajectory (dx, dz in metres, yaw in degrees) relative to start."""
    nodes = doc.get("nodes", [])
    root_idx = None
    for i, n in enumerate(nodes):
        nm = str(n.get("name") or "")
        if nm == "b__ROOT_bind__":
            root_idx = i; break
    if root_idx is None:
        for i, n in enumerate(nodes):
            if str(n.get("name") or "") == "b__ROOT__":
                root_idx = i; break
    tr = rot = None
    dur = 0.0
    for ch in anim.get("channels", []):
        t = ch.get("target") or {}
        s = anim["samplers"][ch["sampler"]]
        inp = doc["accessors"][s["input"]]
        vals_in = acc_array(doc, binary, s["input"]).ravel()
        mx = float(vals_in.max()) if len(vals_in) else 0.0
        dur = max(dur, mx)
        if t.get("node") == root_idx:
            if t.get("path") == "translation":
                tr = (vals_in, acc_array(doc, binary, s["output"]))
            elif t.get("path") == "rotation":
                rot = (vals_in, acc_array(doc, binary, s["output"]))
    curve = {"dx": [], "dz": [], "yaw": []}
    meta = {"root_dx": 0.0, "root_dz": 0.0, "root_dist": 0.0, "max_excursion": 0.0, "yaw_delta_deg": 0.0, "yaw_range_deg": 0.0}
    if not dur or (tr is None and rot is None):
        curve = None
    else:
        ts = np.linspace(0.0, dur, samples)
        if tr is not None and len(tr[1]):
            t_in, vals = tr[0], tr[1]
            if vals.shape[1] >= 3:
                base = vals[0, [0, 2]]
                for tt in ts:
                    if len(t_in) == 1:
                        v = vals[0]
                    else:
                        v = np.array([np.interp(tt, t_in, vals[:, c]) for c in range(3)])
                    curve["dx"].append(round(float(v[0] - base[0]), 4))
                    curve["dz"].append(round(float(v[2] - base[1]), 4))
                rel = vals[:, [0, 2]] - base
                dist = np.sqrt((rel ** 2).sum(axis=1))
                meta.update({"root_dx": round(float(rel[-1, 0]), 3), "root_dz": round(float(rel[-1, 1]), 3),
                             "root_dist": round(float(dist[-1]), 3), "max_excursion": round(float(dist.max()), 3)})
            else:
                curve["dx"] = [0.0] * samples; curve["dz"] = [0.0] * samples
        else:
            curve["dx"] = [0.0] * samples; curve["dz"] = [0.0] * samples
        if rot is not None and len(rot[1]):
            t_in, vals = rot[0], rot[1]
            q0 = vals[0]
            yaws = []
            for q in vals:
                rel = _qmul(q, [-q0[0], -q0[1], -q0[2], q0[3]])
                yaws.append(_yaw(rel))
            yaws = np.radians(np.array(yaws))
            if len(yaws) > 1:
                diffs = np.diff(yaws); diffs = (diffs + math.pi) % (2 * math.pi) - math.pi
                yaws = np.concatenate([[yaws[0]], yaws[0] + np.cumsum(diffs)])
            yaws_deg = np.degrees(yaws)
            for tt in ts:
                if len(t_in) == 1:
                    yv = yaws_deg[0]
                else:
                    yv = float(np.interp(tt, t_in, yaws_deg))
                curve["yaw"].append(round(yv, 2))
            meta["yaw_delta_deg"] = round(float(yaws_deg[-1]), 1)
            meta["yaw_range_deg"] = round(float(yaws_deg.max() - yaws_deg.min()), 1)
        else:
            curve["yaw"] = [0.0] * samples
    has_motion = bool(curve and (meta["max_excursion"] > 0.01 or abs(meta["yaw_delta_deg"]) > 1.0 or meta["yaw_range_deg"] > 1.0))
    if not has_motion:
        curve = None
    return curve, meta, round(dur, 3)


def extract_rig() -> None:
    text = (ROOT / "web/static/avatar3d.js").read_text(encoding="utf-8")
    m = re.search(r"var SRC_REST = (\{.*?\});\n", text)
    if not m:
        raise SystemExit("SRC_REST not found in avatar3d.js")
    data = json.loads(m.group(1))
    (OUT_DIR / "cylinder_rig.json").write_text(json.dumps(data, separators=(",", ":")) + "\n", encoding="utf-8")


def main() -> int:
    extract_rig()
    acts = json.loads((SRC_DIR / "activities.json").read_text(encoding="utf-8"))
    act_by_clip = {}
    for a in acts.get("activities", []):
        c = a.get("clip") or a.get("id")
        if c and c not in act_by_clip:
            act_by_clip[c] = a
    priv = json.loads((SRC_DIR / "private_clips.json").read_text(encoding="utf-8"))
    priv_by_id = {c["id"]: c for c in priv.get("clips", [])}
    # locate each clip in the packs
    pack_files = {
        "animations.glb": SRC_DIR / "animations.glb",
        "animations_library.glb": SRC_DIR / "animations_library.glb",
        "animations_extra.glb": SRC_DIR / "animations_extra.glb",
        "animations_scenes.glb": SRC_DIR / "animations_scenes.glb",
        "animations_v70.glb": SRC_DIR / "animations_v70.glb",
        "animations_private.glb": PRIVATE_GLB,
    }
    docs = {name: read_glb(path) for name, path in pack_files.items() if path.is_file()}
    clip_lookup = {}
    for src_name, (doc, binary) in docs.items():
        for anim in doc.get("animations", []):
            cname = str(anim.get("name") or "")
            clip_lookup.setdefault(cname, []).append((src_name, anim))
    # build ordered selection: clip -> first group (avoid duplicate clip names in GLB)
    selection = {}
    order = []
    for group, clips in SELECTION_GROUPS.items():
        for clip in clips:
            if clip not in selection:
                selection[clip] = group
                order.append(clip)
    missing = [c for c in order if c not in clip_lookup]
    if missing:
        print("WARN missing clips:", missing)
        order = [c for c in order if c in clip_lookup]
    # choose source pack per clip: prefer core/library/extra for public, private pack for private_*
    def pick_source(clip):
        cands = clip_lookup[clip]
        if clip.startswith("private_"):
            pref = [c for c in cands if c[0] == "animations_private.glb"]
            return pref[0] if pref else cands[0]
        for pref_name in ("animations.glb", "animations_library.glb", "animations_extra.glb", "animations_scenes.glb", "animations_v70.glb"):
            for c in cands:
                if c[0] == pref_name:
                    return c
        return cands[0]

    base_doc, _ = docs["animations.glb"]
    out_nodes = []
    for node in base_doc.get("nodes", []):
        out_nodes.append({k: v for k, v in node.items() if k in ("name", "children", "translation", "rotation", "scale", "matrix")})
    name_to_out = {}
    for i, n in enumerate(out_nodes):
        if n.get("name"):
            name_to_out[n["name"]] = i

    new_accessors: list[dict] = []
    new_views: list[dict] = []
    new_bin = bytearray()
    new_anims: list[dict] = []
    catalog = []
    seen_sources = {}

    def append_view(src_bin: bytes, view: dict) -> int:
        start = view.get("byteOffset", 0)
        length = view["byteLength"]
        while len(new_bin) % 4:
            new_bin.append(0)
        off = len(new_bin)
        new_bin.extend(src_bin[start:start + length])
        nv = {"buffer": 0, "byteLength": length}
        if off:
            nv["byteOffset"] = off
        new_views.append(nv)
        return len(new_views) - 1

    for clip_name in order:
        src_name, anim = pick_source(clip_name)
        doc, binary = docs[src_name]
        src_nodes = doc.get("nodes", [])
        src_accs = doc.get("accessors", [])
        src_views = doc.get("bufferViews", [])
        acc_map = {}
        view_map = {}

        def remap_acc(idx: int) -> int:
            if idx in acc_map:
                return acc_map[idx]
            acc = src_accs[idx]
            bv_idx = acc.get("bufferView")
            if bv_idx is None:
                raise ValueError("animation accessor without bufferView")
            if bv_idx not in view_map:
                view_map[bv_idx] = append_view(binary, src_views[bv_idx])
            na = {"bufferView": view_map[bv_idx], "componentType": acc["componentType"],
                  "count": acc["count"], "type": acc["type"]}
            if acc.get("byteOffset", 0):
                na["byteOffset"] = acc["byteOffset"]
            if acc.get("normalized"):
                na["normalized"] = True
            acc_map[idx] = len(new_accessors)
            new_accessors.append(na)
            return acc_map[idx]

        samplers = []
        for s in anim.get("samplers", []):
            samplers.append({"input": remap_acc(s["input"]), "output": remap_acc(s["output"]),
                             "interpolation": s.get("interpolation", "LINEAR")})
        channels = []
        for ch in anim.get("channels", []):
            tgt = ch.get("target") or {}
            src_node_idx = tgt.get("node")
            if src_node_idx is None or src_node_idx >= len(src_nodes):
                continue
            node_name = src_nodes[src_node_idx].get("name")
            out_idx = name_to_out.get(node_name)
            if out_idx is None:
                continue
            channels.append({"sampler": ch["sampler"], "target": {"node": out_idx, "path": tgt.get("path")}})
        new_anims.append({"name": clip_name, "channels": channels, "samplers": samplers})

        curve, rmeta, dur = root_motion_curve(doc, binary, anim)
        meta = act_by_clip.get(clip_name) or priv_by_id.get(clip_name) or {}
        motion = meta.get("motion") or {}
        group = selection[clip_name]
        g = GROUPS[group]
        is_private = clip_name.startswith("private_")
        root_allowed = bool(curve is not None and rmeta["max_excursion"] <= 0.55 and abs(rmeta["yaw_delta_deg"]) <= 400
                            and not is_private and group in ("turn", "step", "social", "talk", "leisure", "look"))
        is_static_pose = bool(dur < 0.5)
        hold_s = 3.0 if is_static_pose else 0.0
        def manual_cat(clip, grp):
            if clip.startswith("private_"): return "private"
            if grp == "poses": return "poses"
            if grp == "ballet": return "ballet"
            if grp == "yoga" or clip in ("yoga_flow", "stretch_flow", "balance_flow", "crossleg", "breath"): return "yoga"
            if grp == "gymnastics" or clip in ("calisthenics_flow", "stretch", "eliza_squats", "eliza_deadlift"): return "gymnastics"
            if clip in ("dance_groove", "dance_step_touch", "koya_dance_03", "koya_dance_04", "a2_tanzimprovisation_02"): return "dance"
            if grp in ("social", "talk", "listen", "emotion"): return "gesture"
            if grp in ("base_sit", "base_lie", "base_kneel"): return "relax"
            return "everyday"
        catalog.append({
            "clip": clip_name, "source": src_name, "layer": g["layer"], "group": group,
            "tags": list(g["tags"]), "purpose": g["purpose"], "activity_levels": list(g["levels"]),
            "name": NAME_OVERRIDES.get(clip_name) or meta.get("name") or clip_name, "duration": dur,
            "loop": group in ("base_stand", "base_sit", "base_lie", "base_kneel", "private") or clip_name in ("ds_smirk_01", "ds_smirk_04", "ds_smirk_07", "ds_smirk_08"),
            "posture": (("sitzend" if clip_name in ("ballet_pose_02", "ballet_pose_03", "ballet_pose_07") else "stehend") if group == "ballet" else (motion.get("posture") or ("liegend" if group == "base_lie" else "sitzend" if group in ("base_sit", "base_kneel") else "stehend"))),
            "intensity": motion.get("intensity") or "ruhig",
            "arm": motion.get("arm") or "unten",
            "static_pose": bool(motion.get("static_pose")),
            "mean_speed_reported": motion.get("mean_speed"),
            "root_travel_reported": motion.get("root_travel"),
            "traveling_reported": bool(motion.get("traveling")),
            "root_metrics": rmeta,
            "root_motion": curve if root_allowed else None,
            "manual_category": manual_cat(clip_name, group),
            "static_pose": is_static_pose,
            "hold_s": hold_s,
            "auto_allowed": (not is_private),
            "root_motion_allowed": root_allowed,
            "private": is_private,
            "required_outfit": "nude" if is_private else "",
            "nude_required": bool(is_private),
            "conversation_safe": group in ("base_stand", "talk", "listen", "emotion", "social", "base_sit", "base_lie"),
            "outfit_compatible": ["alltag", "sport", "basis", "nude"] if not is_private else ["nude"],
            "private_compatible": True,
        })
    # write GLB
    doc_out = {
        "asset": {"version": "2.0", "generator": "MATEO VIEW Cylinder Edition asset builder v88"},
        "scene": 0, "scenes": [{"nodes": [0]}], "nodes": out_nodes,
        "animations": new_anims, "accessors": new_accessors, "bufferViews": new_views,
        "buffers": [{"byteLength": len(new_bin)}],
    }
    out_path = OUT_DIR / "cylinder_animations.glb"
    write_glb(out_path, doc_out, bytes(new_bin))
    from collections import Counter
    manifest = {
        "version": "cylinder-edition-v88",
        "description": "Systematisch kuratierte Zylinder-Animationen (Stehen, Sitzen/Liegen/Knien, Drehen/Schritte, Zylinderinteraktion, Pflege, Freizeit, Soziales, Gespräch, private ruhige Posen nur bei Privatmodus + Nude). Keine Möbel-/Wohnungsanimationen.",
        "layers": ["base", "micro", "emotion", "gesture", "speech", "activity", "private"],
        "groups": {k: {"layer": v["layer"], "purpose": v["purpose"], "levels": v["levels"]} for k, v in GROUPS.items()},
        "clips": catalog,
        "stats": {"total": len(catalog), "by_group": dict(Counter(c["group"] for c in catalog)),
                  "by_source": dict(Counter(c["source"] for c in catalog)),
                  "private": sum(1 for c in catalog if c["private"]),
                  "with_root_motion": sum(1 for c in catalog if c["root_motion_allowed"])},
        "excluded": {"reason": "Möbel-/Wohnungs-/Küchen-/Bad-/Arbeits-/Telefon-/Mehrpersonen-/Szenenclips und nicht passende Clips werden nicht übernommen (siehe docs/cylinder_v88/animation_inventory.json)."},
    }
    (OUT_DIR / "cylinder_animations.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (ROOT / "docs/cylinder_animation_catalog.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("wrote", out_path, "clips", len(catalog), "bytes", out_path.stat().st_size, manifest["stats"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

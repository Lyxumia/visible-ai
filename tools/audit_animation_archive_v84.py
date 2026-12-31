#!/usr/bin/env python3
"""v84: systematic inventory of the complete existing animation archive.

Scans all animation GLBs (animations, library, extra, scenes, v70, private), reads
activities metadata and computes actual root-motion metrics (forward/lateral travel,
yaw delta, max horizontal excursion, duration). Writes docs/cylinder_v84/animation_inventory.json
with a suitability classification for the cylinder stage; no files are modified.
"""
from __future__ import annotations

import json
import math
import struct
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
PACKS = [
    ("animations.glb", ROOT / "web/static/avatar3d/animations.glb", "core"),
    ("animations_library.glb", ROOT / "web/static/avatar3d/animations_library.glb", "library"),
    ("animations_extra.glb", ROOT / "web/static/avatar3d/animations_extra.glb", "extra"),
    ("animations_scenes.glb", ROOT / "web/static/avatar3d/animations_scenes.glb", "scenes"),
    ("animations_v70.glb", ROOT / "web/static/avatar3d/animations_v70.glb", "v70"),
    ("animations_private.glb", ROOT / "assets/avatar3d/animations_private.glb", "private"),
]
COMP = {5120: ("b", 1), 5121: ("B", 1), 5122: ("h", 2), 5123: ("H", 2), 5125: ("I", 4), 5126: ("f", 4)}
NCOMP = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def read_glb(path: Path):
    raw = path.read_bytes()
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
    fmt, size = COMP[acc["componentType"]]
    n = NCOMP[acc["type"]]
    count = acc["count"]
    start = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    stride = bv.get("byteStride") or size * n
    dt = np.dtype("<" + fmt)
    if stride == size * n:
        return np.frombuffer(binary, dtype=dt, count=count * n, offset=start).reshape(count, n).astype(float)
    out = np.zeros((count, n), dtype=float)
    for i in range(count):
        out[i] = struct.unpack_from("<" + fmt * n, binary, start + i * stride)
    return out


def quat_yaw(q):
    # relative yaw around Y for a unit quaternion (x,y,z,w)
    x, y, z, w = q
    return math.degrees(math.atan2(2 * (w * y + x * z), 1 - 2 * (y * y + x * x)))


def qmul(a, b):
    ax, ay, az, aw = a; bx, by, bz, bw = b
    return [ax * bw + aw * bx + ay * bz - az * by, ay * bw + aw * by + az * bx - ax * bz,
            az * bw + aw * bz + ax * by - ay * bx, aw * bw - ax * bx - ay * by - az * bz]


def qinv(q):
    return [-q[0], -q[1], -q[2], q[3]]


def root_metrics(doc, binary, anim):
    nodes = doc.get("nodes", [])
    root_idx = None
    for i, n in enumerate(nodes):
        nm = str(n.get("name") or "")
        if nm in ("b__ROOT_bind__", "b__ROOT__"):
            root_idx = i
            if nm == "b__ROOT_bind__":
                break
    tr = rot = None
    dur = 0.0
    for ch in anim.get("channels", []):
        t = ch.get("target") or {}
        s = anim["samplers"][ch["sampler"]]
        inp = doc["accessors"][s["input"]]
        try:
            mx = float((inp.get("max") or [0])[0])
        except Exception:
            mx = 0.0
        if mx <= 0:
            vals = accessor(doc, binary, s["input"]).ravel()
            mx = float(vals.max()) if len(vals) else 0.0
        dur = max(dur, mx)
        if t.get("node") == root_idx:
            if t.get("path") == "translation":
                tr = (accessor(doc, binary, s["input"]).ravel(), accessor(doc, binary, s["output"]))
            elif t.get("path") == "rotation":
                rot = (accessor(doc, binary, s["input"]).ravel(), accessor(doc, binary, s["output"]))
    out = {"root_dx": 0.0, "root_dz": 0.0, "root_dist": 0.0, "max_excursion": 0.0, "yaw_delta_deg": 0.0, "yaw_range_deg": 0.0, "root_y_range": 0.0}
    if tr is not None and len(tr[1]):
        vals = tr[1]
        if vals.shape[1] >= 3:
            base = vals[0, [0, 2]]
            rel = vals[:, [0, 2]] - base
            dist = np.sqrt((rel ** 2).sum(axis=1))
            out["root_dx"] = round(float(rel[-1, 0]), 3)
            out["root_dz"] = round(float(rel[-1, 1]), 3)
            out["root_dist"] = round(float(dist[-1]), 3)
            out["max_excursion"] = round(float(dist.max()), 3)
            out["root_y_range"] = round(float(vals[:, 1].max() - vals[:, 1].min()), 3)
    if rot is not None and len(rot[1]):
        vals = rot[1]
        q0 = vals[0]
        yaws = []
        for q in vals:
            rel = qmul(q, qinv(q0))
            yaws.append(quat_yaw(rel))
        # unwrap for range
        yaws = np.array(yaws)
        if len(yaws) > 1:
            diffs = np.diff(yaws); diffs = (diffs + 180) % 360 - 180; unwrapped = np.concatenate([[yaws[0]], yaws[0] + np.cumsum(diffs)])
            out["yaw_delta_deg"] = round(float(unwrapped[-1]), 1)
            out["yaw_range_deg"] = round(float(unwrapped.max() - unwrapped.min()), 1)
    out["duration"] = round(dur, 3)
    return out


def classify(rec):
    name = rec["clip"].lower(); cat = (rec.get("category") or "").lower(); section = (rec.get("section") or "").lower()
    posture = (rec.get("posture") or "").lower(); tags = set(rec.get("category_tags") or [])
    reasons = []
    if rec["pack"] == "private":
        if rec.get("required_outfit") != "nude" or not rec.get("nude_required"):
            reasons.append("private_without_nude_gate")
        return reasons
    # Excluded: furniture/prop/room/kitchen/bath/work/phone/pair/scene-specific.
    bad_tokens = ("kueche", "kitchen", "k70_", "bath", "shower", "sauna", "toilet", "bed_", "_bed", "bett", "sofa",
                  "chair", "stuhl", "desk", "tisch", "laptop", "pc_", "computer", "cook", "cut_", "mix_", "dishes",
                  "clean", "tea_pour", "tea_sip", "apple", "bowl", "cereal", "eat_", "drink", "tray", "sweep", "wash",
                  "bathtub", "shave", "phone", "handy", "telefon", "anruf", "ouija", "spaziergang", "laufstrecke",
                  "laufstil", "sportstunde", "actionsprung", "paar", "dialog_zwei", "gemeinsam", "unwanted",
                  "heart_attack", "forehead_kiss", "date_bathtub", "date_shaving", "date_leg", "date_choosing",
                  "need_shave", "workout", "getready", "island", "jump_object", "skip", "stomp_walk",
                  "step_down_walk", "sad_walk", "tray_walk", "wash_talk")
    if any(tok in name for tok in bad_tokens):
        reasons.append("furniture_prop_or_scene_specific")
    if rec["pack"] == "v70":
        reasons.append("kitchen_prop_pack")
    if rec["pack"] == "scenes":
        reasons.append("scene_prop_pack")
    if "paar" in name or "zwei" in name or "dialog" in name:
        reasons.append("multi_person")
    if "gehen" in name or "geh" in name or "walk" in name or "lauf" in name or "spazier" in name or "strecke" in name:
        if rec["max_excursion"] > 0.55 or rec["root_dist"] > 0.55:
            reasons.append("travel_too_large")
    if rec["max_excursion"] > 1.2:
        reasons.append("excursion_gt_1_2m")
    if posture in ("liegend", "sitzend") and "ls_sit_chair" in name:
        reasons.append("chair_sitting")
    if rec["pack"] == "extra" and ("dance" in name or "koya" in name or "ks_" in name):
        if rec["duration"] > 35:
            reasons.append("too_long_dance")
    if rec["pack"] == "extra" and "sit" in name:
        # extra sit clips may rely on furniture/poses; audited separately
        pass
    if rec["duration"] > 45:
        reasons.append("too_long")
    if rec["duration"] < 0.6:
        reasons.append("too_short")
    return reasons


def main() -> int:
    acts = json.loads((ROOT / "web/static/avatar3d/activities.json").read_text(encoding="utf-8"))
    act_by_clip = {}
    for a in acts.get("activities", []):
        c = a.get("clip") or a.get("id")
        if c and c not in act_by_clip:
            act_by_clip[c] = a
    priv = json.loads((ROOT / "web/static/avatar3d/private_clips.json").read_text(encoding="utf-8"))
    priv_by_id = {c["id"]: c for c in priv.get("clips", [])}
    records = []
    for fname, path, pack in PACKS:
        if not path.is_file():
            print("missing", path); continue
        doc, binary = read_glb(path)
        for anim in doc.get("animations", []):
            cname = str(anim.get("name") or "")
            meta = act_by_clip.get(cname) or priv_by_id.get(cname) or {}
            motion = meta.get("motion") or {}
            rec = {
                "clip": cname, "pack": pack, "source": fname,
                "name": meta.get("name") or cname,
                "category": meta.get("category") or ("nude" if pack == "private" else ""),
                "section": meta.get("section") or ("private" if pack == "private" else ""),
                "private": bool(meta.get("private")) or pack == "private",
                "required_outfit": meta.get("required_outfit") or ("nude" if pack == "private" else ""),
                "nude_required": bool(meta.get("nude_required")) if pack == "private" else False,
                "category_tags": meta.get("category_tags") or [],
                "posture": motion.get("posture") or "",
                "intensity": motion.get("intensity") or "",
                "arm": motion.get("arm") or "",
                "static_pose": bool(motion.get("static_pose")),
                "mean_speed": motion.get("mean_speed"),
                "root_travel_meta": motion.get("root_travel"),
                "traveling_meta": bool(motion.get("traveling")),
            }
            rec.update(root_metrics(doc, binary, anim))
            rec["excluded_reasons"] = classify(rec)
            rec["suitable"] = len(rec["excluded_reasons"]) == 0
            records.append(rec)
    # classification groups
    by_pack = Counter(r["pack"] for r in records)
    by_posture = Counter(r["posture"] or "?" for r in records)
    by_cat = Counter(r["category"] or "?" for r in records)
    suitable = [r for r in records if r["suitable"]]
    out = {
        "version": "v84",
        "method": "GLB inspection of all animation packs (core, library, extra, scenes, v70, private) + activities.json/private_clips.json metadata + actual root-bone translation/yaw metrics. Suitability is a technical pre-filter; final visual audit is documented separately.",
        "total_clips": len(records), "by_pack": dict(by_pack), "by_posture": dict(by_posture), "by_category": dict(by_cat),
        "suitable_count": len(suitable),
        "fields": ["pack", "source", "clip", "name", "category", "section", "posture", "intensity", "arm", "static_pose",
                   "duration", "root_dx", "root_dz", "root_dist", "max_excursion", "yaw_delta_deg", "yaw_range_deg",
                   "root_y_range", "root_travel_meta", "mean_speed", "traveling_meta", "private", "required_outfit",
                   "nude_required", "category_tags", "suitable", "excluded_reasons"],
        "clips": records,
    }
    p = ROOT / "docs/cylinder_v84/animation_inventory.json"; p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("total", len(records), "suitable", len(suitable), "packs", dict(by_pack))
    print("postures", dict(by_posture))
    print("cats", dict(by_cat))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

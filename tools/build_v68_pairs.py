"""v68 spatial/anatomical correction of the 60 curated shared pair activities.

Reads the genuine complementary pair catalogue and the real animation GLBs,
evaluates skeleton contact/gap metrics per pair and writes per-pair tuning,
family/contact intent, binding NUDE metadata pass-through and runtime IK
contact plans.  No GLB or animation resource is modified.

Run:
    .venv/bin/python tools/build_v68_pairs.py
or automatically from tools/build_v67_library.py.
"""
from __future__ import annotations

import json
import math
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from motion_analyze_v67 import load_glb, Skeleton  # noqa: E402

WEB = ROOT / "web/static/avatar3d"
PAIR_FILE = WEB / "pair_animations.json"
ACT_FILE = WEB / "activities.json"
REPORT_FILE = ROOT / "docs/v68_pair_spatial_report.json"

GLB_FILES = {
    "animations": WEB / "animations.glb",
    "animations_extra": WEB / "animations_extra.glb",
    "animations_library": WEB / "animations_library.glb",
    "animations_scenes": WEB / "animations_scenes.glb",
    "animations_private": ROOT / "assets/avatar3d/animations_private.glb",
}

POINTS = ["pelvis", "head", "spine", "chest", "neck", "hand_l", "hand_r",
          "upper_l", "upper_r", "elbow_l", "elbow_r", "knee_l", "knee_r",
          "foot_l", "foot_r", "toe_l", "toe_r"]
BONES = {
    "pelvis": "b__Pelvis__", "head": "b__Head__", "spine": "b__Spine1__",
    "chest": "b__Spine2__", "neck": "b__Neck__", "hand_l": "b__L_Hand__", "hand_r": "b__R_Hand__",
    "upper_l": "b__L_UpperArm__", "upper_r": "b__R_UpperArm__",
    "elbow_l": "b__L_Forearm__", "elbow_r": "b__R_Forearm__",
    "knee_l": "b__L_Calf__", "knee_r": "b__R_Calf__",
    "foot_l": "b__L_Foot__", "foot_r": "b__R_Foot__",
    "toe_l": "b__L_Toe__", "toe_r": "b__R_Toe__",
}
IDX = {k: i for i, k in enumerate(POINTS)}
RAD = {
    "pelvis": 0.155, "head": 0.11, "spine": 0.16, "chest": 0.17, "neck": 0.09,
    "hand_l": 0.06, "hand_r": 0.06, "upper_l": 0.115, "upper_r": 0.115,
    "elbow_l": 0.08, "elbow_r": 0.08, "knee_l": 0.09, "knee_r": 0.09,
    "foot_l": 0.08, "foot_r": 0.08, "toe_l": 0.06, "toe_r": 0.06,
}
RADV = np.array([RAD[k] for k in POINTS])
HANDS = [IDX["hand_l"], IDX["hand_r"]]
CORE = [IDX["pelvis"], IDX["spine"], IDX["chest"], IDX["head"]]  # torso/head core
LEG = [IDX["knee_l"], IDX["knee_r"], IDX["foot_l"], IDX["foot_r"], IDX["toe_l"], IDX["toe_r"]]
TORSO = [IDX[k] for k in ("pelvis", "spine", "chest")]
SHOULDER = [IDX[k] for k in ("upper_l", "upper_r", "neck")]
UPPER = TORSO + SHOULDER
HEAD = [IDX["head"]]

_DOCS: dict[str, tuple[dict, bytes]] = {}
_CLIP_INDEX: dict[str, tuple[str, dict, bytes, dict]] = {}
_CLIP_CACHE: dict[str, dict[str, Any]] = {}


def _load_index() -> None:
    if _CLIP_INDEX:
        return
    for gname, path in GLB_FILES.items():
        if not path.is_file():
            continue
        doc, binc = load_glb(path)
        _DOCS[gname] = (doc, binc)
        for anim in doc.get("animations", []):
            name = anim.get("name")
            if name and name not in _CLIP_INDEX:
                _CLIP_INDEX[name] = (gname, doc, binc, anim)


def clip_frames(name: str, samples: int = 21) -> dict[str, Any]:
    if name in _CLIP_CACHE:
        return _CLIP_CACHE[name]
    _load_index()
    if name not in _CLIP_INDEX:
        raise KeyError(f"Animation clip not found in GLBs: {name}")
    gname, doc, binc, anim = _CLIP_INDEX[name]
    sk = Skeleton(doc, binc, anim)
    wanted = {k: sk.bone_index[v] for k, v in BONES.items() if v in sk.bone_index}
    dur = max(0.05, float(sk.max_time or 0.0))
    times = np.linspace(0.0, dur, samples)
    frames = [sk.solve(float(t), wanted) for t in times]
    # Floor-align per clip using feet/toes (lowest point) and center pelvis x/z per frame
    # (matching the client's in-place root lock in _groundPose).
    foot_keys = [k for k in ("foot_l", "foot_r", "toe_l", "toe_r") if k in frames[0]]
    floor = min(float(f[k][1]) for f in frames for k in (foot_keys or ["pelvis"]))
    arr = np.full((len(frames), len(POINTS), 3), np.nan, dtype=float)
    for i, f in enumerate(frames):
        pel = np.asarray(f["pelvis"], float)
        for k in POINTS:
            if k in f:
                v = np.asarray(f[k], float) - pel
                v[1] = float(f[k][1]) - floor
                arr[i, IDX[k]] = v
        # floor height relative to pelvis; pelvis height is stored in y
    # Facing yaw: toe-foot authoring orientation in general; for a few seated
    # poses whose legs are swept sideways while the torso faces forward, the
    # shoulder line is the reliable torso orientation (explicit clip evidence).
    toe_dirs, sh_dirs = [], []
    for f in frames:
        if "toe_l" in f and "foot_l" in f and "toe_r" in f and "foot_r" in f:
            v = (np.asarray(f["toe_l"]) - np.asarray(f["foot_l"]) + np.asarray(f["toe_r"]) - np.asarray(f["foot_r"])) / 2.0
            v = np.array([v[0], 0.0, v[2]])
            if np.linalg.norm(v) > 1e-4:
                toe_dirs.append(v / np.linalg.norm(v))
        if "upper_l" in f and "upper_r" in f:
            v = np.asarray(f["upper_l"]) - np.asarray(f["upper_r"])
            v = np.array([-v[2], 0.0, v[0]])
            if np.linalg.norm(v) > 1e-4:
                sh_dirs.append(v / np.linalg.norm(v))
    use_shoulder = name in ("ls_sit_floor_03", "ls_sit_floor_04")
    dirs = sh_dirs if (use_shoulder and sh_dirs) else (toe_dirs or sh_dirs)
    if dirs:
        d = np.mean(dirs, axis=0)
        fwd = d / np.linalg.norm(d) if np.linalg.norm(d) > 1e-4 else np.array([0.0, 0.0, 1.0])
    else:
        fwd = np.array([0.0, 0.0, 1.0])
    out = {"name": name, "duration": dur, "arr": arr, "facing_yaw": math.atan2(float(fwd[0]), float(fwd[2]))}
    _CLIP_CACHE[name] = out
    return out


def _transform(arr: np.ndarray, x: float, z: float, yaw: float) -> np.ndarray:
    c, s = math.cos(yaw), math.sin(yaw)
    out = arr.copy()
    out[:, :, 0] = arr[:, :, 0] * c + arr[:, :, 2] * s + x
    out[:, :, 2] = -arr[:, :, 0] * s + arr[:, :, 2] * c + z
    return out


def _intent(pair: dict) -> tuple[str, dict]:
    pid = pair["id"]
    placement = pair.get("placement", "")
    if pid in ("pair_forehead_kiss_01", "pair_forehead_kiss_02"):
        return "embrace", {"mode": "facing"}
    if pid in ("pair_forehead_kiss_03", "pair_forehead_kiss_04"):
        return "kiss", {"mode": "facing"}
    if pid == "pair_confessing_01":
        return "embrace", {"mode": "side", "side": "swap"}
    if pid == "pair_confessing_02":
        return "kiss", {"mode": "side", "side": "swap", "contacts": [{"actor": "a", "target": "b", "region": "head"}]}
    if pid == "pair_confessing_03":
        return "hand_face", {"mode": "side", "side": "swap", "contacts": [{"actor": "a", "target": "b", "region": "head"}]}
    if pid == "pair_confessing_04":
        return "hand_face", {"mode": "side", "side": "normal", "contacts": [{"actor": "b", "target": "a", "region": "head"}]}
    if pid == "pair_trost_01":
        return "comfort", {"mode": "side", "side": "swap", "contacts": [
            {"actor": "a", "target": "b", "region": "shoulder"},
            {"actor": "b", "target": "b", "region": "self_chest"}]}
    if pid == "pair_trost_02":
        return "comfort", {"mode": "side", "side": "normal", "contacts": [
            {"actor": "b", "target": "a", "region": "shoulder"},
            {"actor": "a", "target": "a", "region": "self_chest"}]}
    if placement == "bed_pair":
        return "bed", {}
    if placement == "face_pair":
        return "greeting", {}
    if pair.get("kind") == "couple" and placement == "standing_pair":
        return "close_dialog", {}
    return "dialog", {}


REGION_IDX = {
    "torso": TORSO, "upper": UPPER, "shoulder": SHOULDER, "head": HEAD,
    "self_chest": [IDX["chest"], IDX["spine"], IDX["neck"]],
    "self_head": [IDX["head"], IDX["neck"]],
}


def _metrics(pair: dict, xA: float, zA: float, faceA: float, xB: float, zB: float, faceB: float) -> dict[str, Any]:
    aa = clip_frames(pair["roles"]["a"]["clip"])
    ab = clip_frames(pair["roles"]["b"]["clip"])
    A = _transform(aa["arr"], xA, zA, faceA - aa["facing_yaw"])
    B = _transform(ab["arr"], xB, zB, faceB - ab["facing_yaw"])
    diff = A[:, :, None, :] - B[:, None, :, :]
    D = np.linalg.norm(diff, axis=-1)
    radsum = RADV[:, None] + RADV[None, :]
    pen = np.maximum(0.0, radsum[None, :, :] - D)
    core_idx = CORE + LEG
    core_pen = pen[:, core_idx, :][:, :, core_idx].max(axis=(1, 2))
    head_pen = pen[:, IDX["head"], IDX["head"]]
    # hand surface gaps (negative = overlap)
    def hand_gap(actor: str, target_actor: str, region: str) -> tuple[np.ndarray, list[tuple[str, str, float]]]:
        X, Y = (A, B) if actor == "a" else (B, A)
        if target_actor == actor:
            Y = X
        idxs = REGION_IDX[region]
        red = np.array([RAD[POINTS[i]] for i in idxs])
        # distances from both hands to each target point [frames, 2, targets]
        d = D if actor != target_actor else np.linalg.norm(X[:, HANDS][:, :, None, :] - X[:, idxs][:, None, :, :], axis=-1)
        if actor != target_actor and actor == "b":
            # D is A x B; for B hands to A targets we need D transposed indexing
            d = np.linalg.norm(X[:, HANDS][:, :, None, :] - Y[:, idxs][:, None, :, :], axis=-1)
        elif actor != target_actor:
            d = np.linalg.norm(X[:, HANDS][:, :, None, :] - Y[:, idxs][:, None, :, :], axis=-1)
        gap = d - (RADV[HANDS][None, :, None] + red[None, None, :])
        # best (minimum gap) over target points per hand/frame
        g = gap.min(axis=2)  # [frames, 2]
        return g, [(POINTS[i], POINTS[i], float(RAD[POINTS[i]])) for i in idxs]
    return {"A": A, "B": B, "D": D, "core_pen": core_pen, "head_pen": head_pen,
            "pelvis_dist": D[:, IDX["pelvis"], IDX["pelvis"]],
            "chest_dist": D[:, IDX["chest"], IDX["chest"]],
            "head_dist": D[:, IDX["head"], IDX["head"]],
            "hand_gap": hand_gap}


def _face_to_partner(xA: float, zA: float, xB: float, zB: float) -> float:
    return math.atan2(xB - xA, zB - zA)


def _norm_angle(a: float) -> float:
    return (a + math.pi) % (2 * math.pi) - math.pi


def _layout(pair: dict, intent: str, meta: dict, sep: float, fa: float, fb: float, za: float = 0.0, zb: float = 0.0) -> dict:
    side = meta.get("side", "normal")
    if side == "swap":
        xA, xB = +sep / 2, -sep / 2
    else:
        xA, xB = -sep / 2, +sep / 2
    return {"a": {"x": round(xA, 3), "z": round(za, 3), "yaw": round(_norm_angle(fa - clip_frames(pair["roles"]["a"]["clip"])["facing_yaw"]), 4)},
            "b": {"x": round(xB, 3), "z": round(zb, 3), "yaw": round(_norm_angle(fb - clip_frames(pair["roles"]["b"]["clip"])["facing_yaw"]), 4)},
            "_world": {"a": (xA, za, fa), "b": (xB, zb, fb)}, "sep": sep}


def _scan_dialog(pair: dict, intent: str) -> dict:
    placement = pair.get("placement", "")
    if placement == "sofa_pair":
        fa, fb = 0.28, -0.28
    elif placement == "standing_pair":
        fa, fb = (0.90, -0.90) if intent == "close_dialog" else (1.00, -1.00)
    elif placement == "floor_pair":
        fa, fb = 1.02, -1.02
    elif placement == "face_pair":
        fa, fb = 1.05, -1.05
    elif placement == "bed_pair":
        # Keep the authored lying orientation: zero pair yaw so the two bodies
        # lie parallel side by side without turning into the bed frame.
        fa = clip_frames(pair["roles"]["a"]["clip"])["facing_yaw"]
        fb = clip_frames(pair["roles"]["b"]["clip"])["facing_yaw"]
    else:
        fa, fb = 0.25, -0.25
    target_sep = 0.86 if placement in ("sofa_pair", "floor_pair") else 0.90
    if intent == "close_dialog":
        target_sep = 0.84
    best = None
    for sep in np.round(np.arange(0.78, 1.20, 0.02), 3):
        lay = _layout(pair, intent, {}, float(sep), fa, fb)
        wx = lay["_world"]
        m = _metrics(pair, wx["a"][0], wx["a"][1], wx["a"][2], wx["b"][0], wx["b"][1], wx["b"][2])
        # hand penetration into partner core / head
        hp = m["hand_gap"]
        gap_up_a, _ = hp("a", "b", "upper"); gap_up_b, _ = hp("b", "a", "upper")
        gap_hd_a, _ = hp("a", "b", "head"); gap_hd_b, _ = hp("b", "a", "head")
        hand_pen = max(0.0, -float(min(gap_up_a.min(), gap_up_b.min(), gap_hd_a.min(), gap_hd_b.min())) - 0.025)
        core = float(m["core_pen"].max())
        loss = max(0.0, float(sep) - 0.95) ** 2 * 4.0 + max(0.0, 0.82 - float(sep)) ** 2 * 2.0
        loss += max(0.0, core - 0.010) ** 2 * 6000 + max(0.0, core - 0.025) ** 2 * 4000
        loss += hand_pen ** 2 * 1000
        # avoid overly wide stance if a closer safe option exists
        loss += ((float(sep) - target_sep) / 0.30) ** 2 * 0.4
        if best is None or loss < best[0]:
            best = (loss, sep, m)
    assert best is not None
    loss, sep, m = best
    lay = _layout(pair, intent, {}, float(sep), fa, fb)
    return lay


def _scan_contact(pair: dict, intent: str, meta: dict) -> dict:
    # Determine natural center orientation candidates from placement/mode.
    pid = pair["id"]
    if meta.get("mode") == "facing":
        # A at left faces +x (dir to B); B at right faces -x
        cand = [(math.pi / 2, -math.pi / 2)]
        seps = np.round(np.arange(0.32, 0.42, 0.01), 3)
        if intent == "kiss":
            seps = np.round(np.arange(0.32, 0.37, 0.01), 3)
    elif meta.get("mode") == "side":
        if meta.get("side") == "swap":
            # primary A at right facing camera (slightly left), companion B at left facing camera (slightly right)
            cand = [(-0.10, 0.10), (-0.16, 0.10), (-0.20, 0.12), (-0.16, 0.06), (-0.22, 0.22), (-0.05, 0.12), (-0.12, 0.24)]
        else:
            cand = [(0.10, -0.10), (0.12, -0.16), (0.12, -0.20), (0.06, -0.16), (0.22, -0.22), (0.05, -0.12)]
        sep_lo, sep_hi = 0.42, 0.56
        if pid == "pair_confessing_01":
            sep_lo, sep_hi = 0.44, 0.52
        elif pid == "pair_trost_01":
            sep_lo, sep_hi = 0.38, 0.50
        elif pid == "pair_trost_02":
            sep_lo, sep_hi = 0.50, 0.64
        seps = np.round(np.arange(sep_lo, sep_hi + 0.001, 0.02), 3)
    else:
        cand = [(0.1, -0.1)]
        seps = np.round(np.arange(0.4, 0.7, 0.02), 3)

    contacts = meta.get("contacts")
    if contacts is None:
        if intent == "embrace" or intent == "kiss":
            if meta.get("mode") == "facing":
                if intent == "embrace":
                    contacts = [{"actor": "a", "target": "b", "region": "upper"},
                                {"actor": "b", "target": "a", "region": "upper"}]
                else:
                    contacts = [{"actor": "a", "target": "b", "region": "torso"},
                                {"actor": "b", "target": "a", "region": "upper"}]
            else:
                contacts = [{"actor": "a", "target": "b", "region": "upper"},
                            {"actor": "b", "target": "a", "region": "upper"}]
    best = None
    for fa, fb in cand:
        for sep in seps:
            lay = _layout(pair, intent, meta, float(sep), fa, fb)
            wx = lay["_world"]
            m = _metrics(pair, wx["a"][0], wx["a"][1], wx["a"][2], wx["b"][0], wx["b"][1], wx["b"][2])
            core = float(m["core_pen"].max())
            loss = max(0.0, core - 0.012) ** 2 * 2000
            loss += max(0.0, float(m["head_pen"].max()) - 0.0) ** 2 * 2500
            hp = m["hand_gap"]
            if contacts:
                for c in contacts:
                    g, _ = hp(c["actor"], c["target"], c["region"])
                    best_per_frame = g.min(axis=1)
                    mean_g = float(np.mean(best_per_frame))
                    # surface contact target: mean 0.0..0.035
                    loss += max(0.0, mean_g - 0.035) ** 2 * 500
                    # hand capsules are approximate: allow up to ~6 cm surface compression for hugs
                    loss += max(0.0, -0.07 - float(best_per_frame.min())) ** 2 * 500
                    # penalize frames where contact is far
                    far = np.maximum(0.0, best_per_frame - 0.08)
                    loss += float(np.mean(far ** 2)) * 250
            # body distance sanity for embrace/kiss
            if intent in ("embrace", "kiss"):
                pd = float(np.mean(m["pelvis_dist"])); hd = float(np.mean(m["head_dist"]))
                if meta.get("mode") == "side":
                    ideal = 0.49 if pid == "pair_confessing_01" else (0.46 if pid in ("pair_confessing_02", "pair_confessing_03", "pair_confessing_04") else (0.44 if pid == "pair_trost_01" else 0.56))
                    loss += float(sep - ideal) ** 2 * 18
                if meta.get("mode") == "facing":
                    loss += max(0.0, 0.32 - pd) ** 2 * 900 + max(0.0, pd - 0.44) ** 2 * 250
                    loss += max(0.0, 0.28 - hd) ** 2 * 300 + max(0.0, hd - 0.44) ** 2 * 250
                else:
                    loss += max(0.0, 0.38 - pd) ** 2 * 900 + max(0.0, pd - 0.58) ** 2 * 200
                    loss += max(0.0, 0.20 - hd) ** 2 * 400 + max(0.0, hd - 0.46) ** 2 * 200
                # favor symmetric/natural alignment
                if meta.get("mode") == "side":
                    loss += (abs(fa) ** 2 + abs(fb) ** 2) * 1.2
            if intent == "hand_face":
                hd = float(np.mean(m["head_dist"]))
                loss += max(0.0, hd - 0.50) ** 2 * 180 + max(0.0, 0.24 - hd) ** 2 * 200
                # keep the reaching actor's torso facing roughly toward partner (not backward)
                if meta.get("side") == "swap":
                    loss += max(0.0, fb) ** 2 * 0.5
            if intent == "comfort":
                hd = float(np.mean(m["head_dist"]))
                loss += max(0.0, hd - 0.58) ** 2 * 120 + max(0.0, 0.24 - hd) ** 2 * 160
                # avoid backwards facing comforter / receiver
                loss += (abs(fa - (0.1 if meta.get("side") == "normal" else -0.1)) ** 2 +
                         abs(fb - (-0.25 if meta.get("side") == "normal" else 0.25)) ** 2) * 0.6
            # keep centered
            loss += (za := 0.0) + (zb := 0.0)
            if best is None or loss < best[0]:
                best = (loss, float(sep), fa, fb, m)
    assert best is not None
    loss, sep, fa, fb, m = best
    return _layout(pair, intent, meta, sep, fa, fb)


def _build_contact_plan(pair: dict, intent: str, meta: dict, tuning: dict) -> tuple[list[dict], dict]:
    contacts = meta.get("contacts")
    if contacts is None:
        if intent == "embrace":
            contacts = [{"actor": "a", "target": "b", "region": "upper"},
                        {"actor": "b", "target": "a", "region": "upper"}]
        elif intent == "kiss":
            contacts = [{"actor": "a", "target": "b", "region": "torso"},
                        {"actor": "b", "target": "a", "region": "upper"}]
        else:
            contacts = []
    wx = tuning["_world"]
    # Recompute with final world values
    aa = clip_frames(pair["roles"]["a"]["clip"])
    ab = clip_frames(pair["roles"]["b"]["clip"])
    aw = wx["a"]; bw = wx["b"]
    A = _transform(aa["arr"], aw[0], aw[1], aw[2] - aa["facing_yaw"])
    B = _transform(ab["arr"], bw[0], bw[1], bw[2] - ab["facing_yaw"])
    XY = {"a": A, "b": B}
    plan = []
    selected = {}
    for c in contacts:
        actor = c["actor"]; targ = c["target"]; region = c["region"]
        X = XY[actor]; Y = XY[targ]
        idxs = REGION_IDX[region]
        red = np.array([RAD[POINTS[i]] for i in idxs])
        d = np.linalg.norm(X[:, HANDS][:, :, None, :] - Y[:, idxs][:, None, :, :], axis=-1)
        gap = d - (RADV[HANDS][None, :, None] + red[None, None, :])
        # best hand per frame (min over target) then choose hand with best mean gap
        per_hand_mean = gap.min(axis=2).mean(axis=0)
        h_sel = int(np.argmin(per_hand_mean))
        hand_key = "l" if h_sel == 0 else "r"
        # best target point by mean gap for selected hand
        t_sel = int(np.argmin(gap[:, h_sel, :].mean(axis=0)))
        target_point = POINTS[idxs[t_sel]]
        # choose representative frame = mid contact phase with minimal gap
        per_frame_gap = gap[:, h_sel, t_sel]
        mid = len(per_frame_gap) // 2
        f_sel = int(np.argmin(np.abs(np.arange(len(per_frame_gap)) - mid) + np.abs(per_frame_gap) * 0.05))
        hv = X[f_sel, IDX["hand_" + hand_key]]
        tv = Y[f_sel, IDX[target_point]]
        surf = float(RAD["hand_" + hand_key] + RAD[target_point]) - 0.005
        vec = hv - tv
        n = float(np.linalg.norm(vec)) or 1.0
        offset_world = vec / n * surf
        # store offset relative to target actor's scene root rotation (tuning yaw)
        root_yaws = {"a": float(tuning["a"]["yaw"]), "b": float(tuning["b"]["yaw"])}
        yaw = root_yaws[targ]
        # offset rotated by -root yaw so runtime can rotate by current root yaw
        c0, s0 = math.cos(-yaw), math.sin(-yaw)
        ox = float(offset_world[0] * c0 + offset_world[2] * s0)
        oz = float(-offset_world[0] * s0 + offset_world[2] * c0)
        entry = {"actor": actor, "hand": hand_key, "target_actor": targ, "bone": BONES[target_point],
                 "point": target_point, "region": region, "radius": round(surf, 3),
                 "offset_local": [round(ox, 3), round(float(offset_world[1]), 3), round(oz, 3)],
                 "max_angle_deg": 55 if region not in ("self_chest",) else 45}
        plan.append(entry)
        selected[c.get("name", f"{actor}_{region}")] = {"hand": hand_key, "target": target_point,
                                                         "mean_gap": round(float(per_hand_mean[h_sel]), 3),
                                                         "gap_range": [round(float(per_frame_gap.min()), 3), round(float(per_frame_gap.max()), 3)]}
    return plan, selected


def _metrics_report(pair: dict, tuning: dict, intent: str, contacts: list[dict]) -> dict:
    wx = tuning["_world"]; aw = wx["a"]; bw = wx["b"]
    m = _metrics(pair, aw[0], aw[1], aw[2], bw[0], bw[1], bw[2])
    hp = m["hand_gap"]
    def r(a: np.ndarray) -> list[float]:
        return [round(float(a.min()), 3), round(float(a.mean()), 3), round(float(a.max()), 3)]
    out = {"intent": intent,
           "pelvis_distance": r(m["pelvis_dist"]), "chest_distance": r(m["chest_dist"]),
           "head_distance": r(m["head_dist"]),
           "core_penetration_max": round(float(m["core_pen"].max()), 3),
           "head_penetration_max": round(float(m["head_pen"].max()), 3),
           "alignment_a": round(math.cos(aw[2] - _face_to_partner(aw[0], aw[1], bw[0], bw[1])), 3),
           "alignment_b": round(math.cos(bw[2] - (_face_to_partner(aw[0], aw[1], bw[0], bw[1]) + math.pi)), 3)}
    for c in contacts or []:
        g, _ = hp(c["actor"], c["target"], c["region"])
        out[f"hand_gap_{c['actor']}_{c['region']}"] = r(g.min(axis=1))
    return out


# Configured orientation/staging overrides derived from the real clip pose analysis.
def _extra_layout(pair: dict, intent: str, meta: dict, tuning: dict) -> None:
    pid = pair["id"]
    if pid in ("pair_forehead_kiss_01", "pair_forehead_kiss_02", "pair_forehead_kiss_03", "pair_forehead_kiss_04"):
        tuning["head_contact"] = "kiss" if intent == "kiss" else "embrace"
    elif pid == "pair_confessing_01":
        tuning["head_contact"] = "embrace_side"
    elif pid == "pair_confessing_02":
        tuning["head_contact"] = "kiss_side"


def apply_spatial_corrections(pair_doc: dict, catalog_doc: dict | None = None, write_report: bool = True) -> dict:
    acts = {}
    if catalog_doc:
        acts = {a["id"]: a for a in catalog_doc.get("activities", []) if isinstance(a, dict)}
    rows = []
    pairs = []
    for pair in pair_doc.get("pairs", []):
        pair = json.loads(json.dumps(pair))  # copy
        # binding outfit requirement per role (pass-through from activity metadata)
        for role in ("a", "b"):
            r = pair.get("roles", {}).get(role) or {}
            act = acts.get(r.get("activity"))
            req = (act or {}).get("required_outfit") or r.get("required_outfit")
            if req:
                r["required_outfit"] = req
            elif "required_outfit" in r:
                r.pop("required_outfit", None)
        intent, meta = _intent(pair)
        if intent in ("dialog", "greeting", "close_dialog", "bed"):
            tuning = _scan_dialog(pair, intent)
            contacts = []
        else:
            tuning = _scan_contact(pair, intent, meta)
            _extra_layout(pair, intent, meta, tuning)
            contacts = meta.get("contacts")
            if contacts is None:
                if intent == "embrace":
                    contacts = [{"actor": "a", "target": "b", "region": "upper"},
                                {"actor": "b", "target": "a", "region": "upper"}]
                elif intent == "kiss":
                    contacts = [{"actor": "a", "target": "b", "region": "torso"},
                                {"actor": "b", "target": "a", "region": "upper"}]
        world = tuning.pop("_world")
        plan, contact_debug = _build_contact_plan(pair, intent, meta, {**tuning, "_world": world}) if contacts or intent in ("embrace", "kiss", "hand_face", "comfort") else ([], {})
        metrics = _metrics_report(pair, {**tuning, "_world": world}, intent, contacts)
        contact_label = {"embrace": "embrace", "kiss": "kiss", "hand_face": "hand_face",
                         "comfort": "comfort", "bed": "bed", "greeting": "greeting"}.get(intent, "none")
        if intent == "close_dialog":
            contact_label = "close"
        tuning.update({
            "contact": contact_label,
            "lead": "a",
            "timing": {"a_delay_s": 0.0, "b_delay_s": 0.0},
            "world_facing": {"a": round(world["a"][2], 4), "b": round(world["b"][2], 4)},
            "min_sep": round(float(tuning.get("sep", 0.86)), 2),
        })
        if plan:
            tuning["contact_plan"] = plan
        # remove temporary sep key from public tuning while keeping min_sep
        tuning.pop("sep", None)
        pair["tuning"] = tuning
        pair["outfits"] = "all"
        pair["outfits_detail"] = ["alltag", "sport", "nude", "basis"]
        pair["spatial"] = {
            "intent": intent,
            "method": "skeleton pose analysis (GLB), per-pair separation/facing, contact plan for runtime IK",
            "metrics": metrics,
            "contacts": contact_debug,
        }
        if pair["roles"]["a"].get("required_outfit") or pair["roles"]["b"].get("required_outfit"):
            pair["required_outfits_by_role"] = {r: pair["roles"][r]["required_outfit"] for r in ("a", "b") if pair["roles"][r].get("required_outfit")}
        pairs.append(pair)
        rows.append({"id": pair["id"], "family": pair["family"], "intent": intent,
                     "placement": pair["placement"], "tuning": {k: tuning[k] for k in ("a", "b", "contact", "min_sep", "world_facing")},
                     "contact_plan": plan, "contacts": contact_debug, "metrics": metrics})

    out = dict(pair_doc)
    out["version"] = str((catalog_doc or {}).get("version") or "v69")
    out["count"] = len(pairs)
    out["pairs"] = pairs
    out["spatial_correction"] = {
        "version": "v68",
        "method": "per-pair skeleton/contact/scale analysis; family intents; runtime two-bone IK contact plan",
        "intents": dict(Counter(r["intent"] for r in rows)),
        "with_contact_plan": sum(1 for r in rows if r["contact_plan"]),
        "pair_count": len(rows),
    }
    if write_report:
        REPORT_FILE.write_text(json.dumps({"version": "v68", "count": len(rows), "pairs": rows}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return out


def main() -> None:
    pair_doc = json.loads(PAIR_FILE.read_text(encoding="utf-8"))
    catalog = json.loads(ACT_FILE.read_text(encoding="utf-8"))
    out = apply_spatial_corrections(pair_doc, catalog)
    PAIR_FILE.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("V68_PAIRS_OK", json.dumps({"pairs": out["count"], "spatial": out["spatial_correction"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()

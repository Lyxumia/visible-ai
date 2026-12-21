"""Read-only motion analysis for the v67 animation library.

Reads the locally built animation GLBs (public extras/library and the private
manifest) and derives neutral, reproducible pose/motion features used to name
and categorise clips that have no evidenced original title. The analyzer does
not modify source packages or assets.

Run:
    .venv/bin/python tools/motion_analyze_v67.py --selftest
"""
from __future__ import annotations

import argparse
import json
import math
import struct
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
GLB_FILES = {
    "animations": ROOT / "web/static/avatar3d/animations.glb",
    "animations_extra": ROOT / "web/static/avatar3d/animations_extra.glb",
    "animations_library": ROOT / "web/static/avatar3d/animations_library.glb",
    "animations_scenes": ROOT / "web/static/avatar3d/animations_scenes.glb",
    "animations_private": ROOT / "assets/avatar3d/animations_private.glb",
}

BONES = {
    "pelvis": "b__Pelvis__",
    "head": "b__Head__",
    "hand_l": "b__L_Hand__",
    "hand_r": "b__R_Hand__",
    "foot_l": "b__L_Foot__",
    "foot_r": "b__R_Foot__",
    "knee_l": "b__L_Calf__",
    "knee_r": "b__R_Calf__",
    "thigh_l": "b__L_Thigh__",
    "thigh_r": "b__R_Thigh__",
    "spine": "b__Spine1__",
    "root": "b__ROOT_bind__",
}

COMPONENTS = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}
TYPE_DTYPE = {5126: np.float32, 5125: np.uint32, 5123: np.uint16, 5121: np.uint8}


def load_glb(path: Path) -> tuple[dict, bytes]:
    data = Path(path).read_bytes()
    if len(data) < 20 or data[:4] != b"glTF":
        raise ValueError(f"Ungültiges GLB: {path}")
    offset, doc, binary = 12, None, None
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
        raise ValueError(f"Unvollständiges GLB: {path}")
    return doc, binary


def accessor(doc: dict, binary: bytes, index: int) -> np.ndarray:
    acc = doc["accessors"][index]
    view = doc["bufferViews"][acc["bufferView"]]
    comps = COMPONENTS[acc["type"]]
    dtype = np.dtype(TYPE_DTYPE[acc["componentType"]]).newbyteorder("<")
    start = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
    stride = view.get("byteStride") or (dtype.itemsize * comps)
    count = acc["count"]
    if stride == dtype.itemsize * comps:
        raw = np.frombuffer(binary, dtype=dtype, count=count * comps, offset=start)
        return raw.reshape(count, comps).astype(np.float64)
    rows = [np.frombuffer(binary, dtype=dtype, count=comps, offset=start + i * stride)
            for i in range(count)]
    return np.array(rows, dtype=np.float64).reshape(count, comps)


def quat_matrix(q: np.ndarray) -> np.ndarray:
    x, y, z, w = q
    n = math.sqrt(x * x + y * y + z * z + w * w) or 1.0
    x, y, z, w = x / n, y / n, z / n, w / n
    return np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w), 0.0],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w), 0.0],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y), 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ], dtype=np.float64)


def trs_matrix(t: np.ndarray, r: np.ndarray, s: np.ndarray) -> np.ndarray:
    m = quat_matrix(r)
    m[:3, 0] *= s[0]
    m[:3, 1] *= s[1]
    m[:3, 2] *= s[2]
    m[:3, 3] = t
    return m


def _slerp_track(times: np.ndarray, values: np.ndarray, t: float) -> np.ndarray:
    if len(times) == 1 or t <= times[0]:
        q = values[0].copy()
    elif t >= times[-1]:
        q = values[-1].copy()
    else:
        idx = int(np.searchsorted(times, t, side="right"))
        i0, i1 = max(0, idx - 1), min(len(times) - 1, idx)
        a, b = float(times[i0]), float(times[i1])
        u = 0.0 if b <= a else (t - a) / (b - a)
        q0, q1 = values[i0], values[i1]
        dot = float(np.dot(q0, q1))
        if dot < 0:
            q1 = -q1
            dot = -dot
        if dot > 0.9995:
            q = q0 + (q1 - q0) * u
        else:
            theta = math.acos(max(-1.0, min(1.0, dot)))
            sin_t = math.sin(theta)
            q = (math.sin((1 - u) * theta) / sin_t) * q0 + (math.sin(u * theta) / sin_t) * q1
    n = float(np.linalg.norm(q))
    return q / n if n > 0 else np.array([0.0, 0.0, 0.0, 1.0])


def _linear_track(times: np.ndarray, values: np.ndarray, t: float) -> np.ndarray:
    if len(times) == 1 or t <= times[0]:
        return values[0].copy()
    if t >= times[-1]:
        return values[-1].copy()
    return np.array([np.interp(t, times, values[:, c]) for c in range(values.shape[1])])


class Skeleton:
    def __init__(self, doc: dict, binary: bytes, anim: dict):
        self._binary = binary
        self.nodes = doc["nodes"]
        self.parent: dict[int, int] = {}
        for i, node in enumerate(self.nodes):
            for child in node.get("children") or []:
                self.parent[child] = i
        self.root_nodes = list((doc.get("scenes") or [{}])[0].get("nodes") or [0])
        self.rest_t = {}
        self.rest_r = {}
        self.rest_s = {}
        for i, node in enumerate(self.nodes):
            self.rest_t[i] = np.array(node.get("translation") or [0.0, 0.0, 0.0], dtype=np.float64)
            self.rest_r[i] = np.array(node.get("rotation") or [0.0, 0.0, 0.0, 1.0], dtype=np.float64)
            self.rest_s[i] = np.array(node.get("scale") or [1.0, 1.0, 1.0], dtype=np.float64)
        self.channels: dict[int, dict[str, tuple[np.ndarray, np.ndarray]]] = {}
        self.max_time = 0.0
        for ch in anim.get("channels") or []:
            target = ch.get("target") or {}
            path = target.get("path")
            node = target.get("node")
            if node is None or path not in ("translation", "rotation", "scale"):
                continue
            sampler = anim["samplers"][ch["sampler"]]
            times = accessor(doc, self._binary, sampler["input"])[:, 0]
            values = accessor(doc, self._binary, sampler["output"])
            if values.shape[1] < COMPONENTS[{"translation": "VEC3", "rotation": "VEC4", "scale": "VEC3"}[path]]:
                continue
            self.channels.setdefault(int(node), {})[path] = (times, values)
            if len(times):
                self.max_time = max(self.max_time, float(times[-1]))
        self.bone_index = {}
        for i, node in enumerate(self.nodes):
            name = node.get("name")
            if name:
                self.bone_index.setdefault(name, i)

    def attach_binary(self, binary: bytes) -> "Skeleton":
        self._binary = binary
        return self

    def solve(self, t: float, wanted: dict[str, int]) -> dict[str, np.ndarray]:
        cache: dict[int, np.ndarray] = {}

        def world(i: int) -> np.ndarray:
            if i in cache:
                return cache[i]
            tvec = self.rest_t[i]
            rvec = self.rest_r[i]
            svec = self.rest_s[i]
            ch = self.channels.get(i)
            if ch:
                if "translation" in ch:
                    tvec = _linear_track(*ch["translation"], t)
                if "rotation" in ch:
                    rvec = _slerp_track(*ch["rotation"], t)
                if "scale" in ch:
                    svec = _linear_track(*ch["scale"], t)
            local = trs_matrix(tvec, rvec, svec)
            p = self.parent.get(i)
            m = local if p is None else world(p) @ local
            cache[i] = m
            return m

        # Ensure parents of wanted nodes are evaluated in one pass each.
        for node_i in wanted.values():
            world(node_i)
        # Child bones not requested by name still need their parent chain; world
        # handles that lazily. Only the requested world positions are returned.
        return {key: cache[idx][:3, 3] for key, idx in wanted.items() if idx in cache}


def analyze_animation(doc: dict, binary: bytes, anim: dict, samples: int = 21) -> dict:
    sk = Skeleton(doc, binary, anim)
    wanted = {key: sk.bone_index[name] for key, name in BONES.items() if name in sk.bone_index}
    if not {"pelvis", "head", "hand_l", "hand_r"} <= set(wanted):
        return {"valid": False}
    duration = max(0.05, float(sk.max_time or 0.0))
    times = np.linspace(0.0, duration, max(5, samples))
    frames = [sk.solve(float(t), wanted) for t in times]
    req = ("pelvis", "head", "hand_l", "hand_r")
    arr = {key: np.array([f[key] for f in frames], dtype=np.float64) for key in wanted}
    # Align the clip floor to zero using the lowest foot (or hand/pelvis if feet are absent).
    floor_keys = [k for k in ("foot_l", "foot_r") if k in arr] or list(req)
    ys = np.concatenate([arr[k][:, 1] for k in floor_keys])
    floor = float(np.min(ys))
    for k in arr:
        arr[k] = arr[k].copy()
        arr[k][:, 1] -= floor
    pelvis_y = arr["pelvis"][:, 1]
    head_y = arr["head"][:, 1]
    heads = list(req)
    all_y = np.concatenate([arr[k][:, 1] for k in heads])
    min_y = float(np.min(all_y))
    max_y = float(np.max(all_y))
    body_span = max_y - min_y
    pelvis_med = float(np.median(pelvis_y))
    head_med = float(np.median(head_y))
    # Motion energy: mean per-second displacement of hands/head/pelvis.
    dt = times[1] - times[0] if len(times) > 1 else 1.0
    speeds = []
    for k in req + tuple(x for x in ("foot_l", "foot_r", "knee_l", "knee_r") if x in arr):
        d = np.diff(arr[k], axis=0)
        speeds.append(float(np.mean(np.linalg.norm(d, axis=1)) / dt))
    mean_speed = float(np.mean(speeds)) if speeds else 0.0
    max_speed = float(np.max(speeds)) if speeds else 0.0
    # Root travel and hand spread give coarse posture cues.
    root_travel = float(np.linalg.norm(arr["pelvis"][-1, [0, 2]] - arr["pelvis"][0, [0, 2]]))
    hand_span = float(np.mean(np.linalg.norm(arr["hand_l"] - arr["hand_r"], axis=1)))
    hand_height = float(np.mean((arr["hand_l"][:, 1] + arr["hand_r"][:, 1] * 0.5)[:, np.newaxis])) if False else float(
        np.mean((arr["hand_l"][:, 1] + arr["hand_r"][:, 1]) * 0.5))

    moving = mean_speed >= 0.03
    if head_med < 0.55 or (pelvis_med < 0.18 and head_med < 0.55):
        posture = "liegend"
    elif pelvis_med < 0.78 or head_med < 1.25:
        posture = "sitzend"
    else:
        posture = "stehend"
    if mean_speed < 0.03:
        intensity = "ruhig"
    elif mean_speed < 0.10:
        intensity = "moderat"
    else:
        intensity = "aktiv"
    head_rel = hand_height - head_med
    arm = "unten"
    if head_rel > -0.12:
        arm = "erhoben"
    elif hand_height > pelvis_med + 0.28:
        arm = "Brust"
    elif hand_height > pelvis_med + 0.08:
        arm = "Bauch"
    # Average hand distance to head identifies hand-to-head gestures.
    hd_l = float(np.mean(np.linalg.norm(arr["hand_l"] - arr["head"], axis=1)))
    hd_r = float(np.mean(np.linalg.norm(arr["hand_r"] - arr["head"], axis=1)))
    if min(hd_l, hd_r) < 0.26:
        arm = "Kopf"
    return {
        "valid": True,
        "duration": round(duration, 3),
        "posture": posture,
        "intensity": intensity,
        "static_pose": bool(mean_speed < 0.03 and root_travel < 0.08),
        "traveling": bool(root_travel > 0.8),
        "arm": arm,
        "mean_speed": round(mean_speed, 3),
        "max_speed": round(max_speed, 3),
        "pelvis_height": round(pelvis_med, 3),
        "head_height": round(head_med, 3),
        "body_span": round(body_span, 3),
        "hand_height": round(hand_height, 3),
        "hand_span": round(hand_span, 3),
        "root_travel": round(root_travel, 3),
        "moving": moving,
        "frames": len(times),
    }


_CACHE: dict[str, tuple[dict, bytes]] = {}


def analyze_glbs(glb_names=("animations", "animations_extra", "animations_library", "animations_scenes", "animations_private")) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for gname in glb_names:
        path = GLB_FILES[gname]
        if not path.is_file():
            continue
        if gname not in _CACHE:
            _CACHE[gname] = load_glb(path)
        doc, binary = _CACHE[gname]
        for anim in doc.get("animations", []):
            name = anim.get("name")
            if not name or name in out:
                continue
            try:
                out[name] = {"source_glb": gname, **analyze_animation(doc, binary, anim)}
            except Exception as exc:  # keep analysis best-effort and explicit
                out[name] = {"source_glb": gname, "valid": False, "error": str(exc)[:160]}
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    if args.selftest:
        data = analyze_glbs(("animations_extra", "animations_scenes", "animations_private"))
        valid = [k for k, v in data.items() if v.get("valid")]
        print(json.dumps({"analyzed": len(data), "valid": len(valid),
                          "sample": {k: data[k] for k in valid[:3]}}, ensure_ascii=False, indent=1))
    if args.out:
        data = analyze_glbs()
        args.out.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print("MOTION_V67_OK", len(data), "clips ->", args.out)


if __name__ == "__main__":
    main()

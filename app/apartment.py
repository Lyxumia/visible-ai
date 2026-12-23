"""v71 connected apartment: shared layout, collision-free route planning and
persistent world/actor state for Living Mode and manual room changes.

The layout is defined once in ``web/static/avatar3d/apartment.json`` (and its
JS wrapper) and read by both the server and the local client.  Navigation uses a
small occupancy grid (0.15 m) with 8-neighbour A*, clearance around walls and
furniture, line-of-sight simplification and door openings; no external assets or
network services are used.
"""
from __future__ import annotations

import heapq
import json
import math
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from . import config

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
LAYOUT_PATH = WEB / "static" / "avatar3d" / "apartment.json"
MANIFEST_PATH = WEB / "static" / "avatar3d" / "prop_bindings.json"
CATALOG_PATH = WEB / "static" / "avatar3d" / "activities.json"

SCENE_ROOM = {
    "living": "living", "sofa": "living", "studio": "living",
    "bedroom": "bedroom", "kitchen": "kitchen", "study": "study",
    "sauna": "sauna", "fitness": "fitness", "bathroom": "bathroom",
    "apartment": "living",
}
ROOM_NAMES = {
    "living": "Wohnzimmer", "bedroom": "Schlafzimmer", "kitchen": "Küche & Essbereich",
    "study": "Arbeitszimmer", "sauna": "Sauna & Wellness", "fitness": "Fitnessbereich",
    "bathroom": "Badezimmer",
}
ROOM_ORDER = ["living", "bedroom", "kitchen", "study", "sauna", "fitness", "bathroom"]
_CACHE: dict[str, Any] = {}
_GRID_CACHE: dict[str, Any] = {}


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def layout() -> dict:
    if "layout" not in _CACHE:
        _CACHE["layout"] = _read_json(LAYOUT_PATH)
    return _CACHE["layout"]


def manifest() -> dict:
    if "manifest" not in _CACHE:
        try:
            _CACHE["manifest"] = _read_json(MANIFEST_PATH)
        except Exception:
            _CACHE["manifest"] = {}
    return _CACHE["manifest"]


def catalog_by_id() -> dict[str, dict]:
    if "catalog" not in _CACHE:
        try:
            _CACHE["catalog"] = {a["id"]: a for a in _read_json(CATALOG_PATH).get("activities", [])}
        except Exception:
            _CACHE["catalog"] = {}
    return _CACHE["catalog"]


def room_for_scene(scene: str | None) -> str:
    return SCENE_ROOM.get(str(scene or "").strip(), "living")


def scene_for_room(room: str | None) -> str:
    room = str(room or "living")
    return {"living": "living", "bedroom": "bedroom", "kitchen": "kitchen", "study": "study",
            "sauna": "sauna", "fitness": "fitness", "bathroom": "bathroom"}.get(room, "living")


def room_def(room: str) -> dict:
    return (layout().get("rooms") or {}).get(room) or (layout().get("rooms") or {})["living"]


def local_to_world(room: str, x: float, z: float, yaw: float = 0.0) -> tuple[float, float, float]:
    """Transform a room-local point/yaw to world coordinates."""
    rd = room_def(room)
    th = float(rd.get("yaw") or 0.0)
    ox = float((rd.get("offset") or {}).get("x") or 0.0)
    oz = float((rd.get("offset") or {}).get("z") or 0.0)
    c, s = math.cos(th), math.sin(th)
    wx = ox + x * c + z * s
    wz = oz - x * s + z * c
    # Z rotation in Three.js is yaw: positive yaw rotates +z toward +x.
    return round(wx, 4), round(wz, 4), round(float(yaw) + th, 4)


def world_to_local(room: str, x: float, z: float) -> tuple[float, float]:
    rd = room_def(room)
    th = float(rd.get("yaw") or 0.0)
    ox = float((rd.get("offset") or {}).get("x") or 0.0)
    oz = float((rd.get("offset") or {}).get("z") or 0.0)
    dx, dz = x - ox, z - oz
    c, s = math.cos(th), math.sin(th)
    return round(dx * c - dz * s, 4), round(dx * s + dz * c, 4)


def door_world(room: str) -> tuple[float, float]:
    d = room_def(room).get("door_local") or {"x": 0.0, "z": 0.0}
    wx, wz, _ = local_to_world(room, float(d.get("x") or 0.0), float(d.get("z") or 0.0))
    return wx, wz


def default_target_world(room: str) -> tuple[float, float]:
    t = room_def(room).get("default_target_local") or {"x": 0.0, "z": 0.0}
    wx, wz, _ = local_to_world(room, float(t.get("x") or 0.0), float(t.get("z") or 0.0))
    return wx, wz


def target_local_for(activity_id: str, clip: str, room: str) -> tuple[float, float]:
    """Best local target position for an activity/clip inside a room."""
    man = manifest()
    if room == "bathroom":
        anchors = man.get("bath_anchors") or {}
        a = anchors.get(activity_id) or anchors.get(clip)
        if isinstance(a, dict) and "x" in a and "z" in a:
            return float(a["x"]), float(a["z"])
    else:
        anchors = (man.get("scene_anchors") or {}).get(room) or {}
        a = anchors.get(clip) or anchors.get(activity_id)
        if isinstance(a, dict) and "x" in a and "z" in a:
            return float(a["x"]), float(a["z"])
    default = room_def(room).get("default_target_local") or {"x": 0.0, "z": 0.0}
    return float(default.get("x") or 0.0), float(default.get("z") or 0.0)


# ---------------------------------------------------------------------------
# Navigation grid / A*
# ---------------------------------------------------------------------------

def _grid() -> dict:
    """Navigation mesh shared with the browser client.

    Every walkable point must be inside a room/corridor interior shrunk by the
    body clearance, or inside a door connector, and must keep the clearance
    from every obstacle footprint.  The cell occupancy is precomputed once.
    """
    if _GRID_CACHE:
        return _GRID_CACHE
    lay = layout()
    walk = lay.get("walk") or {}
    cell = float(walk.get("grid_cell") or 0.07)
    clearance = float(walk.get("clearance") or 0.20)
    regions = [dict(r) for r in (lay.get("walkable") or [])]
    obstacles = lay.get("obstacles") or []
    doors = lay.get("doors") or []
    xs0 = min(r["x0"] for r in regions); xs1 = max(r["x1"] for r in regions)
    zs0 = min(r["z0"] for r in regions); zs1 = max(r["z1"] for r in regions)
    nx = int(math.ceil((xs1 - xs0) / cell)) + 1
    nz = int(math.ceil((zs1 - zs0) / cell)) + 1

    def center(ix, iz):
        return xs0 + (ix + 0.5) * cell, zs0 + (iz + 0.5) * cell

    def in_rect(x, z, r, margin=0.0):
        return (r["x0"] - margin) <= x <= (r["x1"] + margin) and (r["z0"] - margin) <= z <= (r["z1"] + margin)

    connectors = []
    by_label = {r.get("label"): r for r in regions}
    for d in doors:
        rr = by_label.get(d.get("room"))
        op = d.get("opening") or []
        if not rr or len(op) < 2:
            continue
        # Keep an extra margin to the expanded wall segments on both sides:
        # wall footprints are expanded by the same clearance, so exact connector
        # edges would be rejected by the inclusive obstacle test after rounding.
        o0, o1 = min(op) + clearance + 0.02, max(op) - clearance - 0.02
        if o1 <= o0:
            continue
        north = d.get("side") != "south"
        bz = rr["z1"] if north else rr["z0"]
        connectors.append({"x0": o0, "x1": o1, "z0": bz - clearance - 0.03,
                           "z1": bz + clearance + 0.03, "room": d.get("room"), "north": north})

    def blocked(x, z):
        for ob in obstacles:
            if in_rect(x, z, ob, clearance):
                return True
        return False

    def in_interior(x, z):
        for rg in regions:
            if rg["x0"] + clearance <= x <= rg["x1"] - clearance and rg["z0"] + clearance <= z <= rg["z1"] - clearance:
                return True
        return False

    def in_connector(x, z):
        for c in connectors:
            if c["x0"] <= x <= c["x1"] and c["z0"] <= z <= c["z1"]:
                return True
        return False

    def walkable(x, z):
        if not (math.isfinite(x) and math.isfinite(z)):
            return False
        if blocked(x, z):
            return False
        return in_interior(x, z) or in_connector(x, z)

    cell_walk = bytearray(nx * nz)
    cell_room = [""] * (nx * nz)
    walk_cells = []
    for iz in range(nz):
        for ix in range(nx):
            px, pz = center(ix, iz)
            if not walkable(px, pz):
                continue
            cell_walk[iz * nx + ix] = 1
            rid = ""
            for rg in regions:
                if rg["x0"] <= px <= rg["x1"] and rg["z0"] <= pz <= rg["z1"]:
                    rid = rg.get("label") or ""
                    if rid != "hallway":
                        break
            cell_room[iz * nx + ix] = rid
            walk_cells.append((ix, iz, px, pz, rid))

    grid = {
        "cell": cell, "clearance": clearance, "x0": xs0, "z0": zs0, "xs1": xs1, "zs1": zs1,
        "nx": nx, "nz": nz, "regions": regions, "obstacles": obstacles, "connectors": connectors,
        "cell_walk": cell_walk, "cell_room": cell_room, "walk_cells": walk_cells, "cache": {},
        "blocked": blocked, "walkable": walkable,
    }
    _GRID_CACHE.update(grid)
    return _GRID_CACHE


def cell_center(ix: int, iz: int) -> tuple[float, float]:
    g = _grid()
    return g["x0"] + (ix + 0.5) * g["cell"], g["z0"] + (iz + 0.5) * g["cell"]


def cell_of(x: float, z: float) -> tuple[int, int]:
    g = _grid()
    return int(math.floor((x - g["x0"]) / g["cell"])), int(math.floor((z - g["z0"]) / g["cell"]))


def _is_walk_cell(ix: int, iz: int) -> bool:
    g = _grid()
    return 0 <= ix < g["nx"] and 0 <= iz < g["nz"] and g["cell_walk"][iz * g["nx"] + ix] == 1


def _cell_at(x: float, z: float):
    g = _grid()
    cx, cz = cell_of(x, z)
    if not _is_walk_cell(cx, cz):
        return None
    px, pz = cell_center(cx, cz)
    if math.hypot(px - x, pz - z) <= g["cell"] * 0.75:
        return cx, cz
    return None


def _nearest_walkable(x: float, z: float, prefer_room: str = "") -> tuple[int, int]:
    g = _grid()
    best = None; best_score = 1e18
    for ix, iz, px, pz, rid in g["walk_cells"]:
        score = (px - x) ** 2 + (pz - z) ** 2 + (2.25 if prefer_room and rid != prefer_room else 0.0)
        if score < best_score:
            best_score = score; best = (ix, iz)
    if best is None:
        raise RuntimeError("Keine begehbare Zelle im Wohnungsraster")
    return best


def _line_clear(x0, z0, x1, z1, step=0.035) -> bool:
    g = _grid(); w = g["walkable"]
    dx, dz = x1 - x0, z1 - z0
    n = max(1, int(math.ceil(math.hypot(dx, dz) / step)))
    for i in range(n + 1):
        t = i / n
        if not w(x0 + dx * t, z0 + dz * t):
            return False
    return True


def _simplify(points):
    if len(points) <= 2:
        return points
    out = [points[0]]
    i = 0
    while i < len(points) - 1:
        j = len(points) - 1
        while j > i + 1 and not _line_clear(points[i][0], points[i][1], points[j][0], points[j][1]):
            j -= 1
        out.append(points[j])
        i = j
    return out


def _astar(start, goal):
    g = _grid()
    key = (start, goal)
    if key in g["cache"]:
        return g["cache"][key]
    nx, nz = g["nx"], g["nz"]
    openq = [(0.0, start)]
    gscore = {start: 0.0}
    came = {}
    dirs = ((1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0),
            (1, 1, 1.41421356), (1, -1, 1.41421356), (-1, 1, 1.41421356), (-1, -1, 1.41421356))
    found = False
    while openq:
        _, cur = heapq.heappop(openq)
        if cur == goal:
            found = True; break
        cx, cz = cur; base = gscore[cur]
        for dx, dz, cost in dirs:
            nx2, nz2 = cx + dx, cz + dz
            if not _is_walk_cell(nx2, nz2):
                continue
            if dx and dz and (not _is_walk_cell(cx + dx, cz) or not _is_walk_cell(cx, cz + dz)):
                continue
            ng = base + cost
            nxt = (nx2, nz2)
            if ng < gscore.get(nxt, 1e18):
                gscore[nxt] = ng
                came[nxt] = cur
                heapq.heappush(openq, (ng + math.hypot(nx2 - goal[0], nz2 - goal[1]), nxt))
    if not found:
        return []
    path = [goal]
    while path[-1] != start:
        prev = came.get(path[-1])
        if prev is None:
            return []
        path.append(prev)
    path.reverse()
    if len(g["cache"]) > 2500:
        g["cache"].clear()
    g["cache"][key] = path
    return path


def _bfs_nearest_reachable(start, tx, tz, prefer_room=""):
    g = _grid()
    seen = {start}
    queue = [start]
    head = 0
    best = None; bd = 1e18
    while head < len(queue):
        cur = queue[head]; head += 1
        px, pz = cell_center(*cur)
        rid = g["cell_room"][cur[1] * g["nx"] + cur[0]]
        score = (px - tx) ** 2 + (pz - tz) ** 2 + (2.25 if prefer_room and rid != prefer_room else 0.0)
        if score < bd:
            bd = score; best = cur
        cx, cz = cur
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            nx2, nz2 = cx + dx, cz + dz
            if (nx2, nz2) in seen or not _is_walk_cell(nx2, nz2):
                continue
            seen.add((nx2, nz2)); queue.append((nx2, nz2))
    return best


def approach_local_for(activity_id: str, clip: str, room: str) -> tuple[float, float] | None:
    """Safe standing approach point in front of furniture-bound activity anchors."""
    man = manifest()
    if room == "bathroom":
        anchors = man.get("bath_anchors") or {}
        a = anchors.get(activity_id) or anchors.get(clip)
    else:
        anchors = (man.get("scene_anchors") or {}).get(room) or {}
        a = anchors.get(clip) or anchors.get(activity_id)
    if isinstance(a, dict):
        ap = a.get("approach")
        if isinstance(ap, dict) and "x" in ap and "z" in ap:
            return float(ap["x"]), float(ap["z"])
    return None


def plan_route(start_x: float, start_z: float, target_x: float, target_z: float,
               approach: tuple[float, float] | None = None, room: str = "") -> dict:
    """Plan a collision-free continuous route from world start to world approach/target.

    When an explicit safe approach point is supplied the route ends there and
    the final pose transition (sit / lie / bathe) is blended by the client.
    Routes are checked at 3.5 cm intervals so interpolated segments between
    waypoints stay on walkable floor as well.  No direct wall-crossing fallback
    is returned; if the exact target is unreachable the nearest reachable cell
    in the same room is used instead.
    """
    g = _grid()
    sc = _cell_at(start_x, start_z) or _nearest_walkable(start_x, start_z, room)
    route_tx, route_tz, used_approach = target_x, target_z, False
    if approach is not None and g["walkable"](*approach):
        route_tx, route_tz, used_approach = float(approach[0]), float(approach[1]), True
    tc = _cell_at(route_tx, route_tz)
    if tc is None:
        tc = _nearest_walkable(route_tx, route_tz, room)
    cells = _astar(sc, tc)
    if not cells:
        tc = _bfs_nearest_reachable(sc, route_tx, route_tz, room)
        cells = _astar(sc, tc) if tc is not None else []
        if not cells:
            return {"route": [], "target": [round(route_tx, 3), round(route_tz, 3)],
                    "activity_target": [round(target_x, 3), round(target_z, 3)],
                    "walked_to": [round(route_tx, 3), round(route_tz, 3)], "used_approach": used_approach,
                    "length_m": 0.0, "speed_mps": 0.0, "rate": 1.0, "travel_s": 0.0}
    pts = [cell_center(ix, iz) for ix, iz in cells]
    if g["walkable"](start_x, start_z) and _line_clear(start_x, start_z, pts[0][0], pts[0][1]):
        pts.insert(0, (start_x, start_z))
    if g["walkable"](route_tx, route_tz) and _line_clear(pts[-1][0], pts[-1][1], route_tx, route_tz):
        pts.append((route_tx, route_tz))
    # Quantize before simplification/validation so the returned (rounded)
    # coordinates are exactly the ones checked against walkability below.
    pts = [(round(p[0], 3), round(p[1], 3)) for p in pts]
    pts = _simplify(pts)
    clean = []
    for p in pts:
        if not clean or math.hypot(p[0] - clean[-1][0], p[1] - clean[-1][1]) > 1e-4:
            clean.append(p)
    for i in range(len(clean) - 1):
        if not _line_clear(clean[i][0], clean[i][1], clean[i + 1][0], clean[i + 1][1]):
            return {"route": [], "target": [round(route_tx, 3), round(route_tz, 3)],
                    "activity_target": [round(target_x, 3), round(target_z, 3)],
                    "walked_to": [round(route_tx, 3), round(route_tz, 3)], "used_approach": used_approach,
                    "length_m": 0.0, "speed_mps": 0.0, "rate": 1.0, "travel_s": 0.0}
    length = sum(math.hypot(clean[i + 1][0] - clean[i][0], clean[i + 1][1] - clean[i][1])
                 for i in range(len(clean) - 1))
    wc = layout().get("walk") or {}
    norm = wc.get("normal") or {}
    base_speed = float(wc.get("speed") or norm.get("speed") or 1.357)
    rate = float(wc.get("rate") or norm.get("rate") or 1.0)
    speed = base_speed * rate
    travel = length / speed if speed > 0 else 0.0
    return {
        "route": [[x, z] for x, z in clean],
        "target": [clean[-1][0], clean[-1][1]],
        "activity_target": [round(target_x, 3), round(target_z, 3)],
        "walked_to": [round(route_tx, 3), round(route_tz, 3)],
        "used_approach": used_approach,
        "length_m": round(length, 3),
        "speed_mps": round(speed, 3),
        "rate": rate,
        "travel_s": round(travel, 2),
    }


# ---------------------------------------------------------------------------
# Persistent world / actor state
# ---------------------------------------------------------------------------

def state_path() -> Path:
    return Path(config.DATA_DIR) / "apartment_state.json"


def default_state(primary_avatar: str, companion_avatar: str = "", now: float | None = None) -> dict:
    now = float(now if now is not None else time.time())
    def base_actor(av, room, local_x, local_z):
        wx, wz, _ = local_to_world(room, local_x, local_z)
        return {
            "avatar": av, "room": room, "x": wx, "z": wz, "status": "idle",
            "activity": "", "clip": "", "activity_name": "", "scene": scene_for_room(room),
            "target_room": room, "target_x": wx, "target_z": wz, "target_activity": "",
            "outfit": "", "mood": "", "social": "", "pair_id": "",
            "used_items": [], "history_index": 0, "updated_at": now,
        }
    st = {
        "version": layout().get("version", "v71"),
        "day": datetime.fromtimestamp(now).strftime("%Y-%m-%d"),
        "updated_at": now,
        "actors": {
            "primary": base_actor(primary_avatar, "living", 0.0, 0.35),
            "companion": (base_actor(companion_avatar, "living", 0.7, 0.45) if companion_avatar else
                          {"avatar": "", "room": "living", "x": 1.4, "z": 10.2, "status": "off", "activity": "",
                           "target_room": "living", "target_activity": "", "target_x": 1.4, "target_z": 10.2,
                           "outfit": "", "mood": "", "social": "", "pair_id": "", "used_items": [], "updated_at": now}),
        },
        "history": {},
        "encounters": [],
        "stats": {"actions": 0, "shared_actions": 0, "room_changes": 0},
    }
    return st


def load_state() -> dict | None:
    p = state_path()
    if not p.exists():
        return None
    try:
        st = json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(st, dict) or st.get("version") != layout().get("version", "v71"):
            return None
        ts = float(st.get("updated_at") or 0)
        if abs(time.time() - ts) > 12 * 3600:
            return None
        if not isinstance(st.get("actors"), dict):
            return None
        return st
    except Exception:
        return None


def save_state(state: dict) -> None:
    try:
        p = state_path(); p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(state, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        tmp.replace(p)
    except Exception:
        pass


def ensure_state(primary_avatar: str, companion_avatar: str = "", now: float | None = None,
                 extras: list[str] | None = None) -> dict:
    st = load_state()
    if st is None:
        st = default_state(primary_avatar, companion_avatar, now)
    actors = st.setdefault("actors", {})
    primary = actors.setdefault("primary", {})
    comp = actors.setdefault("companion", {})
    # Preserve positions when same avatar; reset a changed avatar into its room default.
    if primary.get("avatar") != primary_avatar:
        fresh = default_state(primary_avatar, companion_avatar, now)["actors"]["primary"]
        actors["primary"] = fresh; primary = fresh
    if comp.get("avatar") != companion_avatar:
        if companion_avatar:
            freshc = default_state(primary_avatar, companion_avatar, now)["actors"]["companion"]
            actors["companion"] = freshc; comp = freshc
        else:
            comp.update({"avatar": "", "status": "off", "activity": "", "target_activity": "", "shared_with": ""})
    # v80 additional persistent residents (arbitrary count, mobile rendering caps full models).
    if extras is not None:
        wanted = {"resident_" + str(x): str(x) for x in extras if str(x or "").strip()}
        for key in list(actors.keys()):
            if key.startswith("resident_") and key not in wanted:
                actors.pop(key, None)
        for key, av in wanted.items():
            cur = actors.get(key) or {}
            if cur.get("avatar") != av:
                room = "living" if av != companion_avatar else "living"
                fresh = default_state(primary_avatar, companion_avatar, now)["actors"]["primary"]
                fresh["avatar"] = av
                fresh["room"] = room
                fresh["scene"] = scene_for_room(room)
                actors[key] = fresh
    # Clear stale social link if companion absent.
    if not companion_avatar:
        primary["social"] = ""; primary["pair_id"] = ""
    st.setdefault("history", {})
    st.setdefault("encounters", [])
    st.setdefault("stats", {"actions": 0, "shared_actions": 0, "room_changes": 0})
    st["version"] = layout().get("version", "v71")
    st["day"] = datetime.now().strftime("%Y-%m-%d")
    return st


def _used_items(activity_id: str, clip: str) -> list[str]:
    entry = catalog_by_id().get(activity_id) or {}
    items = []
    pb = entry.get("prop_binding")
    if isinstance(pb, dict) and pb.get("type"):
        items.append(pb["type"])
    man_b = ((manifest().get("bindings") or {}).get(activity_id) or {})
    if isinstance(man_b, dict):
        if man_b.get("type") and man_b["type"] not in items:
            items.append(man_b["type"])
        for hp in man_b.get("hand_props") or []:
            if isinstance(hp, dict) and hp.get("type") and hp["type"] not in items:
                items.append(hp["type"])
    return items[:6]


def _record_history(st: dict, actor_key: str, avatar: str, action_id: str, room: str, now: float) -> None:
    h = st.setdefault("history", {}).setdefault(avatar or actor_key, {
        "activities": [], "rooms": [], "counts": {}, "room_counts": {}, "by_day": {},
    })
    h.setdefault("activities", []).append(action_id)
    h["activities"] = h["activities"][-80:]
    h.setdefault("rooms", []).append(room)
    h["rooms"] = h["rooms"][-80:]
    counts = h.setdefault("counts", {})
    counts[action_id] = int(counts.get(action_id) or 0) + 1
    rc = h.setdefault("room_counts", {})
    rc[room] = int(rc.get(room) or 0) + 1
    day = datetime.fromtimestamp(now).strftime("%Y-%m-%d")
    daily = h.setdefault("by_day", {}).setdefault(day, {})
    daily[room] = int(daily.get(room) or 0) + 1
    # Keep habit learning bounded over long runs.
    for k in list(h["by_day"].keys())[:-14]:
        h["by_day"].pop(k, None)
    if len(counts) > 120:
        for k in sorted(counts, key=counts.get)[:-80]:
            counts.pop(k, None)


def _plan_actor(actor: dict, avatar: str, action_id: str, clip: str, name: str, scene: str,
                outfit: str, mood: str, now: float, shared: bool, pair_id: str = "",
                is_companion: bool = False, shared_with: str = "", role: str = "") -> dict:
    room = room_for_scene(scene)
    local_x, local_z = target_local_for(action_id, clip, room)
    tx, tz, _ = local_to_world(room, local_x, local_z)
    ap_local = approach_local_for(action_id, clip, room)
    ap_world = local_to_world(room, ap_local[0], ap_local[1])[:2] if ap_local else None
    sx, sz = float(actor.get("x") or 0.0), float(actor.get("z") or 0.0)
    from_room = actor.get("room") or room
    route = plan_route(sx, sz, tx, tz, approach=ap_world, room=room)
    stand = float((layout().get("walk") or {}).get("stand_up_s") or 0.55)
    was_active = bool(actor.get("activity"))
    travel_s = float(route["travel_s"]) + (stand if was_active else 0.0)
    unchanged = bool(is_companion and not shared and actor.get("activity") == action_id
                     and actor.get("room") == room and float(route.get("length_m") or 0) < 0.18)
    if unchanged:
        stand = 0.0; travel_s = 0.0
        route = {**route, "route": [[round(sx, 3), round(sz, 3)]], "length_m": 0.0, "target": [round(sx, 3), round(sz, 3)]}
        tx, tz = sx, sz
    actor.update({
        "avatar": avatar, "room": room, "x": round(tx, 4), "z": round(tz, 4),
        "scene": scene, "status": ("activity" if unchanged else "walking"), "activity": action_id, "clip": clip,
        "activity_name": name or action_id, "target_room": room,
        "target_x": round(tx, 4), "target_z": round(tz, 4), "target_activity": action_id,
        "outfit": outfit or "", "mood": mood or "", "pair_id": pair_id or "",
        "used_items": _used_items(action_id, clip), "depart_at": now,
        "arrive_at": round(now + travel_s, 3), "updated_at": now,
        "social": ("pair" if pair_id else ("together" if shared else "")),
        "shared_with": shared_with or ("" if not shared else "companion" if not is_companion else "primary"),
    })
    return {
        "avatar": avatar, "from_room": from_room, "to_room": room, "room": room, "scene": scene,
        "from": [round(sx, 3), round(sz, 3)], "target": route["target"],
        "route": route["route"], "length_m": route["length_m"], "speed_mps": route["speed_mps"],
        "rate": route.get("rate", 1.0), "unchanged": unchanged,
        "travel_s": round(travel_s, 2), "stand_up_s": stand if was_active else 0.0,
        "clip": clip, "activity_id": action_id, "activity_name": name or action_id,
        "outfit": outfit or "", "shared": bool(shared), "pair_id": pair_id or "",
        "role": role or ("companion" if is_companion else "primary"),
    }


def apply_action(action: dict, avatar: str, companion: str = "", now: float | None = None,
                 primary_unchanged: bool = False) -> dict:
    """Plan routes for a Living action, persist actor/world state and return the
    ``world`` payload attached to the action."""
    now = float(now if now is not None else time.time())
    explicit_extras = action.get("residents") if isinstance(action.get("residents"), list) else None
    if explicit_extras is not None:
        extra_avatars = [str(x.get("avatar") or "") for x in explicit_extras
                         if isinstance(x, dict) and x.get("avatar") and str(x.get("avatar")) not in (avatar, companion)]
        st = ensure_state(avatar, companion, now, extras=extra_avatars)
    else:
        st = ensure_state(avatar, companion, now)
    actors = st["actors"]
    prim_actor = actors["primary"]; comp_actor = actors["companion"]
    aid = str(action.get("id") or "")
    clip = str(action.get("clip") or aid)
    scene = str(action.get("scene") or "living")
    name = str(action.get("name") or aid)
    outfit = str(action.get("outfit") or "")
    mood = ""
    if isinstance(action.get("emotion"), dict):
        mood = str(action["emotion"].get("id") or "")
    pair_id = str(action.get("pair_id") or "")
    shared = bool(action.get("shared"))
    old_primary_room = prim_actor.get("room")
    if primary_unchanged:
        primary = {
            "avatar": avatar, "from_room": prim_actor.get("room") or room_for_scene(scene),
            "to_room": prim_actor.get("room") or room_for_scene(scene),
            "scene": prim_actor.get("scene") or scene, "skipped": True,
            "target": [prim_actor.get("x") or 0.0, prim_actor.get("z") or 0.0],
            "route": [], "travel_s": 0.0, "stand_up_s": 0.0,
            "activity_id": prim_actor.get("activity") or aid, "clip": prim_actor.get("clip") or clip,
            "activity_name": prim_actor.get("activity_name") or name, "role": "primary",
        }
    else:
        primary = _plan_actor(prim_actor, avatar, aid, clip, name, scene, outfit, mood, now,
                              shared=shared, pair_id=pair_id, is_companion=False,
                              shared_with=(companion if shared and companion else ""))
    comp_payload = None
    comp_meta = action.get("companion")
    if companion and isinstance(comp_meta, dict) and comp_meta.get("id"):
        cclip = str(comp_meta.get("clip") or comp_meta.get("id"))
        cscene = str(comp_meta.get("scene") or scene)
        cname = str(comp_meta.get("activity_name") or comp_meta.get("name") or comp_meta.get("id"))
        coutfit = str(comp_meta.get("outfit") or "")
        cmood = ""
        if isinstance(comp_meta.get("emotion"), dict):
            cmood = str(comp_meta["emotion"].get("id") or "")
        cpair = str(comp_meta.get("pair_id") or pair_id or "")
        cshared = bool(comp_meta.get("shared") or shared)
        comp_payload = _plan_actor(comp_actor, companion, str(comp_meta.get("id")), cclip, cname, cscene,
                                   coutfit, cmood, now, shared=cshared, pair_id=cpair,
                                   is_companion=True, shared_with=(avatar if cshared else ""))
        # Record companion history as well.
        _record_history(st, "companion", companion, str(comp_meta.get("id")), room_for_scene(cscene), now)
    elif companion and not isinstance(comp_meta, dict):
        # Do not delete the companion's location/activity if the primary action
        # did not include one; keep persisted companion state independent.
        pass
    if not primary_unchanged:
        _record_history(st, "primary", avatar, aid, room_for_scene(scene), now)
    planned_residents = []
    if explicit_extras is not None:
        for rmeta in explicit_extras:
            if not isinstance(rmeta, dict):
                continue
            rav = str(rmeta.get("avatar") or "")
            if not rav or rav in (avatar, companion):
                continue
            rkey = "resident_" + rav
            ractor = actors.setdefault(rkey, {})
            if rmeta.get("unchanged") and ractor.get("activity"):
                planned_residents.append({"avatar": rav, "key": rkey, "unchanged": True,
                                          "room": ractor.get("room") or "living", "role": "resident"})
                continue
            rid = str(rmeta.get("id") or "")
            rclip = str(rmeta.get("clip") or rid)
            rname = str(rmeta.get("activity_name") or rmeta.get("name") or rid)
            rscene = str(rmeta.get("scene") or "living")
            routfit = str(rmeta.get("outfit") or "")
            rmood = ""
            if isinstance(rmeta.get("emotion"), dict):
                rmood = str(rmeta["emotion"].get("id") or "")
            if not rid:
                continue
            rplan = _plan_actor(ractor, rav, rid, rclip, rname, rscene, routfit, rmood, now,
                                shared=False, pair_id="", is_companion=False, role="resident")
            rplan["key"] = rkey
            rplan["role"] = "resident"
            planned_residents.append(rplan)
            _record_history(st, rkey, rav, rid, room_for_scene(rscene), now)
    stats = st.setdefault("stats", {"actions": 0, "shared_actions": 0, "room_changes": 0})
    if not primary_unchanged:
        stats["actions"] = int(stats.get("actions") or 0) + 1
    if shared:
        stats["shared_actions"] = int(stats.get("shared_actions") or 0) + 1
    if not primary_unchanged and old_primary_room and old_primary_room != primary["to_room"]:
        stats["room_changes"] = int(stats.get("room_changes") or 0) + 1
    if shared or pair_id:
        enc = {"ts": round(now, 3), "type": "pair" if pair_id else "shared", "primary": avatar,
               "companion": companion, "activity": aid, "activity_name": name,
               "room": primary["to_room"], "pair_id": pair_id}
        st.setdefault("encounters", []).append(enc)
        st["encounters"] = st["encounters"][-24:]
    st["updated_at"] = now
    save_state(st)
    return {
        "version": layout().get("version", "v71"), "enabled": True,
        "primary": primary, "companion": comp_payload,
        "residents": planned_residents,
        "primary_unchanged": bool(primary_unchanged),
        "shared": shared, "pair_id": pair_id,
        "day": st.get("day"), "seq": int((st.get("stats") or {}).get("actions") or 0),
    }


def record_presence(payload: dict, now: float | None = None) -> dict:
    """Persist client-side manual world presence (room/activity/outfit/mood)."""
    now = float(now if now is not None else time.time())
    payload = payload if isinstance(payload, dict) else {}
    src = payload.get("actors") if isinstance(payload.get("actors"), dict) else payload
    primary_in = src.get("primary") if isinstance(src.get("primary"), dict) else {}
    comp_in = src.get("companion") if isinstance(src.get("companion"), dict) else {}
    extra_in = [(str(k), v) for k, v in src.items()
                if str(k).startswith("resident_") and isinstance(v, dict) and v.get("avatar")]
    av = str(primary_in.get("avatar") or "")
    cav = str(comp_in.get("avatar") or "")
    if not av:
        return public_state(now)
    st = ensure_state(av, cav, now, extras=[str(v.get("avatar")) for _, v in extra_in])
    entries = [("primary", primary_in), ("companion", comp_in)] + extra_in
    for key, data in entries:
        if key == "companion" and not data.get("avatar"):
            continue
        if key.startswith("resident_") and not data.get("avatar"):
            continue
        actor = st["actors"].setdefault(key, {})
        if key.startswith("resident_"):
            actor["avatar"] = str(data.get("avatar") or actor.get("avatar") or "")
            key = "resident_" + str(actor.get("avatar") or "")
        room = str(data.get("room") or actor.get("room") or "living")
        if room not in ROOM_NAMES:
            room = "living"
        aid = str(data.get("activity") or "")
        prev_act = actor.get("activity") or ""
        changed = (aid != prev_act) or (room != (actor.get("room") or "")) or (float(actor.get("updated_at") or 0) < now - 30)
        scene_in = str(data.get("scene") or "")
        scene = scene_in if (scene_in and room_for_scene(scene_in) == room) else scene_for_room(room)
        clip = str(data.get("clip") or actor.get("clip") or aid or "")
        if data.get("avatar"):
            actor["avatar"] = str(data.get("avatar"))
        actor.update({
            "room": room, "scene": scene, "status": ("activity" if aid else "idle"),
            "activity": aid, "clip": clip,
            "activity_name": str(data.get("activity_name") or actor.get("activity_name") or aid or ""),
            "target_room": room, "target_activity": aid,
            "outfit": str(data.get("outfit") or actor.get("outfit") or ""),
            "mood": str(data.get("mood") or actor.get("mood") or ""),
            "social": str(data.get("social") or actor.get("social") or ""),
            "pair_id": str(data.get("pair_id") or actor.get("pair_id") or ""),
            "updated_at": now,
        })
        if data.get("used_items") is not None:
            actor["used_items"] = list(data.get("used_items") or [])[:6]
        if not actor.get("x") or changed:
            lx, lz = target_local_for(aid, clip, room) if aid else (
                float((room_def(room).get("default_target_local") or {}).get("x") or 0.0),
                float((room_def(room).get("default_target_local") or {}).get("z") or 0.0))
            wx, wz, _ = local_to_world(room, lx, lz)
            actor["x"] = wx; actor["z"] = wz; actor["target_x"] = wx; actor["target_z"] = wz
        if aid and changed:
            _record_history(st, key, actor.get("avatar") or av, aid, room, now)
    st["updated_at"] = now
    save_state(st)
    return public_state(now)


def public_state(now: float | None = None) -> dict:
    """Read-only world snapshot for snapshots/config/API (persistent state)."""
    now = float(now if now is not None else time.time())
    st = load_state()
    if st is None:
        return {"version": layout().get("version", "v71"), "enabled": True, "stored": False,
                "actors": {}, "rooms": [], "encounters": [], "habits": {}, "camera_modes": layout().get("camera", {}).get("modes", [])}
    actors = st.get("actors") or {}
    rooms = []
    for rid in ROOM_ORDER:
        rd = (layout().get("rooms") or {}).get(rid) or {}
        occ = []
        for key in actors.keys():
            a = actors.get(key) or {}
            if isinstance(a, dict) and a.get("avatar") and a.get("room") == rid:
                occ.append({"actor": key, "avatar": a.get("avatar"), "activity": a.get("activity"),
                            "activity_name": a.get("activity_name"), "status": _actor_status(a, now)})
        rooms.append({"id": rid, "name": rd.get("name", rid), "sub": rd.get("sub", ""), "occupied": occ})
    out_actors = {}
    ordered_keys = ["primary", "companion"] + sorted(k for k in actors.keys()
                                                     if k not in ("primary", "companion"))
    for key in ordered_keys:
        a = dict(actors.get(key) or {})
        if a.get("avatar"):
            a["status"] = _actor_status(a, now)
        out_actors[key] = a
    habits = {}
    for av, h in (st.get("history") or {}).items():
        if not isinstance(h, dict):
            continue
        counts = h.get("counts") or {}
        room_counts = h.get("room_counts") or {}
        habits[av] = {
            "top_activities": [k for k, _ in sorted(counts.items(), key=lambda kv: -kv[1])[:5]],
            "top_rooms": [k for k, _ in sorted(room_counts.items(), key=lambda kv: -kv[1])[:4]],
            "activity_counts": dict(counts), "room_counts": dict(room_counts),
        }
    return {
        "version": st.get("version"), "enabled": True, "stored": True,
        "day": st.get("day"), "updated_at": st.get("updated_at"),
        "actors": out_actors, "rooms": rooms,
        "encounters": list(st.get("encounters") or [])[-12:],
        "history": st.get("history") or {}, "habits": habits,
        "stats": st.get("stats") or {},
        "camera_modes": (layout().get("camera") or {}).get("modes", []),
    }


def _actor_status(a: dict, now: float) -> str:
    if not a or not a.get("avatar"):
        return "off"
    if not a.get("activity"):
        return "idle"
    arrive = float(a.get("arrive_at") or 0)
    if now < arrive:
        return "walking"
    return "activity"


def reset_state() -> None:
    """Test helper: remove persisted apartment state."""
    try:
        state_path().unlink(missing_ok=True)
    except Exception:
        pass

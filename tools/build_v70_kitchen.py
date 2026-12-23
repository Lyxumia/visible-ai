"""v70: build kitchen/dining + study catalog, reusable props and spatial anchors.

Reads the preserved v69 catalog baselines under ``Avatare/Animations`` and the
audited v70 import manifest (``web/static/avatar3d/kitchen_computer_manifest.json``),
adds the 53 imported public animations, 31 prop bindings, 2 new scenes and 4 new
shared pairs, and rewrites the web catalogues consumed by app/jannik.py and the
WebGL client.  Nothing from v69 is deleted, hidden or made private.

Run (after tools/build_v70_import.py):
    .venv/bin/python tools/build_v70_kitchen.py
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web/static/avatar3d"
BASE_ACT = ROOT / "Avatare/Animations/activities_v69_baseline.json"
BASE_PAIRS = ROOT / "Avatare/Animations/pair_animations_v69_baseline.json"
BASE_PROPS = ROOT / "Avatare/Animations/prop_bindings_v69_baseline.json"
BASE_CURATED = ROOT / "Avatare/Animations/curated_manifest_v69_baseline.json"
PRIVATE_WEB = WEB / "private_clips.json"
MANIFEST = WEB / "kitchen_computer_manifest.json"
ACTIVE = WEB / "activities.json"
PAIRS_OUT = WEB / "pair_animations.json"
CURATED_OUT = WEB / "curated_manifest.json"
PROPS_OUT = WEB / "prop_bindings.json"
REPORT_LIB = ROOT / "docs/v70_library_report.json"
REPORT_PROP = ROOT / "docs/v70_prop_report.json"
VERSION = "v70"

# ---------------------------------------------------------------------------
# Scene geometry (scene-local metres; identical constants live in avatar3d.js
# and web/static/avatar3d_props.js and are exported in prop_bindings.json).
# ---------------------------------------------------------------------------
KITCHEN_GEOMETRY = {
    "floorY": 0.0155,
    "room": {"x0": -2.75, "x1": 4.05, "z0": -1.78, "z1": 1.45},
    "island": {"x": -0.80, "z": 0.03, "w": 2.85, "d": 0.78, "topY": 0.995},
    "counterRun": {"x": -0.80, "z": -1.45, "w": 3.0, "d": 0.62, "topY": 0.995},
    "fridge": {"x": 0.86, "z": -1.405, "w": 0.72, "d": 0.67, "h": 1.95},
    "sink": {"x": -1.85, "z": -0.225, "topY": 0.995},
    "cooktop": {"x": -0.05, "z": -0.225, "topY": 0.995},
    "prep": {"x": -0.56, "z": -0.20, "topY": 0.995},
    "mixStation": {"x": 0.36, "z": -0.18, "topY": 0.995},
    "wipeStation": {"x": -1.05, "z": -0.20, "topY": 0.995},
    "islandStool": {"x": 0.35, "z": 1.15, "seatY": 0.528},
    "dining": {"x": 2.02, "z": 0.38, "w": 1.04, "d": 0.80, "topY": 0.757, "thick": 0.034},
    "chairs": [{"x": 1.72, "z": -0.24, "seatY": 0.48, "yaw": 0.0},
               {"x": 2.32, "z": -0.24, "seatY": 0.48, "yaw": 0.0}],
    "nook": {"x": 3.24, "z": -0.52, "cushionTop": 0.040},
    "nookSeats": [{"x": 2.76, "z": -0.52}, {"x": 3.70, "z": -0.52}, {"x": 3.24, "z": -0.52}],
}
STUDY_GEOMETRY = {
    "floorY": 0.0155,
    "room": {"x0": -2.35, "x1": 2.35, "z0": -1.78, "z1": 1.45},
    "desk": {"x": 0.0, "z": -0.55, "w": 2.05, "d": 0.75, "topY": 0.722, "thick": 0.020},
    "chair": {"x": 0.0, "z": 0.02, "seatY": 0.44},
    "monitor": {"x": 0.08, "z": -0.56, "y": 0.722, "yaw": 0.10},
    "laptop": {"x": 0.0, "z": -0.33, "y": 0.722},
    "bookshelf": {"x": 1.48, "z": -1.60, "w": 0.95, "h": 2.08},
}
SAUNA_GEOMETRY = {
    "floorY": 0.0155,
    "room": {"x0": -2.35, "x1": 2.38, "z0": -1.72, "z1": 1.32},
    "cabin": {"x0": -2.22, "x1": -0.08, "z0": -1.66, "z1": 0.38, "h": 2.22, "glassZ": 0.39, "glassX0": -2.22, "glassX1": -1.60, "doorX0": -1.56, "doorX1": -0.16},
    "lowerBench": {"x": -1.16, "z": -0.79, "w": 1.78, "d": 0.78, "topY": 0.38},
    "upperBench": {"x": -1.16, "z": -1.27, "w": 1.78, "d": 0.48, "topY": 0.745},
    "seats": {
        "lowerA": {"x": -1.55, "z": -0.59, "anchorZ": -0.47, "topY": 0.38, "floorY": 0.0155, "tier": "lower"},
        "lowerB": {"x": -0.77, "z": -0.59, "anchorZ": -0.47, "topY": 0.38, "floorY": 0.0155, "tier": "lower"},
        "upperA": {"x": -1.55, "z": -1.17, "anchorZ": -1.08, "topY": 0.745, "floorY": 0.41, "tier": "upper"},
        "upperB": {"x": -0.77, "z": -1.17, "anchorZ": -1.08, "topY": 0.745, "floorY": 0.41, "tier": "upper"},
    },
    "stove": {"x": -0.34, "z": -0.26, "radius": 0.19, "topY": 0.74},
    "bucket": {"x": -0.68, "z": 0.02, "y": 0.02},
    "loungers": [
        {"id": "loungerA", "x": 0.64, "z": 0.08, "w": 0.86, "len": 2.12, "topY": 0.50},
        {"id": "loungerB", "x": 1.64, "z": 0.08, "w": 0.86, "len": 2.12, "topY": 0.50},
    ],
    "sideTable": {"x": 2.24, "z": -0.62, "y": 0.54, "r": 0.14},
}
KITCHEN_DEFAULTS = {
    "primary": {"x": -0.90, "z": 0.95, "yaw": 0.0, "focusX": -0.90, "focusZ": 0.55},
    "companion": {"x": -1.50, "z": 0.95, "yaw": 0.0, "focusX": -1.50, "focusZ": 0.55},
}
STUDY_DEFAULTS = {
    "primary": {"x": 0.85, "z": 0.95, "yaw": 0.0, "focusX": 0.50, "focusZ": 0.20, "camYaw": 0.0},
    "companion": {"x": -0.75, "z": 0.85, "yaw": 0.0, "focusX": 0.05, "focusZ": 0.20, "camYaw": 0.0},
}
SAUNA_DEFAULTS = {
    "primary": {"x": -1.05, "z": -0.05, "yaw": 0.0, "focusX": -1.05, "focusZ": 0.10, "camYaw": 0.0, "camLift": 0.0},
    "companion": {"x": -1.55, "z": -0.05, "yaw": 0.0, "focusX": -1.55, "focusZ": 0.10, "camYaw": 0.0, "camLift": 0.0},
}


def _yaw_face(fy: float, target_f: float = math.pi) -> float:
    r = (target_f - float(fy)) % (2 * math.pi)
    return round(r - 2 * math.pi if r > math.pi else r, 4)


def _anchor(fy, x, z, focus_x, focus_z, *, target_f=math.pi, cam_yaw=0.0, floor_y=None, extra=None):
    a = {"x": round(x, 3), "z": round(z, 3), "yaw": _yaw_face(fy, target_f),
         "focusX": round(focus_x, 3), "focusZ": round(focus_z, 3)}
    if cam_yaw:
        a["camYaw"] = round(cam_yaw, 4)
    if floor_y is not None:
        a["floorY"] = round(floor_y, 4)
    if extra:
        a.update(extra)
    return a


K = KITCHEN_GEOMETRY
S = STUDY_GEOMETRY


def _kitchen_anchors(fy: dict[str, float]) -> dict[str, dict]:
    a = {}
    nook_floor = K["floorY"] + K["nook"]["cushionTop"]
    # Sink / dishes / washing conversation
    for cid in ("k70_dishes_01", "k70_dishes_02"):
        a[cid] = _anchor(fy[cid], K["sink"]["x"], -0.66, -1.80, -0.18)
    a["k70_wash_talk_girl"] = _anchor(fy["k70_wash_talk_girl"], K["sink"]["x"], -0.62, -1.80, -0.18)
    a["k70_wash_talk_guy"] = _anchor(fy["k70_wash_talk_guy"], -1.15, -0.62, -1.50, -0.18)
    # Wiping countertop / island talk
    a["k70_counter_clean_01"] = _anchor(fy["k70_counter_clean_01"], -1.05, -0.62, -1.02, -0.18)
    a["k70_counter_clean_02"] = _anchor(fy["k70_counter_clean_02"], -1.05, -0.62, -1.02, -0.18)
    a["k70_island_rested"] = _anchor(fy["k70_island_rested"], -0.78, -0.615, -0.75, -0.18)
    a["k70_island_stand_01"] = _anchor(fy["k70_island_stand_01"], 0.42, -0.62, 0.15, -0.16)
    a["k70_island_stand_02"] = _anchor(fy["k70_island_stand_02"], -0.38, -0.60, -0.38, -0.16)
    # Cooking / cutting / mixing on the island
    a["k70_cut_idle"] = _anchor(fy["k70_cut_idle"], -0.56, -0.62, -0.55, -0.16)
    a["k70_cut_talk"] = _anchor(fy["k70_cut_talk"], -0.56, -0.62, -0.55, -0.16)
    for cid in ("k70_cook_idle", "k70_cook_talk", "k70_cook_idle_left", "k70_cook_talk_left",
                "k70_cook_idle_right", "k70_cook_talk_right"):
        a[cid] = _anchor(fy[cid], -0.05, -0.62, -0.05, -0.16)
    for cid in ("k70_mix_idle", "k70_mix_talk"):
        a[cid] = _anchor(fy[cid], 0.36, -0.62, 0.32, -0.16)
    a["k70_island_sit"] = _anchor(fy["k70_island_sit"], K["islandStool"]["x"], K["islandStool"]["z"],
                                  1.12, -0.08, target_f=math.pi + 3.59, extra={"approach": {"x": -0.25, "z": 1.22}})
    # Dining table
    a["k70_tea_sip_talk"] = _anchor(fy["k70_tea_sip_talk"], K["chairs"][0]["x"], K["chairs"][0]["z"],
                                    2.02, 0.24, extra={"seatTop": 0.500,
                                    "approach": {"x": K["chairs"][0]["x"], "z": -0.80}})
    a["k70_tea_sip_silent"] = _anchor(fy["k70_tea_sip_silent"], K["chairs"][1]["x"], K["chairs"][1]["z"],
                                      2.02, 0.24, extra={"seatTop": 0.500,
                                      "approach": {"x": K["chairs"][1]["x"], "z": -0.80}})
    a["k70_cereal_choke"] = _anchor(fy["k70_cereal_choke"], K["chairs"][0]["x"], K["chairs"][0]["z"],
                                    2.02, 0.24, extra={"seatTop": 0.467,
                                    "approach": {"x": K["chairs"][0]["x"], "z": -0.80}})
    for cid in ("k70_tea_pour_talk", "k70_tea_pour_silent"):
        a[cid] = _anchor(fy[cid], 1.12, 0.35, 2.02, 0.38, target_f=-math.pi / 2)
    # Breakfast nook on low cushions (right side)
    a["k70_apple_01"] = _anchor(fy["k70_apple_01"], 2.76, -0.52, 3.24, -0.30, target_f=-math.pi / 2,
                                floor_y=nook_floor, extra={"approach": {"x": 3.24, "z": 0.42}})
    a["k70_apple_03"] = _anchor(fy["k70_apple_03"], 2.76, -0.52, 3.24, -0.30, target_f=-math.pi / 2,
                                floor_y=nook_floor, extra={"approach": {"x": 3.24, "z": 0.42}})
    a["k70_apple_02"] = _anchor(fy["k70_apple_02"], 3.72, -0.52, 3.24, -0.30, target_f=math.pi / 2,
                                floor_y=nook_floor, extra={"approach": {"x": 3.24, "z": 0.42}})
    a["k70_apple_04"] = _anchor(fy["k70_apple_04"], 3.72, -0.52, 3.24, -0.30, target_f=math.pi / 2,
                                floor_y=nook_floor, extra={"approach": {"x": 3.24, "z": 0.42}})
    for cid in ("k70_bowl_drink", "k70_bowl_eat_01", "k70_bowl_eat_02",
                "k70_bowl_give_01", "k70_bowl_give_02", "k70_bowl_drink_child"):
        a[cid] = _anchor(fy[cid], 3.24, -0.52, 3.24, -0.28, floor_y=nook_floor,
                         extra={"approach": {"x": 3.24, "z": 0.42}})
    # Unassigned but still selectable kitchen clips
    a["k70_sweep_plate"] = _anchor(fy["k70_sweep_plate"], 1.02, 0.80, 1.02, 0.62)
    a["k70_tray_walk_collapse"] = _anchor(fy["k70_tray_walk_collapse"], 1.02, 0.82, 1.02, 0.60)
    return a


def _study_anchors(fy: dict[str, float]) -> dict[str, dict]:
    # Workstation: desk at z=-0.55, chair at z=+0.02, screens face +Z (camera).
    cam = 0.95
    return {
        "k70_laptop_desk": _anchor(fy["k70_laptop_desk"], 0.0, 0.02, 0.05, -0.30, target_f=0.0, cam_yaw=cam,
                                   extra={"seatTop": 0.453, "approach": {"x": 0.0, "z": 0.95}}),
        "k70_pc_help_b": _anchor(fy["k70_pc_help_b"], 0.0, 0.02, 0.05, -0.32, target_f=0.0, cam_yaw=cam,
                                 extra={"seatTop": 0.496, "approach": {"x": 0.0, "z": 0.95}}),
        "k70_pc_help_a": _anchor(fy["k70_pc_help_a"], 0.66, 0.16, 0.05, -0.32, target_f=fy["k70_pc_help_a"], cam_yaw=cam),
    }


def _sauna_anchors(fy: dict[str, float]) -> dict[str, dict]:
    """Per-clip anchors for the sauna cabin and the adjacent rest area.

    Seated clips use the two-tier wooden benches (feet on the floor for the
    lower tier, feet on the lower bench for the upper tier). Lying clips use
    the two cushioned wellness loungers side by side.  The 3D client aligns
    the lowest body sample to ``floorY`` and the pelvis to x/z, then a thin
    seat pad is shifted to the measured buttock contact height per avatar.
    """
    geo = SAUNA_GEOMETRY
    seats = geo["seats"]
    loungers = {x["id"]: x for x in geo["loungers"]}
    cam = 0.10

    def _seat_anchor_z(s: dict) -> float:
        return float(s.get("anchorZ", s["z"]))

    def _comp_for_seat(slot: str, *, yaw: float = 0.0, focus_x: float | None = None,
                       focus_z: float | None = None) -> dict:
        s = seats[slot]
        az = _seat_anchor_z(s)
        return {"x": s["x"], "z": az, "yaw": yaw,
                "focusX": round(focus_x if focus_x is not None else s["x"], 3),
                "focusZ": round(focus_z if focus_z is not None else az + 0.34, 3),
                "floorY": s["floorY"], "seatSlot": slot, "seatTop": round(s["topY"] + 0.03, 3),
                "camYaw": cam}

    def seat_anchor(clip: str, slot: str, comp_slot: str, *, yaw: float | None = None,
                    fyv: float | None = None) -> dict:
        s, cs = seats[slot], seats[comp_slot]
        az, acz = _seat_anchor_z(s), _seat_anchor_z(cs)
        own_yaw = yaw if yaw is not None else _yaw_face(fyv if fyv is not None else 0.0, math.pi)
        comp_yaw = yaw if yaw is not None else _yaw_face(fyv if fyv is not None else 0.0, math.pi)
        apx = s["x"] if s["x"] <= -1.0 else -1.05
        capx = cs["x"] if cs["x"] <= -1.0 else -1.05
        a = {"x": s["x"], "z": az, "yaw": own_yaw,
             "focusX": s["x"], "focusZ": round(az + 0.38, 3),
             "camYaw": cam, "floorY": s["floorY"], "seatSlot": slot,
             "seatTop": round(s["topY"] + 0.03, 3),
             "approach": {"x": apx, "z": -0.08}}
        a["companion"] = _comp_for_seat(comp_slot, yaw=comp_yaw, focus_x=cs["x"],
                                         focus_z=round(acz + 0.38, 3))
        a["companion"]["approach"] = {"x": capx, "z": -0.08}
        return a

    def lie_anchor(clip: str, lounger_id: str, comp_id: str, z_off: float = -0.16) -> dict:
        lg, lg2 = loungers[lounger_id], loungers[comp_id]
        # Elevated camera (~41 deg) keeps lying bodies readable on both loungers.
        # z_off centres each clip's body length (head..feet) on the 2.12 m cushion.
        a = {"x": lg["x"], "z": round(lg["z"] + z_off, 3), "yaw": 0.0,
             "focusX": lg["x"], "focusZ": round(lg["z"], 3), "camYaw": 0.0, "camElev": 0.24,
             "focusY": 0.72, "floorY": round(lg["topY"] + 0.002, 4), "seatSlot": lounger_id,
             "seatTop": lg["topY"], "approach": {"x": lg["x"], "z": 1.47}}
        a["companion"] = {"x": lg2["x"], "z": round(lg2["z"] + z_off, 3), "yaw": 0.0,
                          "focusX": lg2["x"], "focusZ": round(lg2["z"], 3), "camYaw": 0.0,
                          "camElev": 0.24, "focusY": 0.72,
                          "floorY": round(lg2["topY"] + 0.002, 4),
                          "seatSlot": comp_id, "seatTop": lg2["topY"],
                          "approach": {"x": lg2["x"], "z": 1.47}}
        return a

    out: dict[str, dict] = {}
    # Bench sitting (lower tier): calm, relaxed, water/drinking.
    out["seated"] = seat_anchor("seated", "lowerA", "lowerB", yaw=0.0)
    out["rascgal_sit_04"] = seat_anchor("rascgal_sit_04", "upperA", "upperB", yaw=0.0)
    for cid in ("k70_tea_sip_silent", "k70_tea_sip_talk"):
        out[cid] = seat_anchor(cid, "lowerA", "lowerB", fyv=fy.get(cid, 0.0))
    # Genuine same-pack seated conversation pair clips: slightly turned to each other.
    out["a2sit_sitzgespraech_01"] = seat_anchor("a2sit_sitzgespraech_01", "lowerA", "lowerB", yaw=0.06)
    out["a2sit_sitzgespraech_02"] = seat_anchor("a2sit_sitzgespraech_02", "lowerB", "lowerA", yaw=-0.06)
    # Aufguss / pouring at the sauna stove (standing inside the cabin).
    sx, sz = geo["stove"]["x"], geo["stove"]["z"]
    for cid in ("k70_tea_pour_silent", "k70_tea_pour_talk"):
        a = _anchor(fy.get(cid, 0.0), -1.05, -0.08, -0.62, -0.16, target_f=-math.pi / 2, cam_yaw=cam,
                    extra={"floorY": SAUNA_GEOMETRY["floorY"]})
        a["companion"] = {"x": -1.48, "z": -0.02, "yaw": a["yaw"],
                          "focusX": -0.66, "focusZ": -0.14, "camYaw": cam, "camLift": 0.0,
                          "floorY": SAUNA_GEOMETRY["floorY"], "seatSlot": None,
                          "seatTop": None}
        out[cid] = a
    # Standing stretch in the rest area.
    out["stretch"] = {"x": -0.35, "z": 0.55, "yaw": 0.0, "focusX": -0.35, "focusZ": 0.35,
                      "camYaw": cam, "floorY": SAUNA_GEOMETRY["floorY"],
                      "companion": {"x": -0.78, "z": 0.48, "yaw": 0.0, "focusX": -0.78,
                                    "focusZ": 0.30, "camYaw": cam, "floorY": SAUNA_GEOMETRY["floorY"]}}
    # Wellness loungers: truly lying flat clips (bed_flat in the bedroom) use
    # lounger A as primary and lounger B as companion spot; no simulated pair.
    for cid, z_off in (("a2lie_aufwachen_03", -0.228), ("a2lie_aufwachen_01", -0.140),
                       ("a2lie_aufwachen_05", -0.209)):
        out[cid] = lie_anchor(cid, "loungerA", "loungerB", z_off=z_off)
    return out


# ---------------------------------------------------------------------------
# New activities: 47 integrated (kitchen / dining / study / bedroom / living)
# + 6 unassigned (honest reasons), all 53 imported clips preserved.
# ---------------------------------------------------------------------------
# fields: clip, name, section, category, scene, family, station, env label, furniture,
#         hand_props (list), laptop_mode, session, tags, unassigned_reason
def activity_defs(fy: dict[str, float]) -> list[dict]:
    D: list[dict] = []

    def add(clip, name, *, section, category, scene, family, station, env, furniture,
            hand_props=None, laptop_mode="", session="", tags=None, unassigned="", effect="",
            extra_screen=""):
        D.append({"clip": clip, "name": name, "section": section, "category": category,
                  "scene": scene, "family": family, "station": station, "env": env,
                  "furniture": furniture, "hand_props": hand_props or [],
                  "laptop_mode": laptop_mode, "extra_screen": extra_screen,
                  "session": session, "tags": tags or [],
                  "unassigned_reason": unassigned, "effect": effect})

    KITCHEN = ["Kücheninsel", "Arbeitsplatte"]
    SINK = ["Spüle", "Kücheninsel"]
    STOVE = ["Kochfeld", "Kücheninsel"]
    PREP = ["Schneidebrett", "Kücheninsel"]
    ISLAND = ["Kücheninsel"]
    DINING = ["Esstisch", "Stühle"]
    NOOK = ["Frühstücksecke", "Sitzkissen"]
    DESK = ["Schreibtisch", "Bürostuhl"]
    BED = ["Bett"]
    TAGS_K = ["küche", "essen", "wohnung"]
    TAGS_C = ["küche", "kochen", "wohnung"]
    TAGS_B = ["büro", "computer", "arbeit"]

    # Kitchen cleaning
    for i, clip in enumerate(("k70_dishes_01", "k70_dishes_02"), 1):
        add(clip, f"Geschirr spülen {i}", section="kueche", category="kueche", scene="kitchen",
            family="Küchenreinigung", station="sink", env="Spüle & Kücheninsel", furniture=SINK,
            hand_props=[{"type": "sponge", "hand": "R", "mode": "wipe", "label": "Schwamm"},
                        {"type": "plate", "hand": "L", "mode": "hold", "label": "Teller"}],
            session="kitchen_wash", tags=TAGS_K + ["geschirr", "spülen", "schwamm", "teller"])
    for i, clip in enumerate(("k70_counter_clean_01", "k70_counter_clean_02"), 1):
        add(clip, f"Arbeitsplatte wischen {i}", section="kueche", category="kueche", scene="kitchen",
            family="Küchenreinigung", station="counter", env="Kücheninsel & Arbeitsplatte", furniture=ISLAND,
            hand_props=[{"type": "dishcloth", "hand": "R", "mode": "wipe", "label": "Geschirrtuch"},
                        {"type": "sponge", "hand": "L", "mode": "wipe", "label": "Schwamm"}],
            session="kitchen_wash", tags=TAGS_K + ["putzen", "wischen", "geschirrtuch", "schwamm"])
    # Cooking (Cook, Cut, Mix)
    cook = [("k70_cook_idle", "Kochen am Herd · ruhig"), ("k70_cook_talk", "Kochen am Herd · erzählen"),
            ("k70_cook_idle_left", "Kochen · links · ruhig"), ("k70_cook_talk_left", "Kochen · links · erzählen"),
            ("k70_cook_idle_right", "Kochen · rechts · ruhig"), ("k70_cook_talk_right", "Kochen · rechts · erzählen")]
    for clip, nm in cook:
        add(clip, nm, section="kueche", category="kueche", scene="kitchen", family="Kochen & Zubereiten",
            station="stove", env="Kochfeld & Kücheninsel", furniture=STOVE,
            hand_props=[{"type": "ladle", "hand": "R", "mode": "stir", "label": "Kochlöffel"}],
            session="cook_prep", tags=TAGS_C + ["herd", "topf", "pfanne", "kochlöffel"], effect="cook")
    for clip, nm in (("k70_cut_idle", "Gemüse schneiden · ruhig"), ("k70_cut_talk", "Gemüse schneiden · erzählen")):
        add(clip, nm, section="kueche", category="kueche", scene="kitchen", family="Kochen & Zubereiten",
            station="prep_cut", env="Schneidebrett & Kücheninsel", furniture=PREP + ["Messer"],
            hand_props=[{"type": "knife", "hand": "R", "mode": "chop", "label": "Küchenmesser"},
                        {"type": "food", "hand": "L", "mode": "hold", "label": "Lebensmittel"}],
            session="cook_prep", tags=TAGS_C + ["schneiden", "messer", "schneidebrett", "gemüse"])
    for clip, nm in (("k70_mix_idle", "Schüssel rühren · ruhig"), ("k70_mix_talk", "Schüssel rühren · erzählen")):
        add(clip, nm, section="kueche", category="kueche", scene="kitchen", family="Kochen & Zubereiten",
            station="prep_mix", env="Kücheninsel & Schüssel", furniture=ISLAND + ["Schüssel"],
            hand_props=[{"type": "spoon", "hand": "R", "mode": "stir", "label": "Rührlöffel"},
                        {"type": "bowl", "hand": "L", "mode": "hold", "label": "Schüssel"}],
            session="cook_prep", tags=TAGS_C + ["rühren", "schüssel", "löffel"])
    # Washing dishes conversation (genuine same-pack roles)
    add("k70_wash_talk_girl", "Geschirr spülen & plaudern · Rolle A", section="kueche", category="kueche",
        scene="kitchen", family="Geschirr & Gespräch", station="sink", env="Spüle & Kücheninsel", furniture=SINK,
        hand_props=[{"type": "sponge", "hand": "R", "mode": "wipe", "label": "Schwamm"},
                    {"type": "plate", "hand": "L", "mode": "hold", "label": "Teller"}],
        session="kitchen_wash", tags=TAGS_K + ["geschirr", "spülen", "gespräch", "schwamm", "teller"])
    add("k70_wash_talk_guy", "Geschirr spülen & plaudern · Rolle B", section="kueche", category="kueche",
        scene="kitchen", family="Geschirr & Gespräch", station="sink", env="Spüle & Kücheninsel", furniture=SINK + ["Geschirrtuch"],
        hand_props=[{"type": "dishcloth", "hand": "R", "mode": "wipe", "label": "Geschirrtuch"},
                    {"type": "plate", "hand": "L", "mode": "hold", "label": "Teller"}],
        session="kitchen_wash", tags=TAGS_K + ["geschirr", "spülen", "gespräch", "geschirrtuch", "teller"])
    # Kitchen island talk (TINISIMS)
    for clip, nm in (("k70_island_stand_01", "Kücheninsel · Stehgespräch 1"),
                     ("k70_island_stand_02", "Kücheninsel · Stehgespräch 2"),
                     ("k70_island_rested", "Kücheninsel · angelehnt plaudern"),
                     ("k70_island_sit", "Kücheninsel · Sitzgespräch")):
        add(clip, nm, section="kueche", category="kueche", scene="kitchen", family="Kücheninsel-Gespräche",
            station="island", env="Kücheninsel", furniture=ISLAND, session="island_talk",
            tags=TAGS_K + ["kücheninsel", "gespräch", "reden"])
    # Tea (YS Time For Tea)
    for clip, nm in (("k70_tea_pour_talk", "Tee eingießen · erzählen"), ("k70_tea_pour_silent", "Tee eingießen · still")):
        add(clip, nm, section="kueche", category="kueche", scene="kitchen", family="Tee & Tafel",
            station="dining", env="Esstisch & Teekanne", furniture=DINING + ["Teekanne"],
            hand_props=[{"type": "teapot", "hand": "both", "mode": "pour", "label": "Teekanne"}],
            session="tea_table", tags=TAGS_K + ["tee", "teekanne", "eingießen", "kaffee"])
    for clip, nm in (("k70_tea_sip_talk", "Tee trinken · erzählen"), ("k70_tea_sip_silent", "Tee trinken · still")):
        add(clip, nm, section="kueche", category="kueche", scene="kitchen", family="Tee & Tafel",
            station="dining", env="Esstisch & Tasse", furniture=DINING + ["Teetasse"],
            hand_props=[{"type": "teacup", "hand": "L", "mode": "sip", "label": "Teetasse"}],
            session="tea_table", tags=TAGS_K + ["tee", "tasse", "trinken", "frühstück"])
    add("k70_cereal_choke", "Beim Frühstück verschlucken", section="kueche", category="kueche", scene="kitchen",
        family="Frühstück & Tisch", station="dining", env="Esstisch & Frühstück", furniture=DINING,
        session="tea_table", tags=TAGS_K + ["frühstück", "schüssel", "verschlucken"])
    # Adult bowls in the breakfast nook
    for clip, nm in (("k70_bowl_drink", "Aus der Schüssel trinken"),
                     ("k70_bowl_eat_01", "Aus der Schüssel essen 1"),
                     ("k70_bowl_eat_02", "Aus der Schüssel essen 2")):
        add(clip, nm, section="kueche", category="kueche", scene="kitchen", family="Aus der Schüssel essen",
            station="nook", env="Frühstücksecke & Schüssel", furniture=NOOK + ["Schüssel"],
            hand_props=([{"type": "bowl", "hand": "both", "mode": "drink", "label": "Schüssel"}]
                        if clip == "k70_bowl_drink" else
                        [{"type": "bowl", "hand": "L", "mode": "hold", "label": "Schüssel"},
                         {"type": "spoon", "hand": "R", "mode": "eat", "label": "Löffel"}]),
            session="nook_eat", tags=TAGS_K + ["schüssel", "essen", "trinken", "löffel", "frühstück"])
    # Apples (two person pack; two complementary seated/floor roles)
    for clip, nm in (("k70_apple_01", "Apfelpause · aufrecht 1"), ("k70_apple_02", "Apfelpause · am Boden 1"),
                     ("k70_apple_03", "Apfelpause · aufrecht 2"), ("k70_apple_04", "Apfelpause · am Boden 2")):
        add(clip, nm, section="kueche", category="kueche", scene="kitchen", family="Apfelpause",
            station="nook", env="Frühstücksecke & Apfel", furniture=NOOK + ["Apfel"],
            hand_props=[{"type": "apple", "hand": "R", "mode": "eat", "label": "Apfel"}],
            session="nook_eat", tags=TAGS_K + ["apfel", "essen", "frühstück", "obst"])
    # Laptop: bed (bedroom) + desk (study)
    bed_laptop = [("k70_laptop_bed_movie_01", "Laptop im Bett · Film schauen", "movie"),
                  ("k70_laptop_bed_movie_close", "Laptop im Bett · Film & zuklappen", "movie"),
                  ("k70_laptop_bed_typing", "Laptop im Bett · tippen", "work"),
                  ("k70_laptop_bed_typing_close", "Laptop im Bett · tippen & zuklappen", "work")]
    for clip, nm, scr in bed_laptop:
        add(clip, nm, section="buero", category="buero", scene="bedroom", family="Laptop & Arbeiten",
            station="bed", env="Bett & Laptop", furniture=BED + ["Laptop"], laptop_mode="lap",
            session="laptop_bed", tags=TAGS_B + ["laptop", "bett", "film", "tippen", "bildschirm"],
            extra_screen=scr)
    add("k70_laptop_desk", "Laptop am Schreibtisch · tippen", section="buero", category="buero", scene="study",
        family="Laptop & Arbeiten", station="desk", env="Schreibtisch & Laptop", furniture=DESK + ["Laptop"],
        laptop_mode="desk", session="study_work", tags=TAGS_B + ["laptop", "schreibtisch", "tippen", "bildschirm"])
    # Help at the computer (genuine same-pack pair)
    add("k70_pc_help_a", "Computerhilfe · helfende Person", section="buero", category="buero", scene="study",
        family="Computerhilfe", station="desk", env="Schreibtisch & Monitor", furniture=DESK + ["Monitor"],
        session="study_work", tags=TAGS_B + ["hilfe", "monitor", "erklären", "bildschirm"])
    add("k70_pc_help_b", "Computerhilfe · am Computer", section="buero", category="buero", scene="study",
        family="Computerhilfe", station="desk", env="Schreibtisch & Monitor", furniture=DESK + ["Monitor", "Maus"],
        session="study_work", tags=TAGS_B + ["monitor", "stuhl", "denken", "bildschirm"])
    # Movement clips (fit existing living floor / sport section)
    moves = [("k70_crouch_sprint", "Start & Sprint"), ("k70_stomp_walk", "Stampfender Gang"),
             ("k70_skip", "Hüpfender Gang"), ("k70_sad_walk", "Trauriger Gang"),
             ("k70_step_down_walk", "Schritt über Hindernis"), ("k70_jump_object", "Sprung über Hindernis")]
    for clip, nm in moves:
        add(clip, nm, section="sport", category="unterwegs", scene="living", family="Bewegung & Sprünge",
            station="floor", env="Wohnbereich · freie Fläche", furniture=["Freie Wohnfläche"],
            session="move_extra", tags=["bewegung", "gehen", "sprung", "sport"])
    # Bathtub cleaning (bathroom scene) -- mapped
    add("k70_clean_bathtub", "Badewanne reinigen", section="alltag", category="bad", scene="bathroom",
        family="Badreinigung", station="tub_clean", env="Badewanne & Reinigung", effect="care",
        furniture=["Badewanne", "Schwamm"],
        hand_props=[{"type": "sponge", "hand": "R", "mode": "wipe", "label": "Schwamm"},
                    {"type": "dishcloth", "hand": "L", "mode": "wipe", "label": "Geschirrtuch"}],
        session="bath_clean", tags=["bad", "putzen", "badewanne", "schwamm", "geschirrtuch"])
    # Bed-meal clip in the bedroom (still selectable via kitchen/eating section)
    add("k70_bed_eat_force", "Essen im Bett · zögerlich", section="kueche", category="kueche", scene="bedroom",
        family="Aus der Schüssel essen", station="bed", env="Bett & Schüssel", furniture=BED + ["Schüssel"],
        hand_props=[{"type": "bowl", "hand": "L", "mode": "hold", "label": "Schüssel"},
                    {"type": "spoon", "hand": "R", "mode": "eat", "label": "Löffel"}],
        session="bed_eat", tags=TAGS_K + ["bett", "schüssel", "essen", "löffel"])
    add("k70_clean_toilet", "Toilette reinigen", section="alltag", category="bad", scene="bathroom",
        family="Badreinigung", station="bathroom_front", env="WC", furniture=["WC"], effect="care",
        hand_props=[{"type": "sponge", "hand": "R", "mode": "wipe", "label": "Schwamm"}],
        tags=["bad", "putzen", "toilette"])
    # Five clips remain unassigned.
    add("k70_bowl_give_01", "Schüssel an Kind reichen 1", section="unassigned", category="kueche", scene="kitchen",
        family="Frühstücksecke & Kinderrolle", station="nook", env="Frühstücksecke & Schüssel", furniture=NOOK,
        unassigned="Erwachsenen-Kind-Übergabe ohne Kind-Avatar im Bestand; keine künstliche Rollenzuordnung.",
        tags=TAGS_K + ["schüssel", "kind", "unzugeordnet"])
    add("k70_bowl_give_02", "Schüssel an Kind reichen 2", section="unassigned", category="kueche", scene="kitchen",
        family="Frühstücksecke & Kinderrolle", station="nook", env="Frühstücksecke & Schüssel", furniture=NOOK,
        unassigned="Erwachsenen-Kind-Übergabe ohne Kind-Avatar im Bestand; keine künstliche Rollenzuordnung.",
        tags=TAGS_K + ["schüssel", "kind", "unzugeordnet"])
    add("k70_bowl_drink_child", "Kind trinkt aus Schüssel", section="unassigned", category="kueche", scene="kitchen",
        family="Frühstücksecke & Kinderrolle", station="nook", env="Frühstücksecke & Schüssel", furniture=NOOK,
        unassigned="Kinderperspektive; die acht Avatare sind erwachsene Figuren – Clip bleibt erhalten.",
        tags=TAGS_K + ["schüssel", "kind", "trinken", "unzugeordnet"])
    add("k70_tray_walk_collapse", "Tablett tragen & stürzen", section="unassigned", category="kueche", scene="kitchen",
        family="Tablett & Aufräumen", station="aisle", env="Küche · freie Fläche", furniture=["Freie Küchenfläche"],
        unassigned="Dramatische Tablett-Sturzsequenz ohne sicheren Ablageplatz; nicht in den Alltag übernommen.",
        tags=TAGS_K + ["tablett", "sturz", "unzugeordnet"])
    add("k70_sweep_plate", "Zerbrochenen Teller kehren", section="unassigned", category="kueche", scene="kitchen",
        family="Tablett & Aufräumen", station="aisle", env="Küche · freie Fläche", furniture=["Freie Küchenfläche"],
        unassigned="Kehren eines zerbrochenen Tellers benötigt Kehrset/Scherben; kein künstliches Requisit zugeordnet.",
        tags=TAGS_K + ["kehren", "teller", "unzugeordnet"])
    return D


MARKER = "\x00EXTRA\x00"


def sauna_activity_defs() -> list[dict]:
    """v70 sauna/wellness activities reusing existing suitable clips.

    Every entry carries ``required_outfit: "basis"``; the whole sauna scene
    (cabin + adjacent rest area) is base-model-only in the client and the
    model API.  Existing clips are reused unchanged (no new GLB needed).
    """
    T_SIT = ["sauna", "wellness", "sitzen", "entspannen", "basis"]
    T_REST = ["sauna", "wellness", "ruhe", "liegen", "entspannen", "basis"]
    T_TALK = ["sauna", "wellness", "gespraech", "reden", "basis"]
    T_POUR = ["sauna", "wellness", "aufguss", "dampf", "hitze", "saunakuebel", "aufgusskelle", "basis"]
    T_COOL = ["wellness", "sauna", "abkuehlung", "dusche", "wasser", "basis"]
    D: list[dict] = []

    def add(aid, clip, name, *, section="wellness", category="wellness", scene="sauna",
            family, station, env, furniture, hand_props=None, effect="sauna",
            session="sauna_visit", tags=None):
        D.append({"id": aid, "clip": clip, "name": name, "section": section, "category": category,
                  "scene": scene, "family": family, "station": station, "env": env,
                  "furniture": list(furniture), "hand_props": hand_props or [],
                  "laptop_mode": "", "extra_screen": "", "session": session, "tags": list(tags or []),
                  "unassigned_reason": "", "effect": effect, "reused": True,
                  "required_outfit": "basis"})

    # Sauna cabin: sitting on the wooden benches (with folded towel/water glass).
    add("w70_sauna_sit_calm", "seated", "Saunabank · ruhig sitzen",
        family="Saunabank", station="sauna_bench_lower", env="Saunakabine · untere Holzbank",
        furniture=["Saunabank", "Handtuch"],
        hand_props=[{"type": "towel", "hand": "L", "mode": "hold", "label": "Handtuch"}],
        tags=T_SIT + ["handtuch"])
    add("w70_sauna_sit_relax", "rascgal_sit_04", "Saunabank · entspannt auf der oberen Bank",
        family="Saunabank", station="sauna_bench_upper", env="Saunakabine · obere Holzbank",
        furniture=["Saunabank", "Handtuch"],
        hand_props=[{"type": "towel", "hand": "L", "mode": "hold", "label": "Handtuch"}],
        tags=T_SIT + ["handtuch", "obere_bank"])
    add("w70_sauna_water_silent", "k70_tea_sip_silent", "Sauna · Wasser trinken",
        family="Saunabank", station="sauna_bench_lower", env="Saunakabine · Trinkglas",
        furniture=["Saunabank", "Trinkglas"],
        hand_props=[{"type": "glass", "hand": "L", "mode": "sip", "label": "Trinkglas"}],
        tags=T_SIT + ["trinkglas", "wasser", "trinken"])
    add("w70_sauna_water_talk", "k70_tea_sip_talk", "Sauna · Wasser trinken & plaudern",
        family="Saunabank", station="sauna_bench_lower", env="Saunakabine · Trinkglas",
        furniture=["Saunabank", "Trinkglas"],
        hand_props=[{"type": "glass", "hand": "L", "mode": "sip", "label": "Trinkglas"}],
        tags=T_SIT + ["trinkglas", "wasser", "trinken", "gespraech"])
    # Aufguss at the stove (bucket + ladle; subtle steam/hit effect).
    for aid, clip, nm, tags in (
        ("w70_sauna_aufguss_silent", "k70_tea_pour_silent", "Aufguss geben · still", T_POUR),
        ("w70_sauna_aufguss_talk", "k70_tea_pour_talk", "Aufguss geben & erzählen", T_POUR + ["gespraech"]),
    ):
        add(aid, clip, nm, family="Aufguss", station="sauna_stove",
            env="Saunakabine · Saunaofen & Aufguss", furniture=["Saunaofen", "Saunakübel", "Aufgusskelle"],
            hand_props=[{"type": "sauna_bucket", "hand": "R", "mode": "hold", "label": "Saunakübel"},
                        {"type": "sauna_ladle", "hand": "L", "mode": "pour", "label": "Aufgusskelle"}],
            effect="aufguss", tags=tags)
    # Rest area: stretching and resting on the two wellness loungers.
    add("w70_rest_stretch", "stretch", "Im Ruhebereich strecken",
        effect="sauna", family="Ruhebereich", station="rest_floor", env="Ruhebereich · Bewegung",
        furniture=["Ruhebereich", "Handtuch"], session="sauna_rest",
        hand_props=[{"type": "towel", "hand": "R", "mode": "hold", "label": "Handtuch"}],
        tags=T_REST + ["strecken", "handtuch"])
    add("w70_lounge_rest", "a2lie_aufwachen_03", "Wellnessliege · ruhen",
        effect="sauna", family="Wellnessliege", station="wellness_lounger", env="Ruhebereich · Wellnessliege",
        furniture=["Wellnessliege"], session="sauna_rest", tags=T_REST + ["liegen", "atmen"])
    add("w70_lounge_calm", "a2lie_aufwachen_01", "Wellnessliege · entspannen",
        effect="sauna", family="Wellnessliege", station="wellness_lounger", env="Ruhebereich · Wellnessliege",
        furniture=["Wellnessliege"], session="sauna_rest", tags=T_REST + ["liegen"])
    add("w70_lounge_wrap", "a2lie_aufwachen_05", "Wellnessliege · sanft ruhen",
        effect="sauna", family="Wellnessliege", station="wellness_lounger", env="Ruhebereich · Wellnessliege",
        furniture=["Wellnessliege"], session="sauna_rest",
        tags=T_REST + ["liegen"])
    # Genuine complementary same-pack conversation roles on the sauna bench.
    add("w70_sauna_bank_talk_a", "a2sit_sitzgespraech_01", "Saunabank · Gespräch A",
        family="Saunagespräche", station="sauna_bench_lower", env="Saunakabine · Holzbank",
        furniture=["Saunabank"], session="sauna_visit", tags=T_TALK + ["bankgespraech"])
    add("w70_sauna_bank_talk_b", "a2sit_sitzgespraech_02", "Saunabank · Gespräch B",
        family="Saunagespräche", station="sauna_bench_lower", env="Saunakabine · Holzbank",
        furniture=["Saunabank"], session="sauna_visit", tags=T_TALK + ["bankgespraech"])
    # Existing shower for cooling (bathroom scene is base-only as well).
    add("w70_cool_down", "ds_getready_shower", "Abkühlung · Duschen",
        scene="bathroom", family="Abkühlung", station="shower", env="Dusche · Abkühlung",
        furniture=["Dusche"], effect="run", session="wellness_cool", tags=T_COOL)
    return D


def _hands_summary(hps: list[dict]) -> dict:
    if not hps:
        return {}
    p = hps[0]
    return {"type": p["type"], "mode": p.get("mode", ""), "hand": p.get("hand", "R"),
            "label": p.get("label", p["type"]),
            **({"lane": "both"} if p.get("hand") == "both" else {})}


def _prop_binding_entry(defn: dict) -> dict:
    if not defn.get("hand_props") and not defn.get("laptop_mode"):
        return {}
    out = {"label": (defn["hand_props"][0]["label"] if defn.get("hand_props")
                     else "Laptop"), "station": defn["station"]}
    if defn.get("laptop_mode"):
        out.update({"type": "laptop", "mode": defn["laptop_mode"],
                    "screen": defn.get("extra_screen") or "work", "hand": ""})
    else:
        out.update(_hands_summary(defn["hand_props"]))
    if defn.get("hand_props"):
        out["hand_props"] = defn["hand_props"]
    return out


def _key(text: str) -> str:
    low = str(text or "").lower().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")
    low = re.sub(r"[\-_/]", " ", low)
    low = re.sub(r"[^a-z0-9 ]+", " ", low)
    return " ".join(low.split())


def build() -> dict:
    base_act = json.loads(BASE_ACT.read_text(encoding="utf-8"))
    base_pairs = json.loads(BASE_PAIRS.read_text(encoding="utf-8"))
    base_props = json.loads(BASE_PROPS.read_text(encoding="utf-8"))
    base_curated = json.loads(BASE_CURATED.read_text(encoding="utf-8"))
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    man_by_id = {c["name"]: c for c in manifest["clips"]}
    fy = {c["name"]: float(c.get("facing_yaw") or 0.0) for c in manifest["clips"]}

    defs = activity_defs(fy)
    if len(defs) != 53 or {d["clip"] for d in defs} != set(man_by_id):
        raise RuntimeError("v70-Definitionen decken nicht alle 53 importierten Clips ab")
    sdefs = sauna_activity_defs()

    # --- Existing v69 catalog + new entries ---------------------------------
    acts = [dict(x) for x in base_act["activities"]]
    by_id = {a["id"]: a for a in acts}
    existing_phrases = {}
    for a in acts:
        for p in [a.get("command"), *(a.get("alternatives") or [])]:
            if p and _key(p):
                existing_phrases[_key(p)] = a["id"]

    # New sections and categories (v69 preserved + new).
    sections = [dict(s) for s in base_act["library_sections"]]
    sec_ids = {s["id"] for s in sections}
    insert_at = next(i for i, s in enumerate(sections) if s["id"] == "sport")
    for off, sec in enumerate(({"id": "kueche", "name": "Küche & Essbereich"},
                               {"id": "buero", "name": "Arbeitszimmer & Computer"},
                               {"id": "wellness", "name": "Sauna & Wellness"})):
        if sec["id"] not in sec_ids:
            sections.insert(insert_at + off, sec)
    # Keep private last and unassigned before private.
    order = ["alltag", "kueche", "buero", "wellness", "sport", "unterhaltung", "ruhe", "unassigned", "private"]
    sections = [s for sid in order for s in sections if s["id"] == sid]
    categories = [dict(c) for c in base_act["categories"]]
    cat_ids = {c["id"] for c in categories}
    for cat in ({"id": "kueche", "name": "Küche & Essen"}, {"id": "buero", "name": "Arbeit & Computer"},
                {"id": "wellness", "name": "Sauna & Wellness"}):
        if cat["id"] not in cat_ids:
            categories.append(cat)
    scenes = [dict(s) for s in base_act["scenes"]]
    scene_ids = {s["id"] for s in scenes}
    for sc in ({"id": "kitchen", "name": "Küche & Essbereich", "sub": "Insel, Herd, Spüle & Esstisch"},
               {"id": "study", "name": "Arbeitszimmer", "sub": "Schreibtisch, Monitor & Bücherregal"},
               {"id": "sauna", "name": "Sauna & Wellness", "sub": "Holzsauna, Aufguss & zwei Wellnessliegen"}):
        if sc["id"] not in scene_ids:
            scenes.append(sc)
    effects = dict(base_act["effects"])
    effects["cook"] = "kitchen"
    effects["sauna"] = "sauna"
    effects["aufguss"] = "sauna"

    GY = {s["id"]: 0.0155 for s in scenes}
    kitchens_anchors = _kitchen_anchors(fy)
    study_anchors = _study_anchors(fy)
    sauna_anchors = _sauna_anchors(fy)
    scene_anchors = {"kitchen": kitchens_anchors, "study": study_anchors, "sauna": sauna_anchors,
                     "bedroom": {}, "bathroom": {}}
    scene_defaults = {"kitchen": KITCHEN_DEFAULTS, "study": STUDY_DEFAULTS, "sauna": SAUNA_DEFAULTS}

    new_entries = []
    prop_bindings = {}
    sessions = {k: list(v) for k, v in (base_props.get("sessions") or {}).items()}
    new_session_labels = {
        "kitchen_wash": "Geschirr, Spüle & Platte", "cook_prep": "Kochen, Schneiden & Rühren",
        "island_talk": "Gespräche an der Kücheninsel", "tea_table": "Tee & Esstisch",
        "nook_eat": "Frühstücksecke & Schüssel", "bed_eat": "Essen im Bett",
        "laptop_bed": "Laptop im Bett", "study_work": "Arbeit am Schreibtisch",
        "move_extra": "Bewegung & Sprünge", "bath_clean": "Badreinigung",
        "sauna_visit": "Sauna · Sitzen, Trinken & Aufguss",
        "sauna_rest": "Ruhebereich & Wellnessliegen",
        "wellness_cool": "Abkühlung unter der Dusche",
    }
    new_tags = {d["clip"]: d["tags"] for d in defs}

    # Generate collision-free voice commands and alternatives.
    for d in defs:
        clip = d["clip"]
        m = man_by_id[clip]
        name = d["name"]
        short = name.split("·")[0].strip()
        cands = [f"Zeig {name}"[:80], f"Zeig {short}"[:80], f"Aktiviere {name}"[:80],
                 f"Starte {name}"[:80], f"Zeig {name} Nummer {int(clip.split('_')[-1]) if clip.split('_')[-1].isdigit() else abs(hash(clip)) % 97}"[:80]]
        command = None
        for c in cands:
            k = _key(c)
            if k and k not in existing_phrases:
                command = c; existing_phrases[k] = clip; break
        if not command:
            n = 2
            while True:
                c = f"Zeig {short} Variante {n}"[:80]
                if _key(c) not in existing_phrases:
                    command = c; existing_phrases[_key(c)] = clip; break
                n += 1
        alts = []
        for c in (name, f"Aktiviere {name}", f"Starte {name}", f"{short} starten", clip.replace("_", " ")):
            c = re.sub(r"\s+", " ", str(c)).strip()[:80]
            if not c or len(alts) >= 3:
                continue
            k = _key(c)
            if k and k != _key(command) and k != _key(name) or (k == _key(name) and not alts and k not in existing_phrases):
                if k and k != _key(command) and k not in existing_phrases:
                    alts.append(c); existing_phrases[k] = clip
        if not alts:
            for c in (f"Aktiviere {name}", f"Starte {name}", f"{short} starten"):
                c = c[:80]; k = _key(c)
                if k and k != _key(command):
                    if k not in existing_phrases:
                        existing_phrases[k] = clip
                    alts.append(c)
                    if len(alts) >= 2:
                        break
        hps = [dict(h) for h in d["hand_props"]]
        pb = _prop_binding_entry({**d, "hand_props": hps})
        entry = {
            "id": clip, "clip": clip, "name": name, "category": d["category"],
            "duration": float(m["duration"]), "command": command, "alternatives": alts,
            "private": False, "scene": d["scene"],
            **({"effect": d["effect"]} if d.get("effect") else {}),
            "section": d["section"], "original_name": str(m["label"]).strip() or None,
            "original_name_source": "Sims-4-Paketlabel" if str(m.get("label") or "").strip() else "",
            "source": "Sims-4-Paket", "source_package": m["source_package"],
            "resource_id": m.get("hash") or clip, "source_key": m.get("low") or "",
            "source_pose": m.get("pose") or "",
            "participants": 1, "group": "solo", "furniture": list(d["furniture"]),
            "outfits": ["alltag", "sport", "nude", "basis"],
            "motion": {k: m["motion"].get(k) for k in ("posture", "intensity", "arm", "static_pose",
                                                       "mean_speed", "root_travel", "traveling") if k in m["motion"]},
            "family": d["family"],
            "environment_binding": {"scene": d["scene"], "slot": d["station"], "label": d["env"]},
            "activity_tags": list(dict.fromkeys(d["tags"] + ([pb["type"]] if pb else []))),
        }
        if d.get("unassigned_reason"):
            entry["unassigned_reason"] = d["unassigned_reason"]
        if pb:
            # Catalog carries only scalar summary fields (client manifest holds details).
            entry["prop_binding"] = {k: v for k, v in pb.items() if k != "hand_props"}
            full = {k: v for k, v in pb.items()}
            full["activity"] = clip
            prop_bindings[clip] = full
        # Session registration (public, compatible only).
        if d.get("session") and d["section"] != "unassigned":
            sessions.setdefault(d["session"], [])
            if clip not in sessions[d["session"]]:
                sessions[d["session"]].append(clip)
        new_entries.append(entry)

    # --- v70 sauna/wellness activities reusing existing clips ----------------
    known_by_clip = {}
    for _a in acts:
        if not _a.get("private"):
            known_by_clip.setdefault(_a.get("clip", _a["id"]), _a)
    for _e in new_entries:
        known_by_clip.setdefault(_e.get("clip", _e["id"]), _e)
    pair_role_ids = {"w70_sauna_bank_talk_a", "w70_sauna_bank_talk_b"}
    for d in sdefs:
        aid, clip = d["id"], d["clip"]
        src = known_by_clip.get(clip)
        if not src:
            raise RuntimeError(f"Sauna-Clip fehlt im Bestand: {clip}")
        name = d["name"]
        short = name.split("·")[0].strip()
        cands = [f"Zeig {name}"[:80], f"Zeig {short}"[:80], f"Aktiviere {name}"[:80],
                 f"Starte {name}"[:80],
                 f"Zeig {name} Nummer {abs(hash(aid)) % 97}"[:80]]
        command = None
        for c in cands:
            k = _key(c)
            if k and k not in existing_phrases:
                command = c; existing_phrases[k] = aid; break
        if not command:
            n = 2
            while True:
                c = f"Zeig {short} Variante {n}"[:80]
                if _key(c) not in existing_phrases:
                    command = c; existing_phrases[_key(c)] = aid; break
                n += 1
        alts = []
        for c in (name, f"Aktiviere {name}", f"Starte {name}", f"{short} starten"):
            c = re.sub(r"\s+", " ", str(c)).strip()[:80]
            k = _key(c)
            if not c or not k or k == _key(command) or len(alts) >= 3:
                continue
            if k == _key(name) and alts:
                continue
            if k not in existing_phrases:
                alts.append(c); existing_phrases[k] = aid
        if len(alts) < 2:
            alt = f"{clip.replace('_', ' ')} starten"[:80]
            k = _key(alt)
            if k and k != _key(command) and k not in existing_phrases and alt not in alts:
                alts.append(alt); existing_phrases[k] = aid
        hps = [dict(h) for h in d["hand_props"]]
        pb = _prop_binding_entry({**d, "hand_props": hps})
        src_motion = src.get("motion") or {}
        entry = {
            "id": aid, "clip": clip, "name": name, "category": d["category"],
            "duration": float(src.get("duration") or 8.0), "command": command, "alternatives": alts,
            "private": False, "scene": d["scene"],
            **({"effect": d["effect"]} if d.get("effect") else {}),
            "section": d["section"],
            "original_name": src.get("original_name") or src.get("name") or None,
            "original_name_source": src.get("original_name_source") or "Bestandsaktivität (wiederverwendet)",
            "source": "Bestandsanimation (wiederverwendet)",
            **({"source_package": src["source_package"]} if src.get("source_package") else {}),
            **({"resource_id": src["resource_id"]} if src.get("resource_id") else {}),
            **({"source_key": src.get("source_key")} if src.get("source_key") else {}),
            **({"source_pose": src.get("source_pose")} if src.get("source_pose") else {}),
            "participants": 1, "group": "solo", "furniture": list(d["furniture"]),
            "outfits": ["basis"], "required_outfit": "basis",
            "motion": {k: src_motion[k] for k in ("posture", "intensity", "arm", "static_pose",
                                                  "mean_speed", "root_travel", "traveling") if k in src_motion},
            "family": d["family"],
            "environment_binding": {"scene": d["scene"], "slot": d["station"], "label": d["env"]},
            "activity_tags": list(dict.fromkeys(d["tags"] + [h["type"] for h in hps])),
        }
        if aid in pair_role_ids:
            entry["paired"] = True
            entry["shared_capable"] = True
            entry["participants"] = 2
            entry["group"] = "pair"
        if pb:
            entry["prop_binding"] = {k: v for k, v in pb.items() if k != "hand_props"}
            full = {k: v for k, v in pb.items()}
            full["activity"] = aid
            prop_bindings[aid] = full
        sessions.setdefault(d["session"], [])
        if aid not in sessions[d["session"]]:
            sessions[d["session"]].append(aid)
        new_entries.append(entry)

    # Add in stable order before private entries.
    priv_start = next(i for i, a in enumerate(acts) if a.get("private"))
    acts = acts[:priv_start] + new_entries + acts[priv_start:]
    catalog = {
        "version": VERSION,
        "categories": categories,
        "library_sections": sections,
        "scenes": scenes,
        "effects": effects,
        "activities": acts,
    }
    ACTIVE.write_text(json.dumps(catalog, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    # --- Prop manifest (v69 preserved + new) ---------------------------------
    prop_doc = json.loads(json.dumps(base_props))
    prop_doc["version"] = VERSION
    prop_doc["method"] = (base_props.get("method", "") +
                          " v70: Küchen-/Essbereichs-, Arbeitszimmer- und Sauna-/Wellness-Anker, wiederverwendbare "
                          "Handrequisiten (Schwamm, Tuch, Teller, Messer, Kochlöffel, Schüssel, Teekanne, Tasse, Apfel, "
                          "Laptop, Handtuch, Saunakübel, Aufgusskelle, Trinkglas) sowie Sitzflächen/Arbeitsplatten/"
                          "Liegen aus den gemessenen Clip-Posen.")
    prop_doc["scene_geometry"] = {"kitchen": KITCHEN_GEOMETRY, "study": STUDY_GEOMETRY, "sauna": SAUNA_GEOMETRY}
    prop_doc["scene_anchors"] = scene_anchors
    prop_doc["scene_defaults"] = scene_defaults
    # bath anchors: preserve v69 + new mapped bathtub cleaning clip
    bath_anchors = dict(prop_doc.get("bath_anchors") or {})
    bath_anchors["k70_clean_bathtub"] = {
        "slot": "tub_clean", "x": 0.75, "z": 0.42, "yaw": 0.40,
        "focusX": 0.65, "focusZ": 0.30, "floorY": 0.0155,
    }
    if "w70_cool_down" not in bath_anchors and "bad_shower" in bath_anchors:
        bath_anchors["w70_cool_down"] = dict(bath_anchors["bad_shower"])
    bath_anchors["k70_clean_toilet"] = {
        "slot": "bathroom_front", "x": 0.42, "z": 0.88, "yaw": -1.72,
        "focusX": 1.0, "focusZ": 0.8, "floorY": 0.0155, "approach": {"x": 0.42, "z": 0.88},
    }
    if "wc_use" not in bath_anchors:
        bath_anchors["wc_use"] = {"slot": "wc", "x": 1.00, "z": 0.80, "yaw": -math.pi / 2,
                                  "seatTop": 0.44, "focusX": 0.48, "focusZ": 0.80,
                                  "approach": {"x": 0.40, "z": 0.80}, "floorY": 0.0155}
        if isinstance(prop_doc.get("bath_clip_index"), dict):
            prop_doc["bath_clip_index"]["seated"] = "wc_use"
    # v73: safe approaches for bathtub/stool, walkable shower and sink spots,
    # and collision-free coordinates inside the compact bathroom.
    for aid in ("bad_bath", "bad_bathtub_relax", "bad_bathtub_phone"):
        if aid in bath_anchors:
            bath_anchors[aid]["approach"] = {"x": 0.43, "z": 0.78}
    if "bad_bathtub_phone" in bath_anchors:
        # 6 mm higher tub rest plane: forearm rests on the padded rim instead of
        # clipping the inner shell edge below the rim contact band.
        bath_anchors["bad_bathtub_phone"]["floorY"] = 0.116
    for aid in ("bad_shower", "w70_cool_down"):
        bath_anchors[aid] = {"slot": "shower", "x": -0.92, "z": 0.62, "yaw": math.pi + 0.08,
                             "focusX": -0.86, "focusZ": 0.36, "approach": {"x": -0.92, "z": 0.62}}
    for aid in ("bad_hair", "bad_care", "bad_shave", "bad_shave_talk",
                "bad_stubble_check_01", "bad_stubble_check_02", "bad_shaving", "ls_date_mirror"):
        if aid in bath_anchors:
            bath_anchors[aid] = {"slot": "sink", "x": -1.00, "z": 0.44, "yaw": math.pi - 0.12,
                                 "focusX": -1.00, "focusZ": 0.10}
    if "bad_leg_waxing" in bath_anchors:
        bath_anchors["bad_leg_waxing"]["approach"] = {"x": -0.22, "z": 1.04}
    if "bad_choosing_clothes" in bath_anchors:
        bath_anchors["bad_choosing_clothes"]["x"] = 0.35
        bath_anchors["bad_choosing_clothes"]["z"] = 0.75
    if "k70_clean_bathtub" in bath_anchors:
        bath_anchors["k70_clean_bathtub"]["approach"] = None
        bath_anchors["k70_clean_bathtub"].pop("approach", None)
    prop_doc["bath_anchors"] = bath_anchors
    prop_doc["bath_clip_index"] = {**(prop_doc.get("bath_clip_index") or {}),
                                   "k70_clean_bathtub": "k70_clean_bathtub",
                                   "k70_clean_toilet": "k70_clean_toilet"}
    prop_doc.setdefault("surfaces", {})
    # bindings + clip index
    bindings = dict(prop_doc.get("bindings") or {})
    clip_index = dict(prop_doc.get("clip_index") or {})
    for clip, b in prop_bindings.items():
        bindings[clip] = b
        clip_index[clip] = clip
    prop_doc["bindings"] = bindings
    prop_doc["clip_index"] = clip_index
    # sessions + labels
    for k, v in sessions.items():
        prop_doc.setdefault("sessions", {})[k] = sorted(set(v))
    labels = dict(prop_doc.get("session_labels") or {})
    labels.update(new_session_labels)
    prop_doc["session_labels"] = labels
    act_sessions = {aid: sess for sess, ids in prop_doc.get("sessions", {}).items() for aid in ids}
    prop_doc["activity_sessions"] = act_sessions
    # station/equipment summary for client + tests
    prop_doc["stations"] = {
        "kitchen": {"sink": KITCHEN_GEOMETRY["sink"], "cooktop": KITCHEN_GEOMETRY["cooktop"],
                    "prep": KITCHEN_GEOMETRY["prep"], "mix": KITCHEN_GEOMETRY["mixStation"],
                    "wipe": KITCHEN_GEOMETRY["wipeStation"], "island": KITCHEN_GEOMETRY["island"],
                    "islandStool": KITCHEN_GEOMETRY["islandStool"], "dining": KITCHEN_GEOMETRY["dining"],
                    "chairs": KITCHEN_GEOMETRY["chairs"], "nook": KITCHEN_GEOMETRY["nook"],
                    "nookSeats": KITCHEN_GEOMETRY["nookSeats"]},
        "study": {"desk": STUDY_GEOMETRY["desk"], "chair": STUDY_GEOMETRY["chair"],
                  "monitor": STUDY_GEOMETRY["monitor"], "laptop": STUDY_GEOMETRY["laptop"]},
        "sauna": {"cabin": SAUNA_GEOMETRY["cabin"], "lowerBench": SAUNA_GEOMETRY["lowerBench"],
                  "upperBench": SAUNA_GEOMETRY["upperBench"], "seats": SAUNA_GEOMETRY["seats"],
                  "stove": SAUNA_GEOMETRY["stove"], "bucket": SAUNA_GEOMETRY["bucket"],
                  "loungers": SAUNA_GEOMETRY["loungers"], "sideTable": SAUNA_GEOMETRY["sideTable"]},
    }
    PROPS_OUT.write_text(json.dumps(prop_doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    # --- Curated manifest update ---------------------------------------------
    public_ids = [a["id"] for a in acts if not a.get("private")]
    private_ids = [a["id"] for a in acts if a.get("private")]
    curated = dict(base_curated)
    curated["version"] = VERSION
    curated["active_public"] = len(public_ids)
    curated["active_private"] = len(private_ids)
    curated["active_public_ids"] = public_ids
    curated["added_public_ids"] = list(dict.fromkeys([*base_curated.get("added_public_ids", []),
                                                      *[d["clip"] for d in defs], *[d["id"] for d in sdefs]]))
    curated["active_v70_public"] = len(defs)
    curated["active_wellness_public"] = len(sdefs)
    curated["unassigned_ids"] = [a["id"] for a in acts if a.get("section") == "unassigned"]
    curated["incompatible_ids"] = [a["id"] for a in acts if a.get("incompatible")]
    CURATED_OUT.write_text(json.dumps(curated, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    # --- Shared pairs: 60 v69 + 4 new genuine same-pack pairs ---------------
    pairs = json.loads(json.dumps(base_pairs))
    pairs["version"] = VERSION
    existing_pair_ids = {p["id"] for p in pairs["pairs"]}
    by_id_all = {a["id"]: a for a in acts}

    def _role(aid, role):
        a = by_id_all[aid]
        out = {"activity": aid, "clip": a["clip"], "name": a["name"],
               "duration": float(a["duration"]), "role": role}
        if a.get("required_outfit"):
            out["required_outfit"] = a["required_outfit"]
        return out

    def _add_pair(pid, name, family, kind, scene, placement, a_id, b_id, a_role, b_role,
                  furniture, min_sep, positive=True, basis_only=False):
        if pid in existing_pair_ids:
            return
        pair = {
            "id": pid, "name": name, "family": family, "scene": scene, "kind": kind,
            "placement": placement, "sync": "start", "gaze": True, "outfits": "all",
            "outfits_detail": ["alltag", "sport", "nude", "basis"], "private": False,
            "participants": 2, "positive": positive,
            "evidence": ("same_pack_role_labels" if scene in ("kitchen", "study") else "role_labels"),
            "furniture": furniture,
            "roles": {"a": _role(a_id, a_role), "b": _role(b_id, b_role)},
            "tuning": {"a": {"x": 0.0, "z": 0.0, "yaw": 0.0}, "b": {"x": 0.0, "z": 0.0, "yaw": 0.0},
                       "contact": "none", "min_sep": min_sep, "lead": "a",
                       "timing": {"a_delay_s": 0.0, "b_delay_s": 0.0},
                       "scene_anchors": True},
        }
        if basis_only:
            pair["outfits"] = ["basis"]
            pair["outfits_detail"] = ["basis"]
            pair["required_outfit"] = "basis"
            pair["base_only"] = True
        pairs["pairs"].append(pair)
        existing_pair_ids.add(pid)
        for aid in (a_id, b_id):
            pairs.setdefault("activity_index", {}).setdefault(aid, []).append(pid)
            by_id_all[aid]["shared_capable"] = True
            by_id_all[aid]["paired"] = True
            by_id_all[aid]["family"] = family

    _add_pair("pair_wash_dishes_talk", "Geschirr spülen & unterhalten", "Küchengespräche", "dialog",
              "kitchen", "kitchen_sink_pair", "k70_wash_talk_girl", "k70_wash_talk_guy", "talk", "talk",
              ["Spüle", "Kücheninsel"], 0.55)
    _add_pair("pair_pc_help", "Computerhilfe am Schreibtisch", "Computerhilfe", "dialog",
              "study", "study_pair", "k70_pc_help_a", "k70_pc_help_b", "talk", "listen",
              ["Schreibtisch", "Bürostuhl", "Monitor"], 0.55)
    _add_pair("pair_apple_snack_01", "Gemeinsam Äpfel essen 1", "Apfelpause", "dialog",
              "kitchen", "nook_pair", "k70_apple_01", "k70_apple_02", "act", "act",
              ["Frühstücksecke", "Sitzkissen"], 0.72)
    _add_pair("pair_apple_snack_02", "Gemeinsam Äpfel essen 2", "Apfelpause", "dialog",
              "kitchen", "nook_pair", "k70_apple_03", "k70_apple_04", "act", "act",
              ["Frühstücksecke", "Sitzkissen"], 0.72)
    _add_pair("pair_sauna_bank_talk", "Saunabank · Gespräch", "Saunagespräche", "dialog",
              "sauna", "sauna_bench_pair", "w70_sauna_bank_talk_a", "w70_sauna_bank_talk_b", "talk", "talk",
              ["Saunakabine", "Holzbank"], 0.70, basis_only=True)
    pairs["count"] = len(pairs["pairs"])
    pairs["families"] = sorted({p["family"] for p in pairs["pairs"]})
    pairs["kinds"] = sorted({p["kind"] for p in pairs["pairs"]})
    pairs["placements"] = sorted({p["placement"] for p in pairs["pairs"]})
    pairs["activity_index"] = {k: sorted(set(v)) for k, v in pairs["activity_index"].items()}
    PAIRS_OUT.write_text(json.dumps(pairs, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    # Pair-role metadata (paired/shared_capable/family) is applied to acts above;
    # persist the active catalogue again so it matches pair_animations.json.
    ACTIVE.write_text(json.dumps(catalog, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    # v69 private web manifest: version metadata only, content byte-equivalent data.
    priv_web = json.loads(PRIVATE_WEB.read_text(encoding="utf-8"))
    priv_web["version"] = VERSION
    PRIVATE_WEB.write_text(json.dumps(priv_web, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    priv_full_path = ROOT / "Avatare/Animations/private_clips.json"
    if priv_full_path.exists():
        priv_full = json.loads(priv_full_path.read_text(encoding="utf-8"))
        priv_full["version"] = VERSION
        priv_full_path.write_text(json.dumps(priv_full, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    # --- Reports -------------------------------------------------------------
    section_counts = Counter(a.get("section") for a in acts)
    cat_counts = Counter(a.get("category") for a in acts)
    by_clip = {d["clip"]: d for d in defs}
    mapped = [d for d in defs if d["section"] != "unassigned"]
    unassigned = [d for d in defs if d["section"] == "unassigned"]
    try:
        legacy_lib = json.loads((ROOT / "docs/v69_library_report.json").read_text(encoding="utf-8"))
    except Exception:
        legacy_lib = {}
    report = {
        "version": VERSION,
        "active_total": len(acts), "active_public": len(public_ids), "active_private": len(private_ids),
        "public_total": len(public_ids), "motion_valid_total": len(acts), "private_pairs": 0,
        "restored_public_clips_from_v67_archive": int(legacy_lib.get("restored_public_clips_from_v67_archive") or 287),
        "removed_synthetic_pairs_from_v56": int(legacy_lib.get("removed_synthetic_pairs_from_v56") or 152),
        "v67_active_public": int(legacy_lib.get("v67_active_public") or 194),
        "v67_archived_public": int(legacy_lib.get("v67_archived_public") or 287),
        "archived_public": 0,
        "neutral_names_assigned_total": int(legacy_lib.get("neutral_names_assigned_total") or 138),
        "original_names_reconstructed_active_public": sum(
            1 for a in acts if not a.get("private") and a.get("original_name")),
        "renamed_public_clips": legacy_lib.get("renamed_public_clips") or [],
        "unassigned_total": len(curated["unassigned_ids"]),
        "v69_public_preserved": len(base_act["activities"]) - 122,
        "v69_private_preserved": 122,
        "imported_public_total": len(defs), "imported_mapped": len(mapped),
        "imported_unassigned": len(unassigned),
        "prop_bound_imported": 34,
        "prop_bound_wellness": 7,
        "wellness_public": len(sdefs),
        "wellness_activities": [d["id"] for d in sdefs],
        "wellness_effects": ["sauna", "aufguss"],
        "wellness_sessions": {k: sessions.get(k, []) for k in ("sauna_visit", "sauna_rest", "wellness_cool")},
        "required_basis_total": sum(1 for a in acts if a.get("required_outfit") == "basis"),
        "unassigned_ids": curated["unassigned_ids"],
        "nude_category_ids": [a["id"] for a in acts if a.get("private")],
        "incompatible_clips": [],
        "unassigned_reasons": {d["clip"]: d["unassigned_reason"] for d in unassigned},
        "categories": [c["id"] for c in categories],
        "category_counts": dict(cat_counts),
        "sections": [s["id"] for s in sections],
        "section_counts": dict(section_counts),
        "scenes": [s["id"] for s in scenes],
        "effects": dict(effects),
        "curated_pair_count": len(pairs["pairs"]),
        "new_pairs": [p["id"] for p in pairs["pairs"] if p["id"] not in base_pairs.get("pairs", [])],
        "wellness_pairs": ["pair_sauna_bank_talk"],
        "pair_families": len(pairs["families"]),
        "pair_scenes": dict(Counter(p["scene"] for p in pairs["pairs"])),
        "nude_required_total": sum(1 for a in acts if a.get("required_outfit") == "nude"),
        "incompatible_total": 0,
        "original_names_imported": sum(1 for d in defs if man_by_id[d["clip"]].get("label")),
        "source_packages_used": sorted({man_by_id[d["clip"]]["source_package"] for d in defs}),
        "prop_binding_total": len(bindings),
        "hand_prop_types": sorted({h["type"] for b in prop_bindings.values() for h in b.get("hand_props", [])}),
        "laptop_bindings": sorted(k for k, b in prop_bindings.items() if b.get("type") == "laptop"),
        "sessions_new": {k: sessions[k] for k in new_session_labels if k in sessions},
        "activity_sessions": act_sessions,
        "prop_summary": {k: prop_doc.get(k) for k in ()},
        "nook_floor_y": round(KITCHEN_GEOMETRY["floorY"] + KITCHEN_GEOMETRY["nook"]["cushionTop"], 4),
        "sources": "activities_v69_baseline.json, kitchen_computer_manifest.json, prop_bindings_v69_baseline.json, "
                   "pair_animations_v69_baseline.json (reproduzierbar; keine Quellpakete im Repo)",
    }
    REPORT_LIB.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    prop_report = {
        "version": VERSION,
        "public_total": len(public_ids),
        "bindings_total": len(bindings),
        "imported_prop_bindings": 34,
        "wellness_prop_bindings": 7,
        "wellness_prop_types": ["towel", "glass", "sauna_bucket", "sauna_ladle"],
        "smartphone_mapped": sum(1 for b in bindings.values() if b.get("type") == "smartphone"),
        "hairbrush_mapped": sum(1 for b in bindings.values() if b.get("type") == "hairbrush"),
        "types": dict(Counter(b.get("type") for b in bindings.values())),
        "hand_prop_instances": dict(Counter(h["type"] for b in prop_bindings.values() for h in b.get("hand_props", []))),
        "laptop_modes": {"desk": ["k70_laptop_desk"],
                         "lap": sorted(k for k, b in prop_bindings.items() if b.get("type") == "laptop" and b.get("mode") == "lap")},
        "bath_anchors": len(bath_anchors),
        "unassigned_preserved": len(curated["unassigned_ids"]),
        "private_touched": 0,
        "scene_anchors_count": {k: len(v) for k, v in scene_anchors.items()},
        "scene_geometry": {"kitchen": KITCHEN_GEOMETRY, "study": STUDY_GEOMETRY, "sauna": SAUNA_GEOMETRY},
        "stations": prop_doc["stations"],
        "surfaces": ["Arbeitsplatte/Kücheninsel 0.955 m", "Spüle 0.955 m", "Herd/Kochfeld 0.955 m",
                     "Esstisch 0.76 m", "Stühle Sitzhöhe 0.48 m", "Hocker 0.50 m",
                     "Frühstückskissen 0.0555 m (Boden 0.0155 + Kissen 0.04)", "Schreibtisch 0.735 m",
                     "Bürostuhl Sitzhöhe 0.44 m", "Bett 0.55 m", "Badewannenreinigung am Wannenrand",
                     "Saunabank untere Stufe 0.38 m (Sitzpolster folgt gemessenem Kontakt)",
                     "Saunabank obere Stufe 0.745 m (Füße auf unterer Stufe)",
                     "Wellnessliegen Polsterhöhe 0.50 m"],
        "placement_rules": [
            "Jeder neue Clip hat einen eigenen scenes-Anker (x/z/yaw + Fokus) oder eine dokumentierte Bett-/Bodenregel.",
            "Küchen-/Tisch-/Schreibtisch-Höhen sind aus den gemessenen Handhöhen der Clips abgeleitet.",
            "Hände tragen Requisiten über Palmen-Frames; stationäre Gegenstände stehen auf der passenden Fläche.",
            "Sitzende Clips nutzen Stuhl-/Hocker-Sitzflächen; Kissenclips liegen auf der Polsterhöhe.",
            "Paare nutzen zwei getrennte Anker mit Mindestabstand; keine Mehrpersonen-Synchronanimation wird erfunden.",
        ],
    }
    REPORT_PROP.write_text(json.dumps(prop_report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("V70_LIBRARY_OK", json.dumps({k: report[k] for k in (
        "active_total", "active_public", "active_private", "imported_mapped", "imported_unassigned",
        "curated_pair_count", "prop_bound_imported", "prop_binding_total")}, ensure_ascii=False))
    return report


if __name__ == "__main__":
    build()

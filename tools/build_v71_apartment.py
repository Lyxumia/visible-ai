#!/usr/bin/env python3
"""Build the shared v71 apartment layout (JSON + JS wrapper).

The JSON is read by app/apartment.py (server-side world/route planning) and the
JS wrapper is loaded before avatar3d.js for scene placement, navigation mesh and
camera presets.  Both files are generated from this single source.
"""
from __future__ import annotations
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_JSON = ROOT / "web/static/avatar3d/apartment.json"
OUT_JS = ROOT / "web/static/avatar3d_layout.js"
VERSION = "v71"
PI = 3.141592653589793

CORRIDOR = {"x0": -15.5, "x1": 10.1, "z0": 4.4, "z1": 6.2, "hallZ": 5.3}

ROOMS = {
    "living": {
        "name": "Wohnzimmer", "sub": "Sofa, Couchtisch & Panoramafenster",
        "groups": ["living", "sofa"], "scenes": ["living", "sofa", "studio"],
        "offset": {"x": 1.5, "z": 11.07}, "yaw": PI,
        "bounds_local": {"x0": -5.3, "x1": 5.3, "z0": -2.9, "z1": 4.65},
        "door_local": {"x": 0.0, "z": 4.25}, "default_target_local": {"x": -0.90, "z": 0.35},
        "camera": {"pos": [1.5, 2.35, 7.1], "target": [1.5, 0.72, 11.55], "followYaw": 0.0, "followDist": 3.15, "followElev": 0.20, "followTargetY": 0.82},
    },
    "bedroom": {
        "name": "Schlafzimmer", "sub": "Bett, Nachttische & Leselicht",
        "groups": ["bedroom"], "scenes": ["bedroom"],
        "offset": {"x": -10.0, "z": 11.07}, "yaw": PI,
        "bounds_local": {"x0": -5.3, "x1": 5.3, "z0": -2.9, "z1": 4.65},
        "door_local": {"x": 0.0, "z": 4.25}, "default_target_local": {"x": 0.0, "z": 1.25},
        "camera": {"pos": [-10.0, 2.35, 7.1], "target": [-10.0, 0.70, 11.55], "followYaw": 0.0, "followDist": 3.2, "followElev": 0.22, "followTargetY": 0.75},
    },
    "kitchen": {
        "name": "Küche & Essbereich", "sub": "Insel, Spüle, Herd, Esstisch & Frühstücksecke",
        "groups": ["kitchen"], "scenes": ["kitchen"],
        "offset": {"x": -10.0, "z": 2.9}, "yaw": 0.0,
        "bounds_local": {"x0": -2.55, "x1": 3.95, "z0": -1.55, "z1": 1.45},
        "door_local": {"x": 0.9, "z": 1.28}, "default_target_local": {"x": -0.90, "z": 0.95},
        "camera": {"pos": [-9.0, 2.35, 5.25], "target": [-9.4, 0.9, 2.6], "followYaw": 0.08, "followDist": 3.25, "followElev": 0.22, "followTargetY": 0.88},
    },
    "study": {
        "name": "Arbeitszimmer", "sub": "Schreibtisch, Monitor, Laptop & Bücherregal",
        "groups": ["study"], "scenes": ["study"],
        "offset": {"x": -3.2, "z": 2.9}, "yaw": 0.0,
        "bounds_local": {"x0": -2.2, "x1": 2.2, "z0": -1.55, "z1": 1.45},
        "door_local": {"x": 0.0, "z": 1.25}, "default_target_local": {"x": 0.85, "z": 0.95},
        "camera": {"pos": [-3.2, 2.3, 5.15], "target": [-3.2, 0.88, 2.55], "followYaw": 0.06, "followDist": 3.05, "followElev": 0.20, "followTargetY": 0.86},
    },
    "sauna": {
        "name": "Sauna & Wellness", "sub": "Holzsauna, Aufguss & zwei Wellnessliegen",
        "groups": ["sauna"], "scenes": ["sauna"],
        "offset": {"x": 2.0, "z": 3.08}, "yaw": 0.0,
        "bounds_local": {"x0": -2.25, "x1": 2.25, "z0": -1.55, "z1": 1.32},
        "door_local": {"x": -0.9, "z": 1.15}, "default_target_local": {"x": -1.0, "z": -0.05},
        "camera": {"pos": [3.0, 1.75, 5.95], "target": [1.0, 1.0, 3.05], "followYaw": 0.0, "followDist": 3.05, "followElev": 0.20, "followTargetY": 1.02},
    },
    "fitness": {
        "name": "Fitnessbereich", "sub": "Matte, Hanteln, Rudergerät & Bike",
        "groups": ["fitness"], "scenes": ["fitness"],
        "offset": {"x": 5.8, "z": 3.85}, "yaw": 0.0,
        "bounds_local": {"x0": -0.55, "x1": 0.55, "z0": -0.55, "z1": 0.55},
        "door_local": {"x": 0.0, "z": 0.46}, "default_target_local": {"x": 0.0, "z": 0.05},
        "camera": {"pos": [5.8, 2.0, 5.17], "target": [5.8, 0.72, 3.85], "followYaw": 0.05, "followDist": 2.65, "followElev": 0.24, "followTargetY": 0.80},
    },
    "bathroom": {
        "name": "Badezimmer", "sub": "Badewanne, Dusche & Waschtisch",
        "groups": ["bathroom"], "scenes": ["bathroom"],
        "offset": {"x": 8.7, "z": 3.02}, "yaw": 0.0,
        "bounds_local": {"x0": -1.38, "x1": 1.38, "z0": -0.8, "z1": 1.32},
        "door_local": {"x": 0.0, "z": 1.18}, "default_target_local": {"x": 0.20, "z": 1.05},
        "camera": {"pos": [8.7, 2.25, 5.05], "target": [8.7, 0.78, 2.95], "followYaw": 0.10, "followDist": 2.95, "followElev": 0.25, "followTargetY": 0.78},
    },
}

def world_rect(x0, x1, z0, z1, label="", soft=False):
    return {"x0": round(x0,3), "x1": round(x1,3), "z0": round(z0,3), "z1": round(z1,3), "label": label, **({"soft": True} if soft else {})}

WALLS = [
    # hallway north wall at z=4.4 (openings: kitchen -11.35..-6.95, study -3.7..-2.7,
    # sauna -0.2..4.2, fitness 5.2..6.4, bath 7.3..9.9)
    world_rect(-12.6, -11.35, 4.36, 4.44, "hall_n_w"),
    world_rect(-6.95, -3.7, 4.36, 4.44, "hall_n_kt"),
    world_rect(-2.7, -0.2, 4.36, 4.44, "hall_n_ks"),
    world_rect(4.2, 5.2, 4.36, 4.44, "hall_n_sf"),
    world_rect(6.4, 7.3, 4.36, 4.44, "hall_n_fb"),
    world_rect(9.9, 10.1, 4.36, 4.44, "hall_n_be"),
    # hallway south wall at z=6.2 (openings bedroom -10.6..-9.4, living -1.65..4.65)
    world_rect(-15.5, -10.6, 6.16, 6.24, "hall_s_wb"),
    world_rect(-9.4, -1.65, 6.16, 6.24, "hall_s_bl"),
    world_rect(4.65, 10.1, 6.16, 6.24, "hall_s_e"),
    # kitchen (world = local + [-10.0, 2.9]) - exact footprints from avatar3d.js
    world_rect(-12.36, -9.24, 1.14, 1.80, "kitchen_counter"),
    world_rect(-9.50, -8.78, 1.15, 1.81, "kitchen_fridge"),
    world_rect(-12.28, -9.32, 2.53, 3.33, "kitchen_island"),
    world_rect(-9.83, -9.47, 3.82, 4.18, "kitchen_island_stool"),
    world_rect(-8.50, -7.46, 2.88, 3.68, "kitchen_table"),
    world_rect(-8.50, -8.06, 2.445, 2.875, "kitchen_chair_a"),
    world_rect(-7.90, -7.46, 2.445, 2.875, "kitchen_chair_b"),
    world_rect(-7.455, -6.085, 2.165, 2.695, "kitchen_nook"),
    world_rect(-6.95, -6.57, 2.67, 3.05, "kitchen_nook_table"),
    world_rect(-7.57, -7.39, 1.42, 1.60, "kitchen_plant"),
    # study (world = local + [-3.2, 2.9])
    world_rect(-4.255, -2.145, 1.975, 2.725, "study_desk"),
    world_rect(-3.53, -2.87, 2.51, 3.24, "study_chair"),
    world_rect(-2.45, -1.34, 1.10, 1.56, "study_shelf"),
    world_rect(-5.20, -4.95, 1.40, 1.85, "study_side_cabinet"),
    world_rect(-1.47, -1.08, 1.37, 1.76, "study_floor_lamp"),
    # sauna cabin walls / widened glass window / benches / stove / loungers
    world_rect(-0.22, -0.165, 1.42, 3.46, "sauna_cabin_left"),
    world_rect(1.83, 1.89, 1.42, 3.46, "sauna_cabin_right"),
    world_rect(-0.22, 1.92, 1.39, 1.45, "sauna_cabin_back"),
    world_rect(-0.22, 0.42, 3.43, 3.47, "sauna_glass_front"),
    world_rect(-0.05, 1.73, 1.57, 2.68, "sauna_bench"),
    world_rect(1.43, 1.89, 2.59, 3.05, "sauna_stove"),
    world_rect(1.20, 1.44, 2.98, 3.22, "sauna_bucket"),
    world_rect(2.21, 3.07, 2.10, 4.22, "sauna_lounger_a", True),
    world_rect(3.21, 4.07, 2.10, 4.22, "sauna_lounger_b", True),
    world_rect(4.10, 4.38, 2.32, 2.60, "sauna_side_table"),
    world_rect(4.14, 4.32, 4.04, 4.22, "sauna_plant"),
    # bathroom (world = local + [8.7, 3.02])
    world_rect(7.92, 9.68, 2.22, 3.36, "bath_tub", True),
    world_rect(7.395, 7.945, 2.74, 3.18, "bath_sink"),
    world_rect(8.30, 8.66, 3.42, 3.78, "bath_stool"),
    world_rect(9.45, 10.08, 3.58, 4.02, "bath_wc"),  # v74: WC an der rechten Badwand,
    world_rect(7.35, 7.55, 2.37, 2.57, "bath_plant"),
    # living (world = local transformed with yaw pi, offset [1.5, 11.07])
    world_rect(0.22, 2.78, 11.71, 12.85, "living_sofa", True),
    world_rect(0.55, 1.45, 10.72, 11.70, "living_table", True),
    world_rect(-0.62, -0.34, 10.32, 10.60, "living_lamp_table"),
    # bedroom (bed, nightstands, lamp)
    world_rect(-11.02, -8.98, 11.47, 13.70, "bed", True),
    world_rect(-11.75, -11.05, 12.20, 12.90, "bed_ns_l"),
    world_rect(-8.95, -8.25, 12.20, 12.90, "bed_ns_r"),
]

# walkable regions (world AABB), including corridor and each room (local bounds transformed)
ROOM_RECTS = [
    world_rect(CORRIDOR["x0"], CORRIDOR["x1"], CORRIDOR["z0"], CORRIDOR["z1"], "hallway"),
    world_rect(-12.55, -6.05, 1.35, 4.4, "kitchen"),
    world_rect(-5.4, -1.0, 1.35, 4.4, "study"),
    world_rect(-0.25, 4.2, 1.5, 4.4, "sauna"),
    world_rect(5.25, 6.35, 3.3, 4.4, "fitness"),
    world_rect(7.32, 10.08, 1.95, 4.4, "bathroom"),
    world_rect(-4.0, 6.8, 6.2, 13.9, "living"),
    world_rect(-15.3, -4.7, 6.2, 13.9, "bedroom"),
]

# explicit named world waypoints / door points (useful for display and tests)
DOORS = [
    {"room": "kitchen", "point": [round(-10.0 + 0.9, 3), 5.3], "opening": [-11.35, -6.95], "side": "north"},
    {"room": "study", "point": [-3.2, 5.3], "opening": [-3.7, -2.7], "side": "north"},
    {"room": "sauna", "point": [2.0, 5.3], "opening": [-0.2, 4.2], "side": "north"},
    {"room": "fitness", "point": [5.8, 5.3], "opening": [5.2, 6.4], "side": "north"},
    {"room": "bathroom", "point": [8.7, 5.3], "opening": [7.3, 9.9], "side": "north"},
    {"room": "bedroom", "point": [-10.0, 5.3], "opening": [-10.6, -9.4], "side": "south"},
    {"room": "living", "point": [1.5, 5.3], "opening": [-1.65, 4.65], "side": "south"},
]

WALK = {
    "normal": {"clip": "a2_gehstil_03", "speed": 1.357, "rate": 0.9, "label": "Gehen"},
    "fast_candidates": ["a2_bewegung_03", "a2_gehvariante_02"],
    "stand_clip": "stand",
    "turn_rate_rad_s": 4.2,
    "arrive_epsilon": 0.06,
    "stand_up_s": 0.55,
    "arrive_blend_s": 0.48,
    "grid_cell": 0.06,
    "clearance": 0.18,
}

CAMERA = {
    "overview": {"pos": [-2.8, 34.0, 34.0], "target": [-2.8, 0.4, 7.2], "fov": 45, "far": 160},
    "smoothing": 3.6,
    "modes": [
        {"id": "auto", "name": "Auto (gemeinsam)"},
        {"id": "follow_primary", "name": "Hauptavatar folgen"},
        {"id": "follow_companion", "name": "Companion folgen"},
        {"id": "fixed_room", "name": "Fester Raum"},
        {"id": "overview", "name": "Wohnungsübersicht"},
    ],
}

LIGHTING = {
    # Avatar-facing studio lights never fall below the bright baseline; phases
    # only change background colour, slight tint and room-lamp mood.
    "phases": {
        "morning": {"start": 6, "end": 10, "ambient": 0.99, "key": 1.32, "keyColor": "#fff3e4", "fill": 0.71, "rim": 0.57, "bg": "#d7e3ec", "exposure": 1.10},
        "day": {"start": 10, "end": 17, "ambient": 1.04, "key": 1.38, "keyColor": "#fff8ee", "fill": 0.76, "rim": 0.60, "bg": "#c8d9e6", "exposure": 1.12},
        "evening": {"start": 17, "end": 21, "ambient": 0.95, "key": 1.26, "keyColor": "#ffe8d0", "fill": 0.68, "rim": 0.54, "bg": "#6b4a55", "exposure": 1.08},
        "night": {"start": 21, "end": 6, "ambient": 0.92, "key": 1.20, "keyColor": "#f7f4f0", "fill": 0.66, "rim": 0.52, "bg": "#0b1320", "exposure": 1.06},
    },
    "roomLamps": {
        "living": {"x": 1.5, "y": 2.2, "z": 10.4, "color": 0xffc58a},
        "bedroom": {"x": -10.0, "y": 2.1, "z": 10.5, "color": 0xffbf80},
        "kitchen": {"x": -9.2, "y": 2.25, "z": 2.6, "color": 0xffd3a0},
        "study": {"x": -3.2, "y": 2.15, "z": 2.4, "color": 0xffc88e},
        "sauna": {"x": 1.2, "y": 2.0, "z": 2.6, "color": 0xffa860},
        "fitness": {"x": 5.8, "y": 2.0, "z": 3.7, "color": 0xffcf9a},
        "bathroom": {"x": 8.7, "y": 2.05, "z": 3.0, "color": 0xffd5ae},
        "hallway": {"x": -2.8, "y": 2.25, "z": 5.3, "color": 0xffddb8},
    },
    "ambientSound": {"default": True, "gain": 0.018, "label": "Dezente Umgebungsgeräusche"},
}

LAYOUT = {
    "version": VERSION,
    "corridor": CORRIDOR,
    "rooms": ROOMS,
    "room_order": ["living", "bedroom", "kitchen", "study", "sauna", "fitness", "bathroom"],
    "walkable": ROOM_RECTS,
    "obstacles": WALLS,
    "doors": DOORS,
    "walk": WALK,
    "camera": CAMERA,
    "lighting": LIGHTING,
    "floorY": 0.0155,
    "method": "Modulare Raumgruppen (bestehende v70-Szenen) auf gemeinsamem Grundriss mit Flur, echten Türöffnungen, Körperradius-Clamping (0,18 m), 0,06-m-Raster-Wegfindung (A*) entlang der tatsächlichen Möbelgeometrie und ruhigen, geprüften Kamerapresets; keine Duplizierung von Assets.",
}

if __name__ == "__main__":
    OUT_JSON.write_text(json.dumps(LAYOUT, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    OUT_JS.write_text("/* Generated by tools/build_v71_apartment.py; shared with app/apartment.py. */\n"
                      "window.__MATEO_APARTMENT_LAYOUT = " + json.dumps(LAYOUT, ensure_ascii=False, indent=1) + ";\n",
                      encoding="utf-8")
    print("wrote", OUT_JSON, OUT_JS, "rooms", len(ROOMS), "rects", len(ROOM_RECTS), "obstacles", len(WALLS))

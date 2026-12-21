"""v69: reusable prop bindings, smartphone screen modes, bath anchors and activity tags.

Derived from the real local animation skeleton analysis (tools/motion_analyze_v67.py)
and the measured body bounds in the WebGL client.  Every binding references an
existing public clip; nothing is deleted, hidden or synthesized.  The private
library and the 20 unassigned clips keep their exact v68 access rules (only the
6 random clips that visibly hold a phone get a non-binding prop tag while staying
in „Nicht zugeordnete Animationen“).

Outputs:
  web/static/avatar3d/prop_bindings.json  (runtime contract for avatar3d.js)
  web/static/avatar3d/activities.json      (metadata written by build_v67_library.py)
  docs/v69_prop_report.json                (audit/report for docs/tests)
"""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web/static/avatar3d"
PROP_OUT = WEB / "prop_bindings.json"
REPORT_OUT = ROOT / "docs/v69_prop_report.json"

VERSION = "v69"

# ---------------------------------------------------------------------------
# Bathroom floor plan (scene-group local metres; matches avatar3d.js).
# The bathtub is a hollow, oval freestanding tub seen from the front (+z).
# ---------------------------------------------------------------------------
BATH_GEOMETRY = {
    "floorY": 0.0155,
    "tub": {
        "cx": 0.10, "cz": -0.23, "outerRx": 0.88, "outerRz": 0.57,
        "innerRx": 0.80, "innerRz": 0.50, "rimY": 0.58, "bottomY": 0.05,
        "waterY": 0.415, "backrestX": 0.72, "backrestY": 0.51, "backrestZ": -0.23,
    },
    "shower": {"x": -0.88, "z": 0.46, "radius": 0.58, "floorY": 0.07, "headY": 1.88},
    "sink": {"x": -1.03, "z": -0.06, "topY": 0.82, "mirrorY": 1.48, "mirrorZ": -0.752},
    "stool": {"x": -0.22, "z": 0.58, "topY": 0.50},
}

# Slot anchor = where the avatar's pelvis is placed; camera focus follows x/z so
# the actor + local fixture stay framed on desktop and mobile.
BATH_ANCHORS = {
    "bad_bath": {"slot": "tub", "x": 0.43, "z": -0.23, "yaw": 0.0,
                 "focusX": 0.16, "focusZ": -0.23, "waterY": 0.415, "backrest": True},
    "bad_bathtub_relax": {"slot": "tub", "x": 0.43, "z": -0.23, "yaw": 0.0,
                          "focusX": 0.16, "focusZ": -0.23, "waterY": 0.415, "backrest": True},
    "bad_bathtub_phone": {"slot": "tub", "x": 0.43, "z": -0.23, "yaw": 0.0,
                          "focusX": 0.16, "focusZ": -0.23, "waterY": 0.415, "backrest": True},
    "bad_shower": {"slot": "shower", "x": -0.88, "z": 0.46, "yaw": 0.08,
                   "focusX": -0.80, "focusZ": 0.24},
    "bad_hair": {"slot": "sink", "x": -0.72, "z": 0.22, "yaw": -0.18,
                 "focusX": -0.80, "focusZ": 0.10},
    "bad_care": {"slot": "sink", "x": -0.72, "z": 0.20, "yaw": -0.12,
                 "focusX": -0.80, "focusZ": 0.08},
    "bad_shave": {"slot": "sink", "x": -0.72, "z": 0.20, "yaw": -0.12,
                  "focusX": -0.80, "focusZ": 0.08},
    "bad_shave_talk": {"slot": "sink", "x": -0.72, "z": 0.20, "yaw": -0.12,
                       "focusX": -0.80, "focusZ": 0.08},
    "bad_stubble_check_01": {"slot": "sink", "x": -0.72, "z": 0.20, "yaw": -0.12,
                             "focusX": -0.80, "focusZ": 0.08},
    "bad_stubble_check_02": {"slot": "sink", "x": -0.72, "z": 0.20, "yaw": -0.12,
                             "focusX": -0.80, "focusZ": 0.08},
    "bad_shaving": {"slot": "sink", "x": -0.72, "z": 0.20, "yaw": -0.12,
                        "focusX": -0.80, "focusZ": 0.08},
    "ls_date_mirror": {"slot": "sink", "x": -0.72, "z": 0.20, "yaw": -0.12,
                       "focusX": -0.80, "focusZ": 0.08},
    "bad_leg_waxing": {"slot": "stool", "x": -0.22, "z": 0.58, "yaw": 0.15,
                       "focusX": -0.24, "focusZ": 0.36, "seatTopY": 0.50},
    "bad_choosing_clothes": {"slot": "clothes", "x": 0.30, "z": 0.54, "yaw": 0.10,
                             "focusX": 0.20, "focusZ": 0.30},
}
BATH_FALLBACK = {"slot": "front", "x": 0.12, "z": 0.52, "yaw": 0.0, "focusX": 0.08, "focusZ": 0.24}

# Surface slots used by timed hand<->surface prop transfers.  Actor-space slots
# are resolved once from the real hand position at the transfer moment and then
# rest on the named supporting surface (bed mattress / living floor).
SURFACES = {
    "bed_side": {"space": "actor", "snapXZ": True, "y": 0.578, "scene": "bedroom",
                 "label": "Bettkante"},
    "sofa_side": {"space": "actor", "snapXZ": True, "y": 0.445, "scene": "sofa",
                  "label": "Sofakante"},
    "living_rug": {"space": "actor", "snapXZ": True, "y": 0.012, "scene": "living",
                   "label": "Wohnzimmerboden"},
    "tub_rim": {"space": "scene", "x": 0.82, "y": 0.588, "z": -0.10, "scene": "bathroom",
                "label": "Wannenrand"},
}

# Smartphone clip bindings.  mode: call | look | text | show | hand
# screen: social | chat | call | reader | camera | video | music
PHONE_DEFAULTS = {"type": "smartphone", "grip": {"offset": [0.0, 0.0, 0.0], "euler": [0.0, 0.0, 0.0]}}

PHONE = {}


def _phone(ids, *, mode, screen, hand="R", session="phone_sit", label=None, **extra):
    for aid in (ids.split() if isinstance(ids, str) else ids):
        binding = dict(PHONE_DEFAULTS)
        binding.update({"activity": aid, "mode": mode, "screen": screen, "hand": hand,
                        "secondary": ("L" if hand == "R" else "R") if mode == "text" else None,
                        "session_group": session,
                        "label": label or ("Handy · " + {
                            "call": "Telefonat", "social": "Social Feed", "chat": "Chat & Tippen",
                            "reader": "Lesen", "camera": "Kamera", "video": "Video",
                            "music": "Musik", "phone": "Handy",
                        }.get(screen, screen))})
        for k, v in extra.items():
            binding[k] = v
        PHONE[aid] = binding


# Standing phone calls (right hand to ear; measured hand->head distance <= 0.37 m).
_phone(" ".join(f"ls_phone_talk1_{i:02d}" for i in range(1, 13)),
       mode="call", screen="call", hand="R", session="phone_call", label="Handy · Telefonat")
_phone("ls_phone_talk1_12", mode="show", screen="camera", hand="R", session="phone_call",
       label="Handy · Foto zeigen")
_phone("a2_telefonat_01 a2_telefonat_02", mode="hand", screen="call", hand="R", session="phone_call",
       label="Handy · Telefonat")
# Seated call with left hand to ear (measured at 45-75 % clip: hand-head 0.16 m).
_phone("a2_anruf_annehmen_01 a2_handynutzung_02 a2_handynutzung_03 a2_handygespraech_01",
       mode="call", screen="call", hand="L", session="phone_call", label="Handy · Anruf")
_phone("a2_telefonat_03", mode="look", screen="chat", hand="R", session="phone_sit",
       label="Handy · Chat")
_phone("a2_handynutzung_01", mode="text", screen="reader", hand="R", session="phone_sit",
       label="Handy · Lesen & Tippen")
_phone("a2_handy_gespraech_01 a2_handy_gespraech_02 a2_handy_gespraech_03", mode="look",
       screen="social", hand="R", session="phone_sit", label="Handy · Social Feed")
_phone("a2_handygespraech_02", mode="look", screen="chat", hand="R", session="phone_sit",
       label="Handy · Chat")
_phone("a2_handy_umsehen_01 a2_handy_umsehen_02", mode="look", screen="social", hand="R",
       session="phone_walk", label="Handy · Umsehen")
_phone("a2_gehen_mit_handy_01 a2_gehen_mit_handy_02", mode="look", screen="chat", hand="R",
       session="phone_walk", label="Handy · Gehen & Chat")
# Lying-down phone clips (right hand raised above the face; measured hand-head <= 0.40 m).
_phone("ls_phone2_01 ls_phone2_02 ls_phone2_03 ls_phone2_06", mode="look", screen="social",
       hand="R", session="phone_lie", label="Handy · Social Feed")
_phone("ls_phone2_04 ls_phone2_08", mode="look", screen="video", hand="R", session="phone_lie",
       label="Handy · Video")
_phone("ls_phone2_05 ls_phone2_09", mode="look", screen="camera", hand="R", session="phone_lie",
       label="Handy · Kamera & Fotos")
_phone("ls_phone2_07 ls_phone2_10", mode="look", screen="reader", hand="R", session="phone_lie",
       label="Handy · Lesen")
_phone("a2lie_handy_im_bett_01", mode="look", screen="social", hand="R", session="phone_bed",
       label="Handy · Im Bett", gaze={"pitch": 0.30, "yaw": 0.06})
_phone("a2lie_handy_im_bett_02", mode="look", screen="reader", hand="R", session="phone_bed",
       label="Handy · Im Bett & Ablegen", gaze={"pitch": 0.30, "yaw": 0.06},
       transfer={"type": "drop", "at": 0.76, "over": 0.10, "slot": "bed_side"})
# Bathtub phone clip: measured 11.2 s; right arm lifts phone up during 30-65 %.
_phone("bad_bathtub_phone", mode="look", screen="camera", hand="R", session="bath_phone",
       label="Handy · Foto in der Wanne",
       transfer=None)
_phone("ls_random_01", mode="text", screen="social", hand="R", session="phone_rand",
       label="Handy · Social Feed")

# Hair care hand prop (brushing hair at the sink mirror).
BRUSH = {
    "bad_hair": {"type": "hairbrush", "activity": "bad_hair", "hand": "R", "mode": "brush",
                 "screen": "", "session_group": "bath_groom", "label": "Haarbürste",
                 "grip": {"offset": [0.0, 0.0, 0.0], "euler": [0.0, 0.0, 0.0]}},
}

BATH_ENV_LABELS = {
    "tub": "Badewanne · Wasser & Rückenlehne",
    "shower": "Dusche · Regenkopf & Wasser",
    "sink": "Waschtisch · Spiegel & Pflege",
    "stool": "Badhocker · Pflege",
    "clothes": "Handtuch & Kleiderwahl",
}

# Session groups keep long Living Mode sessions thematically coherent while the
# client cycles compatible short clips inside the session.
SESSION_LABELS = {
    "phone_call": "Telefonate & Anrufe",
    "phone_sit": "Handy in der Hand",
    "phone_walk": "Handy unterwegs",
    "phone_lie": "Handy liegen",
    "phone_bed": "Handy im Bett",
    "phone_rand": "Spontane Handyszene",
    "bath_phone": "Handy in der Wanne",
    "bath_bathe": "Baden & Entspannen",
    "bath_shower": "Duschen",
    "bath_groom": "Körperpflege am Waschtisch",
    "bath_shave": "Rasur",
    "bath_clothes": "Kleiderwahl",
    "bath_stool": "Beinpflege",
    "fitness_mat": "Yoga & Gymnastik",
    "fitness_equipment": "Gerätetraining",
    "sofa_quiet": "Ruhe auf dem Sofa",
    "conversation": "Gespräche",
    "dance": "Tanzen",
    "walk": "Unterwegs",
}

TAG_WORDS = {
    "bath_bathe": ["bad", "badewanne", "wasser", "entspannen"],
    "bath_shower": ["bad", "dusche", "wasser", "pflege"],
    "bath_groom": ["bad", "pflege", "spiegel", "waschtisch"],
    "bath_shave": ["bad", "pflege", "rasieren", "spiegel"],
    "bath_clothes": ["bad", "pflege", "kleidung", "handtuch"],
    "bath_stool": ["bad", "pflege", "beine"],
    "bath_phone": ["bad", "badewanne", "handy", "smartphone", "foto"],
    "phone_call": ["handy", "smartphone", "telefon", "anruf"],
    "phone_sit": ["handy", "smartphone", "tippen", "lesen"],
    "phone_walk": ["handy", "smartphone", "gehen"],
    "phone_lie": ["handy", "smartphone", "liegen", "lesen"],
    "phone_bed": ["handy", "smartphone", "bett", "lesen"],
    "fitness_mat": ["fitness", "sport", "matte"],
    "fitness_equipment": ["fitness", "sport", "geraet", "hantel"],
    "sofa_quiet": ["sofa", "ruhe", "entspannen"],
    "conversation": ["gespraech", "reden"],
    "dance": ["tanz", "musik"],
    "walk": ["gehen", "unterwegs"],
}


def _session_for(entry: dict) -> str | None:
    aid = entry["id"]
    if aid in PHONE:
        return PHONE[aid]["session_group"]
    if aid == "bad_choosing_clothes":
        return "bath_clothes"
    if aid == "bad_leg_waxing":
        return "bath_stool"
    if aid == "bad_hair":
        return "bath_groom"
    if entry.get("scene") == "bathroom":
        if entry.get("effect") == "bath":
            return "bath_bathe"
        if entry.get("effect") in ("run", "soap", "rinse", "hair"):
            return "bath_shower"
        if entry.get("effect") == "shave":
            return "bath_shave"
        return "bath_groom"
    if entry.get("scene") == "fitness":
        if aid in ("fitness_dumbbell", "fitness_curl_sitting", "fitness_curl_talking",
                   "fitness_deadlift", "fitness_squats"):
            return "fitness_equipment"
        return "fitness_mat"
    if entry.get("category") == "tanz":
        return "dance"
    if entry.get("category") == "unterwegs":
        return "walk"
    if entry.get("scene") == "sofa" and not entry.get("paired"):
        return "sofa_quiet"
    return None


def build_bindings(catalog: dict) -> tuple[dict, dict]:
    by_id = {e["id"]: e for e in catalog["activities"]}
    public_ids = {e["id"] for e in catalog["activities"] if not e.get("private")}
    missing = sorted((set(PHONE) | set(BATH_ANCHORS) | set(BRUSH)) - public_ids)
    if missing:
        raise RuntimeError(f"Prop-Bindings verweisen auf unbekannte/private Aktivitäten: {missing}")

    # Catalogue-level metadata mirror (for UI/search + server validation).
    for e in catalog["activities"]:
        if e.get("private"):
            continue
        aid = e["id"]
        pb = PHONE.get(aid) or BRUSH.get(aid)
        if pb:
            e["prop_binding"] = {
                "type": pb["type"], "mode": pb.get("mode", ""), "screen": pb.get("screen", ""),
                "hand": pb.get("hand", "R"), "session_group": pb.get("session_group", ""),
                "label": pb["label"],
                **({"transfer": pb["transfer"]["type"], "surface": pb["transfer"]["slot"]}
                   if pb.get("transfer") else {}),
            }
        if e.get("scene") == "bathroom":
            anchor = BATH_ANCHORS.get(aid) or BATH_FALLBACK
            e["environment_binding"] = {
                "scene": "bathroom", "slot": anchor["slot"],
                "label": BATH_ENV_LABELS.get(anchor["slot"], "Badezimmer"),
                **({"water": True} if anchor["slot"] == "tub" else {}),
            }
        sess = _session_for(e)
        tags = list(dict.fromkeys(TAG_WORDS.get(sess, []) + ([pb["type"]] if pb else [])))
        if e.get("paired"):
            tags = list(dict.fromkeys(tags + ["gemeinsam"]))
        if tags:
            e["activity_tags"] = tags

    # Ensure the brush effect (hair brushing at the sink, not the shower) exists.
    effects = dict(catalog.get("effects") or {})
    if effects.get("hair") == "bathroom":
        effects["brush"] = "bathroom"
    catalog["effects"] = effects
    if "bad_hair" in by_id:
        by_id["bad_hair"]["effect"] = "brush"

    bindings = {}
    for aid, pb in {**PHONE, **BRUSH}.items():
        b = {k: v for k, v in pb.items() if k != "activity"}
        bindings[aid] = b
    # Expose clip-keyed aliases too so runtime lookup can start from currentClip.
    clip_index = {}
    for aid, b in bindings.items():
        clip_index[by_id[aid].get("clip") or aid] = aid

    sessions = defaultdict(list)
    for e in catalog["activities"]:
        if e.get("private"):
            continue
        sess = _session_for(e)
        if sess:
            sessions[sess].append(e["id"])
    # Stable order: by id, keep groups compact for client cycling.
    sessions = {k: sorted(v) for k, v in sessions.items()}

    doc = {
        "version": VERSION,
        "method": "Bindings abgeleitet aus realer GLB-Skelettanalyse und gemessenen WebGL-Körpergrenzen; "
                  "keine neuen Clips, keine privaten Daten, keine externen Modelle.",
        "bath_geometry": BATH_GEOMETRY,
        "bath_fallback": BATH_FALLBACK,
        "bath_anchors": {aid: dict(a) for aid, a in BATH_ANCHORS.items()},
        "bath_clip_index": {str(by_id[aid].get("clip") or aid): aid for aid in BATH_ANCHORS},
        "surfaces": SURFACES,
        "bindings": bindings,
        "clip_index": clip_index,
        "sessions": sessions,
        "activity_sessions": {aid: sess for sess, ids in sessions.items() for aid in ids},
        "session_labels": SESSION_LABELS,
    }
    report = {
        "version": VERSION,
        "public_total": len(public_ids),
        "smartphone_mapped": len(PHONE),
        "hairbrush_mapped": len(BRUSH),
        "smartphone_by_mode": dict(Counter(b["mode"] for b in PHONE.values())),
        "smartphone_by_screen": dict(Counter(b["screen"] for b in PHONE.values())),
        "smartphone_by_hand": dict(Counter(b["hand"] for b in PHONE.values())),
        "bath_anchors": len(BATH_ANCHORS),
        "bath_by_slot": dict(Counter(a["slot"] for a in BATH_ANCHORS.values())),
        "transfer_bindings": [{"activity": aid, "transfer": b["transfer"], "label": b["label"]}
                              for aid, b in PHONE.items() if b.get("transfer")],
        "session_counts": {k: len(v) for k, v in sessions.items()},
        "unassigned_preserved": [e["id"] for e in catalog["activities"]
                                 if e.get("section") == "unassigned"],
        "unassigned_with_phone_tag": [e["id"] for e in catalog["activities"]
                                      if e.get("section") == "unassigned" and e.get("prop_binding")],
        "private_touched": 0,
        "unsupported_categories_audit": {
            "eating_drinking": "Keine belegten Clip-Labels/Halteposen im lokalen Bestand; kein künstliches Requisit zugeordnet.",
            "tv_remote": "Kein TV-/Fernbedienungsclip im Bestand; Abendentspannung nutzt Sofa-/Handy-/Badszenen.",
            "desk_work": "Kein Schreibtisch-/Laptop-Clip im Bestand; Handy-Screen deckt Tippen/Lesen digital ab.",
            "music_listening": "Keine Kopfhörer-Clips; Musikmodus bleibt Tanzszene.",
            "physical_book_reading": "Kein Buch-Clip; Lesen wird über den Handy-Screen (reader) dargestellt.",
        },
    }
    return doc, report


def write_props(catalog: dict) -> dict:
    doc, report = build_bindings(catalog)
    PROP_OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    REPORT_OUT.parent.mkdir(parents=True, exist_ok=True)
    REPORT_OUT.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    cat = json.loads((WEB / "activities.json").read_text(encoding="utf-8"))
    r = write_props(cat)
    (WEB / "activities.json").write_text(json.dumps(cat, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("V69_PROPS_OK", json.dumps({k: v for k, v in r.items() if not isinstance(v, (dict, list))}, ensure_ascii=False))

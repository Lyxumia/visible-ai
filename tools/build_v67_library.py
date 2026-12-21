"""Build the v69 animation library metadata, curated pair catalogue and private library.

v69 adds prop/environment bindings (smartphone, hairbrush, bath anchors) on top of
the complete restored v68 library; no clip is deleted, hidden or added to private.

Inputs are the existing local manifests (activities_archive_v62.json, current
activities.json, library_manifest.json, library_clips.json and the local full
private_clips.json) plus a read-only motion analysis of the locally built GLBs.
Outputs are the web catalogues consumed by app/jannik.py and the client UI.
No package files, private source names or secrets are copied to the web tree.

Run:
    .venv/bin/python tools/build_v67_library.py
(v68: restores all 287 v67-archived public clips, adds the unassigned section and
marks explicit NUDE clips with a mandatory nude-outfit requirement.)
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from motion_analyze_v67 import analyze_glbs  # noqa: E402

WEB = ROOT / "web/static/avatar3d"
ARCHIVE = WEB / "activities_archive_v62.json"
ACTIVE = WEB / "activities.json"
BASELINE = ROOT / "Avatare/Animations/activities_v66_baseline.json"
LIB_MANIFEST = WEB / "library_manifest.json"
LIB_CLIPS = ROOT / "Avatare/Animations/library_clips.json"
PRIVATE_WEB = WEB / "private_clips.json"
PRIVATE_FULL = ROOT / "Avatare/Animations/private_clips.json"
PAIR_OUT = WEB / "pair_animations.json"
CURATED_OUT = WEB / "curated_manifest.json"
REPORT_OUT = ROOT / "docs/v69_library_report.json"
VERSION = "v69"

# Genuine paired halves activated for v67 (all exist in the audited archive/library
# GLB). Only pairs with evidenced complementary clips are offered as shared.
ADDED_PUBLIC = [
    "ls_conversation_sit_04", "ls_conversation_sit_06", "ls_conversation_sit_08", "ls_conversation_sit_09",
    "ls_conversation_sit_10", "ls_conversation_sit_11", "ls_conversation_sit_12", "ls_conversation_sit_13",
    "ls_conversation_sit_14", "ls_conversation_sit_15",
    "ls_talk2_01", "ls_talk2_04", "ls_talk2_05", "ls_talk2_07", "ls_talk2_08", "ls_talk2_09", "ls_talk2_10",
    *[f"ls_sit_chair_{i:02d}" for i in range(1, 11)],
    *[f"ls_sit_floor_{i:02d}" for i in range(1, 9)],
    "ls_look_up_01", "ls_look_up_02",
    *[f"ls_forehead_kiss_{i:02d}" for i in range(1, 9)],
    *[f"ls_confessing_{i:02d}" for i in list(range(1, 13)) + [15, 16, 17]],
    "a2sit_trost_02", "a2sit_trost_03", "a2_lachen_02",
    "a2sit_sitzgespraech_03", "a2sit_sitzgespraech_04",
    "a2sit_sofagespraech_03", "a2sit_sofagespraech_04",
    "a2sit_sitzdialog_02", "a2sit_sitzdialog_03", "a2sit_sitzdialog_04",
    "a2sit_sofaplausch_02", "a2sit_sofaplausch_03", "a2sit_sofaplausch_04",
    "a2sit_bankgespraech_01", "a2sit_bankgespraech_02",
    "a2lie_bettgespraech_02", "a2lie_bettgespraech_03", "a2lie_bettgespraech_04",
    "a2_stehgespraech_03", "a2_stehgespraech_04",
    "a2_stehgespraech_zwei_01", "a2_stehgespraech_zwei_02", "a2_stehgespraech_zwei_03",
    "a2_gefuehlsgespraech_02", "a2_gefuehlsgespraech_03",
    "a2_ausdrucksgespraech_01", "a2_ausdrucksgespraech_02", "a2_ausdrucksgespraech_03",
    "a2_nahgespraech_01", "a2_nahgespraech_02", "a2_nahgespraech_03",
    "a2_paargespraech_01", "a2_paargespraech_02", "a2_paargespraech_03",
    "a2_dialog_zwei_01", "a2_dialog_zwei_02", "a2_dialog_zwei_03", "a2_dialog_zwei_04",
    "a2_begruessung_02", "a2_begruessung_03", "a2_begruessung_04", "a2_begruessung_05", "a2_begruessung_06",
]

# Public unlabeled pack clips whose pack-prefixed working names violated v67:
# neutral German motion-based display names are derived from the FK analysis.
RENAME_MOTION = (
    "koya_dance_02", "koya_dance_03", "ks_dance_02", "ks_dance_04",
    "rascgal_sit_01", "rascgal_sit_03", "rascgal_sit_04", "rascgal_sit_05", "rascgal_sit_09",
    "stormi_sit_01", "tinisims_gesture_01", "tinisims_gesture_02", "tinisims_gesture_03",
    "utopya_walktalk_01", "utopya_walktalk_02", "utopya_walktalk_07",
)

SECTIONS = [
    {"id": "alltag", "name": "Alltag & Entspannung"},
    {"id": "sport", "name": "Sport & Bewegung"},
    {"id": "unterhaltung", "name": "Unterhaltung & Gespräche"},
    {"id": "ruhe", "name": "Ruhe & Schlaf"},
    {"id": "unassigned", "name": "Nicht zugeordnete Animationen"},
    {"id": "private", "name": "Private Bibliothek", "private": True},
]

# Technically incompatible clips (if any): catalogue metadata remains visible,
# with an explicit reason, but the clip is never offered for playback.
# v68 compatibility audit: all 603 archive clips resolve to a valid GLB clip and
# a valid skeleton analysis, so this list is intentionally empty.
INCOMPATIBLE_CLIPS: dict[str, str] = {}

# Explicit NUDE category (private, explicit source packages): these clips may
# only be played with the NUDE model variant and carry a binding requirement.
NUDE_CATEGORY = {"id": "nude", "name": "NUDE · nur Privatmodus", "private": True}

V66_PUBLIC_IDS = [
    'stand', 'weight_shift', 'relaxed', 'seated', 'crossleg', 'reclined', 'arms_behind_head', 'hands_hips',
    'stretch', 'yoga_flow', 'calisthenics_flow', 'stretch_flow', 'balance_flow', 'dance_groove',
    'dance_step_touch', 'greet', 'farewell', 'talk', 'listen', 'laugh', 'think', 'breath', 'blink', 'gaze',
    'ballet_flow', 'koya_dance_02', 'koya_dance_03', 'ks_dance_02', 'ks_dance_04', 'rascgal_sit_01',
    'rascgal_sit_03', 'rascgal_sit_04', 'rascgal_sit_05', 'rascgal_sit_09', 'stormi_sit_01',
    'tinisims_gesture_01', 'tinisims_gesture_02', 'tinisims_gesture_03', 'bad_shower', 'bad_hair', 'bad_bath',
    'fitness_deadlift', 'fitness_squats', 'ls_conversation_sit_01', 'ls_conversation_sit_02',
    'ls_conversation_sit_05', 'ls_conversation_sit_07', 'ls_confessing_14', 'ls_emotions_01', 'ls_emotions_04',
    'bad_choosing_clothes', 'ls_talk2_02', 'ls_talk2_03', 'ls_talk2_06', 'ls_phone_talk1_02', 'ls_waking_up_01',
    'ls_waking_up_03', 'ls_waking_up_06', 'utopya_walktalk_01', 'utopya_walktalk_02', 'utopya_walktalk_07',
    'a2_ausdrucksgeste_01', 'a2_emotion_06', 'a2_emotion_07', 'a2_begruessung_01', 'a2sit_trost_01',
    'a2_lachen_01', 'a2_alltagsgespraech_04', 'a2_rapbewegung_01', 'a2_flirtgruss_01', 'a2lie_bettgefuehl_01',
    'a2sit_traurige_unterstuetzung_01', 'a2sit_traurige_unterstuetzung_02', 'a2_stehgespraech_01',
    'a2_stehgespraech_02', 'a2sit_sitzgespraech_01', 'a2sit_sitzgespraech_02', 'a2_gefuehlsgespraech_01',
    'a2sit_sitzdialog_01', 'a2sit_sofagespraech_01', 'a2sit_sofagespraech_02', 'a2sit_sofaplausch_01',
    'a2lie_bettgespraech_01', 'a2_spaziergang_01', 'a2_laufstil_01', 'a2_tanzimprovisation_01',
    'a2_telefonat_01', 'a2lie_aufwachen_02', 'a2lie_unruhiger_schlaf_01', 'a2sit_sofaruhe_01', 'a2sit_sofaruhe_02',
]

CATEGORY_SECTION = {
    "grundhaltungen": "alltag", "alltag": "alltag", "bad": "alltag",
    "fitness": "sport", "tanz": "sport", "ballett": "sport", "unterwegs": "sport",
    "gespraech": "unterhaltung", "beziehung": "unterhaltung", "telefon": "unterhaltung",
    "emotionen": "unterhaltung", "gesten": "unterhaltung",
    "sitzen": "ruhe", "fantasie": "unassigned",
}

PRIVATE_POSTURE_ADJ = {"stehend": "Stehende", "sitzend": "Sitzende", "liegend": "Liegende"}
PRIVATE_ARM_LABEL = {"unten": "Arme tief", "Bauch": "Hände am Körper", "Brust": "Hände vor der Brust",
                     "erhoben": "Arme erhoben", "Kopf": "Hand am Kopf"}
PRIVATE_ARM_PREP = {"unten": "mit tiefen Armen", "Bauch": "mit Händen am Körper", "Brust": "mit Händen vor der Brust",
                    "erhoben": "mit erhobenen Armen", "Kopf": "mit einer Hand am Kopf"}

POSTURE_ADJ = {"stehend": "stehende", "sitzend": "sitzende", "liegend": "liegende"}
INTENSITY_ADJ = {"ruhig": "ruhige", "moderat": "moderate", "aktiv": "aktive"}
NOUN_BY_CATEGORY = {
    "tanz": "Tanzsequenz", "ballett": "Ballettsequenz", "fitness": "Trainingssequenz",
    "sitzen": "Sitzsequenz", "gesten": "Geste", "gespraech": "Gesprächssequenz",
    "beziehung": "Nähesequenz", "bad": "Pflegeszene", "alltag": "Alltagsszene",
    "telefon": "Telefonszene", "emotionen": "Emotionsszene", "unterwegs": "Bewegungssequenz",
    "grundhaltungen": "Haltungssequenz", "privat": "Bewegung",
}

FURNITURE_BY_SCENE = {
    "studio": ["Freie Studiofläche"], "living": ["Wohnbereich (freie Fläche)"], "sofa": ["Sofa"],
    "bedroom": ["Bett"], "fitness": ["Trainingsfläche"], "bathroom": ["Badezimmer"],
}


def _label_meaningful(label: str | None) -> bool:
    text = str(label or "").strip()
    if not text:
        return False
    if re.fullmatch(r"\d+", text):
        return False
    if re.fullmatch(r"(?i)animation\s*\d+", text):
        return False
    return len(text) >= 3


def _motion_display_name(category: str, motion: dict | None, ordinal: int) -> str:
    m = motion or {}
    posture = m.get("posture") or "stehend"
    intensity = m.get("intensity") or "ruhig"
    noun = NOUN_BY_CATEGORY.get(category, "Sequenz")
    kind = "Pose" if m.get("static_pose") else "Bewegung"
    return f"{noun} {ordinal} · {INTENSITY_ADJ.get(intensity, 'ruhige')} {POSTURE_ADJ.get(posture, 'stehende')} {kind}"


def _private_display_name(motion: dict, ordinal: int, moving_ordinal: int) -> str:
    posture = motion.get("posture") or "sitzend"
    intensity = motion.get("intensity") or "ruhig"
    arm = motion.get("arm") or "unten"
    kind = "Bewegung" if not motion.get("static_pose") else "Pose"
    adj = PRIVATE_POSTURE_ADJ.get(posture, "Sitzende")
    return f"{adj} {intensity}e {kind} {ordinal} · {PRIVATE_ARM_LABEL.get(arm, 'Arme tief')}"


def _german_role(label: str) -> str:
    low = label.lower()
    gender = "Mann" if "man" in low.split()[0] else ("Frau" if "women" in low or "woman" in low or "she" in low else "Person")
    num = re.search(r"(Man|Women|Woman)\s*(\d+)", label, re.I)
    key = f"{gender} {num.group(2)}" if num else gender
    style = ""
    m = re.search(r"\(([^)]+)\)", label)
    if m:
        part = m.group(1).replace("/", " ")
        words = part.split()
        style_bits = {
            "Talking": "spricht", "Talk": "spricht", "Listening": "hört zu", "Listen": "hört zu",
            "Serious": "ernst", "Normal": "normal", "Worried": "besorgt", "Sad": "traurig",
            "Happy": "fröhlich", "Angry": "verärgert", "Scared": "ängstlich", "Quiet": "still",
            "Look": "Blick", "Speaking": "spricht",
        }
        bits = []
        for w in words:
            bits.append(style_bits.get(w, w))
        style = " ".join(bits)
    elif "(Listen" in label or "(Talk" in label:
        style = "spricht" if "Talk" in label else "hört zu"
    return f"{key} {style}".strip()


def _added_display_name(aid: str, archive_entry: dict, lib: dict | None) -> tuple[str, str | None]:
    label = str((lib or {}).get("label") or "").strip()
    original = label if _label_meaningful(label) else None
    m = re.match(r"ls_sit_chair_(\d+)$", aid)
    if m:
        low = label.lower()
        state = "Traurig" if "sad" in low else ("Selbstsicher" if "bad boy" in low else "Normal")
        num = re.search(r"normal\s*(\d+)", low)
        role = "Sprechen" if "[talk]" in low else "Zuhören"
        tag = f" {num.group(1)}" if num else ""
        return f"Stuhlsitz {m.group(1)} · {state}{tag} ({role})", original
    m = re.match(r"ls_sit_floor_(\d+)$", aid)
    if m:
        low = label.lower()
        role = "Zuhören" if "listen" in low else "Gespräch"
        mode = "traurig" if "sad" in low else ("normal" if "normal" in low else (
            "Schneidersitz" if "crossed" in low else ("kniend" if "kneeling" in low else "")))
        num = re.search(r"(\d+)", low)
        idx = num.group(1) if num else m.group(1)
        return f"Bodensitz · {role} {idx}" + (f" ({mode})" if mode else ""), original
    if aid.startswith("ls_phone_talk1_"):
        role = "Zuhören" if "listening" in label.lower() else "Sprechen"
        topic = "Fröhliches Plaudern" if "happy" in label.lower() else ("Vertrauliches Plaudern" if "naughty" in label.lower() else "Plaudern")
        return f"Telefonat · {topic} ({role})", original
    if aid.startswith("ls_waking_up_"):
        low = label.lower()
        act = "Er schläft" if "sleeping" in low else ("Er ist wach" if "awake" in low else (
            "Er spricht" if "talking" in low else ("Er hört zu" if "listening" in low else archive_entry.get("name", aid))))
        return f"Aufwachen · {act}", original
    if aid.startswith("ls_talk2_"):
        trans = {"Normal Talk": "Normales Sprechen", "Normal Listen": "Normales Zuhören",
                 "Happy Talk": "Fröhliches Sprechen", "Happy Listen": "Fröhliches Zuhören",
                 "Angry Talk": "Verärgertes Sprechen", "Angry Listen": "Verärgertes Zuhören",
                 "Sad Talk": "Trauriges Sprechen", "Sad Listen": "Trauriges Zuhören",
                 "Scared Talk": "Ängstliches Sprechen", "Scared Listen": "Ängstliches Zuhören"}
        return "Stehgespräch · " + trans.get(label, label or archive_entry.get("name", aid)), original
    if aid.startswith("ls_conversation_sit_"):
        return "Sitzgespräch · " + _german_role(label), original
    if aid.startswith("ls_forehead_kiss_"):
        low = label.lower()
        who = "Sie" if low.startswith("she") else "Er"
        if "on the forehead" in low:
            act = "küsst die Stirn"
        elif "kiss" in low:
            act = "umarmt und küsst"
        elif "listening" in low:
            act = "umarmt (hört zu)"
        else:
            act = "umarmt (spricht)"
        return f"Stirnkuss · {who} {act}", original
    if aid.startswith("ls_confessing_"):
        low = label.lower()
        who = "Sie" if low.startswith("she") else "Er"
        if "hand on face" in low:
            act = "hält die Hand am Gesicht (hört zu)" if "listening" in low else "hält die Hand am Gesicht (spricht)"
        elif "happy" in low:
            act = "freut sich (hört zu)" if "listen" in low else "freut sich (spricht)"
        elif "waves" in low:
            act = "winkt lächelnd" if who == "Er" else "blickt und winkt"
        elif "confesses" in low:
            act = "gesteht"
        elif "hug" in low:
            act = "umarmt"
        elif "kiss" in low:
            act = "küsst"
        elif "grabs" in low:
            act = "greift danach"
        elif "sitting nervous" in low:
            act = "sitzt nervös"
        else:
            act = archive_entry.get("name") or aid
        return f"Vertraulichkeit · {who} {act}", original
    if aid.startswith("ls_emotions_"):
        if "LISTEN" in label.upper():
            return "Emotionen · Nein-Sagen (Zuhören)", original
        return "Emotionen · Nein-Sagen (Sprechen)", original
    if aid.startswith("ls_look_up_"):
        return "Aufblicken · " + ("Zuhören" if "listen" in label.lower() else "Sprechen"), original
    if aid == "a2_begruessung_02":
        return "Begrüßung 2 · freundlich", original
    if aid == "a2_begruessung_03":
        return "Begrüßung 3 · kurz", original
    if aid == "a2_begruessung_04":
        return "Begrüßung 4 · herzlich", original
    if aid == "a2_begruessung_05":
        return "Begrüßung 5 · lässig", original
    if aid == "a2_begruessung_06":
        return "Begrüßung 6 · winkend", original
    if aid == "a2_dialog_zwei_01":
        return "Dialog für zwei 1", original
    if aid == "a2_dialog_zwei_02":
        return "Dialog für zwei 2", original
    if aid == "a2_dialog_zwei_03":
        return "Dialog für zwei 3", original
    if aid == "a2_dialog_zwei_04":
        return "Dialog für zwei 4", original
    name = str(archive_entry.get("name") or aid).strip()
    # Strip English role suffixes in favour of a readable German display name when obvious.
    if "·" in name:
        base, tail = name.split("·", 1)
        name = base.strip()
    return name, original


PAIR_DEFS: list[dict] = []


def _add_pair(pair_id, name, scene, kind, placement, a, b, *, family, positive=True, gaze=True,
              evidence="role_labels", sync="start", furniture=None):
    PAIR_DEFS.append({"id": pair_id, "name": name, "scene": scene, "kind": kind, "placement": placement,
                      "a": a, "b": b, "family": family, "positive": bool(positive), "gaze": bool(gaze),
                      "evidence": evidence, "sync": sync,
                      "furniture": furniture or FURNITURE_BY_SCENE.get(scene, [])})


def _define_pairs() -> None:
    # [LS] CONVERSATION SIT – explicit Talking/Listening labels of the same pose pack.
    conv = [
        ("ls_conversation_sit_01", "ls_conversation_sit_04", True),
        ("ls_conversation_sit_05", "ls_conversation_sit_04", True),
        ("ls_conversation_sit_01", "ls_conversation_sit_07", True),
        ("ls_conversation_sit_05", "ls_conversation_sit_07", True),
        ("ls_conversation_sit_06", "ls_conversation_sit_02", True),
        ("ls_conversation_sit_09", "ls_conversation_sit_08", True),
        ("ls_conversation_sit_10", "ls_conversation_sit_11", True),
        ("ls_conversation_sit_12", "ls_conversation_sit_13", True),
        ("ls_conversation_sit_14", "ls_conversation_sit_15", True),
    ]
    for i, (a, b, pos) in enumerate(conv, 1):
        _add_pair(f"pair_conversation_sit_{i:02d}", f"Sitzgespräch {i}", "sofa", "dialog", "sofa_pair",
                  a, b, family="Sitzgespräche [LS]", positive=pos)
    talk2 = [
        ("ls_talk2_02", "ls_talk2_04", True), ("ls_talk2_03", "ls_talk2_06", True),
        ("ls_talk2_05", "ls_talk2_08", False), ("ls_talk2_07", "ls_talk2_10", False),
        ("ls_talk2_09", "ls_talk2_01", False),
    ]
    for i, (a, b, pos) in enumerate(talk2, 1):
        _add_pair(f"pair_talk2_{i:02d}", f"Stehgespräch [LS] {i}", "living", "dialog", "standing_pair",
                  a, b, family="Stehgespräche [LS]", positive=pos)
    chair = [("ls_sit_chair_01", "ls_sit_chair_10", False, "traurig"),
             ("ls_sit_chair_03", "ls_sit_chair_05", True, "selbstsicher"),
             ("ls_sit_chair_04", "ls_sit_chair_07", True, "normal 1"),
             ("ls_sit_chair_06", "ls_sit_chair_09", True, "normal 2"),
             ("ls_sit_chair_08", "ls_sit_chair_02", True, "normal 3")]
    for i, (a, b, pos, tag) in enumerate(chair, 1):
        _add_pair(f"pair_sit_chair_{i:02d}", f"Stuhlsitz-Gespräch {i} · {tag}", "sofa", "dialog", "sofa_pair",
                  a, b, family="Stuhlsitz-Gespräche", positive=pos)
    floor = [("ls_sit_floor_01", "ls_sit_floor_02", False, "traurig"),
             ("ls_sit_03", "ls_sit_04", True, "normal")]
    floor = [("ls_sit_floor_01", "ls_sit_floor_02", False, "traurig"),
             ("ls_sit_floor_03", "ls_sit_floor_04", True, "normal"),
             ("ls_sit_floor_05", "ls_sit_floor_06", True, "Schneidersitz"),
             ("ls_sit_floor_07", "ls_sit_floor_08", True, "kniend")]
    for i, (a, b, pos, tag) in enumerate(floor, 1):
        _add_pair(f"pair_sit_floor_{i:02d}", f"Bodensitz-Gespräch {i} · {tag}", "sofa", "dialog", "floor_pair",
                  a, b, family="Bodensitz-Gespräche", positive=pos)
    _add_pair("pair_emotions_no_no", "Emotionen · Nein-Sagen", "studio", "dialog", "standing_pair",
              "ls_emotions_04", "ls_emotions_01", family="Emotionen")
    _add_pair("pair_look_up_01", "Aufblicken · Gespräch", "studio", "dialog", "standing_pair",
              "ls_look_up_01", "ls_look_up_02", family="Aufblicken")
    forehead = [("ls_forehead_kiss_01", "ls_forehead_kiss_04", "umarmt, spricht"),
                ("ls_forehead_kiss_03", "ls_forehead_kiss_02", "umarmt, hört zu"),
                ("ls_forehead_kiss_05", "ls_forehead_kiss_06", "Kuss"),
                ("ls_forehead_kiss_07", "ls_forehead_kiss_08", "Stirnkuss")]
    for i, (a, b, tag) in enumerate(forehead, 1):
        _add_pair(f"pair_forehead_kiss_{i:02d}", f"Stirnkuss {i} · {tag}", "living", "couple", "standing_pair",
                  a, b, family="Stirnkuss")
    confess = [
        ("pair_confessing_01", "ls_confessing_01", "ls_confessing_02", "Umarmung"),
        ("pair_confessing_02", "ls_confessing_03", "ls_confessing_04", "Kuss"),
        ("pair_confessing_03", "ls_confessing_07", "ls_confessing_06", "Hand am Gesicht"),
        ("pair_confessing_04", "ls_confessing_08", "ls_confessing_05", "Hand am Gesicht 2"),
        ("pair_confessing_05", "ls_confessing_10", "ls_confessing_11", "Fröhliches Gespräch"),
        ("pair_confessing_06", "ls_confessing_09", "ls_confessing_12", "Fröhliches Gespräch 2"),
    ]
    for pid, a, b, tag in confess:
        _add_pair(pid, f"Vertraulichkeit · {tag}", "sofa", "couple", "sofa_pair", a, b, family="Vertraulichkeiten")
    _add_pair("pair_trost_01", "Trost · Still", "sofa", "couple", "sofa_pair",
              "a2sit_trost_01", "a2sit_trost_02", family="Trost")
    _add_pair("pair_trost_02", "Trost · Dialog", "sofa", "couple", "sofa_pair",
              "a2sit_trost_03", "a2sit_trost_02", family="Trost")
    _add_pair("pair_bank_01", "Bankgespräch 1", "sofa", "dialog", "sofa_pair",
              "a2sit_bankgespraech_01", "a2sit_bankgespraech_02", family="Bankgespräche")
    for n, (a, b) in enumerate([("a2sit_sitzgespraech_01", "a2sit_sitzgespraech_02"),
                                ("a2sit_sitzgespraech_03", "a2sit_sitzgespraech_04")], 1):
        _add_pair(f"pair_sofa_{n:02d}", f"Sitzgespräch {n}", "sofa", "dialog", "sofa_pair",
                  a, b, family="Sitzgespräche")
    for n, (a, b) in enumerate([("a2sit_sofagespraech_01", "a2sit_sofagespraech_02"),
                                ("a2sit_sofagespraech_03", "a2sit_sofagespraech_04")], 1):
        _add_pair(f"pair_sofa_talk_{n:02d}", f"Sofagespräch {n}", "sofa", "dialog", "sofa_pair",
                  a, b, family="Sofagespräche")
    for n, (a, b) in enumerate([("a2sit_sitzdialog_01", "a2sit_sitzdialog_02"),
                                ("a2sit_sitzdialog_03", "a2sit_sitzdialog_04")], 1):
        _add_pair(f"pair_sitzdialog_{n:02d}", f"Sitzdialog {n}", "sofa", "dialog", "sofa_pair",
                  a, b, family="Sitzdialoge")
    for n, (a, b) in enumerate([("a2sit_sofaplausch_01", "a2sit_sofaplausch_02"),
                                ("a2sit_sofaplausch_03", "a2sit_sofaplausch_04")], 1):
        _add_pair(f"pair_sofaplausch_{n:02d}", f"Sofaplausch {n}", "sofa", "dialog", "sofa_pair",
                  a, b, family="Sofaplausch")
    for n, (a, b) in enumerate([("a2lie_bettgespraech_01", "a2lie_bettgespraech_02"),
                                ("a2lie_bettgespraech_03", "a2lie_bettgespraech_04")], 1):
        _add_pair(f"pair_bed_talk_{n:02d}", f"Bettgespräch {n}", "bedroom", "bed", "bed_pair",
                  a, b, family="Bettgespräche", gaze=False)
    for n, (a, b) in enumerate([("a2_stehgespraech_01", "a2_stehgespraech_02"),
                                ("a2_stehgespraech_03", "a2_stehgespraech_04")], 1):
        _add_pair(f"pair_standing_{n:02d}", f"Stehgespräch {n}", "living", "dialog", "standing_pair",
                  a, b, family="Stehgespräche")
    _add_pair("pair_standing_zwei_01", "Stehgespräch Zwei", "living", "dialog", "standing_pair",
              "a2_stehgespraech_zwei_01", "a2_stehgespraech_zwei_02", family="Stehgespräche Zwei")
    _add_pair("pair_feeling_01", "Gefühlsgespräch 1", "living", "dialog", "standing_pair",
              "a2_gefuehlsgespraech_01", "a2_gefuehlsgespraech_02", family="Gefühlsgespräche")
    _add_pair("pair_expression_01", "Ausdrucksgespräch 1", "sofa", "dialog", "sofa_pair",
              "a2_ausdrucksgespraech_01", "a2_ausdrucksgespraech_02", family="Ausdrucksgespräche")
    _add_pair("pair_close_01", "Nahgespräch 1", "living", "dialog", "standing_pair",
              "a2_nahgespraech_01", "a2_nahgespraech_02", family="Nahgespräche")
    _add_pair("pair_couple_talk_01", "Paargespräch 1", "living", "couple", "standing_pair",
              "a2_paargespraech_01", "a2_paargespraech_02", family="Paargespräche")
    for n, (a, b) in enumerate([("a2_dialog_zwei_01", "a2_dialog_zwei_02"),
                                ("a2_dialog_zwei_03", "a2_dialog_zwei_04")], 1):
        _add_pair(f"pair_dialog_two_{n:02d}", f"Dialog für zwei {n}", "living", "dialog", "standing_pair",
                  a, b, family="Dialoge für zwei")
    for n, (a, b) in enumerate([("a2_begruessung_01", "a2_begruessung_02"),
                                ("a2_begruessung_03", "a2_begruessung_04"),
                                ("a2_begruessung_05", "a2_begruessung_06")], 1):
        _add_pair(f"pair_greeting_{n:02d}", f"Begrüßung {n}", "studio", "couple", "face_pair",
                  a, b, family="Begrüßungen")


def _tuning(placement: str, kind: str, aid_a: str, aid_b: str) -> dict:
    a = {"x": -0.55, "z": 0.0, "yaw": 0.24}
    b = {"x": 0.55, "z": 0.0, "yaw": -0.24}
    contact, min_sep = "none", 0.92
    if placement == "sofa_pair":
        a = {"x": -0.55, "z": 0.0, "yaw": 0.24}; b = {"x": 0.55, "z": 0.0, "yaw": -0.24}
        if kind == "couple":
            a = {"x": -0.47, "z": 0.0, "yaw": 0.31}; b = {"x": 0.47, "z": 0.0, "yaw": -0.31}
            min_sep = 0.86
            if "forehead_kiss_07" in aid_a or "forehead_kiss_08" in aid_b:
                a = {"x": -0.41, "z": 0.035, "yaw": 0.35}; b = {"x": 0.41, "z": 0.035, "yaw": -0.35}
                contact = "embrace"; min_sep = 0.76
            elif "forehead_kiss_05" in aid_a or "forehead_kiss_06" in aid_b:
                contact = "kiss"; min_sep = 0.78
            elif "trost" in aid_a or "trost" in aid_b:
                a = {"x": -0.46, "z": 0.0, "yaw": 0.30}; b = {"x": 0.46, "z": 0.0, "yaw": -0.30}
                contact = "close"; min_sep = 0.84
    elif placement == "face_pair":
        a = {"x": -0.50, "z": 0.0, "yaw": 0.78}; b = {"x": 0.50, "z": 0.0, "yaw": -0.78}
        contact = "greeting"; min_sep = 0.88
    elif placement == "floor_pair":
        a = {"x": -0.58, "z": 0.0, "yaw": 0.30}; b = {"x": 0.58, "z": 0.0, "yaw": -0.30}
        min_sep = 1.00
    elif placement == "bed_pair":
        a = {"x": -0.48, "z": 0.0, "yaw": 0.0}; b = {"x": 0.48, "z": 0.0, "yaw": 0.0}
        contact = "bed"; min_sep = 0.86
    elif placement == "standing_pair":
        if "nahgespraech" in aid_a or "paargespraech" in aid_a or "gefuehlsgespraech" in aid_a:
            a = {"x": -0.48, "z": 0.0, "yaw": 0.28}; b = {"x": 0.48, "z": 0.0, "yaw": -0.28}
            contact = "close"; min_sep = 0.86
        elif "forehead_kiss" in aid_a or "forehead_kiss" in aid_b:
            # Both halves are standing static embrace/kiss poses; the She halves
            # are authored rotated by 180°, so both roots use the same facing yaw
            # and a close, non-overlapping centre distance (see pair tuning).
            a = {"x": -0.24, "z": 0.02, "yaw": 1.0}; b = {"x": 0.24, "z": 0.02, "yaw": 1.0}
            contact = "kiss" if ("kiss_07" in aid_a or "kiss_08" in aid_b) else "embrace"
            min_sep = 0.42
    # Synchroner Start: identische Startzeit und Dauer, keine B-Rolle-Verzögerung.
    return {"a": a, "b": b, "contact": contact, "min_sep": min_sep, "lead": "a",
            "timing": {"a_delay_s": 0.0, "b_delay_s": 0.0}}


def _role_name(activity: dict, default: str = "act") -> str:
    text = (activity.get("name") or "").lower()
    original = (activity.get("original_name") or "").lower()
    combined = text + " " + original
    if any(k in combined for k in ("spricht", "talking", " talk", "sagt", "confess", "gesteht", "spenden")):
        return "talk"
    if any(k in combined for k in ("hört zu", "listening", " listen", "nimmt an", "annehmen", "zuhör")):
        return "listen"
    return default


def _command_candidates(name: str, base: str | None = None) -> list[str]:
    clean = re.sub(r"\s+", " ", name.replace("„", "").replace("“", "")).strip()
    short = clean.split("·")[0].strip()
    cands = []
    for raw in (base, f"Zeig {clean[:72]}", f"Zeig {short[:72]}"):
        if raw and raw.strip():
            cands.append(re.sub(r"\s+", " ", raw.strip())[:80])
    return list(dict.fromkeys(cands))


def _phrase(text: str) -> str:
    low = str(text or "").lower().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")
    low = re.sub(r"[\-_/]", " ", low)
    low = re.sub(r"[^a-z0-9 ]+", " ", low)
    return " ".join(low.split())


def build() -> dict:
    archive = json.loads(ARCHIVE.read_text(encoding="utf-8"))
    current = json.loads(BASELINE.read_text(encoding="utf-8"))
    lib_manifest = json.loads(LIB_MANIFEST.read_text(encoding="utf-8"))
    lib_full = json.loads(LIB_CLIPS.read_text(encoding="utf-8"))
    priv_full = json.loads(PRIVATE_FULL.read_text(encoding="utf-8"))
    priv_web = json.loads(PRIVATE_WEB.read_text(encoding="utf-8"))
    motion = analyze_glbs()

    lib_by_clip = {c["name"]: c for c in lib_manifest["clips"]}
    lib_by_id = {c["activity_id"]: c for c in lib_manifest["clips"]}
    hash_by_id = {}
    for item in lib_full:
        if isinstance(item, dict) and item.get("id"):
            hash_by_id[item["id"]] = item.get("hash") or ""
    archive_by_id = {a["id"]: a for a in archive["activities"]}
    current_by_id = {a["id"]: a for a in current["activities"]}
    current_public_ids = list(V66_PUBLIC_IDS)
    current_private_ids = [a["id"] for a in current["activities"] if a.get("private")]
    if len(current_private_ids) != 122:
        current_private_ids = [f"private_{i:02d}" for i in range(1, 123)]

    missing = [aid for aid in ADDED_PUBLIC if aid not in archive_by_id or aid not in lib_by_id]
    if missing:
        raise RuntimeError(f"Kuratierte Aktivitäten fehlen im Archiv/Manifest: {missing[:8]}")
    v67_public_ids = list(dict.fromkeys([*current_public_ids, *[aid for aid in ADDED_PUBLIC if aid not in current_public_ids]]))
    # v68: every supported public archive clip is active again. Nothing is hidden
    # or deleted; unclear clips live in their own library section.
    restored_public_ids = [a["id"] for a in archive["activities"]
                           if not a.get("private") and a["id"] not in set(v67_public_ids)]
    active_public_ids = list(dict.fromkeys([*v67_public_ids, *restored_public_ids]))
    added_public_set = set(ADDED_PUBLIC)
    v67_public_set = set(v67_public_ids)
    scene_clip_names = set()
    try:
        scene_manifest = json.loads((ROOT / "web/static/avatar3d/scenes/manifest.json").read_text(encoding="utf-8"))
        scene_clip_names = {str(c.get("name")) for c in (scene_manifest.get("animations") or {}).get("clips", []) if isinstance(c, dict)}
    except Exception:
        scene_clip_names = set()
    extra_clip_names = set()
    try:
        import struct
        def _names(path):
            raw = Path(path).read_bytes(); off = 12; doc = None
            while off < len(raw):
                ln, kind = struct.unpack_from("<II", raw, off); off += 8; chunk = raw[off:off+ln]; off += ln
                if kind == 0x4E4F534A:
                    doc = json.loads(chunk.decode("utf-8"))
            return {a.get("name") for a in (doc or {}).get("animations", [])}
        extra_clip_names = _names(WEB / "animations_extra.glb")
    except Exception:
        extra_clip_names = set()

    private_names: dict[str, str] = {}
    private_meta: dict[str, dict] = {}
    neutral_by_category: dict[str, int] = defaultdict(int)
    group_counters: dict[tuple, int] = defaultdict(int)
    ordered_private = sorted(priv_full["clips"], key=lambda c: int(str(c["id"]).split("_")[1]))
    for item in ordered_private:
        pid = item["id"]
        m = motion.get(pid) or {}
        key = (m.get("posture"), m.get("intensity"), m.get("arm"), bool(m.get("static_pose")))
        group_counters[key] += 1
        ordinal = group_counters[key]
        name = _private_display_name(m, ordinal, ordinal)
        private_names[pid] = name
        private_meta[pid] = {"name": name, "motion": m,
                             "neutral_name_assigned": True,
                             "group": (m.get("posture") or "sitzend")}
    # Guarantee unique private names across motion groups.
    seen_priv_names = Counter(private_names.values())
    if any(v > 1 for v in seen_priv_names.values()):
        # add a stable suffix per duplicate using clip id number
        for pid, nm in list(private_names.items()):
            if seen_priv_names[nm] > 1:
                private_names[pid] = f"{nm} #{int(pid.split('_')[1])}"
                private_meta[pid]["name"] = private_names[pid]

    entries: list[dict] = []
    original_reconstructed = 0
    neutral_assigned = 0
    renamed_public: list[dict] = []

    motion_ordinals: dict[str, int] = defaultdict(int)
    germanized_public: list[dict] = []
    GERMANIZE_PREFIXES = ("ls_conversation_sit_", "ls_talk2_", "ls_emotions_", "ls_confessing_",
                          "ls_forehead_kiss_", "ls_look_up_", "ls_phone_talk1_", "ls_waking_up_",
                          "ls_sit_chair_", "ls_sit_floor_")
    for aid in active_public_ids:
        base = current_by_id.get(aid) or archive_by_id.get(aid)
        if not base:
            raise RuntimeError(f"Aktivität nicht im Archiv: {aid}")
        clip = base.get("clip") or aid
        lib = lib_by_clip.get(clip) or lib_by_id.get(aid)
        if not lib:
            # Built-in rig/extra clips without package metadata.
            lib = None
        m = motion.get(clip) or motion.get(aid) or {}
        category = base["category"]
        name = str(base.get("name") or aid)
        original_name = None
        if lib and _label_meaningful(lib.get("label")):
            original_name = str(lib["label"]).strip()
        if aid in RENAME_MOTION:
            noun = NOUN_BY_CATEGORY.get(category, "Sequenz")
            motion_ordinals[noun] += 1
            ordinal = motion_ordinals[noun]
            name = _motion_display_name(category, m, ordinal)
            original_name = None
            neutral_assigned += 1
            renamed_public.append({"id": aid, "name": name, "posture": m.get("posture"),
                                   "intensity": m.get("intensity")})
        elif aid in added_public_set and aid not in current_public_ids:
            gname, gorig = _added_display_name(aid, base, lib)
            if gorig:
                original_name = gorig
            if gname != str(base.get("name") or aid):
                germanized_public.append({"id": aid, "name": gname})
            name = gname
        elif aid in v67_public_set and aid.startswith(GERMANIZE_PREFIXES):
            gname, gorig = _added_display_name(aid, base, lib)
            if gorig:
                original_name = gorig
            if gname != str(base.get("name") or aid):
                germanized_public.append({"id": aid, "name": gname})
            name = gname
        elif aid not in v67_public_set:
            # Restored archive clip: keep the reviewed archive label, attach the
            # evidenced original package label and the real resource id.
            if not name.strip():
                name = _motion_display_name(category, m, 1)
            if original_name is None and lib is None:
                neutral_assigned += 1
        if original_name and aid not in RENAME_MOTION:
            original_reconstructed += 1
        section = CATEGORY_SECTION.get(category, "alltag")
        unassigned_reason = ""
        if category == "fantasie" or aid.startswith("ls_random_"):
            section = "unassigned"
            unassigned_reason = ("Keine eindeutige Alltags-/Interaktionszuordnung (Fantasie/Mystik)"
                                 if category == "fantasie" else "Spontane Einzelszene ohne eindeutige Familie")
        scene = base.get("scene")
        # v67 visual/scene audit: these clips are standing/sitting in the analysed
        # motion even though the older archive grouped them under the sofa room.
        if aid.startswith("ls_forehead_kiss_") or aid == "ls_confessing_14":
            scene = "living"
        elif aid.startswith("a2_ausdrucksgespraech_"):
            scene = "sofa"
        furniture = FURNITURE_BY_SCENE.get(scene, []) if scene else []
        command = str(base.get("command") or f"Zeig {name}"[:80]).strip()
        alternatives = [str(x).strip() for x in (base.get("alternatives") or []) if str(x).strip()]
        if name != str(base.get("name") or aid):
            command = ""
            alternatives = []
        duration = base.get("duration")
        if not duration or float(duration) <= 0:
            duration = float(m.get("duration") or 0.0)
        if not duration or float(duration) <= 0:
            raise RuntimeError(f"Keine Clip-Dauer für {aid} ({clip})")
        effect = base.get("effect")
        if not effect:
            if category == "fitness":
                effect = "workout"
            elif category == "bad":
                effect = "care"
        if lib:
            source = "Sims-4-Paket"
        elif clip in scene_clip_names:
            source = "Szenen-Clip"
        elif clip in extra_clip_names:
            source = "Erweiterung"
        elif aid.startswith("ballet"):
            source = "Ballet-Referenz"
        else:
            source = "Grundrig"
        incompatible_reason = INCOMPATIBLE_CLIPS.get(aid) or ""
        entry = {
            "id": aid, "clip": clip, "name": name, "category": category, "duration": float(duration),
            "command": command, "alternatives": alternatives, "private": False,
            **({"scene": scene} if scene else {}), **({"effect": effect} if effect else {}),
            "section": section, "original_name": original_name,
            "original_name_source": ("Sims-4-Paketlabel" if original_name else ""),
            "source": source,
            "source_package": (Path(lib["source_package"]).name if lib and lib.get("source_package") else ""),
            "resource_id": hash_by_id.get(aid) or (lib.get("source_key") if lib else "") or clip,
            "participants": 1, "group": "solo",
            "furniture": list(furniture), "outfits": ["alltag", "sport", "nude", "basis"],
            "motion": {k: m.get(k) for k in ("posture", "intensity", "arm", "static_pose", "mean_speed",
                                             "root_travel", "traveling") if k in m},
        }
        if unassigned_reason:
            entry["unassigned_reason"] = unassigned_reason
        if incompatible_reason:
            entry["section"] = "unassigned"
            entry["incompatible"] = True
            entry["incompatible_reason"] = incompatible_reason
            entry["unassigned_reason"] = incompatible_reason
        entries.append(entry)

    # Add the private library entries (all 122 reviewed explicit clips, private-only gating).
    # These explicit NUDE-category clips may only run with the NUDE model variant.
    for item in ordered_private:
        pid = item["id"]
        meta = private_meta[pid]
        m = meta["motion"]
        entries.append({
            "id": pid, "clip": pid, "name": private_names[pid], "category": "nude",
            "category_tags": ["nude", "privat"], "required_outfit": "nude", "nude_required": True,
            "duration": float(item.get("duration") or priv_web_duration(priv_web, pid) or 6.0),
            "command": "", "alternatives": [], "private": True,
            "section": "private", "original_name": None,
            "original_name_source": "intern (nicht im Web-Manifest)",
            "source": "Lokale Privatbibliothek",
            "resource_id": pid,
            "participants": 1, "group": "solo",
            "furniture": [], "outfits": ["nude"],
            "access": "private",
            "motion": {k: m.get(k) for k in ("posture", "intensity", "arm", "static_pose", "mean_speed",
                                             "root_travel", "traveling") if k in m},
        })
    # Unique display names for private entries are guaranteed; double-check all names/commands.
    entry_by_id = {e["id"]: e for e in entries}
    if len(entry_by_id) != len(entries):
        raise RuntimeError("Doppelte Aktivitäts-IDs")

    # Commands must stay globally unique (spoken activation) after restoring 287 clips.
    # Earlier/v67 entries have priority; restored entries with colliding archive phrases
    # get collision-free spoken commands (original archive labels remain untouched).
    owners: dict[str, str] = {}

    def _claim(key: str, eid: str) -> bool:
        if not key:
            return False
        if key in owners and owners[key] != eid:
            return False
        owners[key] = eid
        return True

    def _unique_alt(e: dict, base: str, number: int, forbidden: set[str]) -> str:
        for cand in (base, f"{base} {number}", f"{base} Nummer {number}", f"{base} {number} {e['id']}"):
            c = re.sub(r"\s+", " ", str(cand)).strip()[:80]
            k = _phrase(c)
            if k and k not in forbidden and k not in owners:
                return c
        n = number
        while True:
            c = f"Zeig {e['id'].replace('_', ' ')} {n}"[:80]
            k = _phrase(c)
            if k and k not in owners:
                return c
            n += 1

    # Pass 1: keep existing archive/v67 commands when collision-free; clear conflicts.
    for e in entries:
        if not e["command"]:
            e["command"] = ""
            e["alternatives"] = []
            continue
        key = _phrase(e["command"])
        if not key or not _claim(key, e["id"]):
            e["command"] = ""
            e["alternatives"] = []
            continue
        kept = []
        for alt in e.get("alternatives") or []:
            ak = _phrase(alt)
            if ak and ak != key and _claim(ak, e["id"]):
                kept.append(alt)
        e["alternatives"] = kept

    # Pass 2: generate unique commands/alternatives for private and collision-cleared entries.
    for e in entries:
        if e["command"]:
            continue
        raw_name = (e["name"].split("·")[0].strip() if e["private"] else e["name"].split("·")[0].strip())
        if e["private"]:
            number = int(e["id"].split("_")[1])
            base_name = f"Zeig Privatvorführung {number}"
            chosen = _unique_alt(e, base_name, number, set())
            _claim(_phrase(chosen), e["id"])
        else:
            cands = _command_candidates(e["name"], f"Zeig {raw_name}" if raw_name else None)
            chosen = None
            for c in cands:
                k = _phrase(c)
                if k and k not in owners:
                    chosen = c; _claim(k, e["id"]); break
            if chosen is None:
                number = re.sub(r"\D+", "", e["id"])[-3:] or "0"
                chosen = _unique_alt(e, f"Zeig {raw_name or e['name']} Nummer", number, set())
                _claim(_phrase(chosen), e["id"])
        e["command"] = chosen[:80]
        alts = []
        base_alt = (e["name"] if not raw_name or raw_name != e["name"] else f"Aktiviere {e['name']}")
        for cand in [base_alt, f"Aktiviere {e['name']}", f"Starte {e['name']}", f"Starte {e['id'].replace('_', ' ')}"]:
            if len(alts) >= 3:
                break
            c = re.sub(r"\s+", " ", cand).strip()[:80]
            k = _phrase(c)
            if k and k != _phrase(e["command"]) and k not in owners and all(k != _phrase(a) for a in alts):
                _claim(k, e["id"]); alts.append(c)
        if not alts:
            c = _unique_alt(e, f"Aktiviere {e['name']}", int(re.sub(r"\D+", "", e["id"])[-2:] or 1), {_phrase(e["command"])})
            _claim(_phrase(c), e["id"]); alts.append(c)
        e["alternatives"] = alts

    # --- Curated pair catalogue ------------------------------------------------
    _define_pairs()
    pair_index: dict[str, list[str]] = defaultdict(list)
    pairs_out = []
    missing_pairs = []
    for i, d in enumerate(PAIR_DEFS, 1):
        a = entry_by_id.get(d["a"])
        b = entry_by_id.get(d["b"])
        if not a or not b:
            missing_pairs.append(d["id"])
            continue
        if a["private"] or b["private"]:
            raise RuntimeError(f"Private Rolle in öffentlichem Paar: {d['id']}")
        ra = {"activity": a["id"], "clip": a["clip"], "name": a["name"], "duration": a["duration"],
              "role": _role_name(a)}
        rb = {"activity": b["id"], "clip": b["clip"], "name": b["name"], "duration": b["duration"],
              "role": _role_name(b)}
        if a.get("required_outfit"):
            ra["required_outfit"] = a["required_outfit"]
        if b.get("required_outfit"):
            rb["required_outfit"] = b["required_outfit"]
        if d["kind"] in ("dialog", "bed") and ra["role"] == "act" and rb["role"] == "act":
            # For mirror/half pairs use talk/listen only if labels prove it; keep act otherwise.
            pass
        tuning = _tuning(d["placement"], d["kind"], d["a"], d["b"])
        role_label_families = ("Sitzgespräche [LS]", "Stehgespräche [LS]", "Stuhlsitz-Gespräche",
                               "Bodensitz-Gespräche", "Emotionen", "Aufblicken", "Stirnkuss", "Vertraulichkeiten")
        evidence = "role_labels" if d["family"] in role_label_families else "same_pose_pack"
        pair = {
            "id": d["id"], "name": d["name"], "family": d["family"], "scene": d["scene"], "kind": d["kind"],
            "placement": d["placement"], "sync": d["sync"], "gaze": d["gaze"], "outfits": "all",
            "outfits_detail": ["alltag", "sport", "nude", "basis"],
            "private": False, "participants": 2, "positive": d["positive"],
            "evidence": evidence, "furniture": d["furniture"],
            "roles": {"a": ra, "b": rb}, "tuning": tuning,
        }
        pairs_out.append(pair)
        pair_index[a["id"]].append(pair["id"])
        pair_index[b["id"]].append(pair["id"])
    if missing_pairs:
        raise RuntimeError(f"Paare mit fehlenden Aktivitäten: {missing_pairs}")
    # Mark paired role activities so the UI can separate solo and shared library lists.
    for aid in pair_index:
        if aid in entry_by_id:
            entry_by_id[aid]["shared_capable"] = True
            entry_by_id[aid]["paired"] = True
            entry_by_id[aid]["family"] = next((p["family"] for p in pairs_out if p["roles"]["a"]["activity"] == aid or p["roles"]["b"]["activity"] == aid), "")
    # Family assignments for solo-only clips (variants grouped in the library UI).
    for e in entries:
        if e["private"]:
            e["family"] = "private_" + (e.get("motion", {}).get("posture") or "bewegung")
            continue
        if e.get("family"):
            continue
        aid = e["id"]
        if aid.startswith("ballet"):
            e["family"] = "Ballett"
        elif aid.startswith("ls_confessing"):
            e["family"] = "Vertraulichkeiten"
        elif aid.startswith("a2lie_bettgespraech"):
            e["family"] = "Bettgespräche"
        elif aid.startswith(("koya_dance_", "ks_dance_", "dance_", "a2_tanz", "a2_rap", "flether_soft_tease")):
            e["family"] = "Tanzsequenzen"
        elif aid.startswith(("yoga", "calisthenics", "stretch_flow", "balance_flow", "a2_laufstil", "fitness_", "a2_sport", "a2_actionsprung")):
            e["family"] = "Training & Fitness"
        elif aid.startswith(("rascgal_sit", "stormi_sit", "stormi_idle", "seated", "crossleg", "a2sit_sitznickerchen")):
            e["family"] = "Sitzhaltungen"
        elif aid.startswith(("tinisims", "a2_ausdrucksgeste", "a2_begruessung", "a2_flirtgruss", "greet", "a2_lachen", "ds_smirk", "ls_seductive", "ls_date_wink")):
            e["family"] = "Gesten & Begrüßungen"
        elif aid.startswith(("bad_", "ls_date_mirror")):
            e["family"] = "Bad & Pflege"
        elif aid.startswith(("ls_waking_up", "a2lie_aufwachen", "a2lie_unruhiger", "a2lie_bettgefuehl", "reclined", "sleep")):
            e["family"] = "Schlafen & Aufwachen"
        elif aid.startswith(("ls_phone", "ls_phone2", "a2_telefonat", "a2_handy", "a2_anruf", "a2_gehen_mit_handy")):
            e["family"] = "Telefonieren"
        elif aid.startswith(("a2_ouija",)):
            e["family"] = "Ouija & Mystik"
        elif aid.startswith(("ls_random",)):
            e["family"] = "Spontane Szenen"
        elif aid.startswith(("ls_rejection",)):
            e["family"] = "Ablehnung"
        elif aid.startswith(("ls_unwanted_hug",)):
            e["family"] = "Unerwünschte Umarmung"
        elif aid.startswith(("ls_heart_attack",)):
            e["family"] = "Herzinfarkt-Szene"
        elif aid.startswith(("ls_looks", "ls_look_up")):
            e["family"] = "Blicke & Aufblicken"
        elif aid.startswith(("ls_emotions", "a2_emotion")):
            e["family"] = "Emotionen"
        elif aid.startswith(("a2_verletzung", "a2_sorge", "a2_mitgefuehl", "a2_bitte_geh_nicht")):
            e["family"] = "Emotionen & Mitgefühl"
        elif aid.startswith(("a2_knien",)):
            e["family"] = "Knien"
        elif aid.startswith(("ls_conversation_sit", "a2sit_sitzgespraech", "a2sit_sitzdialog")):
            e["family"] = "Sitzgespräche"
        elif aid.startswith(("a2sit_sofagespraech", "a2sit_sofaunterhaltung", "a2sit_sofaplausch")):
            e["family"] = "Sofagespräche"
        elif aid.startswith(("a2sit_bankgespraech",)):
            e["family"] = "Bankgespräche"
        elif aid.startswith(("a2sit_trost", "a2sit_traurige")):
            e["family"] = "Trost"
        elif aid.startswith(("a2_alltagsgespraech", "a2_entschuldigung", "a2_stehmonolog", "a2_gespraech_winken", "a2_stehgespraech", "a2_gefuehlsgespraech", "a2_ausdrucksgespraech", "a2_nahgespraech", "a2_paargespraech", "a2_dialog_zwei")):
            e["family"] = "Gespräche"
        elif aid.startswith(("a2_bewegung", "a2_geh", "a2_spaziergang", "a2_laufstrecke", "a2_gemeinsam_gehen", "utopya_walktalk", "ls_walk")):
            e["family"] = "Gehen & Bewegung"
        elif aid in ("stand", "weight_shift", "relaxed", "breath", "blink", "gaze"):
            e["family"] = "Grundhaltungen"
        else:
            e["family"] = CATEGORY_SECTION.get(e["category"], "alltag")

    # Sort active entries: keep curated active public order then additions, private at end.
    ordered_entries = [entry_by_id[aid] for aid in active_public_ids] + [entry_by_id[pid] for pid in current_private_ids]
    if len(ordered_entries) != len(entries):
        # Include any private entries absent from the old active list.
        extra = [e for e in entries if e["id"] not in {x["id"] for x in ordered_entries}]
        ordered_entries.extend(extra)

    # Categories: all v67 categories except the old private placeholder, plus the
    # restored "fantasie" category and the explicit private NUDE category.
    category_ids = [c.get("id") for c in current.get("categories", []) if isinstance(c, dict)]
    catalog_categories = [dict(c) for c in current.get("categories", [])
                          if isinstance(c, dict) and c.get("id") not in ("privat", "nude")]
    archive_categories = {c.get("id"): c for c in archive.get("categories", []) if isinstance(c, dict) and c.get("id")}
    for cid in ("fantasie",):
        if cid not in {c.get("id") for c in catalog_categories} and cid in archive_categories:
            catalog_categories.append(dict(archive_categories[cid]))
    catalog_categories.append(dict(NUDE_CATEGORY))
    catalog = {
        "version": VERSION,
        "categories": catalog_categories,
        "library_sections": SECTIONS,
        "scenes": current["scenes"],
        "effects": current["effects"],
        "activities": ordered_entries,
    }
    # v69: reusable prop / bath-anchor bindings and activity tags (metadata only;
    # all 603 clips, their sections, commands and private access remain intact).
    from build_v69_props import write_props
    prop_report = write_props(catalog)
    ACTIVE.write_text(json.dumps(catalog, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    pair_doc = {
        "version": VERSION,
        "count": len(pairs_out),
        "method": "Nur belegte komplementäre Rollen-/Partnerclips; keine synthetischen Einzelclip-Kombinationen, keine privaten Paare.",
        "pairs": pairs_out,
        "activity_index": dict(sorted(pair_index.items())),
        "families": sorted({p["family"] for p in pairs_out}),
        "kinds": sorted({p["kind"] for p in pairs_out}),
        "placements": sorted({p["placement"] for p in pairs_out}),
        "outfits_compatibility": "all",
        "outfits_detail": ["alltag", "sport", "nude", "basis"],
        "private_pairs": 0,
    }
    # v68 spatial/anatomical corrections from the real GLB skeleton poses.
    from build_v68_pairs import apply_spatial_corrections
    pair_doc = apply_spatial_corrections(pair_doc, catalog)
    PAIR_OUT.write_text(json.dumps(pair_doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    # --- Private manifests ------------------------------------------------------
    web_private_clips = []
    full_private_clips = []
    full_by_id = {c["id"]: c for c in priv_full["clips"]}
    web_by_id = {c["id"]: c for c in priv_web["clips"]}
    for item in ordered_private:
        pid = item["id"]
        m = private_meta[pid]["motion"]
        web_item = {
            "id": pid, "name": private_names[pid], "duration": float(item.get("duration") or web_by_id.get(pid, {}).get("duration") or 6.0),
            "category": "nude", "category_tags": ["nude", "privat"], "required_outfit": "nude",
            "nude_required": True, "section": "private", "group": "solo", "participants": 1,
            "outfits": ["nude"],
            "neutral_name_assigned": True,
            "motion": {k: m.get(k) for k in ("posture", "intensity", "arm", "static_pose", "mean_speed",
                                             "root_travel", "traveling") if k in m},
        }
        web_private_clips.append(web_item)
        full = dict(full_by_id.get(pid, item))
        full["display_name"] = private_names[pid]
        full["original_name"] = str(full.get("source_clip_name") or "") or None
        full["category"] = "nude"
        full["category_tags"] = ["nude", "privat"]
        full["required_outfit"] = "nude"
        full["nude_required"] = True
        full["motion"] = web_item["motion"]
        full_private_clips.append(full)
    PRIVATE_WEB.write_text(json.dumps({"version": VERSION, "count": len(web_private_clips), "clips": web_private_clips},
                                      ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    PRIVATE_FULL.write_text(json.dumps({**{k: v for k, v in priv_full.items() if k != "clips"},
                                        "version": VERSION, "count": len(full_private_clips),
                                        "clips": full_private_clips}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    # --- Curated manifest / report ---------------------------------------------
    archive_public_ids = {a["id"] for a in archive["activities"] if not a.get("private")}
    active_public_set = set(active_public_ids)
    unassigned_ids = [e["id"] for e in ordered_entries if e.get("section") == "unassigned"]
    incompatible_ids = [e["id"] for e in ordered_entries if e.get("incompatible")]
    curated = {
        "version": VERSION,
        "active_public": len(active_public_ids),
        "active_private": len(current_private_ids),
        "archived_public": len(archive_public_ids - active_public_set),
        "archived_public_ids": sorted(archive_public_ids - active_public_set),
        "added_public_ids": [aid for aid in active_public_ids if aid not in set(v67_public_ids)],
        "restored_public_ids": list(restored_public_ids),
        "active_public_ids": list(active_public_ids),
        "unassigned_ids": unassigned_ids,
        "incompatible_ids": incompatible_ids,
        "pair_count": len(pairs_out),
        "pair_private_count": 0,
    }
    CURATED_OUT.write_text(json.dumps(curated, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    priv_posture = Counter((e.get("motion") or {}).get("posture") for e in ordered_entries if e["private"])
    priv_intensity = Counter((e.get("motion") or {}).get("intensity") for e in ordered_entries if e["private"])
    active_with_orig = [e for e in ordered_entries if not e["private"] and e.get("original_name")]
    active_renamed = [e for e in ordered_entries if e["id"] in RENAME_MOTION]
    report = {
        "version": VERSION,
        "active_total": len(ordered_entries),
        "active_public": len(active_public_ids),
        "active_private": len(current_private_ids),
        "restored_public_clips_from_v67_archive": len(restored_public_ids),
        "added_public_clips": len(restored_public_ids),
        "v67_active_public": len(v67_public_ids),
        "v67_archived_public": len(archive_public_ids - set(v67_public_ids)),
        "archived_public": curated["archived_public"],
        "library_sections": len(SECTIONS),
        "unassigned_total": len(unassigned_ids),
        "unassigned_ids": unassigned_ids,
        "incompatible_total": len(incompatible_ids),
        "incompatible_clips": [{"id": eid, "reason": INCOMPATIBLE_CLIPS.get(eid, "")} for eid in incompatible_ids],
        "nude_required_total": sum(1 for e in ordered_entries if e.get("required_outfit") == "nude"),
        "nude_category_ids": [e["id"] for e in ordered_entries if e.get("category") == "nude"],
        "original_names_reconstructed_active_public": len(active_with_orig),
        "germanized_display_names_active_public": len(germanized_public),
        "original_names_reconstructed_library_manifest": sum(
            1 for c in lib_manifest["clips"] if _label_meaningful(c.get("label"))),
        "neutral_names_assigned_total": len(active_renamed) + len(ordered_private),
        "neutral_names_assigned_public": len(active_renamed),
        "neutral_names_assigned_private": len(ordered_private),
        "renamed_public_clips": renamed_public,
        "curated_pair_count": len(pairs_out),
        "curated_pair_families": len({p["family"] for p in pairs_out}),
        "curated_pair_kinds": dict(Counter(p["kind"] for p in pairs_out)),
        "curated_pair_scenes": dict(Counter(p["scene"] for p in pairs_out)),
        "private_pairs": 0,
        "removed_synthetic_pairs_from_v56": 212 - len(pairs_out),
        "private_motion_posture": dict(priv_posture),
        "private_motion_intensity": dict(priv_intensity),
        "pair_evidence": dict(Counter(p["evidence"] for p in pairs_out)),
        "category_counts": dict(Counter(e["category"] for e in ordered_entries)),
        "section_counts": dict(Counter(e.get("section") for e in ordered_entries)),
        "motion_valid_total": len(motion),
        "prop_bindings": {k: prop_report.get(k) for k in ("smartphone_mapped", "hairbrush_mapped", "bath_anchors", "session_counts", "transfer_bindings")},
        "sources": "activities_archive_v62.json, activities_v66_baseline.json, library_manifest.json, "
                   "Avatare/Animations/library_clips.json, Avatare/Animations/private_clips.json, "
                   "lokale GLB-Bewegungsanalyse (inkl. animations_scenes.glb)",
    }
    REPORT_OUT.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("V68_LIBRARY_OK", json.dumps({k: v for k, v in report.items() if not isinstance(v, (dict, list))}, ensure_ascii=False))
    return report


def priv_web_duration(priv_web: dict, pid: str) -> float:
    for c in priv_web.get("clips", []):
        if c.get("id") == pid:
            return float(c.get("duration") or 0)
    return 0.0


if __name__ == "__main__":
    build()

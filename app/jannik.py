"""Opt-in Blender gallery and legacy Jannik portrait. Only pixels leave Blender."""
from __future__ import annotations

import asyncio
import base64
from io import BytesIO
import json
import math
import os
from pathlib import Path
import re
import shutil

from . import config
from PIL import Image

try:
    from Avatare.Skripte.avatar_registry import AVATARS
except ModuleNotFoundError:  # deployments without the optional Blender project
    AVATARS = {}

SCRIPT = config.ROOT / "Avatare/Skripte/avatar_jannik_live.py"
CLIPS = frozenset(("stand", "weight_shift", "relaxed", "listen", "think", "talk", "greet",
                   "laugh", "stretch", "dance_groove", "yoga_flow", "calisthenics_flow",
                   "stretch_flow", "balance_flow"))
# Client-side scene animation clips built from the approved workout/get-ready packs.
SCENE_CLIPS = {
    "rascgal_workout_01": 4.7, "rascgal_workout_02": 8.367, "rascgal_workout_03": 8.367,
    "ds_getready_01": 8.933, "ds_getready_02": 24.0, "ds_getready_03": 24.0,
}
SCENE_MANIFEST_PATH = config.WEB_DIR / "static/avatar3d/scenes/manifest.json"
_SCENE_CLIPS_LIVE = None
SCENE_METADATA = ("scene", "effect")
# v67 library metadata exposed to the control UI (all values are already
# sanitised in the web catalogues; private source packages never appear here).
LIBRARY_METADATA = ("section", "original_name", "original_name_source", "source", "source_package",
                    "resource_id", "source_key", "source_pose", "participants", "group", "furniture", "outfits", "motion",
                    "family", "paired", "shared_capable", "access", "category_tags",
                    "required_outfit", "nude_required", "unassigned_reason",
                    "incompatible", "incompatible_reason",
                    # v69: prop / environment bindings and searchable activity tags.
                    "prop_binding", "environment_binding", "activity_tags")
# Fallback metadata; the live catalog (activities.json) is authoritative so a
# newly imported scene/effect is accepted without touching server code.
DEFAULT_SCENES = (
    {"id": "studio", "name": "Studio", "sub": "Schlichter Podest"},
    {"id": "living", "name": "Wohnbereich", "sub": "Panoramafenster & Warmlicht"},
    {"id": "sofa", "name": "Sofa", "sub": "Gemütliche Sitzecke"},
    {"id": "bedroom", "name": "Schlafzimmer", "sub": "Bett & Nachtlicht"},
    {"id": "fitness", "name": "Fitnessstudio", "sub": "Hanteln, Geräte & Rubber Floor"},
    {"id": "bathroom", "name": "Badezimmer", "sub": "Mosaik, Dusche & Badewanne"},
    {"id": "kitchen", "name": "Küche & Essbereich", "sub": "Insel, Herd, Spüle & Esstisch"},
    {"id": "study", "name": "Arbeitszimmer", "sub": "Schreibtisch, Monitor & Bücherregal"},
    {"id": "sauna", "name": "Sauna & Wellness", "sub": "Holzsauna, Aufguss & zwei Wellnessliegen"},
)
DEFAULT_EFFECTS = {"workout": "fitness", "run": "bathroom", "hair": "bathroom", "soap": "bathroom",
                   "rinse": "bathroom", "bath": "bathroom", "shave": "bathroom", "care": "bathroom",
                   "brush": "bathroom", "cook": "kitchen", "sauna": "sauna", "aufguss": "sauna"}
ALLOWED_SCENES = frozenset(item["id"] for item in DEFAULT_SCENES)
ALLOWED_EFFECTS = frozenset(DEFAULT_EFFECTS)
MOVEMENTS = {
    "stand": ("Ruhe", 8), "weight_shift": ("Gewicht verlagern", 8), "relaxed": ("Locker stehen", 8),
    "seated": ("Sitzen", 8), "crossleg": ("Schneidersitz", 3.03), "reclined": ("Liegen", 8),
    "arms_behind_head": ("Arme hinter dem Kopf", 8), "hands_hips": ("Hände an der Hüfte", 8),
    "stretch": ("Strecken", 5.8), "yoga_flow": ("Yoga", 12),
    "calisthenics_flow": ("Gymnastik", 12), "stretch_flow": ("Dehnung", 12), "balance_flow": ("Gleichgewicht", 12),
    "dance_groove": ("Tanzen", 6), "dance_step_touch": ("Seitwärtsschritte", 5),
    "greet": ("Winken", 3.1), "farewell": ("Abschied", 3.5), "talk": ("Sprechen", 5.8),
    "listen": ("Zuhören", 6.4), "laugh": ("Lachen", 3.5), "think": ("Nachdenken", 5.6),
    "breath": ("Atmen", 5.2), "blink": ("Blinzeln", 0.5), "gaze": ("Blick", 4.2),
    **{f"ballet_pose_{i:02d}": (f"Ballett · Pose {i}", 4) for i in range(1, 12)},
    "ballet_flow": ("Ballett · Ablauf", 25.7),
}

EXTRA_MOVEMENTS = {
    "koya_dance_02": ['KOYA Tanz 2', 17.4],
    "koya_dance_03": ['KOYA Tanz 3', 21.8],
    "koya_dance_04": ['KOYA Tanz 4', 14.4],
    "koya_dance_05": ['KOYA Tanz 5', 40.87],
    "koya_dance_06": ['KOYA Tanz 6', 33.27],
    "ks_dance_02": ['KS Tanz 2', 33.17],
    "ks_dance_03": ['KS Tanz 3', 21.6],
    "ks_dance_04": ['KS Tanz 4', 27.57],
    "ks_dance_05": ['KS Tanz 5', 38.67],
    "ks_dance_06": ['KS Tanz 6', 20.7],
    "ks_dance_07": ['KS Tanz 7', 34.5],
    "rascgal_sit_01": ['RASCGAL Sitzen 1', 3.03],
    "rascgal_sit_02": ['RASCGAL Sitzen 2', 3.03],
    "rascgal_sit_03": ['RASCGAL Sitzen 3', 4.03],
    "rascgal_sit_04": ['RASCGAL Sitzen 4', 7.7],
    "rascgal_sit_05": ['RASCGAL Sitzen 5', 6.7],
    "rascgal_sit_06": ['RASCGAL Sitzen 6', 3.03],
    "rascgal_sit_07": ['RASCGAL Sitzen 7', 6.03],
    "rascgal_sit_08": ['RASCGAL Sitzen 8', 5.03],
    "rascgal_sit_09": ['RASCGAL Sitzen 9', 10.7],
    "rascgal_sit_10": ['RASCGAL Sitzen 10', 3.03],
    "rascgal_sit_11": ['RASCGAL Sitzen 11', 3.03],
    "rascgal_sit_12": ['RASCGAL Sitzen 12', 3.03],
    "rascgal_sit_13": ['RASCGAL Sitzen 13', 3.03],
    "rascgal_sit_14": ['RASCGAL Sitzen 14', 3.03],
    "rascgal_sit_15": ['RASCGAL Sitzen 15', 2.7],
    "rascgal_sit_16": ['RASCGAL Sitzen 16', 2.7],
    "rascgal_sit_17": ['RASCGAL Sitzen 17', 2.7],
    "rascgal_sit_18": ['RASCGAL Sitzen 18', 3.03],
    "stormi_idle_01": ['STORMI Ruhe 1', 8.03],
    "stormi_idle_02": ['STORMI Ruhe 2', 16.53],
    "stormi_idle_03": ['STORMI Ruhe 3', 24.53],
    "stormi_idle_04": ['STORMI Ruhe 4', 16.7],
    "stormi_idle_05": ['STORMI Ruhe 5', 16.7],
    "stormi_idle_06": ['STORMI Ruhe 6', 16.7],
    "stormi_sit_01": ['STORMI Sitzen 1', 33.37],
    "stormi_sit_02": ['STORMI Sitzen 2', 19.37],
    "stormi_sit_03": ['STORMI Sitzen 3', 33.37],
    "stormi_sit_04": ['STORMI Sitzen 4', 16.7],
    "stormi_sit_05": ['STORMI Sitzen 5', 19.37],
    "stormi_sit_06": ['STORMI Sitzen 6', 16.7],
    "tinisims_gesture_01": ['TINISIMS Geste 1', 6.57],
    "tinisims_gesture_02": ['TINISIMS Geste 2', 23.5],
    "tinisims_gesture_03": ['TINISIMS Geste 3', 11.53],
    "tinisims_gesture_04": ['TINISIMS Geste 4', 12.93],
}
MOVEMENTS.update(EXTRA_MOVEMENTS)
BASE_CLIP_NAMES = frozenset(MOVEMENTS)
MOVEMENTS.update({
    "fitness_dumbbell": ("Bizeps-Curl im Stehen", 8.367),
    "fitness_curl_sitting": ("Bizeps-Curl im Sitzen", 4.7),
    "fitness_curl_talking": ("Bizeps-Curl im Gespräch", 8.367),
    "bad_shower": ("Duschen", 15.6),
    "bad_hair": ("Haare pflegen", 7.6),
    "bad_bath": ("Baden", 5.367),
    "bad_shave": ("Rasieren", 24.0),
    "bad_care": ("Körperpflege", 8.933),
    "bad_shave_talk": ("Beim Rasieren reden", 24.0),
})
PRIVATE_CLIPS_PATH = config.WEB_DIR / "static/avatar3d/private_clips.json"


def _load_private_movements() -> dict[str, tuple[str, float]]:
    """Private clip library (v64: existing 41 + curated local XXX clips)."""
    try:
        raw = json.loads(PRIVATE_CLIPS_PATH.read_text(encoding="utf-8"))
        entries: dict[str, tuple[str, float]] = {}
        for item in raw.get("clips", []):
            if not isinstance(item, dict):
                continue
            cid = str(item.get("id") or "")
            if not cid.startswith("private_"):
                continue
            number = int(cid.split("_", 1)[1])
            entries[cid] = (str(item.get("name") or f"Privatclip {number}"),
                            float(item.get("duration") or 6.0))
        if entries:
            return entries
    except Exception:
        pass
    return {f"private_{i:02d}": (f"Privat · Clip {i}", 6) for i in range(1, 42)}


PRIVATE_MOVEMENTS = _load_private_movements()
OUTFITS = {"alltag": "Alltag", "sport": "Sport"}
ACTIVITY_CATALOG_PATH = config.WEB_DIR / "static/avatar3d/activities.json"
LIBRARY_MANIFEST_PATH = config.WEB_DIR / "static/avatar3d/library_manifest.json"
KITCHEN_MANIFEST_PATH = config.WEB_DIR / "static/avatar3d/kitchen_computer_manifest.json"
_ACTIVITY_CATALOG = None
_LIBRARY_CLIPS = None
_KITCHEN_CLIPS = None


def scene_clips() -> dict:
    """Scene-animation manifest; a newly imported scene clip is picked up here."""
    global _SCENE_CLIPS_LIVE
    if _SCENE_CLIPS_LIVE is None:
        clips = {}
        try:
            raw = json.loads(SCENE_MANIFEST_PATH.read_text(encoding="utf-8"))
            for item in (raw.get("animations") or {}).get("clips", []):
                if not isinstance(item, dict):
                    continue
                name = str(item.get("name") or "")
                dur = item.get("duration")
                if not name or name in clips or type(dur) not in (int, float) or dur <= 0:
                    raise ValueError(f"Ungültiger Szenen-Clip im Manifest: {item!r}")
                clips[name] = float(dur)
        except FileNotFoundError:
            clips = dict(SCENE_CLIPS)
        _SCENE_CLIPS_LIVE = clips
    return _SCENE_CLIPS_LIVE


def library_clips() -> dict:
    """Manifest of the audited animation library (clip name -> metadata)."""
    global _LIBRARY_CLIPS
    if _LIBRARY_CLIPS is None:
        raw = json.loads(LIBRARY_MANIFEST_PATH.read_text(encoding="utf-8"))
        clips = {}
        for item in raw.get("clips", []):
            if not isinstance(item, dict):
                continue
            name = str(item.get("name") or "")
            if not name or name in clips:
                raise ValueError(f"Ungültiger oder doppelter Library-Clip: {name!r}")
            clips[name] = {
                "activity_id": str(item.get("activity_id") or name),
                "activity_name": str(item.get("activity_name") or name),
                "duration": float(item.get("duration") or 0),
                "category": str(item.get("category") or ""),
            }
        _LIBRARY_CLIPS = clips
    return _LIBRARY_CLIPS


def kitchen_clips() -> dict:
    """Manifest of the audited v70 kitchen/computer import (clip -> metadata)."""
    global _KITCHEN_CLIPS
    if _KITCHEN_CLIPS is None:
        raw = json.loads(KITCHEN_MANIFEST_PATH.read_text(encoding="utf-8"))
        clips = {}
        for item in raw.get("clips", []):
            if not isinstance(item, dict):
                continue
            name = str(item.get("name") or "")
            if not name or name in clips:
                raise ValueError(f"Ungültiger oder doppelter v70-Clip: {name!r}")
            clips[name] = {
                "activity_id": str(item.get("activity_id") or name),
                "activity_name": str(item.get("activity_name") or name),
                "duration": float(item.get("duration") or 0),
                "category": str(item.get("category") or ""),
            }
        if len(clips) != int(raw.get("clip_count") or len(clips)):
            raise ValueError("v70-Clipanzahl passt nicht zum Manifest")
        _KITCHEN_CLIPS = clips
    return _KITCHEN_CLIPS


def all_pack_clips() -> dict:
    return {**library_clips(), **kitchen_clips()}


for _lib_name, _lib in all_pack_clips().items():
    MOVEMENTS[_lib["activity_id"]] = (_lib["activity_name"] or _lib_name, _lib["duration"])

# v70 sauna/wellness activities reuse existing clips; register their stable
# activity IDs for catalog validation (the clips themselves stay unchanged).
SAUNA_ACTIVITY_IDS = {
    "w70_sauna_sit_calm": ("Saunabank · ruhig sitzen", 8.0),
    "w70_sauna_sit_relax": ("Saunabank · entspannt auf der oberen Bank", 7.7),
    "w70_sauna_water_silent": ("Sauna · Wasser trinken", 18.367),
    "w70_sauna_water_talk": ("Sauna · Wasser trinken & plaudern", 14.7),
    "w70_sauna_aufguss_silent": ("Aufguss geben · still", 9.033),
    "w70_sauna_aufguss_talk": ("Aufguss geben & erzählen", 9.033),
    "w70_rest_stretch": ("Im Ruhebereich strecken", 5.8),
    "w70_lounge_rest": ("Wellnessliege · ruhen", 5.367),
    "w70_lounge_calm": ("Wellnessliege · entspannen", 4.033),
    "w70_lounge_wrap": ("Wellnessliege · sanft ruhen", 11.367),
    "w70_sauna_bank_talk_a": ("Saunabank · Gespräch A", 6.8),
    "w70_sauna_bank_talk_b": ("Saunabank · Gespräch B", 6.8),
    "w70_cool_down": ("Abkühlung · Duschen", 15.6),
}
MOVEMENTS.update(SAUNA_ACTIVITY_IDS)


def clip_duration(clip: str) -> float:
    if clip in PRIVATE_MOVEMENTS:
        return float(PRIVATE_MOVEMENTS[clip][1])
    library = all_pack_clips()
    if clip in library:
        return float(library[clip]["duration"])
    scene_map = scene_clips()
    if clip in scene_map:
        return float(scene_map[clip])
    if clip in BASE_CLIP_NAMES:
        return float(MOVEMENTS[clip][1])
    raise ValueError(f"Unbekannte Animationsquelle: {clip!r}")

_NUMBER_WORDS = {
    "eins": 1, "zwei": 2, "drei": 3, "vier": 4, "fuenf": 5, "sechs": 6, "sieben": 7, "acht": 8,
    "neun": 9, "zehn": 10, "elf": 11, "zwoelf": 12, "dreizehn": 13, "vierzehn": 14, "fuenfzehn": 15,
    "sechzehn": 16, "siebzehn": 17, "achtzehn": 18, "neunzehn": 19, "zwanzig": 20,
}
for _tens_word, _tens_val in (("zwanzig", 20), ("dreissig", 30), ("vierzig", 40)):
    for _ones_word, _ones_val in (("ein", 1), ("zwei", 2), ("drei", 3), ("vier", 4), ("fuenf", 5), ("sechs", 6), ("sieben", 7), ("acht", 8), ("neun", 9)):
        _NUMBER_WORDS[f"{_ones_word}und{_tens_word}"] = _tens_val + _ones_val


def phrase_key(value) -> str:
    """Comparable key for voice phrases (umlaut folding, punctuation-free, numeric words -> digits)."""
    text = str(value or "").lower().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")
    text = re.sub(r"[\-_/]", " ", text)
    text = re.sub(r"[^a-z0-9 ]+", " ", text)
    words = []
    for word in text.split():
        if word in _NUMBER_WORDS:
            words.append(str(_NUMBER_WORDS[word]))
        else:
            words.append(word)
    return " ".join(words).strip()


def _scene_metadata(raw: dict) -> tuple[list[dict], dict[str, str]]:
    """Scene/effect catalog; new scenes can be registered in activities.json."""
    global ALLOWED_SCENES, ALLOWED_EFFECTS
    raw_scenes = raw.get("scenes")
    if isinstance(raw_scenes, list) and raw_scenes:
        scenes = []
        seen = set()
        for item in raw_scenes:
            if not isinstance(item, dict) or not item.get("id") or item["id"] in seen:
                raise ValueError(f"Ungültige oder doppelte Szene im Katalog: {item!r}")
            seen.add(item["id"])
            scenes.append({"id": str(item["id"]), "name": str(item.get("name") or item["id"]),
                           "sub": str(item.get("sub") or "")})
    else:
        scenes = [dict(item) for item in DEFAULT_SCENES]
    raw_effects = raw.get("effects")
    if isinstance(raw_effects, dict) and raw_effects:
        effects = {str(k): str(v) for k, v in raw_effects.items() if k and v}
        unknown = sorted(set(effects.values()) - {scene["id"] for scene in scenes})
        if unknown:
            raise ValueError(f"Effekt verweist auf unbekannte Szene: {unknown}")
    else:
        effects = dict(DEFAULT_EFFECTS)
    ALLOWED_SCENES = frozenset(scene["id"] for scene in scenes)
    ALLOWED_EFFECTS = frozenset(effects)
    return scenes, effects


def allowed_scene_set() -> frozenset:
    _catalog()
    return ALLOWED_SCENES


def scene_metadata() -> tuple[list[dict], dict[str, str]]:
    catalog = _catalog()
    return [dict(x) for x in catalog["scenes"]], dict(catalog["effects"])


def _catalog() -> dict:
    global _ACTIVITY_CATALOG
    if _ACTIVITY_CATALOG is not None:
        return _ACTIVITY_CATALOG
    raw = json.loads(ACTIVITY_CATALOG_PATH.read_text(encoding="utf-8"))
    categories = [dict(c) for c in raw.get("categories", []) if isinstance(c, dict) and c.get("id")]
    scenes, effects = _scene_metadata(raw)
    valid_cats = {c["id"] for c in categories}
    entries = []
    seen = set()
    for item in raw.get("activities", []):
        if not isinstance(item, dict):
            continue
        cid = item.get("id")
        if not isinstance(cid, str) or cid in seen or cid not in MOVEMENTS and cid not in PRIVATE_MOVEMENTS:
            raise ValueError(f"Ungültige oder doppelte Animations-ID im Katalog: {cid!r}")
        if item.get("category") not in valid_cats:
            raise ValueError(f"Unbekannte Kategorie für {cid}: {item.get('category')!r}")
        is_private = cid in PRIVATE_MOVEMENTS
        if bool(item.get("private")) != is_private:
            raise ValueError(f"Privat-Kennzeichnung passt nicht zu {cid}")
        clip = item.get("clip", cid)
        valid_clips = set(BASE_CLIP_NAMES) | set(PRIVATE_MOVEMENTS) | set(scene_clips()) | set(all_pack_clips())
        incompatible = bool(item.get("incompatible"))
        if not isinstance(clip, str) or (clip not in valid_clips and not incompatible):
            raise ValueError(f"Unbekannte Animationsquelle für {cid}: {clip!r}")
        if incompatible and not str(item.get("incompatible_reason") or "").strip():
            raise ValueError(f"Inkompatibler Clip ohne Ursache: {cid}")
        if bool(item.get("private")) != (clip in PRIVATE_MOVEMENTS) and not incompatible:
            raise ValueError(f"Privat-Kennzeichnung passt nicht zur Animationsquelle {cid} -> {clip}")
        command = str(item.get("command") or "").strip()
        alternatives = [str(x).strip() for x in (item.get("alternatives") or []) if str(x).strip()]
        if (not command or not alternatives) and not incompatible:
            raise ValueError(f"Sprachbefehl/Alternativen fehlen für {cid}")
        name = str(item.get("name") or "").strip()
        if not name:
            raise ValueError(f"Name fehlt für {cid}")
        if incompatible:
            duration = float(item.get("duration") or 0.0)
            if duration <= 0:
                raise ValueError(f"Ungültige Dauer für inkompatiblen Clip {cid}")
        else:
            duration = clip_duration(clip)
        scene = item.get("scene")
        effect = item.get("effect")
        if scene is not None and scene not in ALLOWED_SCENES:
            raise ValueError(f"Unbekannte Szene für {cid}: {scene!r}")
        if effect is not None and effect not in ALLOWED_EFFECTS:
            raise ValueError(f"Unbekannter Effekt für {cid}: {effect!r}")
        if is_private and (scene is not None or effect is not None):
            raise ValueError(f"Private Aktivität darf keine Szene/Kulisse erzwingen: {cid}")
        seen.add(cid)
        entry = {
            "id": cid, "clip": clip, "name": name, "category": item["category"], "duration": float(duration),
            "default_command": command, "default_alternatives": alternatives, "private": is_private,
        }
        if scene is not None:
            entry["scene"] = scene
        if effect is not None:
            entry["effect"] = effect
        for key in LIBRARY_METADATA:
            if key not in item:
                continue
            value = item[key]
            if key in ("participants", "paired", "shared_capable"):
                if not isinstance(value, (int, bool)):
                    raise ValueError(f"Ungültiger Metadatenwert {key} für {cid}")
            elif key in ("furniture", "outfits", "category_tags", "activity_tags"):
                if not isinstance(value, list):
                    raise ValueError(f"Ungültige Liste {key} für {cid}")
                value = [str(x) for x in value]
            elif key in ("motion", "prop_binding", "environment_binding"):
                if not isinstance(value, dict):
                    raise ValueError(f"Ungültige Metadaten {key} für {cid}")
                value = dict(value)
                for mk, mv in value.items():
                    if isinstance(mv, (dict, list)) or not isinstance(mv, (str, int, float, bool)) and mv is not None:
                        raise ValueError(f"Ungültiger Metadatenwert {key}.{mk} für {cid}")
            elif key == "section":
                if not isinstance(value, str) or not value:
                    raise ValueError(f"Ungültiger Bibliotheksbereich für {cid}")
            elif key in ("nude_required", "incompatible"):
                if not isinstance(value, bool):
                    raise ValueError(f"Ungültiger Metadatenwert {key} für {cid}")
            elif key == "required_outfit":
                if value is not None and value not in ("nude", "basis"):
                    raise ValueError(f"Ungültige Modellvoraussetzung {value!r} für {cid}")
            elif value is not None and not isinstance(value, (str, int, bool)):
                raise ValueError(f"Ungültiger Metadatenwert {key} für {cid}")
            entry[key] = value
        if entry.get("category") == "nude" and entry.get("required_outfit") != "nude":
            raise ValueError(f"NUDE-Kategorie ohne verbindliche NUDE-Modellvoraussetzung: {cid}")
        if entry.get("required_outfit") and not is_private and entry["category"] == "nude":
            raise ValueError(f"NUDE-Pflichtclip muss privat bleiben: {cid}")
        if entry.get("incompatible") and not str(entry.get("incompatible_reason") or "").strip():
            raise ValueError(f"Inkompatibler Clip ohne Ursache: {cid}")
        entries.append(entry)
    expected = set(MOVEMENTS) | set(PRIVATE_MOVEMENTS)
    # Sanierung v62: the active catalog is a reviewed subset; archived clips stay
    # available in activities_archive_v62.json and are not offered or selectable.
    if not seen:
        raise ValueError("Animationskatalog ist leer")
    if not seen <= expected:
        unknown = sorted(seen - expected)
        raise ValueError(f"Unbekannte Aktivitäts-IDs im Katalog: {unknown[:5]}")
    owners = {}
    for entry in entries:
        for phrase in [entry["default_command"], *entry["default_alternatives"]]:
            key = phrase_key(phrase)
            if not key:
                continue
            if key in owners and owners[key] != entry["id"]:
                raise ValueError(f"Doppelter Standard-Sprachbefehl {phrase!r} für {entry['id']} und {owners[key]}")
            owners[key] = entry["id"]
    raw_sections = raw.get("library_sections")
    sections = [dict(x) for x in raw_sections if isinstance(x, dict) and x.get("id")] if isinstance(raw_sections, list) else []
    _ACTIVITY_CATALOG = {"categories": categories, "scenes": scenes, "effects": effects,
                         "library_sections": sections,
                         "activities": entries, "by_id": {e["id"]: e for e in entries}}
    return _ACTIVITY_CATALOG


def activity_categories() -> list[dict]:
    return [dict(c) for c in _catalog()["categories"]]


def effective_activities(overrides: dict | None = None) -> list[dict]:
    """Return catalog entries with stored user overrides applied; never trusts malformed values."""
    overrides = overrides if isinstance(overrides, dict) else {}
    out = []
    for entry in _catalog()["activities"]:
        ov = overrides.get(entry["id"])
        command = entry["default_command"]
        alternatives = list(entry["default_alternatives"])
        customized = False
        if isinstance(ov, dict):
            raw_cmd = ov.get("command")
            if isinstance(raw_cmd, str) and raw_cmd.strip():
                command = raw_cmd.strip()[:80]
                customized = True
            if isinstance(ov.get("alternatives"), list):
                alts = []
                seen = set()
                for x in ov["alternatives"]:
                    if isinstance(x, str) and x.strip():
                        s = x.strip()[:80]
                        k = phrase_key(s)
                        if k and k not in seen and k != phrase_key(command):
                            seen.add(k)
                            alts.append(s)
                alternatives = alts
                customized = True
        out.append({
            **entry, "command": command, "alternatives": alternatives, "customized": customized,
        })
    return out


def apply_activity_override(overrides: dict | None, payload: dict) -> dict:
    """Validate and apply one command edit; enforces globally unique activation phrases."""
    if not isinstance(payload, dict):
        raise ValueError("Ungültige Anfrage")
    catalog = _catalog()
    cid = payload.get("id")
    if not isinstance(cid, str) or cid not in catalog["by_id"]:
        raise KeyError("Unbekannte Animation")
    clean = dict(overrides) if isinstance(overrides, dict) else {}
    if payload.get("reset"):
        clean.pop(cid, None)
        return clean
    raw_cmd = payload.get("command")
    if not isinstance(raw_cmd, str) or not raw_cmd.strip():
        raise ValueError("Sprachbefehl darf nicht leer sein.")
    command = re.sub(r"\s+", " ", raw_cmd.strip())[:80]
    raw_alts = payload.get("alternatives")
    if isinstance(raw_alts, str):
        raw_alts = re.split(r"[,;\n]", raw_alts)
    if raw_alts is None:
        raw_alts = []
    if not isinstance(raw_alts, list):
        raise ValueError("Alternativen müssen als Liste angegeben werden.")
    alternatives, seen = [], set()
    seen.add(phrase_key(command))
    for item in raw_alts:
        if not isinstance(item, str):
            continue
        s = re.sub(r"\s+", " ", item.strip())
        if not s:
            continue
        if len(s) > 80:
            raise ValueError("Alternative ist zu lang (max. 80 Zeichen).")
        key = phrase_key(s)
        if not key or key in seen:
            continue
        seen.add(key)
        alternatives.append(s)
        if len(alternatives) > 12:
            raise ValueError("Höchstens 12 Alternativen pro Animation.")
    if not phrase_key(command):
        raise ValueError("Sprachbefehl enthält keine verwertbaren Wörter.")
    clean[cid] = {"command": command, "alternatives": alternatives}
    owners = {}
    for entry in effective_activities(clean):
        for phrase in [entry["command"], *entry["alternatives"]]:
            key = phrase_key(phrase)
            if not key:
                continue
            other = owners.get(key)
            if other and other != entry["id"]:
                other_entry = catalog["by_id"][other]
                raise ValueError(f"„{phrase}“ ist bereits für „{other_entry['name']}“ belegt.")
            owners[key] = entry["id"]
    return clean


def executable() -> str | None:
    if not any(os.getenv(key) == "1" for key in ("VISIBLE_AVATARS_3D", "VISIBLE_JANNIK")) or not SCRIPT.is_file():
        return None
    override = os.getenv("VISIBLE_BLENDER")
    mac = "/Applications/Blender.app/Contents/MacOS/Blender"
    binary = shutil.which(override or "blender") or (mac if not override and Path(mac).is_file() else None)
    # Blender resolves its bundled Python and fonts relative to argv[0].
    return os.path.realpath(binary) if binary else None


def gallery_config(overrides: dict | None = None):
    avatars = [{"id": key, "name": label} for key, (label, path) in AVATARS.items()
               if path.is_file()] if executable() else []
    # Outfit-Katalog aus den tatsächlich vorhandenen GLB-Derivaten (alltag/sport/nude) aufbauen.
    extra_dir = config.ASSETS_DIR / "avatar3d"
    outfits_by_avatar = {}
    for av in AVATARS:
        found = []
        for oid, oname in (("alltag", "Alltag"), ("sport", "Sport"), ("nude", "Nude"), ("basis", "Original")):
            if (extra_dir / f"{av}_{oid}.glb").is_file():
                found.append({"id": oid, "name": oname, "private_only": oid in ("nude", "basis")})
        if found:
            outfits_by_avatar[av] = found
    activities = effective_activities(overrides)
    def public_entry(a):
        row = {k: a[k] for k in ("id", "clip", "name", "duration", "category", "command", "alternatives",
                                 "default_command", "default_alternatives", "customized", "private")}
        for key in (*SCENE_METADATA, *LIBRARY_METADATA):
            if key in a:
                value = a[key]
                row[key] = list(value) if isinstance(value, list) else (dict(value) if isinstance(value, dict) else value)
        return row
    scenes, effects = scene_metadata()
    return {
        "avatars": avatars,
        "outfits": [{"id": key, "name": label} for key, label in OUTFITS.items()],
        "outfits_by_avatar": outfits_by_avatar,
        "bathroom_outfit": "basis",
        "sauna_outfit": "basis",
        "sauna_required_outfit": "basis",
        "scenes": scenes,
        "effects": effects,
        "activity_categories": activity_categories(),
        "library_sections": [dict(x) for x in _catalog().get("library_sections", [])],
        "movements": [public_entry(a) for a in activities if not a["private"]],
        "private_movements": [public_entry(a) for a in activities if a["private"]],
    }


def _number(value, low, high):
    if type(value) not in (int, float) or not low <= value <= high or not math.isfinite(value):
        raise ValueError("Invalid animation parameter")
    return float(value)


def _clip(payload, gallery=False):
    valid = (CLIPS | BASE_CLIP_NAMES | set(scene_clips()) | set(all_pack_clips())) if gallery else CLIPS
    if not isinstance(payload, dict) or not isinstance(payload.get("clip"), str) or payload["clip"] not in valid:
        raise ValueError("Unknown animation")
    return {"clip": payload["clip"], "time": _number(payload.get("time"), 0, 3600)}


def frame_request(payload, gallery=False):
    frame = _clip(payload, gallery)
    frame["clock"] = _number(payload.get("clock"), 0, 3600)
    mouth = payload.get("mouth")
    if not isinstance(mouth, list) or len(mouth) != 3:
        raise ValueError("Invalid mouth pose")
    frame["mouth"] = [_number(mouth[0], 0, 14), *(_number(x, 0, 1) for x in mouth[1:])]
    if payload.get("previous") is not None and frame["time"] <= .55:
        frame["previous"] = _clip(payload["previous"], gallery)
    if gallery:
        for field, options in (("avatar", AVATARS), ("outfit", OUTFITS), ("view", ("full", "portrait"))):
            value = payload.get(field)
            if not isinstance(value, str) or value not in options:
                raise ValueError(f"Unknown {field}")
            frame[field] = value
    return frame


def _clean_jpeg(data):
    """Keep the original JPEG scan without Blender's local-path metadata."""
    cursor, parts = 2, [data[:2]]
    while cursor + 4 <= len(data):
        if data[cursor] != 255:
            break
        marker = data[cursor + 1]
        if marker == 0xDA:
            return b"".join([*parts, data[cursor:]])
        size = int.from_bytes(data[cursor + 2:cursor + 4], "big")
        end = cursor + 2 + size
        if size < 2 or end > len(data):
            break
        if marker != 0xFE and not 0xE0 <= marker <= 0xEF:
            parts.append(data[cursor:end])
        cursor = end
    raise ValueError("Malformed portrait JPEG")


class Busy(Exception):
    pass


class Renderer:
    def __init__(self):
        self.proc = None
        self.lock = asyncio.Lock()
        self.idle = None
        self.loaded = None

    async def close(self):
        async with self.lock:
            await self._stop(graceful=True)

    async def _stop(self, graceful=False):
        if self.idle:
            self.idle.cancel()
            self.idle = None
        proc, self.proc = self.proc, None
        self.loaded = None
        if proc and proc.returncode is None:
            if graceful:
                proc.stdin.close()
                try:
                    await asyncio.wait_for(proc.wait(), 1)
                    return
                except asyncio.TimeoutError:
                    pass
            try:
                proc.kill()
            except ProcessLookupError:
                pass
            await proc.wait()

    async def _expire(self, proc):
        async with self.lock:
            if self.proc is proc and self.idle is not None:
                await self._stop(graceful=True)

    async def frame(self, state, binary):
        if self.lock.locked():
            raise Busy
        async with self.lock:
            cold = self.proc is None or self.proc.returncode is not None
            selected = state.get("avatar")
            opening = cold or selected != self.loaded
            if self.idle:
                self.idle.cancel()
                self.idle = None
            try:
                if cold:
                    self.proc = await asyncio.create_subprocess_exec(
                        binary, "-b", "--factory-startup", "--disable-autoexec", "--python-exit-code", "1",
                        "--python", str(SCRIPT), stdin=asyncio.subprocess.PIPE,
                        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
                        env={**os.environ, "TMPDIR": str(config.TMP_DIR)}, limit=256_000,
                    )
                proc = self.proc
                proc.stdin.write(json.dumps(state, allow_nan=False).encode() + b"\n")
                await asyncio.wait_for(proc.stdin.drain(), 2)
                result = await asyncio.wait_for(self._read(proc), 70 if opening else 30)
                self.loaded = selected
            except BaseException:
                await self._stop()
                raise
            self.idle = asyncio.get_running_loop().call_later(
                30, lambda: asyncio.create_task(self._expire(proc)))
            return result

    @staticmethod
    async def _read(proc):
        while line := await proc.stdout.readline():
            if line.startswith(b"JANNIK_FRAME "):
                result = base64.b64decode(line.split()[1], validate=True)
                if result.startswith(b"\xff\xd8") and result.endswith(b"\xff\xd9"):
                    # Blender's JPEG includes the source .blend path in a comment.
                    with Image.open(BytesIO(result)) as frame:
                        if not (96 <= frame.size[0] <= 1024 and 96 <= frame.size[1] <= 1024):
                            raise ValueError("Unexpected portrait size")
                    return _clean_jpeg(result)
                break
        raise RuntimeError("Blender did not return a portrait")


renderer = Renderer()

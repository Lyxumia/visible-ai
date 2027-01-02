"""Living Mode: autonomous day plans, personality-weighted activity choice, playlists,
multi-avatar shared moments and optional read-only Home Assistant context.

The existing avatar catalog (``web/static/avatar3d/activities.json`` via ``app.jannik``)
is the single animation source. Living Mode never invents clips and never selects
private activities or private outfits; private mode disables autonomous chatter.
"""
from __future__ import annotations

import json
import logging
import math
import random
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from . import apartment, config, emotions, homeassistant, jannik, memory as memory_mod, personas

LIVING_MODES = ("manual", "living", "paused")

log = logging.getLogger("visible.living")

# Phases required by the daily routine. Pools contain public catalog IDs only.
PHASE_LABELS = {
    "wakeup": "Aufwachen",
    "hygiene": "Körperpflege & Duschen",
    "breakfast": "Frühstück & Kaffee",
    "sport": "Sport & Bewegung",
    "work": "Computerarbeit & Fokus",
    "lunch": "Mittagessen & Küche",
    "household": "Haushalt & Küchenvorbereitung",
    "leisure": "Freizeit & Unternehmung",
    "relaxation": "Entspannung",
    "dinner": "Abendessen & Kochen",
    "wind_down": "Zur Ruhe kommen",
    "sleep": "Schlafen",
    "wellness": "Sauna & Wellness",
    "music": "Musikmodus",
    "quiet": "Ruhige Zeit",
}

PHASE_POOLS: dict[str, list[str]] = {
    "wakeup": ["ls_waking_up_01", "ls_waking_up_03", "ls_waking_up_06", "reclined",
               "a2lie_aufwachen_02", "a2lie_unruhiger_schlaf_01"],
    # v69: morning & evening personal care + bathing with prop/bath anchors.
    "hygiene": ["bad_shower", "bad_hair", "bad_bath", "bad_bathtub_relax",
                "bad_bathtub_phone", "bad_care", "bad_shave", "bad_shave_talk",
                "bad_stubble_check_01", "bad_stubble_check_02", "ls_date_mirror",
                "bad_shaving", "bad_leg_waxing", "bad_choosing_clothes", "k70_clean_bathtub"],
    "breakfast": ["k70_tea_sip_talk", "k70_tea_sip_silent", "k70_bowl_eat_01", "k70_bowl_eat_02",
                  "k70_bowl_drink", "k70_apple_01", "k70_apple_02", "k70_apple_03", "k70_apple_04",
                  "k70_island_sit", "k70_island_stand_02", "k70_island_rested",
                  "k70_cook_idle", "k70_cook_talk", "k70_mix_idle", "k70_cut_idle",
                  "k70_tea_pour_talk", "k70_tea_pour_silent",
                  "ls_conversation_sit_01", "ls_conversation_sit_05", "ls_talk2_03",
                  "ls_talk2_02", "a2sit_sitzgespraech_01", "utopya_walktalk_01",
                  "a2_stehgespraech_01", "a2_alltagsgespraech_04",
                  "a2sit_sitzgespraech_01", "a2sit_sofagespraech_01",
                  "a2_handynutzung_01", "ls_phone_talk1_04"],
    # v70: daytime home office (study) and work breaks at the desk.
    "work": ["k70_laptop_desk", "k70_pc_help_b", "k70_pc_help_a"],
    # v70: midday lunch in the kitchen/dining area.
    "lunch": ["k70_cook_idle", "k70_cook_talk", "k70_cook_idle_left", "k70_cook_talk_left",
              "k70_cook_idle_right", "k70_cook_talk_right", "k70_cut_idle", "k70_cut_talk",
              "k70_mix_idle", "k70_mix_talk", "k70_island_sit", "k70_island_stand_01",
              "k70_island_stand_02", "k70_island_rested", "k70_tea_sip_talk", "k70_tea_sip_silent",
              "k70_tea_pour_talk", "k70_tea_pour_silent", "k70_bowl_eat_01", "k70_bowl_eat_02",
              "k70_bowl_drink", "k70_apple_01", "k70_apple_02", "k70_apple_03", "k70_apple_04",
              "k70_dishes_01", "k70_dishes_02", "k70_counter_clean_01", "k70_counter_clean_02",
              "k70_wash_talk_girl", "k70_wash_talk_guy", "k70_cereal_choke"],
    # v70: daytime household & kitchen preparation (also includes cleaning).
    "household": ["k70_dishes_01", "k70_dishes_02", "k70_counter_clean_01", "k70_counter_clean_02",
                  "k70_wash_talk_girl", "k70_wash_talk_guy", "k70_cook_idle", "k70_cook_talk",
                  "k70_cook_idle_left", "k70_cook_talk_left", "k70_cook_idle_right", "k70_cook_talk_right",
                  "k70_cut_idle", "k70_cut_talk", "k70_mix_idle", "k70_mix_talk",
                  "k70_island_sit", "k70_island_stand_01", "k70_island_stand_02", "k70_island_rested",
                  "k70_tea_sip_talk", "k70_tea_sip_silent"],
    "sport": ["yoga_flow", "calisthenics_flow", "stretch_flow", "balance_flow",
              "fitness_dumbbell", "fitness_curl_sitting", "fitness_curl_talking",
              "fitness_deadlift", "fitness_squats", "a2_laufstil_01", "a2_laufstil_02",
              "a2_sportstunde_01", "a2_actionsprung_01"],
    # v69: phone calls, scrolling/reading, walking with phone, conversations, dance.
    "leisure": ["utopya_walktalk_01", "utopya_walktalk_02",
                "ls_conversation_sit_07", "ls_talk2_06", "dance_groove", "dance_step_touch",
                "ls_phone_talk1_01", "ls_phone_talk1_02", "ls_phone_talk1_04", "ls_phone_talk1_06",
                "ls_phone_talk1_07", "ls_phone_talk1_09", "a2_telefonat_01", "a2_telefonat_02",
                "a2_handynutzung_01", "a2_handynutzung_02", "a2_handynutzung_03",
                "a2_handy_gespraech_01", "a2_handy_gespraech_02", "a2_handygespraech_01",
                "a2_handygespraech_02", "a2_handy_umsehen_01", "a2_handy_umsehen_02",
                "a2_gehen_mit_handy_01", "a2_gehen_mit_handy_02", "a2_anruf_annehmen_01",
                "ls_phone2_01", "ls_phone2_02", "ls_phone2_04", "ls_phone2_05", "ls_phone2_07",
                "ls_phone2_08", "ls_phone2_10",
                "seated", "stretch", "a2_tanzimprovisation_01", "a2_rapbewegung_01",
                "a2_stehgespraech_02", "a2_gefuehlsgespraech_01", "a2_ausdrucksgeste_01",
                "a2_begruessung_01", "a2_spaziergang_01"],
    # Sofa relaxation on the 13:00/17:00 blocks; evening block in the bathroom
    # selects the bath/relax phone clips only (preferred_scene filter).
    "relaxation": ["seated", "arms_behind_head", "breath", "reclined",
                   "a2sit_sitzdialog_01", "a2sit_sofaplausch_01", "a2sit_sofaruhe_01",
                   "a2sit_sofaruhe_02", "a2sit_trost_01", "a2_emotion_06",
                   "bad_bath", "bad_bathtub_relax", "bad_bathtub_phone", "bad_care", "ls_date_mirror"],
    "dinner": ["k70_cook_idle", "k70_cook_talk", "k70_cook_idle_left", "k70_cook_talk_left",
               "k70_cook_idle_right", "k70_cook_talk_right", "k70_cut_idle", "k70_cut_talk",
               "k70_mix_idle", "k70_mix_talk", "k70_island_sit", "k70_island_stand_01",
               "k70_island_stand_02", "k70_island_rested", "k70_tea_sip_talk", "k70_tea_sip_silent",
               "k70_tea_pour_talk", "k70_tea_pour_silent", "k70_bowl_eat_01", "k70_bowl_eat_02",
               "k70_bowl_drink", "k70_apple_01", "k70_apple_02", "k70_apple_03", "k70_apple_04",
               "k70_dishes_01", "k70_dishes_02", "k70_counter_clean_01", "k70_counter_clean_02",
               "k70_wash_talk_girl", "k70_wash_talk_guy",
               "ls_conversation_sit_02", "ls_conversation_sit_07", "ls_talk2_03",
               "ls_phone_talk1_02", "ls_confessing_14", "seated", "utopya_walktalk_07",
               "a2_stehgespraech_01", "a2sit_sofagespraech_02",
               "a2sit_sitzgespraech_02", "a2_gefuehlsgespraech_01",
               "a2_handynutzung_01", "a2_handygespraech_01"],
    "wind_down": ["a2lie_handy_im_bett_01", "a2lie_handy_im_bett_02",
                  "ls_phone_talk1_12", "reclined", "breath", "relaxed",
                  "a2lie_bettgespraech_01", "a2lie_bettgefuehl_01", "a2_emotion_06",
                  "a2sit_sofagespraech_02"],
    "sleep": ["reclined", "ls_waking_up_01", "a2lie_aufwachen_02",
              "a2lie_unruhiger_schlaf_01"],
    "quiet": ["a2lie_handy_im_bett_01", "a2lie_handy_im_bett_02",
              "reclined", "seated", "relaxed", "breath", "a2sit_sofaruhe_01",
              "a2sit_sofaruhe_02", "a2_emotion_06", "a2sit_sitzgespraech_01",
              "ls_phone2_07"],
}

# v70 sauna/wellness sequence pools: visit (bench / water / Aufguss) ->
# cooling under the existing shower -> rest on the two wellness loungers.
# Only public clips from the audited catalogue are listed; pair roles are
# selected separately from the genuine pair catalogue.
WELLNESS_SAUNA_POOL = [
    "w70_sauna_sit_calm", "w70_sauna_sit_relax", "w70_sauna_water_silent",
    "w70_sauna_water_talk", "w70_sauna_aufguss_silent", "w70_sauna_aufguss_talk",
]
WELLNESS_REST_POOL = [
    "w70_lounge_rest", "w70_lounge_calm", "w70_lounge_wrap", "w70_rest_stretch",
]
WELLNESS_COOL_POOL = ["w70_cool_down"]
WELLNESS_POOL = WELLNESS_SAUNA_POOL + WELLNESS_COOL_POOL + WELLNESS_REST_POOL
PHASE_POOLS["wellness"] = list(WELLNESS_POOL)
# v74: non-explicit everyday WC routine reusing an existing seated clip/anchor.
# Not added to activities.json (catalog counts stay stable); resolved by the web
# client through a built-in fallback when Living sends id "wc_use".
WC_ACTIVITY = {
    "id": "wc_use", "clip": "seated", "name": "Toilette benutzen", "category": "bad",
    "duration": 8.0, "scene": "bathroom", "effect": "care", "required_outfit": "basis",
    "private": False,
}

# Shared activity pools are derived from the curated pair catalogue below
# (only genuine complementary pair clips; no synthetic solo combinations).
# Kept as a module-level mapping for callers/tests and filled after pair_catalog().
SHARED_POOLS: dict[str, list[str]] = {}

DEFAULT_MUSIC_PLAYLIST = [
    "dance_groove", "dance_step_touch", "koya_dance_02", "koya_dance_03",
    "ks_dance_02", "ks_dance_04", "a2_tanzimprovisation_01", "a2_rapbewegung_01",
]

DEFAULT_LIVING_PROFILES: dict[str, dict[str, Any]] = {
    "mateo": {
        "chronotype": "balanced", "energy": 0.70, "sociability": 0.80,
        "traits": ["warm", "social", "music", "cooking"],
        "category_bias": {"gespraech": 1.45, "emotionen": 1.2, "tanz": 1.25, "telefon": 1.1, "beziehung": 1.1, "sitzen": 1.15, "kueche": 1.35, "buero": 1.1},
        "phase_bias": {"breakfast": 1.3, "lunch": 1.25, "dinner": 1.3, "household": 1.2, "work": 1.1, "relaxation": 1.1},
        "habits": ["coffee_talk", "evening_music"], "favorite_activity": "relaxed",
        "music_bpm": 102, "music_energy": 0.7,
    },
    "jannik": {
        "chronotype": "early", "energy": 0.48, "sociability": 0.50,
        "traits": ["calm", "creative", "music", "gentle"],
        "category_bias": {"sitzen": 1.4, "gespraech": 1.25, "ballett": 1.2, "emotionen": 1.15, "tanz": 0.85, "fitness": 0.9, "telefon": 0.85, "kueche": 1.05, "buero": 1.35},
        "phase_bias": {"wind_down": 1.35, "relaxation": 1.25, "breakfast": 1.15, "work": 1.25, "lunch": 1.1},
        "habits": ["quiet_music", "morning_stretch"], "favorite_activity": "listen",
        "music_bpm": 88, "music_energy": 0.4,
    },
    "mark_phillips": {
        "chronotype": "early", "energy": 0.86, "sociability": 0.62,
        "traits": ["sporty", "direct", "nature", "cooking"],
        "category_bias": {"fitness": 1.9, "unterwegs": 1.3, "gesten": 1.1, "sitzen": 0.9, "tanz": 0.75, "telefon": 0.85, "kueche": 1.25, "buero": 0.95},
        "phase_bias": {"sport": 1.5, "leisure": 1.15, "breakfast": 1.2, "work": 0.95},
        "habits": ["morning_sport", "nature_walk"], "favorite_activity": "stretch",
        "music_bpm": 112, "music_energy": 0.75,
    },
    "colten_derozen": {
        "chronotype": "late", "energy": 0.90, "sociability": 0.95,
        "traits": ["playful", "music", "dance", "spontaneous"],
        "category_bias": {"tanz": 2.1, "gespraech": 1.3, "telefon": 1.25, "emotionen": 1.15, "sitzen": 0.9, "kueche": 0.95, "buero": 0.8},
        "phase_bias": {"leisure": 1.4, "wind_down": 1.2, "work": 0.8},
        "habits": ["dance_breaks", "late_music"], "favorite_activity": "dance_groove",
        "music_bpm": 118, "music_energy": 0.95,
    },
    "anton_drieger": {
        "chronotype": "balanced", "energy": 0.66, "sociability": 0.90,
        "traits": ["warm", "family", "talk", "cooking"],
        "category_bias": {"gespraech": 1.55, "beziehung": 1.45, "tanz": 1.15, "fitness": 1.0, "telefon": 1.1, "kueche": 1.45, "buero": 1.0},
        "phase_bias": {"breakfast": 1.35, "lunch": 1.3, "dinner": 1.4, "household": 1.25, "work": 1.0, "relaxation": 1.15},
        "habits": ["long_breakfast", "family_call"], "favorite_activity": "relaxed",
        "music_bpm": 98, "music_energy": 0.62,
    },
    "ian_francis": {
        "chronotype": "early", "energy": 0.84, "sociability": 0.68,
        "traits": ["active", "sporty", "direct", "travel"],
        "category_bias": {"fitness": 1.75, "unterwegs": 1.45, "gespraech": 1.1, "ballett": 0.9, "sitzen": 0.9, "kueche": 1.05, "buero": 0.9},
        "phase_bias": {"sport": 1.45, "leisure": 1.2, "work": 0.9},
        "habits": ["morning_workout", "evening_walk"], "favorite_activity": "calisthenics_flow",
        "music_bpm": 116, "music_energy": 0.82,
    },
    "johnny_schwarz": {
        "chronotype": "late", "energy": 0.72, "sociability": 0.88,
        "traits": ["funny", "music", "cafe", "playful"],
        "category_bias": {"tanz": 1.55, "telefon": 1.35, "gespraech": 1.35, "emotionen": 1.25, "sitzen": 1.0, "kueche": 1.1, "buero": 0.95},
        "phase_bias": {"leisure": 1.3, "breakfast": 1.2, "work": 0.95},
        "habits": ["coffee_talk", "music_break"], "favorite_activity": "talk",
        "music_bpm": 108, "music_energy": 0.72,
    },
    "matthias_schweighoefer": {
        "chronotype": "balanced", "energy": 0.62, "sociability": 0.82,
        "traits": ["charismatic", "cinema", "coffee", "talk"],
        "category_bias": {"gespraech": 1.45, "sitzen": 1.35, "telefon": 1.15, "tanz": 1.0, "fitness": 0.95, "kueche": 1.2, "buero": 1.15},
        "phase_bias": {"dinner": 1.35, "lunch": 1.2, "breakfast": 1.2, "work": 1.1, "relaxation": 1.25},
        "habits": ["coffee_talk", "evening_talk"], "favorite_activity": "relaxed",
        "music_bpm": 96, "music_energy": 0.55,
    },
    "sun_jian_qi": {
        "chronotype": "early", "energy": 0.76, "sociability": 0.64,
        "traits": ["calm", "disciplined", "warm", "fitness", "tea"],
        "category_bias": {"fitness": 1.6, "gespraech": 1.35, "sitzen": 1.25, "tanz": 0.85, "telefon": 0.95, "kueche": 1.15, "buero": 1.15},
        "phase_bias": {"sport": 1.45, "relaxation": 1.25, "work": 1.15, "breakfast": 1.15},
        "habits": ["morning_stretch", "coffee_talk"], "favorite_activity": "yoga_flow",
        "music_bpm": 90, "music_energy": 0.44,
    },
    "lorenz_walter": {
        "chronotype": "balanced", "energy": 0.64, "sociability": 0.78,
        "traits": ["grounded", "warm", "cooking", "nature", "talk"],
        "category_bias": {"gespraech": 1.42, "sitzen": 1.25, "kueche": 1.4, "tanz": 0.95, "fitness": 1.0, "telefon": 1.05, "buero": 1.0},
        "phase_bias": {"breakfast": 1.3, "dinner": 1.35, "relaxation": 1.2, "leisure": 1.15, "work": 1.0},
        "habits": ["coffee_talk", "evening_talk"], "favorite_activity": "relaxed",
        "music_bpm": 94, "music_energy": 0.55,
    },
    "mateo_mateo": {
        "chronotype": "late", "energy": 0.84, "sociability": 0.92,
        "traits": ["warm", "lively", "music", "cooking", "dance"],
        "category_bias": {"tanz": 1.45, "gespraech": 1.5, "kueche": 1.4, "unterwegs": 1.2, "sitzen": 1.1, "telefon": 1.1, "fitness": 0.95},
        "phase_bias": {"leisure": 1.3, "dinner": 1.3, "breakfast": 1.2, "relaxation": 1.2, "work": 0.95},
        "habits": ["sunset_walk", "evening_music"], "favorite_activity": "dance_groove",
        "music_bpm": 104, "music_energy": 0.72,
    },
}
DEFAULT_LIVING_PROFILES["jannik_schumann"] = dict(DEFAULT_LIVING_PROFILES["jannik"])

HABIT_PHASES = {
    "coffee_talk": {"breakfast": 1.3, "lunch": 1.1, "dinner": 1.15},
    "evening_music": {"leisure": 1.15, "wind_down": 1.1},
    "quiet_music": {"relaxation": 1.2, "wind_down": 1.15},
    "morning_stretch": {"wakeup": 1.2, "sport": 1.15},
    "morning_sport": {"sport": 1.35},
    "nature_walk": {"leisure": 1.25},
    "dance_breaks": {"leisure": 1.25, "wind_down": 1.2},
    "late_music": {"wind_down": 1.2, "leisure": 1.15},
    "long_breakfast": {"breakfast": 1.3},
    "family_call": {"dinner": 1.2, "relaxation": 1.1},
    "morning_workout": {"sport": 1.3},
    "evening_walk": {"leisure": 1.15, "relaxation": 1.1},
    "music_break": {"leisure": 1.2},
    "sunset_walk": {"leisure": 1.2},
    "evening_talk": {"dinner": 1.2, "leisure": 1.1},
}

CATEGORY_KEYWORDS = {
    "tanz": ("tanz", "musik", "music", "dance", "party"),
    "fitness": ("sport", "fitness", "training", "yoga", "workout", "gym", "bewegung"),
    "gespraech": ("gespräch", "gespraech", "reden", "talk", "cafe", "café", "kaffee", "freunde"),
    "unterwegs": ("natur", "spazier", "reise", "reisen", "walk", "meer", "ausflug"),
    "sitzen": ("ruhe", "entspann", "lesen", "zeichnen", "kino", "abend"),
    "bad": ("pflege", "dusche", "bad", "wellness"),
    "telefon": ("telefon", "handy", "call"),
    "ballett": ("ballett", "tanz", "elegant"),
    "fantasie": ("fantasie", "mystik", "ouija", "geister", "grusel"),
    "kueche": ("küche", "kueche", "essen", "kochen", "frühstück", "kaffee", "tee", "geschirr"),
    "buero": ("büro", "buero", "arbeit", "computer", "laptop", "schreibtisch", "monitor"),
}

MOOD_BY_PHASE = {
    "wakeup": "calm", "hygiene": "calm", "breakfast": "happy", "sport": "energetic",
    "work": "calm", "lunch": "happy", "household": "happy",
    "leisure": "happy", "relaxation": "calm", "dinner": "warm", "wind_down": "calm",
    "sleep": "calm", "music": "playful", "quiet": "calm",
}


_HISTORY_VERSION = 1
_HISTORY_LIMIT = 120


def _history_path() -> Path:
    return config.DATA_DIR / "living_history.json"


def load_living_history() -> dict:
    """Persistent per-avatar activity/scene history (survives restarts and days)."""
    try:
        raw = json.loads(_history_path().read_text(encoding="utf-8"))
        if isinstance(raw, dict) and isinstance(raw.get("avatars"), dict):
            return raw
    except Exception:
        pass
    return {"version": _HISTORY_VERSION, "avatars": {}}


def save_living_history(doc: dict) -> None:
    try:
        path = _history_path(); path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        tmp.replace(path)
    except Exception:
        pass


def activity_family(activity_id: str, clip: str = "", scene: str = "", category: str = "") -> str:
    """Coarse behavioural family used for dynamic repetition cooldowns and sequences."""
    key = f"{activity_id or ''} {clip or ''}".lower()
    scene = str(scene or "").lower()
    if any(t in key for t in ("w70_sauna", "sauna", "aufguss")):
        return "sauna"
    if any(t in key for t in ("lounge", "wellness_rest", "rest_stretch")):
        return "wellness_ruhe"
    if any(t in key for t in ("cool_down", "shower", "dusche")):
        return "duschen"
    if any(t in key for t in ("bad_hair", "brushing_hair", "haarpflege")):
        return "haarpflege"
    if any(t in key for t in ("bad_bath", "bathtub", "baden")):
        return "baden"
    if any(t in key for t in ("shav", "stubble", "rasur")):
        return "rasur"
    if "clean_toilet" in key or "clean_bathtub" in key:
        return "badreinigung"
    if any(t in key for t in ("wc_use", "toilet", "wc_")):
        return "wc"
    if any(t in key for t in ("bad_care", "ls_date_mirror", "choosing_clothes", "leg_waxing")):
        return "koerperpflege"
    if any(t in key for t in ("k70_cook", "k70_cut", "k70_mix", "k70_tea_pour", "k70_prep", "k70_sweep", "kochen", "kueche_arbeiten")):
        return "kochen"
    if any(t in key for t in ("k70_tea_sip", "k70_bowl_eat", "k70_bowl_drink", "k70_apple", "k70_cereal", "k70_island_sit")):
        return "essen"
    if any(t in key for t in ("k70_dishes", "k70_wash_talk", "k70_counter_clean", "k70_tray", "geschirr", "abwasch")):
        return "kuechenreinigung"
    if any(t in key for t in ("k70_laptop", "k70_pc_help", "k70_pc_")):
        return "computerarbeit"
    if any(t in key for t in ("phone", "telefon", "handy")):
        return "telefon"
    if any(t in key for t in ("talk", "gespraech", "conversation", "confessing", "ausdrucksgespraech", "sitzdialog")):
        return "gespraech"
    if any(t in key for t in ("dance", "tanz", "rapbewegung")):
        return "tanz"
    if any(t in key for t in ("yoga", "calisthenics", "stretch", "balance", "fitness", "laufstil", "sportstunde", "deadlift", "squats", "curl", "actionsprung")):
        return "fitness"
    if any(t in key for t in ("waking", "aufwachen", "sleep", "unruhiger", "bett", "reclined")):
        return "ruhe"
    if any(t in key for t in ("seated", "relaxed", "breath", "sofaruhe", "sofaplausch", "emotion", "trost")):
        return "entspannung"
    cat = str(category or "").lower()
    if cat in ("fitness", "sport"):
        return "fitness"
    if cat in ("tanz",):
        return "tanz"
    if cat in ("gespraech",):
        return "gespraech"
    if cat in ("kueche",):
        return "kochen"
    if cat in ("bad",):
        return "koerperpflege"
    if cat in ("telefon",):
        return "telefon"
    if cat in ("sitzen",):
        return "entspannung"
    return scene or "allgemein"


def _history_entries_for(doc: dict, avatar: str) -> list[dict]:
    aid = _norm_avatar(avatar)
    raw = ((doc.get("avatars") or {}).get(aid) or {}).get("entries")
    out = []
    if isinstance(raw, list):
        for e in raw[-_HISTORY_LIMIT:]:
            if isinstance(e, dict) and e.get("id"):
                out.append(e)
    return out


def _save_history_entries(doc: dict, avatar: str, entries: list[dict]) -> None:
    aid = _norm_avatar(avatar)
    doc.setdefault("version", _HISTORY_VERSION)
    doc.setdefault("avatars", {})[aid] = {
        "entries": entries[-_HISTORY_LIMIT:],
        "updated_at": time.time(),
    }


def _append_history_entry(doc: dict, avatar: str, activity: dict, *, scene: str = "", room: str = "",
                          hold_s: float = 0.0, shared: bool = False, pair_id: str = "",
                          now: float | None = None, keep_clip: str = "") -> list[dict]:
    entries = _history_entries_for(doc, avatar)
    aid = str(activity.get("id") or "")
    clip = str(keep_clip or activity.get("clip") or aid)
    fam = activity_family(aid, clip, scene or str(activity.get("scene") or ""), str(activity.get("category") or ""))
    entries.append({
        "id": aid, "clip": clip, "scene": scene or str(activity.get("scene") or ""),
        "room": room or apartment.room_for_scene(scene or str(activity.get("scene") or "living")),
        "family": fam, "hold_s": round(float(hold_s or 0.0), 2),
        "shared": bool(shared), "pair_id": str(pair_id or ""),
        "name": str(activity.get("name") or aid), "ts": float(now if now is not None else time.time()),
    })
    entries = entries[-_HISTORY_LIMIT:]
    _save_history_entries(doc, avatar, entries)
    return entries


def _norm_avatar(avatar: str | None) -> str:
    aid = str(avatar or "").strip().lower()
    if aid in ("", "mateo"):
        return "mateo"
    if aid in ("jannik", "jannik_schumann"):
        return "jannik_schumann"
    return aid if aid in DEFAULT_LIVING_PROFILES else "mateo"


def living_config(cfg: dict | None = None) -> dict:
    cfg = cfg or config.load_config()
    lc = cfg.get("living") if isinstance(cfg.get("living"), dict) else {}
    out = {
        "mode": lc.get("mode") if lc.get("mode") in LIVING_MODES else "manual",
        "music": bool(lc.get("music", False)),
        "music_bpm": int(max(60, min(180, lc.get("music_bpm")))) if lc.get("music_bpm") else 0,
        "interaction_resume_s": float(max(5, min(300, lc.get("interaction_resume_s", 8) or 8))),
        "companion": _norm_avatar(lc.get("companion")) if lc.get("companion") else "",
        "companions": [],
        "playlists": {},
        "schedules": {},
        "ha_react": bool(lc.get("ha_react", True)),
        "chatter": bool(lc.get("chatter", True)),
        "duo_chat": bool(lc.get("duo_chat", True)),
        "duo_chat_frequency": str(lc.get("duo_chat_frequency") or "normal") if str(lc.get("duo_chat_frequency") or "normal") in ("rare", "normal", "frequent") else "normal",
        "social_life": bool(lc.get("social_life", True)),
        "social_activity": str(lc.get("social_activity") or "balanced") if str(lc.get("social_activity") or "balanced") in ("calm", "balanced", "lively") else "balanced",
        "social_frequency": "",
        "social_include_user": bool(lc.get("social_include_user", True)),
        "home_assistant": {},
    }
    # Simple social frequency setting (rare/balanced/frequent), default balanced;
    # legacy social_activity remains the canonical effective level (apply_living_update
    # keeps both values in sync so direct config edits in either field stay consistent).
    out["social_frequency"] = {"calm": "rare", "lively": "frequent"}.get(out["social_activity"], "balanced")
    # v80 multi-resident list.  ``companion`` stays the first additional resident
    # for backward compatibility; ``companions`` holds all additional residents.
    comps: list[str] = []
    raw_comps = lc.get("companions")
    if isinstance(raw_comps, list):
        for x in raw_comps:
            ax = _norm_avatar(x)
            if str(x or "").strip() and ax not in comps:
                comps.append(ax)
    if not comps and out["companion"]:
        comps = [out["companion"]]
    if out["companion"] and out["companion"] not in comps:
        comps.insert(0, out["companion"])
    if not out["companion"] and comps:
        out["companion"] = comps[0]
    out["companions"] = comps
    for key in ("playlists", "schedules"):
        raw = lc.get(key)
        if isinstance(raw, dict):
            out[key] = {str(k): v for k, v in raw.items() if v not in (None, "", [], {})}
    ha = lc.get("home_assistant")
    if isinstance(ha, dict):
        out["home_assistant"] = dict(ha)
    return out


def profile_for(avatar: str | None, cfg: dict | None = None) -> dict:
    cfg = cfg or config.load_config()
    aid = _norm_avatar(avatar)
    base = dict(DEFAULT_LIVING_PROFILES.get(aid, DEFAULT_LIVING_PROFILES["mateo"]))
    lc = cfg.get("living") if isinstance(cfg.get("living"), dict) else {}
    custom = (lc.get("profiles") or {}).get(aid) if isinstance(lc.get("profiles"), dict) else None
    if isinstance(custom, dict):
        for key, value in custom.items():
            if key in ("category_bias", "phase_bias", "room_bias") and isinstance(value, dict):
                base[key] = {**base.get(key, {}), **value}
            elif key in ("traits", "habits") and isinstance(value, list):
                base[key] = [str(x) for x in value]
            elif key in ("chronotype", "favorite_activity") and isinstance(value, str):
                base[key] = value
            elif key in ("energy", "sociability", "music_bpm", "music_energy") and isinstance(value, (int, float)):
                base[key] = value
    # Persona favorite + likes keywords enrich the living profile.
    persona = (cfg.get("avatar_personas") or {}).get(aid) or {}
    if not base.get("favorite_activity"):
        base["favorite_activity"] = persona.get("favorite_activity", "")
    likes = str(persona.get("likes") or "").lower()
    for cat, words in CATEGORY_KEYWORDS.items():
        if any(word in likes for word in words):
            base.setdefault("category_bias", {})[cat] = float(base["category_bias"].get(cat, 1.0)) + 0.22
    # v72: full individual persona model (humour, hobbies, social habits, rhythm, reactions).
    pb = personas.behavior_profile(cfg, aid)
    base["persona_traits"] = pb.get("traits", "")
    base["persona_humor"] = pb.get("humor", "")
    base["persona_speech_style"] = pb.get("speech_style", "")
    base["persona_interests"] = list(pb.get("interests") or [])
    base["persona_hobbies"] = list(pb.get("hobbies") or [])
    base["persona_social_habits"] = pb.get("social_habits", "")
    base["persona_daily_rhythm"] = dict(pb.get("daily_rhythm") or {})
    base["persona_favorite_activities"] = list(pb.get("favorite_activities") or [])
    base["persona_emotional_reactions"] = dict(pb.get("emotional_reactions") or {})
    rhythm = base["persona_daily_rhythm"]
    if not custom or "chronotype" not in (custom if isinstance(custom, dict) else {}):
        if rhythm.get("chronotype"):
            base["chronotype"] = rhythm.get("chronotype")
    return base


def _minutes(hhmm: str, default: int = 0) -> int:
    m = re.match(r"^\s*(\d{1,2}):(\d{2})\s*$", str(hhmm or ""))
    if not m:
        return default
    h, mi = int(m.group(1)), int(m.group(2))
    if h > 24 or mi > 59:
        return default
    return (h % 24) * 60 + mi


def _hhmm(minutes: int) -> str:
    minutes = int(minutes) % 1440
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def _default_plan(avatar: str, cfg: dict, now: datetime | None = None) -> list[dict]:
    prof = profile_for(avatar, cfg)
    shift = {"early": -45, "late": 55}.get(str(prof.get("chronotype")), 0)
    wake = 390 + shift
    sleep = max(1380 + shift, 21 * 60 + 45 + shift)
    blocks = [
        ("wakeup", wake, wake + 45),
        ("hygiene", wake + 45, wake + 105),
        ("breakfast", wake + 105, wake + 195),
        ("sport", wake + 195, wake + 285),
        # v70: morning home office in the study, midday lunch/cooking, afternoon
        # household & kitchen prep; fixed evening blocks keep the 13-block plan.
        ("work", wake + 285, 13 * 60 + shift),
        ("lunch", 13 * 60 + shift, 14 * 60 + shift),
        ("household", 14 * 60 + shift, 16 * 60 + shift),
        # v70: afternoon sauna/wellness session (sauna -> cooling -> rest).
        ("wellness", 16 * 60 + shift, 17 * 60 + shift),
        ("relaxation", 17 * 60 + shift, 18 * 60 + shift),
        ("dinner", 18 * 60 + shift, 19 * 60 + 30 + shift),
        ("leisure", 19 * 60 + 30 + shift, 21 * 60 + shift),
        # v69: evening relaxation alternates into the bathroom for bath/wind-down.
        ("relaxation", 21 * 60 + shift, 22 * 60 + shift),
        ("wind_down", 22 * 60 + shift, sleep),
        ("sleep", sleep, wake + 1440),
    ]
    plan = []
    for phase, start, end in blocks:
        if end <= start:
            continue
        outfit = "sport" if phase == "sport" else ("basis" if phase == "wellness" else "alltag")
        scene = {
            "wakeup": "bedroom", "hygiene": "bathroom", "breakfast": "kitchen",
            "sport": "fitness", "work": "study", "lunch": "kitchen",
            "household": "kitchen", "wellness": "sauna", "leisure": "living",
            "relaxation": "sofa", "dinner": "kitchen", "wind_down": "bedroom", "sleep": "bedroom",
        }.get(phase, "living")
        label = PHASE_LABELS.get(phase, phase)
        if phase == "relaxation" and start >= 20 * 60:
            scene = "bathroom"
            label = "Abendbad & Entspannung"
        elif phase == "breakfast":
            label = "Frühstück & Kaffee"
        elif phase == "dinner":
            label = "Abendessen & Kochen"
        elif phase == "wellness":
            label = "Sauna, Aufguss, Abkühlung & Ruhe"
        plan.append({
            "phase": phase, "label": label,
            "start_min": start % 1440, "end_min": end % 1440,
            "start": _hhmm(start), "end": _hhmm(end),
            "scene": scene, "outfit": outfit,
            "activities": list(PHASE_POOLS.get(phase, ["stand", "breath"])),
            "custom": False,
        })
    return plan


def _normalize_custom_schedule(avatar: str, raw: Any, cfg: dict) -> list[dict]:
    if not isinstance(raw, list) or not raw:
        return []
    public = {a["id"] for a in jannik.effective_activities() if not a.get("private")}
    out = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        start = _minutes(item.get("start"), -1)
        end = _minutes(item.get("end"), -1)
        if start < 0 or end < 0 or start == end:
            continue
        phase = str(item.get("phase") or "leisure")
        if phase not in PHASE_LABELS:
            phase = "leisure"
        acts = [str(x) for x in (item.get("activities") or []) if str(x) in public]
        if not acts:
            acts = list(PHASE_POOLS.get(phase, ["stand", "breath"]))
        scene = str(item.get("scene") or "")
        if scene not in jannik.allowed_scene_set():
            scene = "living"
        outfit = str(item.get("outfit") or ("sport" if phase == "sport" else ("basis" if phase == "wellness" else "alltag")))
        if outfit not in ("alltag", "sport", "basis"):
            outfit = "alltag"
        if outfit == "basis" and scene not in ("sauna", "bathroom"):
            outfit = "alltag"
        if scene == "sauna":
            outfit = "basis"
        out.append({
            "phase": phase, "label": str(item.get("label") or PHASE_LABELS.get(phase, phase))[:60],
            "start_min": start, "end_min": end, "start": _hhmm(start), "end": _hhmm(end),
            "scene": scene, "outfit": outfit, "activities": acts, "custom": True,
        })
    return out


def day_plan(avatar: str | None, cfg: dict | None = None, now: datetime | None = None) -> list[dict]:
    cfg = cfg or config.load_config()
    aid = _norm_avatar(avatar)
    lc = living_config(cfg)
    custom = lc["schedules"].get(aid)
    plan = _normalize_custom_schedule(aid, custom, cfg)
    return plan or _default_plan(aid, cfg, now)


def current_block(plan: list[dict], now: datetime | None = None) -> dict:
    now = now or datetime.now()
    minute = now.hour * 60 + now.minute
    for block in plan:
        start, end = int(block["start_min"]), int(block["end_min"])
        if start < end:
            if start <= minute < end:
                return block
        else:
            if minute >= start or minute < end:
                return block
    return plan[0] if plan else {"phase": "leisure", "label": "Freizeit", "start_min": 0, "end_min": 1440,
                                 "start": "00:00", "end": "24:00", "scene": "living", "outfit": "alltag",
                                 "activities": list(PHASE_POOLS["leisure"])}


def next_block(plan: list[dict], now: datetime | None = None) -> dict | None:
    now = now or datetime.now()
    minute = now.hour * 60 + now.minute
    upcoming = []
    for block in plan:
        start = int(block["start_min"])
        delta = (start - minute) % 1440
        if delta > 0:
            upcoming.append((delta, block))
    if not upcoming:
        return plan[0] if plan else None
    upcoming.sort(key=lambda item: item[0])
    return upcoming[0][1]


def _public_catalog() -> dict[str, dict]:
    out = {}
    for item in jannik.effective_activities():
        if item.get("private") or item.get("incompatible"):
            continue
        out[item["id"]] = item
    return out


PROP_FILE = Path(__file__).resolve().parents[1] / "web/static/avatar3d/prop_bindings.json"
_PROP_CACHE: dict | None = None


def _prop_manifest() -> dict:
    global _PROP_CACHE
    if _PROP_CACHE is None:
        try:
            raw = json.loads(PROP_FILE.read_text(encoding="utf-8"))
            _PROP_CACHE = {"sessions": raw.get("sessions") or {}, "bindings": raw.get("bindings") or {},
                           "activity_sessions": raw.get("activity_sessions") or {},
                           "bath_anchors": raw.get("bath_anchors") or {},
                           "bath_clip_index": raw.get("bath_clip_index") or {},
                           "scene_anchors": raw.get("scene_anchors") or {}}
        except Exception:
            _PROP_CACHE = {"sessions": {}, "bindings": {}, "activity_sessions": {},
                           "bath_anchors": {}, "bath_clip_index": {}, "scene_anchors": {}}
    return _PROP_CACHE


def activity_session_group(activity: dict) -> str:
    aid = str(activity.get("id") or "")
    manifest = _prop_manifest()
    sess = manifest.get("activity_sessions", {}).get(aid)
    if sess:
        return str(sess)
    pb = manifest.get("bindings", {}).get(aid) or activity.get("prop_binding") or {}
    if pb.get("session_group"):
        return str(pb["session_group"])
    return ""


_SAFE_SHARED_IDS = ("stand", "relaxed", "weight_shift", "breath", "think", "talk", "listen", "greet")


def activity_station_slot(activity_id: str | None, clip: str | None, room: str) -> str:
    """Return the furniture/station slot an activity occupies in a room.

    Empty string means generic floor/standing activity without a furniture or
    appliance resource.  Used to prevent two residents using the same sink,
    cooker, chair, bed, tub or shower at the same time.
    """
    aid = str(activity_id or "")
    cl = str(clip or aid)
    room = str(room or "")
    if not aid and not cl:
        return ""
    man = _prop_manifest()
    if room == "bathroom":
        ba = man.get("bath_anchors") or {}
        idx = man.get("bath_clip_index") or {}
        key = aid if aid in ba else (idx.get(cl) if idx.get(cl) in ba else "")
        if not key:
            return ""
        anchor = ba.get(key) or {}
        slot = str(anchor.get("slot") or "")
        if slot == "tub_clean":
            slot = "tub"
        if slot in ("front", "bathroom_front", "clothes"):
            # generic front/standing spots are not exclusive furniture seats
            return ""
        return slot
    if room in ("kitchen", "study", "sauna"):
        anchors = (man.get("scene_anchors") or {}).get(room) or {}
        a = anchors.get(cl) or anchors.get(aid) or {}
        if not isinstance(a, dict) or not a:
            return ""
        slot = str(a.get("slot") or "")
        if slot:
            return slot
        return f"{round(float(a.get('x') or 0.0), 2)}:{round(float(a.get('z') or 0.0), 2)}"
    if room == "bedroom":
        return "bed"
    return ""


def _variant_entry(item: dict) -> dict:
    return {"id": item["id"], "clip": item.get("clip") or item["id"], "name": item.get("name"),
            "duration": float(item.get("duration") or 8.0), "scene": item.get("scene") or "living",
            "effect": item.get("effect") or "",
            "prop_binding": item.get("prop_binding") or None}


def variant_payloads(activity: dict, catalog: dict[str, dict], music: bool = False,
                     playlist: list[str] | None = None, limit: int = 6) -> list[dict]:
    """Compatible short clips for natural variation inside one long Living session.

    Only public, compatible clips with the same scene/prop session group (or the
    same category as a conservative fallback) are offered; the client crossfades
    between them at clip loop boundaries without ending the session."""
    aid = str(activity.get("id") or "")
    if music:
        ids = [i for i in (playlist or DEFAULT_MUSIC_PLAYLIST) if i in catalog
               and not catalog[i].get("private") and not catalog[i].get("incompatible")]
        if aid in catalog and aid not in ids:
            ids.insert(0, aid)
        return [_variant_entry(catalog[i]) for i in ids[:max(2, limit)]]
    if not aid or aid not in catalog:
        return []
    base = catalog[aid]
    group = activity_session_group(activity)
    cands: list[dict] = []
    if group:
        sessions = _prop_manifest().get("sessions", {})
        for cid in sessions.get(group, []):
            item = catalog.get(cid)
            if not item or item.get("private") or item.get("incompatible"):
                continue
            if item.get("scene") != base.get("scene"):
                continue
            cands.append(item)
    if len(cands) < 2 and not group:
        cat = base.get("category")
        if cat in ("gespraech", "sitzen", "tanz", "fitness", "unterwegs", "bad", "telefon"):
            cands = [a for a in catalog.values() if not a.get("private") and not a.get("incompatible")
                     and a.get("category") == cat and a.get("scene") == base.get("scene")
                     and a.get("section") != "unassigned"]
    if len(cands) < 2:
        return []
    # Never mix activities from another scene, equipment slot or outfit rule:
    # a bed clip in the sauna or a standing stretch among lounge clips caused
    # avatars to lie/stand in front of the furniture in earlier versions.
    base_env = base.get("environment_binding") or {}
    base_slot = str(base_env.get("slot") or "")
    if base_slot:
        same_slot = [c for c in cands if str((c.get("environment_binding") or {}).get("slot") or "") == base_slot]
        cands = same_slot
    base_outfit = base.get("required_outfit") or ""
    same_outfit = [c for c in cands if (c.get("required_outfit") or "") == base_outfit]
    cands = same_outfit
    # Never substitute a standing clip at a seated station, even for a singleton.
    posture = (base.get("motion") or {}).get("posture") or ""
    same_posture = [c for c in cands if ((c.get("motion") or {}).get("posture") or "") == posture]
    cands = [c for c in same_posture if _everyday(c)]
    if aid == "k70_island_sit" or len(cands) < 2:
        return []
    # For phone sessions keep the same screen family where possible (calls stay
    # calls, reading stays reading); otherwise use the whole prop session.
    if group.startswith("phone_") and base.get("prop_binding"):
        scr = (base.get("prop_binding") or {}).get("screen") or ""
        same_screen = [c for c in cands if ((c.get("prop_binding") or {}).get("screen") or "") == scr]
        if len(same_screen) >= 2:
            cands = same_screen
    ids = [c for c in dict.fromkeys(c["id"] for c in cands) if c]
    if aid not in ids:
        ids.insert(0, aid)
    if len(ids) > limit:
        pos = ids.index(aid)
        start = max(0, min(pos - 1, len(ids) - limit))
        ids = ids[start:start + limit]
    return [_variant_entry(catalog[i]) for i in ids if i in catalog]


PAIR_FILE = Path(__file__).resolve().parents[1] / "web/static/avatar3d/pair_animations.json"
_PAIR_CACHE: dict | None = None


def pair_catalog() -> dict:
    """Load the synchronized pair-animation catalog (generated by avatar_pair_catalog.py)."""
    global _PAIR_CACHE
    if _PAIR_CACHE is None:
        try:
            raw = json.loads(PAIR_FILE.read_text(encoding="utf-8"))
            pairs = [p for p in raw.get("pairs", []) if isinstance(p, dict) and p.get("roles")
                     and not p.get("incompatible")]
            _PAIR_CACHE = {"version": raw.get("version", ""), "pairs": pairs,
                           "index": raw.get("activity_index") or {}, "count": len(pairs)}
        except Exception:
            _PAIR_CACHE = {"version": "", "pairs": [], "index": {}, "count": 0}
    return _PAIR_CACHE


def _derive_shared_pools() -> dict[str, list[str]]:
    """Map phases to activity ids that belong to genuine curated pair clips."""
    try:
        pairs = pair_catalog()["pairs"]
    except Exception:
        return {}
    out: dict[str, list[str]] = {}

    def add(phase: str, cats: tuple[str, ...], scenes: tuple[str, ...]) -> None:
        ids: list[str] = []
        for pair in pairs:
            if pair.get("private") or pair.get("positive") is False:
                continue
            if pair.get("kind") not in cats or pair.get("scene") not in scenes:
                continue
            for role in ("a", "b"):
                aid = (pair.get("roles") or {}).get(role, {}).get("activity")
                if aid and aid not in ids:
                    ids.append(aid)
        if ids:
            out[phase] = ids

    add("breakfast", ("dialog", "couple"), ("living", "sofa", "kitchen"))
    add("lunch", ("dialog", "couple"), ("living", "sofa", "kitchen"))
    add("dinner", ("dialog", "couple"), ("living", "sofa", "kitchen"))
    add("household", ("dialog", "couple"), ("kitchen",))
    add("work", ("dialog", "couple"), ("study",))
    add("wellness", ("dialog", "couple"), ("sauna",))
    add("leisure", ("dialog", "couple"), ("living", "sofa"))
    add("relaxation", ("dialog", "couple"), ("sofa", "bedroom"))
    add("quiet", ("dialog", "couple"), ("sofa", "bedroom"))
    add("wind_down", ("dialog", "couple", "bed"), ("bedroom", "sofa"))
    return out


SHARED_POOLS = _derive_shared_pools()


_NEGATIVE_PAIR_WORDS = ("unwanted", "unerwartete umarmung", "unbehagen", "ablehnung", "rejection",
                        "traurig", "abschied", "streit", "wut", "sad", "entschuldigung", "konflikt",
                        "vorwurf", "trennung")


def pair_is_positive(pair: dict) -> bool:
    """Autonomous social life never forces conflict/rejection animations."""
    if pair.get("positive") is False:
        return False
    text = (str(pair.get("id") or "") + " " + str(pair.get("name") or "")).lower()
    return not any(word in text for word in _NEGATIVE_PAIR_WORDS)


FOCUS_KINDS = {
    "relax": ("couple", "dialog"),
    "talk": ("dialog", "couple"),
    "sport": ("fitness",),
    "dance": ("dance",),
    "bed": ("bed",),
    "couple": ("couple", "dialog"),
    "quiet": ("parallel", "dialog"),
    "greet": ("couple",),
}


def _pair_scene_filter(candidates: list[dict], preferred_scene: str) -> list[dict]:
    """Never switch scenes randomly for autonomous shared activities."""
    if not preferred_scene:
        return candidates
    same = [p for p in candidates if p.get("scene") == preferred_scene]
    return same


def _varied_daily_pool(pool, history, catalog):
    """Prefer a new purpose over another take of the same interaction."""
    def purpose(item):
        key = item["id"]
        if key.startswith(("a2sit_", "ls_conversation_sit")):
            return "sitzgespraech"
        return activity_family(key, item.get("clip"), item.get("scene"), item.get("category"))

    recent = [purpose(catalog.get(key) or {"id": key}) for key in history[-3:]]
    for size in (3, 2, 1, 0):
        fresh = [a for a in pool if a["id"] not in history[-6:]
                 and (not size or purpose(a) not in recent[-size:])]
        if fresh:
            return fresh
    return [a for a in pool if a["id"] not in history[-1:]] or pool


def _everyday(item):
    key = item["id"]
    return not (item.get("private") or item.get("incompatible")
                or key.startswith(("k70_apple_", "k70_cereal_choke", "k70_tray_walk_collapse",
                                   "k70_pc_help_", "k70_wash_talk_", "a2_ouija_", "ls_rejection_"))
                or key.endswith(("_child", "_collapse")))


def _pair_alternatives(pairs, excluded):
    # Different takes of the same seated conversation count as one event.
    def kind(p):
        key = p["id"]
        if key.startswith(("pair_sitzdialog_", "pair_sofaplausch_", "pair_conversation_sit_")):
            return "sofa_dialog"
        return p.get("family") or key
    recent = {kind(p) for p in pairs if p["id"] in (excluded or ())}
    return [p for p in pairs if not p["id"].startswith("pair_apple_snack_")
            and kind(p) not in recent]


def choose_pair_for(phase: str, music: bool, rng: random.Random, preferred_scene: str = "",
                    exclude_ids: set[str] | None = None) -> dict | None:
    """Pick a genuine public, positive synchronized pair appropriate for the phase."""
    if music:
        pairs = [p for p in pair_catalog()["pairs"] if not p.get("private") and pair_is_positive(p)
                 and p.get("kind") == "dance"]
    elif phase in ("sleep", "wakeup", "hygiene", "sport"):
        # No genuine complementary two-person clip is offered for these phases;
        # both avatars act independently in the same room instead of faking a pair.
        return None
    else:
        pairs = [p for p in pair_catalog()["pairs"] if not p.get("private") and pair_is_positive(p)]
    if not music:
        pairs = _pair_alternatives(pairs, exclude_ids)
    elif exclude_ids:
        pairs = [p for p in pairs if p["id"] not in exclude_ids] or pairs
    if not pairs:
        return None
    if phase in ("sleep", "wakeup", "wind_down"):
        cand = [p for p in pairs if p.get("kind") in ("bed", "couple", "dialog") and p.get("scene") == "bedroom"]
    elif phase == "sport":
        cand = [p for p in pairs if p.get("kind") == "fitness"]
    elif phase == "work":
        cand = [p for p in pairs if p.get("kind") in ("dialog", "couple") and p.get("scene") == "study"]
    elif phase == "wellness":
        cand = [p for p in pairs if p.get("kind") in ("dialog", "couple") and p.get("scene") == "sauna"]
    elif phase in ("breakfast", "lunch", "dinner", "household"):
        cand = [p for p in pairs if p.get("kind") in ("dialog", "couple") and p.get("scene") in ("living", "sofa", "kitchen")]
    elif phase == "relaxation":
        cand = [p for p in pairs if p.get("scene") in ("sofa", "bedroom") and p.get("kind") in ("dialog", "couple")]
    elif phase == "quiet":
        cand = [p for p in pairs if p.get("scene") in ("sofa", "bedroom") and p.get("kind") in ("dialog", "couple")]
    elif phase == "leisure":
        cand = [p for p in pairs if p.get("kind") in ("dialog", "couple") and p.get("scene") in ("living", "sofa")]
    else:
        cand = [p for p in pairs if p.get("scene") in ("living", "sofa") and p.get("kind") in ("dialog", "couple")]
    if not cand:
        return None
    cand = _pair_scene_filter(cand, preferred_scene)
    if not cand:
        return None
    return rng.choice(cand)


def choose_pair_for_focus(phase: str, music: bool, rng: random.Random, preferred_scene: str = "",
                          focus: str = "", exclude_ids: set[str] | None = None) -> dict | None:
    """Pick a positive synchronized pair for an explicit social-life focus (relax/sport/dance/talk/couple...)."""
    if music:
        return choose_pair_for(phase, True, rng, preferred_scene=preferred_scene, exclude_ids=exclude_ids)
    all_pairs = [p for p in pair_catalog()["pairs"] if not p.get("private") and pair_is_positive(p)]
    if not all_pairs:
        return None
    all_pairs = _pair_alternatives(all_pairs, exclude_ids)
    kinds = FOCUS_KINDS.get(str(focus or "").lower())
    cand = [p for p in all_pairs if p.get("kind") in kinds] if kinds else list(all_pairs)
    if not cand:
        # Requested focus (e.g. sport/dance) has no genuine complementary clips:
        # fall back to a fitting conversation in the current room, never a fake pair.
        cand = choose_pair_for(phase, False, rng, preferred_scene=preferred_scene, exclude_ids=exclude_ids)
        return cand
    cand = _pair_scene_filter(cand, preferred_scene)
    if not cand:
        return None
    return rng.choice(cand)


# v71: individuelle Wohnungs-Gewohnheiten – Raumvorlieben je Avatar (konfigurierbar
# über cfg.living.profiles[avatar].room_bias und durch Verlauf/Daten persistiert).
DEFAULT_ROOM_BIAS: dict[str, dict[str, float]] = {
    "mateo": {"living": 1.45, "kitchen": 1.30, "study": 1.00, "sauna": 1.10, "bathroom": 0.75, "bedroom": 0.70, "fitness": 0.65},
    "jannik_schumann": {"study": 1.55, "living": 1.20, "bedroom": 0.85, "kitchen": 0.90, "sauna": 1.00, "bathroom": 0.70, "fitness": 0.80},
    "mark_phillips": {"fitness": 1.85, "living": 1.10, "kitchen": 1.00, "study": 0.70, "sauna": 1.00, "bathroom": 0.78, "bedroom": 0.68},
    "colten_derozen": {"living": 1.65, "kitchen": 0.95, "fitness": 1.15, "study": 0.62, "sauna": 0.85, "bathroom": 0.70, "bedroom": 0.68},
    "anton_drieger": {"kitchen": 1.55, "living": 1.30, "study": 0.92, "sauna": 1.00, "bathroom": 0.80, "bedroom": 0.70, "fitness": 0.80},
    "ian_francis": {"fitness": 1.75, "living": 1.20, "kitchen": 0.95, "study": 0.80, "sauna": 1.00, "bathroom": 0.78, "bedroom": 0.68},
    "johnny_schwarz": {"kitchen": 1.35, "living": 1.40, "study": 0.85, "fitness": 0.82, "sauna": 0.92, "bathroom": 0.72, "bedroom": 0.65},
    "matthias_schweighoefer": {"study": 1.25, "kitchen": 1.22, "living": 1.32, "sauna": 1.08, "bathroom": 0.80, "bedroom": 0.75, "fitness": 0.82},
    "sun_jian_qi": {"fitness": 1.55, "study": 1.30, "living": 1.20, "kitchen": 1.08, "sauna": 1.15, "bathroom": 0.82, "bedroom": 0.74},
    "lorenz_walter": {"kitchen": 1.45, "living": 1.32, "study": 1.12, "sauna": 1.05, "bathroom": 0.78, "bedroom": 0.72, "fitness": 0.85},
    "mateo_mateo": {"living": 1.45, "kitchen": 1.35, "fitness": 0.92, "study": 0.92, "sauna": 1.0, "bathroom": 0.78, "bedroom": 0.72},
}
PHASE_ROOMS: dict[str, tuple[str, ...]] = {
    "wakeup": ("bedroom", "living"),
    "hygiene": ("bathroom", "bedroom"),
    "breakfast": ("kitchen", "living"),
    "sport": ("fitness", "living"),
    "work": ("study", "kitchen", "living"),
    "lunch": ("kitchen", "living"),
    "household": ("kitchen", "living"),
    "wellness": ("sauna", "bathroom"),
    "relaxation": ("living", "bedroom", "study"),
    "dinner": ("kitchen", "living"),
    "leisure": ("living", "kitchen", "study", "fitness", "sauna"),
    "wind_down": ("bedroom", "living"),
    "sleep": ("bedroom",),
    "quiet": ("living", "bedroom", "study"),
    "music": ("living",),
}


def _room_bias_for(avatar: str, cfg: dict) -> dict[str, float]:
    prof = profile_for(avatar, cfg)
    base = dict(DEFAULT_ROOM_BIAS.get(_norm_avatar(avatar), DEFAULT_ROOM_BIAS["mateo"]))
    custom = prof.get("room_bias")
    if isinstance(custom, dict):
        for k, v in custom.items():
            try:
                base[str(k)] = float(v)
            except Exception:
                pass
    return base


def choose_companion_room(avatar: str, block: dict, cfg: dict, primary_scene: str,
                          rng: random.Random) -> str:
    """Pick an independent room for the companion based on own habits/profile.

    The primary avatar's room is still allowed but deliberately down-weighted, so
    both avatars are often in different rooms while shared plans remain possible.
    """
    phase = block.get("phase", "leisure")
    choices = list(PHASE_ROOMS.get(phase, tuple(apartment.ROOM_ORDER)))
    primary_room = apartment.room_for_scene(primary_scene)
    bias = _room_bias_for(avatar, cfg)
    weights = []
    for room in choices:
        w = max(0.05, float(bias.get(room, 0.6)))
        if room == primary_room:
            w *= 0.34
        # avoid the exact room of the primary twice in a row for an independent avatar
        weights.append(w)
    total = sum(weights)
    pick = rng.uniform(0, total if total > 0 else 1)
    acc = 0.0
    for room, w in zip(choices, weights):
        acc += w
        if pick <= acc:
            return room
    return choices[-1]


def choose_room_activity(avatar: str, block: dict, cfg: dict, now: datetime, room: str,
                         history: list[str] | None = None, exclude: set[str] | None = None,
                         rng: random.Random | None = None, history_entries: list[dict] | None = None) -> dict | None:
    """Choose a public activity matching an independent room/phase/habit."""
    catalog = _public_catalog()
    prof = profile_for(avatar, cfg)
    rng = rng or random.Random()
    exclude = exclude or set()
    history = list(history or [])
    pool = [a for a in catalog.values()
            if not a.get("private") and a.get("id") not in exclude
            and apartment.room_for_scene(a.get("scene")) == room]
    if room == "living":
        pool = [a for a in pool if a.get("scene") in ("living", "sofa")]
    if not pool:
        pool = [catalog[i] for i in ("stand", "relaxed", "seated", "breath") if i in catalog and i not in exclude]
    if not pool:
        return None
    if not block.get("custom"):
        if room == "study" and exclude.intersection({"k70_laptop_desk", "k70_pc_help_b"}):
            return None
        pool = _varied_daily_pool([a for a in pool if _everyday(a)], history, catalog)
        if not pool:
            return None
    scored = []
    for item in pool:
        score = _score_activity(item, block, prof, avatar, history, now, music=False,
                                history_entries=history_entries)
        # phase/room preference: reward calm activities at night and movement in daytime
        hour = now.hour
        if hour >= 22 or hour < 6:
            if item.get("motion", {}).get("intensity") == "ruhig":
                score *= 1.18
        scored.append((item, max(0.001, score) * rng.uniform(0.72, 1.28)))
    total = sum(x for _, x in scored)
    pick = rng.uniform(0, total)
    acc = 0.0
    chosen = scored[-1][0]
    for item, score in scored:
        acc += score
        if pick <= acc:
            chosen = item
            break
    return chosen


def choose_scene_activity(avatar: str, block: dict, cfg: dict, now: datetime, scene: str,
                          history: list[str] | None = None, exclude: set[str] | None = None,
                          rng: random.Random | None = None,
                          pool_override: list[str] | None = None,
                          history_entries: list[dict] | None = None) -> dict | None:
    """Pick an independent public activity for a companion inside the primary scene."""
    catalog = _public_catalog()
    prof = profile_for(avatar, cfg)
    rng = rng or random.Random()
    exclude = exclude or set()
    phase = block.get("phase", "leisure")
    pool = []
    if pool_override:
        pool = [catalog[i] for i in pool_override if i in catalog and i not in exclude]
    if scene == "bathroom" and phase not in ("sleep", "wakeup") and not pool:
        # Keep the second avatar clear of the tub/shower station while still
        # present in the room; no duplicate bath anchors or shower on the companion.
        safe = ("stand", "relaxed", "weight_shift", "breath", "think", "talk", "listen", "greet")
        pool = [catalog[i] for i in safe if i in catalog and i not in exclude]
    if not pool and phase in ("sleep", "wakeup") and scene == "bedroom":
        pool = [catalog[i] for i in PHASE_POOLS.get(phase, []) if i in catalog and i not in exclude]
    if not pool and phase == "quiet":
        pool = [catalog[i] for i in PHASE_POOLS.get("quiet", [])
                if i in catalog and catalog[i].get("scene") == scene and i not in exclude]
    if not pool and scene == "sauna":
        pool = [catalog[i] for i in (WELLNESS_SAUNA_POOL + WELLNESS_REST_POOL)
                if i in catalog and i not in exclude]
    if not pool:
        pool = [a for a in catalog.values() if a.get("scene") == scene and a["id"] not in exclude]
    if not pool:
        fallback = ["stand", "relaxed", "seated", "breath", "stretch"]
        pool = [catalog[i] for i in fallback if i in catalog and i not in exclude]
    if not pool:
        return None
    if not block.get("custom"):
        pool = _varied_daily_pool([a for a in pool if _everyday(a)], history or [], catalog)
        if not pool:
            return None
    scored = []
    for item in pool:
        score = _score_activity(item, block, prof, avatar, history or [], now, music=False,
                                history_entries=history_entries)
        scored.append((item, score * rng.uniform(0.72, 1.28)))
    total = sum(x for _, x in scored)
    pick = rng.uniform(0, total)
    acc = 0.0
    chosen = scored[-1][0]
    for item, score in scored:
        acc += score
        if pick <= acc:
            chosen = item
            break
    return chosen


def _score_activity(activity: dict, block: dict, prof: dict, avatar: str, history: list[str],
                    now: datetime, music: bool = False, history_entries: list[dict] | None = None) -> float:
    aid = activity["id"]
    score = 1.0
    bias = prof.get("category_bias") or {}
    score *= float(bias.get(activity.get("category", ""), 1.0) or 1.0)
    phase_bias = prof.get("phase_bias") or {}
    score *= float(phase_bias.get(block.get("phase", ""), 1.0) or 1.0)
    if aid == prof.get("favorite_activity"):
        score *= 2.4
    if aid in (prof.get("persona_favorite_activities") or []):
        score *= 1.35
    if aid in (prof.get("habits") or []):
        score *= 1.5
    # v72: individual interests/hobbies gently favour matching activities.
    hay = f"{aid} {activity.get('clip') or ''} {activity.get('name') or ''} {activity.get('category') or ''}".lower()
    pwords = " ".join((prof.get("persona_interests") or []) + (prof.get("persona_hobbies") or [])).lower()
    for token in ("kochen", "küche", "kueche", "meer", "musik", "tanz", "sport", "fitness", "kaffee", "café", "cafe", "kino", "gitarre", "natur", "spazier", "reise"):
        if token in pwords and token in hay:
            score *= 1.07
            break
    for habit in (prof.get("habits") or []):
        score *= float((HABIT_PHASES.get(habit) or {}).get(block.get("phase", ""), 1.0))
    if music:
        score *= 1.2 if activity.get("category") == "tanz" else 0.8
    # Mild time-of-day modulation: energy in the morning/afternoon, calm at night.
    hour = now.hour
    if activity.get("category") == "fitness" and 6 <= hour < 12:
        score *= 1.15
    if activity.get("category") == "tanz" and (hour < 8 or hour >= 23):
        score *= 0.35
    # v72: persona daily rhythm (morning/evening energy) shifts late/early preferences.
    rhythm = prof.get("persona_daily_rhythm") or {}
    if rhythm:
        try:
            m_en = float(rhythm.get("morning_energy", 0.65) or 0.65)
            e_en = float(rhythm.get("evening_energy", 0.65) or 0.65)
            if 6 <= hour < 12:
                score *= 0.9 + 0.2 * m_en
                if activity.get("category") == "fitness":
                    score *= 0.9 + 0.2 * m_en
            elif hour >= 18:
                score *= 0.9 + 0.2 * e_en
                if activity.get("category") in ("tanz", "gespraech", "beziehung"):
                    score *= 0.9 + 0.2 * e_en
        except Exception:
            pass
    if activity.get("category") == "gespraech" and 7 <= hour < 11:
        score *= 1.12
    if aid in history:
        latest = len(history) - 1 - history[::-1].index(aid)
        age = len(history) - latest
        if age <= 4:
            score *= 0.02
        elif age <= 8:
            score *= 0.25
    if history and history[-1] == aid:
        score *= 0.01
    # v74: persistent, dynamic cooldowns on clips, scenes and activity families.
    if history_entries:
        entries = [e for e in history_entries if isinstance(e, dict)]
        fam = activity_family(aid, str(activity.get("clip") or aid), str(block.get("scene") or ""),
                              str(activity.get("category") or ""))
        scene_cur = str(activity.get("scene") or "")
        clip_cur = str(activity.get("clip") or aid)
        recent = entries[-10:]
        n = len(recent)
        for back in range(1, min(n, 6) + 1):
            e = recent[-back]
            e_id = str(e.get("id") or ""); e_clip = str(e.get("clip") or e_id); e_fam = str(e.get("family") or "")
            if back == 1 and (e_id == aid or e_clip == clip_cur):
                score *= 0.008  # immediate identical clip is never offered again
            elif e_clip == clip_cur or e_id == aid:
                score *= 0.16 if back <= 3 else 0.42
            if e_fam and e_fam == fam:
                # Different clips of the same activity family are not "new" activities.
                score *= (0.07 if back == 1 else (0.22 if back == 2 else 0.46))
            if e.get("shared") and back <= 2 and block.get("phase") != "wellness":
                score *= 0.90  # leave room for a solo moment after a shared one
        # Gentle scene variety without forcing unrelated room changes.
        if n >= 2 and str(recent[-1].get("scene") or "") == scene_cur and str(recent[-2].get("scene") or "") == scene_cur:
            score *= 0.82
        # Long calm activities get a little more preference in quiet phases.
        if str(block.get("phase") or "") in ("relaxation", "quiet", "wind_down") and fam in ("entspannung", "ruhe", "lesen"):
            score *= 1.18
        # Logical daily chains: wake -> WC/care -> breakfast; cook -> eat -> clear;
        # work -> phone/break -> relaxation; training -> care -> relax;
        # sauna -> cool -> rest; entertainment/shared -> individual quiet.
        last = entries[-1] if entries else {}
        lf = str(last.get("family") or "")
        chain = {
            ("kochen", "essen"): 1.9, ("essen", "kuechenreinigung"): 2.1,
            ("kuechenreinigung", "entspannung"): 1.3, ("essen", "entspannung"): 1.25,
            ("fitness", "duschen"): 1.8, ("fitness", "koerperpflege"): 1.9,
            ("fitness", "entspannung"): 1.7, ("sauna", "duschen"): 2.3,
            ("duschen", "entspannung"): 1.8, ("duschen", "koerperpflege"): 1.5,
            ("wc", "koerperpflege"): 2.2, ("koerperpflege", "essen"): 1.6,
            ("computerarbeit", "telefon"): 1.7, ("computerarbeit", "entspannung"): 1.35,
            ("telefon", "entspannung"): 1.3, ("tanz", "entspannung"): 1.4,
            ("gespraech", "entspannung"): 1.35, ("entspannung", "essen"): 1.15,
        }
        for (a_fam, b_fam), boost in chain.items():
            if lf == a_fam and fam == b_fam:
                score *= boost
        # After a shared/joint activity, gently prefer a solo moment unless the
        # current phase explicitly calls for togetherness.
        if last.get("shared") and not activity.get("pair_id") and back == 1:
            score *= 1.28
        # Recognise repeated family variants as one contiguous block: after two
        # entries of the same family, strongly push a different family.
        if len(entries) >= 2 and str(entries[-1].get("family") or "") == fam and str(entries[-2].get("family") or "") == fam and lf == fam:
            score *= 0.32
    return max(0.001, score)


def _routine_candidates(phase: str, current: dict | None, catalog: dict, history: list[str],
                        companion: bool) -> list[str]:
    """Continue the current scheduled task using only available public solo clips."""
    def available(*ids: str) -> list[str]:
        rows = [i for i in ids if i in catalog and catalog[i].get("clip")
                and not catalog[i].get("paired") and not catalog[i].get("private")
                and not catalog[i].get("incompatible")]
        return [i for i in rows if i not in history[-5:]] or rows

    if phase == "hygiene":
        if not current or current.get("phase") != phase:
            return ["wc_use"] if "wc_use" in catalog else []
        if current.get("id") == "wc_use":
            return available("bad_care", "bad_hair", "bad_shave")
        return []
    if not current or current.get("phase") != phase or current.get("shared"):
        return []
    prev = current.get("id", "")
    family = activity_family(prev, current.get("clip", ""), current.get("scene", ""))
    if phase in ("breakfast", "lunch", "dinner", "household"):
        if prev.startswith("k70_tea_pour"):
            return available("k70_tea_sip_silent", "k70_tea_sip_talk")
        if prev.startswith(("k70_mix", "k70_cut")):
            return available("k70_cook_idle", "k70_cook_talk")
        if prev.startswith("k70_cook"):
            return available("k70_bowl_eat_01", "k70_bowl_eat_02")
        if family == "essen" and prev != "k70_island_sit":
            return available("k70_dishes_01", "k70_dishes_02", "k70_counter_clean_01")
        if family == "kuechenreinigung":
            return available("k70_island_rested", "k70_island_stand_02")
    if phase == "sport":
        if family == "fitness":
            # The shower currently hides a second actor. Preserve their independent track.
            return available("bad_care") if companion else available("bad_shower", "bad_care")[:1]
        if prev in ("bad_shower", "bad_care"):
            return available("relaxed", "breath", "seated")
    if phase == "work" and family == "computerarbeit" and len(history) >= 2:
        if activity_family(history[-2]) == family:
            return available("breath", "relaxed", "k70_island_rested")
    return []


def choose_activity(avatar: str, block: dict, cfg: dict | None = None, now: datetime | None = None,
                    history: list[str] | None = None, music: bool = False,
                    ha: dict | None = None, companion: str | None = None,
                    rng: random.Random | None = None, force_shared: bool | None = None,
                    pool_override: list[str] | None = None, preferred_scene: str = "",
                    history_entries: list[dict] | None = None) -> tuple[dict, bool]:
    cfg = cfg or config.load_config()
    now = now or datetime.now()
    history = list(history or [])
    aid = _norm_avatar(avatar)
    prof = profile_for(aid, cfg)
    lc = living_config(cfg)
    catalog = _public_catalog()
    rng = rng or random.Random(int(now.timestamp() // 60) + sum(ord(c) for c in aid))

    shared = False
    pool_ids: list[str]
    phase = block.get("phase", "leisure")
    if pool_override and not music:
        pool_ids = list(pool_override)
    elif music:
        custom_music = lc["playlists"].get(f"{aid}:music")
        pool_ids = list(custom_music or lc["playlists"].get("music") or DEFAULT_MUSIC_PLAYLIST)
        phase = "music"
    elif lc["playlists"].get(aid) and not block.get("custom"):
        pool_ids = list(lc["playlists"][aid])
    else:
        pool_ids = list(block.get("activities") or PHASE_POOLS.get(phase, []))

    ha = ha or {}
    if lc.get("ha_react") and ha.get("enabled") and ha.get("connected"):
        if ha.get("presence") == "away" and phase not in ("sleep", "wakeup"):
            pool_ids = list(PHASE_POOLS["quiet"])
            block = {**block, "phase": "quiet", "label": "Ruhige Zeit (niemand zu Hause)"}
            phase = "quiet"
        elif ha.get("dark") and phase in ("leisure", "relaxation", "dinner") and not music:
            cozy = [i for i in pool_ids if (catalog.get(i, {}).get("category") not in ("fitness", "tanz", "unterwegs"))]
            if cozy:
                pool_ids = cozy
        elif ha.get("light_on") and phase in ("leisure", "dinner") and not music:
            dance = ["dance_groove", "dance_step_touch"]
            pool_ids = pool_ids + [d for d in dance if d in catalog and d not in pool_ids]

    # Shared activity when a companion is configured and genuine pair clips exist
    # for this phase (never synthetic solo combinations).
    comp = _norm_avatar(companion) if companion else ""
    if force_shared is not False and comp and comp != aid and not music and lc.get("shared", True):
        shared_pool = [i for i in SHARED_POOLS.get(phase, []) if i in catalog]
        if shared_pool and rng.random() < 0.5:
            if preferred_scene:
                same = [i for i in shared_pool if catalog[i].get("scene") == preferred_scene]
                if not same:
                    # The shared roles play in the pair's own scene; only switch on
                    # an explicit shared plan, never as an arbitrary fallback.
                    same = shared_pool
                shared_pool = same
            pool_ids = shared_pool
            shared = True

    pool = [catalog[i] for i in dict.fromkeys(pool_ids) if i in catalog]
    if preferred_scene and not music and not shared and not pool_override:
        same = [a for a in pool if a.get("scene") == preferred_scene]
        if same:
            pool = same
    if not pool:
        fallback = PHASE_POOLS.get(phase, ["stand", "breath", "seated", "relaxed"])
        pool = [catalog[i] for i in fallback if i in catalog]
    if not pool:
        pool = list(catalog.values())
    if not pool:
        raise RuntimeError("Keine öffentlichen Aktivitäten im Katalog")
    if not music and not shared and not block.get("custom") and not lc["playlists"].get(aid):
        safe = [a for a in pool if _everyday(a)]
        if phase == "work" and not pool_override and history and history[-1] == "k70_laptop_desk":
            safe = [catalog[i] for i in ("relaxed", "breath", "weight_shift") if i in catalog] or safe
        if not safe:
            safe = [a for a in catalog.values() if a["id"] in ("stand", "relaxed", "breath")]
        pool = _varied_daily_pool(safe, history, catalog)
        if not pool:
            raise RuntimeError("Keine geeignete Alltagsaktivität verfügbar")
    scored = []
    for item in pool:
        score = _score_activity(item, block, prof, aid, history, now, music=music,
                                history_entries=history_entries)
        if shared:
            score *= 1.15 if item.get("category") in ("gespraech", "tanz", "fitness", "sitzen") else 0.9
        scored.append((item, score * rng.uniform(0.72, 1.28)))
    total = sum(s for _, s in scored)
    pick = rng.uniform(0, total)
    chosen = scored[-1][0]
    acc = 0.0
    for item, score in scored:
        acc += score
        if pick <= acc:
            chosen = item
            break
    return chosen, shared


def _hold_seconds(activity: dict, block: dict, prof: dict, music: bool) -> float:
    """Plausible, individually weighted session length in seconds (v80).

    Earlier versions ended sessions after 28-118 s, which produced ~44 activity
    changes per hour.  A believable day keeps coherent occupations for minutes:
    shower 5-10 min, breakfast 10-20 min, cooking 15-40 min, computer work
    20-60 min, relaxation 10-30 min.  Short animation clips still vary inside
    the session on the client via ``variants`` without starting a new semantic
    activity.  Exact values are flexible and deterministic per activity so a
    ticking controller never re-rolls a session length mid-session.
    """
    if music:
        base = 240.0 + min(240.0, float(activity.get("duration") or 8.0) * 10.0)
        return round(max(180.0, min(480.0, base)), 1)
    aid = str(activity.get("id") or "")
    clip = str(activity.get("clip") or aid)
    name = f"{activity.get('name') or ''} {aid} {clip}".lower()
    scene = str(activity.get("scene") or "")
    category = str(activity.get("category") or "")
    phase = str(block.get("phase") or "leisure")
    effect = str(activity.get("effect") or "")
    family = activity_family(aid, clip, scene, category)
    prof = prof or {}
    energy = max(0.0, min(1.2, float(prof.get("energy", 0.65) or 0.65)))
    sociability = max(0.0, min(1.2, float(prof.get("sociability", 0.55) or 0.55)))
    # Stable per-session factor (0.88..1.12) from the clip id; no hidden rng state.
    h = sum((i + 1) * ord(c) for i, c in enumerate(aid)) % 23
    jitter = 0.88 + h / 23.0 * 0.24
    if aid == "wc_use" or "toilette" in name:
        base = 120.0
    elif phase == "sleep" or family in ("schlafen",) or "sleep" in aid:
        base = 6.5 * 3600.0
    elif phase == "wakeup" or "aufwachen" in name or "waking_up" in name:
        base = 420.0
    elif scene == "bathroom" or category == "bad" or any(k in name for k in ("dusch", "shower", "hair", "bathtub", "bath", "shave", "rasier", "zähn", "brush")):
        if family == "duschen" or "shower" in name or effect in ("run", "soap", "rinse", "hair"):
            base = 420.0 if effect in ("run", "soap", "rinse", "hair") or "dusch" in name or "shower" in name else 300.0
        elif "bathtub" in name or "bath" in name or "wanne" in name:
            base = 900.0 if "clean" in name or "rein" in name else 1200.0
        elif "wc" in aid:
            base = 120.0
        else:
            base = 300.0
    elif family in ("kochen",) or any(k in name for k in ("cook", "k70_cut", "k70_mix", "koch", "herd", "backen", "zubereit")):
        base = 1500.0 if "prep" in name or "cut" in name or "mix" in name else 1800.0
    elif phase == "breakfast" or any(k in name for k in ("frühstück", "breakfast", "bowl_eat", "cereal", "kaffee", "tea_sip")):
        base = 780.0
    elif any(k in name for k in ("eat", "essen", "dinner", "lunch", "apple", "bowl_drink", "tray")):
        base = 720.0
    elif category in ("buero", "büro") or scene == "study" or any(k in name for k in ("laptop", "computer", "pc_help", "desk")):
        base = 2400.0 if "pc_help" not in aid and "laptop_bed_movie" not in aid else 900.0
    elif scene == "sauna" or category == "wellness" or phase == "wellness":
        if "cool" in aid or "cool" in name or "aufguss" in name:
            base = 300.0
        elif "lounge" in name or "rest" in name:
            base = 900.0
        else:
            base = 660.0
    elif scene == "fitness" or category == "fitness":
        base = 900.0 + energy * 600.0
    elif family in ("duschen",):
        base = 420.0
    elif category in ("gespraech", "telefon", "beziehung", "sozial") or family in ("gespraech", "telefon"):
        base = 300.0 + sociability * 480.0
    elif category in ("tanz",):
        base = 300.0
    elif phase in ("relaxation", "quiet", "wind_down") or family in ("entspannung", "lesen") or any(k in name for k in ("relax", "ruhe", "medit", "stretch", "yoga")):
        base = 900.0 + energy * 360.0
    elif family in ("hygiene",) or "pflege" in name or "care" in name or "gett" in name:
        base = 360.0
    elif any(k in name for k in ("clean", "wipe", "putz", "aufräum", "wash", "spül", "wäsche")):
        base = 720.0
    elif scene == "kitchen" or category == "kueche" or phase in ("breakfast", "lunch", "dinner", "household"):
        base = 780.0
    else:
        # Everyday standing, phone, idle activity: still a coherent quarter-hour
        # instead of a new activity every few seconds.
        base = 480.0 + energy * 300.0
    # Personality shifts the session modestly: energetic people keep cooking /
    # training a bit longer, sociable people converse longer.
    if family in ("kochen",):
        base *= 0.92 + energy * 0.16
    elif category in ("gespraech", "telefon", "beziehung"):
        base *= 0.85 + sociability * 0.30
    elif phase in ("relaxation", "quiet", "wind_down"):
        base *= 1.08 - energy * 0.12
    if "favorite" in str(prof.get("favorite_activity") or "").lower():
        base *= 1.1
    return round(max(90.0, base * jitter), 1)


def _emotion_for(phase: str, prof: dict) -> dict:
    eid = MOOD_BY_PHASE.get(phase, "calm")
    if prof.get("energy", 0.6) > 0.8 and phase in ("leisure", "music"):
        eid = "energetic" if "energetic" in emotions.EMOTIONS else eid
    return emotions.payload(eid)


async def home_context(cfg: dict | None = None) -> dict:
    """Read-only Home Assistant context for Living Mode (presence + lighting)."""
    cfg = cfg or config.load_config()
    lc = living_config(cfg)
    ha_cfg = lc.get("home_assistant") or {}
    base = {"enabled": False, "connected": False, "presence": "unknown", "dark": None,
            "light_on": None, "summary": "Home Assistant nicht aktiv"}
    if not ha_cfg.get("enabled") or not (cfg.get("home_assistant") or {}).get("enabled"):
        if ha_cfg.get("enabled"):
            return {**base, "enabled": True, "summary": "Home Assistant nicht konfiguriert (URL/Token fehlen)"}
        return base
    try:
        states = await homeassistant.home_assistant.states()
    except Exception:
        states = []
    if not states:
        return {**base, "enabled": True, "summary": "Home Assistant nicht erreichbar"}
    presence_entities = [str(x) for x in (ha_cfg.get("presence_entities") or [])]
    light_entities = [str(x) for x in (ha_cfg.get("light_entities") or [])]
    approved = set(homeassistant.home_assistant.approved_entities(cfg))
    weather_txt = ""
    we = str((ha_cfg.get("weather_entity") or (cfg.get("home_assistant") or {}).get("weather_entity") or ""))
    if we and (not approved or we in approved):
        for st in states:
            if str(st.get("entity_id") or "") == we:
                wattr = st.get("attributes") or {}
                bits = [str(st.get("state") or "")]
                if wattr.get("temperature") is not None:
                    bits.append(f"{wattr.get('temperature')}°")
                if wattr.get("humidity") is not None:
                    bits.append(f"{wattr.get('humidity')}% Feuchte")
                weather_txt = " ".join(b for b in bits if b).strip()
                break
    if approved:
        states = [st for st in states if str(st.get("entity_id") or "") in approved]
    present = None
    for state in states:
        eid = str(state.get("entity_id") or "")
        value = str(state.get("state") or "").lower()
        if presence_entities:
            if eid not in presence_entities:
                continue
        elif not (eid.startswith("person.") or eid.startswith("device_tracker.") or
                  (eid.startswith("binary_sensor.") and (state.get("attributes") or {}).get("device_class") == "presence")):
            continue
        if value in ("home", "on", "present", "zuhause"):
            present = True
        elif present is None:
            present = False
    light_on = None
    for state in states:
        eid = str(state.get("entity_id") or "")
        value = str(state.get("state") or "").lower()
        if light_entities:
            if eid not in light_entities:
                continue
        elif not eid.startswith("light."):
            continue
        if value == "on":
            light_on = True
            break
        light_on = False if light_on is None else light_on
    dark = (light_on is False) if light_on is not None else None
    summary = "Home Assistant aktiv"
    if present is True:
        summary = "Anwesenheit erkannt"
    elif present is False:
        summary = "Niemand zu Hause"
    if dark is True:
        summary += " · dunkel"
    elif light_on is True:
        summary += " · Licht an"
    if weather_txt:
        summary += " · Wetter " + weather_txt
    return {"enabled": True, "connected": True,
            "weather": weather_txt,
            "presence": "present" if present else ("away" if present is False else "unknown"),
            "dark": dark, "light_on": light_on, "summary": summary}


class LivingController:
    """Per-session autonomous controller; one source of truth for plan/action state."""

    def __init__(self, device_id: str = "") -> None:
        self.device_id = device_id
        cfg = config.load_config()
        lc = living_config(cfg)
        self.mode = lc["mode"]
        self.music = lc["music"]
        self.avatar = _norm_avatar(cfg.get("active_avatar"))
        self.avatar_locked = False
        self.history: list[str] = []
        self.current: dict | None = None
        self.companion_current: dict | None = None
        self.companion_history: list[str] = []
        self.resident_currents: dict[str, dict] = {}
        self.resident_history: dict[str, list[str]] = {}
        self._companion_avatar = "" 
        self.manual_until = 0.0
        self.interaction_until = 0.0
        self.seq = 0
        self.last_tick = 0.0
        self.ha_context: dict = {"enabled": False, "connected": False, "presence": "unknown", "summary": "Home Assistant nicht aktiv"}
        self._plan_cache: tuple[str, str, list[dict]] | None = None
        self.social_plan: dict | None = None
        self.recent_pairs: list[str] = []
        self.recent_modes: list[str] = []
        self.last_scene: str = ""
        self.last_scene_switch_at: float = 0.0
        self._hist_doc: dict = load_living_history()
        try:
            hdoc0 = self._hist_doc
            h_av = [str(e.get("id")) for e in _history_entries_for(hdoc0, self.avatar) if e.get("id")]
            if h_av:
                self.history = h_av[-30:]
            h_comp = _history_entries_for(hdoc0, lc.get("companion") or "")
            if h_comp:
                self.companion_history = [str(e.get("id")) for e in h_comp[-30:] if e.get("id")]
        except Exception:
            pass
        try:
            st0 = apartment.load_state()
            if st0:
                av0 = _norm_avatar(cfg.get("active_avatar"))
                h0 = ((st0.get("history") or {}).get(av0) or {}).get("activities") or []
                if h0:
                    self.history = [str(x) for x in h0[-12:]]
        except Exception:
            pass

    def _plan(self, now: datetime | None = None) -> list[dict]:
        cfg = config.load_config()
        now = now or datetime.now()
        custom = living_config(cfg)["schedules"].get(self.avatar)
        sig = json.dumps(custom, sort_keys=True, ensure_ascii=False)
        key = (self.avatar, now.strftime("%Y-%m-%d"), sig)
        if getattr(self, "_plan_cache_sig", None) == (key[0], key[1], key[2]):
            return self._plan_cache_plan
        plan = day_plan(self.avatar, cfg, now)
        self._plan_cache_sig = (key[0], key[1], key[2])
        self._plan_cache_plan = plan
        return plan

    def sync_from_config(self) -> None:
        cfg = config.load_config()
        lc = living_config(cfg)
        prev_mode, prev_music = self.mode, self.music
        self.mode = lc["mode"]
        self.music = lc["music"]
        if self.music != prev_music and self.mode == "living":
            self.current = None
        if self.mode == "manual":
            self.current = None
        elif prev_mode != "living" and self.mode == "living":
            self.manual_until = 0.0
            self.interaction_until = 0.0
            if prev_mode == "manual":
                self.current = None
        self.refresh_avatar()

    def refresh_avatar(self) -> str:
        if self.avatar_locked:
            return self.avatar
        cfg = config.load_config()
        new_avatar = _norm_avatar(cfg.get("active_avatar"))
        if new_avatar != self.avatar:
            self.avatar = new_avatar
            self._hist_doc = load_living_history()
            self.history = [str(e.get("id")) for e in _history_entries_for(self._hist_doc, new_avatar) if e.get("id")][-30:]
            self.current = None
            self.companion_current = None
            self.resident_currents = {}
            self.resident_history = {}
            self._plan_cache = None
        lc_now = living_config(cfg)
        comp = lc_now.get("companion") or ""
        comps = [x for x in (lc_now.get("companions") or ([comp] if comp else []))
                 if x and x != self.avatar and x != comp]
        if comp != self._companion_avatar or comps != getattr(self, "_extra_avatars", []):
            if comp != self._companion_avatar:
                self.companion_current = None
                self.companion_history = [str(e.get("id")) for e in _history_entries_for(self._hist_doc, comp) if e.get("id")][-30:]
            self._companion_avatar = comp
            self._extra_avatars = comps
            keep = {}
            for av in comps:
                if av in self.resident_currents:
                    keep[av] = self.resident_currents[av]
                else:
                    keep[av] = self.resident_currents.get(av)
            self.resident_currents = {av: v for av, v in keep.items() if v}
            for av in comps:
                if av not in self.resident_history:
                    self.resident_history[av] = [str(e.get("id")) for e in _history_entries_for(self._hist_doc, av) if e.get("id")][-30:]
        return self.avatar

    def snapshot(self, now: float | None = None) -> dict:
        cfg = config.load_config()
        lc = living_config(cfg)
        now = float(now if now is not None else time.time())
        dt = datetime.fromtimestamp(now)
        plan = self._plan(dt)
        block = current_block(plan, dt)
        nxt = next_block(plan, dt)
        prof = profile_for(self.avatar, cfg)
        custom_playlist = lc["playlists"].get(self.avatar) or []
        return {
            "mode": self.mode, "music": self.music, "avatar": self.avatar,
            "phase": block.get("phase"), "phase_label": block.get("label"),
            "block": {k: block.get(k) for k in ("phase", "label", "start", "end", "scene", "outfit", "custom")},
            "next": ({"phase": nxt.get("phase"), "label": nxt.get("label"), "start": nxt.get("start")} if nxt else None),
            "current": dict(self.current) if self.current else None,
            "plan": [{k: b.get(k) for k in ("phase", "label", "start", "end", "scene", "outfit", "custom")} for b in plan],
            "playlist": list(custom_playlist),
            "music_playlist": list(lc["playlists"].get(f"{self.avatar}:music") or lc["playlists"].get("music") or DEFAULT_MUSIC_PLAYLIST),
            "companion": lc.get("companion") or "",
            "companions": self.companion_snapshots(dt, cfg),
            "companion_current": dict(self.companion_current) if self.companion_current else None,
            "residents": [dict(v) for v in self.resident_currents.values() if v],
            "resident_currents": {av: dict(v) for av, v in self.resident_currents.items() if v},
            "pair_count": pair_catalog()["count"],
            "ha": dict(self.ha_context),
            "history": self.history[-12:],
            "profile": {"chronotype": prof.get("chronotype"), "energy": prof.get("energy"),
                        "sociability": prof.get("sociability"), "favorite_activity": prof.get("favorite_activity")},
            "bpm": int(lc.get("music_bpm") or prof.get("music_bpm") or 104),
            "social_plan": dict(self.social_plan) if self.social_plan else None,
            "recent_modes": self.recent_modes[-8:],
            "recent_pairs": self.recent_pairs[-8:],
            "apartment": apartment.public_state(now),
            "updated_at": now, "seq": self.seq,
        }

    def _attach_world(self, action: dict, cfg: dict, now: float, primary_unchanged: bool = False) -> dict:
        if not action:
            return action
        try:
            comp = living_config(cfg).get("companion") or ""
            action["world"] = apartment.apply_action(action, self.avatar, comp, now=now,
                                                      primary_unchanged=primary_unchanged)
            try:
                memory_mod.note_living_action(action, self.avatar, comp, now=now,
                                              persist=not bool(getattr(self, "private_mode", False)))
            except Exception:
                pass
        except Exception:
            pass
        return action

    def companion_snapshots(self, now: datetime | None = None, cfg: dict | None = None) -> list[dict]:
        cfg = cfg or config.load_config()
        now = now or datetime.now()
        lc = living_config(cfg)
        comp = lc.get("companion") or ""
        out = []
        ids = [comp] if comp and _norm_avatar(comp) != self.avatar else []
        # Keep the state useful even without a configured companion: list today's
        # current block for all registered 3D avatars (independent conversations/plans).
        all_ids = [aid for aid in DEFAULT_LIVING_PROFILES if aid != "jannik_schumann"]
        for aid in dict.fromkeys(ids + all_ids):
            plan = day_plan(aid, cfg, now)
            block = current_block(plan, now)
            prof = profile_for(aid, cfg)
            out.append({
                "id": aid, "name": ((cfg.get("avatar_personas") or {}).get(aid) or {}).get("name", aid),
                "phase": block.get("phase"), "phase_label": block.get("label"),
                "scene": block.get("scene"), "favorite_activity": prof.get("favorite_activity"),
                "shared": bool(comp and _norm_avatar(aid) == _norm_avatar(comp)),
            })
        return out

    def set_mode(self, mode: str, music: bool | None = None, now: float | None = None) -> None:
        if mode not in LIVING_MODES:
            raise ValueError(f"Unbekannter Living-Mode: {mode}")
        now = float(now if now is not None else time.time())
        previous = self.mode
        self.mode = mode
        if music is not None:
            self.music = bool(music)
        if mode == "manual":
            self.current = None
        elif mode == "paused":
            self.interaction_until = max(self.interaction_until, now + 0.1)
        elif previous != "living":
            # Resume/start immediately; keep a still-running current action only when resuming.
            if previous == "manual":
                self.current = None
            self.manual_until = 0.0
            self.interaction_until = 0.0
        if mode != "living" and previous == "living":
            self.current = None if mode == "manual" else self.current
        self.seq += 1

    def set_music(self, enabled: bool, now: float | None = None) -> None:
        self.music = bool(enabled)
        if self.mode == "living":
            self.current = None
        self.seq += 1

    def set_avatar(self, avatar: str | None) -> None:
        if not avatar:
            return
        aid = _norm_avatar(avatar)
        self.avatar_locked = True
        if aid != self.avatar:
            self.avatar = aid
            self.history = []
            self.current = None
            self._plan_cache = None
            self.seq += 1

    def note_manual(self, now: float | None = None, activity: str | None = None) -> None:
        now = float(now if now is not None else time.time())
        cfg = config.load_config()
        lc = living_config(cfg)
        self.manual_until = max(self.manual_until, now + lc["interaction_resume_s"])
        if activity:
            self.history.append(str(activity))
            self.history = self.history[-30:]
        self.seq += 1

    def note_interaction(self, now: float | None = None, seconds: float | None = None) -> None:
        now = float(now if now is not None else time.time())
        lc = living_config(config.load_config())
        delay = float(seconds if seconds is not None else lc["interaction_resume_s"])
        self.interaction_until = max(self.interaction_until, now + max(2.0, delay))

    async def refresh_ha(self) -> dict:
        self.ha_context = await home_context()
        return dict(self.ha_context)

    def tick(self, now: float | None = None, *, busy: bool = False, private: bool = False,
             force: bool = False) -> dict | None:
        now = float(now if now is not None else time.time())
        cfg = config.load_config()
        lc = living_config(cfg)
        self.refresh_avatar()
        if self.mode != "living":
            return None
        if busy:
            return None
        if now < self.manual_until or now < self.interaction_until:
            return None
        dt = datetime.fromtimestamp(now)
        plan = self._plan(dt)
        block = current_block(plan, dt)
        prof = profile_for(self.avatar, cfg)
        cur = self.current
        comp_raw = lc.get("companion") or ""
        comp = _norm_avatar(comp_raw) if comp_raw and _norm_avatar(comp_raw) != self.avatar else ""
        ccur = self.companion_current
        plan_meta = self.social_plan if isinstance(self.social_plan, dict) and (now - float(self.social_plan.get("ts") or 0)) <= 900 else None
        social_mode = str((plan_meta or {}).get("mode") or "")
        social_focus = str((plan_meta or {}).get("focus") or "")
        primary_due = force or not cur or now >= float(cur.get("ends_at") or 0) or cur.get("phase") != block.get("phase")
        comp_due = bool(comp) and (not ccur or ccur.get("avatar") != comp or now >= float(ccur.get("ends_at") or 0))
        configured_extras = [a for a in (lc.get("companions") or ([comp] if comp else []))
                             if a and a != self.avatar and a != comp]
        extras_due = False
        for _av in configured_extras:
            _cur_av = self.resident_currents.get(_av)
            if not _cur_av or now >= float(_cur_av.get("ends_at") or 0):
                extras_due = True
                break
        if not primary_due and not comp_due and not extras_due:
            return None
        _seed = int(now * 1000) ^ sum(ord(c) for c in self.avatar) ^ (self.seq * 7919)
        if comp:
            _seed ^= sum(ord(c) for c in comp) * 31
        for _av in configured_extras:
            _seed ^= sum(ord(c) for c in _av) * 53
        rng = random.Random(_seed)
        phase = "music" if self.music else block.get("phase", "leisure")
        comp_plan = day_plan(comp, cfg, dt) if comp else []
        comp_block = current_block(comp_plan, dt) if comp_plan else block
        comp_prof = profile_for(comp, cfg) if comp else prof
        catalog = dict(_public_catalog())
        catalog[WC_ACTIVITY["id"]] = dict(WC_ACTIVITY)
        self._hist_doc = load_living_history()
        entries_primary = _history_entries_for(self._hist_doc, self.avatar)
        entries_comp_hist = _history_entries_for(self._hist_doc, comp) if comp else []
        # Merge in-memory history (e.g. first tick before a restart) if the file is empty.
        if not entries_primary and self.history:
            for hid in self.history[-12:]:
                ent = catalog.get(hid) or {}
                entries_primary.append({"id": hid, "clip": ent.get("clip") or hid,
                                        "family": activity_family(hid, str(ent.get("clip") or hid), str(ent.get("scene") or ""), str(ent.get("category") or "")),
                                        "scene": ent.get("scene") or "", "shared": False})
        prev_entry = entries_primary[-1] if entries_primary else {}
        prev_shared = bool(prev_entry.get("shared"))

        def outfit_for(act: dict, blk: dict, av: str, is_comp: bool) -> str:
            if self.music:
                base = "alltag"
            else:
                base = blk.get("outfit") or "alltag"
            eff = act.get("effect") or ""
            if (blk.get("phase") == "sport" or act.get("category") == "fitness"
                    or act.get("scene") == "fitness"):
                base = "sport"
            if (blk.get("phase") == "wellness" or act.get("scene") in ("bathroom", "sauna")
                    or eff in ("run", "hair", "soap", "rinse", "bath", "shave", "care", "sauna", "aufguss")):
                base = "basis"
            return base

        def make_companion_payload(act: dict, blk: dict, *, pair: dict | None = None, role: dict | None = None,
                                   placement: str = "parallel", shared: bool = False, hold_s: float | None = None,
                                   offset_sleep: bool = False, primary_activity: str = "",
                                   sync_started_at: float | None = None, scene_override: str = "",
                                   actor_avatar: str | None = None, actor_prof: dict | None = None) -> dict:
            av_this = _norm_avatar(actor_avatar or comp)
            prof_this = actor_prof or comp_prof
            clip = (role or {}).get("clip") or act.get("clip") or act["id"]
            name = (role or {}).get("name") or act.get("name") or act["id"]
            act_id = (role or {}).get("activity") or act["id"]
            duration = float((role or {}).get("duration") or act.get("duration") or 8.0)
            if hold_s is None:
                if pair:
                    hold_s = max(360.0, min(1200.0, max(float(pair["roles"]["a"].get("duration") or 8.0),
                                                     float(pair["roles"]["b"].get("duration") or 8.0)) * 40.0))
                else:
                    hold_s = _hold_seconds(act, blk, prof_this, self.music)
            scene = pair.get("scene") if pair else (scene_override or act.get("scene") or blk.get("scene") or "living")
            eff = act.get("effect") or ""
            if scene == "fitness":
                eff = eff or "workout"
            persona = ((cfg.get("avatar_personas") or {}).get(av_this) or {}).get("name", av_this)
            req_outfit = (role or {}).get("required_outfit") or act.get("required_outfit") or ""
            if scene == "sauna":
                req_outfit = "basis"
            payload = {
                "avatar": av_this, "name": persona,
                "id": act_id, "activity": primary_activity if shared else act_id,
                "clip": clip, "activity_name": name,
                "role": (role or {}).get("role") or ("resident" if actor_avatar else "act"),
                "duration": duration, "hold_s": round(float(hold_s), 2),
                "scene": scene, "effect": eff,
                "outfit": req_outfit or outfit_for(act, blk, av_this, True),
                **({"required_outfit": req_outfit} if req_outfit else {}),
                "placement": placement, "pair_id": pair["id"] if pair else "",
                "pair_kind": pair.get("kind") if pair else "",
                "tuning": pair.get("tuning") if pair else None,
                "shared": bool(shared), "sync": pair.get("sync", "start") if pair else "start",
                "gaze": bool(pair.get("gaze", True)) if pair else True,
                "emotion": _emotion_for(blk.get("phase", "leisure"), prof_this),
                "started_at": float(sync_started_at if sync_started_at is not None else now),
                "ends_at": float(sync_started_at if sync_started_at is not None else now) + float(hold_s),
                "sync_started_at": float(sync_started_at if sync_started_at is not None else now),
                "offset_sleep": bool(offset_sleep), "private_safe": True,
            }
            pvars = variant_payloads({"id": act_id, **act}, catalog, False,
                                     limit=6 if scene != "bathroom" else 4)
            if len(pvars) > 1:
                payload["variants"] = pvars
                payload["session_group"] = activity_session_group({"id": act_id, **act})
            return payload

        def store_companion(payload: dict) -> None:
            self.companion_current = {k: payload.get(k) for k in (
                "avatar", "id", "clip", "activity_name", "role", "scene", "effect", "outfit", "placement",
                "pair_id", "pair_kind", "tuning", "shared", "sync", "gaze", "started_at", "ends_at", "offset_sleep",
                "sync_started_at", "variants", "session_group",
                "activity", "name", "duration", "hold_s")}
            if not self.companion_current.get("variants"):
                self.companion_current.pop("variants", None)
            self.companion_history.append(payload.get("id") or "")
            self.companion_history = self.companion_history[-30:]

        def station_conflicts(act_a: dict | str, scene_a: str, act_b: dict | str, scene_b: str) -> bool:
            try:
                room_a = apartment.room_for_scene(scene_a or "living")
                room_b = apartment.room_for_scene(scene_b or "living")
                if not room_a or room_a != room_b:
                    return False
                def _parts(x):
                    if isinstance(x, dict):
                        return str(x.get("id") or ""), str(x.get("clip") or x.get("id") or "")
                    return str(x or ""), str(x or "")
                aid_a, clip_a = _parts(act_a)
                aid_b, clip_b = _parts(act_b)
                sa = activity_station_slot(aid_a, clip_a, room_a)
                sb = activity_station_slot(aid_b, clip_b, room_b)
                return bool(sa and sb and sa == sb)
            except Exception:
                return False

        def safe_shared_activity(exclude: set[str] | None = None) -> dict | None:
            ex = set(exclude or set())
            for sid in _SAFE_SHARED_IDS:
                if sid in catalog and sid not in ex:
                    return dict(catalog[sid])
            return None

        extra_avatars = [a for a in (lc.get("companions") or ([comp] if comp else []))
                         if a and a != self.avatar and a != comp]

        def extra_history(av: str) -> list[str]:
            raw = self.resident_history.get(av)
            if raw is None:
                raw = [str(e.get("id")) for e in _history_entries_for(self._hist_doc, av) if e.get("id")]
                self.resident_history[av] = raw[-30:]
            return list(raw)

        def store_resident(av: str, payload: dict) -> None:
            av = _norm_avatar(av)
            self.resident_currents[av] = {k: payload.get(k) for k in (
                "avatar", "id", "clip", "activity_name", "role", "scene", "effect", "outfit", "placement",
                "pair_id", "pair_kind", "tuning", "shared", "sync", "gaze", "started_at", "ends_at", "offset_sleep",
                "sync_started_at", "variants", "session_group", "activity", "name", "duration", "hold_s")}
            if not self.resident_currents[av].get("variants"):
                self.resident_currents[av].pop("variants", None)
            hist = extra_history(av)
            hist.append(payload.get("id") or "")
            self.resident_history[av] = hist[-30:]

        def plan_extras(primary_scene: str, primary_activity_id: str, companion_payload: dict | None,
                        all_extra_avatars: list[str] | None = None) -> list[dict]:
            """Plan independent activities for all additional residents.

            Extras never reuse primary/companion scene anchors while a resident
            is already seated/lying there, which prevents implausible multiple
            occupancy of single chairs/beds/tubs.  Unchanged residents are
            returned with ``unchanged=True`` so their original timer/route stays
            untouched while the world state stays complete.
            """
            if not extra_avatars:
                return []
            occupied_rooms = {apartment.room_for_scene(primary_scene): True}
            if companion_payload and companion_payload.get("scene"):
                occupied_rooms[apartment.room_for_scene(str(companion_payload.get("scene")))] = True
            used_ids = {str(primary_activity_id or "")}
            if companion_payload and companion_payload.get("id"):
                used_ids.add(str(companion_payload.get("id")))
            out = []
            for av in extra_avatars:
                av = _norm_avatar(av)
                if av in (self.avatar, comp):
                    continue
                cur_av = self.resident_currents.get(av)
                av_plan = day_plan(av, cfg, dt)
                av_blk = current_block(av_plan, dt)
                due = bool(force or not cur_av or now >= float(cur_av.get("ends_at") or 0))
                if not due:
                    payload = dict(cur_av)
                    payload["unchanged"] = True
                    out.append(payload)
                    continue
                av_prof = profile_for(av, cfg)
                hist = extra_history(av)
                hist_entries = _history_entries_for(self._hist_doc, av)
                exclude = set(used_ids)
                # Candidate rooms ordered by profile/habit, avoiding rooms with an
                # already active other resident unless no alternative activity exists.
                rooms = list(PHASE_ROOMS.get(av_blk.get("phase", "leisure"), tuple(apartment.ROOM_ORDER)))
                bias = _room_bias_for(av, cfg)
                preferred = choose_companion_room(av, av_blk, cfg, primary_scene, rng)
                order = [preferred] + sorted([r for r in rooms if r != preferred],
                                             key=lambda r: (-(float(bias.get(r, 0.6)) * (0.35 if r in occupied_rooms else 1.0)), r))
                cact = None; croom = ""
                for room in order:
                    if room in occupied_rooms and room in ("bathroom", "bedroom", "study", "sauna"):
                        continue
                    try:
                        cact = choose_room_activity(av, av_blk, cfg, dt, room, history=hist,
                                                    exclude=exclude, rng=rng, history_entries=hist_entries)
                    except Exception:
                        cact = None
                    if cact and (room not in occupied_rooms or cact.get("category") not in ("sitzen", "liegen", "wellness", "bad")):
                        croom = room
                        break
                    cact = None
                if cact is None:
                    # Never drop a resident: fall back to a safe standing activity in a free room.
                    for room in rooms:
                        if room in occupied_rooms:
                            continue
                        pool = [x for x in ("stand", "relaxed", "weight_shift", "breath", "think", "talk", "listen")
                                if x in catalog and x not in exclude]
                        if pool:
                            cact = catalog[rng.choice(pool)]
                            croom = apartment.room_for_scene(str(cact.get("scene") or "living"))
                            break
                if cact is None:
                    if cur_av:
                        payload = dict(cur_av); payload["unchanged"] = True
                        out.append(payload)
                    continue
                cscene = str(cact.get("scene") or apartment.scene_for_room(croom) or "living")
                payload = make_companion_payload(cact, av_blk, placement="parallel",
                                                 primary_activity=str(primary_activity_id or ""),
                                                 scene_override=cscene, hold_s=_hold_seconds(cact, av_blk, av_prof, False),
                                                 actor_avatar=av, actor_prof=av_prof)
                payload["changed"] = True
                store_resident(av, payload)
                hist.append(str(payload.get("id") or ""))
                self.resident_history[av] = hist[-30:]
                try:
                    _append_history_entry(self._hist_doc, av, cact, scene=cscene,
                                          hold_s=float(payload.get("hold_s") or 0), now=now)
                except Exception:
                    pass
                used_ids.add(str(payload.get("id") or ""))
                occupied_rooms[apartment.room_for_scene(cscene)] = True
                out.append(dict(payload))
            try:
                save_living_history(self._hist_doc)
            except Exception:
                pass
            return out

        def build_primary_action(activity: dict, scene: str, effect: str, outfit: str, hold_s: float,
                                 *, shared: bool, pair: dict | None = None, source: str | None = None,
                                 companion_payload: dict | None = None, primary_unchanged: bool = False) -> dict:
            self.seq += 1
            if primary_unchanged and cur:
                action = dict(cur)
                action.update({"type": "living_action", "seq": self.seq, "primary_unchanged": True,
                               "avatar": self.avatar, "hold_s": round(max(0.1, float(cur.get("ends_at", now)) - now), 2),
                               "started_at": cur.get("started_at", now), "ends_at": cur.get("ends_at", now)})
                action["companion"] = companion_payload
                action["shared"] = bool(cur.get("shared"))
                action["shared_with"] = cur.get("shared_with", "")
                return action
            if scene == "sauna" or activity.get("required_outfit") == "basis":
                outfit = "basis"
            action = {
                "type": "living_action", "seq": self.seq,
                "source": source or ("music" if self.music else ("shared" if shared else "schedule")),
                "id": activity["id"], "clip": activity.get("clip") or activity["id"], "name": activity.get("name"),
                "duration": float(activity.get("duration") or 8.0), "hold_s": round(hold_s, 2),
                "scene": scene, "effect": effect, "outfit": outfit,
                **({"required_outfit": "basis"} if (scene == "sauna" or activity.get("required_outfit") == "basis"
                    or (pair and ((pair.get("roles", {}).get("a") or {}).get("required_outfit") == "basis"))) else {}),
                "phase": phase, "phase_label": "Musikmodus" if self.music else block.get("label", phase),
                "started_at": now, "ends_at": now + hold_s,
                "sync_started_at": now,
                "emotion": _emotion_for(phase, prof),
                "shared": bool(shared), "shared_with": (comp if shared else ""),
                "music": self.music, "bpm": int(lc.get("music_bpm") or prof.get("music_bpm") or 104),
                "avatar": self.avatar, "ha": dict(self.ha_context),
                "private_safe": True,
                "pair_id": pair["id"] if pair else "",
                "placement": (pair or {}).get("placement", "parallel"),
                "social_mode": social_mode,
                "social_focus": social_focus,
                "social_source": "social" if plan_meta else "schedule",
            }
            if companion_payload:
                action["companion"] = companion_payload
            if not shared and not self.music:
                pvars = variant_payloads(activity, catalog, False,
                                         limit=6 if scene != "bathroom" else 4)
                if len(pvars) > 1:
                    action["variants"] = pvars
                    action["session_group"] = activity_session_group(activity)
            elif self.music:
                pl = lc["playlists"].get(f"{self.avatar}:music") or lc["playlists"].get("music")
                pvars = variant_payloads(activity, catalog, True, playlist=pl, limit=6)
                if len(pvars) > 1:
                    action["variants"] = pvars
                    action["session_group"] = "music"
            return action

        # Companion/extra-resident update while the primary action is still running.
        if not primary_due:
            if not cur:
                return None
            scene = (cur or {}).get("scene") or block.get("scene") or "living"
            excl = {cur.get("id")} if cur else set()
            comp_scene = scene
            cact = None
            payload = None
            changed_comp = False
            if comp_due and comp:
                if scene == "bathroom" or phase == "wellness":
                    cact = choose_scene_activity(comp, comp_block, cfg, dt, scene,
                                                 history=self.companion_history, exclude=excl, rng=rng,
                                                 history_entries=entries_comp_hist)
                else:
                    croom = choose_companion_room(comp, comp_block, cfg, scene, rng)
                    cact = choose_room_activity(comp, comp_block, cfg, dt, croom,
                                                history=self.companion_history, exclude=excl, rng=rng,
                                                history_entries=entries_comp_hist)
                    comp_scene = (cact.get("scene") if cact else "") or apartment.scene_for_room(croom)
                if cact is not None and station_conflicts(cur or {}, scene, cact, comp_scene):
                    alt = safe_shared_activity({str(cact.get("id") or "")})
                    if alt is not None:
                        cact = alt
                        comp_scene = scene
                if cact is not None:
                    payload = make_companion_payload(cact, comp_block, placement="parallel",
                                                     primary_activity=(cur or {}).get("id", ""),
                                                     scene_override=comp_scene,
                                                     hold_s=_hold_seconds(cact, comp_block, comp_prof, False))
                    store_companion(payload)
                    try:
                        _append_history_entry(self._hist_doc, comp, cact, scene=payload.get("scene") or "",
                                              hold_s=float(payload.get("hold_s") or 0), now=now)
                        save_living_history(self._hist_doc)
                    except Exception:
                        pass
                    changed_comp = True
            extras_list = plan_extras(scene, str(cur.get("id") or ""), payload or self.companion_current)
            changed_extras = any(not x.get("unchanged") for x in extras_list)
            if not changed_comp and not changed_extras:
                return None
            action = build_primary_action(catalog.get((cur or {}).get("id"), cact or {}), scene,
                                          (cur or {}).get("effect", ""), (cur or {}).get("outfit", "alltag"),
                                          max(0.1, float((cur or {}).get("ends_at", now)) - now),
                                          shared=False, companion_payload=payload, primary_unchanged=True)
            if not changed_comp and self.companion_current is not None:
                action["companion"] = dict(self.companion_current)
                action["companion_unchanged"] = True
            if extras_list:
                action["residents"] = extras_list
            return self._attach_world(action, cfg, now, primary_unchanged=True)

        # Primary due: choose primary activity and coordinated companion plan.
        # A fresh social-life plan decides between shared activity, parallel/individual
        # time, deliberate withdrawal and genuine rest.  Without a plan (legacy/direct
        # controller use) the balanced personality-weighted behaviour stays available.
        wellness_step = ""
        if phase == "wellness" and not self.music:
            if cur and cur.get("phase") == phase and cur.get("wellness_step") in ("sauna", "cooling", "rest"):
                wellness_step = {"sauna": "cooling", "cooling": "rest", "rest": "sauna"}.get(cur.get("wellness_step"), "sauna")
            else:
                wellness_step = "sauna"
        quiet_all = [i for i in PHASE_POOLS.get("quiet", []) if i in catalog]
        pref_scene_q = (cur or {}).get("scene") or block.get("scene") or ""
        quiet_scene_same = [i for i in quiet_all if catalog[i].get("scene") == pref_scene_q]
        quiet_same = quiet_scene_same or [i for i in quiet_all if catalog[i].get("scene") != "studio"] or quiet_all
        pool_override = quiet_same if (plan_meta and social_mode in ("rest", "withdraw")) else None
        if plan_meta and social_mode in ("rest", "withdraw") and pref_scene_q and not quiet_scene_same:
            same_scene = [i for i in catalog if catalog[i].get("scene") == pref_scene_q]
            if same_scene:
                pool_override = same_scene
        pref_scene_now = block.get("scene") or "living" if (not cur or cur.get("phase") != block.get("phase")) else ((cur or {}).get("scene") or block.get("scene") or "living")
        routine = []
        away = (lc.get("ha_react") and self.ha_context.get("enabled")
                and self.ha_context.get("connected") and self.ha_context.get("presence") == "away")
        if (not self.music and not away and not block.get("custom") and not lc["playlists"].get(self.avatar)
                and not pool_override and social_mode not in ("shared", "together")):
            routine = _routine_candidates(phase, cur, catalog, self.history, bool(comp))
        if routine == ["wc_use"]:
            chosen = dict(WC_ACTIVITY)
        elif routine:
            chosen, _legacy_shared = choose_activity(
                self.avatar, block, cfg, dt, history=self.history, music=False, rng=rng,
                force_shared=False, pool_override=routine, history_entries=entries_primary)
        elif phase == "wellness" and not self.music:
            if wellness_step == "cooling":
                chosen = catalog.get("w70_cool_down") or catalog.get("bad_shower")
            else:
                wpool = WELLNESS_SAUNA_POOL if wellness_step == "sauna" else WELLNESS_REST_POOL
                wpool = [i for i in wpool if i in catalog]
                chosen, _legacy_shared = choose_activity(
                    self.avatar, block, cfg, dt, history=self.history, music=False,
                    ha=self.ha_context, companion=(comp or None), rng=rng,
                    force_shared=False, pool_override=wpool, preferred_scene="sauna",
                    history_entries=entries_primary)
        else:
            chosen, _legacy_shared = choose_activity(
                self.avatar, block, cfg, dt, history=self.history, music=self.music,
                ha=self.ha_context, companion=(comp or None), rng=rng,
                force_shared=False if plan_meta else None, pool_override=pool_override,
                preferred_scene=pref_scene_now, history_entries=entries_primary)
        # Keep both actors visible in Living Mode: avoid shower clips that hide the companion.
        shower_ids = {"bad_shower"}
        # Only actual shower effects hide the companion (avatar3d.client showerOn).
        # Bathing/care/brush keep both avatars visible in the bathroom.
        shower_effects = {"run", "soap", "rinse", "hair"}
        if (comp and not (phase == "wellness" and wellness_step == "cooling")
                and (chosen.get("id") in shower_ids or (chosen.get("effect") or "") in shower_effects)):
            pool = [catalog[i] for i in PHASE_POOLS.get(block.get("phase", "hygiene"), [])
                    if i in catalog and _everyday(catalog[i]) and i not in shower_ids and (catalog[i].get("effect") or "") not in shower_effects]
            if pool:
                scored = [(_score_activity(a, block, prof, self.avatar, self.history, dt, self.music), a) for a in pool]
                chosen = max(scored, key=lambda x: x[0])[1]
        shared = False
        pair = None
        keep_sleep_comp = bool(comp and ccur and now < float(ccur.get("ends_at") or 0)
                               and ccur.get("offset_sleep") and phase == "sleep"
                               and ccur.get("scene") == "bedroom" and not force)
        if comp and not routine and not keep_sleep_comp and not (phase == "wellness" and wellness_step in ("cooling", "rest")):
            comp_phase = comp_block.get("phase", "leisure")
            asleep_mismatch = ((block.get("phase") == "sleep" and comp_phase not in ("sleep", "wakeup", "wind_down"))
                               or (comp_phase == "sleep" and block.get("phase") not in ("sleep", "wakeup", "wind_down")))
            pref_scene = (cur or {}).get("scene") or ""
            if not asleep_mismatch:
                scene_pref = ("sauna" if phase == "wellness" else (pref_scene or block.get("scene") or "living"))
                if self.music:
                    pair = choose_pair_for("music", True, rng, preferred_scene=scene_pref,
                                           exclude_ids=set(self.recent_pairs[-4:]))
                elif plan_meta:
                    if social_mode == "shared":
                        pair = choose_pair_for_focus(phase, False, rng, preferred_scene=scene_pref,
                                                     focus=social_focus, exclude_ids=set(self.recent_pairs[-5:]))
                        if not pair:
                            pair = choose_pair_for(phase, False, rng, preferred_scene=scene_pref,
                                                   exclude_ids=set(self.recent_pairs[-5:]))
                    else:
                        pair = None
                else:
                    prob = {"calm": 0.30, "balanced": 0.48, "lively": 0.58}.get(lc.get("social_activity"), 0.48)
                    if rng.random() < prob:
                        pair = choose_pair_for(phase, self.music, rng, preferred_scene=scene_pref,
                                               exclude_ids=set(self.recent_pairs[-4:]))
                if pair and phase in ("sleep", "wakeup", "wind_down") and comp_phase not in ("sleep", "wakeup", "wind_down"):
                    pair = None
                if pair and pair.get("scene") != scene_pref and not plan_meta:
                    # Schedule-driven Living Mode keeps the room stable; shared plans
                    # may deliberately move to the pair scene.
                    pair = None
                if pair:
                    shared = True
        if pair:
            role_a = pair["roles"]["a"]
            role_b = pair["roles"]["b"]
            activity = catalog.get(role_a["activity"]) or {
                "id": role_a["activity"], "clip": role_a["clip"], "name": role_a["name"],
                "duration": role_a["duration"], "scene": pair["scene"], "category": pair.get("kind", "dialog")}
            comp_activity = catalog.get(role_b["activity"]) or {
                "id": role_b["activity"], "clip": role_b["clip"], "name": role_b["name"],
                "duration": role_b["duration"], "scene": pair["scene"], "category": pair.get("kind", "dialog")}
            scene = pair.get("scene") or activity.get("scene") or block.get("scene") or "living"
            effect = activity.get("effect") or ("workout" if scene == "fitness" else "")
            if scene == "fitness":
                effect = effect or "workout"
            # Shared sessions run for minutes like real conversations/meals; short
            # pair clips loop/vary inside the coherent session.
            base_pair = max(float(role_a.get("duration") or 8.0), float(role_b.get("duration") or 8.0))
            hold_s = max(360.0, min(1500.0, 420.0 + base_pair * 36.0))
            offset_sleep = False  # shared pairs always start and finish on the same time base
            if phase == "wellness":
                if wellness_step == "cooling":
                    hold_s = max(180.0, min(420.0, hold_s * 0.45))
                elif wellness_step == "rest":
                    hold_s = max(480.0, min(1500.0, hold_s * 1.10))
                else:
                    hold_s = max(420.0, min(1200.0, hold_s * 0.85))
            comp_hold = hold_s
            comp_payload = make_companion_payload(comp_activity, comp_block, pair=pair, role=role_b,
                                                  placement=pair.get("placement", "parallel"), shared=True,
                                                  hold_s=comp_hold, offset_sleep=offset_sleep,
                                                  primary_activity=activity["id"],
                                                  sync_started_at=now)
            # Use the pair's primary clip even if the catalog lookup differs.
            activity = dict(activity)
            activity["clip"] = role_a["clip"]
            if not activity.get("name"):
                activity["name"] = role_a["name"]
            outfit = (role_a.get("required_outfit") or activity.get("required_outfit")
                      or outfit_for(activity, block, self.avatar, False))
            store_companion(comp_payload)
            action = build_primary_action(activity, scene, effect, outfit, hold_s, shared=True, pair=pair,
                                          companion_payload=comp_payload)
        else:
            activity = chosen
            scene = activity.get("scene") or block.get("scene") or "living"
            effect = activity.get("effect") or ""
            if scene == "fitness":
                effect = effect or "workout"
            hold_s = _hold_seconds(activity, block, prof, self.music)
            if plan_meta and social_mode == "rest":
                hold_s = min(2400.0, hold_s * 1.15)
            elif plan_meta and social_mode == "withdraw":
                hold_s = min(1800.0, hold_s * 1.05)
            # Quiet phases keep their calm longer (still bounded to ~90 min).
            if not self.music and not shared and block.get("phase") in ("relaxation", "quiet", "wind_down"):
                hold_s = min(5400.0, hold_s * 1.12)
            if phase == "wellness":
                if wellness_step == "cooling":
                    hold_s = max(180.0, min(420.0, hold_s * 0.45))
                elif wellness_step == "sauna":
                    hold_s = max(420.0, min(1200.0, hold_s))
                else:
                    hold_s = max(480.0, min(1500.0, hold_s * 1.05))
            outfit = outfit_for(activity, block, self.avatar, False)
            comp_payload = None
            if comp:
                # Keep a still-running offset sleep companion (wakes later) while primary starts the day.
                if (ccur and now < float(ccur.get("ends_at") or 0) and ccur.get("offset_sleep")
                        and ccur.get("scene") == scene and not force):
                    comp_payload = dict(ccur)
                    comp_payload["started_at"] = ccur.get("started_at", now)
                    comp_payload["ends_at"] = ccur.get("ends_at", now)
                    comp_payload["shared"] = False
                    self.companion_current = comp_payload
                elif (ccur and now < float(ccur.get("ends_at") or 0) and not force and not shared
                      and not station_conflicts(activity, scene, ccur, ccur.get("scene") or scene)):
                    # v71: primary changes its activity/room while the companion is still
                    # busy in its own activity – keep the companion exactly where it is,
                    # unless the primary now needs the same furniture/station slot.
                    comp_payload = dict(ccur)
                    comp_payload["shared"] = False
                    comp_payload["started_at"] = float(ccur.get("started_at") or now)
                    comp_payload["ends_at"] = float(ccur.get("ends_at") or now)
                    if comp_payload.get("id"):
                        self.companion_current = comp_payload
                else:
                    cblk = comp_block
                    if plan_meta and social_mode in ("rest", "withdraw") and comp_block.get("phase") not in ("sleep", "wakeup"):
                        cblk = {**comp_block, "phase": "quiet", "label": "Ruhige Zeit"}
                    comp_scene = scene
                    if scene == "bathroom" or phase == "wellness":
                        comp_pool = None
                        if phase == "wellness" and scene == "sauna":
                            comp_pool = WELLNESS_SAUNA_POOL if wellness_step == "sauna" else WELLNESS_REST_POOL
                        cact = choose_scene_activity(comp, cblk, cfg, dt, scene,
                                                     history=self.companion_history, exclude={activity["id"]}, rng=rng,
                                                     pool_override=comp_pool, history_entries=entries_comp_hist)
                    else:
                        croom = choose_companion_room(comp, cblk, cfg, scene, rng)
                        cact = choose_room_activity(comp, cblk, cfg, dt, croom,
                                                    history=self.companion_history, exclude={activity["id"]}, rng=rng,
                                                    history_entries=entries_comp_hist)
                        comp_scene = (cact.get("scene") if cact else "") or apartment.scene_for_room(croom)
                    if cact is None:
                        cact = catalog.get("stand") or activity
                        if comp_scene == "study":
                            comp_scene = "living"
                    if cact is not None and station_conflicts(activity, scene, cact, comp_scene):
                        alt = safe_shared_activity({str(activity.get("id") or "")})
                        if alt is not None:
                            cact = alt
                            comp_scene = scene
                        else:
                            # last resort: different room without the occupied slot
                            for alt_room in apartment.ROOM_ORDER:
                                if alt_room == apartment.room_for_scene(scene):
                                    continue
                                alt = choose_room_activity(comp, comp_block, cfg, dt, alt_room,
                                                           history=self.companion_history,
                                                           exclude={str(activity.get("id") or "")}, rng=rng,
                                                           history_entries=entries_comp_hist)
                                if alt is not None and not station_conflicts(activity, scene, alt, alt.get("scene") or alt_room):
                                    cact = alt
                                    comp_scene = str(alt.get("scene") or apartment.scene_for_room(alt_room))
                                    break
                    comp_payload = make_companion_payload(cact, comp_block, placement="parallel",
                                                          shared=False, primary_activity=activity["id"],
                                                          scene_override=comp_scene,
                                                          hold_s=(hold_s if phase == "wellness" else None))
                    store_companion(comp_payload)
            action = build_primary_action(activity, scene, effect, outfit, hold_s, shared=False,
                                          companion_payload=comp_payload)
        try:
            extras_list = plan_extras(scene, str(action.get("id") or ""), action.get("companion"))
            if extras_list:
                action["residents"] = extras_list
        except Exception as exc:
            log.debug("extra residents planning failed: %s", exc)
        if wellness_step:
            action["wellness_step"] = wellness_step
        if action.get("pair_id"):
            self.recent_pairs.append(action["pair_id"])
            self.recent_pairs = self.recent_pairs[-12:]
        if plan_meta and social_mode == "shared" and not action.get("shared"):
            # No genuine pair fits this room/phase: run independent activities in the
            # same room instead of pretending they are shared.
            action["social_mode"] = "parallel"
            self.social_focus_fallback = True
        mode_tag = "shared" if action.get("shared") else (social_mode or "parallel")
        self.recent_modes.append(mode_tag)
        self.recent_modes = self.recent_modes[-16:]
        scene_now = action.get("scene") or ""
        if scene_now and self.last_scene and scene_now != self.last_scene:
            self.last_scene_switch_at = now
        if scene_now:
            self.last_scene = scene_now
        self.current = {k: action[k] for k in ("id", "clip", "name", "scene", "effect", "outfit", "phase",
                                               "phase_label", "started_at", "ends_at", "shared", "shared_with",
                                               "music", "bpm", "source", "seq", "variants", "session_group",
                                               "wellness_step", "required_outfit") if k in action}
        if action.get("pair_id"):
            self.current["pair_id"] = action["pair_id"]
        if plan_meta:
            self.current["social_mode"] = social_mode
            self.current["social_focus"] = social_focus
            self.social_plan = None
        self.history.append(action["id"])
        self.history = self.history[-30:]
        try:
            act_entry = dict(activity) if isinstance(activity, dict) else catalog.get(action["id"], {})
            act_entry.setdefault("id", action["id"])
            act_entry.setdefault("clip", action.get("clip"))
            _append_history_entry(self._hist_doc, self.avatar, act_entry, scene=scene,
                                  hold_s=float(hold_s or 0), shared=bool(action.get("shared")),
                                  pair_id=action.get("pair_id") or "", now=now, keep_clip=action.get("clip") or "")
            cp = action.get("companion")
            if cp and isinstance(cp, dict) and cp.get("id"):
                c_cat = catalog.get(cp.get("id")) or {"id": cp.get("id"), "clip": cp.get("clip"), "name": cp.get("activity_name") or cp.get("name")}
                _append_history_entry(self._hist_doc, comp or self.avatar, c_cat, scene=cp.get("scene") or "",
                                      hold_s=float(cp.get("hold_s") or 0), shared=bool(cp.get("shared")),
                                      pair_id=cp.get("pair_id") or "", now=now, keep_clip=cp.get("clip") or "")
            save_living_history(self._hist_doc)
        except Exception:
            pass
        self.last_tick = now
        return self._attach_world(action, cfg, now)

    def companion_action(self, action: dict, now: float | None = None) -> dict | None:
        """Describe the companion's matching activity for a shared moment (no extra server push)."""
        cfg = config.load_config()
        lc = living_config(cfg)
        comp = lc.get("companion") or ""
        if not action.get("shared") or not comp:
            return None
        if action.get("companion"):
            return action["companion"]
        now = float(now if now is not None else time.time())
        dt = datetime.fromtimestamp(now)
        plan = day_plan(comp, cfg, dt)
        block = current_block(plan, dt)
        prof = profile_for(comp, cfg)
        return {
            "avatar": _norm_avatar(comp),
            "name": ((cfg.get("avatar_personas") or {}).get(_norm_avatar(comp)) or {}).get("name", comp),
            "activity": action.get("id"), "id": action.get("id"), "clip": action.get("clip") or action.get("id"),
            "phase": block.get("phase"), "phase_label": block.get("label"),
            "scene": action.get("scene"), "shared": True, "favorite_activity": prof.get("favorite_activity"),
        }


def living_public_state(cfg: dict | None = None) -> dict:
    cfg = cfg or config.load_config()
    lc = living_config(cfg)
    return {
        "modes": list(LIVING_MODES),
        "mode": lc["mode"], "music": lc["music"], "music_bpm": lc["music_bpm"],
        "companion": lc["companion"],
        "companions": lc.get("companions") or ([lc["companion"]] if lc["companion"] else []),
        "residents": [str(cfg.get("active_avatar") or "mateo")] + [
            x for x in (lc.get("companions") or ([lc["companion"]] if lc["companion"] else []))
            if x != str(cfg.get("active_avatar") or "mateo")],
        "playlists": lc["playlists"], "schedules": lc["schedules"],
        "ha_react": lc["ha_react"], "home_assistant": lc["home_assistant"],
        "duo_chat": lc.get("duo_chat", True), "duo_chat_frequency": lc.get("duo_chat_frequency", "normal"),
        "social_life": lc.get("social_life", True), "social_activity": lc.get("social_activity", "balanced"),
        "social_frequency": lc.get("social_frequency", "balanced"),
        "social_frequency_labels": {"rare": "Selten", "balanced": "Ausgewogen", "frequent": "Häufig"},
        "social_include_user": lc.get("social_include_user", True),
        "profiles": {aid: profile_for(aid, cfg) for aid in DEFAULT_LIVING_PROFILES if aid != "jannik_schumann"},
        "phases": PHASE_LABELS,
        "pair_count": pair_catalog()["count"],
        "pair_version": pair_catalog().get("version", ""),
    }


def apply_living_update(payload: dict, cfg: dict | None = None) -> dict:
    """Validate and persist a Living Mode configuration patch (shared by WS and REST)."""
    if not isinstance(payload, dict):
        raise ValueError("Ungültige Living-Mode-Anfrage")
    cfg = cfg if cfg is not None else config.load_config()
    lc = cfg.setdefault("living", {})
    catalog = _public_catalog()
    active = _norm_avatar(payload.get("avatar") or cfg.get("active_avatar"))
    if "mode" in payload:
        mode = str(payload.get("mode") or "manual")
        if mode not in LIVING_MODES:
            raise ValueError(f"Unbekannter Living-Mode: {mode}")
        lc["mode"] = mode
    if "music" in payload:
        lc["music"] = bool(payload.get("music"))
    if "music_bpm" in payload:
        try:
            raw_bpm = int(payload.get("music_bpm") or 0)
            lc["music_bpm"] = 0 if raw_bpm == 0 else max(60, min(180, raw_bpm))
        except Exception:
            raise ValueError("Ungültiges Musik-Tempo")
    if "interaction_resume_s" in payload:
        try:
            lc["interaction_resume_s"] = float(max(5, min(300, float(payload.get("interaction_resume_s")))))
        except Exception:
            raise ValueError("Ungültige Interaktionspause")
    if "companion" in payload:
        comp = str(payload.get("companion") or "").strip().lower()
        if comp and comp not in DEFAULT_LIVING_PROFILES:
            raise ValueError("Unbekannter Companion-Avatar")
        lc["companion"] = "" if not comp or comp == active else comp
        lc["companions"] = [lc["companion"]] if lc["companion"] else []
    if "companions" in payload:
        raw_comps = payload.get("companions")
        if not isinstance(raw_comps, list):
            raise ValueError("Mitbewohner müssen eine Liste sein")
        comps = []
        for item in raw_comps:
            av = str(item or "").strip().lower()
            if not av or av == active:
                continue
            if av not in DEFAULT_LIVING_PROFILES:
                raise ValueError("Unbekannter Mitbewohner-Avatar")
            if av not in comps:
                comps.append(av)
        lc["companions"] = comps[:6]
        lc["companion"] = comps[0] if comps else ""
    if "ha_react" in payload:
        lc["ha_react"] = bool(payload.get("ha_react"))
    if "chatter" in payload:
        lc["chatter"] = bool(payload.get("chatter"))
    if "duo_chat" in payload:
        lc["duo_chat"] = bool(payload.get("duo_chat"))
    if "duo_chat_frequency" in payload:
        freq = str(payload.get("duo_chat_frequency") or "").strip().lower()
        if freq not in ("rare", "normal", "frequent"):
            raise ValueError("Ungültige Gesprächshäufigkeit")
        lc["duo_chat_frequency"] = freq
    if "social_life" in payload:
        lc["social_life"] = bool(payload.get("social_life"))
    if "social_include_user" in payload:
        lc["social_include_user"] = bool(payload.get("social_include_user"))
    if "social_activity" in payload:
        level = str(payload.get("social_activity") or "").strip().lower()
        if level not in ("calm", "balanced", "lively"):
            raise ValueError("Ungültige soziale Aktivität")
        lc["social_activity"] = level
        lc["social_frequency"] = {"calm": "rare", "balanced": "balanced", "lively": "frequent"}[level]
    if "social_frequency" in payload:
        fq = str(payload.get("social_frequency") or "").strip().lower()
        if fq not in ("rare", "balanced", "frequent"):
            raise ValueError("Ungültige soziale Häufigkeit")
        lc["social_frequency"] = fq
        lc["social_activity"] = {"rare": "calm", "balanced": "balanced", "frequent": "lively"}[fq]
    if "home_assistant" in payload:
        raw = payload.get("home_assistant")
        if not isinstance(raw, dict):
            raise ValueError("Ungültige Home-Assistant-Einstellungen")
        ha = lc.setdefault("home_assistant", {})
        if "enabled" in raw:
            ha["enabled"] = bool(raw.get("enabled"))
        for key in ("presence_entities", "light_entities", "allowed_entities"):
            if key in raw:
                if not isinstance(raw[key], list):
                    raise ValueError(f"{key} muss eine Liste sein")
                try:
                    ha[key] = homeassistant.validate_config_section({"allowed_entities": []}, {key: raw[key]})["living_home_assistant"][key]
                except ValueError as exc:
                    raise ValueError(str(exc)) from None
                ha[key] = ha[key][:40]
        if "allow_control" in raw:
            ha["allow_control"] = bool(raw.get("allow_control"))
        if "weather_entity" in raw:
            we = str(raw.get("weather_entity") or "").strip().lower()
            if we and (not we.startswith("weather.") or homeassistant.is_forbidden_entity(we)):
                raise ValueError("Wetter-Entität muss eine freigegebene weather.*-Entität sein")
            ha["weather_entity"] = we[:80]
    if "playlist" in payload:
        pl = payload.get("playlist")
        if not isinstance(pl, list):
            raise ValueError("Playlist muss eine Liste von Aktivitäts-IDs sein")
        clean = []
        for item in pl:
            aid = str(item).strip()
            if not aid:
                continue
            if aid not in catalog:
                raise ValueError(f"Unbekannte oder private Aktivität in Playlist: {aid}")
            if aid not in clean:
                clean.append(aid)
        if clean:
            lc.setdefault("playlists", {})[active] = clean[:80]
        else:
            lc.setdefault("playlists", {}).pop(active, None)
    if "music_playlist" in payload:
        pl = payload.get("music_playlist")
        if not isinstance(pl, list):
            raise ValueError("Musik-Playlist muss eine Liste von Aktivitäts-IDs sein")
        clean = []
        for item in pl:
            aid = str(item).strip()
            if not aid:
                continue
            if aid not in catalog or catalog[aid].get("category") != "tanz":
                raise ValueError(f"Unbekannte oder nicht-tänzerische Aktivität in Musik-Playlist: {aid}")
            if aid not in clean:
                clean.append(aid)
        key = f"{active}:music"
        if clean:
            lc.setdefault("playlists", {})[key] = clean[:80]
        else:
            lc.setdefault("playlists", {}).pop(key, None)
    if "schedule" in payload:
        raw = payload.get("schedule")
        if raw in (None, []):
            lc.setdefault("schedules", {}).pop(active, None)
        elif isinstance(raw, list):
            clean = _normalize_custom_schedule(active, raw, cfg)
            if not clean:
                raise ValueError("Tagesplan enthält keine gültigen Zeitblöcke")
            lc.setdefault("schedules", {})[active] = clean
        else:
            raise ValueError("Tagesplan muss eine Liste von Blöcken sein")
    config.save_config(cfg)
    return lc

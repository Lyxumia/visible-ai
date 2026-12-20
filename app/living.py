"""Living Mode: autonomous day plans, personality-weighted activity choice, playlists,
multi-avatar shared moments and optional read-only Home Assistant context.

The existing avatar catalog (``web/static/avatar3d/activities.json`` via ``app.jannik``)
is the single animation source. Living Mode never invents clips and never selects
private activities or private outfits; private mode disables autonomous chatter.
"""
from __future__ import annotations

import json
import math
import random
import re
import time
from datetime import datetime
from typing import Any

from . import config, emotions, homeassistant, jannik

LIVING_MODES = ("manual", "living", "paused")

# Phases required by the daily routine. Pools contain public catalog IDs only.
PHASE_LABELS = {
    "wakeup": "Aufwachen",
    "hygiene": "Körperpflege & Duschen",
    "breakfast": "Frühstück & Plaudern",
    "sport": "Sport & Bewegung",
    "leisure": "Freizeit & Unternehmung",
    "relaxation": "Entspannung",
    "dinner": "Abendessen & Gespräch",
    "wind_down": "Zur Ruhe kommen",
    "sleep": "Schlafen",
    "music": "Musikmodus",
    "quiet": "Ruhige Zeit",
}

PHASE_POOLS: dict[str, list[str]] = {
    "wakeup": ["ls_waking_up_01", "ls_waking_up_03", "ls_waking_up_06", "ls_waking_up_07", "reclined",
               "a2lie_aufwachen_02", "a2lie_aufwachen_04", "a2lie_aufwachen_05", "a2lie_aufwachen_06"],
    "hygiene": ["bad_shower", "bad_hair", "bad_care", "bad_shave", "ls_date_mirror",
                "bad_choosing_clothes", "bad_stubble_check_02"],
    "breakfast": ["ls_conversation_sit_01", "ls_conversation_sit_05", "ls_talk2_03",
                  "ls_talk2_02", "ls_sit_chair_04", "ls_sit_chair_06", "utopya_walktalk_01",
                  "a2_stehgespraech_01", "a2_stehgespraech_zwei_01", "a2_alltagsgespraech_04",
                  "a2sit_sitzgespraech_01", "a2sit_sofagespraech_01"],
    "sport": ["yoga_flow", "calisthenics_flow", "stretch_flow", "balance_flow",
              "fitness_dumbbell", "fitness_curl_sitting", "fitness_deadlift",
              "fitness_squats", "fitness_curl_talking",
              "a2_laufstil_01", "a2_sportstunde_01", "a2_actionsprung_01"],
    "leisure": ["utopya_walktalk_01", "utopya_walktalk_02", "utopya_walktalk_03",
                "ls_conversation_sit_03", "ls_talk2_06", "dance_groove",
                "ls_phone2_05", "ls_phone_talk1_05", "seated", "stretch",
                "a2_tanzimprovisation_01", "a2_rapbewegung_01", "a2_stehgespraech_02",
                "a2_gefuehlsgespraech_01", "a2_ausdrucksgeste_01", "a2_begruessung_01",
                "a2_gehvariante_01", "a2_spaziergang_01", "a2_telefonat_01"],
    "relaxation": ["seated", "arms_behind_head", "stormi_idle_01", "stormi_idle_02",
                   "ls_sit_chair_02", "ls_sit_floor_01", "ls_phone2_04",
                   "ls_phone2_07", "breath", "reclined",
                   "a2sit_sitzdialog_01", "a2sit_sofaplausch_01", "a2sit_sofaruhe_01",
                   "a2sit_sitznickerchen_01", "a2sit_trost_01", "a2_emotion_07"],
    "dinner": ["ls_conversation_sit_02", "ls_conversation_sit_07", "ls_talk2_03",
               "ls_phone_talk1_02", "ls_confessing_14", "seated", "utopya_walktalk_07",
               "a2_stehgespraech_03", "a2_paargespraech_01", "a2sit_sofagespraech_02",
               "a2sit_sitzgespraech_02", "a2_gefuehlsgespraech_02"],
    "wind_down": ["ls_phone2_04", "ls_phone2_07", "reclined", "breath", "relaxed",
                  "a2lie_bettgespraech_01", "a2lie_bettgefuehl_01", "a2_emotion_06",
                  "a2sit_sofagespraech_03", "a2_handygespraech_01"],
    "sleep": ["reclined", "ls_waking_up_01", "a2lie_aufwachen_01", "a2lie_aufwachen_03",
              "a2lie_unruhiger_schlaf_01"],
    "quiet": ["reclined", "seated", "relaxed", "breath", "stormi_idle_01", "ls_phone2_07",
              "a2sit_sofaruhe_02", "a2sit_sitznickerchen_01", "a2_emotion_07",
              "a2_stehmonolog_01", "a2_knien_02"],
}

# Shared activity pools for two or more avatars doing something together.
SHARED_POOLS: dict[str, list[str]] = {
    "breakfast": ["ls_conversation_sit_01", "ls_talk2_03", "ls_conversation_sit_05", "utopya_walktalk_01",
                  "a2_dialog_zwei_01", "a2sit_sitzgespraech_01"],
    "sport": ["yoga_flow", "stretch_flow", "balance_flow", "calisthenics_flow",
              "a2_sportstunde_01", "a2_laufstil_01"],
    "leisure": ["utopya_walktalk_01", "utopya_walktalk_02", "dance_groove", "ls_talk2_06", "seated",
                "a2_dialog_zwei_02", "a2_stehgespraech_02", "a2_tanzimprovisation_01"],
    "relaxation": ["seated", "stormi_idle_01", "ls_conversation_sit_02", "ls_sit_floor_01",
                   "a2sit_sofaplausch_01", "a2sit_sitzdialog_01"],
    "dinner": ["ls_conversation_sit_02", "ls_talk2_03", "ls_conversation_sit_07",
               "a2_paargespraech_01", "a2sit_sofagespraech_02"],
    "music": ["dance_groove", "dance_step_touch", "koya_dance_02", "ks_dance_02",
              "a2_tanzimprovisation_01", "a2_tanzimprovisation_02", "a2_rapbewegung_01"],
}

DEFAULT_MUSIC_PLAYLIST = [
    "dance_groove", "dance_step_touch", "koya_dance_02", "koya_dance_03",
    "ks_dance_02", "koya_dance_04", "ks_dance_04", "koya_dance_06",
    "a2_tanzimprovisation_01", "a2_tanzimprovisation_02", "a2_rapbewegung_01", "a2_rapbewegung_02",
]

DEFAULT_LIVING_PROFILES: dict[str, dict[str, Any]] = {
    "mateo": {
        "chronotype": "balanced", "energy": 0.70, "sociability": 0.80,
        "traits": ["warm", "social", "music", "cooking"],
        "category_bias": {"gespraech": 1.45, "emotionen": 1.2, "tanz": 1.25, "telefon": 1.1, "beziehung": 1.1, "sitzen": 1.15},
        "phase_bias": {"breakfast": 1.2, "dinner": 1.25, "relaxation": 1.1},
        "habits": ["coffee_talk", "evening_music"], "favorite_activity": "relaxed",
        "music_bpm": 102, "music_energy": 0.7,
    },
    "jannik": {
        "chronotype": "early", "energy": 0.48, "sociability": 0.50,
        "traits": ["calm", "creative", "music", "gentle"],
        "category_bias": {"sitzen": 1.4, "gespraech": 1.25, "ballett": 1.2, "emotionen": 1.15, "tanz": 0.85, "fitness": 0.9, "telefon": 0.85},
        "phase_bias": {"wind_down": 1.35, "relaxation": 1.25, "breakfast": 1.1},
        "habits": ["quiet_music", "morning_stretch"], "favorite_activity": "listen",
        "music_bpm": 88, "music_energy": 0.4,
    },
    "mark_phillips": {
        "chronotype": "early", "energy": 0.86, "sociability": 0.62,
        "traits": ["sporty", "direct", "nature", "cooking"],
        "category_bias": {"fitness": 1.9, "unterwegs": 1.3, "gesten": 1.1, "sitzen": 0.9, "tanz": 0.75, "telefon": 0.85},
        "phase_bias": {"sport": 1.5, "leisure": 1.15},
        "habits": ["morning_sport", "nature_walk"], "favorite_activity": "stretch",
        "music_bpm": 112, "music_energy": 0.75,
    },
    "colten_derozen": {
        "chronotype": "late", "energy": 0.90, "sociability": 0.95,
        "traits": ["playful", "music", "dance", "spontaneous"],
        "category_bias": {"tanz": 2.1, "gespraech": 1.3, "telefon": 1.25, "emotionen": 1.15, "sitzen": 0.9},
        "phase_bias": {"leisure": 1.4, "wind_down": 1.2},
        "habits": ["dance_breaks", "late_music"], "favorite_activity": "dance_groove",
        "music_bpm": 118, "music_energy": 0.95,
    },
    "anton_drieger": {
        "chronotype": "balanced", "energy": 0.66, "sociability": 0.90,
        "traits": ["warm", "family", "talk", "cooking"],
        "category_bias": {"gespraech": 1.55, "beziehung": 1.45, "tanz": 1.15, "fitness": 1.0, "telefon": 1.1},
        "phase_bias": {"breakfast": 1.25, "dinner": 1.35, "relaxation": 1.15},
        "habits": ["long_breakfast", "family_call"], "favorite_activity": "relaxed",
        "music_bpm": 98, "music_energy": 0.62,
    },
    "ian_francis": {
        "chronotype": "early", "energy": 0.84, "sociability": 0.68,
        "traits": ["active", "sporty", "direct", "travel"],
        "category_bias": {"fitness": 1.75, "unterwegs": 1.45, "gespraech": 1.1, "ballett": 0.9, "sitzen": 0.9},
        "phase_bias": {"sport": 1.45, "leisure": 1.2},
        "habits": ["morning_workout", "evening_walk"], "favorite_activity": "calisthenics_flow",
        "music_bpm": 116, "music_energy": 0.82,
    },
    "johnny_schwarz": {
        "chronotype": "late", "energy": 0.72, "sociability": 0.88,
        "traits": ["funny", "music", "cafe", "playful"],
        "category_bias": {"tanz": 1.55, "telefon": 1.35, "gespraech": 1.35, "emotionen": 1.25, "sitzen": 1.0},
        "phase_bias": {"leisure": 1.3, "breakfast": 1.15},
        "habits": ["coffee_talk", "music_break"], "favorite_activity": "talk",
        "music_bpm": 108, "music_energy": 0.72,
    },
    "mateo_busch": {
        "chronotype": "balanced", "energy": 0.72, "sociability": 0.86,
        "traits": ["warm", "music", "sea", "cooking"],
        "category_bias": {"gespraech": 1.45, "sitzen": 1.3, "tanz": 1.25, "unterwegs": 1.2, "telefon": 1.0},
        "phase_bias": {"breakfast": 1.2, "relaxation": 1.2, "leisure": 1.15},
        "habits": ["sunset_walk", "evening_music"], "favorite_activity": "seated",
        "music_bpm": 100, "music_energy": 0.65,
    },
    "matthias_schweighoefer": {
        "chronotype": "balanced", "energy": 0.62, "sociability": 0.82,
        "traits": ["charismatic", "cinema", "coffee", "talk"],
        "category_bias": {"gespraech": 1.45, "sitzen": 1.35, "telefon": 1.15, "tanz": 1.0, "fitness": 0.95},
        "phase_bias": {"dinner": 1.3, "relaxation": 1.25, "breakfast": 1.15},
        "habits": ["coffee_talk", "evening_talk"], "favorite_activity": "relaxed",
        "music_bpm": 96, "music_energy": 0.55,
    },
}
DEFAULT_LIVING_PROFILES["jannik_schumann"] = dict(DEFAULT_LIVING_PROFILES["jannik"])

HABIT_PHASES = {
    "coffee_talk": {"breakfast": 1.25, "dinner": 1.15},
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
}

MOOD_BY_PHASE = {
    "wakeup": "calm", "hygiene": "calm", "breakfast": "happy", "sport": "energetic",
    "leisure": "happy", "relaxation": "calm", "dinner": "warm", "wind_down": "calm",
    "sleep": "calm", "music": "playful", "quiet": "calm",
}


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
        "interaction_resume_s": float(max(5, min(300, lc.get("interaction_resume_s", 25) or 25))),
        "companion": _norm_avatar(lc.get("companion")) if lc.get("companion") else "",
        "playlists": {},
        "schedules": {},
        "ha_react": bool(lc.get("ha_react", True)),
        "chatter": bool(lc.get("chatter", True)),
        "home_assistant": {},
    }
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
            if key in ("category_bias", "phase_bias") and isinstance(value, dict):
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
        ("leisure", wake + 285, 13 * 60 + shift),
        ("relaxation", 13 * 60 + shift, 14 * 60 + shift),
        ("leisure", 14 * 60 + shift, 17 * 60 + shift),
        ("relaxation", 17 * 60 + shift, 18 * 60 + shift),
        ("dinner", 18 * 60 + shift, 19 * 60 + 30 + shift),
        ("leisure", 19 * 60 + 30 + shift, 21 * 60 + shift),
        ("relaxation", 21 * 60 + shift, 22 * 60 + shift),
        ("wind_down", 22 * 60 + shift, sleep),
        ("sleep", sleep, wake + 1440),
    ]
    plan = []
    for phase, start, end in blocks:
        if end <= start:
            continue
        outfit = "sport" if phase == "sport" else "alltag"
        scene = {
            "wakeup": "bedroom", "hygiene": "bathroom", "breakfast": "living",
            "sport": "fitness", "leisure": "living", "relaxation": "sofa",
            "dinner": "living", "wind_down": "bedroom", "sleep": "bedroom",
        }.get(phase, "living")
        plan.append({
            "phase": phase, "label": PHASE_LABELS.get(phase, phase),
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
        outfit = str(item.get("outfit") or ("sport" if phase == "sport" else "alltag"))
        if outfit not in ("alltag", "sport"):
            outfit = "alltag"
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
        if item.get("private"):
            continue
        out[item["id"]] = item
    return out


def _score_activity(activity: dict, block: dict, prof: dict, avatar: str, history: list[str],
                    now: datetime, music: bool = False) -> float:
    aid = activity["id"]
    score = 1.0
    bias = prof.get("category_bias") or {}
    score *= float(bias.get(activity.get("category", ""), 1.0) or 1.0)
    phase_bias = prof.get("phase_bias") or {}
    score *= float(phase_bias.get(block.get("phase", ""), 1.0) or 1.0)
    if aid == prof.get("favorite_activity"):
        score *= 2.4
    if aid in (prof.get("habits") or []):
        score *= 1.5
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
    return max(0.001, score)


def choose_activity(avatar: str, block: dict, cfg: dict | None = None, now: datetime | None = None,
                    history: list[str] | None = None, music: bool = False,
                    ha: dict | None = None, companion: str | None = None,
                    rng: random.Random | None = None) -> tuple[dict, bool]:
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
    if music:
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

    # Shared activity when a companion is configured and the phase supports it.
    comp = _norm_avatar(companion) if companion else ""
    if comp and comp != aid and not music and lc.get("shared", True):
        shared_pool = [i for i in SHARED_POOLS.get(phase, []) if i in catalog]
        if shared_pool and rng.random() < 0.5:
            pool_ids = shared_pool
            shared = True

    pool = [catalog[i] for i in dict.fromkeys(pool_ids) if i in catalog]
    if not pool:
        fallback = PHASE_POOLS.get(phase, ["stand", "breath", "seated", "relaxed"])
        pool = [catalog[i] for i in fallback if i in catalog]
    if not pool:
        pool = list(catalog.values())
    if not pool:
        raise RuntimeError("Keine öffentlichen Aktivitäten im Katalog")
    scored = []
    for item in pool:
        score = _score_activity(item, block, prof, aid, history, now, music=music)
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
    phase = block.get("phase", "leisure")
    base = float(activity.get("duration") or 8.0)
    if phase == "sleep":
        return max(base, 55.0)
    if phase == "wakeup":
        return max(base, 8.0)
    if music:
        return max(4.0, min(base, 40.0))
    energy = float(prof.get("energy", 0.65) or 0.65)
    scale = 0.9 + energy * 0.25
    return max(3.0, min(75.0, base * scale))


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
    return {"enabled": True, "connected": True,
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
        self.manual_until = 0.0
        self.interaction_until = 0.0
        self.seq = 0
        self.last_tick = 0.0
        self.ha_context: dict = {"enabled": False, "connected": False, "presence": "unknown", "summary": "Home Assistant nicht aktiv"}
        self._plan_cache: tuple[str, str, list[dict]] | None = None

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
            self.history = []
            self.current = None
            self._plan_cache = None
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
            "ha": dict(self.ha_context),
            "history": self.history[-12:],
            "profile": {"chronotype": prof.get("chronotype"), "energy": prof.get("energy"),
                        "sociability": prof.get("sociability"), "favorite_activity": prof.get("favorite_activity")},
            "bpm": int(lc.get("music_bpm") or prof.get("music_bpm") or 104),
            "updated_at": now, "seq": self.seq,
        }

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
        if cur and not force:
            if now < float(cur.get("ends_at") or 0) and cur.get("phase") == block.get("phase"):
                return None
            if now < float(cur.get("ends_at") or 0) and cur.get("phase") != block.get("phase"):
                # Phase boundary: transition to the next routine step.
                pass
        companion = lc.get("companion") or ""
        activity, shared = choose_activity(
            self.avatar, block, cfg, dt, history=self.history, music=self.music,
            ha=self.ha_context, companion=companion or None)
        phase = "music" if self.music else block.get("phase", "leisure")
        scene = activity.get("scene") or block.get("scene") or "living"
        if lc.get("ha_react") and self.ha_context.get("enabled") and self.ha_context.get("presence") == "away":
            if phase not in ("sleep", "wakeup"):
                scene = "bedroom" if activity["id"] == "reclined" else scene
        effect = activity.get("effect") or ""
        outfit = "alltag" if self.music else (block.get("outfit") or "alltag")
        if phase == "sport" or activity.get("category") == "fitness":
            outfit = "sport"
        if activity.get("scene") == "bathroom" or effect in ("run", "hair", "soap", "rinse", "bath", "shave", "care"):
            outfit = "basis"
        hold_s = _hold_seconds(activity, block, prof, self.music)
        self.seq += 1
        action = {
            "type": "living_action", "seq": self.seq, "source": "music" if self.music else ("shared" if shared else "schedule"),
            "id": activity["id"], "clip": activity.get("clip") or activity["id"], "name": activity["name"],
            "duration": float(activity.get("duration") or 8.0), "hold_s": round(hold_s, 2),
            "scene": scene, "effect": effect, "outfit": outfit,
            "phase": phase, "phase_label": "Musikmodus" if self.music else block.get("label", phase),
            "started_at": now, "ends_at": now + hold_s,
            "emotion": _emotion_for(phase, prof),
            "shared": shared, "shared_with": (companion if shared else ""),
            "music": self.music, "bpm": int(lc.get("music_bpm") or prof.get("music_bpm") or 104),
            "avatar": self.avatar, "ha": dict(self.ha_context),
            "private_safe": True,
        }
        self.current = {k: action[k] for k in ("id", "clip", "name", "scene", "effect", "outfit", "phase",
                                               "phase_label", "started_at", "ends_at", "shared", "shared_with",
                                               "music", "bpm", "source", "seq")}
        self.history.append(activity["id"])
        self.history = self.history[-30:]
        self.last_tick = now
        return action

    def companion_action(self, action: dict, now: float | None = None) -> dict | None:
        """Describe the companion's matching activity for a shared moment (no extra server push)."""
        cfg = config.load_config()
        lc = living_config(cfg)
        comp = lc.get("companion") or ""
        if not action.get("shared") or not comp:
            return None
        now = float(now if now is not None else time.time())
        dt = datetime.fromtimestamp(now)
        plan = day_plan(comp, cfg, dt)
        block = current_block(plan, dt)
        prof = profile_for(comp, cfg)
        return {
            "avatar": _norm_avatar(comp),
            "name": ((cfg.get("avatar_personas") or {}).get(_norm_avatar(comp)) or {}).get("name", comp),
            "activity": action.get("id"), "phase": block.get("phase"), "phase_label": block.get("label"),
            "scene": action.get("scene"), "shared": True, "favorite_activity": prof.get("favorite_activity"),
        }


def living_public_state(cfg: dict | None = None) -> dict:
    cfg = cfg or config.load_config()
    lc = living_config(cfg)
    return {
        "modes": list(LIVING_MODES),
        "mode": lc["mode"], "music": lc["music"], "music_bpm": lc["music_bpm"],
        "companion": lc["companion"],
        "playlists": lc["playlists"], "schedules": lc["schedules"],
        "ha_react": lc["ha_react"], "home_assistant": lc["home_assistant"],
        "profiles": {aid: profile_for(aid, cfg) for aid in DEFAULT_LIVING_PROFILES if aid != "jannik_schumann"},
        "phases": PHASE_LABELS,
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
    if "ha_react" in payload:
        lc["ha_react"] = bool(payload.get("ha_react"))
    if "chatter" in payload:
        lc["chatter"] = bool(payload.get("chatter"))
    if "home_assistant" in payload:
        raw = payload.get("home_assistant")
        if not isinstance(raw, dict):
            raise ValueError("Ungültige Home-Assistant-Einstellungen")
        ha = lc.setdefault("home_assistant", {})
        if "enabled" in raw:
            ha["enabled"] = bool(raw.get("enabled"))
        for key in ("presence_entities", "light_entities"):
            if key in raw:
                if not isinstance(raw[key], list):
                    raise ValueError(f"{key} muss eine Liste sein")
                ha[key] = [str(x).strip() for x in raw[key] if str(x).strip()][:40]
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

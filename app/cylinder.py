"""Cylinder Edition: persisted display calibration, mode and spontaneous-behaviour settings.

The cylinder mode is fully independent from the apartment engine.  This
module only stores small runtime preferences in ``data/cylinder.json`` and
exposes safe, validated values to the standalone cylinder page and the
separate control surface.
"""
from __future__ import annotations

import copy
import json
import threading
import time
from pathlib import Path
from typing import Any

from . import config

CYLINDER_PATH = config.DATA_DIR / "cylinder.json"
_RUNTIME_LOCK = threading.Lock()
_RUNTIME: dict[str, Any] = {}

AVATAR_LABELS = {
    "mateo_busch": "Mateo Busch",
    "mark_phillips": "Mark Phillips",
    "colten_derozen": "Colten DeRozen",
    "anton_drieger": "Anton Drieger",
    "jannik_schumann": "Jannik Schumann",
    "ian_francis": "Ian Francis",
    "johnny_schwarz": "Johnny Schwarz",
    "matthias_schweighoefer": "Matthias Schweighöfer",
}

DEFAULT_CONFIG: dict[str, Any] = {
    "version": 1,
    "avatar": "mateo_busch",
    "outfit": "alltag",
    "live": True,
    "mic_enabled": True,
    "voice": "",
    "voice_es": "",
    "spontaneous": {
        "enabled": True,
        "gestures": True,
        "speech": False,
        "greeting": True,
        "rest_after_s": 300,
        "speech_min_gap_s": 420,
    },
    "calibration": {
        "width": 800,
        "height": 1280,
        "avatar_scale": 1.0,
        "offset_x": 0.0,
        "offset_y": 0.0,
        "camera_fov": 30.0,
        "camera_height": 1.0,
        "camera_distance": 1.0,
        "safe_top": 0.03,
        "safe_bottom": 0.04,
        "background": "#000000",
        "projection": "cylinder",
        "wrap_zoom": 1.0,
        "fullscreen": True,
    },
    "updated_at": 0.0,
}


def _clamp(v: Any, lo: float, hi: float, default: float) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    if x != x or x in (float("inf"), float("-inf")):
        return default
    return max(lo, min(hi, x))


def _bool(v: Any, default: bool) -> bool:
    return bool(v) if isinstance(v, bool) else default


def available_avatars() -> list[dict[str, str]]:
    """Avatars that really have a full realistic GLB model on disk."""
    out: list[dict[str, str]] = []
    base = config.ASSETS_DIR / "avatar3d"
    for aid, label in AVATAR_LABELS.items():
        if (base / f"{aid}_alltag.glb").is_file():
            out.append({"id": aid, "name": label})
    return out


def available_voices() -> dict[str, list[dict[str, str]]]:
    """Local, free voices actually installed (Piper models plus configured profile voice)."""
    voices = {"de": [], "es": []}
    seen = {"de": set(), "es": set()}
    for lang in ("de", "es"):
        folder = config.ASSETS_DIR / "voices" / lang
        try:
            for model in sorted(folder.glob("*.onnx")):
                name = model.stem
                spec = f"piper:{name}"
                if spec in seen[lang]:
                    continue
                seen[lang].add(spec)
                voices[lang].append({"id": spec, "name": name})
        except Exception:
            pass
    cfg = config.load_config()
    p = cfg.get("personality") or {}
    for lang, key in (("de", "voice"), ("es", "voice_es")):
        val = str(p.get(key) or "").strip()
        if val and val not in seen[lang]:
            seen[lang].add(val)
            voices[lang].insert(0, {"id": val, "name": val})
    return voices


def _normalize(raw: Any) -> dict[str, Any]:
    out = copy.deepcopy(DEFAULT_CONFIG)
    if not isinstance(raw, dict):
        return out
    avatars = {a["id"] for a in available_avatars()}
    if str(raw.get("avatar") or "") in avatars:
        out["avatar"] = str(raw["avatar"])
    if str(raw.get("outfit") or "") in ("alltag", "sport"):
        out["outfit"] = str(raw["outfit"])
    for key in ("live", "mic_enabled"):
        if key in raw:
            out[key] = _bool(raw.get(key), out[key])
    for key in ("voice", "voice_es"):
        if isinstance(raw.get(key), str):
            out[key] = raw[key].strip()[:120]
    sp = raw.get("spontaneous")
    if isinstance(sp, dict):
        for key in ("enabled", "gestures", "speech", "greeting"):
            if key in sp:
                out["spontaneous"][key] = _bool(sp[key], out["spontaneous"][key])
        out["spontaneous"]["rest_after_s"] = int(_clamp(sp.get("rest_after_s", out["spontaneous"]["rest_after_s"]), 45, 3600, 300))
        out["spontaneous"]["speech_min_gap_s"] = int(_clamp(sp.get("speech_min_gap_s", out["spontaneous"]["speech_min_gap_s"]), 60, 3600, 420))
    cal = raw.get("calibration")
    if isinstance(cal, dict):
        c = out["calibration"]
        c["width"] = int(_clamp(cal.get("width", c["width"]), 240, 2400, 800))
        c["height"] = int(_clamp(cal.get("height", c["height"]), 240, 3840, 1280))
        c["avatar_scale"] = round(_clamp(cal.get("avatar_scale", c["avatar_scale"]), 0.5, 1.8, 1.0), 3)
        c["offset_x"] = round(_clamp(cal.get("offset_x", c["offset_x"]), -1.0, 1.0, 0.0), 3)
        c["offset_y"] = round(_clamp(cal.get("offset_y", c["offset_y"]), -1.0, 1.0, 0.0), 3)
        c["camera_fov"] = round(_clamp(cal.get("camera_fov", c["camera_fov"]), 12, 60, 30), 2)
        c["camera_height"] = round(_clamp(cal.get("camera_height", c["camera_height"]), 0.4, 1.6, 1.0), 3)
        c["camera_distance"] = round(_clamp(cal.get("camera_distance", c["camera_distance"]), 0.6, 2.0, 1.0), 3)
        c["safe_top"] = round(_clamp(cal.get("safe_top", c["safe_top"]), 0.0, 0.25, 0.03), 3)
        c["safe_bottom"] = round(_clamp(cal.get("safe_bottom", c["safe_bottom"]), 0.0, 0.25, 0.04), 3)
        bg = str(cal.get("background") or "#000000").strip()
        c["background"] = bg if (len(bg) == 7 and bg.startswith("#")) else "#000000"
        c["projection"] = "flat" if str(cal.get("projection") or "") == "flat" else "cylinder"
        c["wrap_zoom"] = round(_clamp(cal.get("wrap_zoom", c["wrap_zoom"]), 0.75, 1.35, 1.0), 3)
        c["fullscreen"] = _bool(cal.get("fullscreen"), True)
    try:
        out["updated_at"] = float(raw.get("updated_at") or 0.0)
    except (TypeError, ValueError):
        out["updated_at"] = 0.0
    return out


def load() -> dict[str, Any]:
    try:
        if CYLINDER_PATH.is_file():
            raw = json.loads(CYLINDER_PATH.read_text(encoding="utf-8"))
            return _normalize(raw)
    except Exception:
        pass
    cfg = config.load_config()
    out = copy.deepcopy(DEFAULT_CONFIG)
    # Sensible initial avatar: the active persona/avatar if a full GLB exists.
    active = str(cfg.get("active_avatar") or "")
    ids = {a["id"] for a in available_avatars()}
    if active in ids:
        out["avatar"] = active
    elif "mateo_busch" in ids:
        out["avatar"] = "mateo_busch"
    elif ids:
        out["avatar"] = sorted(ids)[0]
    p = cfg.get("personality") or {}
    de_voices = available_voices().get("de") or []
    medium = next((v["id"] for v in de_voices if "thorsten-medium" in v["id"]), "")
    out["voice"] = medium or str(p.get("voice") or "")
    out["voice_es"] = str(p.get("voice_es") or "")
    return _normalize(out)


def save(data: dict[str, Any]) -> dict[str, Any]:
    norm = _normalize(data)
    norm["updated_at"] = time.time()
    try:
        CYLINDER_PATH.parent.mkdir(parents=True, exist_ok=True)
        tmp = CYLINDER_PATH.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(norm, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        tmp.replace(CYLINDER_PATH)
    except Exception:
        pass
    return norm


def update(patch: dict[str, Any]) -> dict[str, Any]:
    cur = load()
    if not isinstance(patch, dict):
        return cur
    merged = copy.deepcopy(cur)
    for key in ("avatar", "outfit", "live", "mic_enabled", "voice", "voice_es"):
        if key in patch:
            merged[key] = patch[key]
    if isinstance(patch.get("spontaneous"), dict):
        merged["spontaneous"].update(patch["spontaneous"])
    if isinstance(patch.get("calibration"), dict):
        merged["calibration"].update(patch["calibration"])
    saved = save(merged)
    # The cylinder avatar/voice is session-scoped and never rewrites the global
    # active avatar (the existing classic application stays untouched).  Only an
    # explicit voice choice updates the chosen avatar persona's voice so TTS follows it.
    if str(patch.get("voice") or "").strip() or str(patch.get("voice_es") or "").strip():
        try:
            cfg = config.load_config()
            preset = (cfg.get("avatar_personas") or {}).get(saved["avatar"])
            if isinstance(preset, dict):
                if str(patch.get("voice") or "").strip():
                    preset["voice"] = saved["voice"]
                if str(patch.get("voice_es") or "").strip():
                    preset["voice_es"] = saved["voice_es"]
                config.save_config(cfg)
        except Exception:
            pass
    return saved


def public_state() -> dict[str, Any]:
    return {
        "config": load(),
        "avatars": available_avatars(),
        "voices": available_voices(),
        "outfits": [{"id": "alltag", "name": "Alltag"}, {"id": "sport", "name": "Sport"}],
        "projections": [{"id": "cylinder", "name": "Zylinderprojektion (800×1280)"}, {"id": "flat", "name": "Flach / neutral"}],
        "emotions": ["neutral", "freundlich", "fröhlich", "interessiert", "aufmerksam", "nachdenklich", "überrascht", "verlegen", "traurig", "genervt", "verärgert", "müde", "zuneigung"],
    }


def set_runtime(payload: dict[str, Any]) -> dict[str, Any]:
    """Store the latest display heartbeat in memory (never persisted, no secrets)."""
    data = {k: payload.get(k) for k in (
        "connected", "state", "emotion", "avatar", "baseClip", "overrideClip", "fps",
        "frameMsAvg", "frameMsP95", "clips", "footY", "rootDrift", "feetGrounded",
        "motionPerSec", "blinkCount", "gestureCount", "rendered", "micEnabled",
        "livePaused", "speaking", "modelReady", "modelLoading", "animationsReady",
        "lastError", "width", "height", "viewport", "userAgent")}
    data["ts"] = time.time()
    with _RUNTIME_LOCK:
        _RUNTIME.clear()
        _RUNTIME.update(data)
    return dict(data)


def runtime_status() -> dict[str, Any]:
    with _RUNTIME_LOCK:
        data = dict(_RUNTIME)
    age = (time.time() - float(data.get("ts") or 0.0)) if data else 1e9
    data["age_s"] = round(age, 2)
    data["online"] = bool(data and age <= 8.0)
    data.pop("ts", None)
    return data

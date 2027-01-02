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
_RUNTIMES: dict[str, dict[str, Any]] = {}
_MODE_LOCK = threading.RLock()


def _mode_path() -> Path:
    # separate tiny runtime file so config.json/cylinder.json secrets/settings stay untouched
    return CYLINDER_PATH.with_name("cylinder_mode.json")


def desired_mode_state() -> dict[str, Any]:
    """Server-side desired operating mode independent from display connectivity."""
    with _MODE_LOCK:
        raw = {}
        try:
            p = _mode_path()
            if p.is_file():
                raw = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            raw = {}
        mode = "manual" if str(raw.get("mode") or "") == "manual" else "live"
        try:
            rev = int(raw.get("revision") or 0)
        except (TypeError, ValueError):
            rev = 0
        return {"mode": mode, "revision": rev, "updated_at": float(raw.get("updated_at") or 0.0)}


def set_desired_mode(mode: str) -> dict[str, Any]:
    """Persist desired mode (live/manual) and bump revision on every change/request."""
    want = "manual" if str(mode or "").lower() == "manual" else "live"
    with _MODE_LOCK:
        st = desired_mode_state()
        # manual_auto/live requests always bump revision so stale in-flight manual
        # commands can be rejected deterministically.
        if want == st["mode"] and want == "manual":
            return st
        st["mode"] = want
        st["revision"] = int(st["revision"]) + 1
        st["updated_at"] = time.time()
        try:
            p = _mode_path()
            p.parent.mkdir(parents=True, exist_ok=True)
            tmp = p.with_suffix(".json.tmp")
            tmp.write_text(json.dumps({"mode": st["mode"], "revision": st["revision"], "updated_at": st["updated_at"]}, indent=1) + "\n", encoding="utf-8")
            tmp.replace(p)
        except Exception:
            pass
        return dict(st)

AVATAR_LABELS = {
    "mark_phillips": "Mark Phillips",
    "colten_derozen": "Colten DeRozen",
    "anton_drieger": "Anton Drieger",
    "jannik_schumann": "Jannik Schumann",
    "ian_francis": "Ian Francis",
    "johnny_schwarz": "Johnny Schwarz",
    "matthias_schweighoefer": "Matthias Schweighöfer",
    "sun_jian_qi": "Sun Jian Qi",
    "lorenz_walter": "Lorenz Walter",
    "mateo_mateo": "Mateo Mateo",
}

OUTFITS: list[dict[str, Any]] = [
    {"id": "alltag", "name": "Alltag", "private": False},
    {"id": "sport", "name": "Sport", "private": False},
    {"id": "basis", "name": "Basis", "private": True},
    {"id": "nude", "name": "Nude", "private": True},
]
OUTFIT_IDS = {o["id"] for o in OUTFITS}
PRIVATE_OUTFITS = {o["id"] for o in OUTFITS if o["private"]}
PUBLIC_OUTFITS = OUTFIT_IDS - PRIVATE_OUTFITS

DEFAULT_CONFIG: dict[str, Any] = {
    "version": 2,
    "avatar": "mateo_mateo",
    "outfit": "alltag",
    "outfits_by_avatar": {},
    "private_mode": False,
    "live": True,
    "manual_pause_on_speech": False,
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
    "playlists": [],
    "activity": {
        "level": "normal",
        "schedule_enabled": False,
        "schedule": [
            {"start": "07:00", "end": "09:00", "level": "ruhig"},
            {"start": "09:00", "end": "18:00", "level": "normal"},
            {"start": "18:00", "end": "22:00", "level": "ruhig"},
            {"start": "22:00", "end": "07:00", "level": "nacht"},
        ],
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
    out["private_mode"] = _bool(raw.get("private_mode"), False)
    # Per-avatar outfit selection (session-scoped in data/cylinder.json). Private
    # selections (basis/nude) are kept while private mode is off but never applied.
    stored: dict[str, str] = {}
    raw_map = raw.get("outfits_by_avatar")
    if isinstance(raw_map, dict):
        for aid, val in raw_map.items():
            if str(aid) in avatars and str(val) in OUTFIT_IDS:
                stored[str(aid)] = str(val)
    # Legacy v82 configs only had a single outfit: migrate it once.
    if not stored:
        selected = str(raw.get("outfit") or "")
        if selected in PUBLIC_OUTFITS or (selected in PRIVATE_OUTFITS and out["private_mode"]):
            stored[out["avatar"]] = selected
    out["outfits_by_avatar"] = stored
    effective = stored.get(out["avatar"], "alltag")
    if effective in PRIVATE_OUTFITS and not out["private_mode"]:
        effective = "alltag"
    out["outfit"] = effective
    for key in ("live", "mic_enabled", "manual_pause_on_speech"):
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
    act = raw.get("activity")
    if isinstance(act, dict):
        a = out["activity"]
        lvl = str(act.get("level") or a["level"]).strip().lower()
        a["level"] = lvl if lvl in ("nacht", "ruhig", "normal", "lebhaft") else "normal"
        a["schedule_enabled"] = _bool(act.get("schedule_enabled"), False)
        sch = act.get("schedule")
        if isinstance(sch, list):
            clean = []
            for slot in sch[:8]:
                if not isinstance(slot, dict):
                    continue
                st = str(slot.get("start") or "").strip()
                en = str(slot.get("end") or "").strip()
                sl = str(slot.get("level") or "normal").strip().lower()
                if sl not in ("nacht", "ruhig", "normal", "lebhaft"):
                    sl = "normal"
                if len(st) in (4, 5) and ":" in st and len(en) in (4, 5) and ":" in en:
                    clean.append({"start": st.zfill(5), "end": en.zfill(5), "level": sl})
            if clean:
                a["schedule"] = clean
    raw_pl = raw.get("playlists")
    if isinstance(raw_pl, list):
        pls = []
        for pl in raw_pl[:20]:
            if not isinstance(pl, dict):
                continue
            name = str(pl.get("name") or "").strip()[:80] or "Wiedergabeliste"
            entries = []
            for en in (pl.get("entries") or [])[:60]:
                if not isinstance(en, dict):
                    continue
                typ = "activity" if str(en.get("type") or "") == "activity" else "clip"
                item = {"type": typ, "name": str(en.get("name") or "")[:80]}
                if typ == "activity":
                    aid = str(en.get("id") or en.get("activity") or "").strip()[:60]
                    if aid:
                        item["id"] = aid; entries.append(item)
                else:
                    cid = str(en.get("clip") or "").strip()[:80]
                    if cid:
                        item["clip"] = cid; entries.append(item)
            if entries:
                pls.append({"id": str(pl.get("id") or f"pl{len(pls)+1}")[:40], "name": name,
                            "loop_all": _bool(pl.get("loop_all"), False), "entries": entries})
        out["playlists"] = pls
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
    elif "mateo_mateo" in ids:
        out["avatar"] = "mateo_mateo"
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
    for key in ("avatar", "private_mode", "live", "mic_enabled", "manual_pause_on_speech", "voice", "voice_es"):
        if key in patch:
            merged[key] = patch[key]
    if isinstance(patch.get("outfits_by_avatar"), dict):
        merged["outfits_by_avatar"] = patch["outfits_by_avatar"]
    if "avatar" in patch:
        merged["avatar"] = patch["avatar"]
    # Outfit selection is stored per avatar. Private outfits are only accepted while
    # private mode is active (existing private access rule); the stored map is kept.
    if "outfit" in patch:
        av = str(merged.get("avatar") or "")
        want = str(patch.get("outfit") or "")
        private_on = _bool(merged.get("private_mode"), False)
        if want in OUTFIT_IDS and (want not in PRIVATE_OUTFITS or private_on):
            om = dict(merged.get("outfits_by_avatar") or {})
            om[av] = want
            merged["outfits_by_avatar"] = om
        merged["outfit"] = want
    else:
        merged["outfit"] = ""
    if isinstance(patch.get("spontaneous"), dict):
        merged["spontaneous"].update(patch["spontaneous"])
    if isinstance(patch.get("activity"), dict):
        merged["activity"].update(patch["activity"])
    if isinstance(patch.get("playlists"), list):
        merged["playlists"] = patch["playlists"]
    if isinstance(patch.get("calibration"), dict):
        merged["calibration"].update(patch["calibration"])
    saved = save(merged)
    # Cylinder avatar/voice/calibration are session-scoped in data/cylinder.json and
    # never rewrite the classic configuration (data/config.json) or its personas.
    return saved


def available_outfits(avatar: str | None = None) -> list[dict[str, Any]]:
    """Outfits that really exist on disk, with private gating metadata."""
    base = config.ASSETS_DIR / "avatar3d"
    out: list[dict[str, Any]] = []
    for o in OUTFITS:
        if avatar:
            if not (base / f"{avatar}_{o['id']}.glb").is_file():
                continue
        out.append(dict(o))
    return out


def public_state() -> dict[str, Any]:
    avatars = available_avatars()
    by_avatar = {a["id"]: [o["id"] for o in available_outfits(a["id"])] for a in avatars}
    dm = desired_mode_state()
    return {
        "config": load(),
        "desired_mode": dm["mode"],
        "desired_mode_revision": dm["revision"],
        "avatars": avatars,
        "voices": available_voices(),
        "outfits": available_outfits(),
        "outfits_by_avatar": by_avatar,
        "projections": [{"id": "cylinder", "name": "Zylinderprojektion (800×1280)"}, {"id": "flat", "name": "Flach / neutral"}],
        "emotions": ["neutral", "freundlich", "fröhlich", "interessiert", "aufmerksam", "nachdenklich", "überrascht", "verlegen", "traurig", "genervt", "verärgert", "müde", "zuneigung"],
    }


def set_runtime(payload: dict[str, Any]) -> dict[str, Any]:
    """Store the latest display heartbeat per display session in memory (never persisted, no secrets)."""
    data = {k: payload.get(k) for k in (
        "connected", "state", "emotion", "avatar", "outfit", "privateMode", "baseClip", "overrideClip", "fps",
        "frameMsAvg", "frameMsP95", "clips", "footY", "rootDrift", "feetGrounded",
        "motionPerSec", "blinkCount", "gestureCount", "rendered", "micEnabled",
        "livePaused", "speaking", "modelReady", "modelLoading", "animationsReady",
        "lastError", "width", "height", "viewport", "userAgent",
        "mouthState", "jawAngleDeg", "lipClosure", "speechMouthActive",
        "activityLevel", "activityId", "activityGroup", "activityPhase", "activityScheduled",
        "posture", "groundContact", "stageX", "stageZ", "stageYawDeg",
        "contactActive", "contactKind", "contactWeight", "contactPenetration", "privateBlocked",
        "bargeInCount", "audioUnderruns", "outputLevel",
        "manual", "manualActive", "manualPlaying", "manualPaused", "manualClip", "manualLabel",
        "manualIndex", "manualCount", "manualLoopAll", "manualLoopClip",
        "clientId", "sessionStart", "build", "lastAckId", "lastAckAction", "lastAckOk", "lastAckTs",
        "mode", "manualPending", "manualStopped", "manualProgress", "manualElapsed", "manualDuration",
        "manualError", "manualPauseOnSpeech", "manualPausedByConv", "manualPauseTrigger", "manualPauseCount", "contactClothVisible", "contactClothGap", "contactClothPenetration", "contactKnuckleGap", "contactEyeClearance", "contactEyesFree", "contactWipeVariant", "hidden")}
    data["ts"] = time.time()
    cid = str(payload.get("clientId") or data.get("clientId") or "").strip()[:80] or "default"
    data["clientId"] = cid
    with _RUNTIME_LOCK:
        _RUNTIMES[cid] = data
        # prune stale sessions (> 10 minutes without heartbeat)
        cutoff = time.time() - 600.0
        for key in [k for k, v in _RUNTIMES.items() if float(v.get("ts") or 0.0) < cutoff]:
            _RUNTIMES.pop(key, None)
        _RUNTIME.clear()
        _RUNTIME.update(data)
    return dict(data)


def _decorate_runtime(raw: dict[str, Any]) -> dict[str, Any]:
    data = dict(raw or {})
    age = (time.time() - float(data.get("ts") or 0.0)) if data else 1e9
    data["age_s"] = round(age, 2)
    data["online"] = bool(data and age <= 12.0)
    connected = bool(data.get("online") and data.get("connected"))
    data["wsConnected"] = connected
    try:
        clips_n = int(data.get("clips") or 0)
    except (TypeError, ValueError):
        clips_n = 0
    data["ready"] = bool(connected and data.get("modelReady") and data.get("animationsReady") and clips_n >= 100)
    manual = data.get("manual") if isinstance(data.get("manual"), dict) else {}
    mode = data.get("mode") or manual.get("mode") or ("manual" if data.get("manualActive") else "live")
    data["mode"] = "manual" if mode == "manual" else "live"
    data["hidden"] = bool(data.get("hidden"))
    data.pop("ts", None)
    return data


def runtime_status(client_id: str | None = None) -> dict[str, Any]:
    """Return the primary display session plus a compact session list.

    Multiple display tabs/devices can run at once. Heartbeats are stored per
    clientId; the primary session prefers a visible, connected, ready display and
    then the newest session, so stale hidden tabs cannot overwrite the active
    control state. Commands can be targeted to the chosen clientId.
    """
    with _RUNTIME_LOCK:
        snaps = [dict(v) for v in _RUNTIMES.values()]
    decorated = [_decorate_runtime(v) for v in snaps]
    # fall back to legacy single runtime if populated directly
    if not decorated and _RUNTIME:
        decorated = [_decorate_runtime(dict(_RUNTIME))]
    def rank(d: dict[str, Any]):
        # Prefer a visible, online display; among visible online displays the newest
        # session wins (so a freshly opened/loading display becomes the target and
        # the control honestly shows "lädt noch" instead of targeting an old tab).
        visible = 0 if d.get("hidden") else 1
        online_flag = 1 if d.get("online") else 0
        ready_flag = 1 if d.get("ready") else 0
        try: ss = float(d.get("sessionStart") or 0.0)
        except (TypeError, ValueError): ss = 0.0
        try: ts = float(d.get("ts") or 0.0)
        except (TypeError, ValueError): ts = 0.0
        return (visible, online_flag, ss if online_flag else 0.0, ready_flag, ts)
    decorated.sort(key=rank, reverse=True)
    chosen = None
    if client_id:
        chosen = next((d for d in decorated if d.get("clientId") == client_id), None)
    if chosen is None:
        chosen = decorated[0] if decorated else {}
    summary = [{k: d.get(k) for k in ("clientId", "online", "wsConnected", "ready", "mode", "manualActive",
                                       "manualClip", "hidden", "age_s", "sessionStart")} for d in decorated[:8]]
    out = dict(chosen)
    out["sessions"] = summary
    return out

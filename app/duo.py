"""Autonomous dual-avatar conversations, dynamic moods, relationships and shared memories (v56).

The engine uses the existing local LLM client (Ollama/LM Studio configured in ``config.llm``) and the existing
per-avatar TTS pipeline (each avatar's own persona voice/tempo/DSP).  It is deliberately lightweight for the
CPU-only Spooky host: short prompts, one-sentence turns, short TTS clips, throttled frequency and no extra
memory-extraction LLM calls.
"""
from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import logging
import random
import re
import time
import uuid
from datetime import datetime
from pathlib import Path

from . import config, db, emotions, living as living_mod, memory as memory_mod, personas, security, tts
from .llm import LLMError, llm_client

log = logging.getLogger("visible.duo")

MOOD_IDS = ("happy", "clingy", "playful", "tired", "bored", "thoughtful", "shy", "annoyed", "flirty")
FREQUENCIES = ("rare", "normal", "frequent")
FREQ_LABELS = {"rare": "Selten", "normal": "Normal", "frequent": "Häufig"}
_FREQ_INTERVAL = {"rare": (150.0, 240.0), "normal": (55.0, 100.0), "frequent": (22.0, 45.0)}

_POSITIVE = ("schön", "schoen", "toll", "wunderbar", "mag", "liebe", "freu", "glücklich", "gluecklich", "lachen",
             "haha", "witzig", "warm", "gut", "super", "danke", "kuscheln", "umarm", "vermiss", "süß", "suess",
             "charmant", "interessant", "spannend", "genau", "freude", "schönsten", "schoensten")
_NEGATIVE = ("nervig", "genervt", "sauer", "wütend", "wuetend", "streit", "hör auf", "hoer auf", "genug", "blöd",
             "bloed", "doof", "traurig", "einsam", "stress", "müde", "muede", "langweilig", "ärger", "aerger",
             "nein", "nicht", "falsch", "egal", "lass mich")
_FLIRT = ("küss", "kuss", "flirt", "hübsch", "huebsch", "charmant", "schatz", "verliebt", "date", "guapo",
          "cariño", "carino", "lächeln", "laecheln", "augen", "nähe", "naehe", "zauberhaft")
_COMFORT = ("keine sorge", "alles gut", "ich bin da", "verstehe", "klingt schwer", "das tut mir", "fühl dich",
            "fuehl dich", "ruhig", "komm her", "lass dich", "trösten", "troesten", "bei dir")
_TEASE = ("na klar", "typisch", "du wieder", "pff", "ach komm", "übertreib", "uebertreib", "frech", "gemein",
          "angeber", "schlawiner", "du bist ja")
_LAUGH_RE = re.compile(r"\b(?:ha(?:ha)+|hi(?:hi)+|he(?:he)+|haha|lach|lacht|lachen|kicher)\b|\[\[/?(?:laugh|lacht|lachen)\]\]", re.I)
_TOPIC_WORDS = ("essen", "kochen", "kaffee", "musik", "tanzen", "sport", "training", "yoga", "meer", "strand",
                "natur", "spazieren", "film", "kino", "buch", "reise", "urlaub", "arbeit", "wetter", "sonne",
                "regen", "abend", "morgen", "nacht", "freunde", "familie", "hund", "katze", "wohnung", "zimmer",
                "schiefer", "plan", "idee", "erinnerung", "traum", "angst", "sorge", "glück", "glueck", "liebe")


def _now_iso(now: float | None = None) -> str:
    return datetime.fromtimestamp(float(now if now is not None else time.time())).isoformat(timespec="seconds")


def _clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, float(v)))


def _runtime(session) -> dict:
    rt = getattr(session, "_duo_runtime", None)
    if not isinstance(rt, dict):
        rt = {}
        try:
            session._duo_runtime = rt
        except Exception:
            pass
    return rt


def _mood_key(avatar: str) -> str:
    return f"duo_mood_{avatar}"


def _rel_key(a: str, b: str) -> str:
    x, y = sorted([str(a), str(b)])
    return f"duo_rel_{x}__{y}"


def _pair_key(a: str, b: str) -> str:
    x, y = sorted([str(a), str(b)])
    return f"{x}__{y}"


def _persona_name(cfg: dict, avatar: str) -> str:
    try:
        return str(config.persona_for(cfg, avatar).get("name") or avatar.replace("_", " ").title())
    except Exception:
        return avatar.replace("_", " ").title()


def _phase_now(now: float | None = None) -> str:
    h = datetime.fromtimestamp(float(now if now is not None else time.time())).hour
    if 5 <= h < 11:
        return "Morgen"
    if 11 <= h < 17:
        return "Tag"
    if 17 <= h < 22:
        return "Abend"
    return "Nacht"


def _default_mood(avatar: str, cfg: dict, now: float | None = None) -> dict:
    prof = living_mod.profile_for(avatar, cfg)
    energy = float(prof.get("energy", 0.65) or 0.65)
    social = float(prof.get("sociability", 0.7) or 0.7)
    h = datetime.fromtimestamp(float(now if now is not None else time.time())).hour
    mood = "happy" if 7 <= h < 18 else ("flirty" if 18 <= h < 23 else "tired")
    if energy < 0.55 and 18 <= h < 23:
        mood = "thoughtful"
    return {"avatar": avatar, "mood": mood, "energy": round(energy, 3), "valence": 0.62,
            "tension": 0.08, "social": round(social, 3), "mood_since": float(now or time.time()),
            "updated_at": float(now or time.time()), "history": [mood]}


def load_mood(avatar: str, cfg: dict | None = None, persist: bool = True, runtime: dict | None = None,
              now: float | None = None) -> dict:
    cfg = cfg or config.load_config()
    raw = None
    if persist:
        try:
            raw = db.get_profile_data(_mood_key(avatar), None)
        except Exception:
            raw = None
    elif runtime is not None:
        raw = runtime.get("mood:" + avatar)
    base = _default_mood(avatar, cfg, now)
    if isinstance(raw, dict):
        for k in ("mood", "energy", "valence", "tension", "social", "mood_since", "updated_at"):
            if k in raw:
                base[k] = raw[k]
        if base.get("mood") not in MOOD_IDS:
            base["mood"] = "happy"
    return base


def save_mood(avatar: str, state: dict, persist: bool = True, runtime: dict | None = None) -> None:
    payload = {k: state.get(k) for k in ("avatar", "mood", "energy", "valence", "tension", "social",
                                         "mood_since", "updated_at", "history")}
    payload["avatar"] = avatar
    payload["history"] = (state.get("history") or [])[-8:]
    if persist:
        try:
            db.set_profile_data(_mood_key(avatar), payload)
        except Exception:
            pass
    elif runtime is not None:
        runtime["mood:" + avatar] = payload


def _initial_affinity(a: str, b: str, cfg: dict) -> float:
    pa = config.persona_for(cfg, a)
    pb = config.persona_for(cfg, b)
    ta = set(re.findall(r"[a-zäöüß]{4,}", (str(pa.get("traits") or "") + " " + str(pa.get("likes") or "")).lower()))
    tb = set(re.findall(r"[a-zäöüß]{4,}", (str(pb.get("traits") or "") + " " + str(pb.get("likes") or "")).lower()))
    overlap = len(ta & tb) / max(1, min(len(ta), len(tb)))
    seed = int(hashlib.sha256(f"{min(a, b)}|{max(a, b)}".encode()).hexdigest()[:8], 16)
    jitter = (seed % 17) - 8
    return round(max(25.0, min(82.0, 48.0 + overlap * 26.0 + jitter)), 1)


def default_relationship(a: str, b: str, cfg: dict, now: float | None = None) -> dict:
    aff = _initial_affinity(a, b, cfg)
    pa = config.persona_for(cfg, a); pb = config.persona_for(cfg, b)
    overlap = len(set(re.findall(r"[a-zäöüß]{4,}", str(pa.get("traits") or "").lower())) & set(re.findall(r"[a-zäöüß]{4,}", str(pb.get("traits") or "").lower())))
    return {"a": a, "b": b, "affinity": aff, "familiarity": 0.0, "tension": 0.06,
            "friendship": round(_clamp(0.25 + aff / 180.0 + overlap * 0.03, 0.05, 0.9), 3),
            "trust": round(_clamp(0.35 + aff / 250.0, 0.1, 0.9), 3),
            "humor_sync": round(_clamp(0.2 + overlap * 0.04, 0.05, 0.85), 3),
            "teases": 0, "disagreements": 0, "supports": 0, "appointments": [],
            "turns": 0, "conversations": 0, "shared_memories": [], "shared_activity_log": [],
            "recent_lines": [], "topics": [], "last_at": float(now or 0.0), "last_speaker": ""}


def load_relationship(a: str, b: str, cfg: dict | None = None, persist: bool = True,
                      runtime: dict | None = None, now: float | None = None) -> dict:
    cfg = cfg or config.load_config()
    raw = None
    if persist:
        try:
            raw = db.get_profile_data(_rel_key(a, b), None)
        except Exception:
            raw = None
    elif runtime is not None:
        raw = runtime.get("rel:" + _pair_key(a, b))
    base = default_relationship(a, b, cfg, now)
    if isinstance(raw, dict):
        for k in ("affinity", "familiarity", "tension", "turns", "conversations", "last_at", "last_speaker",
                  "friendship", "trust", "humor_sync", "teases", "disagreements", "supports"):
            if k in raw:
                base[k] = raw[k]
        for k in ("shared_memories", "shared_activity_log", "recent_lines", "topics", "appointments"):
            if isinstance(raw.get(k), list):
                base[k] = raw[k]
    base["a"], base["b"] = a, b
    base["affinity"] = float(_clamp(base.get("affinity", 50.0), 5.0, 95.0))
    base["tension"] = float(_clamp(base.get("tension", 0.06), 0.0, 1.0))
    base["familiarity"] = float(max(0.0, base.get("familiarity", 0.0)))
    for k, default in (("friendship", 0.3), ("trust", 0.4), ("humor_sync", 0.25)):
        base[k] = round(float(_clamp(base.get(k, default), 0.0, 1.0)), 3)
    for k in ("teases", "disagreements", "supports"):
        try:
            base[k] = max(0, int(base.get(k, 0) or 0))
        except Exception:
            base[k] = 0
    if not isinstance(base.get("appointments"), list):
        base["appointments"] = []
    return base


def save_relationship(rel: dict, persist: bool = True, runtime: dict | None = None) -> None:
    rel["shared_memories"] = (rel.get("shared_memories") or [])[-40:]
    rel["shared_activity_log"] = (rel.get("shared_activity_log") or [])[-60:]
    rel["recent_lines"] = (rel.get("recent_lines") or [])[-12:]
    rel["topics"] = (rel.get("topics") or [])[-20:]
    rel["appointments"] = (rel.get("appointments") or [])[-12:]
    if persist:
        try:
            db.set_profile_data(_rel_key(rel["a"], rel["b"]), rel)
        except Exception:
            pass
    elif runtime is not None:
        runtime["rel:" + _pair_key(rel["a"], rel["b"])] = rel


def add_shared_memory(rel: dict, text: str, kind: str = "moment", now: float | None = None) -> None:
    text = re.sub(r"\s+", " ", str(text or "")).strip()[:220]
    if len(text) < 6:
        return
    norm = re.sub(r"[^a-zäöüß0-9 ]", "", text.lower())
    mems = rel.setdefault("shared_memories", [])
    for m in mems[-12:]:
        other = re.sub(r"[^a-zäöüß0-9 ]", "", str(m.get("text") or "").lower())
        if other == norm or (norm and (norm in other or other in norm)):
            return
    mems.append({"text": text, "kind": kind, "ts": float(now if now is not None else time.time()),
                 "date": _now_iso(now)})


def record_shared_activity(rel: dict, activity: dict | None, *, kind: str = "activity", scene: str = "",
                           source: str = "social", now: float | None = None) -> dict | None:
    """Persist an actually performed shared activity (never invented) for memory recall."""
    if not isinstance(activity, dict):
        return None
    now = float(now if now is not None else time.time())
    aid = str(activity.get("id") or activity.get("activity") or "").strip()[:80]
    name = str(activity.get("name") or activity.get("activity_name") or aid or "gemeinsame Zeit").strip()[:120]
    scene = str(scene or activity.get("scene") or "").strip()[:40]
    log = rel.setdefault("shared_activity_log", [])
    if log:
        last = log[-1]
        if (last.get("id") == aid and abs(now - float(last.get("ts") or 0)) < 2.0):
            return last
    entry = {"id": aid, "name": name, "kind": str(kind or "activity")[:30], "scene": scene,
             "source": str(source or "social")[:30], "ts": now, "date": _now_iso(now)}
    log.append(entry)
    rel["shared_activity_log"] = log[-60:]
    add_shared_memory(rel, f"Gemeinsam {name} erlebt.", kind or "activity", now=now)
    return entry


def note_appointment(rel: dict, text: str, context: dict | None = None, now: float | None = None) -> dict | None:
    """Record an actual conversational agreement/plan (only if the line contains a real future plan marker)."""
    txt = re.sub(r"\s+", " ", str(text or "")).strip()[:160]
    if len(txt) < 8 or not re.search(r"\b(wollen wir|lass uns|lasst uns|verabreden|treffen wir|später|spaeter|heute abend|morgen|gemeinsam)\b", txt.lower()):
        return None
    if not re.search(r"\b(wollen wir|lass uns|lasst uns|verabreden|treffen wir|planen|machen wir)\b", txt.lower()):
        return None
    now = float(now if now is not None else time.time())
    ctx = context or {}
    appts = rel.setdefault("appointments", [])
    key = re.sub(r"[^a-zäöüß0-9 ]", "", txt.lower())
    if any(re.sub(r"[^a-zäöüß0-9 ]", "", str(a.get("text") or "").lower()) == key for a in appts[-6:]):
        return appts[-1]
    entry = {"text": txt, "scene": str(ctx.get("scene") or ""), "phase": str(ctx.get("phase") or ""),
             "ts": now, "date": _now_iso(now), "status": "planned"}
    appts.append(entry)
    rel["appointments"] = appts[-12:]
    return entry


def recall_memories(rel: dict, context: dict | None = None, limit: int = 3) -> list[str]:
    """Return actual stored memories relevant to the current situation (no fabrication)."""
    context = context or {}
    hay = " ".join(str(context.get(k) or "") for k in ("scene", "scene_label", "phase", "phase_label",
                                                       "activity_id", "activity_name", "daypart")).lower()
    words = {w for w in re.findall(r"[a-zäöüß]{4,}", hay)}
    scored: list[tuple[float, float, str]] = []
    seen: set[str] = set()
    for entry in (rel.get("shared_activity_log") or [])[-20:]:
        text = f"Gemeinsam {entry.get('name') or 'etwas Schönes'} erlebt."
        norm = re.sub(r"[^a-zäöüß0-9 ]", "", text.lower())
        if norm in seen:
            continue
        seen.add(norm)
        s = 0.5 + (0.25 if str(entry.get("scene") or "").lower() in hay else 0.0)
        if str(entry.get("name") or "").lower() in hay:
            s += 0.5
        scored.append((s, float(entry.get("ts") or 0), text))
    for mem in (rel.get("shared_memories") or [])[-30:]:
        text = str(mem.get("text") or "").strip()
        if not text:
            continue
        norm = re.sub(r"[^a-zäöüß0-9 ]", "", text.lower())
        if norm in seen:
            continue
        seen.add(norm)
        low = text.lower()
        hits = sum(1 for w in words if len(w) >= 4 and w in low)
        s = 0.3 + hits * 0.35 + (0.15 if mem.get("kind") in ("activity", "conversation", "laugh", "comfort") else 0.0)
        scored.append((s, float(mem.get("ts") or 0), text))
    scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
    return [x[2][:180] for x in scored[:max(0, int(limit))]]


def _extract_topics(text: str) -> list[str]:
    low = str(text or "").lower()
    return [w for w in _TOPIC_WORDS if w in low][:4]


def analyze_line(text: str) -> dict:
    low = str(text or "").lower()
    pos = sum(1 for w in _POSITIVE if w in low)
    neg = sum(1 for w in _NEGATIVE if w in low)
    flirt = sum(1 for w in _FLIRT if w in low)
    comfort = sum(1 for w in _COMFORT if w in low)
    tease = sum(1 for w in _TEASE if w in low)
    laugh = bool(_LAUGH_RE.search(low))
    question = "?" in low
    topics = _extract_topics(low)
    return {"positive": pos, "negative": neg, "flirt": flirt, "comfort": comfort, "tease": tease,
            "laugh": laugh, "question": question, "topics": topics}


def update_mood(state: dict, avatar: str, cfg: dict, event: str, *, phase: str = "", activity: dict | None = None,
                text: str = "", partner_affinity: float = 50.0, now: float | None = None,
                delta_energy: float = 0.0, delta_valence: float = 0.0, delta_tension: float = 0.0) -> dict:
    now = float(now if now is not None else time.time())
    prof = living_mod.profile_for(avatar, cfg)
    base_energy = float(prof.get("energy", 0.65) or 0.65)
    base_social = float(prof.get("sociability", 0.7) or 0.7)
    energy = float(state.get("energy", base_energy))
    valence = float(state.get("valence", 0.62))
    tension = float(state.get("tension", 0.08))
    social = float(state.get("social", base_social))
    # gentle relaxation toward baseline
    energy += (base_energy - energy) * 0.10
    valence += (0.62 - valence) * 0.06
    tension *= 0.86
    social += (base_social - social) * 0.08
    energy += delta_energy
    valence += delta_valence
    tension += delta_tension
    act = activity or {}
    aid = str(act.get("id") or "")
    cat = str(act.get("category") or "")
    phase_l = str(phase or "").lower()
    if event == "activity":
        if cat in ("tanz", "fitness") or any(k in aid for k in ("dance", "yoga", "sport", "workout", "lauf")):
            energy += 0.14; valence += 0.10
        elif cat in ("telefon",) or "phone" in aid:
            social -= 0.06; energy -= 0.02
        elif cat in ("sitzen", "gespraech", "beziehung") or any(k in aid for k in ("sit", "sofa", "relax", "talk")):
            valence += 0.06; social += 0.05; energy -= 0.03
        elif any(k in aid for k in ("sleep", "waking", "aufwachen", "reclined")):
            energy -= 0.22; social -= 0.08
    elif event in ("turn", "listen"):
        an = analyze_line(text)
        pos = min(3, an["positive"]); neg = min(3, an["negative"])
        valence += 0.05 * pos + 0.07 * an["flirt"] + 0.06 * an["comfort"] - 0.10 * neg
        energy += 0.03 * (1 if an["laugh"] or an["tease"] else 0) - 0.02 * neg
        tension += 0.11 * neg - 0.04 * an["comfort"] - 0.02 * an["laugh"]
        social += 0.05 * (1 if an["question"] or an["flirt"] else 0)
        if event == "listen":
            valence += 0.02 * pos
    elif event == "user":
        valence += 0.10; social += 0.08; energy += 0.03; tension *= 0.7
    if phase_l in ("sleep",):
        energy -= 0.20; social -= 0.08
    elif phase_l in ("wakeup",):
        energy -= 0.08; valence += 0.03
    elif phase_l in ("leisure", "relaxation", "wind_down"):
        energy -= 0.03; valence += 0.03
    elif phase_l == "sport":
        energy += 0.08
    hour = datetime.fromtimestamp(now).hour
    if hour >= 23 or hour < 6:
        energy -= 0.08
    elif 7 <= hour < 12:
        valence += 0.04
    elif 19 <= hour < 23:
        valence += 0.03
    energy = _clamp(energy, 0.05, 1.0)
    valence = _clamp(valence, 0.0, 1.0)
    tension = _clamp(tension, 0.0, 1.0)
    social = _clamp(social, 0.05, 1.0)
    # choose mood with continuity and contextual cues
    aff = _clamp(partner_affinity / 100.0)
    an = analyze_line(text) if text else {"positive": 0, "negative": 0, "flirt": 0, "comfort": 0, "tease": 0,
                                           "laugh": False, "question": False, "topics": []}
    cur_mood = str(state.get("mood") or "happy")
    scores = {m: 0.0 for m in MOOD_IDS}
    if cur_mood in scores:
        scores[cur_mood] += 1.05 + (0.25 if now - float(state.get("mood_since") or 0) < 45 else 0.0)
    scores["happy"] += 0.25 + valence * 1.1 + energy * 0.35
    scores["playful"] += 0.15 + energy * 0.75 + social * 0.45 + (0.45 if an["tease"] or an["laugh"] else 0)
    scores["flirty"] += 0.05 + aff * 0.95 + valence * 0.45 + (0.55 if an["flirt"] else 0)
    scores["clingy"] += 0.05 + aff * 0.85 + social * 0.35 + (0.40 if an["comfort"] or event == "user" else 0) - energy * 0.20
    scores["tired"] += (1.0 - energy) * 1.15 + (0.45 if phase_l in ("sleep", "wind_down") else 0) + (0.25 if hour >= 23 or hour < 6 else 0)
    scores["bored"] += (1.0 - energy) * 0.55 + (1.0 - social) * 0.65 + (0.30 if phase_l in ("leisure", "relaxation") else 0) + (0.25 if an["question"] and "?" in text and not an["positive"] else 0)
    scores["thoughtful"] += 0.15 + (1.0 - abs(valence - 0.55) * 2.0) * 0.35 + (0.40 if an["question"] or "eigentlich" in text.lower() else 0) + (0.18 if 14 <= hour < 19 else 0)
    scores["shy"] += 0.05 + (0.55 if an["flirt"] and energy < 0.65 else 0) + (0.30 if "verlegen" in text.lower() or "peinlich" in text.lower() else 0) + max(0.0, aff - 0.55) * 0.25
    scores["annoyed"] += tension * 1.55 + (0.50 if an["negative"] else 0) - valence * 0.15
    # deterministic small variation per 30s slot avoids mechanical switching while allowing freshness
    slot = int(now // 30)
    rng = random.Random(int(hashlib.sha256(f"{avatar}:{slot}".encode()).hexdigest()[:8], 16))
    for m in scores:
        scores[m] += rng.uniform(0.0, 0.10)
    new_mood = max(scores, key=lambda k: scores[k])
    if new_mood != cur_mood and scores[new_mood] < scores.get(cur_mood, 0) + 0.18:
        new_mood = cur_mood
    state.update({"avatar": avatar, "mood": new_mood, "energy": round(energy, 3), "valence": round(valence, 3),
                  "tension": round(tension, 3), "social": round(social, 3), "updated_at": now})
    if new_mood != cur_mood:
        state["mood_since"] = now
        hist = list(state.get("history") or [])
        hist.append(new_mood)
        state["history"] = hist[-8:]
    return state


def update_relationship(rel: dict, event: str, *, speaker: str = "", listener: str = "", text: str = "",
                        kind: str = "", activity: dict | None = None, now: float | None = None) -> dict:
    now = float(now if now is not None else time.time())
    an = analyze_line(text) if text else {"positive": 0, "negative": 0, "flirt": 0, "comfort": 0, "tease": 0,
                                           "laugh": False, "question": False, "topics": []}
    aff = float(rel.get("affinity", 50.0))
    fam = float(rel.get("familiarity", 0.0))
    ten = float(rel.get("tension", 0.06))
    friendship = float(rel.get("friendship", 0.3) or 0.3)
    trust = float(rel.get("trust", 0.4) or 0.4)
    humor_sync = float(rel.get("humor_sync", 0.25) or 0.25)
    if event == "activity":
        fam += 1.0
        aff += 0.7 if kind in ("dialog", "couple", "dance", "fitness", "bed") else 0.25
        ten *= 0.88
        friendship += 0.05 if kind in ("dialog", "couple", "dance", "fitness", "bed", "shared") else 0.02
        trust += 0.03
        if activity and kind in ("couple", "dialog", "dance", "fitness", "bed", "shared"):
            record_shared_activity(rel, activity, kind=kind or "activity",
                                   scene=str(activity.get("scene") or ""), source="conversation", now=now)
    elif event == "turn":
        fam += 0.45
        aff += 0.45 * min(2, an["positive"]) + 0.55 * an["flirt"] + 0.45 * an["comfort"] + 0.25 * an["tease"] - 0.75 * min(2, an["negative"])
        ten += 0.16 * an["negative"] - 0.07 * an["comfort"] - 0.04 * an["laugh"]
        if an["tease"] or an["laugh"]:
            rel["teases"] = int(rel.get("teases", 0) or 0) + (1 if an["tease"] else 0)
            humor_sync += 0.05 if an["laugh"] else 0.025
        if an["negative"]:
            rel["disagreements"] = int(rel.get("disagreements", 0) or 0) + 1
            friendship -= 0.02
        if an["comfort"] or an["positive"]:
            rel["supports"] = int(rel.get("supports", 0) or 0) + (1 if an["comfort"] else 0)
            trust += 0.04 if an["comfort"] else 0.015
        if an["positive"] or an["flirt"]:
            friendship += 0.02
        rel["turns"] = int(rel.get("turns", 0) or 0) + 1
        if an["topics"]:
            topics = list(rel.get("topics") or [])
            for t in an["topics"]:
                if t in topics:
                    topics.remove(t)
                topics.append(t)
            rel["topics"] = topics[-20:]
        if text:
            add_line(rel, speaker or "a", text, now)
            if an["laugh"]:
                add_shared_memory(rel, f"Zusammen gelacht: „{text[:90]}“", "laugh", now)
            elif an["comfort"]:
                add_shared_memory(rel, f"Getröstet: „{text[:90]}“", "comfort", now)
    elif event == "user":
        fam += 0.25
        aff += 0.35
        ten *= 0.85
        if text:
            add_line(rel, "user", text, now)
    rel["affinity"] = round(_clamp(aff, 5.0, 95.0), 1)
    rel["familiarity"] = round(max(0.0, fam), 2)
    rel["tension"] = round(_clamp(ten, 0.0, 1.0), 3)
    rel["friendship"] = round(_clamp(friendship, 0.0, 1.0), 3)
    rel["trust"] = round(_clamp(trust, 0.0, 1.0), 3)
    rel["humor_sync"] = round(_clamp(humor_sync, 0.0, 1.0), 3)
    rel["last_at"] = now
    if speaker:
        rel["last_speaker"] = speaker
    return rel


def add_line(rel: dict, speaker: str, text: str, now: float | None = None) -> None:
    text = re.sub(r"\s+", " ", str(text or "")).strip()[:260]
    if not text:
        return
    lines = rel.setdefault("recent_lines", [])
    lines.append({"speaker": speaker, "text": text, "ts": float(now if now is not None else time.time())})
    rel["recent_lines"] = lines[-12:]


def summarize_conversation(rel: dict, lines: list[dict], context: dict, now: float | None = None) -> None:
    if not lines:
        return
    rel["conversations"] = int(rel.get("conversations", 0) or 0) + 1
    first = lines[0].get("text", "")[:70]
    last = lines[-1].get("text", "")[:70]
    place = context.get("scene_label") or context.get("scene") or "zusammen"
    topic = ""
    for ln in lines:
        tp = _extract_topics(ln.get("text", ""))
        if tp:
            topic = tp[0]
            break
    if topic:
        mem = f"Gespräch {place} über {topic}: „{first}“ … „{last}“"
    else:
        mem = f"Gespräch {place}: „{first}“ … „{last}“"
    add_shared_memory(rel, mem, "conversation", now)


def _clean_line(text: str, speaker_name: str = "", listener_name: str = "") -> str:
    t = tts.sanitize_for_speech(text or "")
    t = re.sub(r"^\s*(?:\*\*|__)?\s*[A-Za-zÄÖÜäöüß ]{2,24}\s*:\s*", "", t)
    t = re.sub(r"[*_`#]+", "", t)
    t = re.sub(r"[„“”«»\"]", "", t)
    t = t.strip().strip("'").strip()
    if not t:
        return ""
    # keep one spoken sentence (short natural turn)
    m = re.search(r"^(.{4,190}?[.!?…]+)(?:\s|$)", t)
    if m:
        t = m.group(1).strip()
    t = re.sub(r"\s+", " ", t).strip()
    if len(t) > 170:
        t = t[:167].rsplit(" ", 1)[0] + "…"
    return t


def _similar(a: str, b: str) -> bool:
    na = re.sub(r"[^a-zäöüß0-9 ]", "", (a or "").lower()).split()
    nb = re.sub(r"[^a-zäöüß0-9 ]", "", (b or "").lower()).split()
    if not na or not nb:
        return False
    sa, sb = set(na), set(nb)
    return len(sa & sb) / max(1, len(sa | sb)) >= 0.66


def _too_similar(text: str, recent: list[str]) -> bool:
    return any(_similar(text, r) for r in recent[-10:])


def _relation_phrase(rel: dict) -> str:
    aff = float(rel.get("affinity", 50.0))
    ten = float(rel.get("tension", 0.0))
    fam = float(rel.get("familiarity", 0.0))
    if ten >= 0.45:
        base = "leicht angespannt, aber noch freundschaftlich"
    elif aff >= 75:
        base = "sehr vertraut, warm und innig"
    elif aff >= 60:
        base = "vertraut und herzlich"
    elif aff >= 45:
        base = "freundschaftlich und offen"
    else:
        base = "noch etwas distanziert und vorsichtig"
    if fam >= 12:
        base += ", kennen sich schon gut"
    elif fam <= 2:
        base += ", lernen sich gerade erst kennen"
    try:
        fr = float(rel.get("friendship", 0.3) or 0.3)
        tr = float(rel.get("trust", 0.4) or 0.4)
        hs = float(rel.get("humor_sync", 0.25) or 0.25)
        if fr >= 0.65:
            base += ", freundschaftlich eng"
        elif fr <= 0.22:
            base += ", noch vorsichtig freundschaftlich"
        if tr >= 0.72:
            base += ", vertrauensvoll"
        if hs >= 0.58:
            base += ", teilen denselben Humor"
    except Exception:
        pass
    return base


def _mood_hint(avatar: str, mood_state: dict, cfg: dict) -> str:
    e = emotions.EMOTIONS.get(mood_state.get("mood"), emotions.EMOTIONS.get("happy", {}))
    hint = re.split(r"(?<=[.!?])\s+", str(e.get("hint") or "").strip(), maxsplit=1)[0][:110]
    return f"{_persona_name(cfg, avatar)} ist {e.get('label', mood_state.get('mood'))}: {hint}"


def _choose_goal(context: dict, rel: dict, mood_s: dict, mood_l: dict, speaker_role: str, rng: random.Random) -> str:
    aff = float(rel.get("affinity", 50.0)); ten = float(rel.get("tension", 0.0))
    ms = mood_s.get("mood"); ml = mood_l.get("mood")
    scene = str(context.get("scene") or "living")
    # v72: individual humour/social habits shape conversational goals (local, deterministic).
    try:
        sp = str(mood_s.get("avatar") or "")
        b = personas.behavior_profile(None, sp)
        hay = (b.get("humor", "") + " " + b.get("traits", "") + " " + b.get("social_habits", "")).lower()
        if any(k in hay for k in ("frech", "trocken", "sarkast", "wortspiel", "albern", "humor")):
            if rng.random() < 0.35:
                return rng.choice(["joke", "tease"])
        if any(k in hay for k in ("fürsorg", "warmherzig", "treu", "tröst", "aufmerksam")):
            if ms in ("tired", "thoughtful", "shy") and rng.random() < 0.4:
                return rng.choice(["comfort", "reflect"])
        if any(k in hay for k in ("direkt", "diskutiert", "wettbewerb", "herausford")):
            if rng.random() < 0.3:
                return rng.choice(["plan", "tease", "encourage"])
    except Exception:
        pass
    if context.get("include_user") and context.get("user_present") and rng.random() < 0.28:
        return "invite_user"
    if ten >= 0.45 or ms == "annoyed":
        return rng.choice(["reconcile", "tease", "reflect"])
    if ms in ("flirty", "clingy") or ml in ("flirty", "shy"):
        return rng.choice(["flirt", "tease", "comfort"])
    if ms == "tired" or ml == "tired":
        return rng.choice(["comfort", "reflect"])
    if ms == "playful" or ml == "playful":
        return rng.choice(["joke", "tease", "laugh"])
    if ms == "bored":
        return rng.choice(["plan", "observe", "tease"])
    if ms == "thoughtful":
        return rng.choice(["reflect", "plan"])
    if scene == "fitness":
        return rng.choice(["encourage", "joke", "plan"])
    if scene in ("sofa", "bedroom"):
        return rng.choice(["comfort", "reflect", "flirt", "plan"])
    if context.get("activity_name"):
        return rng.choice(["observe", "plan", "joke", "comfort"])
    return rng.choice(["smalltalk", "plan", "reflect", "tease"])


_GOAL_HINT = {
    "reconcile": "Kläre die kleine Spannung behutsam, ohne schulmeisterlich zu klingen.",
    "tease": "Neckisch und liebevoll aufziehen, mit einem Augenzwinkern.",
    "reflect": "Eine ruhige, nachdenkliche Beobachtung oder Frage einbringen.",
    "flirt": "Charmant und leicht flirtend reagieren, respektvoll und warm.",
    "comfort": "Einfühlsam trösten oder beruhigen.",
    "joke": "Einen kleinen, natürlichen Scherz machen und gemeinsam lachen.",
    "laugh": "Leicht und fröhlich reagieren, gern mit Lachen.",
    "plan": "Eine kleine gemeinsame Idee für den Moment vorschlagen.",
    "observe": "Eine konkrete Beobachtung zur aktuellen Situation teilen.",
    "encourage": "Den anderen motivieren und anfeuern.",
    "smalltalk": "Locker und persönlich auf die Situation eingehen.",
    "invite_user": "Beziehe den anwesenden Nutzer mit einer kurzen, natürlichen Frage oder Einladung ein, ohne zu aufdringlich zu sein.",
}

_FALLBACK_LINES = {
    "happy": ["Weißt du, genau in diesem Moment fühle ich mich richtig wohl mit dir.",
              "Das eben war schön – ich mag diese ruhige Stimmung zwischen uns.",
              "Ich glaube, heute wird noch ein richtig guter Tag."],
    "playful": ["Pass auf, sonst muss ich dich gleich ein bisschen aufziehen.",
                "Du bist heute aber besonders mutig, hm?",
                "Na gut, ich lasse mich überreden – aber nur weil du es bist."],
    "tired": ["Mir fallen fast die Augen zu, aber ich bleibe noch ein bisschen bei dir.",
              "Lass uns einfach kurz still sein, das tut gerade gut.",
              "Ich bin müde, aber deine Nähe hält mich noch wach."],
    "bored": ["Sag mal, wird es hier nicht langsam ein bisschen zu ruhig?",
              "Ich hätte Lust auf etwas Neues – hast du eine Idee?",
              "Wir könnten doch endlich mal etwas zusammen unternehmen."],
    "thoughtful": ["Ich frage mich gerade, wie sich der Tag für dich anfühlt.",
                   "Manchmal liegt das Schönste in diesen kleinen Momenten.",
                   "Erzähl mir, was dir heute durch den Kopf geht."],
    "shy": ["Ähm … ich weiß nicht genau, warum ich gerade so verlegen bin.",
            "Das war jetzt ein bisschen viel, oder?",
            "Ich sag es lieber leise: Ich fand das gerade schön."],
    "annoyed": ["Komm, so ganz stimmt das jetzt aber nicht.",
                "Du machst es mir gerade nicht leicht, ruhig zu bleiben.",
                "Lass uns das kurz klären, ja?"],
    "flirty": ["Du siehst heute wirklich verdammt gut aus, weißt du das?",
               "Wenn du so schaust, vergesse ich fast, was ich sagen wollte.",
               "Komm ein Stück näher, dann erzähle ich dir ein Geheimnis."],
    "clingy": ["Bleib noch ein bisschen bei mir, ja?",
               "Ich mag es, wenn du so nah bist.",
               "Versprich mir, dass du nicht gleich gehst."],
}


_CONTEXT_FALLBACK = {
    "kitchen": ["Riecht das hier nicht schon richtig gut?", "Magst du auch noch etwas davon probieren?",
                "Kochen macht zu zweit gleich mehr Spaß, finde ich.", "Lass uns danach kurz zusammen aufräumen."],
    "sauna": ["Tut das gut nach einem langen Tag, oder?", "Nur kurz noch die Wärme genießen, dann kühlen wir uns ab.",
              "Danach sollten wir uns wirklich eine ruhige Minute gönnen."],
    "fitness": ["Das hat sich gelohnt – spürst du das auch?", "Schön, dass du mitgemacht hast, weiter so.",
                "Danach tut eine kalte Dusche bestimmt gut."],
    "bathroom": ["Beeil dich nicht, ich warte gern kurz.", "Danach frühstücken wir in Ruhe, ja?"],
    "bedroom": ["Der Tag war lang, aber irgendwie auch schön.", "Noch ein bisschen reden, bevor wir schlafen?"],
    "study": ["Die Arbeit zieht sich heute ganz schön.", "Nach dieser Aufgabe brauche ich wirklich eine Pause."],
    "living": ["Es ist schön, einfach mal zusammen hier zu sitzen.", "Was hältst du davon, später etwas zusammen zu machen?",
               "Ich genieße gerade diese ruhige Stimmung mit dir."],
    "sofa": ["Komm, rück ein Stück – so ist es gemütlicher.", "Worüber hast du heute noch nachgedacht?"],
    "default": ["Erzähl mal, was dich gerade beschäftigt.", "Ich höre dir gern zu, wirklich.",
                "Manchmal sind diese kleinen Momente genau das Richtige."],
}


def _fallback_line(speaker_avatar: str, listener_avatar: str, mood_s: dict, goal: str, recent: list[str],
                   rng: random.Random, cfg: dict, context: dict | None = None) -> str:
    context = context or {}
    # v72: personality-specific fallback lines (humour, interests, social habits).
    try:
        pline = personas.fallback_line(cfg, speaker_avatar, goal, recent, rng)
        if pline and not _too_similar(pline, recent):
            return pline
    except Exception:
        pass
    if goal == "invite_user":
        pool = ["Was meinst du dazu?", "Kommst du auch dazu?", "Möchtest du mitmachen?",
                "Wie siehst du das?", "Hast du Lust, mitzukommen?"]
        for line in pool:
            if not _too_similar(line, recent):
                return line
    scene = str(context.get("scene") or "").lower()
    mood = str(mood_s.get("mood") or "happy")
    lname = _persona_name(cfg, listener_avatar)
    pools = [list(_CONTEXT_FALLBACK.get(scene, [])), list(_FALLBACK_LINES.get(mood, _FALLBACK_LINES["happy"])),
             list(_CONTEXT_FALLBACK["default"])]
    rng.shuffle(pools)
    for pool in pools:
        rng.shuffle(pool)
        for line in pool:
            cand = line.replace("{name}", lname).replace("{activity}", str(context.get("activity_name") or ""))
            if cand and not _too_similar(cand, recent):
                return cand
    # Guaranteed fresh variation even after a very long session (no identical repeat).
    templates = ["Weißt du, {name}, ich sehe das gerade ein kleines bisschen anders.",
                 "{name}, lass uns kurz durchatmen und dann weiterreden.",
                 "Ich glaube, wir sollten das einfach gemeinsam angehen, {name}.",
                 "Sag mal, {name}, was würde dir jetzt am meisten guttun?"]
    for _ in range(6):
        cand = rng.choice(templates).replace("{name}", lname)
        if not _too_similar(cand, recent):
            return cand
    return f"Ich bin gerade einfach gern mit dir zusammen, {lname}."


def build_conversation_prompt(cfg: dict, *, speaker_avatar: str, listener_avatar: str, context: dict,
                              rel: dict, mood_s: dict, mood_l: dict, recent_lines: list[dict], goal: str,
                              user_line: str = "") -> list[dict]:
    sp = config.persona_for(cfg, speaker_avatar)
    lp = config.persona_for(cfg, listener_avatar)
    sname = str(sp.get("name") or _persona_name(cfg, speaker_avatar))
    lname = str(lp.get("name") or _persona_name(cfg, listener_avatar))
    sp_block = personas.compact_line(cfg, speaker_avatar, limit=220)
    lp_block = personas.compact_line(cfg, listener_avatar, limit=150)
    sys = (
        f"Du bist {sname}, ein echter Gesprächspartner mit eigener Persönlichkeit. "
        f"Charakter: {str(sp.get('traits') or 'warm, aufmerksam')[:180]}. "
        f"Sprechstil: {str(sp.get('speech_style') or 'natürlich, warm')[:120]}. "
        f"Du magst: {str(sp.get('likes') or '')[:90]}. Du magst nicht: {str(sp.get('dislikes') or '')[:70]}. "
        + (f"Individuelle Eigenheiten: {sp_block}. " if sp_block else "") +
        f"Du sprichst gerade mit {lname}" + (f" (Eigenheiten: {lp_block}). " if lp_block else ". ") +
        "Du kennst deinen eigenen Wissensstand und deine Rolle; erfinde keine gemeinsamen Erlebnisse. "
        "Antworte in genau einem kurzen, natürlichen deutschen Satz (höchstens 16 Wörter). "
        "Keine Begrüßung, keine Floskeln, kein Markdown, keine Emojis, keine Sternchen, keine Erklärungen. "
        "Reagiere direkt auf das, was der andere gerade gesagt hat, und wiederhole nicht, was schon gesagt wurde. "
        "Du darfst necken, trösten, lachen, respektvoll widersprechen oder leicht flirten, wenn es zur Situation, Beziehung und deiner Stimmung passt. "
        "Vermeide erzwungene Konflikte und bleibe immer bei deiner eigenen Persönlichkeit und Meinung."
    )
    memories = [str(m.get("text") or "") for m in (rel.get("shared_memories") or [])[-4:]]
    for recalled in recall_memories(rel, context, limit=3):
        if recalled not in memories:
            memories.append(recalled)
    try:
        mb = memory_mod.context_for_turn(context.get("activity_name") or context.get("scene") or "",
                                         cfg, avatar=speaker_avatar, companion=listener_avatar,
                                         scene=str(context.get("scene") or ""),
                                         activity=str(context.get("activity_name") or ""), max_chars=260)
        if mb:
            for ln in mb.splitlines()[1:][:2]:
                txt = ln.strip("- ").strip()
                if txt and txt not in memories:
                    memories.append(txt[:140])
    except Exception:
        pass
    memories = memories[-6:]
    lines_txt = []
    for ln in recent_lines[-6:]:
        who = ln.get("name") or ("Nutzer" if ln.get("speaker") == "user" else ln.get("speaker", ""))
        lines_txt.append(f"{who}: {ln.get('text', '')}")
    ctx_parts = [
        f"Situation: {context.get('phase_label') or context.get('phase') or 'Alltag'} · {context.get('scene_label') or context.get('scene') or 'Wohnbereich'}"
        + (f" · gerade: {context.get('activity_name')}" if context.get("activity_name") else "") + ".",
        f"Tageszeit: {context.get('daypart') or _phase_now()}.",
        f"Beziehung: {_relation_phrase(rel)} (Sympathie {int(round(float(rel.get('affinity', 50))))}/100, Freundschaft {int(round(float(rel.get('friendship', 0.3))*100))}/100, Vertrauen {int(round(float(rel.get('trust', 0.4))*100))}/100, Humor-Sync {int(round(float(rel.get('humor_sync', 0.25))*100))}/100).",
        f"Deine Stimmung: {emotions.EMOTIONS.get(mood_s.get('mood'), {}).get('label', mood_s.get('mood'))} – {_mood_hint(speaker_avatar, mood_s, cfg)}",
        f"Stimmung von {lname}: {emotions.EMOTIONS.get(mood_l.get('mood'), {}).get('label', mood_l.get('mood'))} – {_mood_hint(listener_avatar, mood_l, cfg)}",
        f"Gesprächsziel: {_GOAL_HINT.get(goal, _GOAL_HINT['smalltalk'])}",
    ]
    if memories:
        ctx_parts.append("Gemeinsame Erinnerungen: " + " | ".join(memories))
    if lines_txt:
        ctx_parts.append("Letzte Zeilen:\n" + "\n".join(lines_txt))
    topics = [str(t) for t in (rel.get("topics") or [])[-6:] if t]
    if topics:
        ctx_parts.append("Zuletzt besprochene Themen (nicht wörtlich wiederholen): " + ", ".join(topics))
    act_name = str(context.get("activity_name") or "").strip()
    if act_name:
        ctx_parts.append(f"Beziehe dich, wenn es natürlich passt, auf die aktuelle Aktivität „{act_name}“ oder die gemeinsame Umgebung; wechsle Thema und Blickwinkel gegenüber den letzten Zeilen.")
    if user_line:
        ctx_parts.append(f"Der Nutzer hat sich gerade eingebracht: „{user_line[:160]}“ – reagiere kurz darauf, wenn es passt.")
    if context.get("user_mode") == "observe":
        ctx_parts.append("Der Nutzer beobachtet euch gerade still und möchte nicht direkt angesprochen werden; führt euer Gespräch natürlich weiter, ohne ihn einzubeziehen.")
    elif context.get("include_user") and context.get("user_present"):
        uname = str(context.get("user_name") or "der Nutzer")
        ctx_parts.append(f"{uname} ist gerade anwesend. Du darfst ihn mit einer kurzen Frage oder Einladung einbeziehen, ohne ihn zu bedrängen; wenn das Gesprächsziel invite_user ist, stelle unbedingt eine kurze Frage an {uname}.")
    if context.get("initiative"):
        ctx_parts.append(f"Du ergreifst gerade von dir aus eine Initiative ({context.get('initiative')}).")
    ctx_parts.append(f"Formuliere jetzt {sname}s nächsten Satz an {lname}. Nur den gesprochenen Satz ausgeben.")
    return [{"role": "system", "content": sys}, {"role": "user", "content": "\n".join(ctx_parts)}]


async def generate_turn(cfg: dict, *, speaker_avatar: str, listener_avatar: str, context: dict, rel: dict,
                        mood_s: dict, mood_l: dict, recent_lines: list[dict], goal: str, rng: random.Random,
                        user_line: str = "") -> tuple[str, str]:
    """Generate one short spoken line for the speaker; returns (text, source)."""
    recent_texts = [str(x.get("text") or "") for x in recent_lines[-8:]]
    messages = build_conversation_prompt(cfg, speaker_avatar=speaker_avatar, listener_avatar=listener_avatar,
                                         context=context, rel=rel, mood_s=mood_s, mood_l=mood_l,
                                         recent_lines=recent_lines, goal=goal, user_line=user_line)
    sname = _persona_name(cfg, speaker_avatar)
    lname = _persona_name(cfg, listener_avatar)
    for attempt in range(2):
        try:
            raw = await asyncio.wait_for(
                llm_client.complete_chat(messages, temperature=0.82 + attempt * 0.08, max_tokens=52, timeout=26),
                timeout=32)
            line = _clean_line(raw, sname, lname)
            if line and len(line) >= 4 and not _too_similar(line, recent_texts):
                return line, "llm"
            if line and attempt == 0:
                messages = messages + [{"role": "user", "content": "Bitte formuliere einen anderen, neuen Satz ohne Wiederholung."}]
        except (asyncio.CancelledError,):
            raise
        except (LLMError, Exception) as exc:
            log.debug("duo llm failed (%s): %s", speaker_avatar, exc)
            break
    return _fallback_line(speaker_avatar, listener_avatar, mood_s, goal, recent_texts, rng, cfg, context=context), "fallback"


def choose_gestures(text: str, mood_s: dict, mood_l: dict, rel: dict, rng: random.Random) -> dict:
    an = analyze_line(text)
    ms = str(mood_s.get("mood") or "happy"); ml = str(mood_l.get("mood") or "happy")
    if an["laugh"] or ms == "playful" and rng.random() < 0.4:
        speaker = "laugh"
        listener = rng.choice(["laugh", "smile"])
    elif an["flirt"] or ms == "flirty":
        speaker = rng.choice(["tilt", "smile", "nod"])
        listener = rng.choice(["smile", "tilt", "nod"])
    elif an["negative"] or ms == "annoyed":
        speaker = rng.choice(["shake", "tilt", "nod"])
        listener = rng.choice(["nod", "tilt", "shake"])
    elif an["comfort"] or ml == "tired" or ms == "clingy":
        speaker = rng.choice(["nod", "tilt", "lean"])
        listener = rng.choice(["nod", "smile"])
    elif an["question"]:
        speaker = rng.choice(["tilt", "nod"])
        listener = rng.choice(["nod", "tilt", "smile"])
    else:
        speaker = rng.choice(["nod", "tilt", "smile", "lean"])
        listener = rng.choice(["nod", "smile", "tilt"])
    mimic = bool(rng.random() < 0.32 and speaker in ("smile", "nod", "tilt", "laugh"))
    if mimic:
        listener = speaker
    return {"speaker": speaker, "listener": listener, "mimic": mimic,
            "speaker_intensity": round(rng.uniform(0.55, 1.0), 2),
            "listener_intensity": round(rng.uniform(0.45, 0.9), 2),
            "listener_delay_ms": int(rng.uniform(180, 520))}


def _duo_media_dir() -> Path:
    d = config.MEDIA_DIR / "duo"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _cleanup_duo_media(max_age_s: float = 3600.0) -> None:
    try:
        d = _duo_media_dir(); cutoff = time.time() - max_age_s
        for p in d.glob("*.wav"):
            try:
                if p.stat().st_mtime < cutoff:
                    p.unlink(missing_ok=True)
            except OSError:
                pass
    except Exception:
        pass


async def synthesize_duo_line(text: str, speaker_avatar: str, mood_id: str, conv_id: str, idx: int) -> dict | None:
    _cleanup_duo_media()
    d = _duo_media_dir()
    wav = d / f"{conv_id}_{idx}_{int(time.time() * 1000)}.wav"
    try:
        syn = await tts.synthesize(text, wav, emotion=mood_id, force_language="de", avatar=speaker_avatar)
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        log.warning("duo TTS failed (%s): %s", speaker_avatar, exc)
        try:
            wav.unlink(missing_ok=True)
        except Exception:
            pass
        return None
    if not wav.exists() or wav.stat().st_size < 500:
        return None
    rel_wav = wav.relative_to(config.MEDIA_DIR).as_posix()
    signed = security.sign_media(rel_wav, ttl=3600)
    out = {"audio": signed["url"], "wav": str(wav), "duration": float(syn.get("duration") or 1.0),
           "timeline": syn.get("timeline"), "sample_rate": syn.get("sampleRate"), "tts_ms": syn.get("tts_ms"),
           "text": syn.get("text") or text}
    try:
        if wav.stat().st_size <= 650_000:
            out["audio_b64"] = base64.b64encode(wav.read_bytes()).decode("ascii")
    except Exception:
        pass
    return out


def _scene_label(scene: str) -> str:
    return {"living": "Wohnbereich", "sofa": "Sofa", "bedroom": "Schlafzimmer", "fitness": "Fitnessbereich",
            "bathroom": "Badezimmer", "studio": "Studio", "kitchen": "Küche", "balcony": "Balkon"}.get(scene, scene or "Wohnbereich")


def _profile_display_name(session) -> str:
    try:
        pid = str(getattr(getattr(session, "conn", None), "profile", "") or "marco")
        for item in db.list_profiles():
            if item.get("id") == pid and item.get("name"):
                return str(item.get("name"))
    except Exception:
        pass
    return "du"


def conversation_context(session, cfg: dict, now: float | None = None) -> dict:
    now = float(now if now is not None else time.time())
    snap = {}
    try:
        snap = session.living.snapshot(now) if session.living is not None else {}
    except Exception:
        snap = {}
    cur = snap.get("current") or {}
    ctx = getattr(session, "client_context", {}) or {}
    scene = str(cur.get("scene") or ctx.get("scene") or "living")
    lc = living_mod.living_config(cfg)
    last_user = float(getattr(session, "last_interaction", 0.0) or 0.0)
    ha_presence = str((snap.get("ha") or {}).get("presence") or "")
    user_present = bool((last_user and now - last_user < 420.0) or ha_presence == "present")
    quiet = now < float(getattr(session, "user_quiet_until", 0.0) or 0.0)
    observe = now < float(getattr(session, "user_observe_until", 0.0) or 0.0)
    include_user = bool(lc.get("social_life", True) and lc.get("social_include_user", True)) and not quiet and not observe
    return {"scene": scene, "scene_label": _scene_label(scene),
            "phase": cur.get("phase") or snap.get("phase") or "",
            "phase_label": cur.get("phase_label") or snap.get("phase_label") or "",
            "activity_id": cur.get("id") or "", "activity_name": cur.get("name") or "",
            "activity_category": str(cur.get("category") or ""), "daypart": _phase_now(now), "now": now,
            "user_present": user_present, "include_user": include_user,
            "user_mode": "quiet" if quiet else ("observe" if observe else "present"),
            "user_name": _profile_display_name(session), "initiative": str(ctx.get("initiative") or "")}


def conversation_allowed(session, cfg: dict, now: float | None = None) -> tuple[bool, dict]:
    if session.private_mode:
        return False, {}
    if float(now if now is not None else time.time()) < float(getattr(session, "user_quiet_until", 0.0) or 0.0):
        return False, {}
    try:
        if session.living is None or session.living.mode != "living":
            return False, {}
    except Exception:
        return False, {}
    lc = living_mod.living_config(cfg)
    if not lc.get("duo_chat", True):
        return False, {}
    comp = lc.get("companion") or ""
    primary = str(getattr(session.living, "avatar", "") or cfg.get("active_avatar") or "mateo")
    if not comp or comp == primary:
        return False, {}
    ctx = conversation_context(session, cfg, now)
    scene = ctx["scene"]
    phase = str(ctx["phase"]).lower()
    aid = str(ctx["activity_id"])
    if scene == "bathroom" or (getattr(session, "client_context", {}) or {}).get("shower"):
        return False, ctx
    if phase == "sleep" or any(k in aid for k in ("sleep", "waking_up", "aufwachen", "reclined")):
        return False, ctx
    if any(k in aid for k in ("dance", "tanz", "rapbewegung")):
        return False, ctx
    if any(k in aid for k in ("shower", "bad_")):
        return False, ctx
    return True, ctx


def next_conversation_interval(cfg: dict, primary: str, comp: str, rel: dict, ctx: dict,
                               rng: random.Random | None = None) -> float:
    lc = living_mod.living_config(cfg)
    freq = str(lc.get("duo_chat_frequency") or "normal")
    lo, hi = _FREQ_INTERVAL.get(freq, _FREQ_INTERVAL["normal"])
    rng = rng or random.Random()
    base = rng.uniform(lo, hi)
    try:
        prof = living_mod.profile_for(primary, cfg)
        sociability = float(prof.get("sociability", 0.7) or 0.7)
    except Exception:
        sociability = 0.7
    factor = 1.0 - (sociability - 0.7) * 0.25
    aff = float(rel.get("affinity", 50.0))
    if aff >= 70:
        factor *= 0.85
    elif aff <= 35:
        factor *= 1.25
    scene = str(ctx.get("scene") or "living")
    if scene in ("sofa", "living"):
        factor *= 0.9
    elif scene == "fitness":
        factor *= 1.25
    return max(16.0, base * factor)


def public_state(cfg: dict | None = None, *, persist: bool = True, runtime: dict | None = None,
                 now: float | None = None) -> dict:
    cfg = cfg or config.load_config()
    lc = living_mod.living_config(cfg)
    primary = str(cfg.get("active_avatar") or "mateo")
    comp = lc.get("companion") or ""
    out = {"primary": None, "companion": None, "relationship": None,
           "duo_chat": bool(lc.get("duo_chat", True)), "duo_chat_frequency": lc.get("duo_chat_frequency", "normal"),
           "frequencies": [{"id": k, "label": FREQ_LABELS[k]} for k in FREQUENCIES]}

    def mood_view(avatar: str) -> dict:
        ms = load_mood(avatar, cfg, persist=persist, runtime=runtime, now=now)
        em = emotions.EMOTIONS.get(ms.get("mood"), {})
        return {"avatar": avatar, "name": _persona_name(cfg, avatar), "mood": ms.get("mood"),
                "label": em.get("label", ms.get("mood")), "emoji": em.get("emoji", ""),
                "energy": ms.get("energy"), "valence": ms.get("valence"), "tension": ms.get("tension")}

    out["primary"] = mood_view(primary)
    if comp and comp != primary:
        out["companion"] = mood_view(comp)
        rel = load_relationship(primary, comp, cfg, persist=persist, runtime=runtime, now=now)
        aff = float(rel.get("affinity", 50.0)); ten = float(rel.get("tension", 0.0))
        bond = "innig" if aff >= 75 and ten < 0.3 else ("vertraut" if aff >= 60 else ("angespannt" if ten >= 0.45 else ("freundschaftlich" if aff >= 45 else "distanziert")))
        out["relationship"] = {"a": primary, "b": comp, "affinity": rel.get("affinity"),
                               "familiarity": rel.get("familiarity"), "tension": rel.get("tension"),
                               "turns": rel.get("turns", 0), "conversations": rel.get("conversations", 0),
                               "bond": bond,
                               "shared_memories_count": len(rel.get("shared_memories") or []),
                               "shared_memories": [m.get("text") for m in (rel.get("shared_memories") or [])[-4:]],
                               "recent_activities": [{"id": e.get("id"), "name": e.get("name"), "scene": e.get("scene"),
                                                      "kind": e.get("kind"), "ts": e.get("ts"), "date": e.get("date")}
                                                     for e in (rel.get("shared_activity_log") or [])[-5:]],
                               "recent_lines": (rel.get("recent_lines") or [])[-6:]}
    out["social_life"] = bool(lc.get("social_life", True))
    out["social_activity"] = lc.get("social_activity", "balanced")
    out["social_include_user"] = bool(lc.get("social_include_user", True))
    return out


def note_user_message(session, cfg: dict, text: str, addressed_avatar: str | None = None, now: float | None = None) -> None:
    now = float(now if now is not None else time.time())
    lc = living_mod.living_config(cfg)
    primary = str(getattr(session.living, "avatar", "") or cfg.get("active_avatar") or "mateo")
    comp = lc.get("companion") or ""
    persist = not bool(getattr(session, "private_mode", False))
    rt = _runtime(session)
    target = addressed_avatar or primary
    if target:
        ms = load_mood(target, cfg, persist=persist, runtime=rt, now=now)
        rel = None
        if comp and comp != primary:
            rel = load_relationship(primary, comp, cfg, persist=persist, runtime=rt, now=now)
        update_mood(ms, target, cfg, "user", text=text, partner_affinity=(rel or {}).get("affinity", 50.0), now=now)
        save_mood(target, ms, persist=persist, runtime=rt)
    if comp and comp != primary:
        rel = load_relationship(primary, comp, cfg, persist=persist, runtime=rt, now=now)
        update_relationship(rel, "user", speaker="user", text=text, now=now)
        save_relationship(rel, persist=persist, runtime=rt)


def _address_names(cfg: dict, avatar: str) -> list[str]:
    persona = config.persona_for(cfg, avatar)
    names = []
    for raw in (persona.get("name"), avatar, avatar.replace("_", " "), avatar.split("_")[0]):
        s = str(raw or "").strip().lower()
        if s and s not in names and s not in ("mateo",) or (s == "mateo" and avatar == "mateo"):
            if s and s not in names:
                names.append(s)
    # common short names / aliases
    aliases = {"mark_phillips": ["mark"], "colten_derozen": ["colten"], "anton_drieger": ["anton"],
               "jannik_schumann": ["jannik"], "ian_francis": ["ian"], "johnny_schwarz": ["johnny"],
               "matthias_schweighoefer": ["matthias", "matze"],
               "sun_jian_qi": ["sun", "jian qi", "jianqi", "sun jianqi"],
               "lorenz_walter": ["lorenz", "walter"],
               "mateo_mateo": ["mateo mateo"]}
    for a in aliases.get(avatar, []):
        if a not in names:
            names.append(a)
    return sorted(names, key=len, reverse=True)


def detect_addressed_avatar(text: str, cfg: dict, companion: str | None = None) -> tuple[str | None, str]:
    """Return (avatar_id, cleaned_text) when the user explicitly addresses an avatar by name/@mention."""
    raw = str(text or "").strip()
    if not raw:
        return None, raw
    low = raw.lower()
    active = str(cfg.get("active_avatar") or "mateo")
    comp = str(companion or "")
    candidates = []
    if comp and comp != active:
        for n in _address_names(cfg, comp):
            candidates.append((n, comp))
    for n in _address_names(cfg, active):
        candidates.append((n, active))
    candidates.sort(key=lambda x: len(x[0]), reverse=True)
    salutation = r"(?:(?:hey|hi|hallo|hola|na|du|ach|hör mal|hoer mal|sag mal)\s+)*"
    for name, aid in candidates:
        if not name:
            continue
        esc = re.escape(name)
        m = re.match(rf"^\s*{salutation}@?{esc}\b\s*[,:!\-–—]?\s*", low)
        if m:
            cleaned = raw[m.end():].strip()
            if not cleaned:
                cleaned = raw
            return aid, cleaned
        at = low.find("@" + name)
        if at >= 0:
            end = at + 1 + len(name)
            cleaned = (raw[:at] + " " + raw[end:]).strip()
            cleaned = re.sub(r"\s+", " ", cleaned).strip(" ,:!-–—")
            if not cleaned:
                cleaned = raw
            return aid, cleaned
    return None, raw


def describe_state_for_prompt(session, cfg: dict, now: float | None = None) -> str:
    st = public_state(cfg, persist=not bool(getattr(session, "private_mode", False)),
                      runtime=_runtime(session), now=now)
    bits = []
    if st.get("primary"):
        bits.append(f"Stimmung {st['primary']['name']}: {st['primary']['label']}")
    if st.get("companion"):
        bits.append(f"Stimmung {st['companion']['name']}: {st['companion']['label']}")
    if st.get("relationship"):
        r = st["relationship"]
        bits.append(f"Beziehung: Sympathie {int(round(float(r.get('affinity', 50))))}/100, Vertrautheit {int(round(float(r.get('familiarity', 0))))}, Anspannung {int(round(float(r.get('tension', 0))*100))}/100")
        mems = r.get("shared_memories") or []
        if mems:
            bits.append("Gemeinsame Erinnerungen: " + " | ".join(str(x)[:100] for x in mems[-2:]))
    return "; ".join(bits)


def duo_state_payload(session, cfg: dict, now: float | None = None) -> dict:
    persist = not bool(getattr(session, "private_mode", False))
    st = public_state(cfg, persist=persist, runtime=_runtime(session), now=now)
    st["type"] = "duo_state"
    st["log"] = list(getattr(session, "_duo_log", []) or [])[-8:]
    return st


async def run_conversation(session, cfg: dict, now: float | None = None) -> None:
    """Run one short autonomous conversation between primary and companion; sends duo_speech messages."""
    now = float(now if now is not None else time.time())
    lc = living_mod.living_config(cfg)
    primary = str(getattr(session.living, "avatar", "") or cfg.get("active_avatar") or "mateo")
    comp = lc.get("companion") or ""
    if not comp or comp == primary:
        return
    persist = not bool(getattr(session, "private_mode", False))
    rt = _runtime(session)
    token = int(getattr(session, "_duo_token", 0) or 0)
    ctx = conversation_context(session, cfg, now)
    rel = load_relationship(primary, comp, cfg, persist=persist, runtime=rt, now=now)
    mood_p = load_mood(primary, cfg, persist=persist, runtime=rt, now=now)
    mood_c = load_mood(comp, cfg, persist=persist, runtime=rt, now=now)
    act = {"id": ctx.get("activity_id"), "name": ctx.get("activity_name"), "category": ctx.get("activity_category"),
           "scene": ctx.get("scene")}
    update_mood(mood_p, primary, cfg, "activity", phase=ctx.get("phase"), activity=act,
                partner_affinity=rel.get("affinity", 50.0), now=now)
    update_mood(mood_c, comp, cfg, "activity", phase=ctx.get("phase"), activity=act,
                partner_affinity=rel.get("affinity", 50.0), now=now)
    save_mood(primary, mood_p, persist=persist, runtime=rt)
    save_mood(comp, mood_c, persist=persist, runtime=rt)
    update_relationship(rel, "activity", kind=str(ctx.get("activity_category") or ""), activity=act, now=now)
    save_relationship(rel, persist=persist, runtime=rt)
    rng = random.Random(int(hashlib.sha256(f"{primary}:{comp}:{int(now)}:{token}".encode()).hexdigest()[:8], 16))
    conv_id = f"duo_{int(now)}_{uuid.uuid4().hex[:6]}"
    turns = rng.choice([2, 3, 3, 4])
    interrupt_turn = rng.randint(1, turns - 1) if turns >= 3 and rng.random() < 0.28 else -1
    # start speaker: alternate / more social / energetic; if a recent user message addressed someone, let the other react
    last_sp = str(rel.get("last_speaker") or "")
    if last_sp == primary:
        start_role = "companion"
    elif last_sp == comp:
        start_role = "primary"
    else:
        start_role = "primary" if rng.random() < (0.5 + (float(mood_p.get("social", 0.6)) - float(mood_c.get("social", 0.6))) * 0.35) else "companion"
    lines: list[dict] = []
    recent_for_prompt: list[dict] = []
    for ln in (rel.get("recent_lines") or [])[-10:]:
        nm = "Nutzer" if ln.get("speaker") == "user" else _persona_name(cfg, ln.get("speaker") or "")
        recent_for_prompt.append({"speaker": ln.get("speaker"), "name": nm, "text": ln.get("text")})
    user_line = ""
    for ln in (rel.get("recent_lines") or [])[-2:]:
        if ln.get("speaker") == "user":
            user_line = str(ln.get("text") or "")
    session._duo_active_conv = conv_id
    try:
        for idx in range(turns):
            if token != int(getattr(session, "_duo_token", 0) or 0) or session.state != "idle" or session.private_mode:
                break
            speaker_role = start_role if idx % 2 == 0 else ("companion" if start_role == "primary" else "primary")
            listener_role = "companion" if speaker_role == "primary" else "primary"
            speaker_avatar = primary if speaker_role == "primary" else comp
            listener_avatar = comp if speaker_role == "primary" else primary
            mood_s = load_mood(speaker_avatar, cfg, persist=persist, runtime=rt, now=now)
            mood_l = load_mood(listener_avatar, cfg, persist=persist, runtime=rt, now=now)
            goal = _choose_goal(ctx, rel, mood_s, mood_l, speaker_role, rng)
            text, src = await generate_turn(
                cfg, speaker_avatar=speaker_avatar, listener_avatar=listener_avatar, context=ctx, rel=rel,
                mood_s=mood_s, mood_l=mood_l, recent_lines=recent_for_prompt, goal=goal, rng=rng,
                user_line=user_line if idx == 0 else "")
            if token != int(getattr(session, "_duo_token", 0) or 0) or session.state != "idle" or session.private_mode:
                break
            if not text:
                break
            an = analyze_line(text)
            update_mood(mood_s, speaker_avatar, cfg, "turn", phase=ctx.get("phase"), activity=act, text=text,
                        partner_affinity=rel.get("affinity", 50.0), now=now)
            update_mood(mood_l, listener_avatar, cfg, "listen", phase=ctx.get("phase"), activity=act, text=text,
                        partner_affinity=rel.get("affinity", 50.0), now=now)
            update_relationship(rel, "turn", speaker=speaker_avatar, listener=listener_avatar, text=text, now=now)
            save_mood(speaker_avatar, mood_s, persist=persist, runtime=rt)
            save_mood(listener_avatar, mood_l, persist=persist, runtime=rt)
            save_relationship(rel, persist=persist, runtime=rt)
            syn = await synthesize_duo_line(text, speaker_avatar, str(mood_s.get("mood") or "happy"), conv_id, idx)
            if token != int(getattr(session, "_duo_token", 0) or 0) or session.state != "idle" or session.private_mode:
                if syn:
                    try:
                        Path(syn["wav"]).unlink(missing_ok=True)
                    except Exception:
                        pass
                break
            if not syn:
                break
            gesture = choose_gestures(text, mood_s, mood_l, rel, rng)
            interrupt_next = (idx == interrupt_turn and idx < turns - 1)
            payload = {
                "type": "duo_speech", "conv_id": conv_id, "index": idx,
                "speaker": speaker_role, "speaker_avatar": speaker_avatar,
                "speaker_name": _persona_name(cfg, speaker_avatar),
                "listener": listener_role, "listener_avatar": listener_avatar,
                "listener_name": _persona_name(cfg, listener_avatar),
                "text": text, "source": src,
                "audio": syn["audio"], "timeline": syn["timeline"], "duration": syn["duration"],
                "sample_rate": syn.get("sample_rate"), "tts_ms": syn.get("tts_ms"),
                "emotion": emotions.payload(str(mood_s.get("mood") or "happy")),
                "listener_emotion": emotions.payload(str(mood_l.get("mood") or "happy")),
                "gesture": gesture, "interrupt": bool(idx > 0 and idx - 1 == interrupt_turn and False),
                "interrupts_previous": False, "next_interrupt": bool(interrupt_next),
                "pair_id": str((getattr(session.living, "current", None) or {}).get("pair_id") or ""),
                "scene": ctx.get("scene"), "ts": time.time(),
            }
            if syn.get("audio_b64"):
                payload["audio_b64"] = syn["audio_b64"]
            if idx > 0:
                # interrupt_turn is the index of the turn that starts before the previous one finished
                payload["interrupt"] = bool(idx == interrupt_turn)
            await session.send(payload)
            try:
                await session.manager.broadcast_admins({"type": "admin_duo_speech", "device_id": session.conn.device_id,
                                                        "speaker": speaker_avatar, "text": text, "duration": syn["duration"]})
            except Exception:
                pass
            entry = {"speaker": speaker_role, "speaker_name": payload["speaker_name"], "text": text,
                     "ts": time.time(), "conv_id": conv_id, "source": src}
            lines.append(entry)
            loglist = list(getattr(session, "_duo_log", []) or [])
            loglist.append(entry)
            try:
                session._duo_log = loglist[-8:]
            except Exception:
                pass
            recent_for_prompt.append({"speaker": speaker_role, "name": payload["speaker_name"], "text": text})
            try:
                if persist:
                    note_appointment(rel, text, ctx, now=time.time())
                    if len(lines) >= 2:
                        memory_mod.record_shared_event([primary, comp], f"Gemeinsam gesprochen ({ctx.get('scene_label') or ctx.get('scene') or 'zusammen'}): „{lines[0].get('text','')[:60]}“ … „{text[:60]}“",
                                                       source_ref=f"duo:{ctx.get('scene') or 'living'}", now=time.time())
                        save_relationship(rel, persist=persist, runtime=rt)
            except Exception:
                pass
            if idx < turns - 1:
                dur = float(syn["duration"] or 1.0)
                if idx + 1 == interrupt_turn:
                    delay = max(0.25, dur * 0.52)
                else:
                    delay = dur + rng.uniform(0.45, 1.15)
                await asyncio.sleep(delay)
                if token != int(getattr(session, "_duo_token", 0) or 0) or session.state != "idle" or session.private_mode:
                    break
        if lines:
            summarize_conversation(rel, lines, ctx, now=time.time())
            rel["last_speaker"] = lines[-1].get("speaker") and (
                primary if lines[-1].get("speaker") == "primary" else comp) or ""
            save_relationship(rel, persist=persist, runtime=rt)
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        log.warning("duo conversation failed: %s", exc)
    finally:
        try:
            session._duo_active_conv = ""
        except Exception:
            pass
        now_end = time.time()
        try:
            session._duo_last_at = now_end
            if lines:
                await session.send(duo_state_payload(session, cfg, now_end))
        except Exception:
            pass


async def maybe_start_conversation(session, cfg: dict | None = None, now: float | None = None) -> bool:
    cfg = cfg or config.load_config()
    now = float(now if now is not None else time.time())
    if getattr(session, "state", "") != "idle":
        return False
    task = getattr(session, "_duo_task", None)
    if task is not None and not task.done():
        return False
    if getattr(session, "proactive_inflight", False):
        return False
    if getattr(session, "task", None) is not None and not session.task.done():
        return False
    allowed, ctx = conversation_allowed(session, cfg, now)
    if not allowed:
        return False
    if now < float(getattr(session, "_duo_resume_at", 0.0) or 0.0):
        return False
    lc = living_mod.living_config(cfg)
    primary = str(getattr(session.living, "avatar", "") or cfg.get("active_avatar") or "mateo")
    comp = lc.get("companion") or ""
    persist = not bool(getattr(session, "private_mode", False))
    rt = _runtime(session)
    rel = load_relationship(primary, comp, cfg, persist=persist, runtime=rt, now=now)
    last_at = float(getattr(session, "_duo_last_at", 0.0) or 0.0)
    interval = float(getattr(session, "_duo_interval", 0.0) or 0.0)
    if interval <= 0.0:
        interval = next_conversation_interval(cfg, primary, comp, rel, ctx)
        try:
            session._duo_interval = interval
        except Exception:
            pass
    if last_at:
        if now - last_at < interval:
            return False
    else:
        anchor = float(getattr(session, "_duo_anchor", 0.0) or 0.0)
        if anchor <= 0.0:
            anchor = now
            try:
                session._duo_anchor = anchor
            except Exception:
                pass
        if now - anchor < interval * 0.55:
            return False
    session._duo_token = int(getattr(session, "_duo_token", 0) or 0) + 1
    session._duo_task = asyncio.create_task(run_conversation(session, cfg, now))
    return True


def cancel_duo(session, reason: str = "") -> None:
    try:
        session._duo_token = int(getattr(session, "_duo_token", 0) or 0) + 1
    except Exception:
        pass
    task = getattr(session, "_duo_task", None)
    if task is not None and not task.done():
        task.cancel()
    try:
        session._duo_task = None
    except Exception:
        pass
    try:
        session._duo_interval = 0.0
    except Exception:
        pass
    try:
        session._duo_active_conv = ""
    except Exception:
        pass

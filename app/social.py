"""Autonomous social life for Living Mode (v59).

Extends the v56 duo conversations/moods/relationships with initiative, shared vs.
individual activities, deliberate rest/withdrawal, persistent shared experiences,
situational recall, return greetings based only on events that really happened,
occasional user inclusion and a lightweight local-LLM plan cache.

No paid services, no invented memories, no autonomous activity in private mode.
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

from . import config, db, duo, emotions, living as living_mod, personas, security, tts
from .llm import LLMError, llm_client

log = logging.getLogger("visible.social")

SOCIAL_LEVELS = ("calm", "balanced", "lively")
LEVEL_LABELS = {"calm": "Ruhig", "balanced": "Ausgewogen", "lively": "Lebhaft"}
MODES = ("shared", "parallel", "withdraw", "rest")
FOCUSES = ("relax", "talk", "sport", "dance", "couple", "bed", "quiet")
FOCUS_LABELS = {"relax": "entspannen", "talk": "reden", "sport": "Sport", "dance": "tanzen",
                "couple": "Nähe", "bed": "Bett", "quiet": "Ruhe"}
_INITIATIVE_INTERVAL = {"calm": (240.0, 420.0), "balanced": (120.0, 240.0), "lively": (60.0, 140.0)}
_PLAN_TTL = {"calm": 900.0, "balanced": 600.0, "lively": 420.0}
_RETURN_ABSENCE_S = 1800.0
_PRESENCE_KEY = "social_presence_v1"


def _now(now: float | None = None) -> float:
    return float(now if now is not None else time.time())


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


def _level(cfg: dict) -> str:
    lc = living_mod.living_config(cfg)
    lv = str(lc.get("social_activity") or "balanced")
    return lv if lv in SOCIAL_LEVELS else "balanced"


def _scene_label(scene: str) -> str:
    return duo._scene_label(scene)


def _names(cfg: dict, primary: str, comp: str) -> tuple[str, str]:
    return duo._persona_name(cfg, primary), duo._persona_name(cfg, comp)



def classify_user_message(text: str) -> str:
    """Local intent hint: quiet (do not disturb), observe (watch silently), or present/addressed."""
    low = str(text or "").lower()
    if re.search(r"\b(sei(?:t)?\s+(?:bitte\s+)?(?:still|ruhig|leise)|(?:bitte\s+)?(?:mal\s+)?ruhe\s+(?:bitte\s+)?haben|ich\s+(?:möchte|moechte|will)\s+(?:meine\s+)?ruhe|bitte\s+(?:still|leise|schweig)|nicht\s+stören|nicht\s+stoeren|keine\s+(?:gespräche|gespraeche|fragen)|schweig(?:en|t)?\s+bitte)\b", low):
        return "quiet"
    if re.search(r"\b(nur\s+(?:mal\s+)?(?:zu)?schauen|nur\s+beobachten|ich\s+beobachte\s+(?:euch|dich)|schaut\s+(?:mal\s+)?zu|beobachte(?:t)?\s+(?:mich|uns)|still\s+beobachten|nur\s+zuschauen|nur\s+zu\s+hören|nur\s+zu\s+hoeren)\b", low):
        return "observe"
    return "present"


def social_context(session, cfg: dict, now: float | None = None) -> dict:
    now = _now(now)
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
    ha = snap.get("ha") or {}
    ha_presence = str(ha.get("presence") or "")
    user_present = bool((last_user and now - last_user < 420.0) or ha_presence == "present")
    quiet = now < float(getattr(session, "user_quiet_until", 0.0) or 0.0)
    observe = now < float(getattr(session, "user_observe_until", 0.0) or 0.0)
    include_user = bool(lc.get("social_life", True) and lc.get("social_include_user", True)) and not quiet and not observe
    return {
        "scene": scene, "scene_label": _scene_label(scene),
        "phase": cur.get("phase") or snap.get("phase") or "",
        "phase_label": cur.get("phase_label") or snap.get("phase_label") or "",
        "activity_id": cur.get("id") or "", "activity_name": cur.get("name") or "",
        "activity_category": str(cur.get("category") or ""),
        "daypart": duo._phase_now(now), "now": now,
        "user_present": user_present, "ha_presence": ha_presence,
        "include_user": include_user,
        "user_mode": "quiet" if quiet else ("observe" if observe else "present"),
        "user_quiet": quiet, "user_observe": observe,
        "user_name": duo._profile_display_name(session),
        "ha_summary": str(ha.get("summary") or ""),
    }


# ---------------------------------------------------------------------------
# Presence and return greetings (only real events, never invented memories)
# ---------------------------------------------------------------------------
def _load_presence(session, cfg: dict, persist: bool = True) -> dict:
    if persist:
        try:
            raw = db.get_profile_data(_PRESENCE_KEY, {})
            return dict(raw) if isinstance(raw, dict) else {}
        except Exception:
            return {}
    rt = _runtime(session)
    raw = rt.get("social_presence")
    return dict(raw) if isinstance(raw, dict) else {}


def _save_presence(session, cfg: dict, data: dict, persist: bool = True) -> None:
    if persist:
        try:
            db.set_profile_data(_PRESENCE_KEY, dict(data))
        except Exception:
            pass
    else:
        _runtime(session)["social_presence"] = dict(data)


def mark_presence_start(session, cfg: dict, now: float | None = None) -> dict:
    """Track user presence; schedule a return greeting after a longer absence."""
    now = _now(now)
    private = bool(getattr(session, "private_mode", False))
    lc = living_mod.living_config(cfg)
    if not lc.get("social_life", True) or private:
        return {}
    persist = not private
    prev = _load_presence(session, cfg, persist=persist)
    last_seen = float(prev.get("last_seen") or 0.0)
    pending = None
    if last_seen > 0.0:
        absence = now - last_seen
        if absence >= _RETURN_ABSENCE_S:
            pending = {"since": last_seen, "absence_s": absence, "ts": now}
            try:
                session._social_return_pending = pending
            except Exception:
                pass
    else:
        # First ever contact: establish presence baseline without a greeting.
        prev["last_seen"] = now
    prev["last_connect"] = now
    _save_presence(session, cfg, prev, persist=persist)
    return pending or {}


def note_user_present(session, cfg: dict, now: float | None = None) -> None:
    """User interaction counts as presence: update last_seen and drop stale return greetings."""
    now = _now(now)
    if bool(getattr(session, "private_mode", False)):
        return
    lc = living_mod.living_config(cfg)
    if not lc.get("social_life", True):
        return
    prev = _load_presence(session, cfg, persist=True)
    prev["last_seen"] = now
    _save_presence(session, cfg, prev, persist=True)
    try:
        session._social_return_pending = None
    except Exception:
        pass


def mark_greeted(session, cfg: dict, now: float | None = None) -> None:
    now = _now(now)
    if bool(getattr(session, "private_mode", False)):
        return
    prev = _load_presence(session, cfg, persist=True)
    prev["last_seen"] = now
    prev["last_greeted"] = now
    _save_presence(session, cfg, prev, persist=True)
    try:
        session._social_return_pending = None
    except Exception:
        pass


def events_since(rel: dict, since: float, now: float | None = None, limit: int = 4) -> list[dict]:
    """Return actual shared activities/conversation moments strictly after ``since``."""
    now = _now(now)
    out: list[dict] = []
    seen: set[str] = set()

    def add(kind: str, label: str, phrase: str, ts: float) -> None:
        if len(out) >= limit:
            return
        key = re.sub(r"[^a-zäöüß0-9 ]", "", f"{kind}:{label}".lower()).strip()
        if not key or key in seen:
            return
        seen.add(key)
        out.append({"kind": kind, "label": label, "phrase": phrase, "ts": float(ts or 0.0)})

    for entry in sorted(rel.get("shared_activity_log") or [], key=lambda e: float(e.get("ts") or 0.0)):
        ts = float(entry.get("ts") or 0.0)
        if ts > since + 0.001 and ts <= now + 1.0:
            name = str(entry.get("name") or "etwas Schönes").strip()[:90]
            add("activity", name, f"zusammen {name} gemacht", ts)
    if len(out) < limit:
        for mem in sorted(rel.get("shared_memories") or [], key=lambda e: float(e.get("ts") or 0.0)):
            ts = float(mem.get("ts") or 0.0)
            if not (ts > since + 0.001 and ts <= now + 1.0):
                continue
            kind = str(mem.get("kind") or "moment")
            text = str(mem.get("text") or "").strip()
            if kind == "activity":
                label = text.replace("Gemeinsam ", "").replace(" erlebt.", "").strip() or "etwas Schönes"
                add("activity", label, f"zusammen {label} gemacht", ts)
            elif kind == "laugh":
                add("laugh", "zusammen gelacht", "zusammen gelacht", ts)
            elif kind == "comfort":
                add("comfort", "uns gegenseitig aufgemuntert", "uns gegenseitig aufgemuntert", ts)
            elif kind == "conversation":
                add("conversation", "ein schönes Gespräch", "ein gutes Gespräch gehabt", ts)
    return out[-limit:]


def _join_phrases(phrases: list[str]) -> str:
    phrases = [p.strip() for p in phrases if p and p.strip()]
    if not phrases:
        return ""
    if len(phrases) == 1:
        return phrases[0]
    if len(phrases) == 2:
        return phrases[0] + " und " + phrases[1]
    return ", ".join(phrases[:-1]) + " und " + phrases[-1]


async def build_return_greeting(session, cfg: dict, rel: dict, since: float, absence_s: float,
                                now: float | None = None, rng: random.Random | None = None) -> tuple[str, list[dict]]:
    now = _now(now)
    rng = rng or random.Random(int(now) ^ 7919)
    lc = living_mod.living_config(cfg)
    primary = str(getattr(session.living, "avatar", "") or cfg.get("active_avatar") or "mateo")
    comp = lc.get("companion") or ""
    pname, cname = _names(cfg, primary, comp or primary)
    events = events_since(rel, since, now, limit=3)
    phrase = _join_phrases([e["phrase"] for e in events])
    hours = max(0.0, absence_s / 3600.0)
    if events:
        fallback = f"Willkommen zurück! {cname} und ich haben in der Zwischenzeit {phrase} – schön, dass du wieder da bist."
    else:
        if hours >= 8:
            fallback = "Schön, dass du wieder da bist! Wir haben uns schon gefragt, wann du zurückkommst."
        else:
            fallback = "Willkommen zurück! Schön, dass du wieder da bist."
    # Without real events no LLM is used: guarantees no invented shared memories.
    if not events or not bool((cfg.get("proactive") or {}).get("use_llm", True)):
        return fallback, events
    try:
        persona = config.persona_for(cfg, primary)
        system = (
            f"Du bist {pname}, ein warmer, natürlicher deutscher Companion. Charakter: {str(persona.get('traits') or '')[:160]}. "
            "Begrüße den Nutzer nach einer Abwesenheit in genau einem kurzen, natürlichen deutschen Satz (höchstens 20 Wörter). "
            "Erwähne NUR die ausdrücklich genannten tatsächlichen gemeinsamen Erlebnisse. Erfinde keine weiteren Aktivitäten, Orte, Gespräche oder Gefühle. "
            "Keine Begrüßungsfloskeln wie Hallo, kein Markdown, keine Emojis, keine Erklärungen."
        )
        situ = (
            f"Abwesenheit: etwa {hours:.1f} Stunden. Tageszeit: {duo._phase_now(now)}. "
            f"Tatsächliche gemeinsame Erlebnisse seitdem: {phrase or 'keine'}. "
            f"Formuliere jetzt die Begrüßung von {pname} an den Nutzer."
        )
        raw = await asyncio.wait_for(
            llm_client.complete_chat([{"role": "system", "content": system}, {"role": "user", "content": situ}],
                                     temperature=0.65, max_tokens=64, timeout=15), timeout=20)
        line = duo._clean_line(raw or "", pname)
        if 8 <= len(line) <= 220:
            low = line.lower()
            # Keep only greetings that clearly reference the real event (or at least one real keyword).
            keywords = []
            for e in events:
                keywords.extend(w for w in re.findall(r"[a-zäöüß]{4,}", e["label"].lower()))
            if any(k in low for k in keywords) or any(k in low for k in ("gemacht", "erlebt", "gesprochen", "gelacht", "zusammen")):
                return line, events
    except (asyncio.CancelledError,):
        raise
    except Exception as exc:
        log.debug("social return greeting llm failed: %s", exc)
    return fallback, events


# ---------------------------------------------------------------------------
# Social planning (local LLM with deterministic heuristic fallback)
# ---------------------------------------------------------------------------
def _heuristic_weights(cfg: dict, ctx: dict, moods: dict, rel: dict, history: list[str],
                       recent_modes: list[str], rng: random.Random) -> tuple[dict, dict]:
    level = _level(cfg)
    lc = living_mod.living_config(cfg)
    primary = str(getattr(lc, "avatar", "") or cfg.get("active_avatar") or "mateo")
    comp = lc.get("companion") or ""
    w = {"calm": {"shared": 0.26, "parallel": 0.30, "withdraw": 0.24, "rest": 0.20},
         "balanced": {"shared": 0.54, "parallel": 0.25, "withdraw": 0.12, "rest": 0.09},
         "lively": {"shared": 0.72, "parallel": 0.17, "withdraw": 0.06, "rest": 0.05}}[level]
    w = dict(w)
    focus_scores = {k: 1.0 for k in FOCUSES}
    phase = str(ctx.get("phase") or "leisure").lower()
    scene = str(ctx.get("scene") or "living")
    hour = datetime.fromtimestamp(ctx["now"]).hour
    if phase == "sleep":
        w["rest"] += 1.4; w["shared"] *= 0.10; w["parallel"] *= 0.2; w["withdraw"] *= 0.2
        focus_scores["bed"] += 1.0
    elif phase == "wakeup":
        w["rest"] += 0.30; w["parallel"] += 0.20; w["shared"] += 0.05
        focus_scores["bed"] += 0.4
    elif phase == "hygiene":
        w["parallel"] += 0.35; w["rest"] += 0.15; w["shared"] *= 0.4
        focus_scores["quiet"] += 0.4
    elif phase in ("breakfast", "dinner"):
        w["shared"] += 0.28; focus_scores["talk"] += 0.8; focus_scores["relax"] += 0.3
    elif phase == "sport":
        w["shared"] += 0.32; focus_scores["sport"] += 1.4; w["rest"] *= 0.5
    elif phase == "leisure":
        w["shared"] += 0.12; w["parallel"] += 0.05
        focus_scores["dance" if level == "lively" else "talk"] += 0.45
        focus_scores["relax"] += 0.35
    elif phase == "relaxation":
        w["shared"] += 0.08; w["rest"] += 0.16; w["withdraw"] += 0.08
        focus_scores["relax"] += 0.9; focus_scores["talk"] += 0.2
    elif phase == "wind_down":
        w["rest"] += 0.34; w["parallel"] += 0.18; w["shared"] *= 0.55
        focus_scores["relax"] += 0.5; focus_scores["bed"] += 0.5
    elif phase == "quiet":
        w["rest"] += 0.35; w["withdraw"] += 0.15; w["shared"] *= 0.35
        focus_scores["quiet"] += 0.7
    # Moods and relationship
    mp = moods.get(primary) or {}
    mc = moods.get(comp) or {}
    ms = [str(mp.get("mood") or ""), str(mc.get("mood") or "")]
    if "tired" in ms:
        w["rest"] += 0.24; w["shared"] *= 0.72
    if "bored" in ms:
        w["shared"] += 0.16; w["withdraw"] += 0.06; focus_scores["dance"] += 0.35; focus_scores["talk"] += 0.2
    if any(m in ("playful", "flirty") for m in ms):
        w["shared"] += 0.14; focus_scores["couple"] += 0.45; focus_scores["dance"] += 0.25
    if "annoyed" in ms:
        w["withdraw"] += 0.22; w["parallel"] += 0.14; w["shared"] *= 0.68
    if "thoughtful" in ms:
        w["parallel"] += 0.10; focus_scores["talk"] += 0.2
    if "clingy" in ms:
        w["shared"] += 0.12; focus_scores["couple"] += 0.3
    aff = float(rel.get("affinity", 50.0)); ten = float(rel.get("tension", 0.0)); fam = float(rel.get("familiarity", 0.0))
    if aff >= 65:
        w["shared"] += 0.14; focus_scores["couple"] += 0.25
    elif aff <= 35:
        w["shared"] *= 0.72; w["parallel"] += 0.10; w["withdraw"] += 0.08
    if ten >= 0.40:
        w["shared"] *= 0.55; w["withdraw"] += 0.22; w["parallel"] += 0.12
    if fam >= 10:
        w["shared"] += 0.05; focus_scores["talk"] += 0.15
    # v72: explicit friendship/trust/humour dimensions from actually lived interactions.
    try:
        fr = float(rel.get("friendship", 0.3) or 0.3)
        tr = float(rel.get("trust", 0.4) or 0.4)
        hs = float(rel.get("humor_sync", 0.25) or 0.25)
        if fr >= 0.65:
            w["shared"] += 0.08; focus_scores["talk"] += 0.2
        elif fr <= 0.22:
            w["shared"] *= 0.82; w["withdraw"] += 0.06
        if tr >= 0.7:
            w["shared"] += 0.05; focus_scores["couple"] += 0.1; w["withdraw"] *= 0.85
        elif tr <= 0.28:
            w["shared"] *= 0.82; focus_scores["talk"] += 0.15
        if hs >= 0.55:
            focus_scores["talk"] += 0.18
        if int(rel.get("disagreements", 0) or 0) >= 3 and ten < 0.35:
            focus_scores["talk"] += 0.12  # gentle reconciliation through conversation, no forced conflict
        appts = rel.get("appointments") or []
        upcoming = [a for a in appts[-3:] if isinstance(a, dict) and str(a.get("status") or "planned") == "planned"]
        if upcoming:
            focus_scores["talk"] += 0.18; focus_scores["relax"] += 0.08
    except Exception:
        pass
    # Personality: sociability, energy, category preferences
    for aid, prof in ((primary, living_mod.profile_for(primary, cfg)), (comp, living_mod.profile_for(comp, cfg) if comp else {})):
        soc = float(prof.get("sociability", 0.7) or 0.7)
        en = float(prof.get("energy", 0.65) or 0.65)
        w["shared"] += (soc - 0.7) * 0.35
        if en < 0.5:
            w["rest"] += 0.08
        habits = str(prof.get("persona_social_habits") or "").lower()
        if any(k in habits for k in ("sucht nähe", "gesellig", "ausdrucksstark", "gesellig")):
            w["shared"] += 0.08
        if any(k in habits for k in ("zurückhaltend", "braucht rückzug", "rückzug")):
            w["withdraw"] += 0.06; w["rest"] += 0.04
        rhythm = prof.get("persona_daily_rhythm") or {}
        try:
            hour_now = datetime.fromtimestamp(ctx["now"]).hour
            if rhythm:
                mn = float(rhythm.get("morning_energy", 0.65) or 0.65)
                ev = float(rhythm.get("evening_energy", 0.65) or 0.65)
                if 6 <= hour_now < 12 and mn < 0.58:
                    w["rest"] += 0.05; focus_scores["relax"] += 0.08
                if hour_now >= 18 and ev > 0.75:
                    w["shared"] += 0.06; focus_scores["talk"] += 0.1
        except Exception:
            pass
        bias = prof.get("category_bias") or {}
        focus_scores["dance"] += (float(bias.get("tanz", 1.0)) - 1.0) * 0.35
        focus_scores["sport"] += (float(bias.get("fitness", 1.0)) - 1.0) * 0.35
        focus_scores["talk"] += (float(bias.get("gespraech", 1.0)) - 1.0) * 0.30
    if level == "calm":
        w["shared"] *= 0.78; w["rest"] += 0.10; w["withdraw"] += 0.08
        focus_scores["relax"] += 0.4; focus_scores["dance"] -= 0.3
    elif level == "lively":
        w["shared"] += 0.10; focus_scores["dance"] += 0.4; focus_scores["talk"] += 0.2
    # Variety: do not repeat shared/shared or rest/rest endlessly.
    if recent_modes:
        last = recent_modes[-1]
        if last == "shared":
            w["shared"] *= 0.72; w["parallel"] += 0.10; w["withdraw"] += 0.05
        elif last == "rest":
            w["rest"] *= 0.55; w["shared"] += 0.10
        elif last == "withdraw":
            w["shared"] += 0.12; w["withdraw"] *= 0.7
        if len(recent_modes) >= 2 and recent_modes[-1] == "shared" and recent_modes[-2] == "shared":
            w["shared"] *= 0.60; w["parallel"] += 0.14
    # Repeated activities -> variety
    if history:
        last_id = str(history[-1])
        if any(k in last_id for k in ("dance", "tanz")):
            focus_scores["dance"] *= 0.55
    # User presence / Home Assistant context (read-only)
    ha = str(ctx.get("ha_presence") or "")
    if ha == "away" and phase not in ("sleep", "wakeup"):
        w["rest"] += 0.18; w["shared"] *= 0.8; focus_scores["quiet"] += 0.4
    elif ha == "present" and lc.get("social_include_user", True):
        focus_scores["talk"] += 0.25; focus_scores["relax"] += 0.15
    if hour >= 23 or hour < 6:
        w["rest"] += 0.22; w["shared"] *= 0.65
    # Keep all positive and normalize
    for k in list(w):
        w[k] = max(0.02, float(w[k]))
    tot = sum(w.values())
    w = {k: v / tot for k, v in w.items()}
    return w, focus_scores


def choose_plan_deterministic(cfg: dict, ctx: dict, moods: dict, rel: dict, history: list[str] | None = None,
                              recent_modes: list[str] | None = None, rng: random.Random | None = None) -> dict:
    now = _now(ctx.get("now"))
    rng = rng or random.Random(int(now) ^ 99173)
    history = list(history or [])
    recent_modes = list(recent_modes or [])
    weights, focus_scores = _heuristic_weights(cfg, ctx, moods, rel, history, recent_modes, rng)
    # Weighted random choice with deterministic jitter
    modes = list(MODES)
    vals = [weights[m] * rng.uniform(0.82, 1.18) for m in modes]
    pick = rng.uniform(0, sum(vals))
    acc = 0.0
    mode = modes[-1]
    for m, v in zip(modes, vals):
        acc += v
        if pick <= acc:
            mode = m
            break
    phase = str(ctx.get("phase") or "leisure").lower()
    if phase == "sleep":
        mode = "rest"
        focus = "bed"
    elif mode == "shared":
        if phase == "sport":
            focus = "sport"
        elif phase in ("sleep", "wakeup", "wind_down"):
            focus = "bed" if phase == "sleep" else "relax"
        else:
            focus = max(FOCUSES, key=lambda f: focus_scores.get(f, 0.0) * rng.uniform(0.85, 1.15))
            if focus == "bed" and phase not in ("sleep", "wind_down"):
                focus = "relax"
        # Relationship/mood guardrails: no forced closeness when tense/distant.
        if focus == "couple" and (float(rel.get("tension", 0.0)) >= 0.42 or float(rel.get("affinity", 50.0)) < 42):
            focus = "talk"
        if focus == "dance" and phase not in ("leisure", "relaxation", "quiet"):
            focus = "relax" if phase in ("relaxation", "quiet") else "talk"
    else:
        focus = "quiet" if mode in ("rest", "withdraw") else "relax"
    reasons = {
        "shared": f"Gemeinsam {FOCUS_LABELS.get(focus, focus)} passt zu Tageszeit, Stimmung und Beziehung.",
        "parallel": "Beide gehen einer eigenen Beschäftigung im selben Raum nach.",
        "withdraw": "Ein Avatar zieht sich für einen Moment bewusst zurück.",
        "rest": "Ruhige Phase ohne neue Reize oder ständige Aktivitätswechsel.",
    }
    return {"mode": mode, "focus": focus, "reason": reasons[mode], "source": "heuristic", "ts": now,
            "level": _level(cfg)}


def _plan_prompt(cfg: dict, ctx: dict, moods: dict, rel: dict, primary: str, comp: str,
                 history: list[str], recent_modes: list[str], deterministic: dict) -> tuple[str, str]:
    pname, cname = _names(cfg, primary, comp)
    pp = config.persona_for(cfg, primary); cp = config.persona_for(cfg, comp)
    mp = moods.get(primary) or {}; mc = moods.get(comp) or {}
    acts = [str(e.get("name") or e.get("id") or "") for e in (rel.get("shared_activity_log") or [])[-3:]]
    mems = [str(m.get("text") or "") for m in (rel.get("shared_memories") or [])[-2:]]
    system = (
        "Du planst das autonome Sozialleben zweier erwachsener Mitbewohner in einer virtuellen Wohnung. "
        "Wähle anhand von Tageszeit, Phase, Persönlichkeit, Stimmung, Beziehung, Aktivitätsverlauf und Nutzeranwesenheit genau EINE Option. "
        "Erfinde keine Ereignisse. Erzwinge keine Konflikte. Vermeide ständige Szenen- und Themenwechsel, Dauergespräche und unnötige Aktivität. "
        "Antworte NUR mit einem JSON-Objekt: {\"mode\":\"shared|parallel|withdraw|rest\",\"focus\":\"relax|talk|sport|dance|couple|bed|quiet\",\"reason\":\"kurz\"}."
    )
    user = (
        f"Jetzt: {duo._phase_now(ctx['now'])}, {ctx.get('phase_label') or ctx.get('phase')}, Szene {ctx.get('scene_label')}, "
        f"gerade {ctx.get('activity_name') or 'nichts Besonderes'}. "
        f"{pname}: {str(pp.get('traits') or '')[:100]}, Stimmung {mp.get('mood')}, Energie {mp.get('energy')}. "
        f"{cname}: {str(cp.get('traits') or '')[:100]}, Stimmung {mc.get('mood')}, Energie {mc.get('energy')}. "
        f"Beziehung: Sympathie {int(round(float(rel.get('affinity', 50))))}/100, Vertrautheit {int(round(float(rel.get('familiarity', 0))))}, "
        f"Spannung {int(round(float(rel.get('tension', 0)) * 100))}/100, Freundschaft {int(round(float(rel.get('friendship', 0.3))*100))}/100, "
        f"Vertrauen {int(round(float(rel.get('trust', 0.4))*100))}/100, Humor-Sync {int(round(float(rel.get('humor_sync', 0.25))*100))}/100. "
        + (f"Individuelle Eigenheiten {pname}: {personas.compact_line(cfg, primary, 180)}. " if personas.compact_line(cfg, primary, 180) else "")
        + (f"Individuelle Eigenheiten {cname}: {personas.compact_line(cfg, comp, 180)}. " if personas.compact_line(cfg, comp, 180) else "")
        + (f"Offene Verabredungen: {'; '.join(str(a.get('text') or '')[:70] for a in (rel.get('appointments') or [])[-2:] if isinstance(a, dict)) or 'keine'}. " if rel.get('appointments') else "")
        + f"Soziale Aktivität: {LEVEL_LABELS.get(_level(cfg))}. Nutzer anwesend: {'ja' if ctx.get('user_present') else 'nein/unklar'}; "
        f"Nutzer einbeziehen: {'ja' if ctx.get('include_user') else 'nein'}. "
        f"Letzte Aktivitäten: {', '.join(str(x) for x in history[-4:]) or 'keine'}. Letzte Modi: {', '.join(recent_modes[-4:]) or 'keine'}. "
        f"Tatsächliche gemeinsame Erlebnisse: {'; '.join(acts + mems) or 'keine'}. "
        f"Optionen: shared (gemeinsam, Fokus relax/talk/sport/dance/couple/bed), parallel (getrennt im selben Raum), withdraw (bewusster Rückzug), rest (Ruhe). "
        f"Neigungsvorschlag: {deterministic['mode']}/{deterministic['focus']}. Entscheide jetzt."
    )
    return system, user


def _parse_plan(raw: str, now: float, level: str) -> dict | None:
    text = str(raw or "").strip()
    m = re.search(r"\{.*\}", text, flags=re.S)
    obj = None
    if m:
        try:
            obj = json.loads(m.group(0))
        except Exception:
            obj = None
    if not isinstance(obj, dict):
        # tolerate a bare "shared relax" answer
        low = text.lower()
        mode = next((x for x in MODES if x in low), "")
        focus = next((x for x in FOCUSES if x in low), "")
        if not mode:
            return None
        obj = {"mode": mode, "focus": focus}
    mode = str(obj.get("mode") or "").strip().lower()
    focus = str(obj.get("focus") or "").strip().lower()
    if mode not in MODES:
        return None
    if focus not in FOCUSES:
        focus = "quiet" if mode in ("rest", "withdraw") else "relax"
    reason = re.sub(r"\s+", " ", str(obj.get("reason") or "")).strip()[:180]
    return {"mode": mode, "focus": focus, "reason": reason or "Entscheidung des lokalen LLM.",
            "source": "llm", "ts": now, "level": level}


async def decide_social_plan(session, cfg: dict, now: float | None = None, rng: random.Random | None = None,
                             force: bool = False) -> dict:
    now = _now(now)
    lc = living_mod.living_config(cfg)
    primary = str(getattr(session.living, "avatar", "") or cfg.get("active_avatar") or "mateo")
    comp = lc.get("companion") or ""
    ctx = social_context(session, cfg, now)
    persist = not bool(getattr(session, "private_mode", False))
    rt = _runtime(session)
    moods = {primary: duo.load_mood(primary, cfg, persist=persist, runtime=rt, now=now)}
    if comp and comp != primary:
        moods[comp] = duo.load_mood(comp, cfg, persist=persist, runtime=rt, now=now)
    rel = duo.load_relationship(primary, comp or primary, cfg, persist=persist, runtime=rt, now=now)
    hist = []
    try:
        hist = list((session.living.snapshot(now).get("history") or []) if session.living is not None else [])
    except Exception:
        hist = []
    recent_modes = list(getattr(session, "_social_recent_modes", []) or [])
    deterministic = choose_plan_deterministic(cfg, ctx, moods, rel, hist, recent_modes,
                                              rng=rng or random.Random(int(now) ^ 1337))
    level = _level(cfg)
    ttl = _PLAN_TTL.get(level, 600.0)
    sig = f"{primary}|{comp}|{ctx.get('phase')}|{ctx.get('scene')}|{level}|{int(now // max(30.0, ttl))}"
    cache = getattr(session, "_social_plan_cache", None)
    if isinstance(cache, dict) and not force and cache.get("sig") == sig and cache.get("plan"):
        return dict(cache["plan"])
    plan = deterministic
    try:
        if bool((cfg.get("proactive") or {}).get("use_llm", True)):
            system, user = _plan_prompt(cfg, ctx, moods, rel, primary, comp, hist, recent_modes, deterministic)
            raw = await asyncio.wait_for(
                llm_client.complete_chat([{"role": "system", "content": system}, {"role": "user", "content": user}],
                                         temperature=0.55, max_tokens=64, timeout=12), timeout=16)
            parsed = _parse_plan(raw or "", now, level)
            if parsed:
                # Guardrails independent of model output
                if parsed["mode"] == "shared" and ctx.get("phase") == "sleep":
                    parsed = {**parsed, "mode": "rest", "focus": "bed"}
                if parsed["focus"] == "couple" and (float(rel.get("tension", 0.0)) >= 0.42 or float(rel.get("affinity", 50.0)) < 42):
                    parsed = {**parsed, "focus": "talk"}
                plan = parsed
    except (asyncio.CancelledError,):
        raise
    except (LLMError, Exception) as exc:
        log.debug("social plan llm failed: %s", exc)
    try:
        session._social_plan_cache = {"sig": sig, "plan": dict(plan), "ts": now}
    except Exception:
        pass
    return plan


def next_initiative_interval(cfg: dict, primary: str, comp: str, rel: dict, moods: dict, ctx: dict,
                             rng: random.Random | None = None) -> float:
    rng = rng or random.Random()
    level = _level(cfg)
    lo, hi = _INITIATIVE_INTERVAL.get(level, _INITIATIVE_INTERVAL["balanced"])
    base = rng.uniform(lo, hi)
    try:
        p1 = living_mod.profile_for(primary, cfg); p2 = living_mod.profile_for(comp, cfg)
        sociability = (float(p1.get("sociability", 0.7) or 0.7) + float(p2.get("sociability", 0.7) or 0.7)) / 2.0
    except Exception:
        sociability = 0.7
    base *= 1.0 - (sociability - 0.7) * 0.35
    aff = float(rel.get("affinity", 50.0)); ten = float(rel.get("tension", 0.0))
    if aff >= 70:
        base *= 0.88
    if ten >= 0.42:
        base *= 1.25
    phase = str(ctx.get("phase") or "").lower()
    if phase == "sleep":
        base *= 2.2
    elif phase in ("relaxation", "wind_down", "quiet"):
        base *= 1.22
    elif phase == "sport":
        base *= 0.90
    return max(25.0, min(900.0, base))


# ---------------------------------------------------------------------------
# Initiative lines and execution
# ---------------------------------------------------------------------------
_FALLBACK_INITIATIVES = {
    ("shared", "relax"): ["Wollen wir uns zusammen aufs Sofa setzen und ein bisschen entspannen?",
                          "Komm, lass uns eine ruhige Minute zusammen verbringen."],
    ("shared", "talk"): ["Hast du Lust, dich kurz zu mir zu setzen und zu reden?",
                         "Ich würde gern ein bisschen mit dir plaudern – magst du?"],
    ("shared", "sport"): ["Lass uns zusammen eine Runde trainieren – bist du dabei?",
                          "Ich hätte Lust auf eine gemeinsame Übung. Machst du mit?"],
    ("shared", "dance"): ["Komm, lass uns zusammen tanzen!", "Ich habe gerade Lust auf Musik und ein bisschen Tanzen – du auch?"],
    ("shared", "couple"): ["Ich hätte Lust, dir ein bisschen näher zu sein. Magst du?", "Komm ein Stück näher – ich mag deine Nähe."],
    ("shared", "bed"): ["Wollen wir es uns zusammen im Bett gemütlich machen?", "Lass uns noch ein bisschen zusammen liegen bleiben."],
    ("parallel", "relax"): ["Ich mache mir jetzt eine ruhige Minute – bleib gern in der Nähe.", "Wir können jeder etwas für sich machen und trotzdem zusammen sein."],
    ("withdraw", "quiet"): ["Ich ziehe mich für einen Moment ein bisschen zurück und lese etwas.", "Ich brauche kurz eine ruhige Minute für mich – bin gleich wieder da."],
    ("rest", "quiet"): ["Lass uns einfach eine ruhige Pause machen.", "Ich mache jetzt eine kurze Ruhepause."],
}
_FALLBACK_INITIATIVES[("rest", "bed")] = ["Lass uns noch ein bisschen ruhen und Kraft tanken.", "Ich bleibe noch eine Weile ruhig liegen."]
_FALLBACK_INITIATIVES[("parallel", "quiet")] = _FALLBACK_INITIATIVES[("parallel", "relax")]


def build_initiative_prompt(cfg: dict, *, speaker_avatar: str, listener_avatar: str, plan: dict, context: dict,
                            rel: dict, mood_s: dict, recent_lines: list[dict]) -> list[dict]:
    sp = config.persona_for(cfg, speaker_avatar)
    sname = str(sp.get("name") or duo._persona_name(cfg, speaker_avatar))
    lname = duo._persona_name(cfg, listener_avatar)
    mode = plan.get("mode"); focus = plan.get("focus")
    p_line = personas.compact_line(cfg, speaker_avatar, limit=210)
    system = (
        f"Du bist {sname}, ein natürlicher, warmer Mitbewohner mit eigener Persönlichkeit. "
        f"Charakter: {str(sp.get('traits') or 'warm, aufmerksam')[:160]}. Sprechstil: {str(sp.get('speech_style') or 'natürlich')[:110]}. "
        + (f"Individuelle Eigenheiten: {p_line}. " if p_line else "") +
        f"Du sprichst mit {lname}. Du ergreifst gerade von dir aus eine Initiative und sprichst genau einen kurzen, natürlichen deutschen Satz (höchstens 16 Wörter). "
        "Keine Begrüßung, kein Markdown, keine Emojis, keine Sternchen, keine Erklärungen. Erfinde keine Erlebnisse oder Fakten. "
        "Wenn du den Nutzer einbeziehst, stelle eine kurze freundliche Frage oder Einladung."
    )
    mems = duo.recall_memories(rel, context, limit=3)
    lines_txt = "\n".join(f"{x.get('name') or x.get('speaker')}: {x.get('text')}" for x in recent_lines[-4:])
    mode_hint = {
        "shared": f"Schlage eine gemeinsame Aktivität vor ({FOCUS_LABELS.get(focus, focus)}).",
        "parallel": "Kündige eine eigene ruhige Beschäftigung an und bleib in der Nähe.",
        "withdraw": "Ziehe dich freundlich für einen Moment zurück, ohne den anderen abzuweisen.",
        "rest": "Schlage eine ruhige Pause vor.",
    }.get(mode, "Sprich einen kurzen natürlichen Satz.")
    parts = [
        f"Situation: {context.get('phase_label') or context.get('phase')} · {context.get('scene_label') or context.get('scene')}"
        + (f" · gerade: {context.get('activity_name')}" if context.get("activity_name") else "") + ".",
        f"Tageszeit: {context.get('daypart') or duo._phase_now()}.",
        f"Beziehung: {duo._relation_phrase(rel)}.",
        f"Deine Stimmung: {emotions.EMOTIONS.get(mood_s.get('mood'), {}).get('label', mood_s.get('mood'))}.",
        f"Deine Initiative: {mode_hint}",
    ]
    if mems:
        parts.append("Tatsächliche gemeinsame Erinnerungen (nur wenn passend, nichts erfinden): " + " | ".join(mems))
    if context.get("include_user") and context.get("user_present"):
        uname = str(context.get("user_name") or "der Nutzer")
        parts.append(f"{uname} ist anwesend; du darfst ihn kurz einbeziehen, z. B. fragen, ob er mitmacht.")
    if lines_txt:
        parts.append("Letzte Zeilen:\n" + lines_txt)
    parts.append(f"Formuliere jetzt {sname}s Satz an {lname}. Nur den gesprochenen Satz ausgeben.")
    return [{"role": "system", "content": system}, {"role": "user", "content": "\n".join(parts)}]


async def generate_initiative_line(cfg: dict, *, speaker_avatar: str, listener_avatar: str, plan: dict,
                                   context: dict, rel: dict, mood_s: dict, recent_lines: list[dict],
                                   rng: random.Random) -> tuple[str, str]:
    mode = str(plan.get("mode") or "shared"); focus = str(plan.get("focus") or "relax")
    recent_texts = [str(x.get("text") or "") for x in recent_lines[-6:]]
    if bool((cfg.get("proactive") or {}).get("use_llm", True)):
        try:
            msgs = build_initiative_prompt(cfg, speaker_avatar=speaker_avatar, listener_avatar=listener_avatar,
                                           plan=plan, context=context, rel=rel, mood_s=mood_s, recent_lines=recent_lines)
            raw = await asyncio.wait_for(
                llm_client.complete_chat(msgs, temperature=0.78, max_tokens=52, timeout=18), timeout=24)
            line = duo._clean_line(raw or "", duo._persona_name(cfg, speaker_avatar))
            if line and len(line) >= 4 and not duo._too_similar(line, recent_texts):
                return line, "llm"
        except (asyncio.CancelledError,):
            raise
        except (LLMError, Exception) as exc:
            log.debug("social initiative llm failed: %s", exc)
    pool = list(_FALLBACK_INITIATIVES.get((mode, focus)) or _FALLBACK_INITIATIVES.get((mode, "quiet"))
                or _FALLBACK_INITIATIVES[("shared", "relax")])
    rng.shuffle(pool)
    line = next((x for x in pool if not duo._too_similar(x, recent_texts)), pool[0])
    if context.get("include_user") and context.get("user_present") and rng.random() < 0.32:
        uname = str(context.get("user_name") or "du")
        extra = rng.choice([f" {uname}, kommst du auch dazu?", f" Was meinst du, {uname}?"])
        if len(line) + len(extra) <= 190:
            line += extra
    return line, "fallback"


def append_feed(session, entry: dict) -> None:
    try:
        feed = list(getattr(session, "_social_feed", []) or [])
    except Exception:
        feed = []
    feed.append(entry)
    try:
        session._social_feed = feed[-20:]
    except Exception:
        pass


def _initiative_payload(cfg: dict, speaker_role: str, speaker_avatar: str, listener_role: str,
                        listener_avatar: str, text: str, syn: dict | None, conv_id: str, plan: dict,
                        context: dict, gesture: dict, src: str, session=None) -> dict:
    payload = {
        "type": "duo_speech", "conv_id": conv_id, "index": 0,
        "speaker": speaker_role, "speaker_avatar": speaker_avatar,
        "speaker_name": duo._persona_name(cfg, speaker_avatar),
        "listener": listener_role, "listener_avatar": listener_avatar,
        "listener_name": duo._persona_name(cfg, listener_avatar),
        "text": text, "source": src, "initiative": plan.get("mode"), "initiative_focus": plan.get("focus"),
        "audio": (syn or {}).get("audio"), "timeline": (syn or {}).get("timeline"),
        "duration": (syn or {}).get("duration") or max(1.0, len(text) / 14.0),
        "sample_rate": (syn or {}).get("sample_rate"), "tts_ms": (syn or {}).get("tts_ms"),
        "emotion": emotions.payload(str(duo.load_mood(speaker_avatar, cfg, persist=False, runtime={}).get("mood") or "happy")),
        "listener_emotion": emotions.payload("happy"),
        "gesture": gesture, "interrupt": False, "interrupts_previous": False, "next_interrupt": False,
        "pair_id": str((getattr(getattr(session, "living", None), "current", None) or {}).get("pair_id") or ""),
        "scene": context.get("scene"), "ts": time.time(),
    }
    if syn and syn.get("audio_b64"):
        payload["audio_b64"] = syn["audio_b64"]
    return payload


async def record_social_activity(session, cfg: dict, plan: dict | None, now: float | None = None) -> dict | None:
    """Persist a shared activity only when LivingController actually started a shared pair."""
    now = _now(now)
    cur = dict(getattr(session.living, "current", None) or {}) if getattr(session, "living", None) is not None else {}
    if not cur or not cur.get("shared") or not cur.get("shared_with"):
        return None
    lc = living_mod.living_config(cfg)
    primary = str(getattr(session.living, "avatar", "") or cfg.get("active_avatar") or "mateo")
    comp = str(cur.get("shared_with") or lc.get("companion") or "")
    if not comp or comp == primary:
        return None
    persist = not bool(getattr(session, "private_mode", False))
    rt = _runtime(session)
    rel = duo.load_relationship(primary, comp, cfg, persist=persist, runtime=rt, now=now)
    comp_cur = dict(getattr(session.living, "companion_current", None) or {})
    kind = str(comp_cur.get("pair_kind") or (plan or {}).get("focus") or cur.get("category") or "activity")
    entry = duo.record_shared_activity(rel, {"id": cur.get("id"), "name": cur.get("name"), "scene": cur.get("scene")},
                                       kind=kind, scene=str(cur.get("scene") or ""), source="social", now=now)
    duo.update_relationship(rel, "activity", kind=kind,
                            activity={"id": cur.get("id"), "name": cur.get("name"), "scene": cur.get("scene")},
                            now=now)
    duo.save_relationship(rel, persist=persist, runtime=rt)
    for av in (primary, comp):
        ms = duo.load_mood(av, cfg, persist=persist, runtime=rt, now=now)
        duo.update_mood(ms, av, cfg, "activity", phase=str(cur.get("phase") or ""),
                        activity={"id": cur.get("id"), "name": cur.get("name"), "category": kind},
                        partner_affinity=rel.get("affinity", 50.0), now=now)
        duo.save_mood(av, ms, persist=persist, runtime=rt)
    return entry


async def run_social_initiative(session, cfg: dict, plan: dict, now: float | None = None) -> None:
    now = _now(now)
    lc = living_mod.living_config(cfg)
    primary = str(getattr(session.living, "avatar", "") or cfg.get("active_avatar") or "mateo")
    comp = lc.get("companion") or ""
    if not comp or comp == primary or session.state != "idle" or session.private_mode:
        return
    persist = not bool(getattr(session, "private_mode", False))
    rt = _runtime(session)
    ctx = social_context(session, cfg, now)
    rel = duo.load_relationship(primary, comp, cfg, persist=persist, runtime=rt, now=now)
    rng = random.Random(int(now) ^ 0x5F3759DF ^ int(getattr(session, "_social_token", 0) or 0))
    # Alternate speakers; in withdraw mode the more tired/less social avatar withdraws.
    mood_p = duo.load_mood(primary, cfg, persist=persist, runtime=rt, now=now)
    mood_c = duo.load_mood(comp, cfg, persist=persist, runtime=rt, now=now)
    if plan.get("mode") == "withdraw":
        sp_comp = float(mood_c.get("energy", 0.6)) <= float(mood_p.get("energy", 0.6))
    else:
        last_sp = str(rel.get("last_speaker") or "")
        if last_sp == primary:
            sp_comp = True
        elif last_sp == comp:
            sp_comp = False
        else:
            sp_comp = rng.random() < (0.5 + (float(mood_c.get("social", 0.6)) - float(mood_p.get("social", 0.6))) * 0.35)
    speaker_role = "companion" if sp_comp else "primary"
    listener_role = "primary" if sp_comp else "companion"
    speaker_avatar = comp if sp_comp else primary
    listener_avatar = primary if sp_comp else comp
    mood_s = mood_c if sp_comp else mood_p
    mood_l = mood_p if sp_comp else mood_c
    recent_lines = []
    for ln in (rel.get("recent_lines") or [])[-5:]:
        recent_lines.append({"speaker": ln.get("speaker"), "name": "Nutzer" if ln.get("speaker") == "user" else duo._persona_name(cfg, ln.get("speaker") or ""),
                             "text": ln.get("text")})
    token = int(getattr(session, "_social_token", 0) or 0)
    text, src = await generate_initiative_line(cfg, speaker_avatar=speaker_avatar, listener_avatar=listener_avatar,
                                               plan=plan, context=ctx, rel=rel, mood_s=mood_s,
                                               recent_lines=recent_lines, rng=rng)
    if token != int(getattr(session, "_social_token", 0) or 0) or session.state != "idle" or session.private_mode:
        return
    conv_id = f"social_{int(now)}_{uuid.uuid4().hex[:6]}"
    syn = await duo.synthesize_duo_line(text, speaker_avatar, str(mood_s.get("mood") or "happy"), conv_id, 0)
    if token != int(getattr(session, "_social_token", 0) or 0) or session.state != "idle" or session.private_mode:
        if syn and syn.get("wav"):
            try:
                Path(syn["wav"]).unlink(missing_ok=True)
            except Exception:
                pass
        return
    gesture = duo.choose_gestures(text, mood_s, mood_l, rel, rng)
    payload = _initiative_payload(cfg, speaker_role, speaker_avatar, listener_role, listener_avatar,
                                  text, syn, conv_id, plan, ctx, gesture, src, session=session)
    await session.send(payload)
    try:
        await session.manager.broadcast_admins({"type": "admin_duo_speech", "device_id": session.conn.device_id,
                                                "speaker": speaker_avatar, "text": text,
                                                "duration": payload.get("duration", 1.0)})
    except Exception:
        pass
    duo.update_mood(mood_s, speaker_avatar, cfg, "turn", phase=ctx.get("phase"),
                    activity={"id": ctx.get("activity_id"), "name": ctx.get("activity_name")},
                    text=text, partner_affinity=rel.get("affinity", 50.0), now=now)
    duo.update_relationship(rel, "turn", speaker=speaker_avatar, listener=listener_avatar, text=text, now=now)
    rel["last_speaker"] = speaker_avatar
    duo.save_mood(speaker_avatar, mood_s, persist=persist, runtime=rt)
    duo.save_relationship(rel, persist=persist, runtime=rt)
    entry = {"ts": time.time(), "kind": "initiative", "mode": plan.get("mode"), "focus": plan.get("focus"),
             "speaker": speaker_role, "speaker_avatar": speaker_avatar, "speaker_name": payload["speaker_name"],
             "text": text, "source": src, "conv_id": conv_id}
    append_feed(session, entry)
    loglist = list(getattr(session, "_duo_log", []) or [])
    loglist.append({"speaker": speaker_role, "speaker_name": payload["speaker_name"], "text": text,
                    "ts": time.time(), "conv_id": conv_id, "source": src})
    try:
        session._duo_log = loglist[-8:]
    except Exception:
        pass
    # Hand the decision to the LivingController so the matching scene/pair/individual
    # activity actually starts (client receives a regular living_action).
    activity_entry = None
    try:
        if getattr(session, "living", None) is not None:
            session.living.social_plan = dict(plan)
        maybe_living = getattr(session, "maybe_living", None)
        if callable(maybe_living):
            started = await maybe_living(now=now, force=True)
            if started:
                activity_entry = await record_social_activity(session, cfg, plan, now)
    except Exception as exc:
        log.debug("social activity start failed: %s", exc)
    try:
        session._social_last_at = time.time()
        modes = list(getattr(session, "_social_recent_modes", []) or [])
        modes.append(str(plan.get("mode") or "shared"))
        session._social_recent_modes = modes[-12:]
    except Exception:
        pass
    if activity_entry:
        append_feed(session, {"ts": time.time(), "kind": "shared_activity", "activity_id": activity_entry.get("id"),
                              "name": activity_entry.get("name"), "scene": activity_entry.get("scene"),
                              "activity_kind": activity_entry.get("kind")})
    try:
        if hasattr(session, "send_duo_state"):
            await session.send_duo_state()
        if hasattr(session, "send_social_state"):
            await session.send_social_state()
        await session.manager.broadcast_admins({"type": "admin_social_event", "device_id": session.conn.device_id,
                                                "mode": plan.get("mode"), "focus": plan.get("focus"),
                                                "speaker": speaker_avatar, "text": text,
                                                "shared_activity": bool(activity_entry)})
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Public state for API/UI
# ---------------------------------------------------------------------------
def public_state(session=None, cfg: dict | None = None, *, persist: bool = True, runtime: dict | None = None,
                 now: float | None = None) -> dict:
    cfg = cfg or config.load_config()
    now = _now(now)
    lc = living_mod.living_config(cfg)
    primary = str((getattr(getattr(session, "living", None), "avatar", "") if session is not None else "")
                  or cfg.get("active_avatar") or "mateo")
    comp = lc.get("companion") or ""
    level = _level(cfg)
    out = {
        "social_life": bool(lc.get("social_life", True)),
        "social_activity": level, "social_activity_label": LEVEL_LABELS[level],
        "social_include_user": bool(lc.get("social_include_user", True)),
        "levels": [{"id": k, "label": LEVEL_LABELS[k]} for k in SOCIAL_LEVELS],
        "primary": primary, "companion": comp,
        "plan": None, "feed": [], "recent_activities": [], "relationship": None,
    }
    if session is not None:
        try:
            out["feed"] = list(getattr(session, "_social_feed", []) or [])[-12:]
        except Exception:
            out["feed"] = []
        try:
            plan = getattr(session, "_social_plan_cache", None)
            out["plan"] = dict(plan.get("plan") or {}) if isinstance(plan, dict) else None
        except Exception:
            out["plan"] = None
        try:
            out["recent_modes"] = list(getattr(session, "_social_recent_modes", []) or [])[-8:]
        except Exception:
            pass
    if comp and comp != primary:
        rel = duo.load_relationship(primary, comp, cfg, persist=persist, runtime=runtime, now=now)
        out["recent_activities"] = [
            {"id": e.get("id"), "name": e.get("name"), "scene": e.get("scene"), "kind": e.get("kind"),
             "ts": e.get("ts"), "date": e.get("date")}
            for e in (rel.get("shared_activity_log") or [])[-6:]
        ]
        out["relationship"] = {
            "a": primary, "b": comp, "affinity": rel.get("affinity"), "familiarity": rel.get("familiarity"),
            "tension": rel.get("tension"), "bond": duo.public_state(cfg, persist=persist, runtime=runtime, now=now).get("relationship", {}).get("bond"),
            "friendship": rel.get("friendship"), "trust": rel.get("trust"), "humor_sync": rel.get("humor_sync"),
            "teases": rel.get("teases", 0), "disagreements": rel.get("disagreements", 0), "supports": rel.get("supports", 0),
            "appointments": list(rel.get("appointments") or [])[-4:],
            "shared_memories_count": len(rel.get("shared_memories") or []),
        }
    return out


def state_payload(session, cfg: dict | None = None, now: float | None = None) -> dict:
    cfg = cfg or config.load_config()
    persist = not bool(getattr(session, "private_mode", False))
    out = public_state(session, cfg, persist=persist, runtime=_runtime(session), now=now)
    out["type"] = "social_state"
    return out


def social_allowed(session, cfg: dict, now: float | None = None) -> tuple[bool, dict]:
    now = _now(now)
    if bool(getattr(session, "private_mode", False)):
        return False, {}
    if now < float(getattr(session, "user_quiet_until", 0.0) or 0.0):
        return False, {}
    lc = living_mod.living_config(cfg)
    if not lc.get("social_life", True):
        return False, {}
    try:
        if session.living is None or session.living.mode != "living":
            return False, {}
        if now < float(getattr(session.living, "manual_until", 0.0) or 0.0):
            return False, {}
        if now < float(getattr(session.living, "interaction_until", 0.0) or 0.0):
            return False, {}
    except Exception:
        return False, {}
    primary = str(getattr(session.living, "avatar", "") or cfg.get("active_avatar") or "mateo")
    comp = lc.get("companion") or ""
    if not comp or comp == primary:
        return False, {}
    ctx = social_context(session, cfg, now)
    phase = str(ctx.get("phase") or "").lower()
    if phase == "sleep":
        return False, ctx
    if ctx.get("scene") == "bathroom" or (getattr(session, "client_context", {}) or {}).get("shower"):
        return False, ctx
    return True, ctx

"""v72 individual persona model: normalized traits, humour, interests, habits and rhythms.

Existing ``config.avatar_personas`` remains the single stored source.  This module only
normalizes and formats those fields for living decisions, prompts, fallbacks and tests;
it does not replace Mateo's existing identity or create a second persona catalogue.
"""
from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from . import config

AVATAR_ALIASES = {"jannik": "jannik_schumann", "mateo": "mateo"}
EVENTS = ("joy", "stress", "tease", "conflict", "comfort")


def norm_avatar(avatar: str | None) -> str:
    aid = str(avatar or "mateo").strip().lower()
    return AVATAR_ALIASES.get(aid, aid)


def _as_list(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(x).strip() for x in value if str(x).strip()]
    if isinstance(value, str) and value.strip():
        return [x.strip() for x in re.split(r",|;|\n", value) if x.strip()]
    return []


def _as_dict(value: Any) -> dict:
    return dict(value) if isinstance(value, dict) else {}


def behavior_profile(cfg: dict | None = None, avatar: str | None = None) -> dict:
    """Return the effective individual persona with normalized v72 fields."""
    cfg = cfg or config.load_config()
    aid = norm_avatar(avatar or cfg.get("active_avatar") or "mateo")
    p = config.persona_for(cfg, aid)
    raw_persona = ((cfg.get("avatar_personas") or {}).get(aid) or {})
    rhythm = _as_dict(p.get("daily_rhythm") or raw_persona.get("daily_rhythm"))
    reactions = _as_dict(p.get("emotional_reactions") or raw_persona.get("emotional_reactions"))
    return {
        "avatar": aid,
        "name": str(p.get("name") or aid.replace("_", " ").title()),
        "traits": str(p.get("traits") or ""),
        "humor": str(p.get("humor") or ""),
        "speech_style": str(p.get("speech_style") or ""),
        "likes": str(p.get("likes") or ""),
        "dislikes": str(p.get("dislikes") or ""),
        "hobbies": _as_list(p.get("hobbies") or raw_persona.get("hobbies")),
        "interests": _as_list(p.get("interests") or raw_persona.get("interests")),
        "social_habits": str(p.get("social_habits") or ""),
        "daily_rhythm": rhythm,
        "favorite_activities": _as_list(p.get("favorite_activities") or raw_persona.get("favorite_activities")),
        "emotional_reactions": reactions,
        "flirt_style": str(p.get("flirt_style") or ""),
        "favorite_activity": str(p.get("favorite_activity") or ""),
    }


def prompt_block(cfg: dict | None = None, avatar: str | None = None, compact: bool = True) -> str:
    """Deterministic personality description used by all prompts (no LLM call)."""
    b = behavior_profile(cfg, avatar)
    parts = [f"Du bist {b['name']}."]
    if b["traits"]:
        parts.append(f"Charakter: {b['traits']}.")
    if b["humor"]:
        parts.append(f"Humor: {b['humor']}.")
    if b["speech_style"]:
        parts.append(f"Sprachstil: {b['speech_style']}.")
    if b["interests"] or b["hobbies"]:
        bits = []
        if b["interests"]:
            bits.append("Interessen: " + ", ".join(b["interests"]))
        if b["hobbies"]:
            bits.append("Hobbys: " + ", ".join(b["hobbies"]))
        parts.append("; ".join(bits) + ".")
    if b["likes"]:
        parts.append(f"Mag: {b['likes']}.")
    if b["dislikes"]:
        parts.append(f"Mag nicht: {b['dislikes']}.")
    if b["social_habits"]:
        parts.append(f"Sozial: {b['social_habits']}.")
    r = b["daily_rhythm"]
    if r:
        rhythm_bits = []
        if r.get("chronotype"):
            rhythm_bits.append("Chronotyp " + str(r.get("chronotype")))
        if r.get("peak"):
            rhythm_bits.append("aktive Zeit " + str(r.get("peak")))
        if rhythm_bits:
            parts.append("Tagesrhythmus: " + ", ".join(rhythm_bits) + ".")
    if b["favorite_activities"]:
        parts.append("Bevorzugte Aktivitäten: " + ", ".join(b["favorite_activities"][:5]) + ".")
    if b["emotional_reactions"]:
        reacts = [f"{k}: {v}" for k, v in b["emotional_reactions"].items() if k in EVENTS and v]
        if reacts:
            parts.append("Emotionale Reaktionen: " + "; ".join(reacts) + ".")
    if not compact and b["flirt_style"]:
        parts.append(f"Flirtstil: {b['flirt_style']}.")
    text = " ".join(parts)
    return text if compact else text[:1800]



def compact_line(cfg: dict | None = None, avatar: str | None = None, limit: int = 230) -> str:
    """Short deterministic persona line for compact local prompts (cache-stable per avatar)."""
    b = behavior_profile(cfg, avatar)
    bits = []
    if b["traits"]:
        bits.append("Charakter: " + b["traits"][:70])
    if b["humor"]:
        bits.append("Humor: " + b["humor"][:55])
    if b["interests"]:
        bits.append("Interessen: " + ", ".join(b["interests"][:2])[:55])
    elif b["hobbies"]:
        bits.append("Hobbys: " + ", ".join(b["hobbies"][:2])[:55])
    if b["social_habits"]:
        bits.append("Sozial: " + b["social_habits"][:60])
    r = b["daily_rhythm"]
    if r.get("chronotype"):
        bits.append("Rhythmus: " + str(r.get("chronotype")))
    if b["favorite_activities"]:
        bits.append("Gern: " + ", ".join(b["favorite_activities"][:3])[:50])
    if b["emotional_reactions"]:
        val = b["emotional_reactions"].get("joy") or next(iter(b["emotional_reactions"].values()), "")
        if val:
            bits.append("Freude: " + str(val)[:45])
    line = "; ".join(bits)
    if len(line) > limit:
        line = line[: max(0, limit - 1)].rsplit("; ", 1)[0] + "…"
    return line


def rhythm_energy(cfg: dict | None = None, avatar: str | None = None, now: datetime | float | None = None) -> float:
    """Return a gentle 0..1 energy multiplier from the persona's own daily rhythm."""
    b = behavior_profile(cfg, avatar)
    r = b["daily_rhythm"]
    try:
        hour = datetime.fromtimestamp(now).hour if isinstance(now, (int, float)) else (now.hour if now else datetime.now().hour)
    except Exception:
        hour = 12
    morning = float(r.get("morning_energy", 0.65) or 0.65)
    evening = float(r.get("evening_energy", 0.65) or 0.65)
    if 6 <= hour < 13:
        base = morning
    elif 17 <= hour < 24:
        base = evening
    elif hour >= 23 or hour < 6:
        base = min(morning, evening) * 0.72
    else:
        base = (morning + evening) / 2.0
    peak = str(r.get("peak") or "")
    if peak:
        for token in re.findall(r"\d{1,2}", peak):
            try:
                if int(token) % 24 == hour:
                    base = min(1.0, base + 0.08)
                    break
            except ValueError:
                pass
    return max(0.25, min(1.0, base))


def activity_affinity(cfg: dict | None, avatar: str | None, activity: dict | None) -> float:
    """Small deterministic preference multiplier for Living activity scoring."""
    if not isinstance(activity, dict):
        return 1.0
    b = behavior_profile(cfg, avatar)
    aid = str(activity.get("id") or "")
    clip = str(activity.get("clip") or "")
    name = str(activity.get("name") or "")
    hay = f"{aid} {clip} {name}".lower()
    bonus = 1.0
    favs = set(b["favorite_activities"]) | ({b["favorite_activity"]} if b["favorite_activity"] else set())
    if aid in favs or clip in favs:
        bonus *= 1.45
    for word in b["interests"] + b["hobbies"]:
        for tok in re.findall(r"[a-zäöüß]{4,}", word.lower()):
            if tok in ("musik", "kochen", "meer", "kaffee", "sport", "natur", "tanzen", "kino", "café", "cafe", "gitarre", "kaffee") and tok in hay:
                bonus *= 1.07
                break
    if any(tok in hay for tok in ("yoga", "stretch", "calisthenics", "workout")) and "sport" in (b["traits"] + " " + " ".join(b["interests"])).lower():
        bonus *= 1.12
    if any(tok in hay for tok in ("dance", "tanz")) and "tanz" in (b["traits"] + " " + " ".join(b["interests"])).lower():
        bonus *= 1.12
    return max(0.75, min(1.8, bonus))


def reaction(cfg: dict | None, avatar: str | None, event: str) -> str:
    b = behavior_profile(cfg, avatar)
    return str(b["emotional_reactions"].get(str(event), "") or "")


def fallback_line(cfg: dict | None, avatar: str | None, goal: str, recent: list[str], rng) -> str:
    """Persona-specific offline fallback so behaviour differs even without an LLM."""
    b = behavior_profile(cfg, avatar)
    name = b["name"]
    if goal == "invite_user":
        pools = {
            "mateo": ["Was meinst du, kommst du auch dazu?", "Magst du dich zu uns setzen?"],
            "jannik_schumann": ["Möchtest du auch mithören?", "Wenn du magst, setz dich gern dazu."],
            "mark_phillips": ["Bist du dabei?", "Kommst du mit?"],
            "colten_derozen": ["Na, machst du mit?", "Komm, sei dabei!"],
            "anton_drieger": ["Komm doch auch dazu, ja?", "Möchtest du mit uns plaudern?"],
            "ian_francis": ["Bist du bereit für die Challenge?", "Machst du mit?"],
            "johnny_schwarz": ["Kommst du auch dazu, Partner?", "Na, Lust auf ein bisschen Quatsch?"],
            "matthias_schweighoefer": ["Was sagst du dazu?", "Bist du dabei?"],
            "sun_jian_qi": ["Magst du dich dazusetzen?", "Komm gern dazu, wenn du möchtest."],
            "lorenz_walter": ["Setz dich zu uns, magst du?", "Komm, ein Platz ist noch frei."],
            "mateo_mateo": ["Kommst du mit uns feiern?", "Na, Lust auf einen schönen Abend zusammen?"],
        }
        pool = pools.get(b["avatar"], ["Was meinst du dazu?", "Kommst du auch dazu?"])
    elif goal in ("joke", "tease"):
        pools = {
            "mateo": ["Ich glaub, du willst mich nur zum Lachen bringen.", "Na, heute besonders frech unterwegs?"],
            "jannik_schumann": ["Das war jetzt ziemlich mutig von dir.", "Du bringst mich zum Schmunzeln."],
            "mark_phillips": ["Nicht schlecht, kleiner Angeber.", "Na, wer wird denn gleich übertreiben?"],
            "colten_derozen": ["Pass auf, sonst zieh ich dich gleich auf!", "Du forderst mich heute heraus, hm?"],
            "anton_drieger": ["Haha, du bist mir einer!", "Na warte, das zahle ich dir heim."],
            "ian_francis": ["Mutig, mal sehen ob du mithältst.", "Das war knapp, Sportsfreund."],
            "johnny_schwarz": ["Haha, guter Versuch!", "Du bist heute ja richtig frech."],
            "matthias_schweighoefer": ["Trockener Witz, gefällt mir.", "Na, du kleiner Charmeur."],
            "sun_jian_qi": ["Das war ziemlich mutig – und ziemlich sympathisch.", "Du bringst mich zum Lächeln."],
            "lorenz_walter": ["Trockener Humor, das gefällt mir.", "Na, du bist heute aber schlagfertig."],
            "mateo_mateo": ["Ha, du bist mir einer!", "Na warte, das zahle ich dir zurück."],
        }
        pool = pools.get(b["avatar"], ["Du bist heute aber frech.", "Das war ein guter Spruch."])
    elif goal in ("comfort", "reconcile"):
        pools = {
            "mateo": ["Komm, atmen wir kurz zusammen durch.", "Ich bin da, wenn du reden magst."],
            "jannik_schumann": ["Lass uns ruhig bleiben, ich höre dir zu.", "Das klingt schwer – erzähl es mir in Ruhe."],
            "mark_phillips": ["Ich bleib ruhig, sag mir einfach was los ist.", "Wir kriegen das hin, Schritt für Schritt."],
            "colten_derozen": ["Hey, ich bin da – wir machen das zusammen.", "Kopf hoch, ich bleib bei dir."],
            "anton_drieger": ["Komm her, ich hör dir zu.", "Alles gut, wir stehen das gemeinsam durch."],
            "ian_francis": ["Ich hör dir zu, ohne Urteil.", "Das war stark, dass du es sagst."],
            "johnny_schwarz": ["Ich bin da, auch wenn ich sonst Quatsch mache.", "Lass uns kurz durchatmen, ich bleib da."],
            "matthias_schweighoefer": ["Ich nehme das ernst – erzähl mir mehr.", "Wir finden einen ruhigen Weg."],
            "sun_jian_qi": ["Atme erst einmal tief durch – ich bleibe bei dir.", "Du musst das nicht allein tragen, erzähl mir in Ruhe."],
            "lorenz_walter": ["Ich bin da, wir gehen das Schritt für Schritt an.", "Erzähl mir, was dich gerade belastet."],
            "mateo_mateo": ["Komm her, ich hör dir zu.", "Wir stehen das gemeinsam durch, versprochen."],
        }
        pool = pools.get(b["avatar"], ["Ich bin da und höre zu.", "Lass uns ruhig reden."])
    elif goal in ("flirt",):
        pools = {
            "mateo": ["Deine Nähe fühlt sich heute besonders schön an.", "Ich mag es, wenn du so nah bist."],
            "jannik_schumann": ["Ich werde ganz still, wenn du so schaust.", "Schön, dass du gerade da bist."],
            "mark_phillips": ["Du siehst heute verdammt gut aus, weißt du.", "Komm ein Stück näher."],
            "colten_derozen": ["Wenn du so lächelst, werde ich schwach.", "Na, willst du mich herausfordern?"],
            "anton_drieger": ["Du machst mich ganz warm von innen.", "Komm, ich möchte dich kurz halten."],
            "ian_francis": ["Du hast mich gerade abgelenkt.", "Das war ein schöner Moment."],
            "johnny_schwarz": ["Schöne Augen hast du heute.", "Du bringst mich zum Grinsen."],
            "matthias_schweighoefer": ["Das war jetzt charmant.", "Ich mag diesen Moment mit dir."],
            "sun_jian_qi": ["Deine Ruhe tut mir unglaublich gut.", "Ich mag es, wie nahe du gerade bist."],
            "lorenz_walter": ["Du machst diesen Moment besonders.", "Bleib noch ein bisschen, ja?"],
            "mateo_mateo": ["Du bringst mein Herz zum Tanzen.", "Mit dir fühlt sich der Abend wie Sommer an."],
        }
        pool = pools.get(b["avatar"], ["Das war schön.", "Bleib gern noch ein bisschen."])
    else:
        # General persona flavour lines mixed with goal-specific neutral fallback
        pools = {
            "mateo": ["Mir fällt gerade mein Küchenspruch ein: Liebe geht durch den Magen.", "Ich könnte jetzt gut eine Runde am Meer durchatmen.", "Erzähl mal, was beschäftigt dich gerade?"],
            "jannik_schumann": ["Manchmal sagt ein leiser Moment mehr als viele Worte.", "Ich hab gerade an eine schöne Melodie gedacht.", "Willst du mir ein bisschen erzählen?"],
            "mark_phillips": ["Erst kurz bewegen, dann ist der Kopf wieder klar.", "Sag mir einfach geradeaus, was du denkst.", "Wir sollten eine Sache nach der anderen angehen."],
            "colten_derozen": ["Ich bräuchte mal wieder Musik und ein bisschen Schwung.", "War das eben nicht ein perfekter Moment für einen kleinen Tanz?", "Komm, sag mir was Spontanes."],
            "anton_drieger": ["Ich würde jetzt gern etwas Gutes kochen und mit dir reden.", "Setz dich ruhig, erzähl mir von deinem Tag.", "Zusammen fühlt sich der Tag gleich wärmer an."],
            "ian_francis": ["Klingt nach einer kleinen Herausforderung.", "Ich bin gespannt, wohin dich das führt.", "Was denkst du, wie weit willst du gehen?"],
            "johnny_schwarz": ["Lass mich raten: Wir brauchen jetzt dringend einen kleinen Spaß.", "Kaffee, Musik und ein guter Witz wären perfekt.", "Ich hab schon wieder eine spontane Idee."],
            "matthias_schweighoefer": ["Das hätte eine schöne Szene in einem Film sein können.", "Manchmal liegt die Pointe einfach im Moment.", "Erzähl weiter, ich hör dir gern zu."],
            "sun_jian_qi": ["Ein ruhiger Moment mit dir ist gerade genau das Richtige.", "Ich hab eine schöne Melodie im Kopf – magst du zuhören?", "Erzähl mir, was dir heute durch den Kopf geht."],
            "lorenz_walter": ["Ein guter Kaffee und ein ehrliches Gespräch – mehr braucht es oft nicht.", "Ich könnte jetzt etwas Schönes kochen. Was magst du?", "Lass uns den Moment einfach genießen."],
            "mateo_mateo": ["Ich hätte Lust auf Musik und ein bisschen Schwung!", "Weißt du, was ein perfekter Abend braucht? Gute Gesellschaft.", "Erzähl mir etwas Schönes – ich bin ganz Ohr."],
        }
        pool = pools.get(b["avatar"], ["Erzähl mir mehr."])
        # Keep existing mood-based goal lines available for richness
        from . import duo as _duo
        pool = pool + list(_duo._FALLBACK_LINES.get(str(b["avatar"]), [])) if False else pool
    import copy as _copy
    choices = list(pool)
    try:
        rng.shuffle(choices)
    except Exception:
        pass
    for line in choices:
        if not any(_norm_sim(line, r) for r in recent[-8:]):
            return line
    return choices[0] if choices else f"Ich bin da, {name}."


def _norm_sim(a: str, b: str) -> bool:
    na = set(re.findall(r"[a-zäöüß0-9]{3,}", str(a or "").lower()))
    nb = set(re.findall(r"[a-zäöüß0-9]{3,}", str(b or "").lower()))
    if not na or not nb:
        return False
    return len(na & nb) / max(1, len(na | nb)) >= 0.72


def all_profiles(cfg: dict | None = None) -> dict[str, dict]:
    cfg = cfg or config.load_config()
    ids = list((cfg.get("avatar_personas") or {}).keys())
    return {aid: behavior_profile(cfg, aid) for aid in ids if aid != "jannik_schumann" or "jannik_schumann" in ids}


def signature(cfg: dict | None, avatar: str | None) -> dict:
    b = behavior_profile(cfg, avatar)
    return {"avatar": b["avatar"], "humor": b["humor"], "hobbies": b["hobbies"], "social_habits": b["social_habits"],
            "favorite_activities": b["favorite_activities"], "daily_rhythm": b["daily_rhythm"],
            "emotional_reactions": b["emotional_reactions"], "prompt": prompt_block(cfg, avatar)}

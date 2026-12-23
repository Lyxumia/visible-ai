"""Single authoritative world state for prompts, situational answers and validation.

The simulation state (apartment actors, rooms, current activities, Living history)
is the source of truth.  The language model receives this compact factual block
before every answer and explicit current-state questions are additionally
validated and, if contradictory, regenerated or answered from the facts.
"""
from __future__ import annotations

import re
import time
from datetime import datetime
from typing import Any

from . import apartment, config, living as living_mod

# Only rooms that actually exist in the shared apartment layout are valid.
_HALLWAY = {"id": "hallway", "name": "Flur"}
_ROOM_SYNONYMS = {
    "living": ("wohnzimmer", "wohnbereich", "wohnung", "sofa", "couchtisch", "panoramafenster"),
    "bedroom": ("schlafzimmer", "bett", "nachttisch"),
    "kitchen": ("küche", "kueche", "essbereich", "esstisch", "herd", "insel", "spüle", "kühlschrank"),
    "study": ("arbeitszimmer", "schreibtisch", "computer", "laptop", "monitor", "bücherregal"),
    "sauna": ("sauna", "wellness", "aufguss", "holzsauna", "liege"),
    "fitness": ("fitnessbereich", "fitness", "hantel", "rudergerät", "bike", "matte", "training"),
    "bathroom": ("badezimmer", "bad", "dusche", "duschkopf", "badewanne", "waschtisch", "hocker"),
    "hallway": ("flur", "korridor", "diele", "haustür"),
}
# Places that do not exist in the flat.  Positive claims about them are
# rejected; hypothetical or negated mentions ("wir haben keinen Balkon") stay ok.
_NONEXISTENT_PLACES = (
    "balkon", "balkons", "terrasse", "garten", "pool", "strand", "see", "wald", "dach",
    "dachterrasse", "dachboden", "keller", "garage", "aufzug", "restaurant", "café", "cafe",
    "park", "hof", "veranda", "loggia",
)
_ACTIVITY_SYNONYMS = {
    "duschen": ("dusch", "wasser", "seife", "dampf"),
    "computerarbeit": ("computer", "laptop", "schreibtisch", "tippen", "monitor", "arbeit"),
    "kochen": ("koch", "herd", "pfanne", "topf", "rühren", "zubereiten"),
    "essen": ("ess", "frühstück", "mahlzeit", "teller", "trinken", "kaffee", "tee"),
    "sauna": ("sauna", "aufguss", "dampf", "schwitzen", "hitze"),
    "fitness": ("sport", "trainier", "workout", "hantel", "liegestütz", "dehnen", "yoga"),
    "pflege": ("pflege", "rasier", "zähn", "waschen", "dusche", "kämm", "frisier"),
    "gespraech": ("red", "erzähl", "unterhalt", "gespräch", "plauder"),
    "entspannung": ("entspann", "ausruh", "relax", "ruhe", "chill"),
    "schlafen": ("schlaf", "bett", "nickerchen", "ruhen"),
    "aufstehen": ("aufsteh", "aufgewacht", "wach"),
    "musik": ("musik", "lied", "hör", "playlist", "tanzen"),
    "lesen": ("les", "buch", "zeitschrift"),
    "putzen": ("putz", "aufräum", "sauber", "wisch", "staub"),
    "anziehen": ("anzieh", "umzieh", "kleidung", "outfit"),
}
_STOPWORDS = {"gerade", "einen", "eine", "einer", "eines", "oder", "aber", "dass", "nicht",
              "jetzt", "mehr", "sehr", "wieder", "etwas", "während", "dabei", "gleich", "schon", "noch"}
# Words that may follow "was macht/wo ist ..." but are pronouns, verbs or
# question fillers rather than names of residents.
_NAMED_STOP = {
    "dich", "mich", "uns", "euch", "dir", "mir", "ihm", "ihnen", "ihr", "wir", "ich", "du",
    "er", "sie", "es", "man", "das", "dies", "dieses", "alles", "noch", "denn", "eigentlich",
    "heute", "morgen", "gestern", "jetzt", "gerade", "immer", "so", "am", "im", "in", "an",
    "auf", "mit", "bei", "zu", "der", "die", "das", "dem", "den", "ein", "eine", "einen",
    "einem", "einer", "viel", "mehr", "etwas", "nichts", "schon", "mal", "hier", "da", "dort",
    "was", "wer", "wie", "warum", "wieso", "wann", "wo", "wohin", "woher", "welcher", "welche",
    "macht", "tut", "ist", "hat", "sind", "seid", "bist", "habt", "haben", "kann", "kannst",
    "soll", "sollst", "will", "willst", "magst", "mag", "möchtest", "möchte", "würdest", "würde",
    "gibt", "geht", "läuft", "steht", "sitzt", "liegt", "kocht", "duscht", "arbeitet", "träumt",
    "denkt", "fühlt", "braucht", "sucht", "findet", "meinst", "glaubst", "weißt", "siehst",
    "hörst", "tust", "machst", "schön", "schönes", "gutes", "glücklich", "froh", "traurig",
    "musik", "liebe", "arbeit", "stress", "spaß", "freude", "angst", "lust", "zeit", "wetter",
}
_NAMED_FRAGMENT_RE = re.compile(r"\b(?:was\s+macht|wo\s+ist|was\s+tut|was\s+hat)\s+([a-zäöüß][a-zäöüß\-]{2,})")
_HYPOTHETICAL_RE = re.compile(
    r"\b(wenn|würde|würden|würdest|könnte|könnten|könntest|stell\s+dir|vorstellen|träum\w*|traum|"
    r"geschichte|märchen|beispiel|so\s+wie|als\s+ob|früher|damals|eigentlich|gern|gerne|mag|"
    r"liebe\s+ich|vermiss\w*|sehnsucht|reise|urlaub|wäre|hätte|klingt|wirkt|vorschlag|tipp|"
    r"tun\s+als)\b")
_FUTURE_Q_RE = re.compile(r"\b(heute\s+abend|heute\s+nacht|morgen|später|danach|planst|planen|"
                          r"vor\s+hast|vorhaben|würdest|würden|möchtest|sollen\s+wir|werdet\s+ihr)\b")
_HISTORY_Q_RE = re.compile(r"\b(was\s+hast\s+du\s+(?:heute|bisher|schon|gemacht|getrieben|erlebt)|"
                           r"was\s+habt\s+ihr\s+(?:heute|bisher|schon|gemacht|getrieben|erlebt))\b")
_TIME_Q_RE = re.compile(r"\b(hast\s+du\s+(?:gerade\s+)?zeit|bist\s+du\s+frei)\b")


def _named_fragment(question: str) -> str | None:
    m = _NAMED_FRAGMENT_RE.search(_norm(question))
    if not m:
        return None
    frag = m.group(1)
    return None if frag in _NAMED_STOP else frag


def _known_resident_names(world: dict) -> set[str]:
    names: set[str] = set()
    for a in (world.get("actors") or []):
        for field in ("name", "avatar"):
            n = _norm(str(a.get(field) or "").replace("_", " "))
            if n:
                names.add(n)
                names.update(part for part in n.split() if len(part) >= 4)
    for e in (world.get("inactive") or []):
        n = _norm(str(e.get("name") or ""))
        if n:
            names.add(n)
            names.update(part for part in n.split() if len(part) >= 4)
    return names


def _sentence_hypothetical(sent: str) -> bool:
    return bool(_HYPOTHETICAL_RE.search(sent))


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "").strip().lower())


def _norm_avatar_name(avatar: str | None) -> str:
    aid = str(avatar or "").strip().lower()
    return "jannik_schumann" if aid in ("jannik", "jannik_schumann") else aid


def _room_map() -> tuple[dict[str, str], list[dict[str, str]]]:
    rooms = []
    names: dict[str, str] = {}
    try:
        lay = apartment.layout()
        definitions = lay.get("rooms") or {}
        for rid in apartment.ROOM_ORDER:
            rd = definitions.get(rid) or {}
            name = str(rd.get("name") or apartment.ROOM_NAMES.get(rid) or rid)
            names[rid] = name
            rooms.append({"id": rid, "name": name})
        if lay.get("corridor"):
            names["hallway"] = _HALLWAY["name"]
            rooms.append(dict(_HALLWAY))
    except Exception:
        names = dict(apartment.ROOM_NAMES)
        rooms = [{"id": rid, "name": name} for rid, name in names.items()]
    return names, rooms


def _activity_catalog() -> dict[str, dict[str, Any]]:
    try:
        catalog = living_mod._public_catalog()
        if isinstance(catalog, dict):
            return catalog
    except Exception:
        pass
    return {}


def _activity_label(actor: dict[str, Any], catalog: dict[str, dict[str, Any]]) -> tuple[str, str, str]:
    aid = str(actor.get("activity") or "").strip()
    name = str(actor.get("activity_name") or "").strip()
    entry = catalog.get(aid) or {}
    if not name:
        name = str(entry.get("name") or "").strip()
    category = str(entry.get("category") or actor.get("category") or "").strip()
    return aid, name or aid, category


def _actor_entry(actor: dict[str, Any], catalog: dict[str, dict[str, Any]],
                 room_names: dict[str, str]) -> dict[str, Any] | None:
    if not isinstance(actor, dict):
        return None
    avatar = str(actor.get("avatar") or "").strip()
    if not avatar:
        return None
    room = str(actor.get("room") or "living").strip()
    if room not in room_names:
        room = "living"
    aid, label, category = _activity_label(actor, catalog)
    return {
        "avatar": avatar,
        "room": room,
        "room_name": room_names.get(room, room),
        "activity": aid,
        "activity_name": label,
        "category": category,
        "status": str(actor.get("status") or ("activity" if aid else "idle")),
        "pair_id": str(actor.get("pair_id") or ""),
        "social": str(actor.get("social") or ""),
        "outfit": str(actor.get("outfit") or ""),
    }


def _name_for(cfg: dict, avatar: str) -> str:
    if not avatar:
        return ""
    try:
        p = config.persona_for(cfg, avatar) or {}
        n = str(p.get("name") or "").strip()
        if n:
            return n
    except Exception:
        pass
    try:
        p = (cfg.get("avatar_personas") or {}).get(avatar) or {}
        n = str(p.get("name") or "").strip()
        if n:
            return n
    except Exception:
        pass
    return avatar.replace("_", " ").title()


def _recent_names(avatar: str, apt_state: dict, catalog: dict[str, dict], limit: int = 4) -> list[str]:
    out: list[str] = []
    hist = ((apt_state.get("history") or {}).get(avatar) or {}) if isinstance(apt_state, dict) else {}
    ids = list(hist.get("activities") or [])[-limit:]
    for aid in reversed(ids):
        e = catalog.get(str(aid)) or {}
        nm = str(e.get("name") or aid).strip()
        if nm and nm not in out:
            out.append(nm)
    return out


def build_world_state(session: Any, cfg: dict | None = None, now: float | None = None,
                      target_avatar: str | None = None) -> dict[str, Any]:
    cfg = cfg or config.load_config()
    now = float(now if now is not None else time.time())
    room_names, rooms = _room_map()
    catalog = _activity_catalog()
    snap: dict[str, Any] = {}
    living = getattr(session, "living", None)
    if living is not None and hasattr(living, "snapshot"):
        try:
            snap = living.snapshot(now) or {}
        except Exception:
            snap = {}
    apt_state = snap.get("apartment") if isinstance(snap.get("apartment"), dict) else None
    if not apt_state or not apt_state.get("actors"):
        try:
            apt_state = apartment.public_state(now)
        except Exception:
            apt_state = {"actors": {}, "history": {}}
    raw_actors = apt_state.get("actors") or {}
    active_avatar = str(cfg.get("active_avatar") or "mateo")
    lc = living_mod.living_config(cfg)
    companion_id = str(lc.get("companion") or "")
    actors: list[dict[str, Any]] = []
    ordered_keys = ["primary", "companion"] + sorted(
        str(k) for k in raw_actors.keys() if str(k) not in ("primary", "companion"))
    for key in ordered_keys:
        raw = dict(raw_actors.get(key) or {})
        if not raw.get("avatar"):
            if key == "primary" and active_avatar:
                raw = {"avatar": active_avatar, "room": "living", "status": "idle", "activity": ""}
            else:
                continue
        if key == "primary" and str(raw.get("avatar")) != active_avatar and not raw.get("activity"):
            raw["avatar"] = active_avatar
        entry = _actor_entry(raw, catalog, room_names)
        if not entry:
            continue
        entry["key"] = key
        entry["name"] = _name_for(cfg, entry["avatar"])
        entry["recent"] = _recent_names(entry["avatar"], apt_state, catalog)
        entry["role"] = ("primary" if key == "primary" else
                         ("companion" if key == "companion" or entry["avatar"] == companion_id else "resident"))
        actors.append(entry)
    # Current living action is authoritative for primary when an apartment
    # snapshot lags behind the controller by one tick.
    cur = snap.get("current") if isinstance(snap.get("current"), dict) else {}
    if cur:
        prim = next((a for a in actors if a["key"] == "primary"), None)
        if prim is not None:
            aid = str(cur.get("id") or prim.get("activity") or "")
            name = str(cur.get("name") or prim.get("activity_name") or aid)
            cat = str((catalog.get(aid) or {}).get("category") or prim.get("category") or "")
            prim["activity"] = aid
            prim["activity_name"] = name or aid
            prim["category"] = cat
            prim["status"] = "activity" if aid else prim.get("status", "idle")
            scene = str(cur.get("scene") or "")
            if scene:
                room = apartment.room_for_scene(scene)
                if room in room_names:
                    prim["room"] = room
                    prim["room_name"] = room_names[room]
            prim["ends_at"] = cur.get("ends_at")
            prim["started_at"] = cur.get("started_at")
            prim["pair_id"] = str(cur.get("pair_id") or prim.get("pair_id") or "")
    # Include the companion's independent action from the controller snapshot.
    comp_cur = snap.get("companion_current") if isinstance(snap.get("companion_current"), dict) else {}
    if comp_cur and companion_id:
        comp = next((a for a in actors if a["key"] == "companion" or a["avatar"] == companion_id), None)
        if comp is not None:
            aid = str(comp_cur.get("id") or comp.get("activity") or "")
            comp["activity"] = aid
            comp["activity_name"] = str(comp_cur.get("activity_name") or comp_cur.get("name")
                                         or (catalog.get(aid) or {}).get("name") or aid)
            comp["category"] = str((catalog.get(aid) or {}).get("category") or comp.get("category") or "")
            comp["status"] = "activity" if aid else comp.get("status", "idle")
            scene = str(comp_cur.get("scene") or "")
            if scene:
                room = apartment.room_for_scene(scene)
                if room in room_names:
                    comp["room"] = room
                    comp["room_name"] = room_names[room]
    # Extra residents' current action from the controller snapshot.
    res_currents = snap.get("resident_currents") if isinstance(snap.get("resident_currents"), dict) else {}
    for rav, rcur in res_currents.items():
        if not isinstance(rcur, dict):
            continue
        ent = next((a for a in actors if a["avatar"] == _norm_avatar_name(rav) or a["key"] == "resident_" + str(rav)), None)
        if ent is None:
            continue
        aid = str(rcur.get("id") or ent.get("activity") or "")
        ent["activity"] = aid
        ent["activity_name"] = str(rcur.get("activity_name") or rcur.get("name") or ent.get("activity_name") or aid)
        ent["category"] = str((catalog.get(aid) or {}).get("category") or ent.get("category") or "")
        ent["status"] = "activity" if aid else ent.get("status", "idle")
        scene = str(rcur.get("scene") or "")
        if scene:
            room = apartment.room_for_scene(scene)
            if room in room_names:
                ent["room"] = room
                ent["room_name"] = room_names[room]
        ent["ends_at"] = rcur.get("ends_at")
        ent["started_at"] = rcur.get("started_at")
    target_avatar = str(target_avatar or getattr(session, "response_avatar_id", "") or active_avatar)
    target = next((a for a in actors if a["avatar"] == target_avatar), None)
    if target is None and actors:
        target = next((a for a in actors if a["key"] == "primary"), actors[0])
    # Client context can mark a shower even before the apartment snapshot update.
    ctx = getattr(session, "client_context", {}) or {}
    shower = str(ctx.get("shower") or "").strip().lower()
    if shower in ("run", "hair", "soap", "rinse") and target is not None:
        target["room"] = "bathroom"
        target["room_name"] = room_names.get("bathroom", "Badezimmer")
        if not target.get("activity") or "dusch" not in str(target.get("activity_name") or "").lower():
            target["activity"] = target.get("activity") or "shower_" + shower
            target["activity_name"] = "Duschen" if shower == "run" else ("Haare waschen" if shower == "hair" else ("Einseifen" if shower == "soap" else "Abspülen"))
            target["category"] = "pflege"
            target["status"] = "activity"
    own_avatar = str(getattr(session, "response_avatar_id", "") or active_avatar)
    own = next((a for a in actors if a["avatar"] == own_avatar), target)
    present_others = []
    if own:
        present_others = [a["name"] for a in actors if a["avatar"] != own["avatar"] and a["room"] == own["room"]]
    # Names of known residents that are not active in the flat right now.
    active_ids = {a["avatar"] for a in actors}
    known = set()
    for k, v in (cfg.get("avatar_personas") or {}).items():
        if isinstance(v, dict) and v.get("name"):
            known.add((str(k), str(v["name"])))
    inactive = [{"avatar": k, "name": n} for k, n in sorted(known) if k not in active_ids]
    nxt = snap.get("next") if isinstance(snap.get("next"), dict) else None
    return {
        "now": now,
        "time_label": datetime.fromtimestamp(now).strftime("%d.%m.%Y, %H:%M"),
        "rooms": rooms,
        "room_names": room_names,
        "actors": actors,
        "target": target,
        "own": own,
        "present_others": present_others,
        "inactive": inactive,
        "next": ({"phase": str(nxt.get("phase") or ""), "label": str(nxt.get("label") or ""),
                  "start": nxt.get("start")} if nxt else None),
        "shower": shower,
    }


def actor_named(world: dict, text: str) -> dict[str, Any] | None:
    low = _norm(text)
    for a in world.get("actors") or []:
        names = {a.get("name", ""), a.get("avatar", "").replace("_", " ")}
        for n in names:
            n = _norm(n)
            if n and (re.search(r"\b" + re.escape(n) + r"\b", low) or (len(n.split()) == 1 and len(n) >= 4 and n in low)):
                return a
    return None


def _expected_keywords(entry: dict[str, Any], world: dict) -> set[str]:
    words: set[str] = set()
    room = str(entry.get("room") or "")
    for w in _ROOM_SYNONYMS.get(room, ()):
        words.add(w)
    rn = _norm(entry.get("room_name") or world.get("room_names", {}).get(room, ""))
    for w in re.findall(r"[a-zäöüß]{3,}", rn):
        words.add(w)
    for field in ("activity_name", "activity"):
        for w in re.findall(r"[a-zäöüß]{4,}", _norm(entry.get(field) or "")):
            if w not in _STOPWORDS:
                words.add(w)
    low = _norm(f"{entry.get('activity') or ''} {entry.get('activity_name') or ''} {entry.get('category') or ''}")
    for key, syns in _ACTIVITY_SYNONYMS.items():
        if key in low or any(s in low for s in syns):
            words.update(syns)
    if str(entry.get("room") or "") == "bathroom":
        words.update(_ACTIVITY_SYNONYMS["duschen"])
    return {w for w in words if len(w) >= 3}


def _question_target(question: str, world: dict) -> tuple[dict[str, Any] | None, bool]:
    low = _norm(question)
    named = actor_named(world, low)
    if named:
        return named, False
    if re.search(r"\b(was\s+macht|wo\s+ist|was\s+tut)\s+(er|sie)\b", low):
        # Resolve "er/sie" to another resident when one is present.
        others = [a for a in world.get("actors") or [] if a is not world.get("own")]
        if others:
            return others[0], False
    return world.get("own") or world.get("target"), True


def is_situational_question(question: str, world: dict | None = None) -> bool:
    low = _norm(question)
    if not low:
        return False
    state_patterns = (
        r"\b(?:was\s+machst|was\s+tust|was\s+treibst)\s+du\b",
        r"\bwo\s+(?:bist|stehst|bleibst)\s+du\b",
        r"\bwas\s+macht\s+(?:er|sie|ihr|man)\b",
        r"\bwo\s+ist\s+(?:er|sie|du)\b",
        r"\bwo\s+steckt\s+(?:er|sie)\b",
        r"\bwas\s+tut\s+(?:er|sie|ihr)\b",
        r"\bwomit\s+bist\s+du\b",
        r"\bbist\s+du\s+gerade\b",
        r"\bwas\s+hast\s+du\s+(?:heute|gerade|schon|bisher)\b[^?]{0,32}\b(?:gemacht|getrieben)\b",
        r"\bwas\s+hast\s+du\s+(?:heute|gerade|schon|bisher)\s*\?",
        r"\bwas\s+hat\s+\w+\s+(?:heute|gerade|schon)\b[^?]{0,24}\b(?:gemacht|getrieben)\b",
        r"\bwas\s+macht\s+ihr\b",
        r"\bwas\s+habt\s+ihr\b",
        r"\bwas\s+plant\s+ihr\b",
        r"\bwas\s+steht\s+(?:heute|jetzt)\s+an\b",
        r"\bhast\s+du\s+(?:gerade\s+)?zeit\b",
        r"\bbist\s+du\s+frei\b",
        r"\b(?:warum|wieso)\s+bist\s+du\b",
        r"\bwarum\s+stehst\s+du\b",
        r"\bwer\s+ist\s+(?:noch\s+)?(?:zu\s+hause|hier|da|anwesend|in\s+der\s+wohnung)\b",
        r"\bwer\s+ist\s+noch\b",
        r"\bwer\s+(?:wohnt|lebt)\s+hier\b",
        r"\bwobei\s+bist\s+du\b",
    )
    if any(re.search(pat, low) for pat in state_patterns):
        return True
    if world and actor_named(world, low):
        if low.endswith("?") and re.search(r"\b(wo|was|wer|macht|machst|ist|bist|hast|hat|zeit|heute|gerade|jetzt|abend)\b", low):
            return True
    return False


def is_world_sensitive(text: str, world: dict | None = None) -> bool:
    """True when an answer could plausibly state apartment/resident facts.

    Only concrete apartment/location/resident references qualify.  Generic
    time or hobby words ("heute", "Abend", "Stress", "Spanisch") must keep the
    normal persona conversation path; those replies are still validated against
    the world state before any speech is emitted.
    """
    low = _norm(text)
    if not low:
        return False
    if is_situational_question(text, world):
        return True
    if world and actor_named(world, low):
        return True
    return bool(re.search(
        r"\b(hier|wohnung|zimmer|raum|küche|kueche|bad|badezimmer|dusche|schlafzimmer|wohnzimmer|"
        r"arbeitszimmer|sauna|fitnessbereich|flur|balkon|garten|terrasse|keller|zuhause|zu\s+hause|"
        r"wir|uns|unser\w*|euch|euer\w*|zusammen|besuch|bewohner\w*|mitbewohner\w*|companion|"
        r"wohnt|lebt|bleibt|kommt)\b", low))


def _sentence_negated(sent: str) -> bool:
    return bool(re.search(r"\b(nicht|kein|keine|keinen|keinem|keiner|nie|niemals|ohne|weder|nirgends|"
                          r"woanders|offline|nicht\s+(?:hier|da|zu\s+hause|anwesend|in\s+der\s+wohnung))\b", sent))


def validate_answer(answer: str, question: str, world: dict) -> dict[str, Any]:
    text = _norm(answer)
    issues: list[str] = []
    sentences = [s.strip() for s in re.split(r"(?<=[.!?…])\s+", text) if s.strip()]
    for place in _NONEXISTENT_PLACES:
        for sent in sentences:
            if re.search(r"\b" + re.escape(place) + r"\b", sent):
                if (not re.search(r"\b(kein|keine|keinen|keinem|nicht|ohne|weder|nirgends|gibt\s+es\s+hier)\b", sent)
                        and not _sentence_hypothetical(sent)):
                    issues.append(f"nicht vorhandener Ort erwähnt: {place}")
                    break
    entry, is_self = _question_target(question, world)
    lowq = _norm(question)
    asks_state = is_situational_question(question, world)
    future_q = bool(_FUTURE_Q_RE.search(lowq))
    history_q = bool(_HISTORY_Q_RE.search(lowq))
    time_q = bool(_TIME_Q_RE.search(lowq))
    wants_own_state = bool(asks_state and is_self and not future_q and not history_q and not time_q)
    if wants_own_state and entry is not None:
        expected = _expected_keywords(entry, world)
        has_fact = any(w in text for w in expected)
        if expected and not has_fact:
            issues.append(f"aktuelle Aktivität/Raum ({entry.get('room_name')} / {entry.get('activity_name')}) fehlt")
        elif not expected and entry.get("room_name") and _norm(entry["room_name"]) not in text:
            issues.append("bekannter Aufenthaltsort fehlt")
    # Current-state question about another active resident (e.g. "Was macht Mark?").
    if asks_state and not is_self and entry is not None and not future_q and not history_q and not time_q:
        expected_n = _expected_keywords(entry, world)
        if expected_n and not any(w in text for w in expected_n):
            issues.append(f"aktuelle Aktivität/Raum von {entry.get('name')} ({entry.get('room_name')} / {entry.get('activity_name')}) fehlt")
    # Questions about a named resident who is not active must not invent them.
    named_fragment = _named_fragment(lowq)
    if named_fragment and actor_named(world, named_fragment) is None:
        known = _known_resident_names(world)
        if named_fragment in known or any(named_fragment in n for n in known):
            if not _sentence_negated(text):
                issues.append(f"{named_fragment} ist nicht als aktiver Bewohner anwesend")
    # Ordinary answers must not relocate or invent residents either.
    for sent in sentences:
        if _sentence_negated(sent) or _sentence_hypothetical(sent):
            continue
        for a in world.get("actors") or []:
            names = [str(a.get("name") or ""), str(a.get("avatar") or "").replace("_", " ")]
            names = [_norm(n) for n in names if n]
            if not any(re.search(r"\b" + re.escape(n) + r"\b", sent) for n in names):
                continue
            actual_room = str(a.get("room") or "")
            for rid, aliases in _ROOM_SYNONYMS.items():
                if rid == actual_room:
                    continue
                if any(re.search(r"\b(?:in|im|am|beim|auf)\s+(?:der|dem|den)?\s*" + re.escape(al) + r"\b", sent)
                       for al in aliases):
                    # Only reject positive location assertions when the sentence states presence now.
                    if not re.search(r"\b(?:immer|früher|sonst|normalerweise|mag|liebt|gehört|gehört\s+zu)\b", sent):
                        issues.append(f"{a.get('name')} ist tatsächlich im Raum {a.get('room_name')}, nicht in {rid}")
                        break
        for ina in world.get("inactive") or []:
            nm = _norm(ina.get("name") or "")
            if nm and re.search(r"\b" + re.escape(nm) + r"\b", sent):
                if re.search(r"\b(ist|steht|sitzt|liegt|macht|kocht|duscht|kommt|wohnt)\b", sent) and not _sentence_negated(sent):
                    issues.append(f"{ina.get('name')} ist nicht als aktiver Bewohner anwesend")
    return {"ok": not issues, "issues": issues, "answer": answer}

def _next_phrase(world: dict, lang: str = "de") -> str:
    nxt = world.get("next") or {}
    label = str(nxt.get("label") or nxt.get("phase") or "").strip().lower()
    if lang == "es":
        return ""
    if any(k in label for k in ("hygiene", "pflege", "bad")):
        return "Danach ziehe ich mich an."
    if "arbeit" in label or "work" in label:
        return "Danach mache ich kurz Pause."
    return ""


def factual_answer(question: str, world: dict, lang: str | None = None) -> str:
    """Deterministic truthful answer built only from the world state.

    This is only the fallback for contradictions/LLM failures; the normal path
    still generates a natural persona answer constrained and validated by the
    same state.
    """
    lang = lang or "de"
    lowq = _norm(question)
    entry, is_self = _question_target(question, world)
    actors = world.get("actors") or []
    own = world.get("own") or world.get("target")
    named_fragment = _named_fragment(lowq)
    if named_fragment and actor_named(world, named_fragment) is None:
        known = _known_resident_names(world)
        if named_fragment in known or any(named_fragment in n for n in known):
            if lang == "es":
                return "Esa persona no está ahora en la vivienda."
            return f"{named_fragment.capitalize()} ist gerade nicht in der Wohnung."
    # Who is at home?
    if re.search(r"\b(wer\s+ist\s+(?:noch\s+)?(?:zu\s+hause|hier|da|anwesend)|wer\s+ist\s+noch|wer\s+wohnt\s+hier|wer\s+lebt\s+hier)\b", lowq):
        if lang == "es":
            return "En casa están " + ", ".join(a.get("name") or a.get("avatar") or "" for a in actors) + "."
        parts = []
        for a in actors:
            nm = a.get("name") or a.get("avatar") or ""
            rm = a.get("room_name") or ""
            act = a.get("activity_name") or ""
            parts.append(f"{nm} ({rm}{', ' + act if act else ''})")
        inactive_names = [str(e.get("name") or "") for e in (world.get("inactive") or []) if e.get("name")]
        ans = "Zu Hause sind gerade " + " und ".join(parts) + "."
        if inactive_names:
            ans += " Nicht in der Wohnung: " + ", ".join(inactive_names[:4]) + "."
        return ans
    if entry is None:
        return "Ich bin gerade hier." if lang == "de" else "Estoy aquí."
    name = entry.get("name") or entry.get("avatar") or "Ich"
    room = entry.get("room") or ""
    room_name = entry.get("room_name") or world.get("room_names", {}).get(room, "")
    activity = entry.get("activity") or ""
    label = entry.get("activity_name") or activity
    low = _norm(f"{activity} {label} {entry.get('category') or ''}")
    if lang == "es":
        if re.search(r"\b(hoy|heute|gemacht|hecho)\b", lowq):
            recent = entry.get("recent") or []
            if recent:
                return "Hoy ya he hecho: " + ", ".join(recent[:3]) + "."
        if re.search(r"\b(zeit|tiempo)\b", lowq):
            return f"Ahora estoy ocupado con {label}." if activity else "Ahora sí tengo tiempo."
        nxt = world.get("next") or {}
        if re.search(r"\b(abend|noche|plan|vor)\b", lowq) and nxt:
            return f"Para esta noche está previsto: {nxt.get('label') or nxt.get('phase')}."
        if room == "bathroom" and "dusch" in low:
            return "Ahora mismo estoy en la ducha." if is_self else f"{name} está ahora en la ducha."
        if room:
            return f"Estoy ahora en {room_name}." if is_self else f"{name} está ahora en {room_name}."
        return "Estoy aquí." if is_self else f"{name} está aquí."
    # What have I done today so far?
    if re.search(r"\b(was\s+hast\s+du\s+(?:heute|bisher|schon)|was\s+hast\s+du\s+gemacht)\b", lowq):
        recent = entry.get("recent") or []
        if recent:
            return "Heute habe ich unter anderem schon gemacht: " + ", ".join(recent[:4]) + "."
        return "Heute war ich noch nicht bei einer anderen Tätigkeit; gerade " + (f"bin ich mit {label} beschäftigt." if activity else f"bin ich im {room_name}.")
    # Do I have time right now?
    if re.search(r"\b(hast\s+du\s+(?:gerade\s+)?zeit|bist\s+du\s+frei)\b", lowq):
        if activity:
            return f"Ich bin gerade mitten in einer Tätigkeit ({label} im {room_name}), aber ich kann kurz für dich unterbrechen."
        return f"Ja, ich habe gerade Zeit – ich bin im {room_name}."
    # Plans for the evening / together?
    if re.search(r"\b(was\s+macht\s+ihr|was\s+habt\s+ihr\s+vor|was\s+plant\s+ihr|was\s+steht\s+(?:heute|jetzt)\s+an|heute\s+abend\s+vor)\b", lowq):
        nxt = world.get("next") or {}
        parts = []
        if nxt:
            parts.append(("Als Nächstes steht an: " + str(nxt.get("label") or nxt.get("phase") or "").strip() +
                          (f" (ab {nxt.get('start')} Uhr)" if nxt.get("start") else "") + "."))
        others = [a for a in actors if a is not own]
        if others:
            parts.append("Gerade sind " + ", ".join(f"{a.get('name')} im {a.get('room_name')} ({a.get('activity_name') or 'frei'})" for a in others[:5]) + ".")
        if activity:
            parts.append(f"Ich selbst bin im {room_name} mit {label} beschäftigt.")
        return " ".join(parts) or f"Wir sind gerade im {room_name}."
    # Why are you in this room?
    if re.search(r"\b(warum\s+bist\s+du|wieso\s+bist\s+du|warum\s+stehst\s+du)\b", lowq):
        if activity:
            return f"Ich bin im {room_name}, weil ich gerade {label} mache."
        return f"Ich bin im {room_name}, weil ich gerade hier bin."
    if room == "bathroom" and "dusch" in low:
        if is_self:
            ans = "Ich bin gerade unter der Dusche."
            nxt = world.get("next") or {}
            if any(k in _norm(nxt.get("label") or nxt.get("phase") or "") for k in ("hygiene", "pflege")):
                ans += " Danach ziehe ich mich an."
            return ans
        return f"{name} ist gerade unter der Dusche."
    if room == "study" or re.search(r"computer|laptop|schreibtisch|arbeit", low):
        return "Ich sitze gerade am Computer im Arbeitszimmer." if is_self else f"{name} arbeitet gerade am Computer im Arbeitszimmer."
    if room == "kitchen" and re.search(r"koch|herd|zubereit|essen|frühstück", low):
        return "Ich bin in der Küche und bereite gerade das Essen zu." if is_self else f"{name} ist in der Küche und bereitet Essen zu."
    if room == "fitness":
        return "Ich bin gerade im Fitnessbereich und trainiere." if is_self else f"{name} trainiert gerade im Fitnessbereich."
    if room == "sauna":
        return "Ich bin gerade in der Sauna." if is_self else f"{name} ist gerade in der Sauna."
    if is_self:
        if activity:
            return f"Ich bin gerade im {room_name} und beschäftigt mit: {label}."
        return f"Ich bin gerade im {room_name}."
    if activity:
        return f"{name} ist gerade im {room_name} und beschäftigt mit: {label}."
    return f"{name} ist gerade im {room_name}."

def prompt_block(world: dict) -> str:
    """Compact authoritative context block for the language model."""
    target = world.get("own") or world.get("target")
    rooms = ", ".join(r["name"] for r in world.get("rooms") or [])
    actors_txt = []
    for a in world.get("actors") or []:
        act = a.get("activity_name") or "keine Tätigkeit"
        actors_txt.append(f"{a.get('name')}: {a.get('room_name')} · {act}")
    if not actors_txt:
        actors_txt.append("keine aktiven Bewohner")
    own_txt = ""
    if target:
        own_txt = (f"Du bist {target.get('name')} · Raum: {target.get('room_name')} · "
                   f"Tätigkeit: {target.get('activity_name') or 'keine'}")
        recent = target.get("recent") or []
        if recent:
            own_txt += " · zuletzt: " + ", ".join(recent[:3])
    others = world.get("present_others") or []
    presence = "anwesend: " + (", ".join(others) if others else "niemand weiter")
    nxt = world.get("next") or {}
    nxt_txt = f" · als Nächstes geplant: {nxt.get('label') or nxt.get('phase')}" if nxt else ""
    recent_own = (target or {}).get("recent") or []
    recent_txt = f" · heute zuletzt: {', '.join(recent_own[:4])}" if recent_own else ""
    inactive = world.get("inactive") or []
    inactive_txt = ""
    if inactive:
        inactive_txt = " | Nicht in der Wohnung: " + ", ".join(str(e.get("name") or "") for e in inactive[:8])
    return (
        f"VERBINDLICHER WELTZUSTAND (nur diese Fakten verwenden, nichts erfinden): {world.get('time_label')} | "
        f"{own_txt}{recent_txt} | {presence}{nxt_txt} | "
        f"Bewohner: {'; '.join(actors_txt)} | "
        f"Vorhandene Räume: {rooms}; keine Balkone, Gärten, Terrassen, Keller oder sonstige nicht gelisteten Orte erfinden."
        f"{inactive_txt} "
        "Alle Antworten – auch spontane Bemerkungen – müssen zu diesem Zustand passen: keine nicht anwesenden Personen "
        "erfinden, keine früheren Tätigkeiten als aktuell ausgeben. "
        "Fragen nach aktueller Tätigkeit/Aufenthaltsort wahrheitsgemäß aus diesen Fakten beantworten; "
        "frühere, aktuelle und geplante Aktivitäten klar unterscheiden."
    )

"""Long-term memory extraction: reliable explicit rules plus optional local-LLM extraction."""
from __future__ import annotations

import json
import re

from . import config, db
from .llm import LLMError, llm_client


def _clean(s: str) -> str:
    s = re.sub(r"\s+", " ", s or "").strip(" .,!?;:\"'„“”")
    return s[:400]


def _cap(s: str) -> str:
    return s[:1].upper() + s[1:] if s else s


def _strip_trailing_clause(s: str) -> str:
    # Keep the whole explicit fact, only trim whitespace / punctuation.
    return _clean(s)


def extract_explicit_facts(text: str) -> list[dict]:
    """High-precision German/English rules for facts the user explicitly wants remembered."""
    t = re.sub(r"\s+", " ", (text or "").strip())
    facts: list[dict] = []
    low = t.lower()

    # 1) explicit "merke dir ..." / "vergiss nicht ..." / "remember ..."
    m = re.search(r"\b(?:merk(?:e)?\s+dir(?:\s+(?:bitte|mal))?|vergiss\s+(?:bitte\s+)?nicht|behalte\s+im\s+(?:kopf|gedächtnis)|remember(?:\s+that)?)\b[,:]?\s*(?:dass\s+)?(.+)", t, flags=re.I)
    if m:
        fact = _strip_trailing_clause(m.group(1))
        if len(fact) >= 3:
            facts.append({"content": "Gemerkte Info: " + _cap(fact), "category": "notiz", "importance": 5})

    # 2) name
    m = re.search(r"\b(?:mein\s+name\s+ist|ich\s+heiße|ich\s+heisse|nenn(?:e)?\s+mich|my\s+name\s+is|call\s+me)\s+([A-ZÄÖÜ][\wÄÖÜäöüß\-]+(?:\s+[A-ZÄÖÜ][\wÄÖÜäöüß\-]+)?)", t)
    if m:
        facts.append({"content": f"Der Nutzer heißt {_clean(m.group(1))}.", "category": "person", "importance": 5})

    # 3) age
    m = re.search(r"\bich\s+bin\s+(\d{1,3})\s+jahre\s+alt\b", low)
    if m:
        facts.append({"content": f"Der Nutzer ist {m.group(1)} Jahre alt.", "category": "person", "importance": 4})

    # 4) residence / origin
    m = re.search(r"\bich\s+(wohne|lebe)\s+(?:(?:jetzt|nun|zurzeit|momentan|gerade)\s+)?(?:in|bei|am)\s+([^.,!?;]+)", t, flags=re.I)
    if m:
        facts.append({"content": f"Der Nutzer wohnt in {_clean(m.group(2))}.", "category": "person", "importance": 4})
    m = re.search(r"\bich\s+komme\s+aus\s+([^.,!?;]+)", t, flags=re.I)
    if m:
        facts.append({"content": f"Der Nutzer kommt aus {_clean(m.group(1))}.", "category": "person", "importance": 3})

    # 5) job / employer
    m = re.search(r"\bich\s+arbeite\s+als\s+([^.,!?;]+)", t, flags=re.I)
    if m:
        facts.append({"content": f"Der Nutzer arbeitet als {_clean(m.group(1))}.", "category": "beruf", "importance": 4})
    m = re.search(r"\bich\s+arbeite\s+(?:bei|für)\s+([^.,!?;]+)", t, flags=re.I)
    if m:
        facts.append({"content": f"Der Nutzer arbeitet bei {_clean(m.group(1))}.", "category": "beruf", "importance": 3})

    # 6) preferences
    m = re.search(r"\bich\s+(mag|liebe|vergöttere)\s+([^.,!?;]+)", t, flags=re.I)
    if m and not re.search(r"\bnicht\b", m.group(0), flags=re.I):
        facts.append({"content": f"Der Nutzer mag {_clean(m.group(2))}.", "category": "vorliebe", "importance": 3})
    m = re.search(r"\bich\s+(?:mag|liebe)\s+([^.,!?;]+?)\s+nicht\b", t, flags=re.I)
    if m:
        facts.append({"content": f"Der Nutzer mag {_clean(m.group(1))} nicht.", "category": "vorliebe", "importance": 3})
    m = re.search(r"\bich\s+(?:hasse|verabscheue)\s+([^.,!?;]+)", t, flags=re.I)
    if m:
        facts.append({"content": f"Der Nutzer mag {_clean(m.group(1))} nicht.", "category": "vorliebe", "importance": 3})

    # 7) favourites
    m = re.search(r"\bmein(?:e)?\s+lieblings([a-zäöüß]+)\s+(?:ist|sind)\s+([^.,!?;]+)", t, flags=re.I)
    if m:
        facts.append({"content": f"Lieblings{m.group(1).lower()} des Nutzers: {_clean(m.group(2))}.", "category": "vorliebe", "importance": 3})

    # 8) pets / family / relationships
    m = re.search(r"\bich\s+habe\s+(einen|eine|ein)\s+(hund|katze|kater|kaninchen|vogel|pferd|fisch|bruder|schwester|sohn|tochter|partner|partnerin|freund|freundin|frau|mann|kind)\b([^.,!?;]*)", t, flags=re.I)
    if m:
        noun = m.group(2).lower()
        rest = _clean(m.group(3))
        noun_full = {"hund": "einen Hund", "katze": "eine Katze", "kater": "einen Kater", "kaninchen": "ein Kaninchen", "vogel": "einen Vogel", "pferd": "ein Pferd", "fisch": "einen Fisch"}.get(noun)
        if noun_full:
            facts.append({"content": f"Der Nutzer hat {noun_full}{(' ' + rest) if rest else ''}.", "category": "person", "importance": 3})
        else:
            facts.append({"content": f"Der Nutzer hat {m.group(1).lower()} {noun}{(' ' + rest) if rest else ''}.", "category": "person", "importance": 3})

    # 9) allergies / diet
    m = re.search(r"\bich\s+bin\s+allergisch\s+gegen\s+([^.,!?;]+)", t, flags=re.I)
    if m:
        facts.append({"content": f"Der Nutzer ist allergisch gegen {_clean(m.group(1))}.", "category": "gesundheit", "importance": 5})
    m = re.search(r"\bich\s+(esse|trinke)\s+(?:kein(?:e|en)?)\s+([^.,!?;]+)", t, flags=re.I)
    if m:
        facts.append({"content": f"Der Nutzer isst/trinkt kein {_clean(m.group(2))}.", "category": "vorliebe", "importance": 3})

    # 10) projects / work topics
    m = re.search(r"\b(?:mein\s+projekt|ich\s+arbeite\s+an|ich\s+baue|ich\s+entwickle)\s+([^.,!?;]+)", t, flags=re.I)
    if m:
        facts.append({"content": f"Der Nutzer arbeitet an: {_clean(m.group(1))}.", "category": "projekt", "importance": 3})

    # de-duplicate within this utterance
    seen, out = set(), []
    for f in facts:
        key = f["content"].lower()
        if key not in seen:
            seen.add(key); out.append(f)
    return out


_EXTRACT_SYSTEM = """Du extrahierst dauerhafte, persönliche Fakten über den Nutzer aus einem kurzen Gesprächsausschnitt.
Regeln:
- Nur Informationen, die auch in einem späteren Gespräch nützlich sind (Name, Wohnort, Beruf, Vorlieben, Abneigungen, Haustiere, Familie, Projekte, wichtige Termine, Gesundheitseinschränkungen, Wünsche an die Persönlichkeit des Assistenten).
- Keine Smalltalk-Floskeln, keine Stimmungen von jetzt, keine Fakten über den Assistenten, keine Vermutungen.
- Formuliere jeden Fakt in der dritten Person auf Deutsch als kurzen Satz ("Der Nutzer ...").
- Wenn nichts Neues oder Dauerhaftes genannt wurde, gib ein leeres Array zurück.
Antworte ausschließlich mit gültigem JSON in der Form:
[{"content":"...","category":"person|vorliebe|beruf|projekt|gesundheit|notiz","importance":1-5}]
"""


def _parse_json_array(text: str) -> list[dict]:
    text = (text or "").strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    m = re.search(r"\[[\s\S]*\]", text)
    if not m:
        return []
    try:
        arr = json.loads(m.group(0))
    except Exception:
        return []
    out = []
    for it in arr if isinstance(arr, list) else []:
        if isinstance(it, dict) and it.get("content") and len(str(it["content"])) > 4:
            out.append({
                "content": _clean(str(it["content"])),
                "category": str(it.get("category") or "fakt")[:30],
                "importance": max(1, min(5, int(it.get("importance", 3) or 3))),
                "memory_type": "preference" if str(it.get("category") or "") == "vorliebe" else "fact",
                "confidence": 0.8,
            })
        elif isinstance(it, str) and len(it) > 4:
            out.append({"content": _clean(it), "category": "fakt", "importance": 3})
    return out


_LLM_FACT_HINT = re.compile(
    r"\b(ich bin|ich hab|ich habe|ich wohne|ich lebe|ich komme|ich arbeite|ich studiere|ich hei(?:ß|ss)e|mein name|meine name|"
    r"mein |meine |meinen |meinem |meiner |mein\w* lieblings|lieblings|ich mag|ich liebe|ich hasse|ich möchte|ich moechte|ich will|"
    r"mir gefällt|mir gefaellt|allerg|haustier|hunde?|katze|freundin|freund|bruder|schwester|mutter|vater|familie|geburtstag|"
    r"beruf|hobby|hobbys|projekt|vorhab|erinner|merk dir|merke dir|ich trinke|ich esse|ich spiele|ich höre|ich hoere)\b",
    re.IGNORECASE,
)


def should_llm_extract(user_text: str) -> bool:
    """Cheap gate: only run the extra background LLM memory extraction when the user message could contain a personal fact.

    Casual smalltalk turns skip it completely – this avoids a second LLM call competing with the next spoken reply.
    """
    t = (user_text or "").strip()
    if len(t) < 8:
        return False
    return bool(_LLM_FACT_HINT.search(t))


async def extract_with_llm(user_text: str, assistant_text: str) -> list[dict]:
    full_cfg = config.load_config()
    cfg = full_cfg["memory"]
    if not (cfg.get("auto_extract") and cfg.get("llm_extract")):
        return []
    if not should_llm_extract(user_text):
        return []
    speaker = str(config.active_persona(full_cfg).get("name") or "Mateo")
    messages = [
        {"role": "system", "content": _EXTRACT_SYSTEM},
        {"role": "user", "content": f"Nutzer: {user_text[:1200]}\n{speaker}: {assistant_text[:1200]}\n\nExtrahiere neue dauerhafte Fakten als JSON-Array."},
    ]
    try:
        raw = await llm_client.complete_chat(messages, temperature=0.0, max_tokens=280, timeout=35)
        return _parse_json_array(raw)
    except (LLMError, Exception):
        return []


def _similar_exists(content: str, existing: list[dict]) -> bool:
    norm = re.sub(r"[^a-zäöüß0-9 ]", "", content.lower()).split()
    if not norm:
        return True
    key = set(norm)
    for m in existing:
        other = set(re.sub(r"[^a-zäöüß0-9 ]", "", m["content"].lower()).split())
        if not other:
            continue
        inter = len(key & other)
        if inter / max(1, len(key | other)) >= 0.72:
            return True
    return False


def store_new_facts(facts: list[dict], existing: list[dict] | None = None) -> list[dict]:
    stored = []
    existing = existing if existing is not None else db.list_memories(limit=100000)
    for f in facts:
        content = f.get("content", "").strip()
        if len(content) < 3:
            continue
        if existing and _similar_exists(content, existing):
            continue
        cat = f.get("category", "fakt")
        mtype = f.get("memory_type") or ("preference" if cat == "vorliebe" else "fact")
        m = db.add_memory(content, cat, int(f.get("importance", 3)), False, f.get("source", "dialog"),
                          memory_type=mtype,
                          confidence=float(f.get("confidence", 1.0) if f.get("confidence") is not None else 1.0),
                          source_ref=str(f.get("source_ref") or ""))
        if m:
            stored.append(m); existing.append(m)
    return stored


# ---------------------------------------------------------------------------
# v72: layered memory orchestration (short-term stays in conversations;
# long-term rows are retrieved selectively; personal/shared events are factual)
# ---------------------------------------------------------------------------
_VALID_TYPES = {"fact", "preference", "personal", "shared", "recurring", "habit", "episode", "notiz",
                "fakt", "person", "beruf", "projekt", "gesundheit", "vorliebe"}


def _persona_name(avatar: str) -> str:
    try:
        return str(config.persona_for(None, avatar).get("name") or avatar)
    except Exception:
        return avatar.replace("_", " ").title()


def _iso_now(now: float | None = None) -> str:
    from datetime import datetime
    import time as _time
    return datetime.fromtimestamp(float(now if now is not None else _time.time())).strftime("%Y-%m-%dT%H:%M:%S")


def record_personal_event(avatar: str, content: str, *, category: str = "erlebnis", memory_type: str = "personal",
                          confidence: float = 1.0, source_ref: str = "", event_at: str = "",
                          now: float | None = None) -> dict | None:
    """Store a factual personal memory for one avatar under the base user profile."""
    text = _clean(content)
    if len(text) < 4 or not avatar:
        return None
    try:
        return db.add_memory(text, category=category, importance=3, pinned=False, source="erlebnis",
                             memory_type=memory_type, actor=str(avatar), confidence=confidence,
                             source_ref=source_ref, event_at=event_at or _iso_now(now), profile=db.base_scope())
    except Exception:
        return None


def record_shared_event(actors: list[str] | tuple[str, ...], content: str, *, category: str = "gemeinsam",
                        source_ref: str = "", event_at: str = "", now: float | None = None) -> dict | None:
    """Store a factual shared experience for the given avatars (never generated from nothing)."""
    names = [str(a).strip() for a in actors if str(a).strip()]
    if len(set(names)) < 2:
        return None
    text = _clean(content)
    if len(text) < 6:
        return None
    try:
        return db.add_memory(text, category=category, importance=4, pinned=False, source="erlebnis",
                             memory_type="shared", actor=",".join(dict.fromkeys(names)), confidence=1.0,
                             source_ref=source_ref, event_at=event_at or _iso_now(now), profile=db.base_scope())
    except Exception:
        return None


def _activity_text(action: dict) -> tuple[str, str, str]:
    aid = str(action.get("id") or action.get("activity") or "").strip()
    name = str(action.get("name") or action.get("activity_name") or aid or "einer Aktivität").strip()
    scene = str(action.get("scene") or "").strip()
    room = {"living": "Wohnzimmer", "sofa": "Wohnzimmer", "studio": "Studio", "bedroom": "Schlafzimmer",
            "kitchen": "Küche", "study": "Arbeitszimmer", "sauna": "Sauna", "fitness": "Fitnessbereich",
            "bathroom": "Badezimmer"}.get(scene, scene or "der Wohnung")
    return aid, name, room


def note_living_action(action: dict | None, primary: str, companion: str = "", *, now: float | None = None,
                       persist: bool = True) -> dict:
    """Record factual long-term memories for a Living action and update recurring habit counts.

    Runs locally without LLM calls. Personal rows are only written for actually started actions;
    shared rows only when the action really is a shared pair with a companion.
    """
    out: dict = {"personal": [], "shared": [], "recurring": []}
    if not persist or not isinstance(action, dict) or not action.get("id"):
        return out
    import time as _time
    now = float(now if now is not None else _time.time())
    try:
        aid, name, room = _activity_text(action)
        if not aid:
            return out
        day = _iso_now(now)[:10]
        comp_meta = action.get("companion") if isinstance(action.get("companion"), dict) else {}
        comp_name = str(comp_meta.get("name") or comp_meta.get("activity_name") or name or aid).strip()
        for av in [a for a in (primary, companion) if a]:
            aname = comp_name if (companion and av == companion and comp_meta.get("id")) else name
            c = f"Ich habe am {day} im {room} {aname} gemacht."
            m = record_personal_event(av, c, category="erlebnis", memory_type="personal",
                                      source_ref=f"{aid}@{room}@{day}", now=now)
            if m:
                out["personal"].append(m)
            key = f"memory_habit_{av}"
            try:
                data = db.get_profile_data(key, {}) or {}
                if not isinstance(data, dict):
                    data = {}
            except Exception:
                data = {}
            k = f"{aid}@{room}"
            rec = data.get(k) if isinstance(data.get(k), dict) else {"count": 0, "last": 0.0}
            rec["count"] = int(rec.get("count") or 0) + 1
            rec["last"] = now
            data[k] = rec
            if len(data) > 60:
                for old in sorted(data, key=lambda x: float((data[x] or {}).get("last") or 0))[:-50]:
                    data.pop(old, None)
            try:
                db.set_profile_data(key, data)
            except Exception:
                pass
            threshold = int((config.load_config().get("memory") or {}).get("recurring_threshold", 3) or 3)
            if rec["count"] >= max(2, threshold) and (rec["count"] == max(2, threshold) or rec["count"] % (max(2, threshold) * 3) == 0):
                c2 = f"Wiederkehrend: {_persona_name(av)} verbringt regelmäßig Zeit mit {name} im {room}."
                m2 = record_personal_event(av, c2, category="gewohnheit", memory_type="recurring",
                                           source_ref=k, now=now)
                if m2:
                    out["recurring"].append(m2)
        if companion and companion != primary and (action.get("shared") or action.get("pair_id") or (action.get("companion") or {}).get("shared")):
            pair_id = str(action.get("pair_id") or (action.get("companion") or {}).get("pair_id") or "")
            c3 = f"Gemeinsam mit {_persona_name(companion)} im {room}: {name}."
            m3 = record_shared_event([primary, companion], c3, source_ref=pair_id or aid, now=now)
            if m3:
                out["shared"].append(m3)
    except Exception:
        pass
    return out


def context_for_turn(query: str, cfg: dict | None = None, avatar: str | None = None, companion: str = "",
                     scene: str = "", activity: str = "", max_chars: int = 430) -> str:
    """Selective situational recall block (small, bounded, only real stored rows)."""
    cfg = cfg or config.load_config()
    mcfg = cfg.get("memory") or {}
    if not bool(mcfg.get("selective_recall", True)):
        return ""
    q = " ".join(str(x or "") for x in (query, scene, activity)).strip()
    if not q:
        return ""
    try:
        limit = max(1, min(4, int(mcfg.get("max_injected", 6) or 6) // 2))
        budget = max(180, min(600, int(max_chars)))
        rows = db.relevant_memories(q, limit=limit, max_chars=budget,
                                    memory_types=["preference", "shared", "personal", "recurring", "episode"],
                                    actor=str(avatar or ""))
        facts = db.relevant_memories(query, limit=2, max_chars=max(160, budget // 2),
                                     memory_types=["fact", "preference", "notiz", "fakt", "person",
                                                   "beruf", "projekt", "gesundheit", "vorliebe"])
        lines, seen, used = [], set(), 0
        for m in facts + rows:
            c = str(m.get("content") or "").strip()
            if not c or c.lower() in seen:
                continue
            seen.add(c.lower())
            tag = {"shared": "gemeinsam", "personal": "persönlich", "recurring": "Gewohnheit",
                   "preference": "Vorliebe"}.get(str(m.get("memory_type") or ""), "Fakt")
            line = f"- [{tag}] {c}"
            if used + len(line) > budget and lines:
                break
            lines.append(line); used += len(line)
        if not lines:
            return ""
        return "Relevante gespeicherte Erinnerungen (nur wenn passend nutzen; nichts hinzuerfinden):\n" + "\n".join(lines)
    except Exception:
        return ""


def memory_overview(cfg: dict | None = None, profile: str | None = None, avatar: str | None = None) -> dict:
    """Read-only layer overview for UI/API/tests (counts only, no hidden data)."""
    cfg = cfg or config.load_config()
    try:
        rows = db.list_memories(limit=1000, profile=profile)
    except Exception:
        rows = []
    by_type: dict[str, int] = {}
    for m in rows:
        t = str(m.get("memory_type") or "fact")
        by_type[t] = by_type.get(t, 0) + 1
    try:
        _, msgs = db.context_messages(limit=int((cfg.get("memory") or {}).get("context_messages", 4) or 4))
    except Exception:
        msgs = []
    return {"layers": {"short_term_messages": len(msgs), "long_term": len(rows), "by_type": by_type},
            "total": len(rows), "types": sorted(by_type),
            "selective_recall": bool((cfg.get("memory") or {}).get("selective_recall", True))}


def list_editable(profile: str | None = None, query: str = "", limit: int = 300) -> list[dict]:
    return db.list_memories(query=query, limit=limit, profile=profile, include_superseded=False)


def edit_memory(mid: int, fields: dict) -> dict | None:
    return db.update_memory(mid, fields or {})


def delete_memory(mid: int) -> bool:
    return db.delete_memory(mid)

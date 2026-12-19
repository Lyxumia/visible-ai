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
        m = db.add_memory(content, f.get("category", "fakt"), int(f.get("importance", 3)), False, f.get("source", "dialog"))
        if m:
            stored.append(m); existing.append(m)
    return stored

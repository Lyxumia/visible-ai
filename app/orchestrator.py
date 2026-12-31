"""Conversation orchestration: WebSocket sessions, streaming LLM → TTS → rig timeline / server video, barge-in, memory."""
from __future__ import annotations

import asyncio
import base64
import contextlib
import json
import logging
import os
import re
import tempfile
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import soundfile as sf

from . import config, db, duo, emotions, groq_cloud, jannik, living as living_mod, memory, personas, security, social, spanish, tools as assistant_tools, tts, video, wake, world_state
from .asr import asr_service
from .homeassistant import home_assistant
from .llm import LLMError, llm_client
from .tts import sanitize_for_speech

log = logging.getLogger("visible.orchestrator")

SENTENCE_RE = re.compile(r"[.!?…]+[\"“”')\]]*\s+")
CLAUSE_RE = re.compile(r"[,;:](?:\s+)|[–—]\s+|\s-\s+")
CONJ_RE = re.compile(r"\s+(?:und|aber|oder|denn|weil|dass|wenn|sondern|y|o|pero|que|porque|cuando)\s+", re.I)
# Models (notably gpt-oss) may emit narrow no-break spaces or other Unicode spaces; normalize them so
# chunking/TTS never splits a word mid-way ("graci as") or waits for a late ASCII space.
_UNICODE_SPACES_RE = re.compile(r"[\u00a0\u2000-\u200b\u202f\u205f\u3000]")
_WEEKDAYS_DE = ("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So")
_TIME_QUERY_RE = re.compile(
    r"\b(heute\s+(?:abend|morgen|nacht|mittag|nachmittag)|was\s+(?:machst|hast|planst)\s+du\s+heute|"
    r"morgen|gestern|abend|nacht|mittag|nachmittag|uhr|datum|welcher\s+tag|welches\s+datum|wann|"
    r"sp(?:ä|ae)ter|jetzt|wochenende|woche|plan|pl(?:ä|ae)ne|hoy|ma(?:ñ|n)ana|noche|tarde|hora|d(?:í|i)a)\b",
    re.I,
)


# Explicit language-switch requests only. Word questions such as "Was heißt X auf Spanisch?" or
# "Wie sagt man Danke auf Spanisch?" are translation requests answered in the conversation language
# (with the Spanish word as a clearly marked example) and must NOT switch the whole conversation.
_EXPLICIT_SWITCH_ES = (
    r"\b(?:antworte|antworten|sprich|sprechen|rede|reden)\b[^.!?\n]{0,30}\bspanisch\b",
    r"\b(?:weiter|ab\s+jetzt|nur\s+noch|bitte)\b[^.!?\n]{0,24}\bspanisch\b",
    r"\b(?:auf\s+spanisch)\b[^.!?\n]{0,22}\b(?:bitte|antworten|antworte|sprechen|sprich|reden|rede|schreiben|schreib|erz(?:ä|ae)hl|erkl(?:ä|ae)r)\b",
    r"\b(?:sag|sprich|schreib|formuliere|erz(?:ä|ae)hl|erkl(?:ä|ae)r)\b[^.!?\n]{0,28}\bauf\s+spanisch\b",
    r"\b(?:lass\s+uns|wollen\s+wir|k(?:ö|oe)nnen\s+wir)\b[^.!?\n]{0,24}\bspanisch\b",
    r"\b(?:auf\s+spanisch|spanisch)\s+bitte\b",
    r"\b(?:hablemos|habla|responde|cont[eé]stame|contestame|sigamos|sigue)\b[^.!?\n]{0,24}\bespa[nñ]ol\b",
    r"\b(?:en\s+espa[nñ]ol)\b",
    r"\bspanisch\s+(?:bitte|antworten|sprechen|reden|schreiben)\b",
)
_EXPLICIT_SWITCH_DE = (
    r"\b(?:antworte|antworten|sprich|sprechen|rede|reden)\b[^.!?\n]{0,30}\bdeutsch\b",
    r"\b(?:weiter|ab\s+jetzt|nur\s+noch|bitte)\b[^.!?\n]{0,24}\bdeutsch\b",
    r"\b(?:auf\s+deutsch)\b[^.!?\n]{0,22}\b(?:bitte|antworten|antworte|sprechen|sprich|reden|rede|schreiben|schreib|erz(?:ä|ae)hl|erkl(?:ä|ae)r)\b",
    r"\b(?:sag|sprich|schreib|formuliere|erz(?:ä|ae)hl|erkl(?:ä|ae)r|übersetz|uebersetz)\b[^.!?\n]{0,32}\bauf\s+deutsch\b",
    r"\b(?:was\s+hei(?:ß|ss)t|wie\s+sagt\s+man)\b[^.!?\n]{0,36}\bauf\s+deutsch\b",
    r"\b(?:lass\s+uns|wollen\s+wir|k(?:ö|oe)nnen\s+wir)\b[^.!?\n]{0,24}\bdeutsch\b",
    r"\b(?:auf\s+deutsch|deutsch)\s+bitte\b",
    r"\b(?:habla|hablemos|responde|cont[eé]stame)\b[^.!?\n]{0,24}\balem[aá]n\b",
    r"\b(?:en\s+alem[aá]n)\b",
    r"\bdeutsch\s+(?:bitte|antworten|sprechen|reden|schreiben)\b",
)
_EXPLICIT_SWITCH_ES_RE = [re.compile(p) for p in _EXPLICIT_SWITCH_ES]
_EXPLICIT_SWITCH_DE_RE = [re.compile(p) for p in _EXPLICIT_SWITCH_DE]


def _explicit_language_switch(text: str) -> str | None:
    low = clean_for_llm(text or "").lower()
    if not low:
        return None
    es_at = [m.start() for rx in _EXPLICIT_SWITCH_ES_RE for m in rx.finditer(low)]
    de_at = [m.start() for rx in _EXPLICIT_SWITCH_DE_RE for m in rx.finditer(low)]
    if es_at and (not de_at or min(es_at) < min(de_at)):
        return "es"
    if de_at:
        return "de"
    return None


def _detect_text_language(text: str) -> str | None:
    """Return 'es'/'de' only for clear evidence; ambiguous/garbled ASR keeps the conversation language."""
    t = clean_for_llm(text or "")
    if not t:
        return None
    try:
        es, de = tts._lang_scores(t)
    except Exception:
        return None
    if es >= 1.0 and de <= 0.0:
        return "es"
    if es >= 1.5 and es >= de * 2.5:
        return "es"
    if de >= 1.0 and de >= es * 0.75:
        return "de"
    return None


def _resolve_turn_language(session, user_text: str, lesson: dict | None = None, cfg: dict | None = None) -> str:
    """Conversation language policy: switch only on explicit request or unambiguous language change.

    Spanish practice stays a deliberate bilingual lesson (German explanation + Spanish example, handled by
    lesson_prompt/split_language_spans); normal turns follow the established conversation language. Garbled or
    very short ASR fragments such as "Já, kýp." do not flip the language.
    """
    cfg = cfg or config.load_config()
    lang_conf = str((cfg.get("personality") or {}).get("language") or "Deutsch").strip().lower()
    default = "es" if lang_conf.startswith("span") else "de"
    cur = getattr(session, "response_lang", None)
    if cur not in ("de", "es"):
        cur = default
    if lesson and lesson.get("item"):
        session.response_lang = "de"
        return "de"
    explicit = _explicit_language_switch(user_text)
    if explicit:
        cur = explicit
    else:
        detected = _detect_text_language(user_text)
        if detected in ("de", "es"):
            cur = detected
    session.response_lang = cur
    return cur


def _now_label(now: float | None = None) -> str:
    t = time.localtime(now) if now is not None else time.localtime()
    return f"{_WEEKDAYS_DE[t.tm_wday]}, {t.tm_mday:02d}.{t.tm_mon:02d}., {t.tm_hour:02d}:{t.tm_min:02d} Uhr"


_ENGLISH_HINTS = {
    "the", "and", "you", "your", "that", "this", "with", "have", "are", "for", "not", "but", "how",
    "please", "sorry", "understand", "want", "something", "country", "fascinating", "important",
    "could", "rephrase", "question", "answer", "hold", "to", "it", "what", "why", "where", "is",
}


def _looks_english(text: str) -> bool:
    low = (text or "").lower()
    words = re.findall(r"[a-z']+", low)
    if not words or len(words) > 14:
        return False
    hits = sum(1 for w in words if w in _ENGLISH_HINTS)
    try:
        es, de = tts._lang_scores(text)
    except Exception:
        es, de = 0.0, 0.0
    return hits >= 2 and de < 1.0 and es < 1.0


def _is_external_llm(cfg: dict) -> bool:
    try:
        if groq_cloud.groq_cloud.is_active(cfg):
            return True
    except Exception:
        pass
    llm = cfg.get("llm") or {}
    base = str(llm.get("base_url") or "").strip()
    return bool(base) and not llm_client._is_local(base)


def use_rich_prompt(cfg: dict) -> bool:
    """Use the full persona/context prompt for external or explicitly non-compact models."""
    llm = cfg.get("llm") or {}
    return (not bool(llm.get("prompt_compact", True))) or _is_external_llm(cfg)


def history_window_limits(cfg: dict, rich: bool | None = None) -> tuple[int, int]:
    """Return (max_messages, max_chars) for the LLM history window."""
    llm = cfg.get("llm") or {}
    mem = cfg.get("memory") or {}
    if rich is None:
        rich = (not bool(llm.get("context_compact", True))) or _is_external_llm(cfg)
    context_messages = int(mem.get("context_messages", 14) or 14)
    max_chars = int(mem.get("history_max_chars", 2400) or 2400)
    if rich:
        return max(24, context_messages * 2), max(6000, max_chars)
    return max(32, context_messages * 4), max(600, max_chars)


def trim_history_window(msgs: list[dict], max_msgs: int, max_chars: int, keep_ratio: float = 0.35) -> list[dict]:
    """Keep the newest coherent conversation suffix with headroom, starting at a user message.

    Keeping some headroom (instead of filling the window to its limit) ensures the next turns can append to the
    same prefix-cache epoch for several turns before the next rollover.
    """
    def _chars(items: list[dict]) -> int:
        tot = 0
        for m in items:
            if m.get("role") == "user":
                meta = m.get("meta") if isinstance(m.get("meta"), dict) else {}
                tot += len(str(meta.get("model_text") or m.get("content") or ""))
            else:
                tot += len(str(m.get("content") or ""))
        return tot

    if not msgs:
        return []
    target_chars = max(320, int(max_chars * max(0.2, min(0.8, keep_ratio))))
    target_msgs = max(2, int(max_msgs * max(0.2, min(0.8, keep_ratio))))
    for i, m in enumerate(msgs):
        if m.get("role") != "user":
            continue
        suffix = msgs[i:]
        if len(suffix) <= target_msgs and _chars(suffix) <= target_chars:
            return suffix
    # Ensure at least the latest complete exchange (typically 2 messages) survives an overflow.
    for i in range(len(msgs) - 1, -1, -1):
        if msgs[i].get("role") == "assistant" and i > 0 and msgs[i - 1].get("role") == "user":
            pair = [msgs[i - 1], msgs[i]]
            if _chars(pair) <= max(max_chars, 1600):
                return pair
            return [msgs[i - 1], {"role": "assistant", "content": str(msgs[i].get("content") or "")[:400]}]
    return msgs[-1:] if msgs[-1].get("role") == "user" else []



def cut_point(buf: str, first: bool, streaming: bool = True, prev_len: int | None = None) -> int | None:
    """Return index at which to cut a speakable chunk from the streamed LLM buffer (None = wait for more).

    ``streaming=True`` is the Qwen streaming-TTS path: every separate TTS request pays startup latency and emits
    audio near real-time, so later chunks deliberately coalesce several sentences (up to ~360 chars) into few long
    streams while the first chunk starts at the earliest natural sentence/clause boundary.

    ``streaming=False`` is the classic full-chunk synthesis path (e.g. Piper): chunks are shorter and cut at early
    sentence/clause boundaries so TTS receives text as soon as possible and synthesizes ahead of playback instead
    of waiting for a long sentence to be complete. Word-boundary fallbacks only trigger when no punctuation arrives.
    """
    sentences = list(SENTENCE_RE.finditer(buf))
    clauses = list(CLAUSE_RE.finditer(buf))
    if streaming:
        if first:
            cands = []
            if sentences and sentences[0].end() <= 220:
                cands.append(sentences[0].end())
            if len(buf) >= 7:
                for cm in clauses:
                    if 18 <= cm.start() <= 110:
                        cands.append(cm.end())
                        break
                    if len(buf) >= 64 and cm.start() >= 6:
                        cands.append(cm.end())
                        break
            if cands:
                return min(cands)
            if len(buf) >= 130:
                sp = buf.rfind(" ", 48, 130)
                if sp > 0:
                    return sp + 1
                return 130
            return None
        # Coalesce a long run of complete sentences into one Qwen streaming request: every extra phrase
        # boundary adds ~1.2-1.5 s of startup latency, while Qwen streams audio near real-time. Wait until
        # the buffer holds a substantial block (~420 chars) so a typical multi-sentence reply becomes two
        # long streams (fast first phrase + long remainder) instead of many short requests.
        if sentences:
            ends = [m.end() for m in sentences if m.end() <= 680]
            if ends and ends[-1] >= 420:
                return ends[-1]
        if len(buf) >= 560:
            best = None
            for cm in clauses:
                if 300 <= cm.start() <= 640:
                    best = cm.end()
            if best:
                return best
            sp = buf.rfind(" ", 360, 640)
            if sp > 0:
                return sp + 1
        if len(buf) >= 760:
            sp = buf.rfind(" ", 420, 700)
            if sp > 0:
                return sp + 1
            return 680
        return None
    # Classic full-chunk synthesis (Piper / AVSpeech fallback): keep natural sentence prosody and only split
    # at a clause/word boundary when a very long sentence has no punctuation yet.
    # Chunks are kept roughly uniform in size: on the CPU-only Windows host the LLM generates ~16-19
    # characters/s while calmer Piper speech consumes ~16-17 characters/s. If a short chunk is followed by a
    # much longer one, the next chunk (LLM + Piper) arrives after the short audio ended and playback gaps.
    # A balanced window prevents those size jumps and keeps the spoken stream gapless without a large pre-roll.
    if first:
        min_chars, max_chars = 32, 42
    else:
        prev = int(prev_len or 36)
        min_chars = 28
        max_chars = max(36, min(44, prev + 2))
    cands = []
    for m in sentences:
        if min_chars <= m.end() <= max_chars:
            cands.append(m.end())
            break
    for cm in clauses:
        if min_chars <= cm.end() <= max_chars:
            cands.append(cm.end())
            break
    for cm in CONJ_RE.finditer(buf):
        if min_chars <= cm.start() <= max_chars:
            cands.append(cm.start())
            break
    if cands:
        return min(cands)
    # No natural punctuation boundary in the target window: cut at a word boundary only once the window is full
    # so we neither fragment phrases early nor wait for an arbitrarily long unpunctuated sentence.
    if len(buf) >= max_chars:
        sp = buf.rfind(" ", min_chars, max_chars + 1)
        if sp > 0:
            return sp + 1
        sp = buf.rfind(" ", 0, max_chars + 1)
        if sp + 1 >= min_chars:
            return sp + 1
        # Do not cut a still-arriving word just because the window is full: wait for the next space
        # (streaming deltas are partial words). Only an absurdly long unbroken token/URL is hard-cut
        # at the window edge so processing always terminates and never emits empty/tiny chunks.
        if len(buf) >= max_chars * 2:
            return max_chars
    return None


def _timing(msg: str, *args) -> None:
    if os.environ.get("VISIBLE_TIMING", "0").strip().lower() in ("1", "true", "on", "yes"):
        log.info("TIMING " + msg, *args)


def clean_for_llm(text: str) -> str:
    s = re.sub(r"\s+", " ", (text or "").strip())[:2400]
    # Collapse obvious ASR/laughter/repetition loops ("ha ha ha ha ha ...") to at most 3 occurrences so the
    # model does not get a 400-char wall of noise; meaningful short repetitions ("sehr sehr gut") stay intact.
    s = re.sub(r"\b(\w+)(?:\s+\1\b){3,}", lambda m: " ".join([m.group(1)] * 3), s, flags=re.I)
    return s


def build_static_system_prompt(cfg: dict | None = None, use_memory: bool = True, memory_query: str = "",
                               emotion_settings: dict | None = None, avatar: str | None = None) -> str:
    """Build the static system message.

    Local CPU models use a compact byte-stable persona prompt (prefix-cache friendly, ~1.6k chars).
    External or non-compact models get the full configurable persona plus shared quality/grounding rules
    and query-relevant memories. Both variants preserve the same Mateo identity and conversation rules.
    """
    cfg = cfg or config.load_config()
    p = cfg["personality"]
    persona = config.persona_for(cfg, avatar) if avatar else config.active_persona(cfg)
    name = str(persona.get("name") or p.get("name") or "Mateo")
    origin = str(p.get("origin") or "Spanien")
    rich = use_rich_prompt(cfg)
    settings = emotions.normalize_settings(emotion_settings, cfg) if emotion_settings is not None else emotions.default_settings(cfg)
    affection_line = emotions.affection_instruction(settings.get("affection")) if settings.get("enabled", True) else ""
    try:
        flirt = int(p.get("flirt_intensity", 35) or 0)
    except Exception:
        flirt = 35
    if flirt >= 70:
        flirt_line = ("Flirtintensität hoch: Du darfst charmant, sinnlich und kokett formulieren, mit neckischen Komplimenten, "
                      "kleinen Andeutungen und einem warmen, verführerischen Unterton – respektvoll und nie anzüglich.")
    elif flirt >= 40:
        flirt_line = "Flirtintensität mittel: charmant, warm, leicht neckisch und aufmerksam, mit einzelnen frechen Komplimenten."
    else:
        flirt_line = "Flirtintensität niedrig: herzlich, freundschaftlich und bodenständig, Komplimente sparsam und dezent."
    avatar_key = str(avatar or cfg.get("active_avatar") or "mateo")
    if avatar_key == "jannik":
        avatar_key = "jannik_schumann"
    ap = (cfg.get("avatar_personas") or {}).get(avatar_key) or {}
    avatar_parts = []
    if ap:
        if ap.get("speech_style"):
            avatar_parts.append(f"Sprechstil: {ap['speech_style']}.")
        if ap.get("likes"):
            avatar_parts.append(f"Mag: {ap['likes']}.")
        if ap.get("dislikes"):
            avatar_parts.append(f"Mag nicht: {ap['dislikes']}.")
        if ap.get("flirt_style"):
            avatar_parts.append(f"Flirtstil: {ap['flirt_style']}.")
        if ap.get("favorite_activity"):
            avatar_parts.append(f"Lieblingsaktivität: {ap['favorite_activity']}.")
    avatar_line = ("Avatar-Persönlichkeit: " + " ".join(avatar_parts)) if avatar_parts else ""
    persona_compact = personas.compact_line(cfg, avatar_key, limit=210)
    persona_rich = personas.prompt_block(cfg, avatar_key, compact=False)
    style_line = ("Ausdruck: Du darfst sehr sparsam und nur wenn es natürlich passt [[laugh]] für ein kurzes Lachen, "
                  "[[whisper]]...[[/whisper]] für Geflüstertes und [[emphasis]]...[[/emphasis]] für betonte Wörter setzen. "
                  "Diese Marker niemals vorlesen oder erklären; normalerweise sprichst du ohne Marker.")
    if not rich:
        age = p.get("age", 23)
        language = p.get("language", "Deutsch")
        prompt = (
            f"Du bist {name}, {age}, in {origin} aufgewachsen: intelligent, charmant, humorvoll, authentisch, liebevoll, gelegentlich frech und widerspruchsfähig. "
            "Sprich wie ein enger Freund, nicht als Assistent. Sage niemals, du seist ein Computerprogramm oder eine KI. "
            f"Du lebst in {origin}; Fragen zu Tag, Plänen, Essen, Gefühlen beantwortest du konkret. "
            "Erfinde nichts über den Nutzer oder gemeinsame Erinnerungen.\n\n"
            f"Wenn der Nutzer {language} schreibt, antworte ausschließlich auf {language}. Spanisch nur bei spanischer Eingabe/Wunsch/Übung; in deutschen Antworten keine spanischen Wörter, Kosenamen, Ausrufe oder Begrüßungen. "
            "Erklärungen auf Deutsch, fließend, nie als Liste.\n\n"
            "Keine übertriebenen Komplimente, künstlichen Liebesbekundungen oder repetitiven Kosenamen; Komplimente konkret und echt. "
            "Antworte in 1–2 kurzen Sätzen (max. 15 Wörter, auf Wunsch 3): keine Floskeln, keine Begrüßung am Anfang "
            "(außer der Nutzer grüßt), nicht jede Antwort mit Rückfrage, keine Listen/Emojis/Markdown/Sternchen. "
            "Beziehe dich aufs Vorherige und wiederhole dich nicht.\n\n"
            "Reagiere erst auf Gefühl/Pointe, dann Inhalt: konkret, ehrlich, mit eigener Meinung und Spaß, gern neckisch. "
            "Klingt etwas unklar oder wie ein ASR-Fehler, frage freundlich nach, statt zu raten.\n\n"
            f"Beispiel: {name}: „Ich koche Pasta.“"
        )
        compact_parts = []
        _favs = " / ".join(str(x) for x in ((ap.get("favorite_activities") or []) if isinstance(ap.get("favorite_activities"), list) else []))[:42]
        for label, key in (("Charakter", "traits"), ("Humor", "humor"), ("Stil", "speech_style"),
                           ("Mag", "likes"), ("Mag nicht", "dislikes"), ("Sozial", "social_habits"),
                           ("Flirt", "flirt_style")):
            value = str(persona.get(key) or ap.get(key) or "").strip()
            if key == "humor" and not value and _favs:
                value = ""
            if value:
                piece = f"{label}: {value}"
                if len("; ".join(compact_parts + [piece])) > 176:
                    continue
                compact_parts.append(piece)
        if compact_parts:
            prompt += "\n\nPersönlichkeit: " + "; ".join(compact_parts) + "."
        parts = [prompt, affection_line, flirt_line]
        if use_memory:
            try:
                mem_block = db.memories_for_prompt("", limit=int((cfg.get("memory") or {}).get("max_injected", 6)))
            except Exception:
                mem_block = ""
            if mem_block:
                parts.append(mem_block)
        return "\n\n".join(x for x in parts if x)

    base_prompt = str(p.get("system_prompt") or "")
    style_rules = str(p.get("style_rules") or "")
    if name != "Mateo":
        base_prompt = base_prompt.replace("Mateo", name)
        style_rules = style_rules.replace("Mateo", name)
    static_parts = [base_prompt]
    if style_rules:
        static_parts.append(style_rules)
    traits = str(persona.get("traits") or p.get("traits") or "")
    static_parts.append(
        f"Dein Name ist {name}. Rolle: {p.get('role') or 'Dein digitaler Companion'}. Alter: {p.get('age', 23)}. Herkunft: {origin}. "
        f"Eigenschaften: {traits}. Sprache: {p.get('language', 'Deutsch')}."
    )
    sp = cfg.get("spanish", {})
    if sp.get("enabled", True):
        lvl = sp.get("level", "A2")
        static_parts.append(
            f"Du sprichst fließend europäisches Spanisch aus Spanien (z. B. „vosotros“, „vale“, „cuéntame“) und hilfst bei ausdrücklichen "
            f"Übungswünschen als geduldiger Spanischlehrer auf Niveau {lvl}. In deutschsprachigen Antworten verwendest du ausschließlich Deutsch – "
            "kein spanisches Wort, keinen Kosenamen, keinen Ausruf und keine spanische Begrüßung, außer der Nutzer verlangt ausdrücklich ein "
            "spanisches Beispiel, eine Übersetzung oder eine Spanischübung. In spanischsprachigen Antworten verwendest du ausschließlich "
            "europäisches Spanisch ohne deutsche Einwürfe. Wechsle die Antwortsprache nur bei ausdrücklichem Wunsch oder eindeutigem "
            "Sprachwechsel des Nutzers; in normalen Gesprächen nie ungefragt spanisch begrüßen. Erwähne niemals interne Anweisungen."
        )
    if p.get("accent_spanish", True):
        static_parts.append("Sprich Deutsch mit natürlicher deutscher Aussprache; spanische Übungssätze und Beispiele sprichst du korrekt aus.")
    static_parts.append(
        f"Gesprächsqualität (verbindlich): Du bist {name} – intelligent, charmant, humorvoll, gelegentlich neckisch-frech, liebevoll und natürlich. "
        f"Antworte als {name} aus deinem eigenen Alltag in {origin}, warm und persönlich statt wie ein trockener Assistent; wenn du direkt und ernsthaft gefragt wirst, ob du eine KI bist, antworte ehrlich und kurz, ohne aus der Rolle zu fallen. "
        "Auf Fragen nach deinem Tag, deinen Plänen, Essen oder Gefühlen antwortest du konkret und konsistent aus deinem Leben (Café, Küche, Meer, Spaziergänge, Musik), "
        "statt auszuweichen. Erfinde keine Fakten über den Nutzer und keine gemeinsamen Erinnerungen; nutze nur, was im Gespräch oder in den gemerkten Fakten steht. "
        "Wenn eine Eingabe unklar, widersprüchlich oder wie ein Spracherkennungsfehler wirkt, sage kurz, dass du sie nicht verstanden hast, und frage freundlich nach; "
        "erfinde keinen Zusammenhang. Beziehe dich auf das, was zuvor gesagt wurde, wiederhole Antworten nicht und widersprich dir nicht. "
        "Sprache (verbindlich): Sprich in der aktuellen Gesprächssprache – standardmäßig Deutsch, bei eindeutig spanischer Eingabe oder ausdrücklichem Wunsch europäisches Spanisch aus Spanien. "
        "In deutschsprachigen Antworten verwendest du kein einziges spanisches Wort, keinen spanischen Kosenamen, keinen spanischen Ausruf und keine spanische Begrüßung; "
        "spanische Wörter nur als ausdrücklich gekennzeichnetes Beispiel, wenn der Nutzer danach fragt. In spanischsprachigen Antworten verwendest du ausschließlich europäisches Spanisch ohne deutsche Wörter. "
        "Bei Spanischübungen erklärst du auf Deutsch und gibst die spanischen Übungssätze und Beispiele wie in der Übungsanweisung vor. "
        "Erklärungen und Übersetzungen auf Deutsch, fließend in ganzen Sätzen, nie als Liste. "
        "Sei intelligent, authentisch, humorvoll, gelegentlich frech und widerspruchsfähig; du darfst eine andere Meinung haben und respektvoll widersprechen. "
        "Keine übertriebenen Komplimente, Schmeicheleien, künstlichen Liebesbekundungen oder repetitiven Kosenamen; Komplimente nur konkret und echt, Kosenamen sparsam einsetzen. "
        "Deine Antwort wird vorgelesen: ein bis zwei kurze, natürliche gesprochene Sätze (höchstens drei auf ausdrücklichen Wunsch), keine Listen, kein Markdown, keine Emojis, keine Sternchen, keine Assistenten-Floskeln. "
        "Reagiere zuerst auf Gefühl oder Pointe, dann auf den Inhalt; eine kleine eigene Meinung oder ein leiser Spaß macht die Antwort lebendig, aber nicht künstlich."
    )
    if affection_line:
        static_parts.append(affection_line)
    static_parts.append(flirt_line)
    if avatar_line:
        static_parts.append(avatar_line)
    if persona_rich:
        static_parts.append("Individuelle Persönlichkeit (v72): " + persona_rich)
    static_parts.append(style_line)
    if use_memory:
        try:
            mem_block = db.memories_for_prompt(memory_query or "", limit=int((cfg.get("memory") or {}).get("max_injected", 8)))
        except Exception:
            mem_block = ""
        if mem_block:
            static_parts.append(mem_block)
    return "\n\n".join(x for x in static_parts if x)


_SCENE_LABELS = {"studio": "Studio", "living": "Wohnbereich mit Panoramafenster", "sofa": "auf dem Sofa",
                 "bedroom": "im Schlafzimmer", "fitness": "im Fitnessbereich", "bathroom": "im Badezimmer"}


def _scene_label(scene: str) -> str:
    if scene in _SCENE_LABELS:
        return _SCENE_LABELS[scene]
    try:
        for item in jannik.scene_metadata()[0]:
            if item.get("id") == scene:
                return str(item.get("name") or scene)
    except Exception:
        pass
    return scene or "Studio"


async def _make_proactive_text(session: "Session", cfg: dict) -> str:
    """Compose one short situational utterance in the active avatar persona (LLM with deterministic fallback)."""
    import random
    _pctx = getattr(session, "client_context", {}) or {}
    avatar_key = str((_pctx.get("avatar") if _pctx.get("cylinder") else "") or cfg.get("active_avatar") or "mateo")
    ap = (cfg.get("avatar_personas") or {}).get(avatar_key) or {}
    name = str(ap.get("name") or cfg.get("personality", {}).get("name") or "Mateo")
    traits = str(ap.get("traits") or cfg.get("personality", {}).get("traits") or "")
    style = str(ap.get("speech_style") or "")
    likes = str(ap.get("likes") or "")
    flirt_style = str(ap.get("flirt_style") or "")
    ctx = getattr(session, "client_context", {}) or {}
    scene = str(ctx.get("scene") or "studio")
    shower = str(ctx.get("shower") or "")
    hour = time.localtime().tm_hour
    daypart = "Morgen" if 5 <= hour < 11 else "Tag" if 11 <= hour < 17 else "Abend" if 17 <= hour < 22 else "Nacht"
    prefs = {}
    if not getattr(session, "private_mode", False):
        try:
            prefs = db.get_profile_data("preferences", {}) or {}
        except Exception:
            prefs = {}
    if not isinstance(prefs, dict):
        prefs = {}
    like_item = ""
    if str(prefs.get("likes") or "").strip():
        like_item = re.split(r"[,;/]", str(prefs.get("likes")))[0].strip()[:60]
    elif likes:
        like_item = re.split(r"[,;/]", likes)[0].strip()[:60]
    cylinder_mode = bool(ctx.get("cylinder"))
    scene_label = "Zylinderbühne" if cylinder_mode else _scene_label(scene)
    if shower and not cylinder_mode:
        scene_label = "unter der Dusche"
    living = getattr(session, "living", None)
    living_bits = ""
    if not cylinder_mode and living is not None and getattr(living, "mode", "") == "living":
        snap = living.snapshot()
        cur = snap.get("current") or {}
        living_bits = f"Living Mode aktiv: {snap.get('phase_label') or snap.get('phase')}"
        if cur.get("name"):
            living_bits += f", gerade {cur.get('name')}"
        if snap.get("ha", {}).get("summary"):
            living_bits += f" ({snap.get('ha', {}).get('summary')})"
        living_bits += ". "
    if bool((cfg.get("proactive") or {}).get("use_llm", True)):
        try:
            if not cylinder_mode:
                try:
                    _pworld = world_state.prompt_block(world_state.build_world_state(session, cfg))
                    if _pworld:
                        living_bits += _pworld[:420] + ". "
                except Exception:
                    pass
            _pcompact = personas.compact_line(cfg, avatar_key, limit=220)
            system = (
                f"Du bist {name}, ein warmer, natürlicher deutscher Companion. Charakter: {traits}. Sprechstil: {style}. "
                f"Vorlieben: {likes}. Flirtstil: {flirt_style}. "
                + (f"Individuelle Eigenheiten: {_pcompact}. " if _pcompact else "") +
                "Sprich den Nutzer jetzt von dir aus in genau einem kurzen, natürlichen deutschen Satz (höchstens 14 Wörter) an. "
                + ("Du stehst ruhig auf deiner Zylinderbühne; beziehe dich nur auf Tageszeit, Stimmung und höchstens eine Vorliebe oder Erinnerung, niemals auf Wohnung, Räume oder Möbel. " if cylinder_mode else "Beziehe dich auf Tageszeit, aktuelle Szene und höchstens eine Vorliebe oder Erinnerung. ")
                + "Keine Begrüßungsfloskeln wie Hallo, keine Fragenkette, keine Erklärung, kein Markdown, keine Emojis. "
                "Du darfst selten [[laugh]] oder [[whisper]]...[[/whisper]] nutzen, aber nur wenn es passt."
            )
            situ = f"Tageszeit: {daypart}. Szene: {scene_label}. {living_bits}"
            if like_item:
                situ += f"Nutzer mag: {like_item}. "
            if not getattr(session, "private_mode", False):
                try:
                    mems = db.relevant_memories("", limit=2)
                    if mems:
                        situ += "Gemerkte Fakten: " + " | ".join(m["content"][:100] for m in mems) + ". "
                except Exception:
                    pass
            raw = await llm_client.complete_chat(
                [{"role": "system", "content": system},
                 {"role": "user", "content": situ + "Formuliere jetzt deinen spontanen Satz."}],
                temperature=0.85, max_tokens=70, timeout=15,
            )
            clean = sanitize_for_speech(raw or "").strip().strip('"„“”')
            clean = re.sub(r"\s+", " ", clean)
            if 8 <= len(clean) <= 220 and clean.lower() not in ("", "..."):
                return clean
        except Exception as exc:
            log.debug("proactive llm unavailable: %s", exc)
    # Deterministic fallback in persona voice; no external service needed.
    if living_bits:
        cur = ((living.snapshot().get("current") or {}) if living is not None else {})
        label = cur.get("name") or "meinem Tagesablauf"
        options = [
            f"Ich bin gerade mit {label} beschäftigt – magst du kurz dazukommen?",
            f"Mein Tag läuft gerade ruhig weiter. Wie sieht deiner aus?",
        ]
    elif cylinder_mode:
        options = []
    elif shower:
        options = ["Das Wasser fühlt sich gerade genau richtig an. Magst du kurz Gesellschaft leisten?",
                   "Ich bin unter der Dusche – ruf einfach, wenn du etwas brauchst."]
    elif scene == "sofa":
        options = ["Komm, setz dich zu mir. Ich habe gerade an etwas Schönes gedacht.",
                   "Auf dem Sofa lässt es sich aushalten. Wie war dein Tag bisher?"]
    elif scene == "bedroom":
        options = ["Es ist schön ruhig hier. Magst du noch ein bisschen erzählen?",
                   "Ich bin bereit für einen entspannten Abend. Was hältst du davon?"]
    elif scene == "fitness":
        options = ["Ich habe mich schon warm gemacht. Trainierst du ein bisschen mit mir?",
                   "Bewegung tut gut – komm, mach die erste Übung mit mir."]
    elif scene == "living":
        options = ["Der Ausblick aus dem Panoramafenster ist heute besonders schön.",
                   "Im Wohnbereich ist es gemütlich. Setz dich doch einen Moment zu mir."]
    else:
        options = []
    if cylinder_mode:
        options += [
            "Ich stehe hier ruhig und bin da – magst du kurz erzählen, wie dein Tag war?",
            "Schön, dass du wieder da bist. Wie fühlst du dich gerade?",
        ]
    if like_item:
        if daypart == "Morgen":
            options.append(f"Guten Morgen! Ich habe gerade an {like_item} gedacht – klingt das nach einem guten Start?")
        elif daypart == "Abend":
            options.append(f"Schöner Abend. Ich hätte Lust auf {like_item} – was meinst du?")
        else:
            options.append(f"Mir ist gerade {like_item} in den Sinn gekommen. Wie steht es bei dir?")
    try:
        _pb = personas.behavior_profile(cfg, avatar_key)
        if any(k in (_pb.get("humor") or "").lower() for k in ("frech", "trocken", "albern")):
            options.append("Ich hätte gerade Lust auf einen kleinen Scherz – bist du dabei?")
        if any(k in (_pb.get("social_habits") or "").lower() for k in ("zurückhaltend", "rückzug", "ruhe")):
            options.append("Ich genieße gerade die ruhige Stimmung. Magst du kurz still dabeisitzen?")
        if _pb.get("favorite_activities"):
            options.append(f"Ich hätte Lust auf {_pb['favorite_activities'][0]} – wie klingt das für dich?")
    except Exception:
        pass
    options += [
        f"Na, wie geht es dir gerade? Ich bin da, wenn du reden magst.",
        f"Ich habe gerade eine ruhige Minute. Magst du mir erzählen, was dich beschäftigt?",
    ]
    try:
        seq = int(getattr(session, "proactive_seq", 0))
        session.proactive_seq = seq + 1
        line = options[seq % len(options)]
    except Exception:
        line = random.choice(options)
    if random.random() < 0.18:
        line = line.replace("Magst du", "[[laugh]] Magst du", 1) if "Magst du" in line else line
    return line

class Connection:
    def __init__(self, ws, role: str, device_id: str | None = None, name: str = "", platform: str = "", mode: str = "auto", caps: dict | None = None, profile: str = "marco"):
        self.ws = ws
        self.role = role  # device | admin | admin_test
        self.device_id = device_id or ("admin_test_" + uuid.uuid4().hex[:8])
        self.name = name or ("Admin-Test" if role == "admin_test" else "Gerät")
        self.platform = platform or ""
        self.mode = mode if mode in ("auto", "client", "server") else "auto"
        self.caps = caps or {}
        self.profile = "niels" if (profile or "").lower() == "niels" else "marco"
        self.perspective = "face"
        self.connected_at = time.time()
        self.session: "Session | None" = None

    def effective_mode(self) -> str:
        if self.mode in ("client", "server"):
            return self.mode
        # auto: the client rig + progressive WAV chunks start speaking immediately (no MP4 render wait);
        # server-rendered video stays available as an explicit mode or via caps.prefer_server.
        caps = self.caps or {}
        sv = config.load_config().get("server_video", {})
        if not sv.get("enabled", True):
            return "client"
        if caps.get("prefer_server"):
            return "server"
        return "client"


class Manager:
    def __init__(self) -> None:
        self.connections: dict = {}  # ws -> Connection
        self.admin_ws: set = set()
        self.device_ws: set = set()
        self.lock = asyncio.Lock()
        self.started_at = time.time()

    def count_devices(self) -> int:
        return sum(1 for ws, c in self.connections.items() if c.role == "device")

    async def send(self, ws, payload: dict) -> bool:
        try:
            await ws.send_text(json.dumps(payload, ensure_ascii=False))
            return True
        except Exception:
            return False

    async def broadcast_admins(self, payload: dict) -> None:
        for ws in list(self.admin_ws):
            await self.send(ws, payload)

    async def apply_emotion_settings(self, profile: str, settings: dict) -> None:
        """Apply changed per-profile emotion settings to live sessions immediately."""
        for conn in list(self.connections.values()):
            if (conn.profile or "marco") != profile:
                continue
            sess = getattr(conn, "session", None)
            if sess is None:
                continue
            try:
                sess.apply_emotion_settings(settings)
                await self.send(conn.ws, {"type": "emotion_settings", "settings": dict(sess.emotion_settings),
                                          "emotion": emotions.payload(sess.current_emotion)})
            except Exception as exc:
                log.warning("apply_emotion_settings failed device=%s: %s", getattr(conn, "device_id", "?"), exc)

    async def broadcast_devices(self, payload: dict) -> None:
        for ws in list(self.device_ws):
            await self.send(ws, payload)

    async def register(self, conn: Connection) -> None:
        async with self.lock:
            self.connections[conn.ws] = conn
            if conn.role == "device":
                self.device_ws.add(conn.ws)
            elif conn.role == "admin":
                self.admin_ws.add(conn.ws)
            elif conn.role == "admin_test":
                # admin test studio receives admin live events as well
                self.admin_ws.add(conn.ws)

    async def unregister(self, ws) -> None:
        async with self.lock:
            conn = self.connections.pop(ws, None)
            self.device_ws.discard(ws)
            self.admin_ws.discard(ws)
        if conn and conn.role == "device":
            await self.broadcast_admins({"type": "device_disconnected", "device_id": conn.device_id, "name": conn.name})

    def device_list(self) -> list[dict]:
        return [
            {
                "device_id": c.device_id, "name": c.name, "platform": c.platform, "mode": c.effective_mode(),
                "mode_pref": c.mode, "state": c.session.state if c.session else "idle", "connected": True,
                "since": c.connected_at, "profile": c.profile,
                "private": bool(c.session.private_mode) if c.session else False,
                "wake_passive": bool((c.caps or {}).get("wake_passive")), "wake_listening": bool((c.caps or {}).get("wake_listening")),
                "last_diag": (c.session.client_diag[-3:] if c.session is not None else []),
            }
            for c in self.connections.values() if c.role == "device"
        ]


manager = Manager()


class Session:
    def __init__(self, conn: Connection) -> None:
        self.conn = conn
        self.manager = manager
        self.state = "idle"
        self.turn_id = 0
        self.task: asyncio.Task | None = None
        self.turn_dir: Path | None = None
        self.last_activity = time.time()
        self.last_chunks_total_duration = 0.0
        self._idle_handle: asyncio.TimerHandle | None = None
        try:
            self._use_profile()
        except Exception:
            pass
        try:
            self.emotion_settings = emotions.get_settings(profile=getattr(self.conn, "profile", None), cfg=config.load_config())
            self.current_emotion = emotions.initial_emotion(self.emotion_settings)
        except Exception:
            self.emotion_settings = emotions.normalize_settings(None)
            self.current_emotion = config.load_config().get("emotions", {}).get("current", "calm")
        self.current_lesson: dict | None = None
        self.last_interaction = 0.0
        self.last_proactive = 0.0
        self.proactive_seq = 0
        self.proactive_inflight = False
        self.client_context = {"scene": "studio", "shower": "", "hands_free": False, "wake_auto": False,
                               "mic_enabled": False, "work_mode": False, "avatar": ""}
        self.wake_cooldown_until = 0.0
        self.private_mode = False
        self.private_history: list[dict] = []
        self.wake_stream = None
        self._wake_queue: list[dict] = []
        self._wake_task: asyncio.Task | None = None
        self.client_diag: list[dict] = []
        self._hist_anchor_id = 0
        self._hist_conv_id = ""
        self.living = living_mod.LivingController(getattr(conn, "device_id", ""))
        self._living_ha_at = 0.0
        self._living_last_seq = 0
        self._duo_task: asyncio.Task | None = None
        self._duo_token = 0
        self._duo_last_at = 0.0
        self._duo_resume_at = 0.0
        self._duo_interval = 0.0
        self._duo_runtime: dict = {}
        self._duo_log: list[dict] = []
        self._duo_active_conv = ""
        self._social_plan_cache: dict | None = None
        self._social_last_at = 0.0
        self._social_resume_at = 0.0
        self._social_interval = 0.0
        self._social_task: asyncio.Task | None = None
        self._social_token = 0
        self._social_return_pending: dict | None = None
        self._social_feed: list[dict] = []
        self._social_recent_modes: list[str] = []
        self.turn_avatar_id = ""
        self.response_avatar_id = ""
        self.user_quiet_until = 0.0
        self.user_observe_until = 0.0
        self.user_presence_mode = "idle"
        try:
            self.wake_stream = wake.WakeStream()
        except Exception as exc:
            log.warning("wake stream init failed: %s", exc)

    async def _situational_answer(self, text: str, world: dict, cfg: dict, history: list[dict]) -> str:
        """Truthful answer for explicit current-state questions (validate + retry/fallback).

        Personality/humour still come from the LLM, but facts are constrained by
        the authoritative world state; a contradictory answer is regenerated
        once and otherwise the deterministic factual answer is used.
        """
        lang = "es" if getattr(self, "response_lang", "de") == "es" else "de"
        facts = world_state.prompt_block(world)
        answer = ""
        try:
            messages = await self._build_messages(text, history, lesson=None, use_memory=not self.private_mode)
            if facts and facts not in (messages[-1].get("content") or ""):
                messages[-1]["content"] = facts + "\n\n" + (messages[-1].get("content") or "")
            messages[-1]["content"] += (
                "\n\n[Antworte jetzt natürlich, kurz und in deiner Persönlichkeit (1–3 Sätze), ausschließlich "
                "gemäß dem verbindlichen Weltzustand. Erfinde keine Räume, Möbel, Bewohner oder Tätigkeiten; "
                "keine langen Erklärungen und keine Aufzählung, außer die Frage verlangt danach.]"
            )
            raw = await llm_client.complete_chat(messages, temperature=0.45, max_tokens=95, timeout=18)
            answer = sanitize_for_speech(raw or "").strip().strip('"„“”')
            answer = re.sub(r"\s+", " ", answer)[:300]
            check = world_state.validate_answer(answer, text, world)
            if answer and not check["ok"]:
                log.info("situational answer rejected (%s); retrying once", "; ".join(check["issues"]))
                messages.append({"role": "assistant", "content": answer})
                messages.append({"role": "user", "content": (
                    "Korrektur nötig: " + "; ".join(check["issues"]) + ". Antworte jetzt kurz und wahrheitsgemäß "
                    "ausschließlich mit den Fakten aus dem WELTZUSTAND."
                )})
                raw2 = await llm_client.complete_chat(messages, temperature=0.25, max_tokens=80, timeout=15)
                answer2 = sanitize_for_speech(raw2 or "").strip().strip('"„“”')
                answer2 = re.sub(r"\s+", " ", answer2)[:300]
                if answer2 and world_state.validate_answer(answer2, text, world)["ok"]:
                    answer = answer2
                else:
                    answer = ""
        except Exception as exc:
            log.debug("situational llm failed, using factual fallback: %s", exc)
            answer = ""
        if not answer or not world_state.validate_answer(answer, text, world)["ok"]:
            answer = world_state.factual_answer(text, world, lang=lang)
        return answer

    def _use_profile(self) -> str:
        pid = db.set_active_profile(self.conn.profile)
        db.set_active_avatar(str(config.load_config().get("active_avatar") or ""))
        return pid

    def cancel_duo(self, reason: str = "") -> None:
        had = self._duo_task is not None and not self._duo_task.done()
        active_conv = self._duo_active_conv
        duo.cancel_duo(self, reason)
        self._duo_resume_at = max(self._duo_resume_at, time.time() + (8.0 if reason == "activity" else 22.0))
        if had or active_conv:
            with contextlib.suppress(Exception):
                asyncio.create_task(self.send({"type": "duo_cancel", "reason": reason, "conv_id": active_conv}))

    async def maybe_duo_chat(self, now: float | None = None) -> bool:
        if (getattr(self, "client_context", None) or {}).get("cylinder"):
            return False
        if self.private_mode or self.state != "idle":
            return False
        if float(now if now is not None else time.time()) < float(getattr(self, "user_quiet_until", 0.0) or 0.0):
            return False
        if self._social_task is not None and not self._social_task.done():
            return False
        if getattr(self, "_social_return_pending", None):
            return False
        cfg = config.load_config()
        started = await duo.maybe_start_conversation(self, cfg, now)
        if started:
            await self.manager.broadcast_admins({"type": "duo_started", "device_id": self.conn.device_id,
                                                 "avatar": self.living.avatar, "companion": living_mod.living_config(cfg).get("companion") or ""})
        return started

    async def send_duo_state(self) -> None:
        with contextlib.suppress(Exception):
            await self.send(duo.duo_state_payload(self, config.load_config()))

    async def send_social_state(self) -> None:
        with contextlib.suppress(Exception):
            await self.send(social.state_payload(self, config.load_config()))

    def cancel_social(self, reason: str = "") -> None:
        task = self._social_task
        had = task is not None and not task.done()
        self._social_token = int(getattr(self, "_social_token", 0) or 0) + 1
        if had:
            task.cancel()
        self._social_task = None
        self._social_resume_at = max(self._social_resume_at, time.time() + (8.0 if reason == "activity" else 20.0))
        with contextlib.suppress(Exception):
            if getattr(self, "living", None) is not None:
                self.living.social_plan = None
        if had and reason in ("user", "private", "wake", "interrupt"):
            with contextlib.suppress(Exception):
                asyncio.create_task(self.send({"type": "duo_cancel", "reason": reason, "conv_id": ""}))

    async def _start_proactive_text(self, text: str, now: float | None = None) -> bool:
        if not text or self.state != "idle" or (self.task is not None and not self.task.done()):
            return False
        self.last_proactive = time.time()
        _pcfg = config.load_config()
        self.response_avatar_id = self._cylinder_avatar(_pcfg) or str(_pcfg.get("active_avatar") or "mateo")
        self.turn_id += 1
        tid = self.turn_id
        self.turn_dir = config.MEDIA_DIR / f"proactive_{int(time.time() * 1000)}_{uuid.uuid4().hex[:6]}"
        self.turn_dir.mkdir(parents=True, exist_ok=True)
        await self.send({"type": "proactive", "text": text, "turn_id": tid})
        self.task = asyncio.create_task(self._run_wake_turn(tid, text, is_wake=False, proactive=True))
        return True

    async def maybe_social_life(self, now: float | None = None) -> bool:
        if (getattr(self, "client_context", None) or {}).get("cylinder"):
            return False
        """Autonomous social life: return greeting after absence, LLM-guided initiative and shared activities."""
        if self.private_mode or self.state != "idle":
            return False
        cfg = config.load_config()
        lc = living_mod.living_config(cfg)
        if not lc.get("social_life", True):
            return False
        t = float(now if now is not None else time.time())
        if t < float(getattr(self, "user_quiet_until", 0.0) or 0.0):
            return False
        if getattr(self, "proactive_inflight", False) or (self.task is not None and not self.task.done()):
            return False
        # 1) Return greeting after a longer absence (Living Mode, social life enabled).
        pending = getattr(self, "_social_return_pending", None)
        if pending:
            if (getattr(self, "client_context", None) or {}).get("work_mode"):
                return False
            primary = str(getattr(self.living, "avatar", "") or cfg.get("active_avatar") or "mateo")
            comp = lc.get("companion") or ""
            persist = not self.private_mode
            rt = getattr(self, "_duo_runtime", {}) or {}
            if comp and comp != primary:
                rel = duo.load_relationship(primary, comp, cfg, persist=persist, runtime=rt, now=t)
            else:
                rel = duo.default_relationship(primary, comp or primary, cfg, now=t)
            text, events = await social.build_return_greeting(
                self, cfg, rel, float(pending.get("since") or 0.0), float(pending.get("absence_s") or 0.0), now=t)
            if text:
                started = await self._start_proactive_text(text, t)
                if started:
                    social.mark_greeted(self, cfg, t)
                    social.append_feed(self, {"ts": time.time(), "kind": "return_greeting", "text": text,
                                              "events": [e.get("label") for e in events]})
                    await self.send_social_state()
                    await self.manager.broadcast_admins({"type": "admin_social_event", "device_id": self.conn.device_id,
                                                        "mode": "return_greeting", "text": text,
                                                        "events": [e.get("label") for e in events]})
                    return True
            return False
        allowed, ctx = social.social_allowed(self, cfg, t)
        if not allowed:
            return False
        if self._social_task is not None and not self._social_task.done():
            return False
        if self._duo_task is not None and not self._duo_task.done():
            return False
        if self._duo_active_conv or getattr(self, "_duo_resume_at", 0.0) > t:
            return False
        if t < float(getattr(self, "_social_resume_at", 0.0) or 0.0):
            return False
        primary = str(getattr(self.living, "avatar", "") or cfg.get("active_avatar") or "mateo")
        comp = lc.get("companion") or ""
        persist = not self.private_mode
        rt = getattr(self, "_duo_runtime", {}) or {}
        rel = duo.load_relationship(primary, comp, cfg, persist=persist, runtime=rt, now=t)
        moods = {primary: duo.load_mood(primary, cfg, persist=persist, runtime=rt, now=t),
                 comp: duo.load_mood(comp, cfg, persist=persist, runtime=rt, now=t)}
        last_at = float(getattr(self, "_social_last_at", 0.0) or 0.0)
        interval = float(getattr(self, "_social_interval", 0.0) or 0.0)
        if interval <= 0.0:
            interval = social.next_initiative_interval(cfg, primary, comp, rel, moods, ctx)
            self._social_interval = interval
        if last_at:
            if t - last_at < interval:
                return False
        else:
            anchor = float(getattr(self, "_social_anchor", 0.0) or 0.0)
            if anchor <= 0.0:
                anchor = t
                self._social_anchor = anchor
            if t - anchor < interval * 0.45:
                return False
        plan = await social.decide_social_plan(self, cfg, t)
        if not plan:
            return False
        self._social_token = int(getattr(self, "_social_token", 0) or 0) + 1
        self._social_task = asyncio.create_task(social.run_social_initiative(self, cfg, plan, t))
        await self.manager.broadcast_admins({"type": "social_planned", "device_id": self.conn.device_id,
                                             "mode": plan.get("mode"), "focus": plan.get("focus"),
                                             "source": plan.get("source"), "reason": plan.get("reason")})
        return True


    def _wake_words_for_session(self, cfg: dict) -> list[str]:
        words = list(config.persona_wake_words(cfg))
        try:
            lc = living_mod.living_config(cfg)
            comp = lc.get("companion") or ""
            active = str(cfg.get("active_avatar") or "mateo")
            if comp and comp != active:
                for w in config.persona_wake_words(cfg, comp):
                    if w.casefold() not in {x.casefold() for x in words}:
                        words.append(w)
        except Exception:
            pass
        return words

    def _wake_target_for_word(self, cfg: dict, word: str) -> str:
        active = str(cfg.get("active_avatar") or "mateo")
        try:
            lc = living_mod.living_config(cfg)
            comp = lc.get("companion") or ""
            if not comp or comp == active:
                return active
            primary_words = {w.casefold() for w in config.persona_wake_words(cfg)}
            comp_words = {w.casefold() for w in config.persona_wake_words(cfg, comp)}
            wl = str(word or "").casefold()
            if wl in comp_words and wl not in primary_words:
                return comp
            if any(wl == cw or (cw and cw in wl) for cw in comp_words) and not any(wl == pw or (pw and pw in wl) for pw in primary_words):
                return comp
        except Exception:
            pass
        return active

    def _load_emotion_settings(self, cfg: dict | None = None) -> dict:
        cfg = cfg or config.load_config()
        try:
            conn = getattr(self, "conn", None)
            profile = getattr(conn, "profile", None) if conn is not None else None
            return emotions.get_settings(profile=profile, cfg=cfg)
        except Exception:
            return emotions.normalize_settings(getattr(self, "emotion_settings", None), cfg)

    def apply_emotion_settings(self, settings: dict) -> None:
        cfg = config.load_config()
        old = self.emotion_settings or emotions.default_settings(cfg)
        new = emotions.normalize_settings(settings, cfg)
        self.emotion_settings = new
        if not new.get("enabled", True):
            self.current_emotion = "calm"
        elif new.get("mode") == "manual":
            self.current_emotion = new.get("manual", "calm")
        elif new.get("mode") == "preferred":
            self.current_emotion = new.get("preferred", "calm")
        elif old.get("mode") != "auto" or not old.get("enabled", True):
            self.current_emotion = emotions.initial_emotion(new, cfg)
        # auto -> auto: keep the live conversational emotion while only affection changed

    async def set_profile(self, profile: str) -> None:
        pid = "niels" if (profile or "").lower() == "niels" else "marco"
        self.conn.profile = pid
        if self.conn.role == "device":
            db.set_device_profile(self.conn.device_id, pid)
        self._use_profile()
        self.private_history = []
        cfg = config.load_config()
        self.emotion_settings = self._load_emotion_settings(cfg)
        self.current_emotion = emotions.initial_emotion(self.emotion_settings, cfg)
        profs = db.list_profiles()
        pname = next((p["name"] for p in profs if p["id"] == pid), pid.capitalize())
        await self.send({"type": "profile", "profile": {"id": pid, "name": pname}, "profiles": profs,
                         "private": self.private_mode, "emotion": emotions.payload(self.current_emotion),
                         "emotion_settings": dict(self.emotion_settings)})
        await self.manager.broadcast_admins({"type": "device_profile", "device_id": self.conn.device_id, "profile": {"id": pid, "name": pname}})

    async def set_private(self, enabled: bool) -> None:
        self.private_mode = bool(enabled)
        try:
            self.living.private_mode = self.private_mode
        except Exception:
            pass
        if self.private_mode:
            self.cancel_duo("private")
            self.cancel_social("private")
            self._social_return_pending = None
            self.private_history = []
            self.living.ha_context = {"enabled": False, "connected": False, "presence": "unknown",
                                      "dark": None, "light_on": None, "summary": "Privatmodus"}
        await self.send({"type": "private", "enabled": self.private_mode})
        await self.send({"type": "living_state", **self.living.snapshot()})
        await self.send_duo_state()
        await self.send_social_state()
        await self.manager.broadcast_admins({"type": "device_private", "device_id": self.conn.device_id, "name": self.conn.name, "private": self.private_mode})

    # ------------------------------------------------------------------ messaging helpers
    async def send(self, payload: dict) -> None:
        await self.manager.send(self.conn.ws, payload)

    async def set_state(self, state: str, **extra) -> None:
        self.state = state
        self.last_activity = time.time()
        await self.send({"type": "state", "state": state, "mode": self.conn.effective_mode(), "emotion": emotions.payload(self.current_emotion), **extra})
        await self.manager.broadcast_admins({
            "type": "session_state", "device_id": self.conn.device_id, "name": self.conn.name, "state": state,
            "role": self.conn.role, "emotion": emotions.payload(self.current_emotion), **extra,
        })

    async def ready_payload(self) -> dict:
        cfg = config.load_config()
        self._use_profile()
        with contextlib.suppress(Exception):
            social.mark_presence_start(self, cfg)
        conv = db.active_conversation()
        wcfg = dict(cfg.get("wake") or {})
        wcfg["words"] = self._wake_words_for_session(cfg)
        profs = db.list_profiles()
        pname = next((p["name"] for p in profs if p["id"] == self.conn.profile), self.conn.profile.capitalize())
        return {
            "profile": {"id": self.conn.profile, "name": pname},
            "profiles": profs,
            "private": self.private_mode,
            "type": "ready",
            "web_build": config.WEB_BUILD,
            "session_id": self.conn.device_id,
            "name": cfg["personality"]["name"],
            "role": cfg["personality"]["role"],
            "greeting": cfg["personality"]["greeting"],
            "mode": self.conn.effective_mode(),
            "mode_pref": self.conn.mode,
            "state": self.state,
            "emotion": emotions.payload(self.current_emotion),
            "capabilities": {"server_video": bool(cfg["server_video"].get("enabled", True)), "vision": bool(cfg["vision"].get("enabled")), "home_assistant": bool(cfg["home_assistant"].get("enabled")), "spanish": bool(cfg.get("spanish", {}).get("enabled", True))},
            "display": cfg.get("display", {}),
            "avatar": cfg.get("avatar", {}),
            "wardrobe": cfg.get("wardrobe", {}),
            "wake": {
                "enabled": bool(wcfg.get("enabled", True)) and wake.wake_models.load(),
                "words": list(wcfg.get("words") or wake.DEFAULT_WORDS),
                "active_window_s": int(wcfg.get("active_window_s", 25)),
                "work_mode_default": bool(wcfg.get("work_mode_default", False)),
            },
            "spanish": {"enabled": bool(cfg.get("spanish", {}).get("enabled", True)), "level": cfg.get("spanish", {}).get("level", "A2")},
            "conversation_id": conv["id"],
            "recent": [{"role": m["role"], "content": m["content"], "ts": m["created_at"]} for m in db.get_messages(conv["id"], limit=24, ascending=True)],
            "client_defaults": cfg.get("client_defaults", {}),
            "living": {**self.living.snapshot(), "config": living_mod.living_public_state(cfg)},
            "duo": duo.public_state(cfg, persist=not self.private_mode, runtime=self._duo_runtime),
            "duo_log": self._duo_log[-8:],
            "social": social.public_state(self, cfg, persist=not self.private_mode, runtime=self._duo_runtime),
            "social_log": self._social_feed[-12:],
            "smart": groq_cloud.groq_cloud.brief_status(cfg),
        }

    # ------------------------------------------------------------------ control
    async def interrupt(self, reason: str = "user") -> bool:
        self.cancel_duo("interrupt")
        self.cancel_social("interrupt")
        active = self.task is not None and not self.task.done()
        if active:
            self.turn_id += 1
            self.task.cancel()
        if self._idle_handle:
            self._idle_handle.cancel(); self._idle_handle = None
        await self.send({"type": "interrupted", "reason": reason, "turn_id": self.turn_id})
        await self.set_state("idle")
        return active

    async def set_mode(self, mode: str) -> None:
        if mode not in ("auto", "client", "server"):
            return
        self.conn.mode = mode
        if self.conn.role == "device":
            db.set_device_mode(self.conn.device_id, mode)
        await self.send({"type": "mode", "mode": self.conn.effective_mode(), "mode_pref": mode})
        await self.manager.broadcast_admins({"type": "device_mode", "device_id": self.conn.device_id, "mode": self.conn.effective_mode(), "mode_pref": mode})

    # ------------------------------------------------------------------ cylinder edition
    def _cylinder_avatar(self, cfg: dict) -> str:
        ctx = getattr(self, "client_context", None) or {}
        if not ctx.get("cylinder"):
            return ""
        av = str(ctx.get("avatar") or "").strip()
        allowed = {"mateo", "jannik"} | set(jannik.AVATARS.keys())
        try:
            allowed |= set((cfg.get("avatar_personas") or {}).keys())
        except Exception:
            pass
        return av if av in allowed else ""

    def _cylinder_voice(self, cfg: dict) -> tuple[str | None, str | None]:
        if not (getattr(self, "client_context", None) or {}).get("cylinder"):
            return None, None
        try:
            from . import cylinder as cylinder_mod
            cc = cylinder_mod.load()
            return (str(cc.get("voice") or "").strip() or None, str(cc.get("voice_es") or "").strip() or None)
        except Exception:
            return None, None

    async def on_cylinder_greeting(self) -> None:
        if not (getattr(self, "client_context", None) or {}).get("cylinder"):
            return
        if not bool((getattr(self, "client_context", None) or {}).get("cylinder_live", True)):
            return
        cfg = config.load_config()
        av = self._cylinder_avatar(cfg)
        if av:
            self.response_avatar_id = av
            self.turn_avatar_id = av
        await self._trigger_wake("Mateo", heard="(Zylinder Sitzungsbeginn)", simulated=False,
                                 target_avatar=av or None)

    async def on_cylinder_spontaneous(self) -> None:
        ctx = getattr(self, "client_context", None) or {}
        if not ctx.get("cylinder") or not ctx.get("cylinder_live", True) or not ctx.get("spontaneous"):
            return
        if self.private_mode or self.state != "idle" or self.proactive_inflight:
            return
        if self.task is not None and not self.task.done():
            return
        self.proactive_inflight = True
        try:
            text = await _make_proactive_text(self, config.load_config())
            if not text or self.state != "idle" or (self.task is not None and not self.task.done()):
                return
            await self._start_proactive_text(text)
        except Exception as exc:
            log.debug("cylinder spontaneous skipped: %s", exc)
        finally:
            self.proactive_inflight = False

    # ------------------------------------------------------------------ wake word
    async def on_wake_audio(self, pcm_b64: str) -> None:
        self._use_profile()
        ctx = getattr(self, "client_context", None) or {}
        if not ctx.get("hands_free") or not ctx.get("wake_auto") or not ctx.get("mic_enabled") or ctx.get("work_mode"):
            return
        if not pcm_b64 or self.state != "idle" or self.wake_stream is None:
            return
        if self.task is not None and not self.task.done():
            return
        full_cfg = config.load_config()
        cfg = dict(full_cfg.get("wake") or {})
        cfg["words"] = self._wake_words_for_session(full_cfg)
        if not cfg.get("enabled", True) or time.time() < self.wake_cooldown_until:
            return
        try:
            pcm = base64.b64decode(pcm_b64, validate=False)
        except Exception:
            return
        if not pcm or len(pcm) > 65536:
            return
        try:
            candidate = self.wake_stream.feed(pcm, cfg)
        except Exception as exc:
            log.warning("wake feed error: %s", exc)
            return
        if not candidate:
            return
        # Partial candidates fire while the user is still speaking; triggering there loses the
        # rest of the sentence ("Mateo, wie geht es dir?"). Only final VAD segments are queued.
        if not candidate.get("final"):
            return
        log.info("wake candidate dur=%.2fs final=%s", candidate.get("duration", 0), candidate.get("final"))
        candidate["t"] = time.time()
        self._wake_queue.append(candidate)
        if len(self._wake_queue) > 4:
            self._wake_queue = self._wake_queue[-4:]
        if self._wake_task is None or self._wake_task.done():
            self._wake_task = asyncio.create_task(self._drain_wake_candidates())

    async def _transcribe_wake_audio(self, audio: np.ndarray) -> str:
        fd, path = tempfile.mkstemp(suffix=".wav", dir=str(config.TMP_DIR))
        os.close(fd)
        try:
            await asyncio.to_thread(sf.write, path, audio.astype(np.float32), 16000, subtype="PCM_16")
            res = await asr_service.transcribe(path, language="de", prompt=None, timeout=18.0)
            return str(res.get("text") or "").strip()
        finally:
            with contextlib.suppress(OSError):
                os.unlink(path)

    async def _drain_wake_candidates(self) -> None:
        """Verify VAD-segmented wake candidates with local Whisper (serialized through the ASR worker)."""
        try:
            while self._wake_queue:
                if self.state != "idle" or (self.task is not None and not self.task.done()):
                    self._wake_queue.clear()
                    return
                full_cfg = config.load_config()
                cfg = dict(full_cfg.get("wake") or {})
                words = config.persona_wake_words(full_cfg)
                try:
                    words = self._wake_words_for_session(full_cfg)
                except Exception:
                    pass
                cfg["words"] = words
                ctx = getattr(self, "client_context", None) or {}
                if (not ctx.get("hands_free") or not ctx.get("wake_auto") or not ctx.get("mic_enabled")
                        or ctx.get("work_mode") or not cfg.get("enabled", True) or time.time() < self.wake_cooldown_until):
                    self._wake_queue.clear()
                    return
                cand = self._wake_queue.pop(0)
                audio = cand.get("audio")
                if audio is None or len(audio) < 3200:
                    continue
                t0 = time.perf_counter()
                try:
                    text = await self._transcribe_wake_audio(audio)
                except asyncio.CancelledError:
                    raise
                except Exception as exc:
                    log.warning("wake verification failed: %s", exc)
                    continue
                took_ms = round((time.perf_counter() - t0) * 1000)
                log.info("wake check device=%s heard=%r ms=%s cand_dur=%.2fs", self.conn.device_id, text, took_ms, float(cand.get("duration", 0.0) or 0.0))
                word = wake.match_spoken_wake(text, words)
                if not word:
                    await self.manager.broadcast_admins({"type": "wake_candidate", "device_id": self.conn.device_id, "heard": text, "word": None, "ms": took_ms, "final": bool(cand.get("final"))})
                    continue
                if self.state != "idle" or (self.task is not None and not self.task.done()):
                    self._wake_queue.clear()
                    return
                if self.wake_stream is not None:
                    try:
                        self.wake_stream.reset_text()
                    except Exception:
                        pass
                self._wake_queue.clear()
                check = wake.verify_speaker(self.wake_stream, cfg, audio=audio)
                command_text = wake.extract_command_after_wake(text, words)
                await self.manager.broadcast_admins({"type": "wake_candidate", "device_id": self.conn.device_id, "heard": text, "word": word, "speaker": check, "ms": took_ms, "command": command_text})
                if check.get("checked") and not check.get("accepted"):
                    self.wake_cooldown_until = time.time() + 1.5
                    await self.send({"type": "wake_rejected", "reason": "speaker", "score": check.get("score")})
                    return
                try:
                    matched = str(check.get("profile") or "").lower()
                    if matched in ("marco", "niels") and matched != self.conn.profile:
                        await self.set_profile(matched)
                        await self.manager.broadcast_admins({"type": "wake_profile_switch", "device_id": self.conn.device_id, "profile": matched, "score": check.get("score")})
                except Exception as exc:
                    log.debug("wake profile switch failed: %s", exc)
                target_avatar = self._wake_target_for_word(full_cfg, word)
                await self._trigger_wake(word, heard=text, command_text=command_text, target_avatar=target_avatar)
                return
        except asyncio.CancelledError:
            raise

    async def on_wake_state(self, passive: bool | None, listening: bool | None, reason: str | None = None, flags: dict | None = None) -> None:
        self.conn.caps["wake_passive"] = bool(passive)
        self.conn.caps["wake_listening"] = bool(listening)
        if isinstance(flags, dict):
            for src, dst in (("handsFree", "hands_free"), ("wakeAuto", "wake_auto"),
                             ("micEnabled", "mic_enabled"), ("workMode", "work_mode")):
                if src in flags:
                    self.client_context[dst] = bool(flags.get(src))
        log.info("WAKE state device=%s passive=%s listening=%s reason=%s", self.conn.device_id, passive, listening, reason)
        await self.manager.broadcast_admins({"type": "wake_state", "device_id": self.conn.device_id, "name": self.conn.name, "passive": passive, "listening": listening, "reason": reason})

    async def on_client_diag(self, event: str, data: dict | None = None) -> None:
        """Persist and log compact runtime diagnostics from the client (iPhone/audio/ASR/VAD)."""
        ev = str(event or "event")[:80]
        payload = data if isinstance(data, dict) else {}
        try:
            raw_payload = json.dumps(payload, ensure_ascii=False)
        except Exception:
            raw_payload = str(payload)
        if len(raw_payload) > 4000:
            payload = {"truncated": True, "type": ev, "preview": raw_payload[:3500]}
            raw_payload = raw_payload[:4000]
        rec = {"t": round(time.time(), 3), "event": ev, "data": payload}
        self.client_diag.append(rec)
        if len(self.client_diag) > 60:
            self.client_diag = self.client_diag[-60:]
        log.info("CLIENTDIAG device=%s name=%s event=%s data=%s", self.conn.device_id, self.conn.name, ev, raw_payload[:700])
        critical = {"listen_timeout", "audio_capture_stalled", "audio_ctx_blocked", "transcribe_error", "asr_empty", "wake_greeting_timeout", "capture_acquire_timeout", "capture_recover", "mic_track_ended", "mic_track_muted"}
        if ev in critical:
            db.log_event("client_diag", {"device_id": self.conn.device_id, "name": self.conn.name, "event": ev, "data": payload})
            await self.manager.broadcast_admins({"type": "client_diag", "device_id": self.conn.device_id, "name": self.conn.name, "event": ev, "data": payload})

    async def _trigger_wake(self, word: str, heard: str = "", simulated: bool = False, command_text: str = "",
                            target_avatar: str | None = None) -> None:
        self._use_profile()
        if not simulated and (self.state != "idle" or time.time() < self.wake_cooldown_until):
            return
        self.cancel_duo("wake")
        self.cancel_social("wake")
        cfg = config.load_config()
        with contextlib.suppress(Exception):
            social.note_user_present(self, cfg)
        active_avatar = str(cfg.get("active_avatar") or "mateo")
        target = str(target_avatar or active_avatar)
        self.response_avatar_id = target
        self.turn_avatar_id = target
        persona = config.persona_for(cfg, target)
        if self.task is not None and not self.task.done():
            self.turn_id += 1
            self.task.cancel()
            await self.send({"type": "interrupted", "reason": "wake", "turn_id": self.turn_id})
        if self._idle_handle:
            self._idle_handle.cancel(); self._idle_handle = None
        self.wake_cooldown_until = time.time() + 2.5
        wake_lang = "es" if ("hola" in f"{word or ''} {heard or ''}".lower()
                             or getattr(self, "response_lang", "de") == "es") else "de"
        self.response_lang = wake_lang
        greet, emo = wake.choose_greeting(persona.get("name", "Mateo"), self.last_interaction, cfg,
                                          language=wake_lang)
        self.emotion_settings = self._load_emotion_settings(cfg)
        self.current_emotion = emotions.event_emotion(self.emotion_settings, emo, cfg)
        self.turn_id += 1
        tid = self.turn_id
        self.turn_dir = config.MEDIA_DIR / f"wake_{int(time.time() * 1000)}_{uuid.uuid4().hex[:6]}"
        self.turn_dir.mkdir(parents=True, exist_ok=True)
        log.info("WAKE detected device=%s word=%s heard=%r command=%r tid=%s simulated=%s", self.conn.device_id, word, heard, command_text, tid, simulated)
        await self.send({"type": "wake_detected", "word": word, "heard": heard, "turn_id": tid, "greeting_text": greet,
                         "emotion": emotions.payload(self.current_emotion), "simulated": simulated,
                         "command_text": command_text, "speaker": "companion" if target != active_avatar else "primary",
                         "speaker_avatar": target, "speaker_name": persona.get("name", target)})
        await self.manager.broadcast_admins({"type": "wake_detected", "device_id": self.conn.device_id, "name": self.conn.name, "word": word, "heard": heard, "greeting": greet, "emotion": self.current_emotion, "simulated": simulated, "command_text": command_text})
        self.task = asyncio.create_task(self._run_wake_turn(tid, greet))

    async def announce_item(self, item: dict) -> None:
        """Push a due reminder/timer/calendar item and (if idle) announce it aloud."""
        self._use_profile()
        kind = item.get("kind", "reminder")
        title = {"timer": "Timer abgelaufen", "reminder": "Erinnerung", "calendar": "Termin"}.get(kind, "Hinweis")
        body = str(item.get("title") or "")
        await self.send({"type": "notification", "title": title, "body": body, "kind": kind, "item_id": item.get("id")})
        await self.manager.broadcast_admins({"type": "notification_sent", "device_id": self.conn.device_id, "kind": kind, "title": title, "body": body})
        if self.state != "idle" or (self.task is not None and not self.task.done()):
            return
        cfg_now = config.load_config()
        self.emotion_settings = self._load_emotion_settings(cfg_now)
        self.current_emotion = emotions.event_emotion(
            self.emotion_settings, "playful" if kind == "timer" else "sweet", cfg_now)
        self.turn_id += 1
        tid = self.turn_id
        self.turn_dir = config.MEDIA_DIR / f"notice_{int(time.time() * 1000)}_{uuid.uuid4().hex[:6]}"
        self.turn_dir.mkdir(parents=True, exist_ok=True)
        if kind == "timer":
            speech = f"Der Timer ist abgelaufen: {body}." if body and body.lower() != "timer" else "Dein Timer ist abgelaufen."
        elif kind == "calendar":
            speech = f"Kleine Erinnerung an deinen Termin: {body}."
        else:
            speech = f"Kleine Erinnerung: {body}."
        self.task = asyncio.create_task(self._run_wake_turn(tid, speech, is_wake=False))

    async def set_client_context(self, payload: dict) -> None:
        if not isinstance(payload, dict):
            return
        scene = str(payload.get("scene") or "studio").lower()
        try:
            allowed_scenes = jannik.allowed_scene_set()
        except Exception:
            allowed_scenes = frozenset(_SCENE_LABELS)
        if scene not in allowed_scenes:
            scene = "studio"
        shower = str(payload.get("shower") or "").lower()
        if shower not in ("", "run", "hair", "soap", "rinse"):
            shower = ""
        cylinder_mode = bool(payload.get("cylinder"))
        if cylinder_mode:
            scene = "studio"; shower = ""
        self.client_context = {"scene": scene, "shower": shower,
                               "hands_free": bool(payload.get("handsFree")),
                               "wake_auto": bool(payload.get("wakeAuto")),
                               "mic_enabled": bool(payload.get("micEnabled")),
                               "work_mode": bool(payload.get("workMode")),
                               "avatar": str(payload.get("avatar") or ""),
                               "cylinder": cylinder_mode,
                               "cylinder_live": bool(payload.get("cylinder_live", True)) if cylinder_mode else False,
                               "spontaneous": bool(payload.get("spontaneous")) if cylinder_mode else False}
        if payload.get("avatar"):
            self.living.set_avatar(str(payload.get("avatar")))

    # ------------------------------------------------------------------ Living Mode
    async def set_living(self, payload: dict) -> None:
        if not isinstance(payload, dict):
            await self.send({"type": "error", "code": "living_invalid", "message": "Ungültige Living-Mode-Anfrage"})
            return
        cfg = config.load_config()
        try:
            living_mod.apply_living_update(payload, cfg)
        except ValueError as exc:
            await self.send({"type": "error", "code": "living_invalid", "message": str(exc)})
            return
        if payload.get("avatar"):
            self.living.set_avatar(str(payload.get("avatar")))
        self.living.sync_from_config()
        if any(k in payload for k in ("duo_chat", "duo_chat_frequency", "companion", "mode")):
            self.cancel_duo("settings")
            self._duo_interval = 0.0
        if any(k in payload for k in ("social_life", "social_activity", "social_include_user", "companion", "mode")):
            self.cancel_social("settings")
            self._social_interval = 0.0
            self._social_plan_cache = None
            if not bool(living_mod.living_config(config.load_config()).get("social_life", True)):
                self._social_return_pending = None
        if not self.private_mode:
            await self.living.refresh_ha()
        await self.broadcast_living_state()
        await self.send_duo_state()
        await self.send_social_state()
        if self.living.mode == "living" and self.state == "idle":
            await self.maybe_living(force=bool(payload.get("mode") == "living" or payload.get("music")))

    async def on_living_manual(self, payload: dict) -> None:
        self.living.note_manual(activity=str(payload.get("activity") or "") or None)

    async def on_living_interaction(self, payload: dict) -> None:
        self.living.note_interaction()

    async def broadcast_living_state(self) -> None:
        for conn in list(self.manager.connections.values()):
            if conn.role not in ("device", "admin_test") or not conn.session:
                continue
            sess = conn.session
            sess.living.sync_from_config()
            try:
                await sess.send({"type": "living_state", **sess.living.snapshot()})
            except Exception:
                pass

    async def maybe_living(self, now: float | None = None, force: bool = False) -> bool:
        if (getattr(self, "client_context", None) or {}).get("cylinder"):
            return False
        self.living.sync_from_config()
        if self.living.mode != "living":
            return False
        t = float(now if now is not None else time.time())
        if self.private_mode:
            self.living.ha_context = {"enabled": False, "connected": False, "presence": "unknown",
                                      "dark": None, "light_on": None, "summary": "Privatmodus"}
        elif t - self._living_ha_at > 8.0:
            self._living_ha_at = t
            await self.living.refresh_ha()
        busy = self.state != "idle" or (self.task is not None and not self.task.done()) or self.proactive_inflight
        action = self.living.tick(t, busy=busy, private=self.private_mode, force=force)
        if not action:
            return False
        self.cancel_duo("activity")
        if self.private_mode:
            action["ha"] = dict(self.living.ha_context)
        if not action.get("companion"):
            comp = self.living.companion_action(action, t)
            if comp:
                action["companion"] = comp
        self._living_last_seq = int(action.get("seq") or 0)
        await self.send(action)
        await self.manager.broadcast_admins({"type": "living_action", "device_id": self.conn.device_id,
                                             "avatar": action.get("avatar"), "id": action.get("id"),
                                             "phase": action.get("phase"), "source": action.get("source"),
                                             "private": self.private_mode})
        return True

    async def maybe_proactive(self, now: float | None = None) -> bool:
        if (getattr(self, "client_context", None) or {}).get("cylinder"):
            return False
        """Proactively address the user when idle, based on persona, scene, time and memories."""
        if self.state != "idle" or self.proactive_inflight or (self.task is not None and not self.task.done()):
            return False
        cfg = config.load_config()
        if self.private_mode:
            return False
        _tq = float(now if now is not None else time.time())
        if _tq < float(getattr(self, "user_quiet_until", 0.0) or 0.0):
            return False
        if living_mod.living_config(cfg).get("chatter", True) and self.living.mode == "living" and _tq < float(getattr(self, "user_observe_until", 0.0) or 0.0):
            return False
        if self.living.mode == "living" and not living_mod.living_config(cfg).get("chatter", True):
            return False
        if self._duo_task is not None and not self._duo_task.done():
            return False
        if self._social_task is not None and not self._social_task.done():
            return False
        if getattr(self, "_social_return_pending", None):
            return False
        pc = cfg.get("proactive") or {}
        if not pc.get("enabled", True):
            return False
        t = float(now if now is not None else time.time())
        interval = max(10.0, min(3600.0, float(pc.get("interval_s", 180) or 180)))
        min_gap = max(5.0, min(600.0, float(pc.get("min_gap_s", 45) or 45)))
        if self.last_interaction and t - self.last_interaction < min_gap:
            return False
        anchor = self.last_proactive or (self.conn.connected_at + 4.0)
        if t - anchor < interval:
            return False
        self.proactive_inflight = True
        try:
            text = await _make_proactive_text(self, cfg)
            if not text:
                return False
            if self.state != "idle" or (self.task is not None and not self.task.done()):
                return False
            return await self._start_proactive_text(text, now)
        except Exception as exc:
            log.debug("proactive skipped: %s", exc)
            return False
        finally:
            self.proactive_inflight = False

    async def _run_wake_turn(self, tid: int, greet: str, is_wake: bool = True, proactive: bool = False) -> None:
        self._use_profile()
        if is_wake and not proactive:
            self.living.note_interaction()
        cfg = config.load_config()
        active_avatar = str(cfg.get("active_avatar") or "mateo")
        target_avatar = str(getattr(self, "response_avatar_id", "") or active_avatar)
        speaker_role = "companion" if target_avatar != active_avatar else "primary"
        try:
            speaker_name = str(config.persona_for(cfg, target_avatar).get("name") or target_avatar)
        except Exception:
            speaker_name = target_avatar
        state = {"chunks": 0, "total_duration": 0.0}
        try:
            extra_state = {"wake": True} if is_wake else ({"proactive": True} if proactive else {"notice": True})
            await self.set_state("speaking", turn_id=tid, **extra_state)
            self.last_interaction = time.time()
            _cw, _cwe = self._cylinder_voice(cfg)
            cached = tts.cached_greeting(greet, self.current_emotion) if (target_avatar == active_avatar and not _cw and not _cwe) else None
            if cached is None and target_avatar == active_avatar and not _cw and not _cwe:
                await tts.precompute_greeting(greet, self.current_emotion)
                cached = tts.cached_greeting(greet, self.current_emotion)
            if cached is not None:
                wav_path = Path(cached["wav"])
                rel = wav_path.relative_to(config.MEDIA_DIR).as_posix()
                signed = security.sign_media(rel, ttl=7200)
                cached["audio"] = None
                wmode = self.conn.effective_mode()
                payload = {
                    "type": "speak_chunk", "turn_id": tid, "index": 0, "text": cached["text"],
                    "speaker": speaker_role, "speaker_avatar": target_avatar, "speaker_name": speaker_name,
                    "audio": signed["url"], "timeline": cached["timeline"], "video": None,
                    "mode": wmode, "duration": cached["duration"],
                    "sample_rate": cached["sampleRate"], "emotion": emotions.payload(self.current_emotion),
                    "lesson": None, "tts_ms": 0, "spans": cached.get("spans"),
                }
                if wmode == "client":
                    try:
                        payload["audio_b64"] = base64.b64encode(wav_path.read_bytes()).decode("ascii")
                    except Exception:
                        pass
                state["total_duration"] = state.get("total_duration", 0.0) + float(cached["duration"])
                state["chunks"] = 1
                await self.send(payload)
                await self.manager.broadcast_admins({
                    "type": "admin_speak_chunk", "device_id": self.conn.device_id, "name": self.conn.name,
                    "turn_id": tid, "index": 0, "text": cached["text"], "mode": wmode,
                    "video": False, "video_encoder": None, "tts_ms": 0, "server_video_ms": 0,
                    "duration": cached["duration"], "emotion": payload.get("emotion"),
                })
                ok = True
            else:
                ok = await self._emit_chunk(tid, 0, greet, state, lesson=None)
            if tid != self.turn_id:
                return
            if ok and not self.private_mode:
                conv = db.active_conversation()
                db.add_message(conv["id"], "assistant", greet, {"turn_id": tid, **({"wake": True} if is_wake else ({"proactive": True} if proactive else {"notice": True})), "tts": True})
            done_payload = {"type": "turn_done", "turn_id": tid, "chunks": state["chunks"], "total_duration": round(state["total_duration"], 2)}
            if is_wake:
                done_payload["wake"] = True
            if proactive:
                done_payload["proactive"] = True
            await self.send(done_payload)
            if self._idle_handle:
                self._idle_handle.cancel()
            loop = asyncio.get_running_loop()

            def _idle():
                if self.turn_id == tid and self.state == "speaking":
                    self.state = "idle"
                    asyncio.create_task(self.send({"type": "state", "state": "idle", "mode": self.conn.effective_mode(), "emotion": emotions.payload(self.current_emotion)}))

            self._idle_handle = loop.call_later(max(4.0, state["total_duration"] + 3.0), _idle)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            log.exception("wake turn failed: %s", exc)
            if tid == self.turn_id:
                await self.send({"type": "error", "code": "wake_failed", "message": "Begrüßung fehlgeschlagen."})
                await self.set_state("idle")

    async def on_user_text(self, text: str, source: str = "text", image: str | None = None) -> None:
        self._use_profile()
        self.cancel_duo("user")
        text = clean_for_llm(text)
        if not text and not image:
            log.warning("USER_TEXT empty ignored device=%s source=%s", self.conn.device_id, source)
            return
        log.info("USER_TEXT device=%s source=%s len=%d state=%s turn=%s", self.conn.device_id, source, len(text), self.state, self.turn_id)
        if self.task is not None and not self.task.done():
            self.turn_id += 1
            self.task.cancel()
            await self.send({"type": "interrupted", "reason": "barge_in", "turn_id": self.turn_id})
        if self._idle_handle:
            self._idle_handle.cancel(); self._idle_handle = None
        self.last_interaction = time.time()
        self.living.note_interaction(self.last_interaction)
        self.cancel_social("user")
        cfg_now = config.load_config()
        with contextlib.suppress(Exception):
            social.note_user_present(self, cfg_now, now=self.last_interaction)
        self.emotion_settings = self._load_emotion_settings(cfg_now)
        active_avatar = str(cfg_now.get("active_avatar") or "mateo")
        lc_now = living_mod.living_config(cfg_now)
        addressed, _cleaned = duo.detect_addressed_avatar(text, cfg_now, lc_now.get("companion") or "")
        target_avatar = self._cylinder_avatar(cfg_now) or addressed or active_avatar
        if self._cylinder_avatar(cfg_now):
            addressed = target_avatar
        _intent = social.classify_user_message(text)
        _now_t = time.time()
        if _intent == "quiet":
            self.user_quiet_until = _now_t + 150.0
            self.user_observe_until = 0.0
            self.user_presence_mode = "quiet"
            self.cancel_duo("quiet")
            self.cancel_social("quiet")
        elif _intent == "observe":
            self.user_observe_until = _now_t + 240.0
            self.user_quiet_until = 0.0
            self.user_presence_mode = "observe"
        else:
            self.user_observe_until = 0.0
            self.user_presence_mode = "addressed" if addressed else "present"
        self.turn_avatar_id = target_avatar
        self.response_avatar_id = target_avatar
        self._addressed_avatar = addressed or ""
        _cyl_av = self._cylinder_avatar(cfg_now)
        if text and not _cyl_av:
            duo.note_user_message(self, cfg_now, text, addressed_avatar=target_avatar, now=self.last_interaction)
            self._duo_resume_at = max(self._duo_resume_at, time.time() + 22.0)
            with contextlib.suppress(Exception):
                asyncio.create_task(self.send_duo_state())
        if _cyl_av:
            if text:
                self.current_emotion, _ = emotions.resolve_turn_emotion(text, self.current_emotion, self.emotion_settings, cfg=cfg_now)
        elif target_avatar != active_avatar:
            ms = duo.load_mood(target_avatar, cfg_now, persist=not self.private_mode, runtime=self._duo_runtime)
            mood_id = str(ms.get("mood") or "happy")
            if mood_id in emotions.EMOTIONS:
                self.current_emotion = mood_id
        elif text:
            self.current_emotion, _ = emotions.resolve_turn_emotion(text, self.current_emotion, self.emotion_settings, cfg=cfg_now)
        else:
            self.current_emotion = emotions.initial_emotion(self.emotion_settings, cfg_now) if not self.emotion_settings.get("enabled", True) else self.current_emotion
        self.turn_id += 1
        tid = self.turn_id
        self.task = asyncio.create_task(self._run_turn(tid, text, source, image))

    async def on_playback_done(self, turn_id: int | None = None) -> None:
        if turn_id is not None and turn_id != self.turn_id:
            return
        if self.state == "speaking":
            if self._idle_handle:
                self._idle_handle.cancel(); self._idle_handle = None
            await self.set_state("idle")

    # ------------------------------------------------------------------ prompt & LLM
    async def _build_messages(self, user_text: str, history: list[dict], lesson: dict | None = None, use_memory: bool = True) -> list[dict]:
        """Build the chat prompt.

        The system message is byte-identical across turns so LM Studio's MLX prompt cache can reuse the whole
        conversation prefix (worth 1.5-4 s TTFT); volatile context (time, emotion, memories, lesson, last reply)
        is prepended to the *current* user message and persisted as meta["model_text"] so the next turn's history
        matches what was actually sent.
        """
        cfg = config.load_config()
        llm_cfg = cfg.get("llm") or {}
        external = _is_external_llm(cfg)
        rich_prompt = use_rich_prompt(cfg)
        settings = self._load_emotion_settings(cfg)
        self.emotion_settings = settings
        target_avatar = str(getattr(self, "response_avatar_id", "") or cfg.get("active_avatar") or "mateo")
        active_avatar = str(cfg.get("active_avatar") or "mateo")
        system_text = build_static_system_prompt(cfg, use_memory=use_memory, memory_query=user_text if rich_prompt else "",
                                                  emotion_settings=settings, avatar=target_avatar)
        if target_avatar != active_avatar:
            try:
                tname = str(config.persona_for(cfg, target_avatar).get("name") or target_avatar)
                system_text += f"\n\nDu bist {tname} und sprichst direkt mit dem Nutzer; bleibe in deiner eigenen Persönlichkeit."
            except Exception:
                pass
        try:
            if target_avatar != active_avatar:
                ctx_addressed = f"Der Nutzer spricht {config.persona_for(cfg, target_avatar).get('name') or target_avatar} direkt an."
            else:
                ctx_addressed = ""
        except Exception:
            ctx_addressed = ""

        target_lang = _resolve_turn_language(self, user_text, lesson=lesson, cfg=cfg)
        ctx: list[str] = []
        if ctx_addressed:
            ctx.append(ctx_addressed)
        # Central simulation state is authoritative for every answer.  It lives
        # in the system message so the compact volatile user suffix keeps its
        # established format/caching semantics.
        if (getattr(self, "client_context", None) or {}).get("cylinder"):
            system_text += ("\n\nZylindermodus: Du stehst allein auf einer ruhigen Bühne vor dem Nutzer. "
                            "Erfinde keine Wohnung, keine Räume, keine Möbel und keine Mitbewohner; "
                            "sprich nur über dich, den Nutzer und das Gespräch.")
        else:
            try:
                world_ctx = world_state.build_world_state(self, cfg, target_avatar=target_avatar)
                world_block = world_state.prompt_block(world_ctx)
                if world_block:
                    system_text += "\n\n" + world_block
            except Exception as exc:
                log.debug("world state unavailable: %s", exc)
        compact_ctx = bool(llm_cfg.get("context_compact", True)) and not external
        emo_enabled = bool(settings.get("enabled", True))
        if compact_ctx:
            # Keep the dynamic suffix minimal: on the CPU-only Windows host every new prompt token costs
            # ~80-110 ms of prefill. The static system prompt carries the persona and per-profile affection
            # guidance; dynamic markers add the active tone, time-sensitive questions and lesson blocks.
            emo_id = self.current_emotion or "calm"
            if emo_enabled and emo_id != "calm":
                emo = emotions.EMOTIONS.get(emo_id, emotions.EMOTIONS["calm"])
                ctx.append(f"Ton: {emo['label']}")
            if user_text and _TIME_QUERY_RE.search(user_text):
                ctx.append(f"Heute: {_now_label()}")
            av_key = target_avatar
            if av_key != "mateo":
                ap_c = (cfg.get("avatar_personas") or {}).get(av_key) or {}
                bits_c = []
                if ap_c.get("speech_style"):
                    bits_c.append(str(ap_c["speech_style"])[:70])
                if ap_c.get("likes"):
                    bits_c.append("mag " + str(ap_c["likes"])[:60])
                if ap_c.get("flirt_style"):
                    bits_c.append("Flirt: " + str(ap_c["flirt_style"])[:60])
                if bits_c:
                    ctx.append("Avatar: " + "; ".join(bits_c))
            if user_text and re.search(r"fl(ü|ue)ster|lach|witz|beton|ausdruck|gef(ü|ue)hl|sinnlich", user_text, re.I):
                ctx.append("Ausdruck sparsam: [[laugh]] [[whisper]]..[[/whisper]] [[emphasis]]..[[/emphasis]]")
            if use_memory and not getattr(self, "private_mode", False) and user_text:
                try:
                    _cur = (getattr(self, "living", None).current if getattr(self, "living", None) is not None else None) or {}
                    _scene = str((getattr(self, "client_context", None) or {}).get("scene") or (getattr(self, "living", None).snapshot().get("current") or {}).get("scene") or "")
                    _mw = config.load_config()
                    _comp = str(living_mod.living_config(_mw).get("companion") or "")
                    _mblock = memory.context_for_turn(user_text, _mw, avatar=target_avatar, companion=_comp,
                                                      scene=_scene, activity=str(_cur.get("name") or _cur.get("id") or ""))
                    if _mblock:
                        ctx.append(_mblock.replace("\n", " | ")[:520])
                except Exception:
                    pass
        else:
            ctx.append(_now_label())
            if emo_enabled:
                emo = emotions.EMOTIONS.get(self.current_emotion, emotions.EMOTIONS["calm"])
                # Keep the first sentence of the emotion hint: it carries the tone; the trailing elaboration cost
                # 10-20 extra prompt tokens per turn (several seconds of prefill on CPU-only Windows hosts).
                hint = re.split(r"(?<=[.!?])\s+", str(emo.get("hint") or "").strip(), maxsplit=1)[0][:110]
                ctx.append(f"Stimmung: {emo['label']} ({self.current_emotion}) – {hint}")
            recent_own = []
            for m in history:
                if m.get("role") != "assistant" or not m.get("content"):
                    continue
                meta = m.get("meta") if isinstance(m.get("meta"), dict) else {}
                if meta.get("wake") or meta.get("greeting"):
                    continue
                own_text = str(m.get("content") or "").strip()
                if not own_text:
                    continue
                try:
                    own_is_es = bool(tts._is_spanish(own_text))
                except Exception:
                    own_is_es = False
                # Do not quote an answer from the other language (e.g. a Spanish turn before a German
                # translation request) – that would prime code-mixing into the next reply.
                if (target_lang == "es") != own_is_es:
                    continue
                recent_own.append(own_text)
            if recent_own:
                last_own = recent_own[-1][:50]
                ctx.append(f"Letzte Antwort nicht wiederholen: „{last_own}“")
        recent = []
        for m in history[-6:]:
            if m.get("role") in ("user", "assistant"):
                meta = m.get("meta") if isinstance(m.get("meta"), dict) else {}
                if m.get("role") == "assistant" and (meta.get("wake") or meta.get("greeting")):
                    continue
                recent.append(str(m.get("content") or ""))
        try:
            has_foreign = any(t and (tts._is_spanish(t) or _looks_english(t)) for t in recent)
        except Exception:
            has_foreign = False
        explicit_lang = _explicit_language_switch(user_text)
        lang_directive = ""
        if not (lesson and lesson.get("item")):
            if not compact_ctx:
                if target_lang == "es":
                    lang_directive = (
                        "Antworte auf Spanisch (Spanien). Antworte jetzt ausschließlich auf europäischem Spanisch – "
                        "kein Deutsch und keine deutschen Wörter, außer der Nutzer verlangt ausdrücklich eine deutsche Erklärung oder Übersetzung."
                    )
                else:
                    lang_directive = (
                        "Antworte auf Deutsch. Antworte jetzt ausschließlich auf Deutsch – keine spanischen Wörter, Kosenamen, "
                        "Ausrufe oder Begrüßungen, außer der Nutzer verlangt ausdrücklich ein spanisches Beispiel, eine Übersetzung oder eine Spanischübung."
                    )
            else:
                if target_lang == "es":
                    lang_directive = "Antworte auf Spanisch (Spanien)."
                elif explicit_lang == "de" or has_foreign or _looks_english(user_text):
                    lang_directive = "Antworte auf Deutsch."
        if lesson:
            ctx.append(spanish.lesson_prompt(lesson, compact=compact_ctx))
        try:
            ha_block = await home_assistant.context_for_query(user_text)
            if ha_block:
                ctx.append(ha_block)
        except Exception:
            pass
        if lang_directive:
            ctx.append(lang_directive)
        try:
            prefs = db.get_profile_data("preferences", {}) or {}
            if isinstance(prefs, dict):
                pbits = []
                for label, key in (("mag", "likes"), ("mag nicht", "dislikes"), ("wichtig", "notes")):
                    val = str(prefs.get(key) or "").strip()
                    if val:
                        pbits.append(f"{label}: {val[:140]}")
                if pbits:
                    ctx.append("Vorlieben des Nutzers – " + "; ".join(pbits))
        except Exception:
            pass
        body_text = user_text or "[Bild gesendet]"
        if compact_ctx:
            header = " | ".join(x for x in ctx if x)
            if not header:
                model_user_text = body_text
            elif len(header) <= 28:
                model_user_text = f"[{header}]\n" + body_text
            else:
                model_user_text = f"[Nicht vorlesen: {header}]\n\n" + body_text
        else:
            context_header = "[Kontext, nicht vorlesen: " + " | ".join(x for x in ctx if x) + "]"
            model_user_text = context_header + "\n\n" + body_text

        messages = [{"role": "system", "content": system_text}]
        for m in history:
            if m["role"] not in ("user", "assistant"):
                continue
            meta = m.get("meta") if isinstance(m.get("meta"), dict) else {}
            if m["role"] == "assistant" and (meta.get("wake") or meta.get("greeting")):
                # The wake greeting is a pre-recorded, generic TTS message and not part of the LLM dialogue.
                continue
            if m["role"] == "user":
                content = meta.get("model_text") or m.get("model_text") or m["content"]
            else:
                content = m["content"]
            messages.append({"role": m["role"], "content": content})
        messages.append({"role": "user", "content": model_user_text})
        return messages

    async def _answer_from_image(self, image_b64: str, prompt: str) -> str:
        cfg = config.load_config()
        v = cfg["vision"]
        if not v.get("enabled"):
            return "Die Bildanalyse ist momentan deaktiviert. Du kannst sie im Adminbereich unter KI-Modelle einschalten, wenn du möchtest."
        if "," in image_b64[:80]:
            image_b64 = image_b64.split(",", 1)[1]
        data_url = "data:image/jpeg;base64," + image_b64
        p = cfg["personality"]
        messages = [
            {"role": "system", "content": f"Du bist {p['name']}, ein warmer deutscher Gesprächspartner. Beschreibe das Bild kurz, hilfreich und auf Deutsch in ein bis drei Sätzen, ohne Markdown."},
            {"role": "user", "content": [
                {"type": "text", "text": prompt or "Was siehst du auf diesem Bild? Beschreibe es kurz auf Deutsch."},
                {"type": "image_url", "image_url": {"url": data_url}},
            ]},
        ]
        try:
            text = await llm_client.complete_chat(
                messages, temperature=0.4, max_tokens=220,
                cfg_override={"base_url": v.get("base_url") or cfg["llm"]["base_url"], "model": v.get("model"), "api_key": v.get("api_key") or cfg["llm"].get("api_key", ""), "timeout": 60},
                timeout=70,
            )
            text = sanitize_for_speech(text)
            return text or "Ich konnte auf dem Bild gerade nichts Genaueres erkennen."
        except Exception as exc:
            log.warning("vision error: %s", exc)
            return "Ich konnte das Bild gerade nicht analysieren. Ist das Bildmodell im Adminbereich erreichbar?"

    # ------------------------------------------------------------------ turn execution
    async def _produce(self, tid: int, messages: list[dict], queue: asyncio.Queue, result: dict, lang_de: bool = False, max_sentences: int = 3,
                       question: str = "", world: dict | None = None) -> None:
        buf = ""
        first = True
        parts: list[str] = []
        spoken_chunks: list[str] = []
        spoken_sentences = 0
        spoken_chars = 0
        limit_hit = False
        prev_chunk_len: int | None = None
        strip_lead = bool(lang_de)
        lead_done = not strip_lead
        stripped_greeting = False
        _sent_re = re.compile(r"[.!?…]+[\"“”')\]]*(?:\s|$)")
        _rep_re = re.compile(r"\b([A-Za-zÄÖÜäöüß]+)(?:\s+\1\b){2,}", re.I)
        try:
            try:
                streaming_tts = self.conn.effective_mode() == "client" and ((getattr(self, "response_avatar_id", "") or config.load_config().get("active_avatar") or "mateo") == (config.load_config().get("active_avatar") or "mateo") and tts._qwen_enabled(config.load_config()))
            except Exception:
                streaming_tts = False
            _first_delta = False
            gen = llm_client.stream_chat(messages)
            try:
                async for delta in gen:
                    if tid != self.turn_id:
                        return
                    if not delta:
                        continue
                    delta = _UNICODE_SPACES_RE.sub(" ", str(delta))
                    if not _first_delta:
                        _first_delta = True
                        _timing("turn=%s first_llm_delta at %.2fs", tid, time.perf_counter() - getattr(self, "_turn_t0", time.perf_counter()))
                    parts.append(delta)
                    buf += delta
                    if not lead_done:
                        lead = buf.lstrip(" \t\r\n")
                        if not lead:
                            buf = lead
                            continue
                        if stripped_greeting and lead.startswith("¿"):
                            mq = re.match(r"^¿[^?]{1,70}\?\s*", lead)
                            if mq:
                                buf = lead[mq.end():]
                                lead_done = True
                            elif len(lead) >= 90:
                                buf = lead
                                lead_done = True
                        elif lead.startswith("¡"):
                            mg = re.match(r"^¡\s*(?:hola|buenos|buenas|qué\s+tal)\b[^!?]{0,60}[!?]\s*(?:¿[^?]{1,70}\?\s*)?", lead, re.I)
                            if mg:
                                stripped_greeting = True
                                buf = lead[mg.end():]
                                if buf:
                                    lead_done = True
                            elif re.search(r"[!?]", lead):
                                buf = lead
                                lead_done = True
                        else:
                            buf = lead
                            lead_done = True
                        if not buf:
                            continue
                    while not limit_hit:
                        cp = cut_point(buf, first, streaming=streaming_tts, prev_len=prev_chunk_len)
                        if cp is None:
                            break
                        chunk, buf = buf[:cp].strip(), buf[cp:].lstrip()
                        prev_chunk_len = len(chunk)
                        pieces = [chunk]
                        if streaming_tts:
                            # Coalesced chunks may span multiple sentences in different languages (e.g. German reply
                            # ending in a Spanish sentence). Streaming Qwen synthesis supports one language per request,
                            # so split at span boundaries BEFORE synthesis instead of falling back to slow full synthesis.
                            spans = tts.split_language_spans(chunk)
                            if len(spans) > 1:
                                pieces = [sp["text"].strip() for sp in spans if sp["text"].strip()]
                        for piece in pieces:
                            rep = _rep_re.search(piece)
                            if rep:
                                # Kleine Modelle neigen bei CPU-Sampling zu Wort-Schleifen ("leider leider leider"):
                                # Antwort an der ersten Wiederholung sauber beenden statt 10+ s Loop zu sprechen.
                                cut = piece[:rep.start()].strip()
                                if cut and sanitize_for_speech(cut):
                                    await queue.put(("chunk", cut))
                                    spoken_chunks.append(cut)
                                limit_hit = True
                                break
                            out_piece = piece
                            piece_sents = list(_sent_re.finditer(out_piece))
                            remaining_sents = max_sentences - spoken_sentences
                            sentence_trimmed = False
                            if remaining_sents > 0 and len(piece_sents) >= remaining_sents:
                                end = piece_sents[remaining_sents - 1].end()
                                tail = out_piece[end:].strip()
                                if tail:
                                    out_piece = out_piece[:end].strip()
                                    sentence_trimmed = True
                                piece_sents = piece_sents[:remaining_sents]
                            if sanitize_for_speech(out_piece):
                                # Ordinary replies must also match the apartment state (no invented
                                # rooms/residents).  Validate before emitting speech; on contradiction
                                # replace a not-yet-spoken answer or stop cleanly mid-stream.
                                if question and world is not None:
                                    probe = " ".join(spoken_chunks + [out_piece])
                                    if not world_state.validate_answer(probe, question, world)["ok"]:
                                        result["world_violation"] = True
                                        if not spoken_chunks:
                                            lang = "es" if getattr(self, "response_lang", "de") == "es" else "de"
                                            fixed = world_state.factual_answer(question, world, lang=lang)
                                            await queue.put(("chunk", fixed))
                                            spoken_chunks.append(fixed)
                                            result["text"] = fixed
                                        else:
                                            result["text"] = " ".join(spoken_chunks)
                                        limit_hit = True
                                        buf = ""
                                        break
                                await queue.put(("chunk", out_piece))
                                spoken_chunks.append(out_piece)
                                spoken_sentences += len(piece_sents)
                                spoken_chars += len(out_piece)
                                ends_sentence = bool(re.search(r"[.!?…][\"“”')\]]*$", out_piece.strip()))
                                if (spoken_sentences >= max_sentences or sentence_trimmed
                                        or (spoken_chars >= 210 and ends_sentence) or spoken_chars >= 280):
                                    limit_hit = True
                                    break
                        if limit_hit:
                            buf = ""
                            break
                        first = False
                    if limit_hit:
                        break
            finally:
                try:
                    await gen.aclose()
                except Exception:
                    pass
            if not limit_hit and buf.strip() and sanitize_for_speech(buf):
                await queue.put(("chunk", buf.strip()))
                spoken_chunks.append(buf.strip())
            full = " ".join(spoken_chunks).strip() if limit_hit else "".join(parts).strip()
            if strip_lead:
                full = re.sub(r"^¡\s*(?:hola|buenos|buenas|qué\s+tal)\b[^!?]{0,60}[!?]\s*(?:¿[^?]{1,70}\?\s*)?", "", full, count=1, flags=re.I).strip()
            result["text"] = full
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            log.warning("LLM stream failed: %s", exc)
            result["error"] = str(exc)
            await queue.put(("error", str(exc)))
        finally:
            await queue.put(("end", None))

    async def _emit_chunk(self, tid: int, idx: int, chunk: str, state: dict | None = None, lesson: dict | None = None, syn_override: dict | None = None) -> bool:
        if tid != self.turn_id:
            return False
        cfg = config.load_config()
        assert self.turn_dir is not None
        wav = self.turn_dir / f"{idx}.wav"
        t_start = time.perf_counter()
        _timing("turn=%s chunk=%s emit_start at %.2fs text=%r", tid, idx, t_start - getattr(self, "_turn_t0", t_start), chunk[:40])
        if syn_override is not None:
            syn = dict(syn_override)
            wav = Path(syn["wav"])
        else:
            try:
                # Pure Spanish replies keep the Spanish voice for every chunk, including short trailing ones
                # with few language cues. Deliberate Spanish lessons/translation examples stay bilingual and
                # are split by language spans below.
                force_lang = "es" if (getattr(self, "response_lang", "de") == "es"
                                      and not (lesson and lesson.get("item"))) else None
                _cv, _cve = self._cylinder_voice(cfg)
                if _cv or _cve:
                    syn = await tts.synthesize(chunk, wav, emotion=self.current_emotion, force_language=force_lang,
                                               avatar=getattr(self, "response_avatar_id", "") or None,
                                               voice=_cv, voice_es=_cve)
                else:
                    syn = await tts.synthesize(chunk, wav, emotion=self.current_emotion, force_language=force_lang,
                                               avatar=getattr(self, "response_avatar_id", "") or None)
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                log.warning("TTS failed: %s", exc)
                await self.send({"type": "error", "code": "tts_failed", "message": "Die Sprachausgabe ist fehlgeschlagen."})
                return False
        if tid != self.turn_id:
            return False
        t_tts = time.perf_counter()
        wire_idx = int(state.get("chunks", idx)) if state is not None else idx
        rel_wav = wav.relative_to(config.MEDIA_DIR).as_posix()
        signed_audio = security.sign_media(rel_wav, ttl=7200)
        mode = self.conn.effective_mode()
        lesson_summary = None
        if lesson and lesson.get("item"):
            it = lesson["item"]
            lesson_summary = {"mode": lesson.get("mode", "teach"), "item": {"id": it.get("id"), "spanish": it.get("spanish"), "german": it.get("german"), "example_es": it.get("example_es"), "example_de": it.get("example_de"), "topic": it.get("topic"), "level": it.get("level")}}
        active_avatar = str(cfg.get("active_avatar") or "mateo")
        speaker_avatar = str(getattr(self, "response_avatar_id", "") or active_avatar)
        speaker_role = "companion" if speaker_avatar != active_avatar else "primary"
        try:
            speaker_name = str(config.persona_for(cfg, speaker_avatar).get("name") or speaker_avatar)
        except Exception:
            speaker_name = speaker_avatar
        payload = {
            "type": "speak_chunk",
            "turn_id": tid,
            "index": wire_idx,
            "speaker": speaker_role,
            "speaker_avatar": speaker_avatar,
            "speaker_name": speaker_name,
            "text": syn["text"],
            "audio": signed_audio["url"],
            "timeline": syn["timeline"],
            "video": None,
            "mode": mode,
            "duration": syn["duration"],
            "sample_rate": syn["sampleRate"],
            "emotion": emotions.payload(self.current_emotion),
            "lesson": lesson_summary,
            "tts_ms": syn.get("tts_ms"),
            "spans": syn.get("spans"),
        }
        video_ms = 0.0
        if mode == "server" and cfg["server_video"].get("enabled", True):
            persp = getattr(self.conn, "perspective", "face") or "face"
            payload["perspective"] = persp
            mp4 = self.turn_dir / f"{idx}.mp4"
            try:
                vres = await video.rig_renderer.render_mp4(wav, syn["timeline"], mp4, size=int(cfg["server_video"].get("size", 1024)), fps=int(cfg["server_video"].get("fps", 25)), bitrate=cfg["server_video"].get("bitrate", "2400k"), perspective=persp)
                if tid != self.turn_id:
                    return False
                rel_mp4 = mp4.relative_to(config.MEDIA_DIR).as_posix()
                payload["video"] = security.sign_media(rel_mp4, ttl=7200)["url"]
                payload["video_encoder"] = vres.get("encoder")
                payload["video_width"] = vres.get("width")
                payload["video_height"] = vres.get("height")
                payload["render_ms"] = round(vres.get("elapsed", 0) * 1000)
                video_ms = time.perf_counter() - t_tts
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                log.warning("server video render failed, falling back to client rig: %s", exc)
                payload["mode"] = "client"
                payload["video_fallback"] = True
        if payload.get("mode") == "client" and not payload.get("audio_b64"):
            # Inline PCM lets the client start playback without an extra HTTPS round trip (also on video fallback).
            try:
                wav_path = Path(syn["wav"])
                if wav_path.exists() and wav_path.stat().st_size <= 900_000:
                    payload["audio_b64"] = base64.b64encode(wav_path.read_bytes()).decode("ascii")
            except Exception:
                pass
        payload["tts_ms"] = round((t_tts - t_start) * 1000)
        payload["server_video_ms"] = round(video_ms * 1000)
        _timing("turn=%s chunk=%s ready at %.2fs (tts=%sms render=%sms)", tid, idx, time.perf_counter() - getattr(self, "_turn_t0", t_start), payload.get("tts_ms"), payload.get("server_video_ms"))
        if state is not None:
            state["total_duration"] = state.get("total_duration", 0.0) + float(syn["duration"])
            state["chunks"] = wire_idx + 1
        await self.send(payload)
        await self.manager.broadcast_admins({
            "type": "admin_speak_chunk", "device_id": self.conn.device_id, "name": self.conn.name,
            "turn_id": tid, "index": idx, "text": syn["text"], "mode": payload["mode"],
            "video": bool(payload.get("video")), "video_encoder": payload.get("video_encoder"),
            "tts_ms": payload["tts_ms"], "server_video_ms": payload["server_video_ms"], "duration": syn["duration"],
            "emotion": payload.get("emotion"),
        })
        return True

    async def _emit_chunk_streaming(self, tid: int, idx: int, chunk: str, state: dict, lesson: dict | None = None) -> bool:
        """Stream the first phrase as incremental WAV parts (Qwen streaming TTS, client mode only).

        Returns True if at least one part was sent, False if streaming was unsupported or failed before
        anything was emitted (caller then falls back to the classic full-chunk synthesis).
        """
        if tid != self.turn_id:
            return False
        cfg = config.load_config()
        assert self.turn_dir is not None
        wav = self.turn_dir / f"{idx}.wav"
        t_start = time.perf_counter()
        _timing("turn=%s chunk=%s stream_start at %.2fs text=%r", tid, idx, t_start - getattr(self, "_turn_t0", t_start), chunk[:40])
        lesson_summary = None
        if lesson and lesson.get("item"):
            it = lesson["item"]
            lesson_summary = {"mode": lesson.get("mode", "teach"), "item": {"id": it.get("id"), "spanish": it.get("spanish"), "german": it.get("german"), "example_es": it.get("example_es"), "example_de": it.get("example_de"), "topic": it.get("topic"), "level": it.get("level")}}
        emitted = 0
        part_no = 0
        gen = None
        try:
            try:
                force_lang = "es" if (getattr(self, "response_lang", "de") == "es"
                                      and not (lesson and lesson.get("item"))) else None
                gen = tts.synthesize_streaming(chunk, wav, emotion=self.current_emotion, force_language=force_lang)
            except Exception:
                gen = None
            if gen is None:
                return False
            async for part in gen:
                if tid != self.turn_id:
                    return True
                part_wav = Path(part["wav"])
                rel_wav = part_wav.relative_to(config.MEDIA_DIR).as_posix()
                signed = security.sign_media(rel_wav, ttl=7200)
                wire_idx = int(state.get("chunks", idx))
                _av = str(getattr(self, "response_avatar_id", "") or cfg.get("active_avatar") or "mateo")
                _act = str(cfg.get("active_avatar") or "mateo")
                payload = {
                    "type": "speak_chunk", "turn_id": tid, "index": wire_idx,
                    "speaker": "companion" if _av != _act else "primary", "speaker_avatar": _av,
                    "text": chunk if part_no == 0 else "",
                    "audio": signed["url"], "timeline": part["timeline"], "video": None,
                    "mode": "client", "duration": part["duration"], "sample_rate": part["sampleRate"],
                    "emotion": emotions.payload(self.current_emotion), "lesson": lesson_summary,
                    "tts_ms": part.get("tts_ms") or 0, "spans": part.get("spans"),
                    "streaming": True, "part": part_no, "final": bool(part.get("final")),
                }
                try:
                    if part_wav.exists() and part_wav.stat().st_size <= 1_200_000:
                        payload["audio_b64"] = base64.b64encode(part_wav.read_bytes()).decode("ascii")
                except Exception:
                    pass
                state["total_duration"] = state.get("total_duration", 0.0) + float(part["duration"])
                state["chunks"] = wire_idx + 1
                await self.send(payload)
                if part_no == 0:
                    _timing("turn=%s chunk=%s stream_first at %.2fs (tts=%sms dur=%.2fs)", tid, idx, time.perf_counter() - getattr(self, "_turn_t0", t_start), payload.get("tts_ms"), part["duration"])
                    await self.manager.broadcast_admins({
                        "type": "admin_speak_chunk", "device_id": self.conn.device_id, "name": self.conn.name,
                        "turn_id": tid, "index": wire_idx, "text": chunk, "mode": "client",
                        "video": False, "video_encoder": None, "tts_ms": payload.get("tts_ms"),
                        "server_video_ms": 0, "duration": part["duration"], "emotion": payload.get("emotion"),
                    })
                    if self.state != "speaking":
                        await self.set_state("speaking", turn_id=tid)
                emitted += 1
                part_no += 1
            if emitted == 0:
                return False
            _timing("turn=%s chunk=%s stream_done at %.2fs parts=%s", tid, idx, time.perf_counter() - getattr(self, "_turn_t0", t_start), emitted)
            return True
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            log.warning("streaming TTS failed (emitted=%s): %s", emitted, exc)
            return emitted > 0
        finally:
            if gen is not None:
                try:
                    await gen.aclose()
                except Exception:
                    pass

    async def _run_turn(self, tid: int, text: str, source: str, image: str | None) -> None:
        self._use_profile()
        cfg = config.load_config()
        _cav = self._cylinder_avatar(cfg)
        if _cav:
            self.response_avatar_id = _cav
            self.turn_avatar_id = _cav
        if not getattr(self, "response_avatar_id", ""):
            self.response_avatar_id = str(getattr(self, "turn_avatar_id", "") or cfg.get("active_avatar") or "mateo")
        conv = db.active_conversation()
        llm_cfg = cfg.get("llm") or {}
        rich_ctx = (not bool(llm_cfg.get("context_compact", True))) or _is_external_llm(cfg)
        history_limit = int(cfg["memory"].get("context_messages", 14))
        if rich_ctx:
            history_limit = max(history_limit, 12)
        if self.private_mode:
            history = [dict(m) for m in self.private_history[-history_limit:]]
        else:
            if self._hist_conv_id != conv["id"]:
                self._hist_conv_id = conv["id"]
                self._hist_anchor_id = 0
            all_msgs = db.get_messages(conv["id"], limit=120, ascending=True)
            msgs = [m for m in all_msgs if m["id"] > self._hist_anchor_id] if self._hist_anchor_id else list(all_msgs)
            max_msgs, hist_max_chars = history_window_limits(cfg, rich=rich_ctx)

            def _hist_chars(items: list[dict]) -> int:
                tot = 0
                for m in items:
                    if m.get("role") == "user":
                        meta = m.get("meta") if isinstance(m.get("meta"), dict) else {}
                        tot += len(str(meta.get("model_text") or m.get("content") or ""))
                    else:
                        tot += len(str(m.get("content") or ""))
                return tot

            # Append-only conversation block keeps Ollama/LM Studio prompt cache hot turn after turn. When the
            # block grows beyond budget, start a new cache epoch with the newest coherent suffix (never an empty
            # amnestic turn): the static prefix stays cached and the model always sees the latest exchange.
            if len(msgs) > max_msgs or _hist_chars(msgs) > hist_max_chars:
                kept = trim_history_window(msgs, max_msgs, hist_max_chars, keep_ratio=0.58 if rich_ctx else 0.35)
                if kept and kept[0].get("id") is not None:
                    first_id = kept[0]["id"]
                    prev_ids = [m["id"] for m in all_msgs if m["id"] < first_id]
                    self._hist_anchor_id = max(prev_ids) if prev_ids else max(0, first_id - 1)
                    msgs = kept
                else:
                    self._hist_anchor_id = msgs[-1]["id"] if msgs else 0
                    msgs = []
            history = msgs
        self.turn_dir = config.MEDIA_DIR / f"turn_{int(time.time() * 1000)}_{uuid.uuid4().hex[:6]}"
        self.turn_dir.mkdir(parents=True, exist_ok=True)
        started = time.perf_counter()
        self._turn_t0 = started
        state = {"chunks": 0, "total_duration": 0.0}
        producer: asyncio.Task | None = None
        assistant_text = ""
        saved = False
        try:
            self.turn_dir.mkdir(parents=True, exist_ok=True)
            tool_result = None
            if text and not image:
                tool_result = await assistant_tools.maybe_handle(self, text)
                if tool_result.handled:
                    if tool_result.emotion:
                        settings = self._load_emotion_settings(cfg)
                        self.emotion_settings = settings
                        self.current_emotion = emotions.event_emotion(settings, tool_result.emotion, cfg)
                    if tool_result.data.get("tool") in ("profile", "private"):
                        self._use_profile()
                        conv = db.active_conversation()
                        if self.private_mode:
                            history = []
            lesson = None
            if text and not image and not self.private_mode and not (tool_result and tool_result.handled):
                try:
                    review = spanish.note_user_reply(text)
                    if review and review.get("reviewed"):
                        it = review.get("item") or {}
                        await self.send({"type": "spanish_reviewed", "item": {"id": it.get("id"), "spanish": it.get("spanish"), "german": it.get("german"), "strength": it.get("strength"), "due_at": it.get("due_at"), "status": it.get("status")}})
                        await self.manager.broadcast_admins({"type": "spanish_reviewed", "device_id": self.conn.device_id, "item": {"spanish": it.get("spanish"), "german": it.get("german")}})
                except Exception as exc:
                    log.debug("spanish review failed: %s", exc)
                try:
                    lesson = spanish.pick_lesson(text)
                except Exception as exc:
                    log.debug("spanish lesson pick failed: %s", exc)
                self.current_lesson = lesson
                if lesson and lesson.get("item"):
                    it = lesson["item"]
                    payload_lesson = {"type": "lesson", "mode": lesson.get("mode", "teach"), "item": {"id": it.get("id"), "spanish": it.get("spanish"), "german": it.get("german"), "example_es": it.get("example_es"), "example_de": it.get("example_de"), "topic": it.get("topic"), "level": it.get("level")}}
                    await self.send(payload_lesson)
                    await self.manager.broadcast_admins({"type": "lesson", "device_id": self.conn.device_id, **{k: v for k, v in payload_lesson.items() if k != "type"}})
            else:
                self.current_lesson = None
            await self.set_state("thinking", turn_id=tid, private=self.private_mode)
            user_msg_text = text if text else "[Bild gesendet]"
            user_msg_id = None
            user_msg_meta = {"source": source, "turn_id": tid, "image": bool(image),
                             "speaker_avatar": getattr(self, "response_avatar_id", "") or ""}
            if self.private_mode:
                self.private_history.append({"role": "user", "content": user_msg_text, "meta": dict(user_msg_meta)})
            else:
                if text:
                    user_msg_id = db.add_message(conv["id"], "user", text, dict(user_msg_meta))
                else:
                    user_msg_id = db.add_message(conv["id"], "user", "[Bild gesendet]", dict(user_msg_meta))
            await self.manager.broadcast_admins({"type": "user_message", "device_id": self.conn.device_id, "name": self.conn.name, "role": self.conn.role, "text": text or "[Bild]", "source": source, "turn_id": tid, "emotion": self.current_emotion, "private": self.private_mode})

            direct_text: str | None = None
            if image:
                self.current_lesson = None
                direct_text = await self._answer_from_image(image, text)
            elif lesson and lesson.get("mode") == "practice" and lesson.get("item") and (cfg.get("llm") or {}).get("prompt_compact", True):
                direct_text = spanish.lesson_reply(lesson)
            elif tool_result and tool_result.handled:
                self.current_lesson = None
                direct_text = tool_result.text or ""
                if tool_result.sources:
                    await self.send({"type": "sources", "sources": tool_result.sources, "turn_id": tid})
                if tool_result.notify:
                    await self.send({"type": "notification", **tool_result.notify})
            if text:
                # Keep the session/prompt language in sync for direct deterministic replies too (e.g. the
                # bilingual Spanish-practice reply must not inherit an earlier full-Spanish response state).
                _resolve_turn_language(self, text, lesson=lesson, cfg=cfg)
            _turn_world = None
            if direct_text is None and text and not image and not (lesson and lesson.get("item")) and not (getattr(self, "client_context", None) or {}).get("cylinder"):
                try:
                    _world = world_state.build_world_state(self, cfg)
                    _turn_world = _world
                    if world_state.is_situational_question(text, _world) or world_state.is_world_sensitive(text, _world):
                        direct_text = await self._situational_answer(text, _world, cfg, history)
                except Exception as exc:
                    log.debug("situational turn skipped: %s", exc)
            if direct_text is not None:
                assistant_text = direct_text
                chunks = tts.split_for_speech(direct_text, first_max=140, max_chars=260) or [direct_text]
                for ci, ch in enumerate(chunks):
                    if tid != self.turn_id:
                        return
                    # Direct replies can use the same incremental Qwen path as LLM replies.
                    # Preserve the classic fallback for unsupported/mixed-language voices.
                    streamed = False
                    if ci == 0 and self.conn.effective_mode() == "client" and ((getattr(self, "response_avatar_id", "") or cfg.get("active_avatar") or "mateo") == (cfg.get("active_avatar") or "mateo") and tts._qwen_enabled(cfg)) and len(ch) >= 3:
                        try:
                            streamed = await self._emit_chunk_streaming(tid, ci, ch, state, lesson=None)
                        except asyncio.CancelledError:
                            raise
                        except Exception as exc:
                            log.warning("streaming direct reply failed, falling back: %s", exc)
                    ok = streamed or await self._emit_chunk(tid, ci, ch, state, lesson=None)
                    if ci == 0 and ok:
                        await self.set_state("speaking", turn_id=tid)
            else:
                messages = await self._build_messages(text, history, lesson=lesson, use_memory=not self.private_mode)
                # Remember the exact user content sent to the LLM (with context header) so the next prompt's
                # conversation prefix matches byte-for-byte and the prompt cache can be reused.
                try:
                    model_user_text = messages[-1].get("content", "") if messages and messages[-1].get("role") == "user" else ""
                    if model_user_text:
                        if self.private_mode and self.private_history:
                            self.private_history[-1].setdefault("meta", {})["model_text"] = model_user_text
                        elif user_msg_id is not None:
                            db.set_message_meta(user_msg_id, {**user_msg_meta, "model_text": model_user_text})
                except Exception as exc:
                    log.debug("model_text persist failed: %s", exc)
                _timing("turn=%s messages_built at %.2fs", tid, time.perf_counter() - started)
                queue: asyncio.Queue = asyncio.Queue()
                result: dict = {}
                try:
                    lang_de = bool(text and not (lesson and lesson.get("item")) and getattr(self, "response_lang", "de") == "de")
                except Exception:
                    lang_de = False
                max_sent = 3 if re.search(r"\b(drei|3)\b|three", (text or "").lower()) else 2
                producer = asyncio.create_task(self._produce(tid, messages, queue, result, lang_de=lang_de, max_sentences=max_sent,
                                                              question=text or "", world=_turn_world))
                idx = 0
                error_msg: str | None = None
                while True:
                    kind, val = await queue.get()
                    if kind == "end":
                        break
                    if kind == "error":
                        error_msg = val
                        break
                    if tid != self.turn_id:
                        return
                    streamed = False
                    if self.conn.effective_mode() == "client" and tts._qwen_enabled(cfg) and bool(val.strip()):
                        try:
                            streamed = await self._emit_chunk_streaming(tid, idx, val, state, lesson=self.current_lesson)
                        except asyncio.CancelledError:
                            raise
                        except Exception as exc:
                            log.warning("streaming first chunk failed, falling back: %s", exc)
                            streamed = False
                    if streamed:
                        ok = True
                    else:
                        ok = await self._emit_chunk(tid, idx, val, state, lesson=self.current_lesson)
                    if not ok and tid == self.turn_id:
                        continue
                    idx += 1
                    if self.state != "speaking":
                        await self.set_state("speaking", turn_id=tid)
                assistant_text = (result.get("text") or "").strip()
                if idx == 0 and tid == self.turn_id:
                    await self.manager.broadcast_admins({"type": "llm_error", "device_id": self.conn.device_id, "message": error_msg or "Leere Antwort"})
                    fallback = "Entschuldige, mein Sprachmodell antwortet gerade nicht. Bitte prüfe im Adminbereich, ob das lokale Modell geladen ist."
                    if "Kein lokales Sprachmodell" not in (error_msg or "") and "HTTP" not in (error_msg or ""):
                        fallback = "Entschuldige, dabei ist mir gerade ein Fehler passiert. Magst du es noch einmal versuchen?"
                    await self._emit_chunk(tid, 0, fallback, state, lesson=None)
                    assistant_text = ""

            if tid != self.turn_id:
                return
            if assistant_text:
                if self.private_mode:
                    self.private_history.append({"role": "assistant", "content": assistant_text})
                else:
                    db.add_message(conv["id"], "assistant", assistant_text, {"turn_id": tid, "tts": True, "total_tts_s": round(state["total_duration"], 2), "latency_ms": round((time.perf_counter() - started) * 1000)})
                    saved = True
                await self.manager.broadcast_admins({"type": "assistant_message", "device_id": self.conn.device_id, "name": self.conn.name, "text": assistant_text, "turn_id": tid, "chunks": state["chunks"], "total_tts_s": round(state["total_duration"], 2), "role": self.conn.role, "private": self.private_mode})
            await self.send({"type": "turn_done", "turn_id": tid, "chunks": state["chunks"], "total_duration": round(state["total_duration"], 2), "latency_ms": round((time.perf_counter() - started) * 1000)})
            # safety net: if the client never reports playback_done, return to idle after the audio would have finished
            if self._idle_handle:
                self._idle_handle.cancel()
            delay = max(4.0, state["total_duration"] + 3.0)
            loop = asyncio.get_running_loop()

            def _idle():
                if self.turn_id == tid and self.state == "speaking":
                    self.state = "idle"
                    asyncio.create_task(self.send({"type": "state", "state": "idle", "mode": self.conn.effective_mode(), "emotion": emotions.payload(self.current_emotion)}))

            self._idle_handle = loop.call_later(delay, _idle)
            try:
                from .llm import llm_client as _llmc
                _llmc._needs_warm = True
            except Exception:
                pass
            if assistant_text and text and not self.private_mode:
                asyncio.create_task(self._post_turn_memory(tid, text, assistant_text))
        except asyncio.CancelledError:
            if producer and not producer.done():
                producer.cancel()
            raise
        except Exception as exc:
            log.exception("turn failed: %s", exc)
            if tid == self.turn_id:
                await self.send({"type": "error", "code": "turn_failed", "message": "Bei der Verarbeitung ist ein Fehler aufgetreten."})
                await self.set_state("idle")
        finally:
            if producer and not producer.done():
                try:
                    producer.cancel()
                except Exception:
                    pass

    async def _post_turn_memory(self, tid: int, user_text: str, assistant_text: str) -> None:
        self._use_profile()
        if self.private_mode:
            return
        cfg = config.load_config()["memory"]
        if not cfg.get("auto_extract", True):
            return
        try:
            stored: list[dict] = []
            existing = db.list_memories(limit=100000)
            facts = memory.extract_explicit_facts(user_text)
            stored.extend(memory.store_new_facts(facts, existing=existing))
            if memory.should_llm_extract(user_text):
                try:
                    # never compete with an active spoken turn: wait briefly for idle
                    await asyncio.sleep(0.8)
                    for _ in range(12):
                        if self.state == "idle":
                            break
                        await asyncio.sleep(0.7)
                    else:
                        return
                    facts_llm = await memory.extract_with_llm(user_text, assistant_text)
                    stored.extend(memory.store_new_facts(facts_llm, existing=existing))
                except Exception:
                    pass
            for m in stored:
                await self.send({"type": "memory_added", "memory": {"id": m["id"], "content": m["content"], "category": m["category"]}})
                await self.manager.broadcast_admins({"type": "memory_added", "memory": m, "device_id": self.conn.device_id})
            if stored:
                db.log_event("memory_added", {"count": len(stored), "ids": [m["id"] for m in stored]})
        except Exception as exc:
            log.debug("memory extraction failed: %s", exc)

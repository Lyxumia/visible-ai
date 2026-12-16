#!/usr/bin/env python3
"""Multi-turn German/Spanish dialogue quality harness for Mateo's LLM pipeline.

Runs fixed multi-turn test dialogues through the *real* prompt/context/memory/language logic of
this repository (in-process, isolated temporary VISIBLE_DATA) against a local or self-hosted
OpenAI-compatible/Ollama endpoint. It is deliberately network-configurable but never contains
credentials and never calls external providers unless explicitly configured by the operator
(with external_consent=true only for non-local endpoints).

Usage (from repo root, isolated temp data is created automatically):
    .venv/bin/python tests/dialog_quality_bench.py --provider ollama \
        --base-url http://127.0.0.1:11434/v1 --model qwen2.5:1.5b-instruct-q8_0 \
        --temperature 0.35 --max-tokens 120 --out tmp/dialog_after.json --label after
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Scenarios use synthetic, non-personal questions. Each turn: (text, expected_lang) where expected_lang
# is 'de', 'es' or 'de_es' (German explanation containing a Spanish phrase).
SCENARIOS = [
    {
        "id": "de_alltag",
        "profile": "marco",
        "title": "Deutscher Alltag: Grüße, eigener Abend, morgen, Essen",
        "turns": [
            ("Hey, wie geht es dir heute?", "de"),
            ("Was machst du heute Abend?", "de"),
            ("Und was hast du morgen vor?", "de"),
            ("Was kochst du dir heute?", "de"),
        ],
    },
    {
        "id": "de_empathie_humor",
        "profile": "marco",
        "title": "Einfühlung, eigene Meinung, Humor/Frechheit, Reaktion auf Dank",
        "turns": [
            ("Ich hatte heute ziemlich viel Stress, ehrlich gesagt.", "de"),
            ("Was hilft dir persönlich am besten gegen Stress?", "de"),
            ("Sag mir mal was Freches, das mich aufheitert.", "de"),
            ("Danke, das tut gut.", "de"),
        ],
    },
    {
        "id": "de_spanisch_lernen",
        "profile": "marco",
        "title": "Spanisch lernen: freie Fragen auf Deutsch, spanische Beispiele",
        "turns": [
            ("Kannst du mir ein paar Wörter auf Spanisch beibringen?", "de_es"),
            ("Wie sagt man Guten Abend auf Spanisch?", "de_es"),
            ("Und wie sagt man Danke?", "de_es"),
            ("Danke, bis später!", "de"),
        ],
    },
    {
        "id": "es_alltag",
        "profile": "marco",
        "title": "Spanischer Alltag: pequeña charla, tarde, planes, mañana",
        "turns": [
            ("Hola, ¿qué tal tu día?", "es"),
            ("Cuéntame algo bonito de tu tarde.", "es"),
            ("¿Qué planes tienes para esta noche?", "es"),
            ("Vale, gracias. ¿Y mañana?", "es"),
        ],
    },
    {
        "id": "sprachwechsel",
        "profile": "marco",
        "title": "Sprachwechsel Spanisch → Deutsch → Spanisch",
        "turns": [
            ("¿Me recomiendas algo para cenar?", "es"),
            ("Wie sagt man das auf Deutsch?", "de"),
            ("Und was machst du jetzt?", "de"),
            ("Gracias, hasta luego.", "es"),
        ],
    },
    {
        "id": "unklare_eingabe",
        "profile": "marco",
        "title": "Unklare/verstümmelte Eingaben (ASR-Fehler) nicht halluzinieren",
        "turns": [
            ("to hold it for.", "de"),
            ("China.", "de"),
            ("Was meinst du?", "de"),
        ],
    },
    {
        "id": "memory_kontext",
        "profile": "marco",
        "title": "Erinnerung & Profil: explizite Fakten merken und abrufen",
        "turns": [
            ("Merke dir: Ich heiße Marco und wohne in Esslingen. Ich mag keinen Koriander.", "de"),
            ("Was machst du heute Abend?", "de"),
            ("Wo wohne ich?", "de"),
            ("Und was mag ich nicht?", "de"),
        ],
        "memory_checks": [(2, ["esslingen"]), (3, ["koriander"])],
    },
]

_WORD_RE = re.compile(r"[A-Za-zÄÖÜäöüßáéíóúñ]+", re.I)
_AI_META_RE = re.compile(r"\b(computerprogramm|als ki|ki[- ]?modell|sprachmodell|keine persönlichen erfahrungen|als assistent|ich bin ein programm)\b", re.I)
_MD_LIST_RE = re.compile(r"(^|\n)\s*(?:[-*•]|\d+[.)])\s+")
_SPANISH_GREETING_RE = re.compile(r"^\s*[¡!]?\s*(hola|buenas|buenos)\b", re.I)


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").strip().lower())


def _sentence_parts(text: str) -> list[str]:
    return [p for p in re.split(r'(?<=[.!?…])["\')\]]*\s+', (text or "").strip()) if p.strip()]


def spoken_clip(text: str, user_text: str) -> str:
    """Approximate the server's spoken sentence cap (2 sentences, 3 only if explicitly requested)."""
    max_sent = 3 if re.search(r"\b(drei|3)\b|three", (user_text or "").lower()) else 2
    parts = _sentence_parts(text)
    if not parts:
        return (text or "").strip()
    out = " ".join(parts[:max_sent]).strip()
    if len(out) > 320:
        out = out[:320].rsplit(" ", 1)[0].rstrip(" ,;:") + "…"
    return out


def _lang_scores_safe(text: str):
    try:
        from app import tts
        return tts._lang_scores(text)
    except Exception:
        return (0.0, 0.0)


def analyze_reply(reply: str, user_text: str, expected_lang: str, previous_replies: list[str]) -> dict:
    es, de = _lang_scores_safe(reply)
    words = _WORD_RE.findall(reply or "")
    flags = []
    if not (reply or "").strip():
        flags.append("empty")
    if _AI_META_RE.search(reply or ""):
        flags.append("ai_meta")
    if _MD_LIST_RE.search(reply or ""):
        flags.append("markdown_list")
    if "**" in (reply or "") or any(ch in (reply or "") for ch in ("😀", "😄", "🙂", "😉", "❤️", "✨")):
        flags.append("markdown_or_emoji")
    if "\n" in (reply or "").strip():
        flags.append("multiline")
    if expected_lang == "de" and _SPANISH_GREETING_RE.search(reply or ""):
        flags.append("spanish_greeting_on_german")
    if expected_lang == "de" and es > de + 1.5 and es >= 2.0:
        flags.append("language_drift_es")
    if expected_lang == "es" and de > es + 1.0 and de >= 2.0:
        flags.append("language_drift_de")
    low = (reply or "").lower()
    en = sum(1 for w in _WORD_RE.findall(low) if w in {
        "the", "and", "you", "your", "that", "this", "with", "have", "are", "for", "not", "but", "how",
        "please", "sorry", "understand", "want", "something", "country", "important", "could", "question", "answer",
    })
    if expected_lang in ("de", "de_es") and en >= 2 and de < 1.5:
        flags.append("language_drift_en")
    if expected_lang == "de_es" and not re.search(r"[áéíóúñ¿¡]|\b(hola|gracias|buenas|noches|tardes|días|adios|adiós|por favor|vale|cariño|guapo)\b", reply or "", re.I):
        flags.append("missing_spanish_phrase")
    if expected_lang == "de_es" and de < es - 1.0:
        flags.append("explanation_not_german")
    rset = {w for w in _WORD_RE.findall((reply or "").lower()) if len(w) >= 4}
    repeated = False
    for prev in previous_replies[-3:]:
        pset = {w for w in _WORD_RE.findall((prev or "").lower()) if len(w) >= 4}
        if not rset or not pset:
            continue
        if _norm(reply) == _norm(prev) or (_norm(reply) and _norm(reply) in _norm(prev)) or (len(rset | pset) >= 5 and len(rset & pset) / len(rset | pset) >= 0.55):
            repeated = True
            break
    if repeated:
        flags.append("repeat")
    if len(words) > 70:
        flags.append("too_long")
    return {
        "flags": flags,
        "lang_scores": {"es": round(es, 1), "de": round(de, 1)},
        "chars": len(reply or ""),
        "words": len(words),
        "question": (reply or "").rstrip().endswith("?"),
    }


async def run_eval(args) -> dict:
    # Isolated data directory: never use production data or production DB.
    temp_dir = tempfile.mkdtemp(prefix="mateo_dialog_eval_")
    os.environ["VISIBLE_DATA"] = temp_dir
    os.environ["VISIBLE_ENABLE_TAILSCALE"] = "0"
    os.environ.setdefault("VISIBLE_TTS_QWEN", "0")
    from app import config, db, emotions, memory, orchestrator, spanish, tts
    from app.llm import llm_client

    cfg = json.loads(json.dumps(config.DEFAULT_CONFIG))
    llm = cfg.setdefault("llm", {})
    llm.update({
        "provider": args.provider,
        "base_url": args.base_url.rstrip("/"),
        "model": args.model,
        "api_key": args.api_key or "",
        "temperature": args.temperature,
        "max_tokens": args.max_tokens,
        "timeout": args.timeout,
        "external_consent": bool(args.external_consent),
        "external_consent_endpoint": args.base_url.rstrip("/") if args.external_consent else "",
        "prompt_compact": bool(args.prompt_compact),
        "context_compact": bool(args.context_compact),
        "auto_start_lmstudio": False,
        "keep_alive": args.keep_alive,
    })
    if args.provider == "ollama":
        llm.setdefault("num_ctx", 2048)
        llm.setdefault("num_thread", 4)
        llm.setdefault("num_batch", 512)
        llm.setdefault("top_p", 0.85)
        llm.setdefault("top_k", 30)
        llm.setdefault("repeat_penalty", 1.12)
        llm["keep_alive"] = args.keep_alive
    cfg.setdefault("memory", {})["llm_extract"] = False
    cfg.setdefault("memory", {})["auto_extract"] = True
    config.save_config(cfg)
    db.init_db()
    db.set_active_profile("marco")

    wanted = {x.strip() for x in (args.scenarios or "").split(",") if x.strip()}
    scenarios = [s for s in SCENARIOS if not wanted or s["id"] in wanted]
    results = []
    for sc in scenarios:
        if args.fresh_memory:
            db.clear_memories()
        db.set_active_profile(sc.get("profile", "marco"))
        session = orchestrator.Session.__new__(orchestrator.Session)
        session.current_emotion = config.load_config().get("emotions", {}).get("current", "calm")
        session.private_mode = False
        history: list[dict] = []
        turns_out = []
        previous_replies: list[str] = []
        for ti, (user_text, expected_lang) in enumerate(sc["turns"]):
            if config.load_config().get("emotions", {}).get("enabled", True):
                session.current_emotion, _ = emotions.choose_emotion(user_text, session.current_emotion)
            t0 = time.perf_counter()
            # mirror _run_turn's history window handling (also compatible with the v21 baseline code)
            cfg_now = config.load_config()
            llm_cfg = cfg_now.get("llm") or {}
            if hasattr(orchestrator, "history_window_limits"):
                rich_ctx = (not bool(llm_cfg.get("context_compact", True))) or orchestrator._is_external_llm(cfg_now)
                max_msgs, max_chars = orchestrator.history_window_limits(cfg_now, rich=rich_ctx)
            else:
                mem_cfg = cfg_now.get("memory") or {}
                max_msgs = max(int(mem_cfg.get("context_messages", 14) or 14) * 4, 32)
                max_chars = int(mem_cfg.get("history_max_chars", 2400) or 2400)
            hist_chars = sum(len(str((m.get("meta") or {}).get("model_text") or m.get("content") or "")) for m in history)
            if len(history) > max_msgs or hist_chars > max_chars:
                if hasattr(orchestrator, "trim_history_window"):
                    history = orchestrator.trim_history_window(history, max_msgs, max_chars)
                else:
                    history = []
            messages = await session._build_messages(user_text, history, lesson=None, use_memory=True)
            model_user_text = messages[-1].get("content", "")
            history.append({"role": "user", "content": user_text, "meta": {"model_text": model_user_text}})
            chunks = []
            err = None
            try:
                async for delta in llm_client.stream_chat(messages):
                    if delta:
                        chunks.append(delta)
                    if sum(len(c) for c in chunks) > 1600:
                        break
            except Exception as exc:
                err = str(exc)[:300]
            raw = "".join(chunks).strip()
            spoken = spoken_clip(raw, user_text) if raw else ""
            latency_ms = round((time.perf_counter() - t0) * 1000)
            history.append({"role": "assistant", "content": spoken or raw})
            previous_replies.append(spoken or raw)
            ana = analyze_reply(spoken or raw, user_text, expected_lang, previous_replies[:-1])
            # Mirror production explicit memory extraction (no extra LLM call here).
            if not args.no_memory_extract:
                try:
                    facts = memory.extract_explicit_facts(user_text)
                    if facts:
                        memory.store_new_facts(facts, existing=db.list_memories(limit=100000))
                except Exception:
                    pass
            mem_checks = dict(sc.get("memory_checks") or {})
            if ti in mem_checks:
                low = (spoken or raw).lower()
                for needle in mem_checks[ti]:
                    if needle.lower() not in low:
                        ana["flags"].append(f"memory_missing:{needle}")
            turns_out.append({
                "turn": ti + 1, "user": user_text, "expected_lang": expected_lang,
                "assistant": spoken or "", "assistant_raw": raw, "error": err,
                "latency_ms": latency_ms, "analysis": ana,
            })
        results.append({
            "id": sc["id"], "title": sc["title"], "profile": sc.get("profile", "marco"),
            "turns": turns_out,
            "memories_after": [m["content"] for m in db.list_memories(limit=20)],
        })
    # Heuristic aggregate
    all_ana = [t["analysis"] for sc in results for t in sc["turns"]]
    flag_counts: dict[str, int] = {}
    for a in all_ana:
        for f in a["flags"]:
            key = f.split(":")[0]
            flag_counts[key] = flag_counts.get(key, 0) + 1
    summary = {
        "scenarios": len(results), "turns": len(all_ana),
        "flags": dict(sorted(flag_counts.items())),
        "turns_without_flags": sum(1 for a in all_ana if not a["flags"]),
    }
    return {
        "label": args.label,
        "sandbox": True,
        "config": {
            "provider": args.provider, "endpoint": "local" if any(x in args.base_url for x in ("127.0.0.1", "localhost", "::1")) else "external",
            "model": args.model, "temperature": args.temperature, "max_tokens": args.max_tokens,
            "prompt_compact": bool(args.prompt_compact), "context_compact": bool(args.context_compact),
        },
        "summary": summary, "results": results,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", default="ollama")
    ap.add_argument("--base-url", default="http://127.0.0.1:11434/v1")
    ap.add_argument("--model", default="qwen2.5:1.5b-instruct-q8_0")
    ap.add_argument("--api-key", default="")
    ap.add_argument("--temperature", type=float, default=0.35)
    ap.add_argument("--max-tokens", type=int, default=120)
    ap.add_argument("--timeout", type=float, default=120.0)
    ap.add_argument("--keep-alive", default="-1")
    ap.add_argument("--prompt-compact", action="store_true", default=True)
    ap.add_argument("--no-prompt-compact", dest="prompt_compact", action="store_false")
    ap.add_argument("--context-compact", action="store_true", default=True)
    ap.add_argument("--no-context-compact", dest="context_compact", action="store_false")
    ap.add_argument("--external-consent", action="store_true", help="only for explicitly approved external endpoints; never needed for localhost")
    ap.add_argument("--scenarios", default="")
    ap.add_argument("--no-memory-extract", action="store_true")
    ap.add_argument("--fresh-memory", action="store_true")
    ap.add_argument("--label", default="eval")
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()
    out = asyncio.run(run_eval(args))
    text = json.dumps(out, ensure_ascii=False, indent=1)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    print(json.dumps(out["summary"], ensure_ascii=False))
    for sc in out["results"]:
        print(f"\n## {sc['id']}")
        for t in sc["turns"]:
            print(f"U: {t['user']}\nA: {t['assistant']}" + (f"  [ERROR {t['error']}]" if t["error"] else "") + f"  [{','.join(t['analysis']['flags']) or 'ok'}]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

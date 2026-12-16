"""Integrated European-Spanish coach with spaced repetition (SM-2 inspired intervals)."""
from __future__ import annotations

import re
import time
import unicodedata
from datetime import datetime, timedelta, timezone

from . import config, db

INTERVALS_DAYS = [0.0, 1.0, 3.0, 7.0, 16.0, 35.0, 75.0]
PRACTICE_WORDS = (
    "vokabel", "vokabeln", "üben", "ueben", "aussprache", "wiederhol", "lektion", "prueba",
    "practicar", "sprechen wir", "übung", "uebung", "lernen wir", "üben wir", "ueben wir",
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%S")


def _parse(ts: str | None) -> datetime | None:
    if not ts:
        return None
    try:
        return datetime.strptime(ts[:19], "%Y-%m-%dT%H:%M:%S")
    except Exception:
        return None


def norm_text(s: str) -> str:
    s = unicodedata.normalize("NFD", (s or "").lower())
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    s = re.sub(r"[^a-z0-9ñ\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _phrase_tokens(spanish: str) -> list[str]:
    stop = {"que", "tal", "por", "favor", "de", "la", "el", "los", "las", "un", "una", "y", "a", "en", "con", "es", "esta", "estoy", "tengo", "me", "te", "se", "lo"}
    toks = [t for t in norm_text(spanish).split() if len(t) >= 2 and t not in stop]
    return toks or [t for t in norm_text(spanish).split() if t]


def _cfg() -> dict:
    return config.load_config().get("spanish", {})


def _level_allows(item_level: str, max_level: str) -> bool:
    order = {"A1": 0, "A2": 1, "B1": 2, "B2": 3}
    return order.get((item_level or "A1").upper(), 0) <= order.get((max_level or "A2").upper(), 1)


def due_items(limit: int = 5, max_level: str | None = None) -> list[dict]:
    max_level = max_level or _cfg().get("level", "A2")
    now = _iso(_utcnow())
    out = []
    for it in db.list_vocab(limit=1000):
        if not _level_allows(it["level"], max_level):
            continue
        if it["status"] in ("learning", "review", "mastered") and it.get("due_at") and it["due_at"][:19] <= now:
            out.append(it)
        if len(out) >= limit:
            break
    return out


def review_item(vid: int, correct: bool, quality: float | None = None) -> dict | None:
    item = db.get_vocab(vid)
    if not item:
        return None
    now = _utcnow()
    strength = float(item.get("strength") or 0)
    if correct:
        q = 4.0 if quality is None else max(0.0, min(5.0, quality))
        strength = min(6.0, strength + (1.0 if q >= 3.5 else 0.5))
        idx = int(min(len(INTERVALS_DAYS) - 1, round(strength)))
        interval = INTERVALS_DAYS[idx]
        if idx <= 0:
            interval = 1.0 if strength >= 1 else 0.5
        status = "mastered" if strength >= 5 else ("review" if strength >= 2 else "learning")
        due = now + timedelta(days=interval)
    else:
        strength = max(0.0, strength - 1.0)
        interval = 10.0 / (24.0 * 60.0)  # 10 minutes
        status = "learning"
        due = now + timedelta(minutes=10)
    fields = {
        "strength": f"{strength:.2f}", "interval_days": f"{interval:.5f}", "status": status,
        "due_at": _iso(due), "last_reviewed": _iso(now),
    }
    con = db._connect()
    try:
        con.execute(
            "UPDATE vocab SET strength=?, interval_days=?, status=?, due_at=?, last_reviewed=?, reviews=reviews+1, correct=correct+?, wrong=wrong+?, updated_at=? WHERE id=?",
            (strength, interval, status, _iso(due), _iso(now), 1 if correct else 0, 0 if correct else 1, _iso(now), vid),
        )
    finally:
        con.close()
    return db.get_vocab(vid)


def _practice_requested(user_text: str, force: bool = False) -> bool:
    if force:
        return True
    low = (user_text or "").lower()
    return any(w in low for w in PRACTICE_WORDS)


def profile_level() -> str:
    """Spanish level configured for the active profile (falls back to global setting)."""
    try:
        pid = db.get_active_profile()
        profs = config.load_config().get("profiles", [])
        for p in profs:
            if p.get("id") == pid and p.get("spanish_level"):
                return str(p["spanish_level"]).upper()
    except Exception:
        pass
    return str(_cfg().get("level", "A2")).upper()


_NEGATIVE_LESSON_RE = re.compile(r"\b(stress|traurig|krank|angst|allein|einsam|müde|schmerz|schmerzen|sorgen|problem|probleme|wütend|deprimiert|hilfe|tod|gestorben|weinen|enttäuscht|verletzt|krise|panic|panik)\b")


def auto_lesson_blocked(user_text: str) -> bool:
    """Do not inject an automatic Spanish micro-lesson into a serious or stressful user turn."""
    return bool(_NEGATIVE_LESSON_RE.search((user_text or "").lower()))


def pick_lesson(user_text: str, force_practice: bool = False) -> dict | None:
    """Decide whether this turn carries a Spanish micro-lesson and return it."""
    cfg = _cfg()
    if not cfg.get("enabled", True):
        return None
    low_text = (user_text or "").lower()
    spanish_ctx = bool(re.search(r"spanisch|español|espanol|vokabel|üben|ueben|übung|uebung|practicar|prueba|lektion|aussprache|wiederhol", low_text))
    practice = bool(_practice_requested(user_text, force_practice) and spanish_ctx)
    turn_no = int(db.get_state("spanish_turn", "0") or 0) + 1
    db.set_state("spanish_turn", str(turn_no))
    if not practice:
        # Freie Spanisch-Fragen ("Wie sagt man ...?") beantwortet das LLM direkt; nur ausdrückliche
        # Übungs-/Lektionswünsche erhalten die Vokabel-Lektion mit Spaced Repetition.
        return None
    if auto_lesson_blocked(user_text):
        return None
    freq = cfg.get("frequency", "balanced")
    interval = int(cfg.get("interval_turns", 3) or 3)
    if freq == "rare":
        interval = max(interval, 6)
    elif freq == "intensive":
        interval = 1
    if freq == "off" and not practice:
        return None
    if not practice and interval > 1 and turn_no % interval != 0:
        return None
    level = profile_level()
    due = due_items(limit=3, max_level=level)
    item = None
    mode = "practice" if practice else "teach"
    if due:
        item = due[0]
        con = db._connect()
        try:
            con.execute("UPDATE vocab SET last_introduced=?, updated_at=? WHERE id=?", (_iso(_utcnow()), _iso(_utcnow()), item["id"]))
        finally:
            con.close()
    else:
        # introduce a new item within the configured level
        for cand in db.list_vocab(status="new", limit=100):
            if _level_allows(cand["level"], level):
                item = cand; break
        if item:
            now = _utcnow()
            con = db._connect()
            try:
                con.execute(
                    "UPDATE vocab SET status='learning', last_introduced=?, due_at=?, updated_at=? WHERE id=?",
                    (_iso(now), _iso(now + timedelta(days=1)), _iso(now), item["id"]),
                )
            finally:
                con.close()
            item = db.get_vocab(item["id"])
        elif practice:
            all_items = [x for x in db.list_vocab(limit=200) if _level_allows(x["level"], level)]
            if all_items:
                item = all_items[0]; mode = "practice"
    if not item:
        return None
    db.set_state("last_lesson_id", str(item["id"]))
    db.set_state("last_lesson_ts", str(int(time.time())))
    db.set_state("last_lesson_mode", mode)
    return {"mode": mode, "item": item, "due_count": len(due), "turn": turn_no}


def lesson_prompt(lesson: dict | None, compact: bool = False) -> str:
    if not lesson:
        return ""
    it = lesson["item"]
    cfg = _cfg()
    if compact:
        if lesson["mode"] == "practice":
            return (
                f"Spanisch-Sprechübung (europäisches Spanisch, Niveau {it['level']}): Antworte auf Deutsch. "
                f"Übe „{it['spanish']}“ (deutsch: {it['german']}), Beispiel: {it['example_es']} – {it['example_de']}. "
                "Sprich die spanische Wendung langsam aus, erklär kurz auf Deutsch und bitte um Nachsprechen (max. 3 Sätze); "
                "korrigiere Wiederholungen behutsam."
            )
        return (
            f"Spanischlehrer-Auftrag (europäisches Spanisch, Niveau {it['level']}, Thema {it['topic']}): Antworte auf Deutsch. "
            f"Baue beiläufig die spanische Wendung „{it['spanish']}“ (deutsch: {it['german']}) mit kurzer deutscher Erklärung ein, "
            f"z. B. „{it['example_es']}“ – höchstens diese eine neue Wendung, keine Listen."
        )
    if lesson["mode"] == "practice":
        return (
            f"Spanisch-Sprechübung (europäisches Spanisch, Niveau {it['level']}):\n"
            f"Übe mit dem Nutzer die Wendung „{it['spanish']}“ (deutsch: {it['german']}). "
            f"Beispielsatz: {it['example_es']} – {it['example_de']}.\n"
            "Sprich die Wendung beim ersten Mal langsam und deutlich auf Spanisch aus (der spanische Teil wird von einer spanischen Stimme gesprochen), "
            "erkläre kurz auf Deutsch, was sie bedeutet, und bitte den Nutzer, sie nachzusprechen. "
            "Halte deine Antwort kurz (maximal 3 Sätze). Wenn der Nutzer sie wiederholt, gib behutsam und konstruktiv Feedback zur Aussprache und ermutige ihn."
        )
    return (
        f"Spanischlehrer-Auftrag (europäisches Spanisch, Niveau {it['level']}, Thema {it['topic']}):\n"
        f"Baue in deiner Antwort beiläufig und organisch die spanische Wendung „{it['spanish']}“ (deutsch: {it['german']}) ein – "
        f"zum Beispiel in einem natürlichen Satz wie „{it['example_es']}“ mit einer kurzen deutschen Erklärung. "
        "Es soll sich wie ein charmantes beiläufiges Lernen anfühlen, nicht wie eine Pflichtübung. "
        "Wenn es zur Situation passt, stelle am Ende eine leichte Frage, die zum Wiederholen oder Antworten auf Spanisch einlädt. "
        "Nutze in dieser Antwort höchstens diese eine neue Wendung."
    )


def lesson_reply(lesson: dict | None) -> str:
    """Short deterministic German-first practice reply that includes the Spanish phrase for Piper es_ES."""
    if not lesson or not lesson.get("item"):
        return ""
    it = lesson["item"]
    es = str(it.get("spanish") or "").strip()
    de = str(it.get("german") or "").strip()
    ex_es = str(it.get("example_es") or es).strip()
    ex_de = str(it.get("example_de") or "").strip()
    if not es:
        return ""
    text = f"Auf Spanisch sagt man „{es}“"
    if de:
        text += f" – das heißt „{de}“"
    text += f". Sprich mir nach: „{ex_es}“."
    if ex_de:
        text += f" Das bedeutet: „{ex_de}“."
    return text


def note_user_reply(user_text: str) -> dict | None:
    """If the user just repeated/used the last taught phrase, schedule the next spaced repetition."""
    try:
        vid_s = db.get_state("last_lesson_id", "")
        ts_s = db.get_state("last_lesson_ts", "0")
        mode = db.get_state("last_lesson_mode", "teach")
        if not vid_s:
            return None
        if time.time() - float(ts_s or 0) > 1800:
            return None
        item = db.get_vocab(int(vid_s))
        if not item:
            return None
        user_norm = " " + norm_text(user_text) + " "
        tokens = _phrase_tokens(item["spanish"])
        if not tokens:
            return None
        hits = 0
        for t in tokens:
            if len(t) <= 3:
                if re.search(r"\b" + re.escape(t) + r"\b", user_norm):
                    hits += 1
            elif t in user_norm:
                hits += 1
        need = 1 if len(tokens) <= 2 else 2
        # do not count if the user simply asked "Wie sagt man ...?" without producing the phrase
        asked_only = any(p in (user_text or "").lower() for p in ("wie sagt man", "was heißt", "was heisst", "übersetz"))
        if hits >= need and not asked_only:
            updated = review_item(item["id"], True, quality=4.0)
            # consume the pending lesson so it is not counted twice
            db.set_state("last_lesson_ts", "0")
            return {"reviewed": True, "item": updated}
        return None
    except Exception:
        return None


def stats() -> dict:
    items = db.list_vocab(limit=2000)
    counts = {"new": 0, "learning": 0, "review": 0, "mastered": 0}
    for it in items:
        counts[it["status"]] = counts.get(it["status"], 0) + 1
    due = len(due_items(limit=1000, max_level="B2"))
    reviews = sum(it.get("reviews") or 0 for it in items); correct = sum(it.get("correct") or 0 for it in items); wrong = sum(it.get("wrong") or 0 for it in items)
    now = _iso(_utcnow())
    upcoming = []
    for it in items:
        if it.get("due_at") and it["status"] != "new":
            upcoming.append(it)
    upcoming.sort(key=lambda x: x["due_at"])
    return {
        "total": len(items), "counts": counts, "due_now": due, "reviews": reviews, "correct": correct, "wrong": wrong,
        "accuracy": round(correct / (correct + wrong), 3) if (correct + wrong) else None,
        "learned": len(items) - counts["new"], "items": items, "upcoming": upcoming[:12],
    }


def curriculum_items() -> list[dict]:
    return [
        {"spanish": es, "german": de, "example_es": ex_es, "example_de": ex_de, "topic": topic, "level": level}
        for es, de, ex_es, ex_de, topic, level in db.VOCAB_CURRICULUM
    ]

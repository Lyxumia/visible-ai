"""Controlled everyday-assistant capabilities (timers, reminders, lists, calendar, weather, research, scenes, outfits).

Extension point: register new async handlers with @tool("name"). Every handler receives (session, text, low) and returns
ToolResult(handled=False) when it does not recognize the request. Only real, available capabilities are reported as done.
"""
from __future__ import annotations

import html
import logging
import re
import time
import urllib.parse
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

import httpx

from . import config, db
from .homeassistant import home_assistant

log = logging.getLogger("visible.tools")
TOOL_REGISTRY: list[tuple[str, object]] = []


def tool(name: str):
    def deco(fn):
        TOOL_REGISTRY.append((name, fn))
        return fn
    return deco


@dataclass
class ToolResult:
    handled: bool = False
    text: str | None = None
    emotion: str | None = None
    sources: list[dict] = field(default_factory=list)
    notify: dict | None = None
    data: dict = field(default_factory=dict)


def _cfg() -> dict:
    return config.load_config().get("assistant", {})


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%S")


def _parse_iso(ts: str | None) -> datetime | None:
    if not ts:
        return None
    try:
        return datetime.strptime(ts[:19], "%Y-%m-%dT%H:%M:%S")
    except Exception:
        return None


def _fmt_due(ts: str | None) -> str:
    dt = _parse_iso(ts)
    if not dt:
        return "ohne Termin"
    local = dt.replace(tzinfo=timezone.utc).astimezone()
    now = datetime.now().astimezone()
    day = local.strftime("%d.%m.")
    if local.date() == now.date():
        day = "heute"
    elif local.date() == (now + timedelta(days=1)).date():
        day = "morgen"
    return f"{day} um {local.strftime('%H:%M')} Uhr"


_NUM_WORDS = {
    "null": 0, "eins": 1, "ein": 1, "eine": 1, "einen": 1, "zwei": 2, "drei": 3, "vier": 4, "fünf": 5, "fuenf": 5,
    "sechs": 6, "sieben": 7, "acht": 8, "neun": 9, "zehn": 10, "elf": 11, "zwölf": 12, "zwoelf": 12, "fünfzehn": 15,
    "zwanzig": 20, "dreißig": 30, "dreissig": 30, "eineinhalb": 1.5, "anderthalb": 1.5, "halbe": 0.5, "halb": 0.5,
}


def _num(tok: str) -> float | None:
    tok = tok.lower()
    if re.fullmatch(r"\d+(?:[.,]\d+)?", tok):
        try:
            return float(tok.replace(",", "."))
        except Exception:
            return None
    return _NUM_WORDS.get(tok)


def _parse_duration(low: str) -> tuple[float, str] | None:
    """Extract a duration in seconds from German phrases like 'in 5 Minuten', 'für eine halbe Stunde', '10 Sekunden'."""
    m = re.search(r"(?:in|für|fuer|auf|nach)\s+([a-zäöüß\d.,]+)\s*(sekunden?|sek|minuten?|min|stunden?|std\.?|tag(?:en)?)\b", low)
    if not m:
        m = re.search(r"([a-zäöüß\d.,]+)\s*(sekunden?|sek|minuten?|min|stunden?|std\.?|tag(?:en)?)\b", low)
    if not m:
        return None
    # handle "eine halbe Stunde" / "anderthalb Stunden"
    val_tok = m.group(1)
    unit = m.group(2)
    val = _num(val_tok)
    if val is None and val_tok in ("halbe", "halb"):
        val = 0.5
    if val is None:
        return None
    if unit.startswith(("min",)):
        return val * 60.0, f"{val:g} Minute" + ("" if val == 1 else "n")
    if unit.startswith(("std", "stunde")):
        return val * 3600.0, f"{val:g} Stunde" + ("" if val == 1 else "n")
    if unit.startswith("tag"):
        return val * 86400.0, f"{val:g} Tag" + ("" if val == 1 else "e")
    return val, f"{val:g} Sekunde" + ("" if val == 1 else "n")


_WEEKDAYS = {"montag": 0, "dienstag": 1, "mittwoch": 2, "donnerstag": 3, "freitag": 4, "samstag": 5, "sonntag": 6}


def _parse_when(low: str, now_local: datetime) -> tuple[datetime | None, str]:
    """Parse German time expressions (local time). Returns (UTC naive datetime or None, remainder description)."""
    rest = low
    target = None
    if re.search(r"\bübermorgen\b|\buebermorgen\b", rest):
        target = now_local + timedelta(days=2); rest = re.sub(r"\b(über|ueber)morgen\b", " ", rest)
    elif re.search(r"\bmorgen\b", rest):
        target = now_local + timedelta(days=1); rest = re.sub(r"\bmorgen\b", " ", rest)
    elif re.search(r"\bheute\b", rest):
        target = now_local; rest = re.sub(r"\bheute\b", " ", rest)
    else:
        m = re.search(r"\b(?:am\s+)?(montag|dienstag|mittwoch|donnerstag|freitag|samstag|sonntag)\b", rest)
        if m:
            wd = _WEEKDAYS[m.group(1)]
            days = (wd - now_local.weekday()) % 7
            if days == 0:
                days = 7
            target = now_local + timedelta(days=days); rest = rest.replace(m.group(0), " ")
        else:
            m = re.search(r"\b(?:am\s+)?(\d{1,2})\.(\d{1,2})\.(?:\s*(\d{4}))?\b", rest)
            if m:
                day, mon, yr = int(m.group(1)), int(m.group(2)), int(m.group(3) or now_local.year)
                try:
                    target = now_local.replace(year=yr, month=mon, day=day)
                    if target < now_local - timedelta(days=1) and not m.group(3):
                        target = target.replace(year=yr + 1)
                except ValueError:
                    target = None
                if target: rest = rest.replace(m.group(0), " ")
            elif re.search(r"\b(?:in|nach)\s+(\d+|[a-zäöüß]+)\s*(tag|tagen|woche|wochen)\b", rest):
                m2 = re.search(r"\b(?:in|nach)\s+(\d+|[a-zäöüß]+)\s*(tag|tagen|woche|wochen)\b", rest)
                v = _num(m2.group(1)) or 1
                target = now_local + timedelta(days=v * (7 if m2.group(2).startswith("woche") else 1)); rest = rest.replace(m2.group(0), " ")
    # time of day: "um 14:30 Uhr", "um 9 Uhr", "14 Uhr", "9:15"
    hour = minute = None
    tm = re.search(r"\b(?:um\s+)?(\d{1,2})(?:[:.](\d{2}))?\s*(?:uhr|h)\b", rest)
    if tm:
        hour, minute = int(tm.group(1)), int(tm.group(2) or 0)
        rest = rest.replace(tm.group(0), " ")
    if target is None and hour is not None:
        target = now_local.replace(hour=0, minute=0, second=0, microsecond=0)
        if hour < 12 and re.search(r"\b(nachmittag|abend)\b", low):
            hour += 12
        target = target.replace(hour=min(23, hour), minute=min(59, minute or 0))
        if target < now_local - timedelta(minutes=1):
            target += timedelta(days=1)
    elif target is not None:
        target = target.replace(hour=min(23, hour if hour is not None else 9), minute=min(59, minute or 0), second=0, microsecond=0)
        if target < now_local - timedelta(minutes=1):
            target += timedelta(days=7) if re.search(r"montag|dienstag|mittwoch|donnerstag|freitag|samstag|sonntag", low) else timedelta(days=1)
    return (target.astimezone(timezone.utc).replace(tzinfo=None) if target else None), rest


def _clean_title(s: str) -> str:
    s = s.strip(" .,!?;:„“\"'")
    for _ in range(2):
        s = re.sub(r"^(?:an|dass|bitte|mal|den|die|das|dem|der|meinen|meine|meinem|meiner|einen|eine|einem|einer|zum|zur)\s+", "", s, flags=re.I)
    s = re.sub(r"\s+(?:zu\s+)?erinnern$", "", s)
    return s.strip(" .,!?;:„“\"'")[:240]


# ---------------------------------------------------------------------------
# Deterministic tool handlers
# ---------------------------------------------------------------------------
@tool("profile")
async def handle_profile(session, text: str, low: str) -> ToolResult:
    m = re.search(r"\b(?:ich bin|wechsel(?:e)? zu|profil(?: von)?|für|fuer|als)\s+(marco|niels)\b", low)
    if not m:
        return ToolResult()
    if re.search(r"\b(?:wer bin ich|ich bin (?:müde|traurig|froh|glücklich|gestresst|nicht))\b", low):
        return ToolResult()
    target = m.group(1)
    if target == session.conn.profile:
        return ToolResult(handled=True, text=f"Du bist bereits im Profil {target.capitalize()}.", emotion="sweet")
    await session.set_profile(target)
    return ToolResult(handled=True, text=f"Alles klar, ich wechsle zu {target.capitalize()}. Dein Gedächtnis und deine Gespräche bleiben dabei sauber getrennt.", emotion="sweet")


@tool("private")
async def handle_private(session, text: str, low: str) -> ToolResult:
    if not re.search(r"\b(privatmodus|privater modus|privat sprechen|privatgespräch|privatgespraech|inkognito)\b", low):
        return ToolResult()
    enable = not bool(re.search(r"\b(aus|beenden|stopp|deaktivieren|beenden wir|ausschalten)\b", low))
    await session.set_private(enable)
    if enable:
        return ToolResult(handled=True, text="Der Privatmodus ist an. Ich speichere dieses Gespräch nicht und lege keine Erinnerungen an.", emotion="calm")
    return ToolResult(handled=True, text="Der Privatmodus ist aus. Ab jetzt darf ich mir wieder Dinge merken, wenn du möchtest.", emotion="sweet")


@tool("timer")
async def handle_timer(session, text: str, low: str) -> ToolResult:
    if not _cfg().get("timers_enabled", True):
        return ToolResult()
    if not re.search(r"\b(timer|temporizador|wecker|countdown|küchentimer|kuechentimer|timer stellen|erinnere mich in)\b", low):
        return ToolResult()
    dur = _parse_duration(low)
    if not dur:
        return ToolResult(handled=True, text="Wie lange soll der Timer laufen? Sag zum Beispiel: Timer auf zehn Minuten.", emotion="curious")
    secs, label = dur
    if secs < 1 or secs > 86400 * 7:
        return ToolResult(handled=True, text="Diese Timer-Dauer ist mir zu lang oder zu kurz. Versuch es bitte mit ein paar Sekunden bis zu einer Woche.", emotion="sassy")
    # reminder vs timer
    is_reminder = bool(re.search(r"\berinnere mich\b|\berinnere mich in\b", low))
    title = "Timer"
    kind = "timer"
    if is_reminder:
        # "erinnere mich in 10 Minuten an den Ofen"
        m = re.search(r"\berinnere mich\b.*?\ban\s+(.+)$", text, flags=re.I)
        if m:
            title = _clean_title(m.group(1)) or "Erinnerung"; kind = "reminder"
        else:
            return ToolResult(handled=True, text="Woran soll ich dich erinnern? Sag zum Beispiel: Erinnere mich in zehn Minuten an den Ofen.", emotion="curious")
    due = _utcnow() + timedelta(seconds=secs)
    item = db.add_assistant_item(kind, title, "", _iso(due))
    if kind == "timer":
        return ToolResult(handled=True, text=f"Timer gestellt: {label}. Ich melde mich, wenn die Zeit um ist.", emotion="playful", data={"item_id": item["id"]})
    return ToolResult(handled=True, text=f"Alles klar, ich erinnere dich in {label} an: {title}.", emotion="sweet", data={"item_id": item["id"]})


@tool("reminder_task_calendar")
async def handle_items(session, text: str, low: str) -> ToolResult:
    now_local = datetime.now().astimezone()
    if re.search(r"\b(einkauf|einkaufsliste|einkaufen)\b", low):
        return ToolResult()
    # --- query lists
    if re.search(r"\b(was steht|was habe ich|welche (aufgaben|termine|erinnerungen)|zeig(?:e)? (mir )?(meine )?(aufgaben|termine|erinnerungen)|meine (aufgaben|termine|erinnerungen)|to-?do-?liste)\b", low) and not re.search(r"\b(erinnere mich|neue?r? (aufgabe|termin)|trag)\b", low):
        kind = "all"
        if "aufgabe" in low or "todo" in low: kind = "task"
        elif "termin" in low: kind = "calendar"
        elif "erinnerung" in low: kind = "reminder"
        out = []
        kinds = ["task", "reminder", "calendar"] if kind == "all" else [kind]
        for k in kinds:
            items = db.list_assistant_items(kind=k, status="open", limit=6)
            for it in items:
                due = f" – {_fmt_due(it['due_at'])}" if it.get("due_at") else ""
                out.append(f"{ {'task': 'Aufgabe', 'reminder': 'Erinnerung', 'calendar': 'Termin'}[k] }: {it['title']}{due}")
        if not out:
            return ToolResult(handled=True, text="Aktuell ist nichts Offenes eingetragen. Möchtest du eine Aufgabe, Erinnerung oder einen Termin anlegen?", emotion="curious")
        return ToolResult(handled=True, text="Das steht bei dir an: " + "; ".join(out[:8]) + ".", emotion="calm")

    # --- complete/remove
    m = re.search(r"\b(?:aufgabe\s+)?(.+?)\s+(?:ist\s+)?(?:erledigt|abhaken|abgehakt|fertig|streichen|vergessen)\b|^erledigt[:\s]+(.+)$", low)
    if m and not re.search(r"\b(einkauf|einkaufsliste)\b", low):
        needle = (m.group(1) or m.group(2) or "").strip(" .,!?")
        if len(needle) >= 3:
            for k in ("task", "reminder", "calendar"):
                for it in db.list_assistant_items(kind=k, status="open", limit=80):
                    if needle in it["title"].lower() or it["title"].lower() in needle:
                        db.complete_assistant_item(it["id"])
                        return ToolResult(handled=True, text=f"Erledigt – ich habe „{it['title']}“ abgehakt.", emotion="playful")

    # --- add reminder
    if re.search(r"\berinnere mich\b|\bvergiss nicht\b|\bmerk dir für morgen\b", low):
        if not _cfg().get("reminders_enabled", True):
            return ToolResult(handled=True, text="Erinnerungen sind im Adminbereich deaktiviert.", emotion="calm")
        dur = _parse_duration(low)
        due = None
        if dur and re.search(r"\bin\s+\S+\s+(sek|min|std|stunde|tag)", low):
            due = _utcnow() + timedelta(seconds=dur[0])
        else:
            due_utc, rest = _parse_when(low, now_local)
            due = due_utc
        # title extraction
        title = None
        mt = re.search(r"\berinnere mich(?:\s+(?:in|am|um|morgen|heute|übermorgen|uebermorgen|nächste\w*|naechste\w*)[^,]*?)?\s+an\s+(.+)$", text, flags=re.I)
        if mt:
            title = _clean_title(mt.group(1))
        if not title:
            # fallback: strip time expressions crudely
            t2 = re.sub(r"\berinnere mich\b|\bbitte\b|\bdaran\b", " ", text, flags=re.I)
            t2 = re.sub(r"\b(in|für|fuer|am|um|heute|morgen|übermorgen|uebermorgen|nächsten?|naechsten?)\s+\S+", " ", t2, flags=re.I)
            title = _clean_title(t2)
        if not title or len(title) < 2:
            return ToolResult(handled=True, text="Woran soll ich dich erinnern? Sag zum Beispiel: Erinnere mich morgen um neun Uhr an den Zahnarzttermin.", emotion="curious")
        item = db.add_assistant_item("reminder", title, "", _iso(due) if due else None)
        when = _fmt_due(_iso(due)) if due else "sobald du wieder fragst"
        return ToolResult(handled=True, text=f"Notiert: Ich erinnere dich an „{title}“ ({when}).", emotion="sweet", data={"item_id": item["id"]})

    # --- add calendar event
    if re.search(r"\b(termin|calendar|kalender)\b", low) and re.search(r"\b(trag|eintragen|neuer? termin|erstelle|mach(?:e)? (?:mir )?einen termin|habe einen termin|vereinbare)\b", low):
        if not _cfg().get("calendar_enabled", True):
            return ToolResult(handled=True, text="Der Kalender ist im Adminbereich deaktiviert.", emotion="calm")
        due, rest = _parse_when(low, now_local)
        # title after colon or after "termin"
        tc = re.search(r"[:\-–]\s*(.+)$", text)
        if tc:
            title = _clean_title(tc.group(1))
        else:
            # strip trigger and time words
            t2 = re.sub(r"\b(trag(?:e)?|eintragen|erstelle|mach(?:e)?|mir|einen|neuen?|termin|im|in den|kalender|ein)\b", " ", text, flags=re.I)
            t2 = re.sub(r"\b(am|um|heute|morgen|übermorgen|uebermorgen|montag|dienstag|mittwoch|donnerstag|freitag|samstag|sonntag|uhr|nachmittag|abend)\b", " ", t2, flags=re.I)
            t2 = re.sub(r"\b\d{1,2}(?:[:.]\d{2})?\b", " ", t2)
            title = _clean_title(t2)
        if not title or len(title) < 2:
            return ToolResult(handled=True, text="Wie soll der Termin heißen? Sag zum Beispiel: Trag am Freitag um fünfzehn Uhr einen Termin ein: Zahnarzt.", emotion="curious")
        item = db.add_assistant_item("calendar", title, "", _iso(due) if due else None)
        return ToolResult(handled=True, text=f"Termin eingetragen: „{title}“ – {_fmt_due(item.get('due_at'))}.", emotion="sweet", data={"item_id": item["id"]})

    # --- add task
    m = re.search(r"\b(?:neue\s+aufgabe|aufgabe(?:\s+hinzufügen|\s+hinzufuegen)?|to-?do|merk(?:e)? dir als aufgabe)\s*[:\-–]?\s*(.+)$", text, flags=re.I)
    if m and not re.search(r"\b(was|welche|zeig|meine|erledigt|abhaken)\b", low):
        if not _cfg().get("reminders_enabled", True):
            return ToolResult(handled=True, text="Aufgaben sind im Adminbereich deaktiviert.", emotion="calm")
        title = _clean_title(m.group(1))
        if len(title) < 2:
            return ToolResult(handled=True, text="Wie lautet die Aufgabe?", emotion="curious")
        item = db.add_assistant_item("task", title)
        return ToolResult(handled=True, text=f"Aufgabe gespeichert: „{title}“.", emotion="playful", data={"item_id": item["id"]})
    return ToolResult()


@tool("shopping")
async def handle_shopping(session, text: str, low: str) -> ToolResult:
    if not _cfg().get("shopping_enabled", True):
        return ToolResult()
    if not re.search(r"\b(einkauf(?:sliste)?|einkaufen|auf die liste|liste)\b", low):
        return ToolResult()
    if re.search(r"\b(zeig|was steht|lies|wie lautet|was habe ich)\b", low):
        items = db.list_assistant_items(kind="shopping", status="open", limit=50)
        if not items:
            return ToolResult(handled=True, text="Deine Einkaufsliste ist gerade leer.", emotion="calm")
        return ToolResult(handled=True, text="Auf deiner Einkaufsliste stehen: " + ", ".join(i["title"] for i in items) + ".", emotion="playful")
    if re.search(r"\b(leer(?:en)?|alles (?:gekauft|erledigt)|abhaken|streichen)\b", low):
        if re.search(r"\b(leer(?:en)?|alles (?:gekauft|erledigt))\b", low):
            n = 0
            for it in db.list_assistant_items(kind="shopping", status="open", limit=100):
                db.complete_assistant_item(it["id"]); n += 1
            return ToolResult(handled=True, text=f"Einkaufsliste geleert – {n} Einträge abgehakt." if n else "Die Einkaufsliste war schon leer.", emotion="playful")
        m = re.search(r"(?:streich(?:e)?|entfern(?:e)?|lösch(?:e)?|loesch(?:e)?)\s+(.+?)\s+(?:von|aus)\s+(?:der\s+)?einkaufsliste", low) or \
            re.search(r"(.+?)\s+(?:von|aus)\s+(?:der\s+)?einkaufsliste\s+(?:streichen|entfernen|löschen|loeschen|nehmen)", low)
        if m:
            needle = _clean_title(m.group(1))
            for it in db.list_assistant_items(kind="shopping", status="open", limit=100):
                if needle and (needle in it["title"].lower() or it["title"].lower() in needle):
                    db.complete_assistant_item(it["id"])
                    return ToolResult(handled=True, text=f"„{it['title']}“ steht jetzt nicht mehr auf der Einkaufsliste.", emotion="calm")
            return ToolResult(handled=True, text=f"„{needle}“ habe ich nicht auf der Einkaufsliste gefunden.", emotion="calm")
        return ToolResult(handled=True, text="Was soll ich von der Einkaufsliste streichen?", emotion="curious")
    # add items: both "Setz Milch auf die Einkaufsliste" and "Auf die Einkaufsliste: Milch, Brot"
    raw = None
    m = re.search(r"^(?:bitte\s+)?(?:setz(?:e)?|schreib(?:e)?|nimm|pack(?:e)?|brauche|kauf(?:e)?)\s+(.+?)\s+(?:auf|auf\s+die|zur|auf\s+zur)\s+(?:die\s+)?einkaufsliste\b", text, flags=re.I)
    if m:
        raw = m.group(1)
    if raw is None:
        m = re.search(r"^(?:bitte\s+)?(?:auf\s+die\s+einkaufsliste|einkaufsliste|einkaufen)\s*[:\-–]?\s*(?:setz(?:e)?|schreib(?:e)?|nimm|brauche|pack(?:e)?)?\s*(.+)$", text, flags=re.I)
        if m:
            raw = m.group(1)
    if raw is not None:
        raw = re.sub(r"\b(bitte|noch|auch|mal|setzen|setz|schreiben|schreib|nimm|packen|pack|hinzufügen|hinzufuegen)\b", " ", raw, flags=re.I)
        parts = [p.strip(" .,!?;:„“\"'") for p in re.split(r",| und | sowie ", raw) if p.strip(" .,!?;:")]
        parts = [p for p in parts if 1 < len(p) < 80]
        if not parts:
            return ToolResult(handled=True, text="Was soll ich auf die Einkaufsliste setzen?", emotion="curious")
        for p in parts:
            db.add_assistant_item("shopping", p)
        return ToolResult(handled=True, text="Auf die Einkaufsliste gesetzt: " + ", ".join(parts) + ".", emotion="playful", data={"items": parts})
    return ToolResult()


@tool("time_date")
async def handle_time(session, text: str, low: str) -> ToolResult:
    if re.search(r"\b(wie spät|wie spaet|wie viel uhr|wieviel uhr|uhrzeit)\b", low):
        now = datetime.now().astimezone()
        return ToolResult(handled=True, text=f"Es ist {now.strftime('%H:%M')} Uhr.", emotion="calm")
    if re.search(r"\b(welcher tag|welches datum|welcher wochentag|datum heute)\b", low):
        now = datetime.now().astimezone()
        days = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]
        months = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"]
        return ToolResult(handled=True, text=f"Heute ist {days[now.weekday()]}, der {now.day}. {months[now.month - 1]} {now.year}.", emotion="calm")
    return ToolResult()


@tool("weather")
async def handle_weather(session, text: str, low: str) -> ToolResult:
    if not _cfg().get("weather_enabled", True):
        return ToolResult()
    if not re.search(r"\b(wetter|wird es|regnet|regnen|temperatur|grad|sonnig|gewitter|schnee)\b", low):
        return ToolResult()
    if not re.search(r"\b(wie|was|wird|gibt|ist|soll|kann|recherchier(?:e)?|sag(?:e)? mir)\b", low):
        return ToolResult()
    place = "Esslingen am Neckar"
    m = re.search(r"\b(?:in|für|fuer)\s+([A-ZÄÖÜ][\wÄÖÜäöüß\-]+(?:\s+[A-ZÄÖÜ][\wÄÖÜäöüß\-]+){0,2})", text)
    if m and not re.search(r"(heute|morgen|übermorgen|uebermorgen)", m.group(1).lower()):
        place = m.group(1)
    day = "morgen" if re.search(r"\bmorgen\b", low) else "heute"
    try:
        async with httpx.AsyncClient(timeout=9, headers={"User-Agent": "VisibleAI/1.0"}) as client:
            geo = await client.get("https://geocoding-api.open-meteo.com/v1/search", params={"name": place, "count": 1, "language": "de", "format": "json"})
            g = geo.json().get("results") or []
            if not g:
                return ToolResult(handled=True, text=f"Den Ort {place} konnte ich für die Wetterabfrage nicht finden.", emotion="calm")
            lat, lon, name = g[0]["latitude"], g[0]["longitude"], g[0].get("name", place)
            wr = await client.get("https://api.open-meteo.com/v1/forecast", params={
                "latitude": lat, "longitude": lon, "current": "temperature_2m,apparent_temperature,weather_code,wind_speed_10m",
                "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max", "timezone": "Europe/Berlin", "forecast_days": 3,
            })
            w = wr.json()
        desc = {0: "klar", 1: "überwiegend klar", 2: "teilweise bewölkt", 3: "bedeckt", 45: "neblig", 48: "neblig mit Reif", 51: "leichter Nieselregen", 53: "Nieselregen", 55: "starker Nieselregen", 61: "leichter Regen", 63: "Regen", 65: "starker Regen", 71: "leichter Schneefall", 73: "Schneefall", 75: "starker Schneefall", 80: "Regenschauer", 81: "Schauer", 82: "starke Schauer", 95: "Gewitter", 96: "Gewitter mit Hagel", 99: "schweres Gewitter mit Hagel"}
        cur = w.get("current") or {}; daily = w.get("daily") or {}
        if day == "heute":
            i = 0
            label = "Heute"
            extra = f" Aktuell sind es {round(cur.get('temperature_2m', 0))} Grad und es fühlt sich wie {round(cur.get('apparent_temperature', 0))} Grad an."
        else:
            i = 1
            label = "Morgen"
            extra = ""
        tmax = daily.get("temperature_2m_max", [None] * 3)[i]; tmin = daily.get("temperature_2m_min", [None] * 3)[i]; code = daily.get("weather_code", [0] * 3)[i]; rain = daily.get("precipitation_probability_max", [None] * 3)[i]
        if tmax is None:
            return ToolResult(handled=True, text=f"Für {name} liegen gerade keine Wetterdaten vor.", emotion="calm")
        rain_txt = f" Die Regenwahrscheinlichkeit liegt bei etwa {int(rain)} Prozent." if rain is not None else ""
        return ToolResult(handled=True, text=f"In {name} ist es {label.lower()} {desc.get(int(code), 'wechselhaft')} mit {round(tmin)} bis {round(tmax)} Grad.{extra}{rain_txt}", emotion="calm", data={"source": "Open-Meteo"})
    except Exception:
        return ToolResult(handled=True, text="Die Wetterdaten sind gerade nicht erreichbar. Ich möchte dir nichts erfinden – versuchen wir es später noch einmal.", emotion="calm")


async def _research(query: str, max_sources: int = 3) -> tuple[list[dict], str | None]:
    """Orchestrated internet research without paid APIs: Google News RSS, Wikipedia (de) and DuckDuckGo Instant Answers."""
    q = re.sub(r"^(?:bitte\s+)?(?:recherchier(?:e)?|such(?:e)?\s+(?:im\s+(?:internet|web)\s+)?(?:nach)?|finde\s+(?:mal\s+)?heraus|informier(?:e)?\s+dich|google\s+mal)\s*(?:über|ueber|zu|nach)?\s*", "", query.strip(), flags=re.I).strip(" ?.!:")
    if len(q) < 3:
        return [], None
    results: list[dict] = []
    seen: set[str] = set()

    def add(title: str, url: str, snippet: str) -> None:
        title = re.sub(r"<[^>]+>", "", html.unescape(title or "")).strip()
        snippet = re.sub(r"<[^>]+>", "", html.unescape(snippet or "")).strip()
        url = html.unescape(url or "").strip()
        if not title or not snippet or not url.startswith("http"):
            return
        key = url.split("#")[0]
        if key in seen:
            return
        seen.add(key)
        results.append({"title": title[:180], "url": url, "snippet": snippet[:450]})

    headers = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36", "Accept-Language": "de-DE,de;q=0.9"}
    try:
        async with httpx.AsyncClient(timeout=11, follow_redirects=True, headers=headers) as client:
            # 1) Current news / general web pulse via Google News RSS (no API key, personal non-commercial use)
            try:
                r = await client.get("https://news.google.com/rss/search", params={"q": q, "hl": "de", "gl": "DE", "ceid": "DE:de"})
                if r.status_code == 200:
                    items = re.findall(r"<item>(.*?)</item>", r.text, flags=re.S)
                    for it in items[: max(1, max_sources - 1)]:
                        tm = re.search(r"<title>(.*?)</title>", it, flags=re.S); lm = re.search(r"<link>(.*?)</link>", it, flags=re.S)
                        pm = re.search(r"<pubDate>(.*?)</pubDate>", it, flags=re.S); sm = re.search(r'<source[^>]*>(.*?)</source>', it, flags=re.S)
                        if tm and lm:
                            src = (sm.group(1) if sm else "Google News")
                            dt = (pm.group(1) if pm else "")[:22]
                            add(tm.group(1), lm.group(1), f"{src} · {dt} · Titel: {re.sub(r'<[^>]+>', '', html.unescape(tm.group(1)))}")
                        if len(results) >= max(1, max_sources - 1):
                            break
            except Exception:
                pass
            # 2) Encyclopaedic background via German Wikipedia
            try:
                sr = await client.get("https://de.wikipedia.org/w/api.php", params={"action": "query", "list": "search", "srsearch": q, "format": "json", "srlimit": 2})
                hits = (sr.json().get("query", {}).get("search", []) if sr.status_code == 200 else [])
                for h in hits[:2]:
                    title = h.get("title", "")
                    summ = await client.get(f"https://de.wikipedia.org/api/rest_v1/page/summary/{urllib.parse.quote(title.replace(' ', '_'), safe='')}")
                    if summ.status_code == 200:
                        sd = summ.json()
                        page_url = (sd.get("content_urls", {}).get("desktop", {}) or {}).get("page") or f"https://de.wikipedia.org/wiki/{urllib.parse.quote(title.replace(' ', '_'))}"
                        add(sd.get("title", title), page_url, sd.get("extract", "")[:420])
            except Exception:
                pass
            # 3) DuckDuckGo Instant Answer (abstract + related topics)
            try:
                ia = await client.get("https://api.duckduckgo.com/", params={"q": q, "format": "json", "no_html": 1, "skip_disambig": 1})
                if ia.status_code == 200:
                    d = ia.json()
                    if d.get("AbstractText") and d.get("AbstractURL"):
                        add(d.get("Heading") or q, d["AbstractURL"], d["AbstractText"])
                    for t in (d.get("RelatedTopics") or [])[:6]:
                        if isinstance(t, dict) and t.get("Text") and t.get("FirstURL"):
                            add(t["Text"].split(" - ")[0], t["FirstURL"], t["Text"])
            except Exception:
                pass
            # 4) Fallback: DuckDuckGo HTML endpoint (works when not rate-limited)
            if not results:
                try:
                    r = await client.post("https://html.duckduckgo.com/html/", data={"q": q, "kl": "de-de"})
                    blocks = re.findall(r'class="result__a" href="([^"]+)"[^>]*>(.*?)</a>.*?class="result__snippet"[^>]*>(.*?)</a>', r.text, flags=re.S)
                    for href, title, snippet in blocks[:max_sources]:
                        if "uddg=" in href:
                            with contextlib_suppress():
                                href = urllib.parse.unquote(re.search(r"uddg=([^&]+)", href).group(1))
                        add(title, href, snippet)
                except Exception:
                    pass
    except Exception:
        pass
    return results[:max(1, max_sources)], q


class contextlib_suppress:
    def __enter__(self): return self
    def __exit__(self, *a): return True


@tool("web_research")
async def handle_research(session, text: str, low: str) -> ToolResult:
    if not _cfg().get("web_research_enabled", True):
        return ToolResult()
    if not re.search(r"\b(recherchier(?:e)?|such(?:e)?\s+(?:im\s+internet|im\s+web|online|nach)|internetrecherche|finde heraus|finde mal heraus|was gibt es neues|aktuelle(?:n|r|s)?\s+(?:nachrichten|informationen|stand)|google mal)\b", low):
        return ToolResult()
    maxs = int(_cfg().get("web_sources_max", 3) or 3)
    results, q = await _research(text, max_sources=max(1, min(5, maxs)))
    if not results:
        return ToolResult(handled=True, text="Ich habe dazu gerade keine verlässlichen Quellen im Netz gefunden. Formuliere die Frage gern etwas konkreter.", emotion="calm")
    from .llm import LLMError, llm_client
    src_lines = "\n".join(f"[{i+1}] {r['title']} – {r['snippet']} (Quelle: {r['url']})" for i, r in enumerate(results))
    prompt = (
        f"Rechercheergebnis zu „{q}“:\n{src_lines}\n\n"
        "Fasse in ein bis drei natürlich gesprochenen deutschen Sätzen zusammen, was die Quellen belegen. "
        "Nenne am Ende die Quellen kurz mit Domainnamen (z. B. 'Laut tagesschau.de …'). Wenn die Quellen die Frage nicht beantworten, sage das ehrlich. "
        "Erfinde nichts."
    )
    try:
        from . import config as _cfgmod
        _speaker = str(_cfgmod.active_persona().get("name") or "Mateo")
        summary = await llm_client.complete_chat([{"role": "system", "content": f"Du bist {_speaker}, ein hilfsbereiter, ehrlicher Rechercheassistent. Antworte ohne Markdown."}, {"role": "user", "content": prompt}], temperature=0.2, max_tokens=260, timeout=40)
        summary = (summary or "").strip()
    except (LLMError, Exception):
        summary = ""
    if not summary:
        summary = f"Laut {urllib.parse.urlparse(results[0]['url']).netloc}: {results[0]['snippet']}"
    return ToolResult(handled=True, text=summary, emotion="intellectual", sources=[{"title": r["title"], "url": r["url"]} for r in results])


@tool("esslingen_live")
async def handle_esslingen(session, text: str, low: str) -> ToolResult:
    if not re.search(r"\b(esslingen|abfahrt|abfahrten|bus|zug|bahn|s-bahn|stadtbahn|nächste(?:r|n)?\s+(?:bus|zug|bahn)|fahrplan)\b", low):
        return ToolResult()
    if not re.search(r"\b(abfahrt|abfahrten|nächste|naechste|wann fährt|wann faehrt|fahrplan|verspätung|verspaetung|bus|zug|bahn|stadtbahn)\b", low):
        return ToolResult()
    url = (_cfg().get("esslingen_live_url") or "").strip()
    if not url:
        return ToolResult(handled=True, text="Die Esslingen-Live-Abfahrtsquelle ist noch nicht eingerichtet. Trag die passende URL im Adminbereich unter Alltagsassistent ein, dann frage ich sie für dich ab – erfinden möchte ich keine Abfahrtszeiten.", emotion="calm")
    try:
        async with httpx.AsyncClient(timeout=8, follow_redirects=True) as client:
            r = await client.get(url)
            data = r.json()
        deps = data.get("departures") or data.get("abfahrten") or data.get("data") or (data if isinstance(data, list) else [])
        lines = []
        for d in deps[:5]:
            if not isinstance(d, dict):
                continue
            line = d.get("line") or d.get("linie") or d.get("route") or d.get("name") or ""
            dest = d.get("direction") or d.get("destination") or d.get("ziel") or d.get("towards") or ""
            when = d.get("departure") or d.get("time") or d.get("zeit") or d.get("planned") or d.get("when") or ""
            delay = d.get("delay") or d.get("verspaetung") or 0
            lines.append(f"{line} nach {dest} um {when}" + (f" mit {delay} Minuten Verspätung" if delay else ""))
        if not lines:
            return ToolResult(handled=True, text="Die Esslingen-Live-Schnittstelle hat geantwortet, aber ich konnte darin keine Abfahrten erkennen. Prüf bitte das Antwortformat der konfigurierten URL.", emotion="calm")
        return ToolResult(handled=True, text="Die nächsten Abfahrten: " + "; ".join(lines) + ".", emotion="playful", data={"source": url})
    except Exception:
        return ToolResult(handled=True, text="Die Esslingen-Live-Abfahrtsdaten sind gerade nicht erreichbar. Ich habe keine aktuellen Zeiten für dich.", emotion="calm")


@tool("home_assistant_control")
async def handle_ha_control(session, text: str, low: str) -> ToolResult:
    cfg = config.load_config().get("home_assistant", {})
    if not cfg.get("enabled"):
        return ToolResult()
    if not re.search(r"\b(schalte|schalte|mach|stelle|dreh|dimme|öffne|oeffne|schließe|schliesse|aktiviere|deaktiviere)\b", low):
        return ToolResult()
    if not re.search(r"\b(licht|lampe|heizung|thermostat|steckdose|rollladen|jalousie|vorhang|klimaanlage|ventilator|szene)\b", low):
        return ToolResult()
    if not cfg.get("allow_control"):
        return ToolResult(handled=True, text="Die Home-Assistant-Steuerung ist nicht freigegeben – ich darf nur Zustände lesen. Im Adminbereich kannst du die Steuerung ausdrücklich erlauben.", emotion="calm")
    url = (cfg.get("url") or "").rstrip("/"); token = cfg.get("token") or ""
    if not url or not token:
        return ToolResult(handled=True, text="Für Home Assistant fehlen URL oder Token.", emotion="calm")
    states = await home_assistant.states(force=True)
    if not states:
        return ToolResult(handled=True, text="Home Assistant ist gerade nicht erreichbar; ich habe nichts geschaltet.", emotion="concerned")
    room_words = ["wohnzimmer", "küche", "kueche", "schlafzimmer", "bad", "flur", "esszimmer", "balkon", "büro", "buero", "kinderzimmer", "garage", "garten"]
    room = next((w for w in room_words if w in low), None)
    dom = "light" if re.search(r"\b(licht|lampe)\b", low) else ("climate" if re.search(r"\b(heizung|thermostat|klimaanlage)\b", low) else ("cover" if re.search(r"\b(rollladen|jalousie|vorhang)\b", low) else "switch"))
    cands = []
    for s in states:
        eid = s.get("entity_id", ""); d = eid.split(".")[0]
        if d != dom:
            continue
        name = ((s.get("attributes") or {}).get("friendly_name") or eid).lower()
        score = 0
        if room and room.replace("ü", "ue") in name.replace("ü", "ue"):
            score += 3
        if dom == "light" and any(w in name for w in ("licht", "lampe", "deckenlicht", "stehlampe")):
            score += 1
        cands.append((score, s))
    cands.sort(key=lambda x: -x[0])
    if not cands or (room and cands[0][0] == 0):
        return ToolResult(handled=True, text=f"Ich habe kein passendes Gerät für diese Anfrage gefunden{(' im ' + room) if room else ''}. Ich habe nichts geschaltet – du kannst den Gerätenamen in Home Assistant prüfen.", emotion="calm")
    ent = cands[0][1]; eid = ent["entity_id"]; fname = (ent.get("attributes") or {}).get("friendly_name") or eid
    service = None; payload: dict = {"entity_id": eid}
    if dom == "climate":
        mt = re.search(r"(\d{1,2}(?:[.,]\d)?)\s*(?:grad|celsius|°)", low)
        if mt:
            service = "set_temperature"; payload["temperature"] = float(mt.group(1).replace(",", "."))
        elif re.search(r"\b(aus|ab|ausschalten)\b", low):
            service = "turn_off"
        elif re.search(r"\b(an|ein|einschalten)\b", low):
            service = "turn_on"
    elif dom == "cover":
        service = "open_cover" if re.search(r"\b(auf|öffne|oeffne|hoch)\b", low) else ("close_cover" if re.search(r"\b(zu|schließe|schliesse|runter)\b", low) else None)
    else:
        if re.search(r"\b(aus|ab|ausschalten|deaktiviere|dunkel)\b", low):
            service = "turn_off"
        elif re.search(r"\b(an|ein|einschalten|aktiviere|hell)\b", low):
            service = "turn_on"
    if not service:
        return ToolResult(handled=True, text=f"Was genau soll ich mit „{fname}“ machen – an- oder ausschalten?", emotion="curious")
    try:
        async with httpx.AsyncClient(timeout=8) as client:
            r = await client.post(f"{url}/api/services/{dom}/{service}", headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"}, json=payload)
            if r.status_code >= 400:
                return ToolResult(handled=True, text=f"Home Assistant hat den Befehl für „{fname}“ abgelehnt (HTTP {r.status_code}). Ich habe nichts verändert.", emotion="concerned")
        db.log_event("ha_service_called", {"entity_id": eid, "service": f"{dom}.{service}", "profile": db.get_active_profile()})
        return ToolResult(handled=True, text=f"Erledigt: Ich habe „{fname}“ über Home Assistant {'eingestellt' if service == 'set_temperature' else ('geöffnet' if service == 'open_cover' else ('geschlossen' if service == 'close_cover' else 'geschaltet'))}.", emotion="playful")
    except Exception:
        return ToolResult(handled=True, text=f"Home Assistant war nicht erreichbar – „{fname}“ wurde nicht geschaltet.", emotion="concerned")


@tool("scene_outfit_display")
async def handle_scene_outfit(session, text: str, low: str) -> ToolResult:
    # scene changes
    scene_map = {"wohnzimmer": "living", "sofa": "sofa", "balkon": "balcony", "küche": "kitchen", "kueche": "kitchen", "kochbereich": "kitchen"}
    if re.search(r"\b(geh|zieh|wechsle|setz|setze|bring|pack|nimm)\b.*\b(wohnzimmer|sofaecke|sofa|balkon|küche|kueche)\b", low) or re.search(r"\b(zeig(?:e)? mir (?:das|den) (?:wohnzimmer|balkon|küche|kueche|sofa))\b", low):
        sc = next((v for k, v in scene_map.items() if k in low and re.search(r"\b(geh|zieh|wechsle|setz|setze|bring|pack|nimm|zeig|zeige)\b", low)), None)
        if sc:
            await session.send({"type": "set_client", "key": "scene", "value": sc})
            names = {"living": "mediterranen Wohnzimmer", "sofa": "auf dem Sofa", "balcony": "auf dem Balkon", "kitchen": "in der Küche"}
            return ToolResult(handled=True, text=f"Gerne, wir sind jetzt {names.get(sc, sc)}. Mode liegt bereits vor – ganz entspannt.", emotion="playful")

    # Virtual wardrobe (looks): explicit clothing-change intent required to avoid accidental changes.
    looks = [
        ("artistic", r"\b(aktstudie|aktfoto|aktbild|künstlerisch|kuenstlerisch|nackt|nude|ohne kleidung|desnudo)\b", "die ästhetische Aktstudie"),
        ("boxers", r"\b(boxershorts?|boxer|unterhose|unterhosen|unterwäsche|unterwaesche)\b", "die körperbetonten Boxershorts"),
        ("swim", r"\b(badehose|badekleidung|schwimmhose|badeshorts|bañador|banador)\b", "die Badehose"),
        ("shirtless", r"\b(oberkörperfrei|oberkoerperfrei|oben ohne|ohne shirt|ohne t-shirt|ohne hemd|shirtless|nackte brust|nackter oberkörper|sin camiseta)\b", "den Look ohne Shirt"),
        ("relaxed", r"\b(entspannte sitzpose|sitzpose|arme hinter dem kopf|hände hinter dem kopf|haende hinter dem kopf|hinter dem kopf verschränkt|achseln|achselhaare|relaxed)\b", "die entspannte Sitzpose"),
        ("sleep", r"\b(schlafanzug|schlafbekleidung|schlafkleidung|nachtwäsche|nachtwaesche|pyjama|pajama|schlafshirt|nachtgewand)\b", "die bequeme Schlafbekleidung"),
        ("freizeit", r"\b(standard.?look|standard.?outfit|freizeit.?look|muskelshirt|tanktop|standard.?kleidung)\b", "wieder den Standard-Look mit Muskelshirt und Shorts"),
    ]
    private_only = {"shirtless", "relaxed", "boxers", "swim", "artistic"}
    look_names = {"shirtless": "ohne Shirt", "relaxed": "die entspannte Sitzpose", "boxers": "Boxershorts", "swim": "Badehose", "sleep": "Schlafbekleidung", "artistic": "Aktstudie", "freizeit": "Standard-Look"}
    change_intent = re.search(r"\b(zieh|anzieh|anziehen|ausziehen|wechsel|wechsle|wechseln|nimm|trag|trage|zeig|zeige|will|möchte|moechte|bitte|garderobe|outfit|look|kleidung|umziehen|probier|probieren|sieh|sehen)\b", low)
    wardrobe_word = re.search(r"\b(garderobe|outfit|look|kleidung|kleider|anziehen|umziehen)\b", low)
    for lid, pat, label in looks:
        if re.search(pat, low) and (change_intent or wardrobe_word):
            if lid in private_only and not getattr(session, "private_mode", False):
                return ToolResult(handled=True, text="Diesen Look zeige ich nur im Privatmodus. Aktiviere zuerst den privaten Modus – dann ziehe ich ihn dir gern an.", emotion="calm")
            if lid == "artistic" and not getattr(session, "private_mode", False):
                return ToolResult(handled=True, text="Die Aktstudie ist nur im Privatmodus verfügbar.", emotion="calm")
            await session.send({"type": "set_client", "key": "outfit", "value": lid})
            if lid == "artistic":
                msg = "Gut – ich wechsle in die ästhetische Aktstudie. Der Intimbereich bleibt dabei dezent mit einem Leinentuch verdeckt."
            elif lid == "freizeit":
                msg = "Alles klar, ich wechsle zurück in meinen Standard-Look mit weißem Muskelshirt und Sommershorts."
            else:
                msg = f"Gerne, ich wechsle in {look_names.get(lid, label)}. Wie gefällt es dir?"
            return ToolResult(handled=True, text=msg, emotion="playful")

    if re.search(r"\b(setz dich|hinsetzen|sitzend|ganzkörper|ganzkoerper|steh auf|aufstehen|stehend|stell dich hin|näher ran|nahaufnahme|nur gesicht|oberkörper|oberkoerper)\b", low):
        if re.search(r"\b(setz dich|hinsetzen|sitzend)\b", low):
            val, label = "seated", "Ich setze mich."
        elif re.search(r"\b(steh auf|aufstehen|stehend|stell dich hin)\b", low):
            val, label = "standing", "Ich stehe auf."
        elif re.search(r"\b(nur gesicht|nahaufnahme)\b", low):
            val, label = "face", "Gut, ganz nah."
        elif re.search(r"\b(oberkörper|oberkoerper)\b", low):
            val, label = "upper", "Gut, Oberkörper."
        else:
            val, label = "auto", "Ich wechsle die Perspektive."
        await session.send({"type": "set_client", "key": "display_mode", "value": val})
        return ToolResult(handled=True, text=label + " Sag Bescheid, wenn ich mich wieder anders hinsetzen soll.", emotion="playful")
    if re.search(r"\b(abendstimmung|abendmodus|mach es gemütlich|mach es gemuetlich|tagmodus|tageslicht|dunkelmodus)\b", low):
        if re.search(r"\b(tagmodus|tageslicht|hell)\b", low):
            await session.send({"type": "set_client", "key": "time_mood", "value": "day"}); return ToolResult(handled=True, text="Ich mache es hell und freundlich – wie ein sonniger Nachmittag in Valencia.", emotion="playful")
        await session.send({"type": "set_client", "key": "time_mood", "value": "evening"}); return ToolResult(handled=True, text="Abendstimmung ist an. Warmes Licht, ein Glas Rotwein für dich – und ich bleibe bei dir.", emotion="calm")
    return ToolResult()

async def maybe_handle(session, text: str) -> ToolResult:
    """Run registered tools in order; first handled result wins and is tagged with its tool name."""
    low = (text or "").lower()
    for name, fn in TOOL_REGISTRY:
        try:
            res = await fn(session, text, low)
        except Exception as exc:  # a broken optional tool must never block the conversation
            log.warning("tool %s failed: %s", name, exc)
            continue
        if res and res.handled:
            res.data = {**res.data, "tool": name}
            return res
    return ToolResult()

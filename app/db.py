"""SQLite persistence: conversations, messages, long-term memories and paired devices."""
from __future__ import annotations

import contextvars
import json
import re
import sqlite3
import threading
import time
import uuid
from datetime import datetime, timezone

from .config import DB_PATH, now_iso

_init_lock = threading.Lock()
_initialized = False
_active_profile: contextvars.ContextVar[str] = contextvars.ContextVar("visible_profile", default="marco")
_active_avatar: contextvars.ContextVar[str] = contextvars.ContextVar("visible_avatar_scope", default="")
DEFAULT_PROFILES = [("marco", "Marco"), ("niels", "Niels")]


def set_active_profile(pid: str | None) -> str:
    """Select the profile (marco/niels) for all memory, conversation and vocabulary operations in this context."""
    pid = (pid or "marco").strip().lower()
    if pid not in ("marco", "niels"):
        pid = "marco"
    _active_profile.set(pid)
    # A plain profile selection uses the shared/default (Mateo) scope until an
    # avatar context is set explicitly; keeps older admin/profile callers intact.
    _active_avatar.set("")
    return pid


def get_active_profile() -> str:
    return _active_profile.get()


def set_active_avatar(avatar: str | None) -> str:
    """Scope conversations, memories and vocabulary to the selected avatar."""
    aid = re.sub(r"[^a-z0-9_]", "", (avatar or "").strip().lower())[:40]
    if aid in ("", "mateo"):
        aid = ""
    _active_avatar.set(aid)
    return aid


def get_active_avatar() -> str:
    return _active_avatar.get()


def _avatar_scope() -> str:
    """Storage profile key: base profile for default Mateo, separate namespace per other avatar."""
    base = get_active_profile()
    aid = get_active_avatar()
    return f"{base}::{aid}" if aid else base

SCHEMA = """
CREATE TABLE IF NOT EXISTS conversations (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL DEFAULT 'Gespräch',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    archived INTEGER NOT NULL DEFAULT 0,
    profile TEXT NOT NULL DEFAULT 'marco'
);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id TEXT NOT NULL,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    created_at TEXT NOT NULL,
    meta TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS idx_messages_conv ON messages(conversation_id, id);
CREATE TABLE IF NOT EXISTS memories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    content TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'fakt',
    importance INTEGER NOT NULL DEFAULT 3,
    pinned INTEGER NOT NULL DEFAULT 0,
    source TEXT NOT NULL DEFAULT 'dialog',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    profile TEXT NOT NULL DEFAULT 'marco',
    memory_type TEXT NOT NULL DEFAULT 'fact',
    actor TEXT NOT NULL DEFAULT '',
    confidence REAL NOT NULL DEFAULT 1.0,
    source_ref TEXT NOT NULL DEFAULT '',
    event_at TEXT NOT NULL DEFAULT '',
    superseded INTEGER NOT NULL DEFAULT 0,
    last_recalled_at TEXT NOT NULL DEFAULT '',
    subject_key TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS devices (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    platform TEXT NOT NULL DEFAULT '',
    token_hash TEXT NOT NULL UNIQUE,
    mode TEXT NOT NULL DEFAULT 'auto',
    created_at TEXT NOT NULL,
    last_seen TEXT NOT NULL,
    revoked INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    kind TEXT NOT NULL,
    data TEXT NOT NULL DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS vocab (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    spanish TEXT NOT NULL,
    german TEXT NOT NULL,
    example_es TEXT NOT NULL DEFAULT '',
    example_de TEXT NOT NULL DEFAULT '',
    topic TEXT NOT NULL DEFAULT 'alltag',
    level TEXT NOT NULL DEFAULT 'A1',
    status TEXT NOT NULL DEFAULT 'new',
    strength REAL NOT NULL DEFAULT 0,
    interval_days REAL NOT NULL DEFAULT 0,
    due_at TEXT,
    reviews INTEGER NOT NULL DEFAULT 0,
    correct INTEGER NOT NULL DEFAULT 0,
    wrong INTEGER NOT NULL DEFAULT 0,
    last_reviewed TEXT,
    last_introduced TEXT,
    notes TEXT NOT NULL DEFAULT '',
    source TEXT NOT NULL DEFAULT 'curriculum',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    profile TEXT NOT NULL DEFAULT 'marco'
);
CREATE TABLE IF NOT EXISTS learning_state (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS profiles (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS assistant_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    profile TEXT NOT NULL DEFAULT 'marco',
    kind TEXT NOT NULL,
    title TEXT NOT NULL,
    detail TEXT NOT NULL DEFAULT '',
    due_at TEXT,
    status TEXT NOT NULL DEFAULT 'open',
    notified INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_assistant_profile_kind ON assistant_items(profile, kind, status, due_at);
"""

VOCAB_CURRICULUM = [
    # (spanish, german, example_es, example_de, topic, level)
    ("¡Hola!", "Hallo!", "¡Hola, Mateo! ¿Qué tal?", "Hallo, Mateo! Wie geht's?", "begrüßung", "A1"),
    ("¡Buenos días!", "Guten Morgen!", "¡Buenos días, guapo! ¿Has dormido bien?", "Guten Morgen, Süßer! Hast du gut geschlafen?", "begrüßung", "A1"),
    ("¡Buenas tardes!", "Guten Nachmittag!", "¡Buenas tardes! ¿Tomamos un café?", "Guten Nachmittag! Trinken wir einen Kaffee?", "begrüßung", "A1"),
    ("¡Buenas noches!", "Gute Nacht!", "¡Buenas noches! Descansa mucho.", "Gute Nacht! Ruh dich gut aus.", "begrüßung", "A1"),
    ("¿Qué tal?", "Wie geht's?", "¿Qué tal tu día hoy?", "Wie war dein Tag heute?", "begrüßung", "A1"),
    ("Hasta luego", "Bis später", "Hasta luego, nos vemos en la cocina.", "Bis später, wir sehen uns in der Küche.", "begrüßung", "A1"),
    ("Mucho gusto", "Freut mich", "Mucho gusto, soy Mateo.", "Freut mich, ich bin Mateo.", "begrüßung", "A1"),
    ("Gracias", "Danke", "Gracias por tu ayuda.", "Danke für deine Hilfe.", "höflichkeit", "A1"),
    ("Por favor", "Bitte", "Un vaso de agua, por favor.", "Ein Glas Wasser, bitte.", "höflichkeit", "A1"),
    ("De nada", "Gern geschehen", "De nada, para eso están los amigos.", "Gern geschehen, dafür sind Freunde da.", "höflichkeit", "A1"),
    ("Lo siento", "Es tut mir leid", "Lo siento, no era mi intención.", "Es tut mir leid, das war nicht meine Absicht.", "höflichkeit", "A2"),
    ("Vale", "Okay / alles klar", "Vale, vamos a hacerlo juntos.", "Okay, machen wir es zusammen.", "alltag", "A1"),
    ("Venga", "Na komm / los geht's", "Venga, que tú puedes.", "Komm schon, du schaffst das.", "alltag", "A1"),
    ("Claro", "Klar / natürlich", "Claro que sí, me encanta.", "Na klar, ich liebe es.", "alltag", "A1"),
    ("Tener ganas de", "Lust haben auf", "Tengo ganas de cocinar contigo.", "Ich habe Lust, mit dir zu kochen.", "alltag", "A2"),
    ("La sobremesa", "das gemütliche Beisammensein nach dem Essen", "La sobremesa es sagrada en España.", "Die Sobremesa ist in Spanien heilig.", "alltag", "B1"),
    ("Cocinar", "kochen", "Hoy cocinamos juntos.", "Heute kochen wir zusammen.", "kochen", "A1"),
    ("La sartén", "die Pfanne", "Pon el aceite en la sartén.", "Gib das Öl in die Pfanne.", "kochen", "A2"),
    ("El aceite de oliva", "das Olivenöl", "El aceite de oliva es la base de nuestra cocina.", "Olivenöl ist die Basis unserer Küche.", "kochen", "A2"),
    ("La cebolla", "die Zwiebel", "Corta la cebolla en trozos pequeños.", "Schneide die Zwiebel in kleine Stücke.", "kochen", "A2"),
    ("El ajo", "der Knoblauch", "Me encanta el ajo, pero hoy poquito.", "Ich liebe Knoblauch, aber heute nur wenig.", "kochen", "A2"),
    ("Probar", "probieren / kosten", "Tienes que probar esta sopa.", "Du musst diese Suppe probieren.", "kochen", "A2"),
    ("¡Que aproveche!", "Guten Appetit!", "¡Que aproveche! Está recién hecho.", "Guten Appetit! Es ist frisch gemacht.", "kochen", "A1"),
    ("Está delicioso", "Es ist köstlich", "Está delicioso, de verdad.", "Es ist wirklich köstlich.", "kochen", "A2"),
    ("Picante", "scharf", "¿Te gusta el picante?", "Magst du es scharf?", "kochen", "A2"),
    ("La receta", "das Rezept", "Esta receta es de mi abuela.", "Dieses Rezept ist von meiner Großmutter.", "kochen", "A2"),
    ("La compra", "der Einkauf", "Voy a hacer la compra al mercado.", "Ich gehe auf dem Markt einkaufen.", "einkaufen", "A2"),
    ("El mercado", "der Markt", "El mercado abre por la mañana.", "Der Markt öffnet morgens.", "einkaufen", "A1"),
    ("¿Cuánto cuesta?", "Was kostet das?", "¿Cuánto cuesta el kilo de tomates?", "Was kostet das Kilo Tomaten?", "einkaufen", "A1"),
    ("Barato", "günstig", "La fruta del mercado es muy barata.", "Das Obst auf dem Markt ist sehr günstig.", "einkaufen", "A1"),
    ("La bolsa", "die Tasche / Tüte", "¿Quieres una bolsa?", "Möchtest du eine Tüte?", "einkaufen", "A1"),
    ("Pagar", "bezahlen", "¿Dónde puedo pagar?", "Wo kann ich bezahlen?", "einkaufen", "A1"),
    ("El viaje", "die Reise", "¡Buen viaje! Disfruta mucho.", "Gute Reise! Genieß es sehr.", "reisen", "A2"),
    ("La playa", "der Strand", "Vamos a la playa por la tarde.", "Wir gehen nachmittags an den Strand.", "reisen", "A1"),
    ("El billete", "das Ticket", "¿Tienes el billete de tren?", "Hast du die Zugfahrkarte?", "reisen", "A2"),
    ("¿Dónde está...?", "Wo ist...?", "¿Dónde está la estación?", "Wo ist der Bahnhof?", "reisen", "A1"),
    ("Perderse", "sich verlaufen", "Creo que nos hemos perdido.", "Ich glaube, wir haben uns verlaufen.", "reisen", "A2"),
    ("Me encanta", "Ich liebe es / es begeistert mich", "Me encanta tu sonrisa.", "Ich liebe dein Lächeln.", "gefühle", "A1"),
    ("Estoy cansado", "Ich bin müde", "Estoy cansado, pero feliz.", "Ich bin müde, aber glücklich.", "gefühle", "A1"),
    ("Tengo hambre", "Ich habe Hunger", "Tengo hambre, ¿qué cocinamos?", "Ich habe Hunger, was kochen wir?", "gefühle", "A1"),
    ("Echar de menos", "vermissen", "Te echo de menos cuando no estás.", "Ich vermisse dich, wenn du nicht da bist.", "gefühle", "B1"),
    ("Poco a poco", "Schritt für Schritt", "Poco a poco vas hablando mejor.", "Schritt für Schritt sprichst du besser.", "gefühle", "A2"),
    ("Ánimo", "Kopf hoch / Mut!", "¡Ánimo, mañana será otro día!", "Kopf hoch, morgen ist ein neuer Tag!", "gefühle", "A2"),
    ("Vale la pena", "Es lohnt sich", "Aprender español vale la pena.", "Spanisch zu lernen lohnt sich.", "gefühle", "B1"),
]


def _connect() -> sqlite3.Connection:
    con = sqlite3.connect(str(DB_PATH), timeout=15, isolation_level=None)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA busy_timeout=8000")
    con.execute("PRAGMA foreign_keys=ON")
    return con


def init_db() -> None:
    global _initialized
    with _init_lock:
        if _initialized:
            return
        con = _connect()
        try:
            con.executescript(SCHEMA)
            # --- additive migrations for databases created by earlier versions
            for table, coldef in (
                ("conversations", "profile TEXT NOT NULL DEFAULT 'marco'"),
                ("memories", "profile TEXT NOT NULL DEFAULT 'marco'"),
                ("memories", "memory_type TEXT NOT NULL DEFAULT 'fact'"),
                ("memories", "actor TEXT NOT NULL DEFAULT ''"),
                ("memories", "confidence REAL NOT NULL DEFAULT 1.0"),
                ("memories", "source_ref TEXT NOT NULL DEFAULT ''"),
                ("memories", "event_at TEXT NOT NULL DEFAULT ''"),
                ("memories", "superseded INTEGER NOT NULL DEFAULT 0"),
                ("memories", "last_recalled_at TEXT NOT NULL DEFAULT ''"),
                ("memories", "subject_key TEXT NOT NULL DEFAULT ''"),
                ("vocab", "profile TEXT NOT NULL DEFAULT 'marco'"),
                ("devices", "profile TEXT NOT NULL DEFAULT 'marco'"),
                ("devices", "private INTEGER NOT NULL DEFAULT 0"),
            ):
                cols = [r["name"] for r in con.execute(f"PRAGMA table_info({table})").fetchall()]
                if coldef.split()[0] not in cols:
                    con.execute(f"ALTER TABLE {table} ADD COLUMN {coldef}")
            con.execute("DROP INDEX IF EXISTS idx_memories_norm")
            con.execute("DROP INDEX IF EXISTS idx_vocab_spanish")
            con.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_memories_profile_norm ON memories(profile, lower(trim(content)))")
            con.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_vocab_profile_spanish ON vocab(profile, lower(trim(spanish)))")
            ts = now_iso()
            for pid, pname in DEFAULT_PROFILES:
                con.execute("INSERT OR IGNORE INTO profiles(id,name,created_at) VALUES(?,?,?)", (pid, pname, ts))
                all_mem = con.execute("SELECT content, category, importance, pinned, source, created_at, updated_at FROM memories WHERE profile=?", (pid,)).fetchall()
                row = con.execute("SELECT id FROM conversations WHERE archived=0 AND profile=? ORDER BY created_at DESC LIMIT 1", (pid,)).fetchone()
                if row is None:
                    cid = uuid.uuid4().hex[:12]
                    con.execute("INSERT INTO conversations(id,title,created_at,updated_at,profile) VALUES(?,?,?,?,?)", (cid, f"Gespräch mit Mateo ({pname})", ts, ts, pid))
                for es, de, ex_es, ex_de, topic, level in VOCAB_CURRICULUM:
                    con.execute(
                        "INSERT OR IGNORE INTO vocab(spanish,german,example_es,example_de,topic,level,created_at,updated_at,profile) VALUES(?,?,?,?,?,?,?,?,?)",
                        (es, de, ex_es, ex_de, topic, level, ts, ts, pid),
                    )
        finally:
            con.close()
        _initialized = True


def list_profiles() -> list[dict]:
    init_db()
    con = _connect()
    try:
        return [dict(r) for r in con.execute("SELECT id,name FROM profiles ORDER BY CASE id WHEN 'marco' THEN 0 WHEN 'niels' THEN 1 ELSE 2 END").fetchall()]
    finally:
        con.close()


def rename_profile(pid: str, name: str) -> None:
    init_db()
    con = _connect()
    try:
        con.execute("UPDATE profiles SET name=? WHERE id=?", ((name or pid).strip()[:60], pid))
    finally:
        con.close()


# ----------------------------------------------------------------------------
# Free-form data for UI / client (per profile)
# ----------------------------------------------------------------------------
def get_profile_data(key: str, default=None):
    try:
        raw = get_state("data:" + key, "")
        return json.loads(raw) if raw else default
    except Exception:
        return default


def set_profile_data(key: str, value) -> None:
    set_state("data:" + key, json.dumps(value, ensure_ascii=False))


# ----------------------------------------------------------------------------
# Alltagsassistent items: tasks, reminders, shopping, calendar, timers
# ----------------------------------------------------------------------------
def add_assistant_item(kind: str, title: str, detail: str = "", due_at: str | None = None) -> dict:
    init_db()
    con = _connect()
    try:
        ts = now_iso(); pid = get_active_profile()
        if kind == "shopping":
            existing = con.execute("SELECT * FROM assistant_items WHERE profile=? AND kind='shopping' AND status='open' AND lower(title)=lower(?)", (pid, title.strip()[:400])).fetchone()
            if existing:
                return dict(existing)
        cur = con.execute(
            "INSERT INTO assistant_items(profile,kind,title,detail,due_at,status,notified,created_at,updated_at) VALUES(?,?,?,?,?,'open',0,?,?)",
            (pid, kind, title.strip()[:400], detail.strip()[:1000], due_at, ts, ts),
        )
        return dict(con.execute("SELECT * FROM assistant_items WHERE id=?", (cur.lastrowid,)).fetchone())
    finally:
        con.close()


def list_assistant_items(kind: str = "", status: str = "open", limit: int = 100) -> list[dict]:
    init_db()
    con = _connect()
    try:
        sql = "SELECT * FROM assistant_items WHERE profile=?"; args: list = [get_active_profile()]
        if kind:
            sql += " AND kind=?"; args.append(kind)
        if status:
            sql += " AND status=?"; args.append(status)
        sql += " ORDER BY CASE WHEN due_at IS NULL THEN 1 ELSE 0 END, due_at ASC, id ASC LIMIT ?"
        args.append(limit)
        return [dict(r) for r in con.execute(sql, args).fetchall()]
    finally:
        con.close()


def complete_assistant_item(item_id: int) -> dict | None:
    con = _connect()
    try:
        con.execute("UPDATE assistant_items SET status='done', updated_at=? WHERE id=? AND profile=?", (now_iso(), item_id, get_active_profile()))
        row = con.execute("SELECT * FROM assistant_items WHERE id=?", (item_id,)).fetchone()
        return _row(row)
    finally:
        con.close()


def delete_assistant_item(item_id: int) -> bool:
    con = _connect()
    try:
        return con.execute("DELETE FROM assistant_items WHERE id=? AND profile=?", (item_id, get_active_profile())).rowcount > 0
    finally:
        con.close()


def due_notifications() -> list[dict]:
    """Open reminders/calendar items whose due time has passed and which were not yet pushed."""
    init_db()
    now = datetime.now(timezone.utc).replace(tzinfo=None).strftime("%Y-%m-%dT%H:%M:%S")
    con = _connect()
    try:
        rows = con.execute(
            "SELECT * FROM assistant_items WHERE profile=? AND kind IN ('reminder','calendar','timer') AND status='open' AND notified=0 AND due_at IS NOT NULL AND due_at<=? ORDER BY due_at ASC LIMIT 10",
            (get_active_profile(), now),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        con.close()


def mark_notified(item_id: int) -> None:
    con = _connect()
    try:
        con.execute("UPDATE assistant_items SET notified=1, status=CASE WHEN kind='timer' THEN 'done' ELSE status END WHERE id=?", (item_id,))
    finally:
        con.close()


def _row(row: sqlite3.Row | None) -> dict | None:
    return dict(row) if row is not None else None


# ----------------------------------------------------------------------------
# Conversations & messages (strictly scoped to the active profile)
# ----------------------------------------------------------------------------
def active_conversation() -> dict:
    init_db()
    pid = _avatar_scope()
    con = _connect()
    try:
        row = con.execute("SELECT * FROM conversations WHERE archived=0 AND profile=? ORDER BY created_at DESC LIMIT 1", (pid,)).fetchone()
        if row is None:
            cid = uuid.uuid4().hex[:12]; ts = now_iso()
            con.execute("INSERT INTO conversations(id,title,created_at,updated_at,profile) VALUES(?,?,?,?,?)", (cid, "Gespräch", ts, ts, pid))
            row = con.execute("SELECT * FROM conversations WHERE id=?", (cid,)).fetchone()
        return dict(row)
    finally:
        con.close()


def new_conversation(title: str = "", profile: str | None = None) -> dict:
    init_db()
    pid = (profile or _avatar_scope()).lower()
    con = _connect()
    try:
        ts = now_iso()
        con.execute("BEGIN IMMEDIATE")
        con.execute("UPDATE conversations SET archived=1 WHERE archived=0 AND profile=?", (pid,))
        cid = uuid.uuid4().hex[:12]
        con.execute("INSERT INTO conversations(id,title,created_at,updated_at,profile) VALUES(?,?,?,?,?)", (cid, title or "Gespräch", ts, ts, pid))
        con.execute("COMMIT")
        return dict(con.execute("SELECT * FROM conversations WHERE id=?", (cid,)).fetchone())
    finally:
        con.close()


def rename_conversation(cid: str, title: str) -> None:
    con = _connect()
    try:
        con.execute("UPDATE conversations SET title=?, updated_at=? WHERE id=?", (title.strip()[:120] or "Gespräch", now_iso(), cid))
    finally:
        con.close()


def list_conversations(include_archived: bool = True, limit: int = 50, profile: str | None = None) -> list[dict]:
    init_db()
    pid = (profile or _avatar_scope()).lower()
    con = _connect()
    try:
        q = "SELECT c.*, (SELECT COUNT(*) FROM messages m WHERE m.conversation_id=c.id) AS message_count FROM conversations c WHERE c.profile=?"
        if not include_archived:
            q += " AND c.archived=0"
        q += " ORDER BY c.created_at DESC LIMIT ?"
        return [dict(r) for r in con.execute(q, (pid, limit)).fetchall()]
    finally:
        con.close()


def add_message(conversation_id: str, role: str, content: str, meta: dict | None = None) -> int:
    init_db()
    con = _connect()
    try:
        ts = now_iso()
        cur = con.execute(
            "INSERT INTO messages(conversation_id, role, content, created_at, meta) VALUES(?,?,?,?,?)",
            (conversation_id, role, content, ts, json.dumps(meta or {}, ensure_ascii=False)),
        )
        con.execute("UPDATE conversations SET updated_at=? WHERE id=?", (ts, conversation_id))
        return int(cur.lastrowid)
    finally:
        con.close()


def set_message_meta(message_id: int, meta: dict) -> None:
    init_db()
    con = _connect()
    try:
        con.execute("UPDATE messages SET meta=? WHERE id=?", (json.dumps(meta or {}, ensure_ascii=False), int(message_id)))
    finally:
        con.close()


def get_messages(conversation_id: str, limit: int = 200, ascending: bool = True) -> list[dict]:
    init_db()
    con = _connect()
    try:
        if ascending:
            rows = con.execute(
                "SELECT * FROM (SELECT * FROM messages WHERE conversation_id=? ORDER BY id DESC LIMIT ?) ORDER BY id ASC",
                (conversation_id, limit),
            ).fetchall()
        else:
            rows = con.execute("SELECT * FROM messages WHERE conversation_id=? ORDER BY id DESC LIMIT ?", (conversation_id, limit)).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            try:
                d["meta"] = json.loads(d.get("meta") or "{}")
            except Exception:
                d["meta"] = {}
            out.append(d)
        return out
    finally:
        con.close()


def delete_conversation(cid: str) -> None:
    con = _connect()
    try:
        con.execute("DELETE FROM messages WHERE conversation_id=?", (cid,))
        con.execute("DELETE FROM conversations WHERE id=?", (cid,))
    finally:
        con.close()


def context_messages(limit: int = 14) -> tuple[str, list[dict]]:
    conv = active_conversation()
    msgs = get_messages(conv["id"], limit=limit, ascending=True)
    return conv["id"], msgs


# ----------------------------------------------------------------------------
# Memories (strictly separated per profile)
# ----------------------------------------------------------------------------
_MEMORY_TYPES = {"fact", "preference", "personal", "shared", "recurring", "habit", "episode", "notiz", "fakt", "person", "beruf", "projekt", "gesundheit", "vorliebe"}


def base_scope() -> str:
    """Base user profile namespace (without an active-avatar suffix)."""
    return _active_profile.get()


def _memory_type(value: str | None) -> str:
    t = str(value or "fact").strip().lower()[:24]
    return t if t else "fact"


def _subject_key(content: str) -> str:
    """Stable key for contradictory user fact updates (never merges unrelated notes)."""
    c = re.sub(r"\s+", " ", str(content or "").lower()).strip(" .!?;:")
    m = re.match(r"^der nutzer heißt (.+)$", c)
    if m:
        return "user:name"
    m = re.match(r"^der nutzer ist (\d{1,3}) jahre alt$", c)
    if m:
        return "user:age"
    m = re.match(r"^der nutzer wohnt in (.+)$", c)
    if m:
        return "user:residence"
    m = re.match(r"^der nutzer kommt aus (.+)$", c)
    if m:
        return "user:origin"
    m = re.match(r"^der nutzer arbeitet als (.+)$", c)
    if m:
        return "user:job"
    m = re.match(r"^der nutzer arbeitet bei (.+)$", c)
    if m:
        return "user:employer"
    m = re.match(r"^der nutzer mag (.+?)( nicht)?$", c)
    if m:
        return "user:like:" + re.sub(r"[^a-zäöüß0-9 ]", "", m.group(1)).strip()
    m = re.match(r"^lieblings([a-zäöüß]+) des nutzers: (.+)$", c)
    if m:
        return "user:fav:" + m.group(1)
    m = re.match(r"^der nutzer ist allergisch gegen (.+)$", c)
    if m:
        return "user:allergy:" + re.sub(r"[^a-zäöüß0-9 ]", "", m.group(1)).strip()
    return ""


def add_memory(content: str, category: str = "fakt", importance: int = 3, pinned: bool = False, source: str = "dialog",
               *, memory_type: str | None = None, actor: str = "", confidence: float = 1.0,
               source_ref: str = "", event_at: str = "", profile: str | None = None,
               supersede: bool = True) -> dict | None:
    init_db()
    content = re.sub(r"\s+", " ", (content or "").strip())
    if len(content) < 2:
        return None
    content = content[:600]
    category = (category or "fakt").strip().lower()[:30]
    importance = max(1, min(5, int(importance or 3)))
    mtype = _memory_type(memory_type or (category if category in ("preference", "personal", "shared", "recurring", "habit", "episode") else "fact"))
    if mtype not in _MEMORY_TYPES:
        mtype = "fact"
    ts = now_iso(); pid = (profile or _avatar_scope()).lower()
    actor_s = str(actor or "").strip()[:120]
    skey = _subject_key(content) if mtype in ("fact", "preference", "notiz", "fakt", "person", "beruf", "projekt", "gesundheit", "vorliebe") else ""
    try:
        conf = max(0.0, min(1.0, float(confidence)))
    except Exception:
        conf = 1.0
    con = _connect()
    try:
        existing = con.execute("SELECT * FROM memories WHERE profile=? AND lower(trim(content))=lower(?)", (pid, content)).fetchone()
        if existing:
            con.execute(
                "UPDATE memories SET importance=MAX(importance, ?), pinned=MAX(pinned, ?), updated_at=?, confidence=MAX(confidence, ?), superseded=0 WHERE id=?",
                (importance, int(bool(pinned)), ts, conf, existing["id"]),
            )
            return get_memory(int(existing["id"]))
        if supersede and skey:
            old = con.execute("SELECT id FROM memories WHERE profile=? AND subject_key=? AND superseded=0 AND lower(trim(content))<>lower(?)", (pid, skey, content)).fetchall()
            for row in old:
                con.execute("UPDATE memories SET superseded=1, updated_at=? WHERE id=?", (ts, row["id"]))
        cur = con.execute(
            "INSERT INTO memories(content, category, importance, pinned, source, created_at, updated_at, profile, memory_type, actor, confidence, source_ref, event_at, superseded, last_recalled_at, subject_key) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,0,'',?)",
            (content, category, importance, int(bool(pinned)), source, ts, ts, pid, mtype, actor_s, conf, str(source_ref or "")[:160], str(event_at or ""), skey),
        )
        return get_memory(int(cur.lastrowid))
    finally:
        con.close()


def get_memory(mid: int) -> dict | None:
    init_db()
    con = _connect()
    try:
        return _row(con.execute("SELECT * FROM memories WHERE id=?", (mid,)).fetchone())
    finally:
        con.close()


def update_memory(mid: int, fields: dict) -> dict | None:
    init_db()
    allowed = {"content", "category", "importance", "pinned", "memory_type", "actor", "confidence", "source_ref", "event_at", "superseded"}
    sets, vals = [], []
    for k in allowed:
        if k in fields and fields[k] is not None:
            v = fields[k]
            if k == "content":
                v = re.sub(r"\s+", " ", str(v).strip())[:600]
                if len(v) < 2:
                    continue
            elif k == "category":
                v = str(v).strip().lower()[:30] or "fakt"
            elif k == "memory_type":
                v = _memory_type(v)
            elif k == "importance":
                v = max(1, min(5, int(v)))
            elif k == "confidence":
                try:
                    v = max(0.0, min(1.0, float(v)))
                except Exception:
                    v = 1.0
            elif k in ("pinned", "superseded"):
                v = int(bool(v))
            elif k == "actor":
                v = str(v).strip()[:120]
            elif k in ("source_ref", "event_at"):
                v = str(v).strip()[:160]
            sets.append(f"{k}=?"); vals.append(v)
    if "content" in fields:
        # keep subject_key consistent when content edited
        pass
    if not sets:
        return get_memory(mid)
    sets.append("updated_at=?"); vals.append(now_iso()); vals.append(mid)
    con = _connect()
    try:
        try:
            con.execute(f"UPDATE memories SET {', '.join(sets)} WHERE id=?", vals)
        except sqlite3.IntegrityError:
            return None
        return _row(con.execute("SELECT * FROM memories WHERE id=?", (mid,)).fetchone())
    finally:
        con.close()


def delete_memory(mid: int) -> bool:
    init_db()
    con = _connect()
    try:
        cur = con.execute("DELETE FROM memories WHERE id=? AND profile IN (?,?)", (mid, _avatar_scope(), base_scope()))
        return cur.rowcount > 0
    finally:
        con.close()


def clear_memories() -> int:
    init_db()
    con = _connect()
    try:
        cur = con.execute("DELETE FROM memories WHERE profile=?", (_avatar_scope(),))
        return cur.rowcount
    finally:
        con.close()


def list_memories(query: str = "", limit: int = 500, profile: str | None = None,
                  include_superseded: bool = False, memory_type: str = "") -> list[dict]:
    init_db()
    pid = (profile or _avatar_scope()).lower()
    con = _connect()
    try:
        where = ["profile=?"]; args: list = [pid]
        if not include_superseded:
            where.append("COALESCE(superseded,0)=0")
        if memory_type:
            where.append("memory_type=?"); args.append(_memory_type(memory_type))
        if query.strip():
            like = f"%{query.strip()}%"
            where.append("(content LIKE ? COLLATE NOCASE OR category LIKE ? COLLATE NOCASE OR actor LIKE ? COLLATE NOCASE)")
            args += [like, like, like]
        args.append(limit)
        rows = con.execute(
            "SELECT * FROM memories WHERE " + " AND ".join(where) + " ORDER BY pinned DESC, importance DESC, updated_at DESC LIMIT ?", args
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        con.close()


def _keywords(text: str) -> set[str]:
    stop = {
        "der", "die", "das", "und", "oder", "aber", "ich", "du", "er", "sie", "es", "wir", "ihr", "ein", "eine", "einen",
        "einem", "einer", "ist", "bin", "bist", "sind", "war", "hat", "habe", "haben", "mit", "von", "zu", "im", "in", "am",
        "an", "auf", "für", "mir", "mich", "dir", "dich", "sich", "nicht", "auch", "noch", "wie", "was", "wer", "wo", "wann",
        "warum", "dass", "wenn", "dann", "mal", "doch", "ja", "nein", "bitte", "danke", "merke", "merk", "über",
        "the", "and", "you", "that", "this", "with", "have", "was", "are", "for", "not", "but", "mein", "meine", "meinen",
        "meinem", "meiner", "dein", "deine", "sein", "seine", "sehr", "gerade", "heute", "gestern", "morgen", "kannst",
        "kann", "will", "möchte", "mag", "magst", "kennt", "weißt", "erzähl", "erzähle", "mich",
    }
    words = re.findall(r"[A-Za-zÄÖÜäöüß0-9]{3,}", (text or "").lower())
    return {w for w in words if w not in stop}


def relevant_memories(query: str, limit: int = 8, max_chars: int = 1400,
                      memory_types: list[str] | tuple[str, ...] | None = None,
                      actor: str = "", include_shared: bool = True,
                      include_personal: bool = True) -> list[dict]:
    """Situational retrieval: only relevant, non-superseded memory rows within a hard budget."""
    init_db()
    pid = _avatar_scope(); base = base_scope()
    con = _connect()
    try:
        rows = []
        if pid:
            rows += [dict(r) for r in con.execute("SELECT * FROM memories WHERE profile=? AND COALESCE(superseded,0)=0", (pid,)).fetchall()]
        if base and base != pid:
            active_av = get_active_avatar()
            extra = [dict(r) for r in con.execute(
                "SELECT * FROM memories WHERE profile=? AND COALESCE(superseded,0)=0 AND memory_type IN ('personal','shared','recurring','habit','episode')",
                (base,)).fetchall()]
            for r in extra:
                actors = {a.strip() for a in str(r.get("actor") or "").split(",") if a.strip()}
                if r.get("memory_type") in ("personal", "recurring", "habit") and active_av and active_av not in actors:
                    continue
                rows.append(r)
        # de-duplicate by id
        seen_ids = set(); all_mem = []
        for r in rows:
            if r["id"] in seen_ids:
                continue
            seen_ids.add(r["id"])
            mt = str(r.get("memory_type") or "fact")
            if mt in ("shared",) and not include_shared:
                continue
            if mt in ("personal",) and not include_personal:
                continue
            if memory_types and mt not in memory_types:
                continue
            if actor:
                actors = {a.strip() for a in str(r.get("actor") or "").split(",") if a.strip()}
                if actors and actor not in actors and not (mt == "shared"):
                    continue
            all_mem.append(r)
    finally:
        con.close()
    if not all_mem:
        return []
    q = _keywords(query)
    now = time.time()
    scored = []
    type_weight = {"preference": 1.15, "shared": 1.1, "personal": 1.05, "recurring": 1.08, "habit": 1.08,
                   "episode": 1.0, "fact": 1.0, "notiz": 1.0, "fakt": 1.0}
    for m in all_mem:
        content_l = str(m.get("content") or "").lower()
        content_words = set(re.findall(r"[a-zäöüß0-9]{3,}", content_l))
        overlap = 0
        for k in q:
            if k in content_l:
                overlap += 1
            elif len(k) >= 4 and any(w.startswith(k[:4]) or k.startswith(w[:4]) for w in content_words if len(w) >= 4):
                overlap += 1
        pin = float(m.get("pinned") or 0)
        imp = float(m.get("importance") or 3)
        conf = float(m.get("confidence") if m.get("confidence") is not None else 1.0)
        score = overlap * 4.0 + (2.5 if pin else 0.0) + imp * 0.35
        score *= float(type_weight.get(str(m.get("memory_type") or "fact"), 1.0)) * max(0.4, min(1.0, conf))
        try:
            ts = datetime.strptime(str(m.get("updated_at") or "")[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc).timestamp()
            age_days = max(0.0, (now - ts) / 86400.0)
            score += max(0.0, 1.0 - age_days / 120.0) * 0.5
        except Exception:
            pass
        # If the user asks something situational, memories without any keyword overlap should not flood the prompt.
        if q and overlap == 0 and not pin:
            score *= 0.18
        scored.append((score, m))
    scored.sort(key=lambda x: (-x[0], -x[1]["id"]))
    out, used = [], 0
    for score, m in scored:
        if len(out) >= limit:
            break
        if q and score < 1.1 and len(out) >= 2:
            continue
        content = str(m.get("content") or "")
        if used + len(content) > max_chars and out:
            continue
        out.append(m); used += len(content)
    return out


def memories_for_prompt(query: str, limit: int = 8, profile_name: str | None = None,
                        max_chars: int = 1400, memory_types=None, actor: str = "") -> str:
    mems = relevant_memories(query, limit=limit, max_chars=max_chars, memory_types=memory_types, actor=actor)
    if not mems:
        return ""
    who = profile_name or _avatar_scope().capitalize()
    lines = [f"- [{m['category']}] {m['content']}" for m in mems]
    return (f"Gemerkte Fakten über {who} (nutze sie nur, wenn sie zur Situation passen; verwechsle sie nicht mit dir; erfinde nichts dazu):\n"
            + "\n".join(lines))


def export_memories() -> dict:
    return {"exported_at": now_iso(), "version": 2, "profile": _avatar_scope(), "memories": list_memories(limit=100000)}


def import_memories(items: list[dict], replace: bool = False, profile: str | None = None) -> int:
    init_db()
    if replace:
        if profile:
            con = _connect()
            try:
                con.execute("DELETE FROM memories WHERE profile=?", (profile.lower(),))
            finally:
                con.close()
        else:
            clear_memories()
    token = None
    if profile:
        token = _active_profile.set(profile.lower())
    n = 0
    try:
        for it in items or []:
            try:
                content = it.get("content") if isinstance(it, dict) else str(it)
                add_memory(
                    content,
                    category=(it.get("category") if isinstance(it, dict) else "import") or "import",
                    importance=int(it.get("importance", 3)) if isinstance(it, dict) else 3,
                    pinned=bool(it.get("pinned", False)) if isinstance(it, dict) else False,
                    source=(it.get("source") if isinstance(it, dict) else "import") or "import",
                    memory_type=(it.get("memory_type") if isinstance(it, dict) else "fact") or "fact",
                    actor=(it.get("actor") if isinstance(it, dict) else "") or "",
                    confidence=(it.get("confidence", 1.0) if isinstance(it, dict) else 1.0),
                    source_ref=(it.get("source_ref") if isinstance(it, dict) else "") or "",
                    event_at=(it.get("event_at") if isinstance(it, dict) else "") or "",
                )
                n += 1
            except Exception:
                continue
    finally:
        if token is not None:
            _active_profile.reset(token)
    return n


# ----------------------------------------------------------------------------
# Devices
# ----------------------------------------------------------------------------
def create_device(name: str, platform: str, token_hash: str, mode: str = "auto") -> dict:
    init_db()
    con = _connect()
    try:
        did = "dev_" + uuid.uuid4().hex[:16]
        ts = now_iso()
        con.execute(
            "INSERT INTO devices(id,name,platform,token_hash,mode,created_at,last_seen,revoked,profile) VALUES(?,?,?,?,?,?,?,0,?)",
            (did, (name or "Anzeigegerät").strip()[:80], (platform or "")[:80], token_hash, mode if mode in ("auto", "client", "server") else "auto", ts, ts, get_active_profile()),
        )
        return get_device(did)
    finally:
        con.close()


def get_device(did: str) -> dict | None:
    con = _connect()
    try:
        return _row(con.execute("SELECT * FROM devices WHERE id=?", (did,)).fetchone())
    finally:
        con.close()


def get_device_by_token_hash(token_hash: str) -> dict | None:
    init_db()
    con = _connect()
    try:
        return _row(con.execute("SELECT * FROM devices WHERE token_hash=? AND revoked=0", (token_hash,)).fetchone())
    finally:
        con.close()


def list_devices(include_revoked: bool = False) -> list[dict]:
    init_db()
    con = _connect()
    try:
        q = "SELECT id,name,platform,mode,created_at,last_seen,revoked,profile,private FROM devices"
        if not include_revoked:
            q += " WHERE revoked=0"
        q += " ORDER BY last_seen DESC"
        return [dict(r) for r in con.execute(q).fetchall()]
    finally:
        con.close()


def touch_device(did: str) -> None:
    con = _connect()
    try:
        con.execute("UPDATE devices SET last_seen=? WHERE id=?", (now_iso(), did))
    finally:
        con.close()


def set_device_mode(did: str, mode: str) -> None:
    if mode not in ("auto", "client", "server"):
        return
    con = _connect()
    try:
        con.execute("UPDATE devices SET mode=? WHERE id=?", (mode, did))
    finally:
        con.close()


def set_device_profile(did: str, profile: str) -> None:
    pid = "niels" if (profile or "").lower() == "niels" else "marco"
    con = _connect()
    try:
        con.execute("UPDATE devices SET profile=? WHERE id=?", (pid, did))
    finally:
        con.close()


def set_device_name(did: str, name: str) -> None:
    con = _connect()
    try:
        con.execute("UPDATE devices SET name=? WHERE id=?", ((name or "Anzeigegerät").strip()[:80], did))
    finally:
        con.close()


def revoke_device(did: str) -> bool:
    con = _connect()
    try:
        cur = con.execute("UPDATE devices SET revoked=1 WHERE id=?", (did,))
        return cur.rowcount > 0
    finally:
        con.close()


def delete_device(did: str) -> bool:
    con = _connect()
    try:
        cur = con.execute("DELETE FROM devices WHERE id=?", (did,))
        return cur.rowcount > 0
    finally:
        con.close()


# ----------------------------------------------------------------------------
# Events (small audit trail shown in the admin UI)
# ----------------------------------------------------------------------------
def log_event(kind: str, data: dict | None = None) -> None:
    try:
        init_db()
        con = _connect()
        try:
            con.execute("INSERT INTO events(created_at,kind,data) VALUES(?,?,?)", (now_iso(), kind, json.dumps(data or {}, ensure_ascii=False)))
            # keep the table bounded
            con.execute("DELETE FROM events WHERE id NOT IN (SELECT id FROM events ORDER BY id DESC LIMIT 500)")
        finally:
            con.close()
    except Exception:
        pass


# ----------------------------------------------------------------------------
# Spanish vocabulary & spaced repetition (per profile)
# ----------------------------------------------------------------------------
def _vocab_row(row: sqlite3.Row | None) -> dict | None:
    return dict(row) if row is not None else None


def list_vocab(status: str = "", topic: str = "", query: str = "", limit: int = 500, profile: str | None = None) -> list[dict]:
    init_db()
    pid = (profile or _avatar_scope()).lower()
    con = _connect()
    try:
        sql = "SELECT * FROM vocab WHERE profile=?"
        args: list = [pid]
        if status:
            sql += " AND status=?"; args.append(status)
        if topic:
            sql += " AND topic=?"; args.append(topic)
        if query.strip():
            like = f"%{query.strip()}%"
            sql += " AND (spanish LIKE ? COLLATE NOCASE OR german LIKE ? COLLATE NOCASE)"
            args.extend([like, like])
        sql += " ORDER BY CASE status WHEN 'learning' THEN 0 WHEN 'review' THEN 1 WHEN 'new' THEN 2 ELSE 3 END, due_at IS NULL, due_at ASC, id ASC LIMIT ?"
        args.append(limit)
        return [dict(r) for r in con.execute(sql, args).fetchall()]
    finally:
        con.close()


def get_vocab(vid: int) -> dict | None:
    con = _connect()
    try:
        return _vocab_row(con.execute("SELECT * FROM vocab WHERE id=?", (vid,)).fetchone())
    finally:
        con.close()


def add_vocab(spanish: str, german: str, example_es: str = "", example_de: str = "", topic: str = "alltag", level: str = "A1", notes: str = "", source: str = "manual") -> dict | None:
    init_db()
    ts = now_iso(); pid = _avatar_scope()
    con = _connect()
    try:
        try:
            cur = con.execute(
                "INSERT INTO vocab(spanish,german,example_es,example_de,topic,level,notes,source,created_at,updated_at,profile) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (spanish.strip()[:200], german.strip()[:240], example_es.strip()[:400], example_de.strip()[:400], topic.strip()[:40] or "alltag", level.strip()[:8] or "A1", notes.strip()[:400], source, ts, ts, pid),
            )
        except sqlite3.IntegrityError:
            return None
        return get_vocab(int(cur.lastrowid))
    finally:
        con.close()


def update_vocab(vid: int, fields: dict) -> dict | None:
    allowed = {"spanish", "german", "example_es", "example_de", "topic", "level", "notes", "status", "due_at"}
    sets, vals = [], []
    for k in allowed:
        if k in fields and fields[k] is not None:
            sets.append(f"{k}=?"); vals.append(str(fields[k])[:400])
    if not sets:
        return get_vocab(vid)
    sets.append("updated_at=?"); vals.append(now_iso()); vals.append(vid); vals.append(_avatar_scope())
    con = _connect()
    try:
        con.execute(f"UPDATE vocab SET {', '.join(sets)} WHERE id=? AND profile=?", vals)
        return get_vocab(vid)
    finally:
        con.close()


def delete_vocab(vid: int) -> bool:
    con = _connect()
    try:
        return con.execute("DELETE FROM vocab WHERE id=? AND profile=?", (vid, _avatar_scope())).rowcount > 0
    finally:
        con.close()


def reset_vocab_progress() -> None:
    con = _connect()
    try:
        con.execute("UPDATE vocab SET status='new', strength=0, interval_days=0, due_at=NULL, reviews=0, correct=0, wrong=0, last_reviewed=NULL, last_introduced=NULL WHERE profile=?", (_avatar_scope(),))
    finally:
        con.close()


def get_state(key: str, default: str = "") -> str:
    init_db()
    con = _connect()
    try:
        row = con.execute("SELECT value FROM learning_state WHERE key=?", (f"{get_active_profile()}:{key}",)).fetchone()
        return row["value"] if row else default
    finally:
        con.close()


def set_state(key: str, value: str) -> None:
    init_db()
    con = _connect()
    try:
        con.execute("INSERT INTO learning_state(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (f"{get_active_profile()}:{key}", str(value)))
    finally:
        con.close()


def recent_events(limit: int = 60) -> list[dict]:
    try:
        init_db()
        con = _connect()
        try:
            rows = con.execute("SELECT * FROM events ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                try:
                    d["data"] = json.loads(d["data"])
                except Exception:
                    d["data"] = {}
                out.append(d)
            return out
        finally:
            con.close()
    except Exception:
        return []

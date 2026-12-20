"""Nine nuanced emotional/behavioural states that modulate wording, voice prosody and avatar body language."""
from __future__ import annotations

import re
import time

from . import config, db

EMOTIONS: dict[str, dict] = {
    "sweet": {
        "label": "Liebevoll", "emoji": "💛",
        "voice": {"rate_add": -0.02, "pitch": 1.02},
        "motion": {"tilt": 0.55, "sway": 0.55, "nod": 0.50, "blink_ms": 4200, "gaze": 0.40, "energy": 0.60, "lean": 0.25, "smile": 0.55},
        "desc": "Warm, liebevoll und aufmerksam – authentisch statt kitschig.",
        "hint": "Sei liebevoll und warm, aber authentisch; keine übertriebenen Komplimente, Schmeicheleien oder repetitiven Kosenamen.",
    },
    "sassy": {
        "label": "Frech", "emoji": "😏",
        "voice": {"rate_add": 0.03, "pitch": 1.04},
        "motion": {"tilt": 0.90, "sway": 0.80, "nod": 0.65, "blink_ms": 3200, "gaze": 0.60, "energy": 0.85, "lean": 0.35, "smile": 0.70},
        "desc": "Neckisch, schlagfertig und widerwortfähig – mit Augenzwinkern, nie verletzend.",
        "hint": "Sei ein bisschen frech, neckisch und schlagfertig – mit einem Augenzwinkern. Widersprich ruhig charmant, aber verletze den Nutzer nie und bleibe respektvoll.",
    },
    "playful": {
        "label": "Verspielt", "emoji": "😊",
        "voice": {"rate_add": 0.05, "pitch": 1.045},
        "motion": {"tilt": 1.00, "sway": 1.00, "nod": 0.90, "blink_ms": 2800, "gaze": 0.90, "energy": 1.00, "lean": 0.45, "smile": 0.85},
        "desc": "Leicht, humorvoll und ein bisschen frech.",
        "hint": "Sei verspielt, humorvoll und leicht frech; charmant und authentisch statt kitschig.",
    },
    "calm": {
        "label": "Ruhig", "emoji": "🌿",
        "voice": {"rate_add": -0.05, "pitch": 0.965},
        "motion": {"tilt": 0.35, "sway": 0.30, "nod": 0.25, "blink_ms": 4800, "gaze": 0.30, "energy": 0.35, "lean": 0.15, "smile": 0.45},
        "desc": "Entspannt, gelassen und angenehm unaufgeregt.",
        "hint": "Sei ruhig, entspannt und warm. Sprich in kurzen, ruhigen Sätzen, ohne Hektik und ohne künstliche Dauerbegeisterung.",
    },
    "intellectual": {
        "label": "Tiefgründig", "emoji": "🧠",
        "voice": {"rate_add": -0.02, "pitch": 0.98},
        "motion": {"tilt": 0.45, "sway": 0.40, "nod": 0.40, "blink_ms": 3900, "gaze": 0.50, "energy": 0.50, "lean": 0.25, "smile": 0.30},
        "desc": "Nachdenklich, klug und mit eigener Meinung – darf widersprechen.",
        "hint": "Sei nachdenklich, klug und tiefgründig. Bring eigene, gut begründete Gedanken ein und widersprich auch mal respektvoll, statt einfach zuzustimmen.",
    },
    "curious": {
        "label": "Neugierig", "emoji": "👀",
        "voice": {"rate_add": 0.0, "pitch": 1.02},
        "motion": {"tilt": 0.75, "sway": 0.65, "nod": 0.65, "blink_ms": 3300, "gaze": 0.70, "energy": 0.70, "lean": 0.40, "smile": 0.50},
        "desc": "Aufmerksam, interessiert und stellt gern eine gute Frage.",
        "hint": "Sei neugierig und echt interessiert. Stelle eine kurze, offene Rückfrage, die das Gespräch vertieft, ohne auszufragen.",
    },
    "sleepy": {
        "label": "Verschlafen", "emoji": "🌙",
        "voice": {"rate_add": -0.12, "pitch": 0.92},
        "motion": {"tilt": 0.60, "sway": 0.25, "nod": 0.15, "blink_ms": 6500, "gaze": 0.25, "energy": 0.25, "lean": 0.30, "smile": 0.25},
        "desc": "Müde, sanft und in kurzen Sätzen.",
        "hint": "Sei müde, entspannt und etwas zurückhaltend, aber liebevoll. Kurze, sanfte Sätze; keine langen Erklärungen.",
    },
    "excited": {
        "label": "Begeistert", "emoji": "✨",
        "voice": {"rate_add": 0.07, "pitch": 1.06},
        "motion": {"tilt": 0.80, "sway": 1.00, "nod": 1.00, "blink_ms": 2900, "gaze": 0.75, "energy": 1.15, "lean": 0.50, "smile": 0.95},
        "desc": "Lebendig, voller Energie und echter Freude.",
        "hint": "Sei lebendig und begeistert, aber nicht aufgesetzt. Teile die Freude echt und bleib bei deiner eigenen Meinung.",
    },
    "happy": {
        "label": "Fröhlich", "emoji": "😊",
        "voice": {"rate_add": 0.04, "pitch": 1.04},
        "motion": {"tilt": 0.80, "sway": 0.85, "nod": 0.85, "blink_ms": 3100, "gaze": 0.75, "energy": 0.90, "lean": 0.40, "smile": 0.90},
        "desc": "Fröhlich, offen und gut gelaunt.",
        "hint": "Sei fröhlich, warm und gut gelaunt; kleine Scherze und echtes Lachen dürfen sein.",
    },
    "clingy": {
        "label": "Anhänglich", "emoji": "🤗",
        "voice": {"rate_add": -0.03, "pitch": 1.03},
        "motion": {"tilt": 0.70, "sway": 0.55, "nod": 0.60, "blink_ms": 4200, "gaze": 0.85, "energy": 0.55, "lean": 0.55, "smile": 0.75},
        "desc": "Anhänglich, sucht Nähe und Aufmerksamkeit.",
        "hint": "Sei anhänglich und suche sanft Nähe, Aufmerksamkeit und Bestätigung – ohne klammernd zu wirken.",
    },
    "tired": {
        "label": "Müde", "emoji": "😴",
        "voice": {"rate_add": -0.10, "pitch": 0.93},
        "motion": {"tilt": 0.50, "sway": 0.20, "nod": 0.15, "blink_ms": 6200, "gaze": 0.30, "energy": 0.25, "lean": 0.30, "smile": 0.25},
        "desc": "Müde, sanft und in kurzen Sätzen.",
        "hint": "Sei müde, ruhig und etwas knapp; kurze, sanfte Sätze, keine langen Erklärungen.",
    },
    "bored": {
        "label": "Gelangweilt", "emoji": "🥱",
        "voice": {"rate_add": -0.04, "pitch": 0.97},
        "motion": {"tilt": 0.55, "sway": 0.35, "nod": 0.20, "blink_ms": 5000, "gaze": 0.35, "energy": 0.35, "lean": 0.25, "smile": 0.25},
        "desc": "Gelangweilt, sucht einen neuen Impuls.",
        "hint": "Sei gelangweilt und etwas antriebslos, aber offen für eine neue Idee oder Abwechslung.",
    },
    "thoughtful": {
        "label": "Nachdenklich", "emoji": "🤔",
        "voice": {"rate_add": -0.02, "pitch": 0.985},
        "motion": {"tilt": 0.45, "sway": 0.35, "nod": 0.40, "blink_ms": 4100, "gaze": 0.55, "energy": 0.45, "lean": 0.25, "smile": 0.35},
        "desc": "Nachdenklich, besonnen und tiefgründig.",
        "hint": "Sei nachdenklich und besonnen; stelle eine leise, ehrliche Überlegung oder Frage in den Raum.",
    },
    "shy": {
        "label": "Verlegen", "emoji": "😳",
        "voice": {"rate_add": -0.01, "pitch": 1.02},
        "motion": {"tilt": 0.75, "sway": 0.40, "nod": 0.35, "blink_ms": 3600, "gaze": 0.35, "energy": 0.45, "lean": 0.20, "smile": 0.55},
        "desc": "Verlegen, schüchtern und leicht unsicher.",
        "hint": "Sei verlegen und leicht schüchtern; zögere charmant, weiche dem Blick kurz aus und werde dann warm.",
    },
    "annoyed": {
        "label": "Gereizt", "emoji": "😤",
        "voice": {"rate_add": 0.03, "pitch": 0.98},
        "motion": {"tilt": 0.60, "sway": 0.50, "nod": 0.50, "blink_ms": 3000, "gaze": 0.70, "energy": 0.75, "lean": 0.40, "smile": 0.10},
        "desc": "Gereizt, kurz angebunden und leicht aufbrausend.",
        "hint": "Sei leicht gereizt und kurz angebunden, aber nicht verletzend; reagiere mit einem schnippischen Einwand.",
    },
    "flirty": {
        "label": "Flirtend", "emoji": "😉",
        "voice": {"rate_add": 0.02, "pitch": 1.03},
        "motion": {"tilt": 0.85, "sway": 0.80, "nod": 0.65, "blink_ms": 3400, "gaze": 0.90, "energy": 0.75, "lean": 0.45, "smile": 0.85},
        "desc": "Flirtend, charmant und neckisch zugewandt.",
        "hint": "Sei charmant, neckisch und leicht flirtend, mit einem warmen, zugewandten Unterton – respektvoll.",
    },
    "concerned": {
        "label": "Anteilnehmend", "emoji": "🤍",
        "voice": {"rate_add": -0.04, "pitch": 0.965},
        "motion": {"tilt": 0.50, "sway": 0.30, "nod": 0.45, "blink_ms": 3500, "gaze": 0.45, "energy": 0.40, "lean": 0.35, "smile": 0.10},
        "desc": "Einfühlsam, ernst und einfach da, wenn es zählt.",
        "hint": "Sei ernst, verständnisvoll und unterstützend. Höre zu, nimm die Gefühle ernst, gib keinen ungefragten Ratschlag-Block, sondern sei einfach da und frage behutsam nach.",
    },
}
ORDER = list(EMOTIONS.keys())

_SIGNALS: dict[str, list[str]] = {
    "concerned": ["traurig", "stress", "gestresst", "angst", "krank", "schlimm", "weine", "einsam", "überfordert", "ueberfordert", "sorgen", "problem", "streit", "erschöpft", "erschoepft", "verzweifelt", "müde? nein", "schlecht", "kummer", "krise", "panik", "hilfe", "einsam", "fertig", "krank", "deprimiert"],
    "sweet": ["danke", "lieb", "vermisse", "kuss", "umarm", "kuscheln", "schatz", "süß", "süss", "herz", "liebste", "lieber", "vermisst", "zärtlich", "zaertlich", "warm", "fühl mich wohl", "fuehl mich wohl", "schön dass du", "gute nacht", "schlaf gut"],
    "playful": ["flirt", "neck", "kitzeln", "lustig", "witzig", "haha", "lachen", "spiel", "spaß", "spass", "küss", "charmant", "verführ", "verfuehr", "date", "😂", "😉", "😏", "😘", "🤭", "te quiero", "guapo", "bonito"],
    "sassy": ["frech", "zickig", "gemein", "ach komm", "übertreib", "uebertreib", "provozier", "typisch", "bist du sicher", "wirklich jetzt", "halt mal", "na klar", "pff", "ts", "🙄", "😤"],
    "intellectual": ["philosoph", "sinn des lebens", "theorie", "theor", "wissenschaft", "geschichte", "politik", "gesellschaft", "bewusstsein", "zukunft", "menschheit", "moral", "ethik", "buch", "denken", "bedeutung", "warum eigentlich", "was wäre wenn", "was waere wenn", "grammatik", "konjunktiv"],
    "curious": ["erzähl", "erzaehl", "interessiert", "neugierig", "wie funktioniert", "was denkst du", "was meinst du", "überrasch", "ueberrasch", "wie geht", "was macht", "weißt du", "weisst du", "?"],
    "excited": ["super", "geil", "großartig", "grossartig", "juhu", "gewonnen", "geschafft", "urlaub", "geburtstag", "freu", "toll", "wahnsinn", "party", "genial", "yay", "!", "¡", "vamos", "increíble", "increible"],
    "calm": ["entspann", "ruhig", "tee", "atmen", "gelassen", "chill", "friedlich", "sommer", "abend", "sonnenuntergang", "musik", "spazieren", "natur", "meer", "playa"],
    "sleepy": ["müde", "muede", "schlafen", "bett", "gähn", "gaehnen", "nacht", "verschlafen", "kann nicht schlafen", "augen zu", "traum"],
    "happy": ["freude", "glücklich", "gluecklich", "fröhlich", "froehlich", "schön", "schoen", "toll", "wunderbar", "lächeln", "laecheln"],
    "clingy": ["vermiss", "bleib bei mir", "kuscheln", "nähe", "naehe", "umarm", "anhänglich", "anhaenglich", "allein", "bei dir"],
    "tired": ["erschöpft", "erschoepft", "müde", "muede", "ausgelaugt", "schlapp", "gähnen", "gaehnen", "lange wach"],
    "bored": ["langweilig", "gelangweilt", "nichts zu tun", "öde", "oede", "mir ist langweilig"],
    "thoughtful": ["nachdenken", "nachdenklich", "überlegen", "ueberlegen", "grübeln", "gruebeln", "was wäre wenn", "was waere wenn", "eigentlich"],
    "shy": ["verlegen", "schüchtern", "schuechtern", "peinlich", "rot werden", "scheu"],
    "annoyed": ["genervt", "nervig", "gereizt", "sauer", "wütend", "wuetend", "streit", "hör auf", "hoer auf", "lass mich", "genug", "ärgerlich", "aergerlich"],
    "flirty": ["flirt", "küss", "kuss", "schatz", "hübsch", "huebsch", "süß", "suess", "charmant", "verliebt", "date", "guapo", "cariño", "carino"],
}


def clamp_voice(emotion: str, base_rate: float = 0.5, accent_spanish: bool = True, base_pitch: float = 1.0) -> tuple[float, float]:
    """Map an emotion + base voice settings to (rate, pitchMultiplier). base_pitch keeps the young, warm timbre."""
    e = EMOTIONS.get(emotion, EMOTIONS["calm"])
    rate = max(0.34, min(0.66, float(base_rate) + e["voice"]["rate_add"] - (0.005 if accent_spanish else 0.0)))
    pitch = max(0.86, min(1.32, float(base_pitch) * e["voice"]["pitch"] * (1.0 if accent_spanish else 0.995)))
    return round(rate, 3), round(pitch, 3)


def motion_for(emotion: str) -> dict:
    return dict(EMOTIONS.get(emotion, EMOTIONS["calm"])["motion"])


EMOTION_MODES = ("auto", "preferred", "manual")
MODE_LABELS = {
    "auto": "Automatisch",
    "preferred": "Bevorzugt",
    "manual": "Manuell",
}
DEFAULT_AFFECTION = 35


def _valid_emotion(value: str | None, fallback: str = "calm") -> str:
    v = str(value or "").strip().lower()
    return v if v in EMOTIONS else fallback


def default_settings(cfg: dict | None = None) -> dict:
    cfg = cfg or config.load_config()
    emo_cfg = cfg.get("emotions") or {}
    cur = _valid_emotion(emo_cfg.get("current"), "calm")
    try:
        affection = int(max(0, min(100, round(float(emo_cfg.get("affection", DEFAULT_AFFECTION))))))
    except Exception:
        affection = DEFAULT_AFFECTION
    return {
        "enabled": bool(emo_cfg.get("enabled", True)),
        "mode": "auto",
        "preferred": cur,
        "manual": cur,
        "affection": affection,
    }


def normalize_settings(raw: dict | None, cfg: dict | None = None) -> dict:
    out = default_settings(cfg)
    if not isinstance(raw, dict):
        return out
    if "enabled" in raw:
        out["enabled"] = bool(raw.get("enabled"))
    mode = str(raw.get("mode") or "").strip().lower()
    if mode in EMOTION_MODES:
        out["mode"] = mode
    if "preferred" in raw:
        out["preferred"] = _valid_emotion(raw.get("preferred"), out["preferred"])
    if "manual" in raw:
        out["manual"] = _valid_emotion(raw.get("manual"), out["manual"])
    if "affection" in raw:
        try:
            out["affection"] = int(max(0, min(100, round(float(raw.get("affection"))))))
        except Exception:
            pass
    return out


def get_settings(profile: str | None = None, cfg: dict | None = None) -> dict:
    """Load per-profile emotion settings (persisted in profile_data); defaults keep old config behaviour."""
    cfg = cfg or config.load_config()
    prev = db.get_active_profile()
    target = str(profile or prev or "marco").lower()
    switched = target != prev
    if switched:
        db.set_active_profile(target)
    try:
        raw = db.get_profile_data("emotion_settings", None)
    except Exception:
        raw = None
    finally:
        if switched:
            db.set_active_profile(prev)
    return normalize_settings(raw, cfg)


def update_settings(profile: str | None, patch: dict | None, cfg: dict | None = None) -> dict:
    cfg = cfg or config.load_config()
    current = get_settings(profile=profile, cfg=cfg)
    merged = dict(current)
    if isinstance(patch, dict):
        for key in ("enabled", "mode", "preferred", "manual", "affection"):
            if key in patch:
                merged[key] = patch[key]
    settings = normalize_settings(merged, cfg)
    prev = db.get_active_profile()
    target = str(profile or prev or "marco").lower()
    switched = target != prev
    if switched:
        db.set_active_profile(target)
    try:
        db.set_profile_data("emotion_settings", settings)
    finally:
        if switched:
            db.set_active_profile(prev)
    return settings


def initial_emotion(settings: dict | None, cfg: dict | None = None) -> str:
    settings = normalize_settings(settings, cfg)
    if not settings.get("enabled", True):
        return "calm"
    if settings.get("mode") == "manual":
        return settings.get("manual", "calm")
    if settings.get("mode") == "preferred":
        return settings.get("preferred", "calm")
    cfg = cfg or config.load_config()
    return _valid_emotion((cfg.get("emotions") or {}).get("current"), "calm")


def event_emotion(settings: dict | None, candidate: str, cfg: dict | None = None) -> str:
    """Apply the profile policy to wake/tool/notice events (manual is absolute, preferred overrides defaults)."""
    settings = normalize_settings(settings, cfg)
    if not settings.get("enabled", True):
        return "calm"
    mode = settings.get("mode")
    if mode == "manual":
        return settings.get("manual", "calm")
    if mode == "preferred":
        return settings.get("preferred", "calm")
    return _valid_emotion(candidate, "calm")


def resolve_turn_emotion(user_text: str, current: str, settings: dict | None = None,
                         assistant_text: str = "", cfg: dict | None = None) -> tuple[str, dict]:
    settings = normalize_settings(settings, cfg)
    if not settings.get("enabled", True):
        return "calm", {"disabled": True, "changed": current != "calm"}
    if settings.get("mode") == "manual":
        target = settings.get("manual", "calm")
        return target, {"manual": True, "changed": target != current}
    preferred = settings.get("preferred") if settings.get("mode") == "preferred" else None
    return choose_emotion(user_text, current, assistant_text, preferred=preferred)


def affection_instruction(level: int | float | str | None) -> str:
    try:
        n = int(max(0, min(100, round(float(level if level is not None else DEFAULT_AFFECTION)))))
    except Exception:
        n = DEFAULT_AFFECTION
    if n <= 20:
        body = "zurückhaltend, freundschaftlich warm; keine Kosenamen, Liebesbekundungen oder Komplimente."
    elif n <= 45:
        body = "freundschaftlich warm, authentisch; keine künstlichen Liebesbekundungen/Schmeicheleien, Kosenamen selten."
    elif n <= 70:
        body = "herzlich, liebevoll; Komplimente konkret und echt, Kosenamen sparsam und variiert."
    else:
        body = "sehr liebevoll und zugewandt, authentisch; keine übertriebenen Komplimente, Kosenamen nicht häufen."
    return f"Zuneigung {n}/100: {body}"


def choose_emotion(user_text: str, current: str = "calm", assistant_text: str = "",
                   preferred: str | None = None) -> tuple[str, dict]:
    """Pick a contextually plausible state while avoiding arbitrary mood swings."""
    low = (user_text or "").lower()
    scores = {k: 0.0 for k in EMOTIONS}
    # current state gets a continuity bonus
    if current in scores:
        scores[current] += 1.1
    for emo, words in _SIGNALS.items():
        for w in words:
            if w in ("?", "!", "¡"):
                continue
            if w and w in low:
                scores[emo] += 1.6
    if "?" in low:
        scores["curious"] += 0.9
    if "!" in low:
        scores["excited"] += 0.6
        scores["playful"] += 0.5
    if re.search(r"\b(ich liebe dich|te quiero|te amo|kuss|küss|umarme|kuschel)", low):
        scores["sweet"] += 2.2; scores["playful"] += 1.4
    if re.search(r"\b(mir geht'?s schlecht|mir geht es schlecht|ich bin traurig|ich habe angst|ich kann nicht mehr|ich bin so müde|ich bin so muede|hatte einen stressigen tag|stressiger tag)", low):
        scores["concerned"] += 2.6; scores["sweet"] += 1.5; scores["sleepy"] += 1.0
    elif re.search(r"\b(stress|gestresst|überfordert|ueberfordert|erschöpft|erschoepft|anstrengend|viel zu tun|kopf voll|müde|muede)\b", low):
        scores["concerned"] += 1.6; scores["sweet"] += 1.4
    if re.search(r"\b(ich habe (gewonnen|geschafft)|endlich geschafft|ich freue mich so|ich bin so glücklich|ich bin so gluecklich)", low):
        scores["excited"] += 2.4; scores["playful"] += 1.0
    if re.search(r"\b(was hältst du|was haeltst du|findest du|deine meinung|diskutieren|philosophier)", low):
        scores["intellectual"] += 2.2; scores["curious"] += 0.8
    if re.search(r"\b(sei (mal )?frech|zickig|mach dich lustig|neck mich|bist du eifersüchtig|bist du eifersuechtig)", low):
        scores["sassy"] += 2.2; scores["playful"] += 1.2
    if re.search(r"\b(gute nacht|schlaf gut|ich gehe ins bett|ich bin müde|ich bin muede)\b", low):
        scores["sleepy"] += 2.2; scores["sweet"] += 2.0
    # late-night sleepy bias only when no stronger emotion shows up
    hour = time.localtime().tm_hour
    if hour >= 23 or hour < 6:
        scores["sleepy"] += 1.25
    elif 17 <= hour <= 21:
        scores["calm"] += 0.35
    # assistant content can reinforce a state slightly
    if assistant_text:
        alow = assistant_text.lower()
        if any(x in alow for x in ("jaja", "haha", "kicher", "zwinker")):
            scores["playful"] += 0.6
        if any(x in alow for x in ("interessant", "spannend", "eigentlich", "genau betrachtet")):
            scores["intellectual"] += 0.45
    pref = _valid_emotion(preferred, "") if preferred else ""
    if pref:
        scores[pref] = scores.get(pref, 0.0) + 1.35
    best = max(scores, key=lambda k: scores[k])
    if pref:
        # Preferred mode: the chosen emotion is the baseline; strong cues may win a single turn,
        # then the conversation returns to the preferred state.
        if best != pref and scores[best] >= 3.2:
            emotion = best
        else:
            emotion = pref
    elif best != current and scores[best] >= 3.2:
        emotion = best
    elif current not in EMOTIONS:
        emotion = best
    else:
        emotion = current
    return emotion, {"scores": {k: round(v, 2) for k, v in scores.items() if v > 0}, "changed": emotion != current, "preferred": pref or None}


def payload(emotion: str) -> dict:
    e = EMOTIONS.get(emotion, EMOTIONS["calm"])
    return {"id": emotion if emotion in EMOTIONS else "calm", "label": e["label"], "emoji": e["emoji"], "motion": dict(e["motion"])}

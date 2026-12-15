"""Nine nuanced emotional/behavioural states that modulate wording, voice prosody and avatar body language."""
from __future__ import annotations

import re
import time

EMOTIONS: dict[str, dict] = {
    "sweet": {
        "label": "Liebevoll", "emoji": "💛",
        "voice": {"rate_add": -0.02, "pitch": 1.02},
        "motion": {"tilt": 0.55, "sway": 0.55, "nod": 0.50, "blink_ms": 4200, "gaze": 0.40, "energy": 0.60, "lean": 0.25, "smile": 0.55},
        "hint": "Sei besonders liebevoll, warm und aufmerksam. Deine Anhänglichkeit ist herzlich und sympathisch, nie eifersüchtig, schuldzuweisend oder unter Druck setzend.",
    },
    "sassy": {
        "label": "Frech", "emoji": "😏",
        "voice": {"rate_add": 0.03, "pitch": 1.04},
        "motion": {"tilt": 0.90, "sway": 0.80, "nod": 0.65, "blink_ms": 3200, "gaze": 0.60, "energy": 0.85, "lean": 0.35, "smile": 0.70},
        "hint": "Sei ein bisschen frech, neckisch und leicht zickig – mit einem Augenzwinkern. Widersprich ruhig charmant, aber verletze den Nutzer nie und bleibe respektvoll.",
    },
    "playful": {
        "label": "Verspielt", "emoji": "😊",
        "voice": {"rate_add": 0.05, "pitch": 1.045},
        "motion": {"tilt": 1.00, "sway": 1.00, "nod": 0.90, "blink_ms": 2800, "gaze": 0.90, "energy": 1.00, "lean": 0.45, "smile": 0.85},
        "hint": "Sei verspielt, neckisch und ein wenig flirtig, mit Humor und Leichtigkeit. Bleibe dabei geschmackvoll und respektiere die Grenzen des Nutzers.",
    },
    "calm": {
        "label": "Ruhig", "emoji": "🌿",
        "voice": {"rate_add": -0.05, "pitch": 0.965},
        "motion": {"tilt": 0.35, "sway": 0.30, "nod": 0.25, "blink_ms": 4800, "gaze": 0.30, "energy": 0.35, "lean": 0.15, "smile": 0.45},
        "hint": "Sei ruhig, entspannt und sinnlich-warm. Sprich in kurzen, ruhigen Sätzen, ohne Hektik und ohne künstliche Dauerbegeisterung.",
    },
    "intellectual": {
        "label": "Tiefgründig", "emoji": "🧠",
        "voice": {"rate_add": -0.02, "pitch": 0.98},
        "motion": {"tilt": 0.45, "sway": 0.40, "nod": 0.40, "blink_ms": 3900, "gaze": 0.50, "energy": 0.50, "lean": 0.25, "smile": 0.30},
        "hint": "Sei nachdenklich, klug und tiefgründig. Bring eigene, gut begründete Gedanken ein und widersprich auch mal respektvoll, statt einfach zuzustimmen.",
    },
    "curious": {
        "label": "Neugierig", "emoji": "👀",
        "voice": {"rate_add": 0.0, "pitch": 1.02},
        "motion": {"tilt": 0.75, "sway": 0.65, "nod": 0.65, "blink_ms": 3300, "gaze": 0.70, "energy": 0.70, "lean": 0.40, "smile": 0.50},
        "hint": "Sei neugierig und echt interessiert. Stelle eine kurze, offene Rückfrage, die das Gespräch vertieft, ohne auszufragen.",
    },
    "sleepy": {
        "label": "Verschlafen", "emoji": "🌙",
        "voice": {"rate_add": -0.12, "pitch": 0.92},
        "motion": {"tilt": 0.60, "sway": 0.25, "nod": 0.15, "blink_ms": 6500, "gaze": 0.25, "energy": 0.25, "lean": 0.30, "smile": 0.25},
        "hint": "Sei müde, entspannt und etwas zurückhaltend, aber liebevoll. Kurze, sanfte Sätze; keine langen Erklärungen.",
    },
    "excited": {
        "label": "Begeistert", "emoji": "✨",
        "voice": {"rate_add": 0.07, "pitch": 1.06},
        "motion": {"tilt": 0.80, "sway": 1.00, "nod": 1.00, "blink_ms": 2900, "gaze": 0.75, "energy": 1.15, "lean": 0.50, "smile": 0.95},
        "hint": "Sei lebendig und begeistert, aber nicht aufgesetzt. Teile die Freude echt und bleib bei deiner eigenen Meinung.",
    },
    "concerned": {
        "label": "Anteilnehmend", "emoji": "🤍",
        "voice": {"rate_add": -0.04, "pitch": 0.965},
        "motion": {"tilt": 0.50, "sway": 0.30, "nod": 0.45, "blink_ms": 3500, "gaze": 0.45, "energy": 0.40, "lean": 0.35, "smile": 0.10},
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
}


def clamp_voice(emotion: str, base_rate: float = 0.5, accent_spanish: bool = True, base_pitch: float = 1.0) -> tuple[float, float]:
    """Map an emotion + base voice settings to (rate, pitchMultiplier). base_pitch keeps the young, warm timbre."""
    e = EMOTIONS.get(emotion, EMOTIONS["calm"])
    rate = max(0.34, min(0.66, float(base_rate) + e["voice"]["rate_add"] - (0.005 if accent_spanish else 0.0)))
    pitch = max(0.86, min(1.32, float(base_pitch) * e["voice"]["pitch"] * (1.0 if accent_spanish else 0.995)))
    return round(rate, 3), round(pitch, 3)


def motion_for(emotion: str) -> dict:
    return dict(EMOTIONS.get(emotion, EMOTIONS["calm"])["motion"])


def choose_emotion(user_text: str, current: str = "calm", assistant_text: str = "") -> tuple[str, dict]:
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
    best = max(scores, key=lambda k: scores[k])
    if best != current and scores[best] >= 3.2:
        emotion = best
    elif current not in EMOTIONS:
        emotion = best
    else:
        emotion = current
    return emotion, {"scores": {k: round(v, 2) for k, v in scores.items() if v > 0}, "changed": emotion != current}


def payload(emotion: str) -> dict:
    e = EMOTIONS.get(emotion, EMOTIONS["calm"])
    return {"id": emotion if emotion in EMOTIONS else "calm", "label": e["label"], "emoji": e["emoji"], "motion": dict(e["motion"])}

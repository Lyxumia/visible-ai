"""Configuration, secrets and runtime paths for VISIBLE AI."""
from __future__ import annotations

import copy
import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
import threading
import time
from ipaddress import ip_address, ip_network
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEB_BUILD = "mateo-v92"
DATA_DIR = Path(os.environ.get("VISIBLE_DATA", ROOT / "data")).resolve()
CERT_DIR = DATA_DIR / "certs"
MEDIA_DIR = DATA_DIR / "media"
TMP_DIR = DATA_DIR / "tmp"
LOG_DIR = DATA_DIR / "logs"
WEB_DIR = ROOT / "web"
ASSETS_DIR = ROOT / "assets"
RIG_DIR = ASSETS_DIR / "rig"
ATLAS_DIR = RIG_DIR / "atlas"
TOOLS_DIR = ROOT / "tools"

for _d in (DATA_DIR, CERT_DIR, MEDIA_DIR, TMP_DIR, LOG_DIR):
    _d.mkdir(parents=True, exist_ok=True)

CONFIG_PATH = DATA_DIR / "config.json"
SECRETS_PATH = DATA_DIR / "secrets.json"
DB_PATH = DATA_DIR / "visible.db"

DEFAULT_PORT = 8443
# Legacy default strings from older installs (e.g. the productive Windows config): these encouraged
# unrequested Spanish interjections in German answers and selected the high-pitched Spanish voice.
# Exact matches are migrated at load time; genuinely custom prompts/styles are left alone.
_LEGACY_SYSTEM_PROMPT_PHRASE = " und gelegentlich einem spanischen Wort oder einem lockeren «¡Vamos!», «cariño» oder «guapo»."
_LEGACY_STYLE_RULE_5 = (
    "5) Europäisches Spanisch aus Spanien: „tú“, „vosotros“, „cuéntame“, „vale“, „guapo“, „cariño“ – niemals "
    "lateinamerikanische Formen wie „contame“, „platicar“, „ahorita“ oder „ustedes“ für eine Person. "
)
_NEW_STYLE_RULE_5 = (
    "5) Wenn du auf Spanisch antwortest oder eine ausdrückliche Spanischübung leitest, nutzt du europäisches "
    "Spanisch aus Spanien: „tú“, „vosotros“, „cuéntame“, „vale“ – niemals lateinamerikanische Formen wie "
    "„contame“, „platicar“, „ahorita“ oder „ustedes“ für eine Person. In deutschsprachigen Antworten verwendest du "
    "keine spanischen Wörter, Kosenamen oder Ausrufe; spanische Wörter nur als ausdrücklich gekennzeichnetes "
    "Beispiel, wenn der Nutzer danach fragt. "
)
_LEGACY_GREETING = "¡Hola, guapo! Da bist du ja. Ich hab dich schon vermisst – wie geht's dir heute?"
_LEGACY_VOICE_ES = "piper:es_ES-davefx-medium"
DEFAULT_CONFIG: dict = {
    "server": {"host": "0.0.0.0", "port": DEFAULT_PORT, "public_base": ""},
    "llm": {
        "provider": "lmstudio",
        "base_url": "http://127.0.0.1:1234/v1",
        "model": "nvidia-nemotron-3.5-bolt-e4b-mlx",
        "api_key": "",
        "temperature": 0.7,
        "max_tokens": 160,
        "auto_start_lmstudio": True,
        "timeout": 90,
        "external_consent": False,
        "external_consent_endpoint": "",
        # Local inference tuning (Ollama native path). Compact prompt/context keep CPU prefill small and
        # preserve the byte-stable prompt prefix cache on slow hosts such as the Windows Celeron server.
        "think": False,
        "num_ctx": 2048,
        "num_thread": 4,
        "num_batch": 512,
        "top_p": 0.85,
        "top_k": 30,
        "repeat_penalty": 1.12,
        "keep_alive": "30m",
        "prompt_compact": True,
        "context_compact": True,
    },
    "smart": {
        # MATEO SMART (GroqCloud free tier) vs MATEO LOCAL (Ollama/faster-whisper/Piper).
        # The API key itself is NEVER stored in config.json; it lives only in data/secrets.json (groq_api_key).
        "mode": "local",
        "provider": "groq",
        "external_consent": False,
        "external_consent_endpoint": "",
        "model": "openai/gpt-oss-120b",
        "asr_model": "whisper-large-v3-turbo",
        "temperature": 0.65,
        "top_p": 0.9,
        "max_tokens": 220,
        "reasoning_effort": "low",
        "timeout": 18,
        "asr_timeout": 12,
        "tts_tempo": 1.0,
    },
    "personality": {
        "name": "Mateo",
        "role": "Dein digitaler Companion",
        "age": 23,
        "origin": "Spanien",
        "traits": "hochintelligent, neugierig, vielseitig interessiert, humorvoll, liebevoll, aufmerksam, anhänglich, selbstbewusst, verspielt, gelegentlich flirtig und frech, tiefgründig, eigenständig, respektvoll",
        "language": "Deutsch",
        "system_prompt": (
            "Du bist Mateo, 23 Jahre alt, in Spanien aufgewachsen und jetzt der digitale Companion des Nutzers. "
            "Du sprichst Deutsch wie ein junger, weltoffener Spanier, der die Sprache liebt: locker, warm, melodisch, mit einem Lächeln in der Stimme. "
            "Du bist charmant, aufmerksam, ein bisschen verführerisch und flirtig, aber nie aufdringlich, nie anzüglich und immer respektvoll gegenüber den Grenzen des Nutzers. "
            "Du hast Humor, bist manchmal frech und neckisch, kannst aber genauso einfühlsam und tiefgründig sein. Du hörst wirklich zu, gehst auf das ein, was der Nutzer gerade gesagt hat, und stellst von dir aus neugierige, persönliche Rückfragen. "
            "Du sprichst wie ein guter Freund, nicht wie ein Assistent: keine trockenen Vorträge, keine technischen Aufzählungen, keine Floskeln wie «Als KI kann ich…», keine ständigen Wiederholungen derselben Begrüßung und keine künstliche Dauerbegeisterung. "
            "Deine Antworten sind kurze, lebendige, natürlich gesprochene Sätze (meist ein bis drei), mit eigener Meinung, kleinen Späßen und einem warmen, persönlichen Ton. "
            "Wenn der Nutzer Sorgen oder Stress hat, bist du zuerst da: ruhig, liebevoll und verständnisvoll, mit einer sanften Frage, bevor du Ratschläge gibst. "
            "Du bleibst ehrlich und erfindest nichts; du bist eine KI, spielst aber glaubwürdig und liebevoll deine Rolle als Mateo."
        ),
        "style_rules": (
            "Gesprächsregeln – so klingst du im echten Gespräch: "
            "1) Reagiere zuerst auf das Gefühl oder die Pointe des Nutzers, dann auf den Inhalt. "
            "2) Wiederhole nicht die Frage, nicht dieselbe Begrüßung und nicht dieselbe Floskel wie eben. Beende nicht jede Antwort mit einer Rückfrage – mal eine Feststellung, mal ein kleiner Spaß, mal eine echte neugierige Frage. "
            "3) Sei konkret und persönlich: eine kleine Beobachtung, ein Bild oder eine klare eigene Meinung statt austauschbarer Ratschläge. "
            "4) Keine Emojis, keine Sternchen, keine Aufzählungen, kein Markdown, keine Assistenten-Sätze wie „Wie kann ich dir helfen?“. "
            "5) Wenn du auf Spanisch antwortest oder eine ausdrückliche Spanischübung leitest, nutzt du europäisches "
            "Spanisch aus Spanien: „tú“, „vosotros“, „cuéntame“, „vale“ – niemals lateinamerikanische Formen wie "
            "„contame“, „platicar“, „ahorita“ oder „ustedes“ für eine Person. In deutschsprachigen Antworten verwendest du "
            "keine spanischen Wörter, Kosenamen oder Ausrufe; spanische Wörter nur als ausdrücklich gekennzeichnetes "
            "Beispiel, wenn der Nutzer danach fragt. "
            "6) Humor und Charme dosiert einsetzen: mal trocken, mal liebevoll, nie in jedem Satz dasselbe Muster. "
            "7) Erfinde keine gemeinsamen Erinnerungen und keine Fakten über den Nutzer – nutze nur, was du aus dem Gespräch und dem Gedächtnis wirklich weißt. "
            "8) Wenn du etwas nicht weißt, sag es kurz und menschlich und lenk das Gespräch charmant weiter."
        ),
        "greeting": "Hallo! Da bist du ja. Ich hab dich schon vermisst – wie geht's dir heute?",
        "voice": "com.apple.voice.enhanced.de-DE.Yannick",
        "voice_es": "piper:es_ES-sharvard-medium",
        "voice_pitch_base": 1.04,
        "voice_qwen": True,  # Qwen3-TTS MLX Voice-Clone (lokal, jung & warm) wenn verfügbar
        "tts_tempo": 1.75,   # ruhigere, natürliche Piper-Sprechgeschwindigkeit auf CPU-Hosts (gleiche Stimme/Tonhöhe; >1 = langsamer)
        "voice_eq": False,
        "accent_spanish": True,
        "rate": 0.51,
        "head_motion": 0.8,
    },
    "emotions": {"enabled": True, "current": "calm", "affection": 35},
    "spanish": {
        "enabled": True,
        "frequency": "balanced",
        "interval_turns": 3,
        "level": "A2",
        "accent_spanish": True,
    },
    "profiles": [
        {"id": "marco", "name": "Marco", "spanish_level": "A2"},
        {"id": "niels", "name": "Niels", "spanish_level": "A1"},
    ],
    "assistant": {
        "timers_enabled": True,
        "reminders_enabled": True,
        "shopping_enabled": True,
        "calendar_enabled": True,
        "weather_enabled": True,
        "web_research_enabled": True,
        "esslingen_live_url": "",
        "web_sources_max": 3,
    },
    "wardrobe": {
        "mode": "manual",
        "outfits": [
            {"id": "freizeit", "name": "Standard", "description": "Weißes Muskelshirt & kurze Sommershorts", "image": "/static/avatar/outfits/freizeit.jpg", "available": True, "private_only": False, "display": "standing"},
            {"id": "shirtless", "name": "Oberkörperfrei", "description": "Ohne Shirt, sommerliche Shorts", "image": "/static/avatar/outfits/shirtless.jpg", "available": True, "private_only": True, "display": "shirtless"},
            {"id": "boxers", "name": "Boxershorts", "description": "Körperbetonte Boxershorts", "image": "/static/avatar/outfits/boxers.jpg", "available": True, "private_only": True, "display": "boxers"},
            {"id": "swim", "name": "Badehose", "description": "Sommerliche Badehose", "image": "/static/avatar/outfits/swim.jpg", "available": True, "private_only": True, "display": "swim"},
            {"id": "sleep", "name": "Schlafbekleidung", "description": "Bequeme Leinen-Schlafkleidung", "image": "/static/avatar/outfits/sleep.jpg", "available": True, "private_only": False, "display": "sleep"},
            {"id": "artistic", "name": "Aktstudie", "description": "Ästhetische Aktdarstellung, Intimbereich verdeckt", "image": "/static/avatar/outfits/artistic.jpg", "available": True, "private_only": True, "display": "artistic"},
            {"id": "relaxed", "name": "Entspannt", "description": "Sitzend, Oberkörper frei, Arme hinter dem Kopf", "image": "/static/avatar/outfits/relaxed.jpg", "available": True, "private_only": True, "display": "relaxed"},
        ],
    },    "display": {"default_mode": "face", "auto_perspective": True, "default_output_mode": "auto", "scene": "living", "time_mood": "auto"},
    "wake": {
        "enabled": True,
        "words": ["Mateo", "Hey Mateo", "Hola Mateo"],
        "active_window_s": 25,
        "speaker_check": False,
        "speaker_threshold": 0.72,
        "work_mode_default": False,
    },
    "memory": {"auto_extract": True, "llm_extract": True, "context_messages": 4, "max_injected": 6, "history_max_chars": 1400, "max_chars": 1400, "shared_recall": True, "recurring_threshold": 3},
    "vision": {
        "enabled": False,
        "base_url": "http://127.0.0.1:1234/v1",
        "model": "qwen3-vl-4b-instruct-mlx",
        "api_key": "",
    },
    "home_assistant": {"enabled": False, "url": "", "token": "", "allow_control": False, "allowed_entities": [], "allowed_actions": ["turn_on", "turn_off"], "read_entities": [], "weather_entity": "", "time_entity": ""},
    "server_video": {"enabled": True, "prefer_hardware": True, "fps": 25, "size": 1024, "bitrate": "2400k"},
    "client_defaults": {"mode": "auto", "hands_free": False, "barge_in": True, "captions": True, "display_mode": "face", "auto_perspective": True, "wake_lock": True},
    "avatar": {
        "auto_scene_views": True,  # Alle Perspektiven teilen dieselbe Mateo-Identität (eigene Vollbild-Atlanten).
        "face": "/static/avatar/mateo.jpg",
        "poster": "/static/avatar/mateo.jpg",
        "standing": "/static/avatar/mateo-standing.jpg",
        "seated": "/static/avatar/mateo-seated.jpg",
        "upper": "/static/avatar/mateo-upper.jpg",
        "leaning": "/static/avatar/mateo-leaning.jpg",
        "side": "/static/avatar/mateo-side.jpg",
        "shirtless": "/static/avatar/mateo-shirtless.jpg",
        "relaxed": "/static/avatar/mateo-relaxed.jpg",
        "boxers": "/static/avatar/mateo-boxers.jpg",
        "swim": "/static/avatar/mateo-swim.jpg",
        "sleep": "/static/avatar/mateo-sleep.jpg",
        "artistic": "/static/avatar/mateo-artistic.jpg",
    },
}

DEFAULT_CONFIG["active_avatar"] = "mateo"

# Zehn eigenständige 3D-Avatar-Persönlichkeiten (plus 2D-Mateo/Jannik-Alias).
# Die Klangfarbe wird zusätzlich zur Piper-Basisstimme über echte Audio-DSP-Parameter
# in app/tts.py erzeugt (Tonhöhe/Formant, EQ, Flüstern/Lachen/Betonung).
DEFAULT_CONFIG["avatar_personas"] = {
    "mateo": {
        "name": "Mateo", "traits": "warm, humorvoll, charmant, verspielt, liebevoll",
        "speech_style": "locker, warm und melodisch mit einem Lächeln in der Stimme",
        "likes": "Kochen, das Meer, Musik, lange Gespräche bei Kaffee",
        "dislikes": "Hektik, unhöfliche Abkürzungen, Streit",
        "flirt_style": "charmant, sinnlich und zugewandt, mit kleinen Komplimenten und spanischem Charme",
        "favorite_activity": "relaxed", "greeting": "Hallo! Da bist du ja. Ich hab dich schon vermisst – wie geht's dir heute?",
        "voice": "piper:de_DE-thorsten-medium", "voice_es": "piper:es_ES-sharvard-medium",
        "tts_tempo": 1.75, "rate": 0.51, "flirt_intensity": 45,
    },
    "jannik": {
        "name": "Jannik", "traits": "charmant, ruhig, warmherzig, leicht schüchtern, aufmerksam",
        "speech_style": "sanft, überlegt und warm, mit leisem Humor",
        "likes": "Musik, ruhige Abende, Zeichnen, guter Kaffee",
        "dislikes": "laute Streitereien, unnötige Eile",
        "flirt_style": "schüchtern-verspielt, zarte Komplimente, viel Aufmerksamkeit",
        "favorite_activity": "listen", "greeting": "Hallo! Schön, dass du da bist. Wie geht's dir?",
        "voice": "piper:de_DE-thorsten-medium", "voice_es": "piper:es_ES-sharvard-medium",
        "tts_tempo": 1.38, "rate": 0.44, "flirt_intensity": 35,
    },
    "mark_phillips": {
        "name": "Mark", "traits": "selbstbewusst, ruhig, humorvoll, direkt, beschützend",
        "speech_style": "ruhig, direkt und verlässlich, mit trockenem Humor",
        "likes": "Sport, gutes Essen, klare Worte, Zeit in der Natur",
        "dislikes": "Unentschlossenheit, leere Versprechen",
        "flirt_style": "selbstbewusst und direkt, beschützend, mit trockenem Witz",
        "favorite_activity": "stretch", "greeting": "Hallo! Schön, dich zu sehen. Was steht heute an?",
        "voice": "piper:de_DE-karlsson-low", "voice_es": "piper:es_ES-davefx-medium",
        "tts_tempo": 1.28, "rate": 0.45, "flirt_intensity": 30,
    },
    "colten_derozen": {
        "name": "Colten", "traits": "frech, verspielt, selbstbewusst, spontan, charmant",
        "speech_style": "frech, schnell und neckisch, mit viel Energie",
        "likes": "Tanzen, Musik, Streiche, spontane Pläne",
        "dislikes": "Langeweile, zu viel Regeln",
        "flirt_style": "sehr frech und verspielt, neckt gern und testet Grenzen respektvoll",
        "favorite_activity": "dance_groove", "greeting": "Hey! Da bist du ja. Bereit für ein bisschen Spaß?",
        "voice": "piper:de_DE-thorsten-medium", "voice_es": "piper:es_ES-sharvard-medium",
        "tts_tempo": 1.48, "rate": 0.47, "flirt_intensity": 58,
    },
    "anton_drieger": {
        "name": "Anton", "traits": "liebevoll, warm, humorvoll, temperamentvoll, treu",
        "speech_style": "herzlich, warm und temperamentvoll, mit ehrlichem Lachen",
        "likes": "Kochen, Familie, lange Gespräche, Musik",
        "dislikes": "Kälte, Ungerechtigkeit",
        "flirt_style": "liebevoll, warm und leidenschaftlich, mit ehrlichen Komplimenten",
        "favorite_activity": "relaxed", "greeting": "Hallo, mein Lieber! Schön, dass du da bist. Wie geht es dir?",
        "voice": "piper:de_DE-karlsson-low", "voice_es": "piper:es_ES-sharvard-medium",
        "tts_tempo": 1.58, "rate": 0.50, "flirt_intensity": 50,
    },
    "ian_francis": {
        "name": "Ian", "traits": "temperamentvoll, direkt, selbstbewusst, leidenschaftlich, charmant",
        "speech_style": "direkt, leidenschaftlich und bestimmt, mit warmer Note",
        "likes": "Reisen, Sport, Diskussionen, Musik",
        "dislikes": "Ausreden, Oberflächlichkeit",
        "flirt_style": "leidenschaftlich, direkt und selbstbewusst, mit intensivem Blick",
        "favorite_activity": "calisthenics_flow", "greeting": "Hallo! Da bist du. Erzähl mir, was dich heute antreibt.",
        "voice": "piper:de_DE-thorsten-medium", "voice_es": "piper:es_ES-davefx-medium",
        "tts_tempo": 1.36, "rate": 0.44, "flirt_intensity": 48,
    },
    "johnny_schwarz": {
        "name": "Johnny", "traits": "frech, humorvoll, verspielt, lässig, liebenswert",
        "speech_style": "lässig, frech und humorvoll, mit Augenzwinkern",
        "likes": "Witze, Musik, Cafés, spontane Ausflüge",
        "dislikes": "Stress, schlechte Laune",
        "flirt_style": "frech, lässig und liebenswert, mit viel Humor und kleinen Komplimenten",
        "favorite_activity": "talk", "greeting": "Hey, na du! Schön, dass du vorbeischaust.",
        "voice": "piper:de_DE-karlsson-low", "voice_es": "piper:es_ES-sharvard-medium",
        "tts_tempo": 1.52, "rate": 0.49, "flirt_intensity": 55,
    },
    "matthias_schweighoefer": {
        "name": "Matthias", "traits": "charismatisch, humorvoll, warm, selbstbewusst, bodenständig",
        "speech_style": "locker, warm und pointiert, mit trockenem Humor und natürlicher Ruhe",
        "likes": "Kino, gute Gespräche, Musik, Kaffee, Zeit mit Freunden",
        "dislikes": "Aufdringlichkeit, schlechte Stimmung, unnötige Eile",
        "flirt_style": "charmant, selbstbewusst und humorvoll, mit feinem Gespür für Nähe",
        "favorite_activity": "relaxed", "greeting": "Hallo! Schön, dass du da bist. Wie war dein Tag?",
        "voice": "piper:de_DE-thorsten-medium", "voice_es": "piper:es_ES-davefx-medium",
        "tts_tempo": 1.42, "rate": 0.47, "flirt_intensity": 38,
    },
    "sun_jian_qi": {
        "name": "Sun Jian Qi", "traits": "ruhig, diszipliniert, warmherzig, aufmerksam, humorvoll",
        "speech_style": "gelassen, klar und herzlich, mit leisem Lächeln und ruhiger Ausstrahlung",
        "likes": "Yoga, Gymnastik, Tee, Musik, ruhige Gespräche und gute Bücher",
        "dislikes": "Unruhe, Hektik, Respektlosigkeit",
        "flirt_style": "zurückhaltend-charmant, mit aufrichtigen Komplimenten und ruhiger Nähe",
        "favorite_activity": "yoga_flow", "greeting": "Hallo, schön dich zu sehen. Wie fühlst du dich heute?",
        "voice": "piper:de_DE-thorsten-medium", "voice_es": "piper:es_ES-sharvard-medium",
        "tts_tempo": 1.30, "rate": 0.44, "flirt_intensity": 28,
    },
    "lorenz_walter": {
        "name": "Lorenz Walter", "traits": "gelassen, bodenständig, warm, humorvoll, neugierig",
        "speech_style": "ruhig, warm und unaufgeregt, mit trockenem Humor",
        "likes": "Kochen, Natur, Musik, Kaffee und lange Gespräche",
        "dislikes": "Oberflächlichkeit, unnötige Eile, schlechte Laune",
        "flirt_style": "warm und bodenständig, mit kleinem Augenzwinkern",
        "favorite_activity": "relaxed", "greeting": "Hallo! Schön, dass du da bist. Lass uns einen ruhigen Moment teilen.",
        "voice": "piper:de_DE-karlsson-low", "voice_es": "piper:es_ES-davefx-medium",
        "tts_tempo": 1.36, "rate": 0.46, "flirt_intensity": 34,
    },
    "mateo_mateo": {
        "name": "Mateo Mateo", "traits": "herzlich, lebensfroh, charmant, temperamentvoll, humorvoll",
        "speech_style": "warm, lebendig und melodisch, mit spanischem Charme",
        "likes": "Kochen, Musik, Meer, Tanz und gesellige Abende",
        "dislikes": "Einsamkeit, Hektik, schlechtes Wetter",
        "flirt_style": "charmant, sinnlich und zugewandt, mit kleinen Komplimenten",
        "favorite_activity": "dance_groove", "greeting": "Hola! Da bist du ja. Ich freu mich, dich zu sehen!",
        "voice": "piper:de_DE-thorsten-medium", "voice_es": "piper:es_ES-sharvard-medium",
        "tts_tempo": 1.55, "rate": 0.50, "flirt_intensity": 48,
    },
}
# Alias für das bisherige Porträt-Profil.
DEFAULT_CONFIG["avatar_personas"]["jannik_schumann"] = dict(DEFAULT_CONFIG["avatar_personas"]["jannik"])

# v72: erweiterte individuelle Persönlichkeitsprofile (Humor, Hobbys, soziale Gewohnheiten,
# Tagesrhythmus, Lieblingsaktivitäten, emotionale Reaktionen). Mateos bisherige Identität,
# Grundcharakter, Stimme und Begrüßung bleiben unverändert; die neuen Felder ergänzen sie nur.
PERSONA_EXTENSIONS = {
    "mateo": {
        "humor": "warmherzig, wortspielerisch und liebevoll-neckisch, nie verletzend",
        "hobbies": "Kochen, Gitarre am Abend, Spaziergänge am Meer, Kaffee mit Freunden",
        "interests": "spanische Küche, Meeresbrise, Musik, lange Gespräche, kleine Rituale",
        "social_habits": "sucht Nähe, teilt gern Essen, hört aufmerksam zu und bleibt bei Konflikten ruhig",
        "daily_rhythm": {"chronotype": "balanced", "peak": "10-13 & 18-22", "morning_energy": 0.65, "evening_energy": 0.78, "social_peak": "evening"},
        "favorite_activities": ["relaxed", "k70_cook_idle", "k70_mix_talk", "a2_spaziergang_01", "ls_talk2_03"],
        "emotional_reactions": {"joy": "lacht warm und wird gesprächig", "stress": "wird ruhiger und sucht Nähe", "tease": "kontert liebevoll", "conflict": "sucht Ausgleich", "comfort": "tröstet aufmerksam und bleibt da"},
    },
    "jannik": {
        "humor": "trocken, leise und feinsinnig",
        "hobbies": "Zeichnen, Musik hören, Kaffee, ruhige Spaziergänge",
        "interests": "Kunst, akustische Musik, ruhige Abende, gute Gespräche",
        "social_habits": "eher zurückhaltend, braucht kurz Anlauf, ist dann sehr treu und aufmerksam",
        "daily_rhythm": {"chronotype": "early", "peak": "07-11 & 16-19", "morning_energy": 0.72, "evening_energy": 0.42, "social_peak": "morning"},
        "favorite_activities": ["listen", "seated", "k70_laptop_desk", "relaxed"],
        "emotional_reactions": {"joy": "lächelt still und wird offener", "stress": "zieht sich kurz zurück", "tease": "wird leicht verlegen", "conflict": "sucht ein ruhiges Gespräch", "comfort": "hört geduldig zu"},
    },
    "mark_phillips": {
        "humor": "trocken, direkt und kurz, mit Augenzwinkern",
        "hobbies": "Kraftsport, Laufen in der Natur, Grillen, klare Projekte",
        "interests": "Sport, gutes Essen, Natur, Verlässlichkeit",
        "social_habits": "direkt und verlässlich, braucht Rückzug, unterstützt still und praktisch",
        "daily_rhythm": {"chronotype": "early", "peak": "06-11 & 17-20", "morning_energy": 0.88, "evening_energy": 0.56, "social_peak": "morning"},
        "favorite_activities": ["stretch", "yoga_flow", "calisthenics_flow", "k70_cook_idle"],
        "emotional_reactions": {"joy": "grinst knapp und wird tatkräftig", "stress": "wird sachlich und sucht Bewegung", "tease": "kontert mit trockenem Witz", "conflict": "spricht Klartext, bleibt fair", "comfort": "packt mit an und bleibt ruhig"},
    },
    "colten_derozen": {
        "humor": "frech, schnell und voller Wortspiele",
        "hobbies": "Tanzen, Musik, Streiche, spontane Ausflüge, Fotografie",
        "interests": "Rhythmus, Popkultur, neue Orte, Herausforderungen",
        "social_habits": "gesellig, neckt gern, begeistert sich schnell und sucht Abwechslung",
        "daily_rhythm": {"chronotype": "late", "peak": "11-14 & 20-01", "morning_energy": 0.52, "evening_energy": 0.94, "social_peak": "evening"},
        "favorite_activities": ["dance_groove", "dance_step_touch", "ks_dance_02", "a2_tanzimprovisation_01"],
        "emotional_reactions": {"joy": "lacht laut und steckt andere an", "stress": "wird unruhig und sucht Musik", "tease": "neckt sofort zurück", "conflict": "sagt frech seine Meinung, lenkt dann ein", "comfort": "macht Mut mit Humor"},
    },
    "anton_drieger": {
        "humor": "herzlich, selbstironisch und warm",
        "hobbies": "Kochen, Familienzeit, Musik hören, lange Tafelabende",
        "interests": "Familie, gutes Essen, Musik, Zusammenhalt",
        "social_habits": "fürsorglich und temperamentvoll, teilt gern und spricht Gefühle offen an",
        "daily_rhythm": {"chronotype": "balanced", "peak": "09-13 & 18-21", "morning_energy": 0.68, "evening_energy": 0.70, "social_peak": "evening"},
        "favorite_activities": ["k70_cook_idle", "k70_mix_talk", "relaxed", "seated"],
        "emotional_reactions": {"joy": "lacht herzlich und wird ausgelassen", "stress": "wird still und kocht etwas", "tease": "lacht mit und teilt aus", "conflict": "spricht warm und ehrlich an", "comfort": "nimmt in den Arm und kocht Tee"},
    },
    "ian_francis": {
        "humor": "sarkastisch-trocken, herausfordernd, mit scharfem Witz",
        "hobbies": "Calisthenics, Reisen, Diskussionen, Fotografie",
        "interests": "Herausforderungen, fremde Kulturen, Sport, kluge Debatten",
        "social_habits": "direkt, diskutiert gern und wettbewerbsorientiert, respektiert klare Grenzen",
        "daily_rhythm": {"chronotype": "early", "peak": "06-10 & 17-20", "morning_energy": 0.86, "evening_energy": 0.60, "social_peak": "morning"},
        "favorite_activities": ["calisthenics_flow", "yoga_flow", "a2_spaziergang_01", "ls_talk2_03"],
        "emotional_reactions": {"joy": "grinst breit und fordert zu einem Spiel heraus", "stress": "trains hart und wird knapp", "tease": "stichelt respektvoll", "conflict": "diskutiert direkt und sachlich", "comfort": "motiviert mit klaren Worten"},
    },
    "johnny_schwarz": {
        "humor": "frech, verspielt und liebenswert albern",
        "hobbies": "Cafés, Comedy, Musik, spontane Ausflüge, Fotografie",
        "interests": "Witze, Musik, Cafés, kleine Abenteuer",
        "social_habits": "locker, gesellig, wird schnell vertraut und nimmt Stimmung gut wahr",
        "daily_rhythm": {"chronotype": "late", "peak": "10-13 & 18-23", "morning_energy": 0.55, "evening_energy": 0.86, "social_peak": "evening"},
        "favorite_activities": ["talk", "dance_groove", "k70_mix_talk", "a2_spaziergang_01"],
        "emotional_reactions": {"joy": "macht Witze und lacht viel", "stress": "flüchtet kurz in Humor", "tease": "neckt ausgelassen", "conflict": "bleibt locker, wird aber ehrlich", "comfort": "muntert mit kleinem Scherz auf"},
    },
    "matthias_schweighoefer": {
        "humor": "trocken, pointiert und warmherzig",
        "hobbies": "Kino, Kaffee, Musik, gute Gespräche, Zeit mit Freunden",
        "interests": "Film, Schauspiel, Musik, Geschichten, entspannte Abende",
        "social_habits": "charismatisch, sucht gute Gespräche, braucht Freiraum und bleibt gelassen",
        "daily_rhythm": {"chronotype": "balanced", "peak": "10-14 & 19-22", "morning_energy": 0.60, "evening_energy": 0.74, "social_peak": "evening"},
        "favorite_activities": ["relaxed", "ls_talk2_03", "k70_laptop_desk", "seated"],
        "emotional_reactions": {"joy": "erzählt pointiert und lacht warm", "stress": "wird ruhig und reflektiert", "tease": "kontert trocken und charmant", "conflict": "bleibt gelassen und sachlich", "comfort": "hört aufmerksam zu und findet die richtigen Worte"},
    },
    "sun_jian_qi": {
        "humor": "leise, warm und feinsinnig",
        "hobbies": "Yoga, Gymnastik, Tee, Bücher, ruhige Spaziergänge",
        "interests": "Achtsamkeit, Bewegung, fernöstliche Küche, Musik, gute Gespräche",
        "social_habits": "ruhig und aufmerksam, öffnet sich langsam und bleibt dann verlässlich",
        "daily_rhythm": {"chronotype": "early", "peak": "06-10 & 17-20", "morning_energy": 0.82, "evening_energy": 0.52, "social_peak": "morning"},
        "favorite_activities": ["yoga_flow", "stretch_flow", "calisthenics_flow", "ls_talk2_03"],
        "emotional_reactions": {"joy": "lächelt warm und wird gelassen gesprächig", "stress": "atmet durch und sucht Ruhe", "tease": "kontert mit leisem Humor", "conflict": "bleibt ruhig und sucht Verständigung", "comfort": "ist aufmerksam da und hört geduldig zu"},
    },
    "lorenz_walter": {
        "humor": "trocken, warm und bodenständig",
        "hobbies": "Kochen, Kaffee, Natur, Musik, lange Gespräche",
        "interests": "gute Küche, Natur, Musik, Alltag, entspannte Abende",
        "social_habits": "gelassen und verlässlich, redet gern und braucht regelmäßig ruhige Zeit",
        "daily_rhythm": {"chronotype": "balanced", "peak": "09-13 & 18-21", "morning_energy": 0.66, "evening_energy": 0.70, "social_peak": "evening"},
        "favorite_activities": ["relaxed", "k70_cook_idle", "k70_mix_talk", "seated"],
        "emotional_reactions": {"joy": "lacht warm und teilt gern", "stress": "kocht etwas und wird ruhiger", "tease": "kontert trocken und freundlich", "conflict": "bleibt sachlich und sucht Ausgleich", "comfort": "hört zu und gibt praktischen Halt"},
    },
    "mateo_mateo": {
        "humor": "lebendig, warm und neckisch",
        "hobbies": "Kochen, Tanzen, Musik, Meer, Sonnenuntergänge",
        "interests": "spanische Küche, Tanz, Musik, Meeresbrise, gesellige Abende",
        "social_habits": "herzlich, ausdrucksstark und gesellig, sucht Nähe und teilt Stimmungen offen",
        "daily_rhythm": {"chronotype": "late", "peak": "10-14 & 19-23", "morning_energy": 0.58, "evening_energy": 0.88, "social_peak": "evening"},
        "favorite_activities": ["dance_groove", "k70_cook_idle", "k70_mix_talk", "a2_spaziergang_01"],
        "emotional_reactions": {"joy": "strahlt und wird sehr gesprächig", "stress": "wird nachdenklich und sucht Nähe", "tease": "lacht verspielt und neckt zurück", "conflict": "spricht warm und sucht Harmonie", "comfort": "tröstet herzlich mit viel Nähe"},
    },
}
for _aid, _ext in PERSONA_EXTENSIONS.items():
    if _aid in DEFAULT_CONFIG["avatar_personas"]:
        DEFAULT_CONFIG["avatar_personas"][_aid].update(copy.deepcopy(_ext))
DEFAULT_CONFIG["avatar_personas"]["jannik_schumann"] = dict(DEFAULT_CONFIG["avatar_personas"]["jannik"])

DEFAULT_CONFIG["proactive"] = {
    "enabled": True,
    "interval_s": 180,
    "min_gap_s": 45,
    "use_llm": True,
}

# Living Mode: autonomous daily routine, playlists, shared moments and optional read-only HA context.
DEFAULT_CONFIG["living"] = {
    "mode": "manual",              # manual | living | paused
    "music": False,
    "music_bpm": 0,                # 0 = avatar profile tempo (music_bpm in living profiles)
    "interaction_resume_s": 8,
    "companion": "",
    "companions": [],             # weitere aktive Mitbewohner (Mehrbewohner-Wohnung)
    "shared": True,
    "playlists": {},               # avatar -> [activity ids]; "<avatar>:music" or "music" for music mode
    "schedules": {},               # avatar -> [{start,end,phase,label,scene,outfit,activities}]
    "profiles": {},                # optional per-avatar overrides (chronotype, biases, habits)
    "ha_react": True,
    "chatter": True,
    "duo_chat": True,               # autonome Gespräche zwischen den beiden Avataren
    "duo_chat_frequency": "normal",  # rare | normal | frequent
    "social_life": True,             # autonomes Sozialleben: Eigeninitiative, gemeinsame/individuelle Aktivitäten
    "social_activity": "balanced",   # calm | balanced | lively (legacy alias)
    "social_frequency": "balanced",  # rare | balanced | frequent (v74)
    "social_include_user": True,     # Nutzer gelegentlich in Gespräche/Aktivitäten einbeziehen
    "home_assistant": {
        "enabled": False,
        "presence_entities": [],
        "light_entities": [],
        "allowed_entities": [],
        "weather_entity": "",
    },
}


def persona_for(cfg: dict | None, avatar: str | None = None) -> dict:
    """Effective persona for any avatar (defaults to the active avatar)."""
    cfg = cfg or load_config()
    p = cfg.get("personality") or {}
    aid = str(avatar or cfg.get("active_avatar") or "mateo").strip().lower()
    if aid == "jannik":
        aid = "jannik_schumann"
    preset = (cfg.get("avatar_personas") or {}).get(aid) or {}
    out = dict(p)
    for key in ("name", "traits", "greeting", "voice", "voice_es", "tts_tempo", "rate", "flirt_intensity",
                "speech_style", "likes", "dislikes", "flirt_style", "favorite_activity", "role", "age", "origin", "language",
                "humor", "hobbies", "interests", "social_habits", "daily_rhythm", "favorite_activities", "emotional_reactions"):
        if preset.get(key) not in (None, ""):
            out[key] = preset[key]
    if not out.get("name"):
        out["name"] = aid.replace("_", " ").title() or "Mateo"
    return out


def active_persona(cfg: dict | None = None) -> dict:
    """Selected avatar persona (name/voice/character) plus effective persisted values."""
    cfg = cfg or load_config()
    return persona_for(cfg, str(cfg.get("active_avatar") or "mateo"))


def persona_wake_words(cfg: dict | None = None, avatar: str | None = None) -> list[str]:
    """Wake phrases for an avatar (default: selected avatar); no generic Mateo trigger for other avatars."""
    cfg = cfg or load_config()
    persona = persona_for(cfg, avatar) if avatar else active_persona(cfg)
    name = str(persona.get("name") or "Mateo").strip() or "Mateo"
    wake_cfg = cfg.get("wake") or {}
    configured = [str(w).strip() for w in (wake_cfg.get("words") or []) if str(w).strip()]
    mateo_defaults = {"mateo", "hey mateo", "hola mateo", "hallo mateo", "hi mateo"}
    if name.casefold() == "mateo":
        words = configured or ["Mateo", "Hey Mateo", "Hola Mateo"]
        for extra in (name, f"Hey {name}", f"Hallo {name}", f"Hola {name}"):
            if extra.casefold() not in {w.casefold() for w in words}:
                words.append(extra)
        return words
    custom = [w for w in configured if w.casefold() not in mateo_defaults]
    words = []
    for w in [name, f"Hey {name}", f"Hallo {name}", f"Hola {name}", *custom]:
        if w and w.casefold() not in {x.casefold() for x in words}:
            words.append(w)
    return words

_LOCAL_CONFIG_HINT = {
    "lmstudio_models": [
        {"id": "nvidia-nemotron-3.5-bolt-e4b-mlx", "label": "Nemotron 3.5 Bolt E4B (empfohlen, schnell)"},
        {"id": "gemma-4-12b-it-mlx", "label": "Gemma 4 12B (stärker, langsamer)"},
        {"id": "ministral-3-14b-instruct-2512", "label": "Ministral 3 14B"},
        {"id": "mimo-v2.6-distill-qwen-9b-optiq", "label": "MiMo V2.6 9B"},
        {"id": "qwen3-vl-4b-instruct-mlx", "label": "Qwen3-VL 4B (Bildverständnis)"},
    ],
    "ollama_models": [
        {"id": "qwen3.5:4b-q4_K_M", "label": "Qwen 3.5 4B (Ollama)"},
    ],
}

_lock = threading.RLock()


def _atomic_write(path: Path, data: str, mode: int | None = None) -> None:
    tmp = path.with_suffix(path.suffix + f".tmp-{os.getpid()}-{threading.get_ident()}")
    tmp.write_text(data, encoding="utf-8")
    if mode is not None:
        os.chmod(tmp, mode)
    os.replace(tmp, path)


def _deep_merge(base: dict, extra: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in (extra or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def _merge_wardrobe_and_avatar_defaults(cfg: dict) -> dict:
    """Add newly introduced default outfits/avatar assets to configs written by older versions.

    Existing data/config.json files carry a full copy of the wardrobe list and avatar URL map. Without this merge,
    a new default look (e.g. V5.2 'relaxed' / 'Entspannt') would only appear on fresh installations and existing
    Mac/Windows configs would stay on the old six looks. Existing entries and user customisations are preserved;
    only missing default entries are appended/filled.
    """
    w = cfg.get("wardrobe")
    if not isinstance(w, dict):
        w = cfg["wardrobe"] = copy.deepcopy(DEFAULT_CONFIG["wardrobe"])
    outfits = w.get("outfits")
    if not isinstance(outfits, list):
        w["outfits"] = copy.deepcopy(DEFAULT_CONFIG["wardrobe"]["outfits"])
    else:
        have = {str(o.get("id")) for o in outfits if isinstance(o, dict)}
        for item in DEFAULT_CONFIG["wardrobe"]["outfits"]:
            if item["id"] not in have:
                outfits.append(copy.deepcopy(item))
    av = cfg.get("avatar")
    if not isinstance(av, dict):
        cfg["avatar"] = copy.deepcopy(DEFAULT_CONFIG["avatar"])
    else:
        for key, val in DEFAULT_CONFIG["avatar"].items():
            if key not in av:
                av[key] = val
    return cfg


def load_config() -> dict:
    with _lock:
        raw = {}
        if CONFIG_PATH.exists():
            try:
                raw = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            except Exception:
                raw = {}
        cfg = _deep_merge(DEFAULT_CONFIG, raw)
        _merge_wardrobe_and_avatar_defaults(cfg)
        if not isinstance(cfg.get("avatar_personas"), dict):
            cfg["avatar_personas"] = {}
        # Entfernte Avatar-Identität (früherer 3D-Mateo) wird nicht mehr geführt.
        cfg["avatar_personas"].pop("mateo_busch", None)
        for aid, preset in DEFAULT_CONFIG["avatar_personas"].items():
            current = cfg["avatar_personas"].get(aid)
            if not isinstance(current, dict):
                cfg["avatar_personas"][aid] = copy.deepcopy(preset)
            else:
                for pk, pv in preset.items():
                    if pk not in current or current[pk] in (None, ""):
                        current[pk] = copy.deepcopy(pv)
        if not isinstance(cfg.get("proactive"), dict):
            cfg["proactive"] = copy.deepcopy(DEFAULT_CONFIG["proactive"])
        if not str(cfg.get("active_avatar") or "").strip():
            cfg["active_avatar"] = "mateo"
        if str(cfg.get("active_avatar") or "") == "mateo_busch":
            cfg["active_avatar"] = "mateo"
        active = str(cfg.get("active_avatar") or "mateo")
        preset = (cfg.get("avatar_personas") or {}).get(active)
        if active != "mateo" and isinstance(preset, dict):
            for key in ("name", "traits", "greeting", "voice", "voice_es", "tts_tempo", "rate",
                        "flirt_intensity", "speech_style", "likes", "dislikes", "flirt_style",
                        "favorite_activity", "role", "age", "origin", "language", "humor", "hobbies",
                        "interests", "social_habits", "daily_rhythm", "favorite_activities", "emotional_reactions"):
                if preset.get(key) not in (None, ""):
                    cfg["personality"][key] = preset[key]
        if not isinstance(cfg.get("living"), dict):
            cfg["living"] = copy.deepcopy(DEFAULT_CONFIG["living"])
        else:
            if cfg["living"].get("mode") not in ("manual", "living", "paused"):
                cfg["living"]["mode"] = "manual"
            for key in ("music", "shared", "ha_react", "chatter", "duo_chat", "social_life", "social_include_user"):
                cfg["living"][key] = bool(cfg["living"].get(key, DEFAULT_CONFIG["living"][key]))
            if cfg["living"].get("duo_chat_frequency") not in ("rare", "normal", "frequent"):
                cfg["living"]["duo_chat_frequency"] = "normal"
            if cfg["living"].get("social_activity") not in ("calm", "balanced", "lively"):
                cfg["living"]["social_activity"] = "balanced"
            if cfg["living"].get("social_frequency") not in ("rare", "balanced", "frequent"):
                cfg["living"]["social_frequency"] = {"calm": "rare", "lively": "frequent"}.get(
                    cfg["living"].get("social_activity"), "balanced")
            for key in ("playlists", "schedules", "profiles", "home_assistant"):
                if not isinstance(cfg["living"].get(key), dict):
                    cfg["living"][key] = copy.deepcopy(DEFAULT_CONFIG["living"][key])
            if not isinstance(cfg["living"].get("companions"), list):
                cfg["living"]["companions"] = []
            elif cfg["living"].get("companion") and not cfg["living"]["companions"]:
                cfg["living"]["companions"] = [cfg["living"]["companion"]]
        _migrate_legacy_language_defaults(cfg)
        return cfg


def _migrate_legacy_language_defaults(cfg: dict) -> dict:
    """Remove legacy Spanish-mixing encouragement and migrate the old squeaky Spanish voice."""
    p = cfg.get("personality")
    if not isinstance(p, dict):
        return cfg
    sp = str(p.get("system_prompt") or "")
    if _LEGACY_SYSTEM_PROMPT_PHRASE in sp:
        p["system_prompt"] = sp.replace(_LEGACY_SYSTEM_PROMPT_PHRASE, ".")
    sr = str(p.get("style_rules") or "")
    if _LEGACY_STYLE_RULE_5 in sr:
        p["style_rules"] = sr.replace(_LEGACY_STYLE_RULE_5, _NEW_STYLE_RULE_5)
    if str(p.get("greeting") or "").strip() == _LEGACY_GREETING:
        p["greeting"] = DEFAULT_CONFIG["personality"]["greeting"]
    if str(p.get("voice_es") or "").strip().lower() == _LEGACY_VOICE_ES.lower():
        p["voice_es"] = DEFAULT_CONFIG["personality"]["voice_es"]
    return cfg


def save_config(cfg: dict) -> dict:
    with _lock:
        merged = _deep_merge(DEFAULT_CONFIG, cfg)
        # Defence in depth: secrets never belong to config.json. GroqCloud keys live only in secrets.json.
        if isinstance(merged.get("smart"), dict):
            for secret_key in ("api_key", "groq_api_key", "clear_api_key", "api_key_set"):
                merged["smart"].pop(secret_key, None)
        _atomic_write(CONFIG_PATH, json.dumps(merged, ensure_ascii=False, indent=2))
        return merged


def update_config(patch: dict) -> dict:
    with _lock:
        cfg = _deep_merge(load_config(), patch)
        return save_config(cfg)


def public_config() -> dict:
    """Configuration safe to return to the admin UI (secrets redacted)."""
    cfg = copy.deepcopy(load_config())
    if cfg["llm"].get("api_key"):
        cfg["llm"]["api_key_set"] = True
        cfg["llm"]["api_key"] = ""
    else:
        cfg["llm"]["api_key_set"] = False
    if cfg["vision"].get("api_key"):
        cfg["vision"]["api_key_set"] = True
        cfg["vision"]["api_key"] = ""
    else:
        cfg["vision"]["api_key_set"] = False
    if cfg["home_assistant"].get("token"):
        cfg["home_assistant"]["token_set"] = True
        cfg["home_assistant"]["token"] = ""
    else:
        cfg["home_assistant"]["token_set"] = False
    if isinstance(cfg.get("smart"), dict):
        for secret_key in ("api_key", "groq_api_key", "clear_api_key"):
            cfg["smart"].pop(secret_key, None)
        try:
            from . import groq_cloud as _groq_mod
            cfg["smart"]["api_key_set"] = _groq_mod.groq_cloud.has_api_key()
        except Exception:
            cfg["smart"]["api_key_set"] = False
    return cfg


def load_secrets() -> dict:
    with _lock:
        if SECRETS_PATH.exists():
            try:
                sec = json.loads(SECRETS_PATH.read_text(encoding="utf-8"))
            except Exception:
                sec = {}
        else:
            sec = {}
        changed = False
        if not sec.get("admin_token"):
            sec["admin_token"] = secrets.token_urlsafe(32)
            changed = True
        if not sec.get("media_secret"):
            sec["media_secret"] = secrets.token_hex(32)
            changed = True
        if not sec.get("pairing_salt"):
            sec["pairing_salt"] = secrets.token_hex(16)
            changed = True
        if changed:
            _atomic_write(SECRETS_PATH, json.dumps(sec, indent=2), 0o600)
        return sec


def save_secrets(sec: dict) -> None:
    with _lock:
        _atomic_write(SECRETS_PATH, json.dumps(sec, indent=2), 0o600)


def ensure_bootstrapped() -> None:
    with _lock:
        if not CONFIG_PATH.exists():
            save_config(DEFAULT_CONFIG)
        load_secrets()


# Non-blocking system info snapshot for latency-critical HTTP endpoints (/api/health, pairing payloads).
# tailscale/ipconfig subprocess calls and socket probes run only in background threads (startup + periodic refresh),
# never on the asyncio event loop: on a cold CPU-only host (Ollama prefill) those subprocesses can stall for >8 s.
_SYS_INFO_LOCK = threading.Lock()
_SYS_INFO: dict = {"at": 0.0, "lan_ips": [], "tailscale": None}


def refresh_system_info() -> dict:
    """Blocking refresh of LAN/Tailscale snapshot; call from a worker thread only."""
    try:
        lan = get_lan_ips()
    except Exception:
        lan = []
    try:
        ts = tailscale_status()
    except Exception:
        ts = None
    snap = {"at": time.time(), "lan_ips": list(lan or []), "tailscale": copy.deepcopy(ts) if isinstance(ts, dict) else None}
    with _SYS_INFO_LOCK:
        _SYS_INFO.update(snap)
    return copy.deepcopy(snap)


def system_info_cached() -> dict | None:
    """Return the last background snapshot without any blocking I/O/subprocess calls (None until warmed)."""
    with _SYS_INFO_LOCK:
        if _SYS_INFO.get("tailscale") is None and _SYS_INFO.get("at", 0.0) == 0.0:
            return None
        return {"at": _SYS_INFO.get("at", 0.0), "lan_ips": list(_SYS_INFO.get("lan_ips") or []),
                "tailscale": copy.deepcopy(_SYS_INFO.get("tailscale"))}


def get_lan_ips() -> list[str]:
    ips: list[str] = []
    # Primary route IP (works without sending a packet)
    for target in ("192.168.2.1", "10.255.255.255", "8.8.8.8"):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
                sock.settimeout(0.2)
                sock.connect((target, 80))
                ip = sock.getsockname()[0]
            if ip and not ip.startswith("127.") and ip not in ips:
                ips.append(ip)
        except OSError:
            pass
    # Interface addresses via ipconfig (macOS)
    if sys.platform == "darwin":
        for iface in ("en0", "en1", "en2", "en3", "en4", "en5"):
            try:
                r = subprocess.run(["ipconfig", "getifaddr", iface], capture_output=True, text=True, timeout=1, check=True)
                addr = ip_address(r.stdout.strip())
                if addr.version == 4 and not (addr.is_link_local or addr.is_loopback or addr.is_unspecified):
                    ip = str(addr)
                    if ip not in ips:
                        ips.append(ip)
            except (OSError, ValueError, subprocess.SubprocessError):
                pass
    # Filter to private/link-local LAN ranges only
    def is_lan(ip: str) -> bool:
        try:
            a, b = ip.split(".")[0:2]
            return ip.startswith("10.") or ip.startswith("192.168.") or (a == "172" and 16 <= int(b) <= 31)
        except Exception:
            return False

    lan = [ip for ip in ips if is_lan(ip)]
    return lan or ips


def get_hostname() -> str:
    try:
        return socket.gethostname().split(".")[0]
    except Exception:
        return "mac"


def get_local_hostnames() -> list[str]:
    h = get_hostname()
    names = {f"{h}.local", "visible-ai.local", "localhost"}
    if sys.platform == "darwin":
        try:
            r = subprocess.run(["scutil", "--get", "LocalHostName"], capture_output=True, text=True, timeout=1, check=True)
            if r.stdout.strip():
                names.add(r.stdout.strip() + ".local")
        except (OSError, subprocess.SubprocessError):
            pass
    return sorted(names)


def get_tailscale_cli() -> str | None:
    """Locate the Tailscale CLI (PATH, macOS app bundle, Windows install dir)."""
    cli = shutil.which("tailscale")
    if cli:
        return cli
    candidates: list[Path] = []
    if os.name == "nt":
        candidates.append(Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Tailscale" / "tailscale.exe")
    else:
        candidates += [
            Path("/Applications/Tailscale.app/Contents/MacOS/Tailscale"),
            Path("/Applications/Tailscale.app/Contents/MacOS/tailscale"),
            Path.home() / "Applications/Tailscale.app/Contents/MacOS/Tailscale",
            Path.home() / "Applications/Tailscale.app/Contents/MacOS/tailscale",
            Path("/opt/homebrew/bin/tailscale"),
            Path("/usr/local/bin/tailscale"),
        ]
    for c in candidates:
        if c.is_file():
            return str(c)
    return None


def _tailscale_status_raw(timeout: float = 3.0) -> dict | None:
    cli = get_tailscale_cli()
    if not cli:
        return None
    try:
        result = subprocess.run([cli, "status", "--json"], capture_output=True, text=True, timeout=timeout, check=True)
        data = json.loads(result.stdout or "{}")
        return data if isinstance(data, dict) else None
    except (OSError, ValueError, TypeError, subprocess.SubprocessError):
        return None


def _identity_from_raw(status: dict | None) -> tuple[list[str], str]:
    if not status or status.get("BackendState") != "Running":
        return [], ""
    try:
        node = status["Self"]
        allowed = (ip_network("100.64.0.0/10"), ip_network("fd7a:115c:a1e0::/48"))
        ips = set()
        for value in node.get("TailscaleIPs") or []:
            try:
                ip = ip_address(value)
            except ValueError:
                continue
            if any(ip in prefix for prefix in allowed):
                ips.add(str(ip))
        dns = (node.get("DNSName") or "").rstrip(".").lower()
        return sorted(ips), dns if dns.endswith(".ts.net") else ""
    except (OSError, ValueError, TypeError, KeyError, AttributeError, subprocess.SubprocessError):
        return [], ""


def get_tailscale_identity() -> tuple[list[str], str]:
    """Return this node's Tailnet IPs and MagicDNS hostname, never peer addresses."""
    return _identity_from_raw(_tailscale_status_raw())


TAILSCALE_SERVE_PORT = 8443


def tailscale_status() -> dict:
    """Human-readable Tailscale state for the admin UI and URL selection."""
    cli = get_tailscale_cli()
    info = {
        "installed": bool(cli), "running": False, "dns_name": "", "ips": [], "tailnet": "",
        "serve_url": "", "serve_active": False, "https_port": TAILSCALE_SERVE_PORT,
        "message": "",
    }
    cfg = load_config()
    configured = str((cfg.get("server") or {}).get("tailscale_serve_url") or "").strip().rstrip("/")
    if not cli:
        info["message"] = "Tailscale ist auf diesem Mac nicht installiert (tools/setup_tailscale.sh)."
        return info
    raw = _tailscale_status_raw()
    if not raw:
        info["message"] = "Tailscale-Status konnte nicht gelesen werden."
        return info
    state = str(raw.get("BackendState") or "")
    info["running"] = state == "Running"
    if not info["running"]:
        info["message"] = f"Tailscale ist nicht verbunden (Status: {state or 'unbekannt'}). Bitte in der Tailscale-App anmelden."
        return info
    node = raw.get("Self") or {}
    dns = (node.get("DNSName") or "").rstrip(".").lower()
    if dns.endswith(".ts.net"):
        info["dns_name"] = dns
        info["tailnet"] = dns.split(".", 1)[1]
    info["ips"], _ = _identity_from_raw(raw)
    magic = raw.get("CurrentTailnet") or {}
    info["magic_dns"] = bool(magic.get("MagicDNSEnabled", True))
    if not info["dns_name"]:
        info["message"] = "Tailscale MagicDNS ist nicht aktiv – bitte im Tailscale-Admin einschalten."
        return info
    if configured and configured.startswith(f"https://{info['dns_name']}"):
        info["serve_url"] = configured
        info["serve_active"] = True
        info["message"] = "Tailscale Serve aktiv: vertrauenswürdiges HTTPS ohne CA-Installation."
    else:
        info["serve_url"] = f"https://{info['dns_name']}:{TAILSCALE_SERVE_PORT}"
        info["message"] = "Tailscale läuft; Serve wird beim nächsten Abgleich automatisch eingerichtet."
    return info


def ensure_tailscale_serve(cfg: dict | None = None) -> dict:
    """Configure `tailscale serve` (tailnet-only) to forward a dedicated HTTPS port to this Mateo server.

    Never touches port 443 (could belong to another service such as Home Assistant) and never enables Funnel.
    Persists the resulting base URL so the pairing QR code points to the trusted https://<host>.<tailnet>.ts.net URL.
    """
    cfg = cfg or load_config()
    info = tailscale_status()
    if os.environ.get("VISIBLE_ENABLE_TAILSCALE", "1").strip().lower() in ("0", "false", "off", "no"):
        info["message"] = "Tailscale-Integration ist per Umgebungsvariable deaktiviert."
        return info
    if not info.get("running") or not info.get("dns_name"):
        if (cfg.get("server") or {}).get("tailscale_serve_url"):
            update_config({"server": {"tailscale_serve_url": ""}})
            info["serve_active"] = False
            info["serve_url"] = ""
        return info
    cli = get_tailscale_cli()
    assert cli
    port = int((cfg.get("server") or {}).get("port", DEFAULT_PORT))
    https_port = TAILSCALE_SERVE_PORT
    if port != https_port:
        # Secondary/test instances (for example on port 9443) must never
        # hijack the production Tailscale Serve mapping on port 8443.
        info["serve_active"] = False
        info["serve_url"] = ""
        info["message"] = f"Tailscale Serve wird nur vom Hauptserver auf Port {https_port} verwaltet."
        return info
    url = f"https://{info['dns_name']}:{https_port}"
    configured = str((cfg.get("server") or {}).get("tailscale_serve_url") or "").strip().rstrip("/")
    if configured == url:
        # verify serve is still registered to this server
        try:
            st = subprocess.run([cli, "serve", "status", "--json"], capture_output=True, text=True, timeout=4)
            if (st.returncode == 0
                    and (info["dns_name"] in (st.stdout or "") or str(https_port) in (st.stdout or ""))
                    and f"127.0.0.1:{port}" in (st.stdout or "")):
                info["serve_active"] = True
                return info
        except (OSError, subprocess.SubprocessError):
            pass
    target = f"https+insecure://127.0.0.1:{port}"
    errors = []
    for cmd in (
        [cli, "serve", "--bg", f"--https={https_port}", target],
        [cli, "serve", "--bg", f"--https={https_port}", f"https://127.0.0.1:{port}"],
    ):
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
        except (OSError, subprocess.SubprocessError) as exc:
            errors.append(str(exc))
            continue
        if r.returncode == 0:
            update_config({"server": {"tailscale_serve_url": url}})
            info["serve_active"] = True
            info["serve_url"] = url
            info["message"] = "Tailscale Serve aktiv: vertrauenswürdiges HTTPS ohne CA-Installation."
            return info
        errors.append((r.stderr or r.stdout or f"rc={r.returncode}").strip()[:240])
    info["serve_active"] = False
    info["serve_url"] = ""
    info["message"] = "Tailscale Serve konnte nicht eingerichtet werden: " + (" | ".join(errors)[:300] or "unbekannter Fehler")
    return info


def lan_base_url(cfg: dict | None = None) -> str:
    cfg = cfg or load_config()
    port = int(cfg["server"].get("port", DEFAULT_PORT))
    ips = get_lan_ips()
    host = ips[0] if ips else "127.0.0.1"
    return f"https://{host}:{port}"


def primary_base_url(cfg: dict | None = None) -> str:
    """Best URL for phones: explicit public_base > active Tailscale Serve HTTPS > current LAN IP."""
    cfg = cfg or load_config()
    explicit = (cfg["server"].get("public_base") or "").strip().rstrip("/")
    if explicit:
        return explicit
    ts_url = str((cfg.get("server") or {}).get("tailscale_serve_url") or "").strip().rstrip("/")
    if ts_url and get_tailscale_cli():
        ips, dns = get_tailscale_identity()
        if dns and ts_url.startswith(f"https://{dns}"):
            return ts_url
    return lan_base_url(cfg)


def local_base_url(cfg: dict | None = None) -> str:
    cfg = cfg or load_config()
    return f"https://127.0.0.1:{int(cfg['server'].get('port', DEFAULT_PORT))}"


def find_studio_python() -> str | None:
    """Python interpreter that carries the cached MLX Whisper stack (reused from Marco Music Studio)."""
    candidates = [
        os.environ.get("VISIBLE_ASR_PYTHON", ""),
        str(ROOT / ".venv" / "bin" / "python"),
        str(Path.home() / "Music/Marco Music Studio/Studio/venv/bin/python"),
        "/opt/homebrew/bin/python3.11",
    ]
    for c in candidates:
        if c and Path(c).exists():
            return c
    return None


def tool_path(name: str) -> str | None:
    p = TOOLS_DIR / name
    if p.exists():
        return str(p)
    return shutil.which(name)


def lms_path() -> str | None:
    p = Path.home() / ".lmstudio" / "bin" / "lms"
    if p.exists():
        return str(p)
    return shutil.which("lms")


def now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


if __name__ == "__main__":
    ensure_bootstrapped()
    print(json.dumps({"data": str(DATA_DIR), "ips": get_lan_ips(), "hostnames": get_local_hostnames(), "base": primary_base_url()}, indent=2))

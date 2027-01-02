"""Speech synthesis with code-switching: German via macOS neural voice (or Piper on other platforms), European Spanish via Piper."""
from __future__ import annotations

import asyncio
import base64
import json
import logging
import math
import os
import platform
import re
import shutil
import sys
import time
from pathlib import Path

log = logging.getLogger("visible.tts")

from . import config
from .emotions import clamp_voice
from .rig import build_timeline, expand_spoken_tokens, word_to_visemes, DURATION_MS

TARGET_SR = 22050

_SPANISH_WORDS = {
    "hola", "buenos", "buenas", "días", "dias", "tardes", "noches", "gracias", "por", "favor", "qué", "que",
    "cómo", "como", "estás", "estas", "muy", "bien", "tú", "tu", "yo", "soy", "eres", "está", "esta", "estoy", "tengo",
    "hambre", "ganas", "cocinar", "cocina", "cocinamos", "vamos", "claro", "vale", "venga", "guapo", "guapa", "encanta",
    "hasta", "luego", "adiós", "adios", "sí", "pero", "ahora", "hoy", "mañana", "manana", "playa", "mercado",
    "corazón", "corazon", "cariño", "cariño", "besos", "abrazos", "quiero", "quieres", "amor", "vida", "noche", "tarde",
    "mañana", "desayuno", "café", "cafe", "cerveza", "vino", "agua", "comida", "cena", "sartén", "sarten", "aceite",
    "oliva", "cebolla", "ajo", "probar", "aproveche", "delicioso", "picante", "receta", "compra", "cuánto", "cuanto",
    "cuesta", "barato", "bolsa", "pagar", "viaje", "billete", "dónde", "donde", "perderse", "perdido", "ánimo", "animo",
    "pena", "poco", "paso", "español", "espanol", "españa", "espana", "hoy", "juntos", "juntas", "contigo", "conmigo",
    "nos", "encanta", "apetece", "menos", "mucho", "gusto", "perfecto", "genial", "increíble",
    "increible", "bueno", "buena", "malo", "mala", "grande", "pequeño", "pequeno", "bonito", "bonita", "hermoso", "hermosa",
    "rico", "rica", "contento", "contenta", "feliz", "triste", "cansado", "cansada", "escucha", "mira", "ven", "dime",
    "hablar", "hablas", "español", "practicar", "practicamos", "lección", "leccion", "palabra", "frase", "significa",
    "llama", "llamas", "llamo", "llueve", "sol", "calor", "frío", "frio", "verano", "invierno", "familia", "amigo",
    "amiga", "hermano", "hermana", "madre", "padre", "casa", "cocina", "mesa", "silla", "puerta", "ventana", "libro",
    "música", "musica", "baile", "bailar", "cantar", "canto", "corazón", "abrazo", "beso", "quiero", "te quiero",
    # Unambiguous Spanish function/verb forms (avoid short ambiguous tokens such as me/no/de/en/la).
    "para", "pero", "porque", "cuando", "donde", "eres", "tienes", "tiene", "puedo", "puedes", "gusta", "gustan",
    "gustaría", "gustaria", "algo", "nada", "más", "mas", "también", "tambien", "todavía", "todavia", "siempre", "nunca",
    "aquí", "aqui", "allí", "alli", "cuéntame", "cuentame", "recomiendas", "recomendación", "recomendacion", "planes",
    "día", "dia", "alegro", "estés", "estes", "verdad", "encantar", "estupendo",
}
_GERMAN_WORDS = {
    "ich", "du", "er", "sie", "es", "wir", "ihr", "bin", "bist", "ist", "sind", "war", "nicht", "und", "oder", "aber",
    "der", "die", "das", "den", "dem", "des", "ein", "eine", "einen", "einem", "einer", "mit", "auf", "für", "fuer",
    "von", "zu", "zum", "zur", "im", "in", "am", "an", "auch", "noch", "wie", "was", "wer", "wo", "wann", "warum",
    "dass", "wenn", "dann", "doch", "ja", "nein", "bitte", "danke", "hallo", "tschüss", "tschüss", "sehr", "gern", "gerne",
    "heute", "morgen", "gestern", "schön", "schoen", "dir", "dich", "mir", "mich", "dein", "deine", "mein", "meine",
    "kannst", "kann", "will", "möchte", "moechte", "mag", "magst", "weißt", "weisst", "erzähl", "erzaehl", "über", "ueber",
    "auf", "spanisch", "deutsch", "bedeutet", "heißt", "heisst", "sagt", "man", "wir", "kochen", "zusammen", "weiß",
    "weis", "noch", "schon", "mal", "kurz", "lass", "uns", "gehen", "komm", "gut", "toll", "wunderbar", "natürlich",
    "natuerlich", "vielleicht", "eigentlich", "wirklich", "genau", "also", "so", "ist", "das", "ein", "wort", "üben",
    "ueben", "sprechen", "sprich", "nach", "bitte", "langsam", "deutlich", "verstehst", "verstehe", "bedeutet", "klingt",
}


def sanitize_for_speech(text: str) -> str:
    """Remove markdown / emoji / URLs so the spoken text sounds natural."""
    t = text or ""
    t = re.sub(r"\[\[\s*/?\s*(?:laugh|lacht|lachen|whisper|flüstern|fluestern|emphasis|betont)\s*\]\]", " ", t, flags=re.I)
    t = re.sub(r"```.*?```", " ", t, flags=re.S)
    t = re.sub(r"`([^`]*)`", r"\1", t)
    t = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", t)
    t = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", t)
    t = re.sub(r"https?://\S+", " ", t)
    t = re.sub(r"(\*\*|__|\*|_|~~|#+\s*)", "", t)
    t = re.sub(r"^\s*[-•]\s+", "", t, flags=re.M)
    t = re.sub(r"(?m)^\s*\d+[.)]\s+", "", t)
    t = re.sub(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F]", "", t)
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\s*\n\s*", ", ", t)
    t = re.sub(r"\s+([,.!?;:])", r"\1", t)
    return t.strip(" ,\n\t")


def split_for_speech(text: str, first_max: int = 90, max_chars: int = 240) -> list[str]:
    text = sanitize_for_speech(text)
    if not text:
        return []
    sentences = re.split(r"(?<=[.!?…])\s+|(?<=[;:])\s+", text)
    chunks: list[str] = []
    buf = ""
    for s in sentences:
        s = s.strip()
        if not s:
            continue
        if not buf:
            buf = s
        elif len(buf) + 1 + len(s) <= max_chars:
            buf = buf + " " + s
        else:
            chunks.append(buf); buf = s
    if buf:
        chunks.append(buf)
    if chunks and len(chunks[0]) > first_max:
        first = chunks[0]; m = None
        for mm in re.finditer(r"[,–—]\s+", first[:first_max]):
            if mm.start() > 25:
                m = mm
        if m:
            chunks[0:1] = [first[: m.start()].strip(), first[m.start():].strip()]
    return [c for c in chunks if sanitize_for_speech(c)]


# ---------------------------------------------------------------------------
# Language span detection (German ↔ European Spanish)
# ---------------------------------------------------------------------------
def _lang_scores(seg: str) -> tuple[float, float]:
    low = seg.lower()
    es = 0.0
    de = 0.0
    for ch in ("¿", "¡"):
        if ch in low:
            es += 1.0
    # Single accented vowels are weak evidence (short ASR/garbled clips such as "Já, kýp." must stay
    # in the conversation language); real Spanish words/function words below carry the decision.
    for ch in ("ñ", "á", "é", "í", "ó", "ú"):
        if ch in low:
            es += 0.25
    # German-specific characters / umlauts count for German (ä/ö/ü also exist rarely in Spanish)
    for ch in ("ß", "ä", "ö", "ü"):
        if ch in low:
            de += 0.25
    words = re.findall(r"[a-záéíóúüñß]+", low)
    for w in words:
        if w in _SPANISH_WORDS:
            es += 1.0
        if w in _GERMAN_WORDS:
            de += 1.0
    # Spanish endings / function words
    if re.search(r"\b(qué\s+tal|qué|cómo|estás|hola|buenos|buenas|gracias|guapo|guapa|cariño|vamos|claro|venga|dónde|cuándo|quién|cuéntame|cuentame|recomiendas|esta\s+noche|qué\s+planes|me\s+gustaría|me\s+gusta)\b", low):
        es += 1.2
    if re.search(r"\b(ich|du|bist|ist|nicht|und|der|die|das|ein|eine|mit|auf|für|wie|was|dass|heißt|bedeutet)\b", low):
        de += 1.2
    return es, de


def _is_spanish(seg: str) -> bool:
    es, de = _lang_scores(seg)
    return es > de and es >= 1.0


def split_language_spans(text: str) -> list[dict]:
    """Split a chunk into [{'text':..., 'lang':'de'|'es'}] spans so Spanish is pronounced natively."""
    text = text.strip()
    if not text:
        return []
    sentences = [s.strip() for s in re.split(r"(?<=[.!?…])\s+", text) if s.strip()]
    out: list[dict] = []

    def add(seg: str, lang: str) -> None:
        seg = seg.strip()
        if not seg:
            return
        if out and out[-1]["lang"] == lang:
            out[-1]["text"] += " " + seg
        else:
            out.append({"text": seg, "lang": lang})

    for sent in sentences:
        if _is_spanish(sent):
            add(sent, "es")
            continue
        # Look for embedded Spanish in quotes: „…“, "...", «…»
        m = re.search(r"([„“\"«»])([^“”\"«»]{2,90})([“”\"«»])", sent)
        if m and _is_spanish(m.group(2)):
            before, inner, after = sent[: m.start()], m.group(2).strip(), sent[m.end():]
            if before.strip(" ,;:–—-"):
                add(before.rstrip(" ,;:–—-") + ".", "de")
            add(inner, "es")
            if after.strip(" ,;:–—-"):
                add(after.lstrip(" ,;:–—-"), "de")
            continue
        # Look for Spanish after a colon, e.g. "Auf Spanisch sagt man: Buenas noches."
        m = re.search(r":\s*([^:]{2,90})$", sent)
        if m and _is_spanish(m.group(1)):
            before = sent[: m.start()]
            add(before + ".", "de")
            add(m.group(1).strip(), "es")
            continue
        add(sent, "de")
    return out


# ---------------------------------------------------------------------------
# Engine helpers
# ---------------------------------------------------------------------------
def _piper_model(lang: str, prefer: str | None = None, explicit_voice: str | None = None) -> Path | None:
    base = config.ASSETS_DIR / "voices" / lang
    if not base.exists():
        return None
    models = sorted(base.glob("*.onnx"))
    if not models:
        return None
    if lang == "de":
        if platform.system() == "Darwin":
            pref = ["thorsten-high", "thorsten-medium", "thorsten", "karlsson", "pavoque"]
        else:
            # On CPU-only hosts (Windows/Linux, e.g. Celeron N5105 without AVX2) thorsten-high is far too slow;
            # thorsten-medium sounds nearly as good but runs in (near) real time.
            pref = ["thorsten-medium", "thorsten-high", "thorsten", "karlsson", "pavoque"]
        override = os.environ.get("VISIBLE_PIPER_DE_MODEL", "").strip().lower()
        if override:
            pref = [override, *pref]
    else:
        # es_ES-sharvard-medium is a deeper, natural male voice; its pitch/speed matches Thorsten much
        # better than the high-pitched davefx voice. es_ES-davefx-medium remains as fallback/opt-in.
        pref = ["sharvard", "davefx", "carlfm", "ald"]
        override = os.environ.get("VISIBLE_PIPER_ES_MODEL", "").strip().lower()
        if override:
            pref = [override, *pref]
    if prefer:
        pname = str(prefer).strip().lower()
        if pname.endswith(".onnx"):
            pname = pname[:-5]
        if pname:
            pref = [pname, *pref]
    # Honour an explicitly configured Piper voice (personality.voice / voice_es) before defaults.
    # AVSpeech identifiers (not starting with "piper:") are ignored for Piper selection.
    try:
        if explicit_voice is not None:
            configured = str(explicit_voice or "").strip()
        else:
            p_now = config.load_config().get("personality") or {}
            key = "voice_es" if lang == "es" else "voice"
            configured = str(p_now.get(key) or "").strip()
        if configured.lower().startswith("piper:"):
            cname = configured.split(":", 1)[1].strip().lower()
            if cname.endswith(".onnx"):
                cname = cname[:-5]
            if cname:
                pref = [cname, *pref]
    except Exception:
        pass
    for p in pref:
        for m in models:
            if p in m.name.lower():
                return m
    return models[0]


def _piper_cmd() -> list[str]:
    bin_name = "piper.exe" if os.name == "nt" else "piper"
    local = Path(sys.executable).parent / bin_name
    if local.exists():
        return [str(local)]
    w = shutil.which("piper")
    if w:
        return [w]
    return [sys.executable, "-m", "piper"]


def _av_helper() -> str | None:
    if platform.system() != "Darwin":
        return None
    return config.tool_path("visible-tts")


# ---------------------------------------------------------------------------
# Qwen3-TTS (MLX, local voice cloning) – primary German + Spanish voice on Apple Silicon
# ---------------------------------------------------------------------------
QWEN_MODEL = "mlx-community/Qwen3-TTS-12Hz-1.7B-Base-4bit"
_QWEN_VOICES = {
    "de": (config.ASSETS_DIR / "voices" / "mateo_v2" / "ref_de.wav", config.ASSETS_DIR / "voices" / "mateo_v2" / "ref_de.txt"),
    "es": (config.ASSETS_DIR / "voices" / "mateo_v2" / "ref_es.wav", config.ASSETS_DIR / "voices" / "mateo_v2" / "ref_es.txt"),
}


def _qwen_python() -> Path | None:
    if platform.system() != "Darwin":
        return None
    py = config.ROOT / "tools" / "tts-venv" / "bin" / "python"
    worker = config.ROOT / "app" / "workers" / "qwen_tts_worker.py"
    if not (py.exists() and worker.exists()):
        return None
    return py


def _qwen_model_cached() -> bool:
    hub = Path.home() / ".cache" / "huggingface" / "hub" / ("models--" + QWEN_MODEL.replace("/", "--"))
    return hub.exists() and any(hub.rglob("*.safetensors"))


def qwen_available() -> bool:
    return _qwen_python() is not None and _qwen_model_cached() and all(w.exists() and t.exists() for w, t in _QWEN_VOICES.values())


def _qwen_enabled(cfg: dict | None = None, avatar: str | None = None) -> bool:
    if os.environ.get("VISIBLE_TTS_QWEN", "1").strip().lower() in ("0", "false", "off", "no"):
        return False
    cfg = cfg or config.load_config()
    if not bool((cfg.get("personality", {}) or {}).get("voice_qwen", True)):
        return False
    # The local Qwen reference voice is Mateo's clone. Other avatars must use
    # their own configured voice instead of sounding like Mateo.
    av = str(avatar if avatar is not None else (cfg.get("active_avatar") or "mateo")).strip().lower()
    if av != "mateo":
        return False
    return qwen_available()


def tts_info() -> dict:
    de_model = _piper_model("de")
    es_model = _piper_model("es")
    av = _av_helper()
    cfg = config.load_config()
    if _qwen_enabled(cfg):
        return {
            "engine_de": "Qwen3-TTS 1.7B Voice-Clone (MLX 4-bit, Mateo v2 – warm & jung)",
            "engine_es": "Qwen3-TTS 1.7B Voice-Clone (MLX 4-bit, Mateo v2 – español)",
            "pitch_base": 1.0,
            "voice_eq": False,
            "voices": {"de": True, "es": True},
            "de_model": QWEN_MODEL, "es_model": QWEN_MODEL,
        }
    av_voice = (cfg.get("personality", {}) or {}).get("voice", "")
    av_label = "AVSpeechSynthesizer"
    if "Yannick" in av_voice:
        av_label += " (Yannick Enhanced, jung & warm)"
    elif "Viktor" in av_voice:
        av_label += " (Viktor Enhanced)"
    elif "Markus" in av_voice:
        av_label += " (Markus Enhanced)"
    return {
        "engine_de": (av_label + " + Warm-EQ") if av else ("Piper " + de_model.stem if de_model else "nicht verfügbar"),
        "engine_es": "Piper " + es_model.stem if es_model else "nicht verfügbar",
        "pitch_base": (cfg.get("personality", {}) or {}).get("voice_pitch_base", 1.0),
        "voice_eq": bool((cfg.get("personality", {}) or {}).get("voice_eq", True)),
        "voices": {"de": (av is not None) or (de_model is not None), "es": es_model is not None},
        "de_model": de_model.name if de_model else None, "es_model": es_model.name if es_model else None,
    }


def _estimate_words(wav_path: Path, text: str, lang: str = "de") -> tuple[list[dict], float, int]:
    """Estimate word timings for engines without native markers (Piper, Qwen3-TTS) from audio activity + syllables.

    Improved acoustic anchoring: punctuation pauses in the text are matched to the actual silence gaps detected in
    the RMS envelope (phrase-level alignment), and words inside each phrase are distributed by syllable/letter weight.
    This keeps cumulative drift out of longer sentences without loading an extra alignment model.
    """
    import numpy as np
    import soundfile as sf

    x, sr = sf.read(str(wav_path), dtype="float32", always_2d=True)
    mono = x[:, 0]
    duration = len(mono) / float(sr)
    hop = max(1, int(sr * 0.01))
    n = max(1, len(mono) // hop)
    if len(mono) >= hop:
        frames = mono[: n * hop].reshape(n, hop)
        rms = np.sqrt((frames * frames).mean(axis=1))
    else:
        rms = np.array([float(np.sqrt((mono * mono).mean()))])
    peak = float(rms.max()) if len(rms) else 0.0
    thresh = max(0.004, peak * 0.08)
    active = rms >= thresh
    act_idx = np.where(active)[0]
    if len(act_idx):
        t_start = max(0.0, act_idx[0] * 0.01)
        t_end = min(duration, (act_idx[-1] + 1) * 0.01)
    else:
        t_start, t_end = 0.0, duration

    tokens = [t for t in re.split(r"\s+", text.strip()) if t]
    if not tokens:
        return [], duration, sr

    spoken_tokens: list[str] = []
    weights: list[float] = []
    pauses: list[float] = []
    for tok in tokens:
        spoken = expand_spoken_tokens(tok, lang).lower()
        pieces = re.findall(r"[a-zäöüßáéíóúñ]+", spoken)
        if not pieces:
            if pauses:
                pauses[-1] = max(pauses[-1], 0.9)
            continue
        spoken_tokens.append(tok)
        clean = " ".join(pieces)
        vowels = len(re.findall(r"[aeiouäöüáéíóú]+", clean)) or 1
        w = max(1.6, vowels * 1.9 + len(clean) * 0.28)
        w += max(0, len(clean) - 8) * 0.35
        weights.append(w)
        p = 0.0
        tail = tok.rstrip("\"“”')]»")
        if tail.endswith((",", ";", ":")):
            p = 0.8
        elif tail.endswith((".", "!", "?", "…")):
            p = 1.3
        pauses.append(p)
    if not spoken_tokens:
        return [], duration, sr

    # ---- detect actual silence gaps inside the speech window
    def detect_segments(t0: float, t1: float) -> list[tuple[float, float]]:
        i0, i1 = max(0, int(t0 / 0.01)), min(len(rms), int(round(t1 / 0.01)))
        if i1 <= i0:
            return [(t0, t1)]
        segs: list[tuple[float, float]] = []
        start = None
        silence = 0
        gap_min = 14  # >= 140 ms silence separates phrases (shorter closures stay inside a phrase)
        for i in range(i0, i1):
            if active[i]:
                if start is None:
                    start = i
                silence = 0
            elif start is not None:
                silence += 1
                if silence >= gap_min:
                    segs.append((start * 0.01, min(t1, (i - silence + 1) * 0.01 + 0.02)))
                    start = None
                    silence = 0
        if start is not None:
            segs.append((start * 0.01, t1))
        cleaned: list[tuple[float, float]] = []
        for sp, ep in segs:
            if cleaned and (sp - cleaned[-1][1]) < 0.04:
                cleaned[-1] = (cleaned[-1][0], max(cleaned[-1][1], ep))
            elif ep - sp >= 0.03:
                cleaned.append((sp, ep))
        return cleaned or [(t0, t1)]

    segments = detect_segments(t_start, t_end)

    # ---- group tokens by punctuation pauses (internal phrase boundaries only)
    groups: list[dict] = []
    cur_tokens: list[int] = []
    for i in range(len(spoken_tokens)):
        cur_tokens.append(i)
        is_last = i == len(spoken_tokens) - 1
        if pauses[i] > 0 and not is_last:
            groups.append({"tokens": cur_tokens, "pause": pauses[i]})
            cur_tokens = []
    if cur_tokens:
        groups.append({"tokens": cur_tokens, "pause": 0.0})
    if not groups:
        groups = [{"tokens": list(range(len(spoken_tokens))), "pause": 0.0}]

    # proportional phrase layout as initial estimate
    speech_weights = [float(sum(weights[i] for i in g["tokens"])) or 1.0 for g in groups]
    total_units = sum(speech_weights) + sum(g["pause"] for g in groups[:-1])
    scale = (t_end - t_start) / max(1e-6, total_units)
    duration_est = [w * scale for w in speech_weights]
    # boundary g (1..G-1): (gap_start, gap_end) - both equal for unsnapped proportional points
    G = len(groups)
    boundaries: list[tuple[float, float]] = [(t_start, t_start)]
    cursor = t_start
    for gi in range(G):
        cursor += duration_est[gi]
        if gi < G - 1:
            cursor += groups[gi]["pause"] * scale
            boundaries.append((cursor, cursor))
    boundaries.append((t_end, t_end))

    # snap phrase boundaries to real silence gaps detected in the audio envelope
    gaps_sil: list[tuple[float, float]] = []
    for k in range(len(segments) - 1):
        gs, ge = segments[k][1], segments[k + 1][0]
        if ge - gs >= 0.06:
            gaps_sil.append((gs, ge))
    # order-preserving optimal assignment (DP) between phrase boundaries and detected pauses
    K = G - 1
    J = len(gaps_sil)
    if K > 0 and J > 0:
        def match_cost(k: int, j: int) -> float:
            gs, ge = gaps_sil[j]
            mid = 0.5 * (gs + ge)
            bk = 0.5 * (boundaries[k][0] + boundaries[k][1])
            expected = max(0.08, groups[k - 1]["pause"] * scale)
            return abs(bk - mid) + 0.7 * abs(expected - (ge - gs))

        INF = 1e9
        dp = [[INF] * (J + 1) for _ in range(K + 1)]
        choice = [[None] * (J + 1) for _ in range(K + 1)]
        dp[0][0] = 0.0
        for i in range(K + 1):
            for j in range(J + 1):
                cur = dp[i][j]
                if cur >= INF:
                    continue
                if i < K and cur + 0.95 < dp[i + 1][j]:      # boundary without matching pause
                    dp[i + 1][j] = cur + 0.95
                    choice[i + 1][j] = "skip_b"
                if j < J and cur + 0.35 < dp[i][j + 1]:      # pause without matching boundary
                    dp[i][j + 1] = cur + 0.35
                    choice[i][j + 1] = "skip_g"
                if i < K and j < J:
                    c = match_cost(i + 1, j)
                    if c <= 1.35 and cur + c < dp[i + 1][j + 1]:
                        dp[i + 1][j + 1] = cur + c
                        choice[i + 1][j + 1] = "match"
        i, j = K, J
        while i > 0 or j > 0:
            ch = choice[i][j]
            if ch == "match":
                k = i
                gs, ge = gaps_sil[j - 1]
                b_start = boundaries[k - 1][1]
                b_end = boundaries[k + 1][0]
                if gs >= b_start + 0.03 and ge <= b_end - 0.02:
                    boundaries[k] = (gs, ge)
                i -= 1
                j -= 1
            elif ch == "skip_b":
                i -= 1
            elif ch == "skip_g":
                j -= 1
            else:
                break

    words: list[dict] = []
    for gi, grp in enumerate(groups):
        seg_s = boundaries[gi][1]
        seg_e = boundaries[gi + 1][0]
        if seg_e <= seg_s + 0.02:
            seg_e = seg_s + 0.04
        idxs = grp["tokens"]
        gweights = [weights[i] for i in idxs]
        total_w = float(sum(gweights)) or 1.0
        span = seg_e - seg_s
        cursor = seg_s
        for j, (ti, wt) in enumerate(zip(idxs, gweights)):
            d = span * wt / total_w
            end = seg_e if j == len(idxs) - 1 else min(seg_e, cursor + d)
            words.append({"text": spoken_tokens[ti], "t": round(cursor, 4), "end": round(max(cursor + 0.03, end), 4)})
            cursor = end
    return words, duration, sr


class _LineWorker:
    """Persistent subprocess speaking JSON-lines over stdin/stdout (keeps voices/models warm for low latency)."""

    def __init__(self, name: str, cmd: list[str], log_name: str) -> None:
        self.name = name
        self.cmd = cmd
        self.log_path = config.LOG_DIR / log_name
        self.proc: asyncio.subprocess.Process | None = None
        self.lock = asyncio.Lock()
        self._id = 0

    async def _ensure(self) -> None:
        if self.proc is not None and self.proc.returncode is None:
            return
        log = open(self.log_path, "ab")
        self.proc = await asyncio.create_subprocess_exec(
            *self.cmd, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=log, cwd=str(config.ROOT),
        )

    def _kill(self) -> None:
        try:
            if self.proc is not None and self.proc.returncode is None:
                self.proc.kill()
        except Exception:
            pass
        self.proc = None

    async def request(self, payload: dict, timeout: float = 60.0) -> dict:
        async with self.lock:
            await self._ensure()
            assert self.proc is not None and self.proc.stdin is not None and self.proc.stdout is not None
            self._id += 1
            rid = self._id
            msg = dict(payload)
            msg["id"] = rid
            t0 = time.perf_counter()
            try:
                self.proc.stdin.write((json.dumps(msg, ensure_ascii=False) + "\n").encode("utf-8"))
                await self.proc.stdin.drain()
                # A cancelled request (barge-in) leaves its result in the pipe; skip stale lines by request id
                # instead of killing the worker so the voice model stays warm.
                while True:
                    remaining = max(0.05, timeout - (time.perf_counter() - t0))
                    raw = await asyncio.wait_for(self.proc.stdout.readline(), timeout=remaining)
                    if not raw:
                        self._kill()
                        raise RuntimeError(f"{self.name} worker crashed (see data/logs/{self.log_path.name})")
                    try:
                        resp = json.loads(raw.decode("utf-8", "ignore"))
                    except Exception as exc:
                        self._kill()
                        raise RuntimeError(f"{self.name} returned invalid JSON")
                    if resp.get("id") in (None, rid):
                        return resp
                    # stale response from a cancelled earlier request: ignore and keep reading
            except asyncio.CancelledError:
                raise
            except asyncio.TimeoutError:
                self._kill()
                raise RuntimeError(f"{self.name} timeout")

    async def request_stream(self, payload: dict, timeout: float = 180.0):
        """Yield JSON responses for one streaming request (id-matched), keeping the worker alive on cancel."""
        async with self.lock:
            await self._ensure()
            assert self.proc is not None and self.proc.stdin is not None and self.proc.stdout is not None
            self._id += 1
            rid = self._id
            msg = dict(payload)
            msg["id"] = rid
            t0 = time.perf_counter()
            try:
                self.proc.stdin.write((json.dumps(msg, ensure_ascii=False) + "\n").encode("utf-8"))
                await self.proc.stdin.drain()
                while True:
                    remaining = max(0.05, timeout - (time.perf_counter() - t0))
                    raw = await asyncio.wait_for(self.proc.stdout.readline(), timeout=remaining)
                    if not raw:
                        self._kill()
                        raise RuntimeError(f"{self.name} worker crashed (see data/logs/{self.log_path.name})")
                    try:
                        resp = json.loads(raw.decode("utf-8", "ignore"))
                    except Exception:
                        self._kill()
                        raise RuntimeError(f"{self.name} returned invalid JSON")
                    if resp.get("id") not in (None, rid):
                        continue  # stale output from a cancelled earlier request
                    if resp.get("error") or resp.get("ok") is False:
                        raise RuntimeError(f"{self.name} stream failed: {resp.get('error')}")
                    yield resp
                    if resp.get("done") or not resp.get("stream"):
                        return
            except asyncio.CancelledError:
                raise
            except asyncio.TimeoutError:
                self._kill()
                raise RuntimeError(f"{self.name} stream timeout")

    async def close(self) -> None:
        try:
            if self.proc is not None and self.proc.returncode is None:
                try:
                    self.proc.stdin.write(b'{"cmd":"quit"}\n')
                    await self.proc.stdin.drain()
                except Exception:
                    pass
                try:
                    await asyncio.wait_for(self.proc.wait(), timeout=2)
                except Exception:
                    self._kill()
        finally:
            self.proc = None


_workers: dict[str, _LineWorker] = {}


def _worker(name: str) -> _LineWorker:
    if name not in _workers:
        if name == "av":
            helper = _av_helper()
            if not helper:
                raise RuntimeError("AVSpeech helper not available on this platform")
            _workers[name] = _LineWorker("av", [helper, "serve"], "tts-av.log")
        elif name == "piper":
            _workers[name] = _LineWorker("piper", [sys.executable, "-u", str(config.ROOT / "app" / "workers" / "piper_worker.py")], "tts-piper.log")
        elif name == "qwen":
            py = _qwen_python()
            if not py:
                raise RuntimeError("Qwen3-TTS runtime not available")
            env_worker = [str(py), "-u", str(config.ROOT / "app" / "workers" / "qwen_tts_worker.py")]
            _workers[name] = _LineWorker("qwen", env_worker, "tts-qwen.log")
        else:
            raise KeyError(name)
    return _workers[name]


async def shutdown_tts() -> None:
    for w in list(_workers.values()):
        await w.close()
    _workers.clear()


async def warmup() -> None:
    """Start the neural voice worker early so the first reply has no model-load delay."""
    cfg = config.load_config()
    if not _qwen_enabled(cfg):
        # CPU/Piper installations: preload the active voice model (and the two fast German bases)
        # so the first spoken reply and the first avatar switch do not pay the ONNX model load.
        try:
            dsp = _voice_dsp(cfg)
            w = _worker("piper")
            models = []
            for name in (dsp.get("base"), "de_DE-thorsten-medium", "de_DE-karlsson-low"):
                base_dir = config.ASSETS_DIR / "voices" / "de"
                if name and (base_dir / f"{name}.onnx").exists():
                    pth = base_dir / f"{name}.onnx"
                    if pth not in models:
                        models.append(pth)
            for idx, model in enumerate(models):
                wav = config.TMP_DIR / f"piper_warm_{os.getpid()}_{idx}.wav"
                try:
                    resp = await w.request({"out": str(wav), "model": str(model), "text": "Hallo.", "length_scale": 1.0}, timeout=60)
                    if not resp.get("ok"):
                        log.warning("piper warmup failed (%s): %s", model.stem, resp.get("error"))
                    else:
                        log.info("piper tts warm (%s ms, %s)", resp.get("ms"), model.stem)
                finally:
                    wav.unlink(missing_ok=True)
        except Exception as exc:
            log.warning("piper warmup: %s", exc)
        return
    try:
        resp = await _worker("qwen").request({"cmd": "warmup", "model": QWEN_MODEL}, timeout=240)
        if not resp.get("ok"):
            log.warning("qwen warmup failed: %s", resp.get("error"))
        else:
            log.info("qwen tts warm (%s ms)", resp.get("load_ms") or resp.get("ms"))
    except Exception as exc:
        log.warning("qwen warmup: %s", exc)


def _words_from_markers(markers: list[dict], text_full: str, sr: float, fallback_text: str) -> list[dict]:
    words = []
    for m in markers or []:
        if m.get("type") == 1:
            loc, length = m.get("location", 0), m.get("length", 0)
            words.append({"text": text_full[loc:loc + length], "t": round(float(m.get("offset", 0)) / (4.0 * sr), 4)})
    words.sort(key=lambda w: w["t"])
    if not words:
        words = [{"text": fallback_text, "t": 0.0}]
    return words


async def _synthesize_av(text: str, wav: Path, voice: str, rate: float, pitch: float) -> dict:
    t0 = time.perf_counter()
    w = _worker("av")
    resp = await w.request({"out": str(wav), "voice": voice, "text": text, "rate": rate, "pitch": pitch}, timeout=45)
    if not resp.get("ok") or not wav.exists():
        raise RuntimeError(f"AVSpeech failed: {resp.get('error', 'unknown error')}")
    sr = int(resp.get("sampleRate") or TARGET_SR)
    frames = int(resp.get("samples") or 0)
    duration = frames / float(sr) if sr else 0.0
    words = _words_from_markers(resp.get("markers") or [], resp.get("text") or text, sr, text)
    return {"wav": wav, "words": words, "duration": duration, "sample_rate": sr, "ms": round((time.perf_counter() - t0) * 1000), "engine": "av"}


def _trim_edge_silence_wav(wav: Path, lead_ms: float = 20.0, tail_ms: float = 30.0, fade_ms: float = 5.0) -> None:
    """Remove Piper's edge silence so consecutive chunks do not contain repeated dead air.

    Piper's VITS WAVs typically start with 0.17-0.25 s and end with 0.08-0.18 s of silence. Concatenating
    separately synthesized chunks then inserted 0.25-0.4 s of dead air between every chunk (audible as
    stuttering/chopped speech even when the client scheduled the buffers gaplessly). Keep a tiny natural
    margin with short fades to avoid clicks; internal pauses and speech are untouched.
    """
    try:
        import numpy as np
        import soundfile as sf

        x, sr = sf.read(str(wav), dtype="float32", always_2d=True)
        if len(x) == 0:
            return
        # Piper WAVs are mono; if a stereo file ever arrives keep the first channel (never loudness-sum).
        mono = x[:, 0]
        peak = float(np.max(np.abs(mono))) if len(mono) else 0.0
        if peak <= 1e-4:
            return
        thr = max(0.0025, peak * 0.012)
        nz = np.where(np.abs(mono) > thr)[0]
        if len(nz) == 0:
            return
        lead = int(sr * lead_ms / 1000.0)
        tail = int(sr * tail_ms / 1000.0)
        start = max(0, int(nz[0]) - lead)
        end = min(len(mono), int(nz[-1]) + 1 + tail)
        if end - start < int(sr * 0.05):
            return
        seg = mono[start:end].copy()
        fade = min(int(sr * fade_ms / 1000.0), len(seg) // 4)
        if fade > 0:
            ramp = np.linspace(0.0, 1.0, fade, dtype=np.float32)
            seg[:fade] *= ramp
            seg[-fade:] *= ramp[::-1]
        if len(seg) > 0.9 * len(mono) and start == 0 and end == len(mono):
            return
        sf.write(str(wav), seg, sr, subtype="PCM_16")
    except Exception:
        # Never fail synthesis because of optional edge trimming.
        pass


def _piper_voice_tuning(model: Path) -> dict[str, float]:
    """Per-voice prosody defaults (length-independent): natural pauses, stable but lively delivery."""
    name = model.stem.lower()
    if "sharvard" in name:
        tune = {"noise_scale": 0.667, "noise_w_scale": 0.82, "sentence_silence": 0.05}
    elif "davefx" in name:
        tune = {"noise_scale": 0.667, "noise_w_scale": 0.82, "sentence_silence": 0.05}
    elif "karlsson" in name:
        tune = {"noise_scale": 0.70, "noise_w_scale": 0.88, "sentence_silence": 0.06}
    elif "thorsten" in name:
        # v83 benchmark: livelier prosody (0.75/0.95/0.18) lowered ASR word errors on
        # long German text from 0.118 to 0.029 while staying near-instant locally.
        tune = {"noise_scale": 0.75, "noise_w_scale": 0.95, "sentence_silence": 0.06}
    else:
        tune = {"noise_scale": 0.667, "noise_w_scale": 0.80, "sentence_silence": 0.12}
    for key, env in (("noise_scale", "VISIBLE_PIPER_NOISE_SCALE"), ("noise_w_scale", "VISIBLE_PIPER_NOISE_W"), ("sentence_silence", "VISIBLE_PIPER_SENTENCE_SILENCE")):
        raw = os.environ.get(env, "").strip()
        if raw:
            try:
                tune[key] = float(raw)
            except ValueError:
                pass
    return tune


def _pronunciation_for_tts(text: str, lang: str) -> str:
    """Small pronunciation lexicon so names/numbers are spoken naturally by Piper/espeak.
    Display text, captions and viseme timeline keep the original spelling."""
    out = str(text or "")
    if lang == "de":
        # German espeak tends to swallow the first vowel of "Mateo"; "Matteo" is clearer
        # without changing the name's sound (verified with local ASR on the real pipeline).
        out = re.sub(r"\bMateo\b", "Matteo", out)
    return out


def _compress_internal_silence_wav(wav: Path, max_gap_s: float = 0.38, target_gap_s: float = 0.27) -> None:
    """Shorten technically generated over-long pauses between sentences while keeping natural pauses.
    Piper's model emits long trailing silence per sentence; without this, concatenated sentences
    contain ~0.8-1.0 s pauses that listeners perceive as interrupted speech."""
    try:
        import numpy as np
        import soundfile as sf
        x, sr = sf.read(str(wav), dtype="float32", always_2d=True)
        mono = x[:, 0]
        if len(mono) < int(sr * 0.5):
            return
        hop = max(1, int(sr * 0.01))
        n = len(mono) // hop
        frames = mono[: n * hop].reshape(n, hop)
        rms = np.sqrt((frames * frames).mean(axis=1))
        peak = float(rms.max()) if len(rms) else 0.0
        if peak <= 1e-4:
            return
        active = rms >= max(0.004, peak * 0.06)
        act_idx = np.where(active)[0]
        if len(act_idx) < 2:
            return
        first, last = int(act_idx[0]), int(act_idx[-1])
        cuts = []  # (start_sample, end_sample)
        i = first
        min_run = int(0.12 / 0.01)
        while i <= last:
            if active[i]:
                i += 1
                continue
            j = i
            while j <= last and not active[j]:
                j += 1
            run = j - i
            if run >= min_run:
                dur = run * 0.01
                if dur > max_gap_s:
                    keep = int(round(target_gap_s / 0.01))
                    # keep a small lead/tail around the actual pause, cut the excess middle
                    cut_start = (i + max(1, keep // 3)) * hop
                    cut_end = (j - max(1, keep // 3)) * hop
                    if cut_end - cut_start > hop * 4:
                        cuts.append((cut_start, cut_end))
            i = j
        if not cuts:
            return
        out = []
        pos = 0
        for a, b in cuts:
            out.append(mono[pos:a]); pos = b
        out.append(mono[pos:])
        new_mono = np.concatenate(out) if out else mono
        sf.write(str(wav), new_mono, sr, subtype="PCM_16")
    except Exception:
        pass


async def _synthesize_piper(text: str, wav: Path, model: Path, length_scale: float, lang: str = "de") -> dict:
    t0 = time.perf_counter()
    w = _worker("piper")
    tune = _piper_voice_tuning(model)
    spoken_text = _pronunciation_for_tts(text, lang)
    resp = await w.request({"out": str(wav), "model": str(model), "text": spoken_text,
                            "length_scale": max(0.6, min(1.75, float(length_scale))),
                            "noise_scale": tune["noise_scale"], "noise_w_scale": tune["noise_w_scale"],
                            "sentence_silence": tune["sentence_silence"]}, timeout=90)
    if not resp.get("ok") or not wav.exists() or wav.stat().st_size < 1000:
        raise RuntimeError(f"Piper failed: {resp.get('error', 'unknown error')}")
    await asyncio.to_thread(_trim_edge_silence_wav, wav)
    await asyncio.to_thread(_compress_internal_silence_wav, wav)
    words, duration, sr = _estimate_words(wav, text, lang)
    return {"wav": wav, "words": words, "duration": duration, "sample_rate": sr, "ms": round((time.perf_counter() - t0) * 1000), "engine": "piper", "model": model.stem}


async def _synthesize_qwen(text: str, wav: Path, lang: str, speed: float = 1.0, timeout: float = 180.0) -> dict:
    t0 = time.perf_counter()
    ref_wav, ref_txt = _QWEN_VOICES[lang]
    ref_text = ref_txt.read_text(encoding="utf-8").strip()
    w = _worker("qwen")
    resp = await w.request({
        "cmd": "speak", "model": QWEN_MODEL, "out": str(wav), "text": text,
        "ref_audio": str(ref_wav), "ref_text": ref_text,
        "lang": "german" if lang == "de" else ("spanish" if lang == "es" else "auto"),
        "speed": max(0.86, min(1.12, float(speed))),
    }, timeout=timeout)
    if not resp.get("ok") or not wav.exists() or wav.stat().st_size < 1000:
        raise RuntimeError(f"Qwen3-TTS failed: {resp.get('error', 'unknown error')}")
    aligned = resp.get("words") or []
    est_words, duration, sr = _estimate_words(wav, text, lang)
    if duration <= 0.02:
        duration = float(resp.get("duration") or duration)
    if aligned:
        # Forced alignment (Qwen3-ForcedAligner) gives word-accurate timings for lip sync.
        words = []
        for w in aligned:
            try:
                t = float(w.get("t"))
            except (TypeError, ValueError):
                continue
            item = {"text": str(w.get("text") or "").strip(), "t": max(0.0, t), "lang": lang}
            try:
                item["end"] = max(t + 0.03, float(w.get("end")))
            except (TypeError, ValueError):
                item["end"] = None
            if item["text"]:
                words.append(item)
        words.sort(key=lambda w: w["t"])
        # sanity check: alignment must cover (nearly) all spoken words, otherwise use the robust estimate
        if not words or abs(len(words) - len(est_words)) > 1 or words[-1]["t"] > duration + 0.5:
            words = est_words
    else:
        words = est_words
    return {"wav": wav, "words": words, "duration": duration, "sample_rate": sr, "ms": round((time.perf_counter() - t0) * 1000), "align_ms": resp.get("align_ms"), "aligned": bool(aligned), "engine": "qwen3", "model": "Qwen3-TTS-1.7B-Base"}


# ---------------------------------------------------------------------------
# Streaming TTS (first phrase): true incremental Qwen3-TTS generation
# ---------------------------------------------------------------------------
def _stream_visemes(text: str, lang: str) -> list[tuple[str, float]]:
    out: list[tuple[str, float]] = []
    for word in (text or "").split():
        for v in word_to_visemes(word, lang):
            out.append((v, float(DURATION_MS.get(v, 70))))
    return out


def _slice_visemes(tokens: list[tuple[str, float]], start_w: float, end_w: float) -> list[tuple[str, float]]:
    """All weight-overlap slices of the viseme sequence between two cumulative weight positions."""
    out: list[tuple[str, float]] = []
    pos = 0.0
    for v, w in tokens:
        a, b = pos, pos + w
        pos = b
        lo = max(a, start_w)
        hi = min(b, end_w)
        if hi > lo + 0.5:
            out.append((v, hi - lo))
    return out


def _timeline_from_weights(items: list[tuple[str, float]], duration: float, sr: int, amp: list[float]) -> dict:
    duration = max(0.05, float(duration))
    total = sum(w for _, w in items) or 1.0
    segs: list[dict] = []
    t = 0.0
    for i, (v, w) in enumerate(items):
        t1 = duration if i == len(items) - 1 else min(duration, t + duration * (w / total))
        if t1 - t > 0.006:
            segs.append({"v": v, "t0": round(t, 3), "t1": round(t1, 3)})
        t = t1
    return {"version": 1, "duration": round(duration, 3), "sampleRate": int(sr), "fps": 50, "visemes": segs, "amp": amp, "lead_ms": 45, "streaming": True}


def _amp_from_pcm(mono, sr: int) -> list[float]:
    import numpy as np
    if len(mono) == 0:
        return []
    hop = max(1, int(sr * 0.01))
    n = len(mono) // hop
    if n <= 0:
        return []
    frames = np.asarray(mono[: n * hop], dtype=np.float32).reshape(n, hop)
    rms = np.sqrt((frames * frames).mean(axis=1))
    peak = float(rms.max()) or 1.0
    dur = len(mono) / float(sr)
    step = max(1, n // max(1, int(dur / 0.02)))
    amp: list[float] = []
    for i in range(0, n, step):
        chunk = rms[i : i + step]
        amp.append(round(min(1.0, float((float(chunk.mean())) / peak * 1.6)), 3))
    return amp


# ---------------------------------------------------------------------------
# Click protection (V5 audio fix)
# ---------------------------------------------------------------------------
_LIMIT_KNEE = 0.89


def _soft_limit(x):
    """Sample-wise static soft limiter: identity below the knee, smooth saturation above, never > 1.0.

    float32 -> PCM_16 via libsndfile WRAPS around on overflow (1.05 becomes about -0.95): a loud, broadband click.
    A static (gain-free) mapping keeps streamed parts consistent, because no gain step appears between parts.
    """
    import numpy as np
    x = np.asarray(x, dtype=np.float32)
    a = np.abs(x)
    if a.size == 0 or float(a.max()) <= _LIMIT_KNEE:
        return x
    over = a > _LIMIT_KNEE
    y = x.copy()
    room = 1.0 - _LIMIT_KNEE
    y[over] = np.sign(x[over]) * (_LIMIT_KNEE + room * np.tanh((a[over] - _LIMIT_KNEE) / room))
    return np.clip(y, -0.999, 0.999).astype(np.float32)


def _edge_fades(pcm, sr: int, head: bool, tail: bool, head_s: float = 0.003, tail_s: float = 0.008):
    """Raised-cosine fades only where the phrase REALLY starts/ends (not at internal cut points)."""
    import numpy as np
    data = np.array(pcm, dtype=np.float32, copy=True)
    n = len(data)
    if head:
        k = min(n // 3, int(sr * head_s))
        if k > 8:
            data[:k] *= (0.5 - 0.5 * np.cos(np.linspace(0.0, np.pi, k, dtype=np.float32)))
    if tail:
        k = min(n // 3, int(sr * tail_s))
        if k > 8:
            data[-k:] *= (0.5 + 0.5 * np.cos(np.linspace(0.0, np.pi, k, dtype=np.float32)))
    return data


def _finish_part_pcm(pcm, sr: int, first: bool, final: bool):
    """Final per-part processing: limiter + fades ONLY at phrase edges. Parts concatenate bit-continuously."""
    return _edge_fades(_soft_limit(pcm), sr, head=first, tail=final)


def _snap_cut(pcm, idx: int, sr: int, radius_s: float = 0.004) -> int:
    """Move a cut to the nearest zero crossing (else the smallest |sample|) within +-radius_s."""
    import numpy as np
    n = len(pcm)
    r = int(sr * radius_s)
    a = max(1, idx - r)
    b = min(n - 1, idx + r)
    if b <= a:
        return idx
    seg = np.asarray(pcm[a - 1: b + 1], dtype=np.float32)
    neg = np.signbit(seg)
    cross = np.nonzero(neg[1:] != neg[:-1])[0] + a
    if len(cross):
        return int(cross[np.argmin(np.abs(cross - idx))])
    return int(a + np.argmin(np.abs(seg[1:])))



def _find_quiet_cut(pcm, sr: int, min_s: float, max_s: float) -> int | None:
    """Pick a cut between min_s and max_s in a low-energy 10 ms frame (else None until max_s).

    The result is snapped to a zero crossing. If no quiet frame exists by max_s + 120 ms, the QUIETEST frame of
    the last 250 ms before max_s is used (never a blind mid-vowel cut at an arbitrary sample).
    """
    import numpy as np
    n = len(pcm)
    dur = n / float(sr)
    if dur < min_s:
        return None
    frame = int(sr * 0.01)
    m = n // frame
    if m < 2:
        return None
    rms = np.sqrt((np.asarray(pcm[: m * frame], dtype=np.float32).reshape(m, frame) ** 2).mean(axis=1))
    peak = float(rms.max()) or 1.0
    f_start = max(1, int(min_s / 0.01))
    f_end = min(m - 1, int(min(max_s, dur - 0.035) / 0.01))
    thresh = max(0.006, peak * 0.11)
    for f in range(f_end, f_start - 1, -1):
        if rms[f] <= thresh:
            return _snap_cut(pcm, f * frame, sr)
    if dur >= max_s + 0.12:
        lo = max(f_start, int((max_s - 0.25) / 0.01))
        hi = min(m - 1, max(lo, int(max_s / 0.01)))
        f = lo + int(np.argmin(rms[lo: hi + 1]))
        return _snap_cut(pcm, min(n - frame, f * frame), sr)
    return None


async def synthesize_streaming(
    text: str,
    out_wav: Path,
    emotion: str | None = None,
    min_first_s: float = 0.36,
    max_first_s: float = 0.85,
    min_next_s: float = 0.62,
    streaming_interval: float = 0.20,
    force_language: str | None = None,
):
    """Async generator yielding ready-to-play WAV parts of a single-language Qwen3 phrase.

    The Qwen worker is driven with stream=True; the first part is flushed at the first quiet gap after
    ~0.36 s, later parts follow at natural pauses, and the last part closes the phrase. Parts are cut at
    low-energy boundaries (no clicks) and carry a proportional viseme timeline so playback and lip sync
    start long before the full phrase has finished generating.
    """
    import numpy as np

    cfg = config.load_config()
    p = cfg["personality"]
    text = sanitize_for_speech(text)
    if not text:
        raise ValueError("empty text for streaming TTS")
    base_rate = float(p.get("rate", 0.5))
    base_pitch = float(p.get("voice_pitch_base", 1.0) or 1.0)
    accent = bool(cfg.get("spanish", {}).get("accent_spanish", True))
    emo = emotion or (cfg.get("emotions", {}) or {}).get("current", "calm")
    eff_rate, pitch = clamp_voice(emo, base_rate, accent, base_pitch=base_pitch)
    if force_language == "es":
        spans = [{"text": text, "lang": "es"}]
    else:
        spans = split_language_spans(text) or [{"text": text, "lang": "de"}]
    if len(spans) != 1:
        raise RuntimeError("streaming TTS supports single-language phrases only")
    stext = spans[0]["text"].strip()
    lang = spans[0]["lang"]
    if lang not in ("de", "es"):
        raise RuntimeError(f"unsupported streaming language {lang}")
    speed = max(0.90, min(1.18, 1.0 + (eff_rate - 0.48) * 1.2))
    ref_wav, ref_txt = _QWEN_VOICES[lang]
    ref_text = ref_txt.read_text(encoding="utf-8").strip()
    tokens = _stream_visemes(stext, lang)
    total_w = sum(w for _, w in tokens) or 1.0
    nominal_s = total_w / 1000.0
    # Empirical Qwen speaking pace incl. short pauses / leading+trailing padding (calibrated on DE/ES samples)
    import re as _re
    pauses_s = min(1.2, 0.14 * len(_re.findall(r"[.,;:!?…]", stext)))
    expected_total = max(0.80, (nominal_s * 1.10 + 0.20 + pauses_s) / max(0.86, speed))
    out_wav = Path(out_wav).resolve()
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    w = _worker("qwen")
    t0 = time.perf_counter()
    started = False
    cursor_w = 0.0
    part_idx = 0
    buf_parts: list = []
    buf_len = 0
    sr = 24000
    emitted_any = False

    def make_part(full, is_final: bool):
        import soundfile as sf
        import numpy as _np
        nonlocal part_idx, cursor_w
        dur = len(full) / float(sr)
        if not is_final:
            target = min(total_w * 0.86, cursor_w + total_w * (dur / expected_total))
        else:
            target = total_w
        if target <= cursor_w + 0.5 and not is_final:
            target = min(total_w * 0.9, cursor_w + 1.0)
        items = _slice_visemes(tokens, cursor_w, target) if (target < total_w or is_final) else []
        if is_final and not items:
            items = _slice_visemes(tokens, cursor_w, total_w)
        cursor_w = target
        part_wav = out_wav.with_name(f"{out_wav.stem}.p{part_idx}.wav")
        # Fades ONLY at the real phrase start (first part) and end (final part). Internal cut points stay untouched:
        # the former 4 ms fade-out + fade-in pair carved an amplitude notch into the continuous signal at every join.
        data = _finish_part_pcm(full, sr, first=(part_idx == 0), final=is_final)
        sf.write(str(part_wav), data, sr, subtype="PCM_16")
        amp = _amp_from_pcm(data, sr)
        tl = _timeline_from_weights(items, dur, sr, amp)
        part_idx += 1
        return {
            "wav": str(part_wav), "text": text, "lang": lang, "duration": round(dur, 3),
            "sampleRate": sr, "timeline": tl, "emotion": emo, "rate": eff_rate, "pitch": pitch,
            "engine": "qwen3", "model": "Qwen3-TTS-1.7B-Base-4bit", "final": is_final,
            "streaming": True, "tts_ms": None, "spans": [{"text": stext, "lang": lang, "engine": "qwen3", "model": "Qwen3-TTS-1.7B-Base-4bit", "ms": None}],
        }

    stream = w.request_stream({
        # Only the emitted part WAVs are used. Do not also build a complete duplicate WAV.
        "cmd": "stream", "model": QWEN_MODEL, "text": stext,
        "ref_audio": str(ref_wav), "ref_text": ref_text,
        "lang": "german" if lang == "de" else "spanish",
        "speed": max(0.86, min(1.12, float(speed))),
        "streaming_interval": streaming_interval,
    }, timeout=180.0)
    try:
        async for resp in stream:
            if not resp.get("stream"):
                continue
            raw = resp.get("audio_b64") or ""
            if not raw:
                continue
            sr = int(resp.get("sample_rate") or sr)
            a = np.frombuffer(base64.b64decode(raw), dtype=np.float32).copy()
            if len(a) == 0:
                continue
            buf_parts.append(a)
            buf_len += len(a)
            # emit any quiet-boundary part that is ready
            while buf_len / float(sr) >= (min_first_s if not emitted_any else min_next_s):
                full = np.concatenate(buf_parts)
                cut = _find_quiet_cut(full, sr, min_first_s if not emitted_any else min_next_s, max_first_s if not emitted_any else 1.4)
                if cut is None or cut >= len(full) - int(sr * 0.02):
                    break
                part_pcm = full[:cut]
                rest = full[cut:]
                buf_parts = [rest] if len(rest) else []
                buf_len = len(rest)
                part = make_part(part_pcm, False)
                if not emitted_any:
                    part["tts_ms"] = round((time.perf_counter() - t0) * 1000)
                    part["first_ms"] = part["tts_ms"]
                emitted_any = True
                yield part
                if buf_len == 0:
                    break
        # final remainder (always emitted with the final tail fade so no speech tail is lost)
        if buf_len > 0:
            full = np.concatenate(buf_parts)
            part = make_part(full, True)
            if not emitted_any:
                part["tts_ms"] = round((time.perf_counter() - t0) * 1000)
                part["first_ms"] = part["tts_ms"]
            part["ms"] = round((time.perf_counter() - t0) * 1000)
            yield part
            emitted_any = True
        if not emitted_any:
            raise RuntimeError("streaming TTS produced no audio")
    finally:
        try:
            await stream.aclose()
        except Exception:
            pass


def _concat_wavs(parts: list[dict], out_wav: Path, gap_s: float = 0.07) -> tuple[list[dict], float, int]:
    import numpy as np
    import soundfile as sf

    chunks = []
    offset = 0.0
    all_words: list[dict] = []
    for i, p in enumerate(parts):
        x, sr = sf.read(str(p["wav"]), dtype="float32", always_2d=True)
        mono = x[:, 0]
        if sr != TARGET_SR:
            n_out = int(round(len(mono) * TARGET_SR / float(sr)))
            if n_out > 0:
                mono = np.interp(np.linspace(0, len(mono) - 1, n_out), np.arange(len(mono)), mono).astype(np.float32)
        if i > 0:
            gap = np.zeros(int(TARGET_SR * gap_s), dtype=np.float32)
            chunks.append(gap)
            offset += len(gap) / float(TARGET_SR)
        chunks.append(mono)
        for w in p["words"]:
            marker = {**w, "t": round(offset + float(w["t"]), 4)}
            if "end" in w:
                marker["end"] = round(offset + float(w["end"]), 4)
            all_words.append(marker)
        offset += len(mono) / float(TARGET_SR)
    audio = np.concatenate(chunks) if chunks else np.zeros(1, dtype=np.float32)
    peak = float(np.abs(audio).max()) if len(audio) else 0.0
    if peak > 0.98:
        audio = audio * (0.97 / peak)
    sf.write(str(out_wav), _soft_limit(audio), TARGET_SR, subtype="PCM_16")
    return all_words, len(audio) / float(TARGET_SR), TARGET_SR


# ---------------------------------------------------------------------------
# Pre-synthesised wake greetings (instant first sound after the wake word)
# ---------------------------------------------------------------------------
_GREETING_CACHE: dict[str, dict] = {}


def _greeting_key(text: str, emotion: str | None) -> str:
    try:
        p = config.load_config().get("personality", {})
        voice_sig = f"{config.load_config().get('active_avatar')}|{p.get('voice_qwen')}|{p.get('voice')}|{p.get('rate')}|{p.get('voice_eq')}"
    except Exception:
        voice_sig = ""
    return f"{voice_sig}::{emotion or ''}::{sanitize_for_speech(text)}"


async def precompute_greeting(text: str, emotion: str = "playful", timeout: float = 90.0) -> bool:
    """Synthesize a wake greeting once and keep its WAV + timeline in memory for instant playback."""
    clean = sanitize_for_speech(text)
    if not clean:
        return False
    key = _greeting_key(clean, emotion)
    if key in _GREETING_CACHE:
        return True
    gdir = config.MEDIA_DIR / "greetings"
    gdir.mkdir(parents=True, exist_ok=True)
    import hashlib
    name = hashlib.sha1(key.encode("utf-8")).hexdigest()[:12]
    wav = gdir / f"greet_{name}.wav"
    try:
        syn = await asyncio.wait_for(synthesize(clean, wav, emotion=emotion), timeout=timeout)
    except Exception as exc:
        log.warning("greeting precompute failed (%s): %s", clean[:32], exc)
        return False
    syn = dict(syn)
    syn["wav"] = str(wav)
    _GREETING_CACHE[key] = syn
    return True


def cached_greeting(text: str, emotion: str | None = None) -> dict | None:
    clean = sanitize_for_speech(text)
    hit = _GREETING_CACHE.get(_greeting_key(clean, emotion))
    if hit and Path(hit.get("wav", "")).exists():
        return dict(hit)
    return None


async def precompute_wake_greetings() -> None:
    """Pre-synthesize short greetings and the greetings for the current time of day in the background."""
    try:
        from . import wake as _wake
        opts = _wake.greeting_options()
        hour = time.localtime().tm_hour
        short = opts[:4]
        if 5 <= hour < 11:
            bucket = opts[4:6]
        elif 11 <= hour < 17:
            bucket = opts[6:8]
        elif 17 <= hour < 22:
            bucket = opts[8:10]
        else:
            bucket = opts[10:12]
        for text, emo in short + bucket:
            await precompute_greeting(text, emo)
    except Exception as exc:
        log.warning("precompute_wake_greetings failed: %s", exc)



# ---------------------------------------------------------------------------
# Voice design + expressive speech (seven avatars, whisper, laugh, emphasis)
# ---------------------------------------------------------------------------
_STYLE_TOKEN_RE = re.compile(
    r"\[\[\s*(/?)\s*(laugh|lacht|lachen|whisper|flüstern|fluestern|emphasis|betont)\s*\]\]", re.I)

_VOICE_DSP = {
    "mateo": {"base": "de_DE-thorsten-medium", "pitch": 0.960, "eq": "equalizer=f=180:t=q:w=1:g=1.8,equalizer=f=3200:t=q:w=1:g=0.3"},
    "jannik": {"base": "de_DE-thorsten-medium", "pitch": 1.120, "eq": "equalizer=f=160:t=q:w=1:g=-1.0,equalizer=f=4200:t=q:w=1:g=0.8"},
    "jannik_schumann": {"base": "de_DE-thorsten-medium", "pitch": 1.120, "eq": "equalizer=f=160:t=q:w=1:g=-1.0,equalizer=f=4200:t=q:w=1:g=0.8"},
    "mark_phillips": {"base": "de_DE-karlsson-low", "pitch": 0.900, "eq": "equalizer=f=110:t=q:w=1:g=1.8,equalizer=f=2800:t=q:w=1:g=0.5"},
    "colten_derozen": {"base": "de_DE-thorsten-medium", "pitch": 1.170, "eq": "equalizer=f=220:t=q:w=1:g=-1.2,equalizer=f=3500:t=q:w=1:g=1.4"},
    "anton_drieger": {"base": "de_DE-karlsson-low", "pitch": 1.100, "eq": "equalizer=f=150:t=q:w=1:g=1.2,equalizer=f=3000:t=q:w=1:g=0.7"},
    "ian_francis": {"base": "de_DE-thorsten-medium", "pitch": 0.860, "eq": "equalizer=f=140:t=q:w=1:g=1.8,equalizer=f=2600:t=q:w=1:g=0.4,equalizer=f=4200:t=q:w=1:g=-1.5"},
    "johnny_schwarz": {"base": "de_DE-karlsson-low", "pitch": 1.190, "eq": "equalizer=f=200:t=q:w=1:g=-0.8,equalizer=f=3800:t=q:w=1:g=1.2"},
    "mateo_mateo": {"base": "de_DE-thorsten-medium", "pitch": 1.010, "eq": "equalizer=f=190:t=q:w=1:g=1.4,equalizer=f=3300:t=q:w=1:g=0.7"},
    "sun_jian_qi": {"base": "de_DE-thorsten-medium", "pitch": 0.980, "eq": "equalizer=f=170:t=q:w=1:g=0.8,equalizer=f=3600:t=q:w=1:g=0.7"},
    "lorenz_walter": {"base": "de_DE-karlsson-low", "pitch": 0.950, "eq": "equalizer=f=130:t=q:w=1:g=1.4,equalizer=f=3100:t=q:w=1:g=0.8"},
    "matthias_schweighoefer": {"base": "de_DE-thorsten-medium", "pitch": 1.040, "eq": "equalizer=f=200:t=q:w=1:g=0.8,equalizer=f=3600:t=q:w=1:g=0.6"},
}


def _active_avatar_key(cfg: dict | None = None, avatar: str | None = None) -> str:
    cfg = cfg or {}
    key = str(avatar or cfg.get("active_avatar") or "mateo").strip().lower()
    if key == "jannik":
        key = "jannik_schumann"
    return key if key in _VOICE_DSP else "mateo"


def _voice_dsp(cfg: dict | None = None, avatar: str | None = None) -> dict:
    return dict(_VOICE_DSP.get(_active_avatar_key(cfg, avatar), _VOICE_DSP["mateo"]))


def _parse_style_segments(raw: str) -> list[dict]:
    raw = str(raw or "")
    tokens = list(_STYLE_TOKEN_RE.finditer(raw))
    if not tokens:
        return [{"text": raw, "style": "normal"}]
    out: list[dict] = []
    stack: list[str] = []
    pos = 0

    def cur() -> str:
        return stack[-1] if stack else "normal"

    for m in tokens:
        if m.start() > pos:
            seg = raw[pos:m.start()].strip()
            if seg:
                out.append({"text": seg, "style": cur()})
        pos = m.end()
        closing = bool(m.group(1))
        kind = m.group(2).lower()
        if kind.startswith(("lach", "laugh")):
            if not closing:
                out.append({"text": "", "style": "laugh"})
        else:
            st = "whisper" if kind.startswith(("whisper", "flü", "flue", "flus")) else "emphasis"
            if closing:
                if st in stack:
                    while stack:
                        if stack.pop() == st:
                            break
            else:
                stack.append(st)
    if pos < len(raw):
        seg = raw[pos:].strip()
        if seg:
            out.append({"text": seg, "style": cur()})
    return out or [{"text": "", "style": "normal"}]


def _whisperize_pcm(mono, sr: int):
    """Convert voiced speech into a natural whisper: noise excitation shaped by the smoothed speech envelope."""
    import numpy as np

    mono = np.asarray(mono, dtype=np.float32).reshape(-1)
    n_fft, hop = 512, 128
    if len(mono) < n_fft:
        return mono
    window = np.hanning(n_fft).astype(np.float32)
    pad = np.pad(mono, (n_fft // 2, n_fft // 2))
    n_frames = 1 + (len(pad) - n_fft) // hop
    idx = np.arange(n_fft, dtype=np.int64)[None, :] + hop * np.arange(n_frames, dtype=np.int64)[:, None]
    frames = pad[idx] * window
    mag = np.abs(np.fft.rfft(frames, axis=1)).astype(np.float32)
    # smooth spectral envelope across frequency (vocal tract formants, no pitch harmonics)
    k = 9
    kernel = np.ones(k, dtype=np.float32) / k
    env = np.apply_along_axis(lambda row: np.convolve(row, kernel, mode="same"), 1, mag).astype(np.float32)
    if not np.any(env > 1e-6):
        return mono
    rng = np.random.default_rng(0x51A7 + len(mono))
    noise = rng.standard_normal(env.shape).astype(np.float32)
    nspec = noise * env
    hp = max(1, int(220 * sr / 48000.0))
    if hp < nspec.shape[1]:
        nspec[:, :hp] *= 0.28
    wframes = np.fft.irfft(nspec, n=n_fft, axis=1).astype(np.float32) * window
    out = np.zeros(len(pad), dtype=np.float32)
    norm = np.zeros(len(pad), dtype=np.float32)
    win2 = window * window
    for i in range(n_frames):
        s = i * hop
        out[s:s + n_fft] += wframes[i]
        norm[s:s + n_fft] += win2
    out = np.divide(out, np.maximum(norm, 1e-5))
    out = out[n_fft // 2:n_fft // 2 + len(mono)]
    rms_in = float(np.sqrt(np.mean(mono ** 2)) + 1e-9)
    rms_out = float(np.sqrt(np.mean(out ** 2)) + 1e-9)
    out = out * float(np.clip(rms_in / rms_out, 0.05, 20.0)) * 0.9
    return out.astype(np.float32)


def _whisperize_wav(path: Path) -> None:
    try:
        import soundfile as sf
        x, sr = sf.read(str(path), dtype="float32", always_2d=True)
        if len(x) == 0:
            return
        y = _whisperize_pcm(x[:, 0], int(sr))
        sf.write(str(path), y, int(sr), subtype="PCM_16")
    except Exception as exc:
        log.warning("whisper fx failed: %s", exc)


async def _apply_piper_fx(wav_path: Path, pitch_ratio: float, eq: str, style: str, emotion: str) -> None:
    """Tone/timbre + expressive emphasis for a synthesized Piper part; preserves duration for lip sync."""
    ff = _ffmpeg_bin()
    if not ff:
        return
    try:
        import soundfile as sf
        sr = int(sf.info(str(wav_path)).samplerate)
    except Exception:
        sr = TARGET_SR
    ratio = float(pitch_ratio or 1.0)
    chain = []
    if abs(ratio - 1.0) > 0.004:
        chain.append(f"asetrate={sr}*{ratio:.5f},aresample={sr},atempo={1.0 / ratio:.5f}")
    chain.append("highpass=f=65")
    if eq:
        chain.append(eq)
    if style == "laugh":
        chain.append("equalizer=f=2400:t=q:w=1:g=1.5,equalizer=f=180:t=q:w=1:g=-1.0")
    elif style == "emphasis":
        chain.append("equalizer=f=2600:t=q:w=0.9:g=2.6,equalizer=f=180:t=q:w=1:g=-0.8,volume=1.12")
    emo = str(emotion or "calm")
    if emo in ("excited", "playful", "sassy", "happy", "flirty"):
        chain.append("equalizer=f=3200:t=q:w=1:g=1.2,volume=1.04")
    elif emo in ("sweet", "concerned", "sleepy", "tired", "bored", "thoughtful", "shy", "clingy", "annoyed"):
        chain.append("equalizer=f=250:t=q:w=1:g=1.0,equalizer=f=4200:t=q:w=1:g=-1.2,volume=0.96")
    chain.append("alimiter=limit=0.95")
    filt = ",".join(chain)
    tmp = wav_path.with_name(wav_path.stem + ".fx.wav")
    cmd = [ff, "-y", "-hide_banner", "-loglevel", "error", "-i", str(wav_path), "-af", filt,
           "-ar", str(sr), "-ac", "1", "-c:a", "pcm_s16le", str(tmp)]
    proc = await asyncio.create_subprocess_exec(*cmd, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
    try:
        await asyncio.wait_for(proc.wait(), timeout=15)
    except asyncio.CancelledError:
        try:
            proc.kill()
        except ProcessLookupError:
            pass
        tmp.unlink(missing_ok=True)
        raise
    if proc.returncode == 0 and tmp.exists() and tmp.stat().st_size > 1000:
        tmp.replace(wav_path)
    else:
        tmp.unlink(missing_ok=True)


def _keep_exact_length(path: Path, before_frames: int, sr: int) -> None:
    """Keep the pre-FX sample count so word/viseme timestamps stay exact after ffmpeg pitch processing."""
    try:
        import numpy as np
        import soundfile as sf
        x, s = sf.read(str(path), dtype="float32", always_2d=True)
        mono = x[:, 0]
        if before_frames <= 0 or abs(len(mono) - before_frames) > max(int(sr * 0.08), int(before_frames * 0.03)):
            return
        if len(mono) < before_frames:
            mono = np.pad(mono, (0, before_frames - len(mono)))
        elif len(mono) > before_frames:
            mono = mono[:before_frames]
        sf.write(str(path), mono, int(sr), subtype="PCM_16")
    except Exception:
        pass


async def _postprocess_part(res: dict, dsp: dict, pitch: float, style: str, emotion: str) -> None:
    path = Path(res["wav"])
    before_frames = 0; before_sr = TARGET_SR; before_dur = float(res.get("duration") or 0.0)
    try:
        import soundfile as sf
        info = sf.info(str(path))
        before_frames = int(info.frames); before_sr = int(info.samplerate)
    except Exception:
        pass
    if res.get("engine") != "piper":
        if style == "whisper":
            await asyncio.to_thread(_whisperize_wav, path)
        return
    ratio = float(dsp.get("pitch", 1.0)) * float(pitch or 1.0)
    if style == "laugh":
        ratio *= 1.04
    await _apply_piper_fx(path, ratio, str(dsp.get("eq") or ""), style, emotion)
    if style == "whisper":
        await asyncio.to_thread(_whisperize_wav, path)
    if before_frames > 0:
        _keep_exact_length(path, before_frames, before_sr)
    try:
        import soundfile as sf
        info = sf.info(str(path))
        if info.frames > 0:
            res["duration"] = max(float(res.get("duration") or 0.0), info.frames / float(info.samplerate)) if not before_frames else info.frames / float(info.samplerate)
    except Exception:
        pass

_WARM_FILTER = (
    "highpass=f=65,"
    "equalizer=f=130:t=q:w=0.9:g=1.8,"
    "equalizer=f=300:t=q:w=1.0:g=-1.5,"
    "equalizer=f=3000:t=q:w=1.0:g=0.7,"
    "equalizer=f=7000:t=h:w=0.7:g=0.9,"
    "acompressor=threshold=-20dB:ratio=1.8:attack=15:release=140:makeup=1.6,"
    "alimiter=limit=0.95"
)


def _ffmpeg_bin() -> str | None:
    cands = [shutil.which("ffmpeg"), str(config.ROOT / "bin" / ("ffmpeg.exe" if os.name == "nt" else "ffmpeg")), "/opt/homebrew/bin/ffmpeg"]
    for c in cands:
        if c and Path(c).exists():
            return c
    return None


async def _apply_warm_master(wav_path: Path, sample_rate: int) -> None:
    """Gentle broadcast-style warmth/presence master: fuller chest tone, softer boxiness, a little air and loudness."""
    ff = _ffmpeg_bin()
    if not ff:
        return
    tmp = wav_path.with_name(wav_path.stem + ".master.wav")
    cmd = [ff, "-y", "-hide_banner", "-loglevel", "error", "-i", str(wav_path), "-af", _WARM_FILTER,
           "-ar", str(sample_rate), "-ac", "1", "-c:a", "pcm_s16le", str(tmp)]
    proc = await asyncio.create_subprocess_exec(*cmd, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
    try:
        await asyncio.wait_for(proc.wait(), timeout=20)
    except asyncio.CancelledError:
        try:
            proc.kill()
        except ProcessLookupError:
            pass
        tmp.unlink(missing_ok=True)
        raise
    if proc.returncode == 0 and tmp.exists() and tmp.stat().st_size > 2000:
        tmp.replace(wav_path)
    else:
        tmp.unlink(missing_ok=True)


async def synthesize(
    text: str,
    out_wav: Path,
    voice: str | None = None,
    rate: float | None = None,
    emotion: str | None = None,
    accent_spanish: bool | None = None,
    force_spanish: bool = False,
    engine: str | None = None,
    force_language: str | None = None,
    avatar: str | None = None,
    voice_es: str | None = None,
) -> dict:
    """Synthesize text (possibly mixed German/Spanish + [[laugh]]/[[whisper]]/[[emphasis]]) into WAV + timeline.

    ``avatar`` selects the persona's own voice/tempo/DSP (primary or companion) without changing the active avatar.
    """
    cfg = config.load_config()
    p = config.persona_for(cfg, avatar or str(cfg.get("active_avatar") or "mateo"))
    voice_key = avatar or str(cfg.get("active_avatar") or "mateo")
    raw_text = str(text or "")
    segments = _parse_style_segments(raw_text)
    parts_text = [seg["text"].strip() for seg in segments if seg.get("text", "").strip()]
    clean_text = sanitize_for_speech(" ".join(parts_text))
    has_laugh = any(seg.get("style") == "laugh" for seg in segments)
    if not clean_text and not has_laugh:
        raise ValueError("empty text for TTS")
    base_rate = float(p.get("rate", 0.5) if rate is None else rate)
    base_pitch = float(p.get("voice_pitch_base", 1.0) or 1.0)
    accent = bool(cfg.get("spanish", {}).get("accent_spanish", True) if accent_spanish is None else accent_spanish)
    emo = emotion or (cfg.get("emotions", {}) or {}).get("current", "calm")
    eff_rate, pitch = clamp_voice(emo, base_rate, accent, base_pitch=base_pitch)
    dsp = _voice_dsp(cfg, voice_key)
    out_wav = Path(out_wav).resolve()
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    de_voice = voice or p.get("voice") or "com.apple.voice.enhanced.de-DE.Yannick"
    av = _av_helper()
    # Avatar persona voices may be Piper specs ("piper:de_DE-..."); those must never be sent to AVSpeech.
    use_av_de = av is not None and not str(de_voice).lower().startswith("piper:")
    piper_de = _piper_model("de", prefer=dsp.get("base"), explicit_voice=voice or p.get("voice"))
    piper_es = _piper_model("es", explicit_voice=voice_es or p.get("voice_es"))
    qwen = _qwen_enabled(cfg, voice_key) and engine not in ("piper", "av")
    qwen_speed = 1.0
    if qwen:
        qwen_speed = max(0.90, min(1.18, 1.0 + (eff_rate - 0.48) * 1.2))
    piper_tempo = max(0.85, min(1.75, float(p.get("tts_tempo", 1.0) or 1.0)))
    try:
        from . import groq_cloud as _groq_mod
        _smart_tempo = _groq_mod.groq_cloud.tts_tempo_for_active(config.load_config())
        if _smart_tempo is not None:
            piper_tempo = max(0.85, min(1.75, float(_smart_tempo)))
    except Exception:
        pass

    forced_lang = None
    if engine == "es" or force_spanish or force_language == "es":
        forced_lang = "es"
    elif engine == "de" or force_language == "de":
        forced_lang = "de"

    tasks: list[dict] = []
    for seg in segments:
        if seg.get("style") == "laugh":
            tasks.append({"kind": "laugh", "style": "laugh", "text": "", "lang": forced_lang or ("es" if _is_spanish(clean_text) else "de")})
            continue
        stext = sanitize_for_speech(seg.get("text", ""))
        if not stext:
            continue
        style = seg.get("style", "normal")
        if forced_lang:
            tasks.append({"kind": "speech", "style": style, "text": stext, "lang": forced_lang})
        else:
            spans = split_language_spans(stext) or [{"text": stext, "lang": "de"}]
            for sp in spans:
                tasks.append({"kind": "speech", "style": style, "text": sp["text"].strip(), "lang": sp["lang"]})

    parts: list[dict] = []
    try:
        for idx, task in enumerate(tasks):
            wav_i = out_wav.with_name(out_wav.stem + f".part{idx}.wav")
            lang = task["lang"]
            style = task["style"]
            if task["kind"] == "laugh":
                model = piper_es if lang == "es" and piper_es is not None else piper_de
                if model is not None:
                    try:
                        res = await _synthesize_piper("Ha ha ha ha!", wav_i, model, piper_tempo * 0.92, lang=lang)
                    except Exception:
                        res = None
                else:
                    res = None
                if res is None:
                    continue
                await _postprocess_part(res, dsp, pitch, "laugh", emo)
                res["lang"] = lang
                res["text"] = ""
                res["words"] = []
                parts.append(res)
                continue
            stext = task["text"].strip()
            if not stext:
                continue
            use_piper_es = (lang == "es")
            res = None
            if qwen:
                try:
                    res = await _synthesize_qwen(stext, wav_i, lang, speed=qwen_speed)
                except asyncio.CancelledError:
                    raise
                except Exception as exc:
                    log.warning("qwen tts failed (%s), falling back to system/piper voice: %s", lang, exc)
                    res = None
            if res is not None:
                pass
            elif lang == "de" and engine != "piper" and use_av_de:
                try:
                    res = await _synthesize_av(stext, wav_i, de_voice, eff_rate, pitch)
                except Exception:
                    if piper_de is None:
                        raise
                    res = await _synthesize_piper(stext, wav_i, piper_de, (0.98 + (0.5 - eff_rate) * 0.8) * piper_tempo)
            elif lang == "de":
                if piper_de is None:
                    raise RuntimeError("Keine deutsche Stimme verfügbar (weder AVSpeech noch Piper-Modell).")
                res = await _synthesize_piper(stext, wav_i, piper_de, (0.98 + (0.5 - eff_rate) * 0.8) * piper_tempo)
            else:
                if use_piper_es and piper_es is not None:
                    res = await _synthesize_piper(stext, wav_i, piper_es, (0.90 + (0.5 - eff_rate) * 0.8) * piper_tempo, lang="es")
                elif av is not None and engine != "piper":
                    res = await _synthesize_av(stext, wav_i, "auto", eff_rate, pitch)
                else:
                    raise RuntimeError("Keine spanische Stimme verfügbar (Piper-Modell fehlt).")
            if style != "normal":
                await _postprocess_part(res, dsp, pitch, style, emo)
            elif res.get("engine") == "piper":
                await _postprocess_part(res, dsp, pitch, "normal", emo)
            res["lang"] = lang
            res["text"] = stext
            res["words"] = [{**w, "lang": lang} for w in res["words"]]
            parts.append(res)
        if not parts:
            raise RuntimeError("Keine synthetisierbaren Textabschnitte.")
        if len(parts) == 1:
            w0 = parts[0]["wav"]
            import soundfile as sf
            x, sr = sf.read(str(w0), dtype="float32", always_2d=True)
            mono = x[:, 0]
            if sr != TARGET_SR:
                import numpy as np
                n_out = int(round(len(mono) * TARGET_SR / float(sr)))
                mono = np.interp(np.linspace(0, len(mono) - 1, n_out), np.arange(len(mono)), mono).astype(np.float32)
            sf.write(str(out_wav), _soft_limit(mono), TARGET_SR, subtype="PCM_16")
            words, duration, final_sr = parts[0]["words"], len(mono) / float(TARGET_SR), TARGET_SR
            w0.unlink(missing_ok=True)
        else:
            lang_gap = 0.12 if len({p.get("lang") for p in parts}) > 1 else 0.07
            words, duration, final_sr = _concat_wavs(parts, out_wav, gap_s=lang_gap)
            for p_ in parts:
                Path(p_["wav"]).unlink(missing_ok=True)
    except BaseException:
        for p_ in parts:
            try:
                Path(p_["wav"]).unlink(missing_ok=True)
            except Exception:
                pass
        raise
    if duration <= 0.02:
        raise RuntimeError("TTS produced empty audio")
    if p.get("voice_eq", True) and not all(part.get("engine") == "qwen3" for part in parts):
        try:
            await _apply_warm_master(out_wav, final_sr)
        except Exception:
            pass
    timeline = build_timeline(str(out_wav), words, duration, final_sr)
    elapsed = time.perf_counter() - t0
    return {
        "text": clean_text or ("Haha!" if has_laugh else ""),
        "voice": de_voice,
        "rate": eff_rate,
        "pitch": pitch,
        "emotion": emo,
        "wav": str(out_wav),
        "sampleRate": final_sr,
        "duration": round(duration, 3),
        "words": words,
        "timeline": timeline,
        "spans": [{"text": p_["text"], "lang": p_["lang"], "engine": p_["engine"], "model": p_.get("model"), "ms": p_["ms"]} for p_ in parts],
        "tts_ms": round(elapsed * 1000),
    }

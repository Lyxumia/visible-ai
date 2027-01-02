"""Local wake-word detection: streaming VAD segments + Whisper verification, phonetic Mateo variants,
custom phrases and optional MFCC voice check.

Audio never leaves the user's own network: the PWA streams 16 kHz PCM over the encrypted WebSocket to this server,
where small Vosk models run entirely locally (no cloud, no paid service)."""
from __future__ import annotations

import json
import logging
import re
import threading
import time
from pathlib import Path

import numpy as np

from . import config

log = logging.getLogger("visible.wake")

DEFAULT_WORDS = ["Mateo", "Hey Mateo", "Hola Mateo"]
NAME_VARIANTS = {
    "mateo": ["mateo", "matteo", "mateyo", "matejo", "matheo", "mateho", "mateu"],
}
# Phonetic variants produced by Whisper for the name "Mateo" (German / Spanish / English pronunciation)
SPOKEN_NAME_VARIANTS = {
    "mateo", "matteo", "matheo", "mateyo", "matteyo", "matejo", "mateu", "matiu", "matio", "matyou",
    "mathew", "matthew", "matheus", "mateus", "mateusz", "mattio", "matej", "mateoo", "matteoo",
    "mattéo", "mátéo", "matéo", "mattio", "mateos", "mateo.", "heimatio", "heimatteo",
}
# Tokens that look similar but must NEVER trigger the wake word
SPOKEN_NAME_STOP = {"mathe", "mathetee", "meteo", "mette", "matt", "matte", "tee", "theo"}

WAKE_GRAMMARS = {
    "de": ["matteo", "hey matteo", "[unk]"],
    "es": ["mateo", "hola mateo", "hey mateo", "matteo", "[unk]"],
}


def _norm(s: str) -> str:
    s = (s or "").lower()
    repl = {"á": "a", "é": "e", "í": "i", "ó": "o", "ú": "u", "ü": "u", "ñ": "n", "ä": "a", "ö": "o", "ß": "ss"}
    for k, v in repl.items():
        s = s.replace(k, v)
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _lev(a: str, b: str) -> int:
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def _fuzzy_token(a: str, b: str) -> bool:
    if a == b:
        return True
    if len(b) <= 3:
        return False
    maxd = 1 if len(b) <= 6 else 2
    return _lev(a, b) <= maxd


def _variants_for_word(word: str) -> list[str]:
    toks = _norm(word).split()
    if not toks:
        return []
    if toks[-1] in NAME_VARIANTS:
        # Any recognised variant of the name activates, with or without a greeting prefix ("Hey", "Hola", …).
        return NAME_VARIANTS[toks[-1]]
    return [" ".join(toks)]


def match_wake(text: str, words: list[str]) -> str | None:
    """Return the configured wake word if the (partial) transcript contains it."""
    norm = _norm(text)
    if not norm:
        return None
    toks = norm.split()
    if not toks:
        return None
    # explicit phrases first (longest match wins)
    for w in sorted(words or [], key=lambda x: len(_norm(x)), reverse=True):
        wt = _norm(w)
        if not wt:
            continue
        w_toks = wt.split()
        if w_toks and w_toks[-1] in NAME_VARIANTS and len(w_toks) > 1:
            for i in range(0, max(0, len(toks) - len(w_toks) + 1)):
                if all(_fuzzy_token(toks[i + j], w_toks[j]) for j in range(len(w_toks))):
                    return w
        elif w_toks and w_toks[-1] not in NAME_VARIANTS:
            for i in range(0, max(0, len(toks) - len(w_toks) + 1)):
                if all(_fuzzy_token(toks[i + j], w_toks[j]) for j in range(len(w_toks))):
                    return w
    # name-only trigger, mapped to the best matching configured phrase (only near the start of the utterance)
    name_toks = _variants_for_word("Mateo")
    for t in toks[:4]:
        for v in name_toks:
            if _fuzzy_token(t, v):
                configured = [_norm(w) for w in (words or [])]
                if "hola" in toks and "hola mateo" in configured:
                    return next((w for w in words if _norm(w) == "hola mateo"), "Hola Mateo")
                if any(x in toks for x in ("hey", "hallo", "hei")) and "hey mateo" in configured:
                    return next((w for w in words if _norm(w) == "hey mateo"), "Hey Mateo")
                for w in words or []:
                    if _norm(w) == "mateo":
                        return w
                return (words or ["Mateo"])[0]
    return None


def _looks_like_mateo(token: str) -> bool:
    t = _norm(token)
    if not t or t in SPOKEN_NAME_STOP:
        return False
    if t in SPOKEN_NAME_VARIANTS:
        return True
    # tolerant phonetic match for common Whisper spellings (e.g. "matayo", "matteu", "matiú", "matheo")
    if len(t) >= 5 and t[0] == "m" and t[1] == "a" and t[2] in ("t", "d") and t[-1] in ("o", "u", "e", "a", "s", "w"):
        if _lev(t, "mateo") <= 1 or _lev(t, "matteo") <= 1:
            return True
        if t.startswith(("matthe", "matteo", "mattio", "mattéo", "mateyo", "mateo", "matayo", "mateu", "matiu", "matio", "matyou", "matei", "mateus")):
            return True
    return False


def _match_configured_phrase(text: str, words: list[str], max_start: int = 3) -> str | None:
    """Fuzzy token-sequence match of configured wake phrases near the utterance start.

    Unlike the broad ``match_wake`` name-only fallback this never maps an arbitrary
    configured word to a near-sounding "Mateo" token; it only compares against the
    actual configured phrase tokens.
    """
    toks = _norm(text).split()
    if not toks:
        return None
    greetings = {"hey", "hallo", "hola", "hei", "hay"}
    candidates = [w for w in (words or []) if _norm(w) and (
        _norm(w).split()[-1] not in NAME_VARIANTS or len(_norm(w).split()) > 1)]
    for w in sorted(candidates, key=lambda x: -len(_norm(x))):
        wt = _norm(w).split()
        if not wt:
            continue
        last_start = min(max_start, len(toks) - len(wt))
        for i in range(0, last_start + 1):
            ok = True
            for j, part in enumerate(wt):
                if j == 0 and part in greetings:
                    if toks[i] != part:
                        ok = False
                        break
                elif not _fuzzy_token(toks[i + j], part):
                    ok = False
                    break
            if ok:
                return w
    return None


def match_spoken_wake(text: str, words: list[str] | None = None) -> str | None:
    """Robust verification of a Whisper transcript for wake-word recognition (used after Vosk candidate trigger)."""
    norm = _norm(text)
    if not norm:
        return None
    toks = norm.split()
    configured_words = list(words or DEFAULT_WORDS)
    # Configured full phrases (including multi-word names such as "Mateo Mateo"
    # or "Sun Jian Qi") match fuzzily near the start, without the broad name-only fallback.
    matched = _match_configured_phrase(text, configured_words, max_start=3)
    if matched:
        return matched
    has_name_words = any(_norm(w) and _norm(w).split()[-1] in NAME_VARIANTS for w in configured_words)
    if not has_name_words:
        return None
    # name-based wake words
    lowers = [_norm(w) for w in configured_words]
    name_idx = None
    for i, t in enumerate(toks):
        if _looks_like_mateo(t):
            name_idx = i
            break
    if name_idx is None or name_idx > 3:
        return None
    prev = toks[name_idx - 1] if name_idx > 0 else ""
    if prev in ("hola", "ola") and "hola mateo" in lowers:
        return next(w for w in configured_words if _norm(w) == "hola mateo")
    if prev in ("hey", "hallo", "hei", "hay") and "hey mateo" in lowers:
        return next(w for w in configured_words if _norm(w) == "hey mateo")
    for w in configured_words:
        if _norm(w) == "mateo":
            return w
    return next((w for w in configured_words if _norm(w).split()[-1] in NAME_VARIANTS), configured_words[0])


def extract_command_after_wake(text: str, words: list[str] | None = None) -> str:
    """Return the spoken remainder after a wake phrase ("Mateo, wie geht es dir?" -> "wie geht es dir").

    Used so a question spoken in one breath with the wake word is not lost when wake verification triggers.
    """
    original = (text or "").strip()
    if not original:
        return ""
    import re as _re
    raw = _re.findall(r"[^\W_]+(?:['’\-][^\W_]+)?", original, _re.UNICODE)
    if not raw:
        return ""
    norm_tokens = [_norm(t) for t in raw]
    pairs = [(i, n) for i, n in enumerate(norm_tokens) if n]
    if not pairs:
        return ""
    toks = [n for _, n in pairs]
    configured = list(words or DEFAULT_WORDS)
    end_norm_idx = None
    # Full wake phrases and non-Mateo names first (longest match wins, including "Hey Mateo Mateo").
    custom = sorted([w for w in configured if _norm(w) and (
        len(_norm(w).split()) > 1 or _norm(w).split()[-1] not in NAME_VARIANTS)],
        key=lambda w: -len(_norm(w).split()))
    for w in custom:
        wt = _norm(w).split()
        if not wt:
            continue
        for i in range(0, max(0, len(toks) - len(wt) + 1)):
            if all(_fuzzy_token(toks[i + j], wt[j]) for j in range(len(wt))):
                end_norm_idx = i + len(wt) - 1
                break
        if end_norm_idx is not None:
            break
    if end_norm_idx is None:
        name_idx = None
        for i, t in enumerate(toks[:5]):
            if _looks_like_mateo(t):
                name_idx = i
                break
        if name_idx is not None:
            start = name_idx
            prev = toks[name_idx - 1] if name_idx > 0 else ""
            if prev in ("hola", "ola", "hey", "hallo", "hei", "hay"):
                start = name_idx - 1
            end_norm_idx = name_idx
        else:
            return ""
    end_raw_idx = pairs[end_norm_idx][0]
    rest = " ".join(raw[end_raw_idx + 1:]).strip(" ,.;:!?¡¿\t\n")
    low = _norm(rest)
    filler = {"", "bitte", "mal", "hi", "hey", "hallo", "huhu", "ok", "okay"}
    if low in filler:
        return ""
    return rest[:400]


# ---------------------------------------------------------------------------
# Voice fingerprint (optional, lightweight similarity check – not biometric security)
# ---------------------------------------------------------------------------
def _mel_filterbank(sr: int = 16000, n_fft: int = 512, n_mels: int = 24) -> np.ndarray:
    def hz2mel(f): return 2595.0 * np.log10(1.0 + f / 700.0)
    def mel2hz(m): return 700.0 * (10.0 ** (m / 2595.0) - 1.0)
    mels = np.linspace(hz2mel(80), hz2mel(sr / 2), n_mels + 2)
    hz = mel2hz(mels)
    bins = np.floor((n_fft + 1) * hz / sr).astype(int)
    fb = np.zeros((n_mels, n_fft // 2 + 1), dtype=np.float32)
    for m in range(1, n_mels + 1):
        l, c, r = bins[m - 1], bins[m], bins[m + 1]
        if c == l:
            c = l + 1
        if r <= c:
            r = c + 1
        for k in range(l, min(c, fb.shape[1])):
            fb[m - 1, k] = (k - l) / max(1, c - l)
        for k in range(c, min(r, fb.shape[1])):
            fb[m - 1, k] = (r - k) / max(1, r - c)
    return fb


def voice_embedding(samples: np.ndarray, sr: int = 16000) -> np.ndarray | None:
    """26-dimensional log-mel MFCC mean/std fingerprint."""
    x = np.asarray(samples, dtype=np.float32).reshape(-1)
    if len(x) < int(sr * 0.4):
        return None
    if sr != 16000:
        n = int(round(len(x) * 16000 / float(sr)))
        x = np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)
    x = x - x.mean()
    n_fft, hop = 512, 160
    if len(x) < n_fft:
        return None
    frames = []
    win = np.hanning(n_fft).astype(np.float32)
    for start in range(0, len(x) - n_fft + 1, hop):
        fr = x[start:start + n_fft] * win
        frames.append(fr)
    if len(frames) < 5:
        return None
    F = np.stack(frames)
    spec = np.abs(np.fft.rfft(F, axis=1)) ** 2
    fb = _mel_filterbank(16000, n_fft, 24)
    mel = np.log(np.maximum(spec @ fb.T, 1e-9))
    n_mels = mel.shape[1]
    k = np.arange(n_mels)[None, :]
    # DCT-II matrix for first 13 cepstral coefficients
    dct = np.cos(np.pi / n_mels * (np.arange(13)[:, None] + 0.0) * (np.arange(n_mels)[None, :] + 0.5))
    mfcc = mel @ dct.T
    # keep energy-gated frames (avoid silence dominating)
    energy = np.log(np.maximum((F ** 2).sum(axis=1), 1e-9))
    gate = energy > (energy.max() - 6.0)
    if gate.sum() >= 3:
        mfcc = mfcc[gate]
    feat = np.concatenate([mfcc.mean(axis=0), mfcc.std(axis=0)]).astype(np.float32)
    feat = feat - feat.mean()
    nrm = float(np.linalg.norm(feat))
    return feat / nrm if nrm > 1e-6 else None


def voice_similarity(a: np.ndarray, b: np.ndarray) -> float:
    if a is None or b is None:
        return 0.0
    return float(np.clip(np.dot(a, b), -1.0, 1.0))


PROFILE_IDS = ("marco", "niels")


def _profile_path() -> Path:
    return config.DATA_DIR / "wake_speaker.json"


def _profiles_path() -> Path:
    return config.DATA_DIR / "wake_speakers.json"


def _load_profile_map() -> dict[str, np.ndarray]:
    out: dict[str, np.ndarray] = {}
    p = _profiles_path()
    if p.exists():
        try:
            d = json.loads(p.read_text())
            for pid, item in (d or {}).items():
                if pid in PROFILE_IDS and isinstance(item, dict) and item.get("embedding"):
                    out[pid] = np.array(item["embedding"], dtype=np.float32)
        except Exception:
            out = {}
    legacy = _profile_path()
    if "marco" not in out and legacy.exists():
        try:
            d = json.loads(legacy.read_text())
            if d.get("embedding"):
                out["marco"] = np.array(d["embedding"], dtype=np.float32)
        except Exception:
            pass
    return out


def _save_profile_map(profiles: dict[str, np.ndarray]) -> None:
    payload = {pid: {"embedding": vec.tolist(), "created_at": time.time(), "kind": "mfcc_logmel_v1"}
               for pid, vec in profiles.items() if pid in PROFILE_IDS}
    _profiles_path().write_text(json.dumps(payload, ensure_ascii=False))


def load_speaker_profile(profile: str | None = None) -> np.ndarray | None:
    profiles = _load_profile_map()
    if profile is not None:
        return profiles.get(str(profile).lower())
    if "marco" in profiles:
        return profiles["marco"]
    return next(iter(profiles.values()), None)


def save_speaker_profile(samples: np.ndarray, sr: int = 16000, profile: str = "marco") -> dict:
    pid = str(profile or "marco").lower()
    if pid not in PROFILE_IDS:
        raise ValueError("Unbekanntes Stimmprofil (erlaubt: marco, niels).")
    emb = voice_embedding(samples, sr)
    if emb is None:
        raise ValueError("Audiosignal zu kurz oder zu leise für ein Stimmprofil.")
    profiles = _load_profile_map()
    profiles[pid] = emb
    _save_profile_map(profiles)
    return {"ok": True, "profile": pid, "dim": int(len(emb))}


def delete_speaker_profile(profile: str | None = None) -> None:
    if profile is None:
        for path in (_profiles_path(), _profile_path()):
            try:
                path.unlink()
            except OSError:
                pass
        return
    pid = str(profile).lower()
    profiles = _load_profile_map()
    if profiles.pop(pid, None) is not None:
        _save_profile_map(profiles)
    if pid == "marco":
        try:
            _profile_path().unlink()
        except OSError:
            pass

# ---------------------------------------------------------------------------
# VAD + Whisper wake detector (server-side, local)
# ---------------------------------------------------------------------------
class WakeModels:
    """Availability shim: wake recognition now uses the persistent local Whisper worker (VAD-segmented)."""

    def load(self) -> bool:
        return True

    def status(self) -> dict:
        try:
            model = config.load_config().get("asr_model") or "mlx-community/whisper-small-mlx"
        except Exception:
            model = "mlx-community/whisper-small-mlx"
        return {"ok": True, "engine": "VAD + Whisper-small (lokal)", "models": [model], "error": None}


wake_models = WakeModels()


class WakeStream:
    """Streaming VAD on 16 kHz mono PCM16 bytes; returns audio segments that should be verified by Whisper.

    The client streams microphone audio only while Mateo is idle & passive (never during TTS playback or turns),
    so speaker echo cannot self-activate.  A segment candidate is emitted during speech (every ~0.32 s once at
    least 0.45 s of speech was heard) and once at the end of an utterance (>= 300 ms silence).
    """

    SR = 16000
    FRAME = 320            # 20 ms
    PRE_ROLL = 4800        # 300 ms
    START_FRAMES = 2       # 40 ms above threshold starts speech
    SILENCE_END = 4800     # 300 ms below threshold ends utterance
    MIN_SPEECH = 16000     # 1.0 s before the first mid-speech check (short partials hallucinate in small Whisper)
    RECHECK = 8000         # 500 ms between mid-speech checks
    MAX_SPEECH = 16000 * 2 # stop further mid-speech checks after 2 s without a match

    def __init__(self, models: WakeModels | None = None) -> None:
        self.models = models or wake_models
        self.ring = np.zeros(self.SR * 8, dtype=np.float32)
        self._ring_pos = 0
        self._ring_filled = 0
        self._pre = np.zeros(0, dtype=np.float32)      # last samples for pre-roll
        self._pending = np.zeros(0, dtype=np.float32)  # sub-frame remainder
        self._seg: list[np.ndarray] = []
        self._in_speech = False
        self._active_run = 0
        self._speech_samples = 0
        self._silence_samples = 0
        self._next_check = self.MIN_SPEECH
        self._noise = 0.006
        self.partial = ""

    def reset_text(self) -> None:
        self._seg = []
        self._in_speech = False
        self._active_run = 0
        self._speech_samples = 0
        self._silence_samples = 0
        self._next_check = self.MIN_SPEECH
        self.partial = ""

    def recent_audio(self, seconds: float = 3.0) -> np.ndarray:
        n = min(self._ring_filled, int(self.SR * seconds))
        if n <= 0:
            return np.zeros(0, dtype=np.float32)
        start = (self._ring_pos - n) % len(self.ring)
        if start + n <= len(self.ring):
            return self.ring[start:start + n].copy()
        return np.concatenate([self.ring[start:], self.ring[: n - (len(self.ring) - start)]])

    def _append_ring(self, arr: np.ndarray) -> None:
        if len(arr) == 0:
            return
        pos = self._ring_pos
        end = pos + len(arr)
        if end <= len(self.ring):
            self.ring[pos:end] = arr
        else:
            k = len(self.ring) - pos
            self.ring[pos:] = arr[:k]
            self.ring[: len(arr) - k] = arr[k:]
        self._ring_pos = end % len(self.ring)
        self._ring_filled = min(len(self.ring), self._ring_filled + len(arr))

    def _segment_audio(self, max_seconds: float = 3.2) -> np.ndarray:
        audio = np.concatenate(self._seg) if self._seg else np.zeros(0, dtype=np.float32)
        n = int(self.SR * max_seconds)
        return audio[-n:] if len(audio) > n else audio

    def feed(self, pcm: bytes, cfg: dict | None = None) -> dict | None:
        """Feed PCM16 bytes. Returns {'audio': float32 ndarray, 'final': bool, 'duration': s} when Whisper should check."""
        if not pcm:
            return None
        n = len(pcm) // 2
        if n <= 0:
            return None
        arr = np.frombuffer(pcm[: n * 2], dtype=np.int16).astype(np.float32) / 32768.0
        self._append_ring(arr)
        buf = np.concatenate([self._pending, arr]) if len(self._pending) else arr
        frames = len(buf) // self.FRAME
        candidate = None
        for fi in range(frames):
            fr = buf[fi * self.FRAME:(fi + 1) * self.FRAME]
            rms = float(np.sqrt(np.mean(fr * fr)))
            th = max(0.012, self._noise * 2.8 + 0.003)
            active = rms > th
            if not self._in_speech:
                if active:
                    self._active_run += 1
                    if self._active_run >= self.START_FRAMES:
                        self._in_speech = True
                        self._seg = [self._pre.copy(), fr.copy()]
                        self._speech_samples = 2 * self.FRAME
                        self._silence_samples = 0
                        self._next_check = self.MIN_SPEECH
                    continue
                self._active_run = 0
                # slow noise floor adaptation while idle
                self._noise = min(0.045, max(0.003, 0.96 * self._noise + 0.04 * rms))
                self._pre = np.concatenate([self._pre, fr])[-self.PRE_ROLL:]
                continue
            # ---- inside speech
            self._seg.append(fr.copy())
            self._speech_samples += self.FRAME
            if active:
                self._silence_samples = 0
            else:
                self._silence_samples += self.FRAME
            if self._silence_samples >= self.SILENCE_END:
                audio = self._segment_audio()
                dur = len(audio) / float(self.SR)
                if dur >= 0.30:
                    candidate = {"audio": audio, "final": True, "duration": round(dur, 2)}
                # trailing pre-roll for the next utterance
                tail = self._segment_audio(0.35)
                self._pre = tail[-self.PRE_ROLL:].copy()
                self.reset_text()
                break
            if (self._speech_samples >= self._next_check and self._speech_samples <= self.MAX_SPEECH
                    and self._silence_samples < 1600):
                audio = self._segment_audio()
                if len(audio) >= int(self.SR * 0.45):
                    candidate = {"audio": audio, "final": False, "duration": round(len(audio) / float(self.SR), 2)}
                self._next_check = self._speech_samples + self.RECHECK
        self._pending = buf[frames * self.FRAME:].copy() if frames else buf
        return candidate


def wake_status() -> dict:
    st = wake_models.status()
    return st


def verify_speaker(stream: WakeStream, cfg: dict, audio: np.ndarray | None = None) -> dict:
    """Compare wake audio with enrolled Marco/Niels voiceprints and identify the speaker profile."""
    if not cfg.get("speaker_check"):
        return {"checked": False, "accepted": True, "score": None, "profile": None}
    profiles = _load_profile_map()
    if not profiles:
        return {"checked": False, "accepted": True, "score": None, "profile": None, "reason": "kein Profil hinterlegt"}
    samples = audio if (audio is not None and len(audio) > 1600) else stream.recent_audio(3.0)
    emb = voice_embedding(samples)
    if emb is None:
        return {"checked": True, "accepted": False, "score": 0.0, "profile": None,
                "threshold": float(cfg.get("speaker_threshold", 0.72))}
    scores = {pid: round(voice_similarity(emb, vec), 3) for pid, vec in profiles.items()}
    best_id = max(scores, key=lambda k: scores[k])
    best = scores[best_id]
    threshold = float(cfg.get("speaker_threshold", 0.72))
    accepted = best >= threshold
    return {"checked": True, "accepted": accepted, "score": best, "profile": best_id if accepted else None,
            "scores": scores, "threshold": threshold}


GREETING_OPTIONS = {
    "short": [
        "Hallo! Da bist du ja.",
        "Ja, ich bin hier. Was gibt's?",
        "Da bist du ja wieder.",
        "Ich bin ganz Ohr.",
    ],
    "morning": [
        "Guten Morgen! Schön, dass du da bist.",
        "Guten Morgen! Bereit für den Tag?",
    ],
    "day": [
        "Hallo! Da bist du ja. Was machen wir?",
        "Schön, dich zu hören. Wie läuft dein Tag?",
    ],
    "evening": [
        "Guten Abend! Schön, dass du da bist.",
        "Hallo! Der Abend gehört uns.",
    ],
    "night": [
        "Gute Nacht! Ich bin da – erzähl.",
        "Na, Nachteule? Ich höre dir zu.",
    ],
}
# Spanish wake greetings are used only when the user wakes with "Hola Mateo" or the conversation is already
# Spanish; they are synthesized lazily on first use and contain no German words.
GREETING_OPTIONS_ES = {
    "short": [
        "¡Hola! Aquí estoy, dime.",
        "¡Hola! ¿Qué tal? Cuéntame.",
        "Aquí estoy. ¿En qué piensas?",
        "¡Hola! Te escucho.",
    ],
    "morning": [
        "¡Buenos días! ¿Cómo estás hoy?",
        "¡Buenos días! Cuéntame, ¿qué tal?",
    ],
    "day": [
        "¡Hola! ¿Qué hacemos?",
        "¡Buenas! Me alegro de oírte. ¿Qué tal tu día?",
    ],
    "evening": [
        "¡Buenas tardes! ¿Cómo va la tarde?",
        "¡Hola! La noche es nuestra. Cuéntame.",
    ],
    "night": [
        "¡Buenas noches! Aquí estoy, cuéntame.",
        "¿Trasnochando? Te escucho.",
    ],
}


def greeting_options(cfg: dict | None = None, language: str = "de") -> list[tuple[str, str]]:
    """All pre-synthesisable wake greetings as (text, emotion) pairs."""
    options = GREETING_OPTIONS_ES if str(language or "de").lower().startswith("es") else GREETING_OPTIONS
    out: list[tuple[str, str]] = []
    for t in options["short"]:
        out.append((t, "playful"))
    for t in options["morning"]:
        out.append((t, "sweet"))
    for t in options["day"]:
        out.append((t, "playful"))
    for t in options["evening"]:
        out.append((t, "sweet"))
    for t in options["night"]:
        out.append((t, "calm"))
    return out


def choose_greeting(name: str = "Mateo", last_interaction: float | None = None, cfg: dict | None = None,
                    language: str = "de") -> tuple[str, str]:
    """Situation-dependent short spoken greeting for a wake event. Returns (text, emotion)."""
    import random

    options = GREETING_OPTIONS_ES if str(language or "de").lower().startswith("es") else GREETING_OPTIONS
    custom = str((cfg or {}).get("personality", {}).get("greeting") or "").strip()
    if custom and not str(language or "de").lower().startswith("es") and not last_interaction:
        return custom, "sweet"
    if last_interaction and time.time() - last_interaction < 600:
        return random.choice(options["short"]), "playful"
    hour = time.localtime().tm_hour
    if 5 <= hour < 11:
        return random.choice(options["morning"]), "sweet"
    if 11 <= hour < 17:
        return random.choice(options["day"]), "playful"
    if 17 <= hour < 22:
        return random.choice(options["evening"]), "sweet"
    return random.choice(options["night"]), "calm"

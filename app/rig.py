"""German and Spanish grapheme-to-viseme mapping for the avatar rig."""
from __future__ import annotations

import math
import re
import unicodedata
from typing import Iterable

VISEMES = ["A", "E", "I", "O", "U", "M", "F", "L", "S", "SCH", "W", "K", "N", "D"]
DURATION_MS = {
    "A": 120, "E": 105, "I": 95, "O": 120, "U": 115, "M": 70, "F": 85, "L": 65,
    "S": 95, "SCH": 95, "W": 70, "K": 65, "N": 60, "D": 55,
}
VOWELS = {"A", "E", "I", "O", "U"}

_ONES = ["null", "eins", "zwei", "drei", "vier", "fünf", "sechs", "sieben", "acht", "neun", "zehn",
         "elf", "zwölf", "dreizehn", "vierzehn", "fünfzehn", "sechzehn", "siebzehn", "achtzehn", "neunzehn"]
_TENS = ["", "", "zwanzig", "dreißig", "vierzig", "fünfzig", "sechzig", "siebzig", "achtzig", "neunzig"]
_DIGIT_WORDS = ["null", "eins", "zwei", "drei", "vier", "fünf", "sechs", "sieben", "acht", "neun"]


def _below_100(n: int) -> str:
    if n < 20:
        return _ONES[n]
    t, o = divmod(n, 10)
    if o == 0:
        return _TENS[t]
    prefix = "ein" if o == 1 else _ONES[o]
    return prefix + "und" + _TENS[t]


def _below_1000(n: int) -> str:
    h, r = divmod(n, 100)
    if h == 0:
        return _below_100(r)
    head = ("ein" if h == 1 else _ONES[h]) + "hundert"
    return head + (_below_100(r) if r else "")


def number_to_german(n: int) -> str:
    """Small German number speller (0 … 999,999) for lip-sync timing of spoken digits."""
    try:
        n = int(n)
    except Exception:
        return ""
    if n < 0:
        return "minus " + number_to_german(-n)
    if n < 1000:
        return _below_1000(n)
    if n < 1_000_000:
        th, r = divmod(n, 1000)
        head = ("ein" if th == 1 else _below_1000(th)) + "tausend"
        return head + (_below_1000(r) if r else "")
    if n < 1_000_000_000:
        # years / large numbers are read digit by digit in many contexts; keep it compact
        mi, r = divmod(n, 1_000_000)
        head = ("eine" if mi == 1 else _below_1000(mi)) + " Million" + ("" if mi == 1 else "en")
        return head + ((" " + number_to_german(r)) if r else "")
    return " ".join(_DIGIT_WORDS[int(d)] for d in str(n))


_ES_SMALL = ("cero uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece "
             "catorce quince dieciséis diecisiete dieciocho diecinueve veinte veintiuno veintidós "
             "veintitrés veinticuatro veinticinco veintiséis veintisiete veintiocho veintinueve").split()
_ES_TENS = "cero diez veinte treinta cuarenta cincuenta sesenta setenta ochenta noventa".split()
_ES_HUNDREDS = "cero ciento doscientos trescientos cuatrocientos quinientos seiscientos setecientos ochocientos novecientos".split()


def _number_to_spanish(n: int) -> str:
    if n < 30:
        return _ES_SMALL[n]
    if n < 100:
        tens, ones = divmod(n, 10)
        return _ES_TENS[tens] + (" y " + _ES_SMALL[ones] if ones else "")
    if n == 100:
        return "cien"
    if n < 1000:
        hundreds, rest = divmod(n, 100)
        return _ES_HUNDREDS[hundreds] + (" " + _number_to_spanish(rest) if rest else "")
    if n < 1_000_000:
        thousands, rest = divmod(n, 1000)
        prefix = "" if thousands == 1 else re.sub(r"uno$", "un", _number_to_spanish(thousands)) + " "
        return prefix + "mil" + (" " + _number_to_spanish(rest) if rest else "")
    return " ".join(_ES_SMALL[int(digit)] for digit in str(n))


def expand_spoken_numbers(text: str, lang: str = "de") -> str:
    def replace(match: re.Match) -> str:
        s = match.group()
        if len(s) > 9 or (len(s) > 1 and s[0] == "0"):
            digits = _ES_SMALL if lang == "es" else _DIGIT_WORDS
            return " " + " ".join(digits[int(d)] for d in s) + " "
        n = int(s)
        if lang == "es":
            spoken = _number_to_spanish(n)
        elif len(s) == 4 and 1100 <= n < 2000:
            hi, lo = divmod(n, 100)
            spoken = number_to_german(hi) + "hundert" + (number_to_german(lo) if lo else "")
        else:
            spoken = number_to_german(n)
        return " " + spoken + " "

    return re.sub(r"[0-9]+", replace, text)


def expand_spoken_tokens(text: str, lang: str = "de") -> str:
    labels = ("por ciento", "euro", "y", "más") if lang == "es" else ("prozent", "euro", "und", "plus")
    for symbol, label in zip("%€&+", labels):
        text = text.replace(symbol, " " + label + " ")
    return expand_spoken_numbers(text, lang)


def word_to_visemes(word: str, lang: str = "de") -> list[str]:
    """Approximate the visible mouth shapes of the spoken word."""
    if lang == "es":
        return _spanish_visemes(word)
    w = expand_spoken_tokens(word or "").lower()
    w = w.replace("ß", "ss")
    tokens = re.findall(r"[a-zäöü]+", w)
    result: list[str] = []
    for tok in tokens:
        result.extend(_token_to_visemes(tok))
    return result


_SPANISH_SHAPES = {
    **{v.lower(): v for v in VOWELS},
    "b": "M", "v": "M", "p": "M", "m": "M", "f": "F",
    "l": "L", "r": "L", "n": "N", "ñ": "N", "d": "D", "t": "D",
    "s": "S", "z": "S", "j": "S", "k": "K", "q": "K", "w": "W",
}


def _spanish_visemes(word: str) -> list[str]:
    word = expand_spoken_tokens(word or "", "es")
    word = unicodedata.normalize("NFC", word.casefold()).translate(str.maketrans("áéíóú", "aeiou"))
    result: list[str] = []
    for token in re.findall(r"[a-zñü]+", word):
        i = 0
        while i < len(token):
            ch = token[i]
            following = token[i + 1:i + 2]
            if token.startswith("ch", i):
                shapes, width = ("SCH",), 2
            elif token.startswith("ll", i):
                shapes, width = ("I",), 2
            elif token[i:i + 3] in ("que", "qui", "gue", "gui"):
                shapes, width = ("K",), 2  # silent U; vowel processed next
            elif ch == "x":
                shapes, width = ("K", "S"), 1
            else:
                shape = {"c": "S" if following in ("e", "i") else "K",
                         "g": "S" if following in ("e", "i") else "K",
                         "y": "I", "ü": "U"}.get(ch, _SPANISH_SHAPES.get(ch))
                shapes, width = ((shape,) if shape else ()), 1
            for shape in shapes:
                if not result or result[-1] != shape:
                    result.append(shape)
            i += width
    return result


def _token_to_visemes(w: str) -> list[str]:
    out: list[str] = []
    i, n = 0, len(w)
    while i < n:
        if w.startswith("tsch", i):
            out.append("SCH"); i += 4; continue
        if w.startswith("sch", i):
            out.append("SCH"); i += 3; continue
        if w.startswith("ch", i):
            out.append("S"); i += 2; continue
        if w.startswith("ck", i):
            out.append("K"); i += 2; continue
        if w.startswith("ph", i):
            out.append("F"); i += 2; continue
        if w.startswith(("ei", "ai", "ey", "ay"), i):
            out.extend(["A", "I"]); i += 2; continue
        if w.startswith(("eu", "äu"), i):
            out.extend(["O", "I"]); i += 2; continue
        if w.startswith("au", i):
            out.extend(["A", "U"]); i += 2; continue
        if w.startswith("ie", i):
            out.append("I"); i += 2; continue
        if w.startswith("qu", i):
            out.extend(["K", "F"]); i += 2; continue
        if w.startswith("pf", i):
            out.extend(["M", "F"]); i += 2; continue
        if w.startswith("tz", i):
            out.append("S"); i += 2; continue
        if w.startswith("ng", i):
            out.append("N"); i += 2; continue
        if i == 0 and w.startswith("sp", i):
            out.extend(["SCH", "M"]); i += 2; continue
        if i == 0 and w.startswith("st", i):
            out.extend(["SCH", "D"]); i += 2; continue
        if w.startswith(("ss", "zz"), i):
            out.append("S"); i += 2; continue
        if w.startswith(("tt", "dd"), i):
            out.append("D"); i += 2; continue
        if w.startswith("ll", i):
            out.append("L"); i += 2; continue
        if w.startswith("nn", i):
            out.append("N"); i += 2; continue
        if w.startswith("mm", i):
            out.append("M"); i += 2; continue
        if w.startswith(("bb", "pp"), i):
            out.append("M"); i += 2; continue
        if w.startswith(("ff", "vv"), i):
            out.append("F"); i += 2; continue
        if w.startswith(("rr", "rh"), i):
            out.append("L"); i += 2; continue
        ch = w[i]
        mapping = {
            "a": "A", "e": "E", "i": "I", "o": "O", "u": "U", "ä": "E", "ö": "O", "ü": "U", "y": "I",
            "b": "M", "p": "M", "m": "M", "f": "F", "v": "F", "w": "W", "l": "L", "n": "N",
            "d": "D", "t": "D", "s": "S", "z": "S", "k": "K", "g": "K", "c": "K", "q": "K", "x": "S",
            "r": "L", "j": "I", "h": None,
        }
        v = mapping.get(ch, None)
        if v:
            if ch == "x":
                out.extend(["K", "S"])
            else:
                out.append(v)
        i += 1
    # collapse immediate duplicates (e.g. "aa", "mm")
    merged: list[str] = []
    for v in out:
        if not merged or merged[-1] != v:
            merged.append(v)
    return merged


def _rms_envelope(wav_path: str, hop_s: float = 0.01) -> tuple[list[float], float]:
    try:
        import numpy as np
        import soundfile as sf

        x, sr = sf.read(wav_path, dtype="float32", always_2d=True)
        mono = x[:, 0]
        hop = max(1, int(sr * hop_s))
        n = len(mono) // hop
        if n <= 0:
            return [], 1.0
        frames = mono[: n * hop].reshape(n, hop)
        rms = np.sqrt((frames * frames).mean(axis=1))
        peak = float(rms.max()) or 1.0
        return [float(v) for v in rms], peak
    except Exception:
        return [], 1.0


def _acoustic_word_end(rms: list[float], peak: float, start: float, limit: float, hop_s: float = 0.01) -> float:
    """Trim trailing silence of a TTS word between start and the next word."""
    if not rms:
        return limit
    i0 = max(0, int(start / hop_s))
    i1 = min(len(rms), max(i0 + 1, int(limit / hop_s)))
    thresh = max(0.008, peak * 0.10)
    last = None
    for i in range(i0, i1):
        if rms[i] >= thresh:
            last = i
    if last is None:
        return max(start + 0.08, min(limit, start + 0.25))
    end = (last + 1) * hop_s + 0.025
    return max(start + 0.07, min(limit, end))


def build_timeline(wav_path: str, words: list[dict], duration: float, sample_rate: int, lead_ms: float | None = None) -> dict:
    """Create a viseme timeline from TTS word timings and the actual audio envelope.

    words: [{"text": "Hallo", "t": 0.12}, ...] sorted by start time.
    lead_ms: optional mouth lead (ms). Piper word timings are accurate enough for a short
    ~18 ms lead; the former 45 ms was tuned for lagging AVSpeech markers.
    """
    rms, peak = _rms_envelope(wav_path)
    clean_words = []
    for w in words:
        if w.get("t") is None:
            continue
        txt = (w.get("text") or "").strip()
        if not txt:
            continue
        start = float(w["t"])
        if math.isfinite(start) and start < duration:
            clean_words.append({**w, "text": txt, "t": max(0.0, start)})
    clean_words.sort(key=lambda w: w["t"])
    # Natural co-articulation: the mouth starts forming a word slightly before its acoustic onset.
    # Piper word timings are far more accurate than AVSpeech markers, so a short lead suffices.
    lead_s = (lead_ms if lead_ms is not None else 18.0) / 1000.0
    starts = [max(0.0, w["t"] - lead_s) for w in clean_words]
    segs: list[dict] = []
    for idx, w in enumerate(clean_words):
        start = starts[idx]
        limit = starts[idx + 1] if idx + 1 < len(clean_words) else duration
        if w.get("end") is not None:
            limit = min(limit, float(w["end"]))
        if limit <= start + 0.01:
            continue
        end = min(limit, max(start + 0.045, _acoustic_word_end(rms, peak, start, limit)))
        vis = word_to_visemes(w["text"], w.get("lang", "de"))
        if not vis:
            continue
        weights = [DURATION_MS.get(v, 70) for v in vis]
        total = float(sum(weights)) or 1.0
        t = start
        span = end - start
        for j, (v, wt) in enumerate(zip(vis, weights)):
            d = span * wt / total
            t1 = end if j == len(vis) - 1 else min(end, t + d)
            if t1 - t > 0.005:
                segs.append({"v": v, "t0": round(t, 3), "t1": round(t1, 3)})
            t = t1
    # normalize & merge adjacent segments of the same viseme (only if truly contiguous)
    merged: list[dict] = []
    for s in segs:
        if merged and merged[-1]["v"] == s["v"] and abs(merged[-1]["t1"] - s["t0"]) < 0.012:
            merged[-1]["t1"] = s["t1"]
        else:
            merged.append(dict(s))
    # amplitude envelope at 50 Hz, normalised
    amp = []
    if rms and peak > 0:
        step = max(1, len(rms) // max(1, int(duration / 0.02)))
        for i in range(0, len(rms), step):
            chunk = rms[i : i + step]
            amp.append(round(min(1.0, (sum(chunk) / len(chunk)) / peak * 1.6), 3))
    return {
        "version": 1,
        "duration": round(float(duration), 3),
        "sampleRate": int(sample_rate),
        "fps": 50,
        "visemes": merged,
        "amp": amp,
        "lead_ms": int(round(lead_s * 1000)),
    }


def _target_viseme_at(timeline: dict, t: float) -> str | None:
    for seg in timeline.get("visemes", []):
        if seg["t0"] <= t < seg["t1"]:
            return seg["v"]
    return None


def weights_track(timeline: dict, fps: int = 25, tau_ms: float = 34.0) -> list[dict[str, float]]:
    """Smoothed viseme weights sampled at video frame times (mirrors web/rig.js articulation).

    Weights stay strong (dominant viseme ~0.9, normalized sum <= 1) so the neural mouth sprites visibly open;
    transitions use a short cosine co-articulation crossfade with asymmetric exponential attack/release.
    """
    dur = float(timeline.get("duration", 0.0))
    n_frames = max(1, int(math.ceil(dur * fps)))
    step = 0.004
    n_steps = max(1, int(math.ceil(dur / step)) + 3)
    attack = 0.028 * 1000.0
    release = 0.042 * 1000.0
    cross = 0.034
    vis = timeline.get("visemes") or []

    def targets_at(t: float) -> dict[str, float]:
        out: dict[str, float] = {}
        cur = prev = None
        for seg in vis:
            if seg["t0"] <= t < seg["t1"]:
                cur = seg
            elif seg["t1"] <= t and (prev is None or seg["t1"] > prev["t1"]):
                prev = seg
        if cur is None or cur["v"] not in VISEMES:
            return out
        closed = cur["v"] in ("M", "F", "W")
        shape = 0.96 if closed else 0.90
        dt_c = t - cur["t0"]
        if prev is not None and prev["v"] != cur["v"] and prev["v"] in VISEMES and dt_c < cross:
            p = max(0.0, min(1.0, dt_c / cross))
            psm = 0.5 - 0.5 * math.cos(math.pi * p)
            prev_shape = 0.96 if prev["v"] in ("M", "F", "W") else 0.90
            out[cur["v"]] = max(out.get(cur["v"], 0.0), shape * psm)
            out[prev["v"]] = max(out.get(prev["v"], 0.0), prev_shape * (1 - psm))
        else:
            out[cur["v"]] = max(out.get(cur["v"], 0.0), shape)
        return out

    w: dict[str, float] = {v: 0.0 for v in VISEMES}
    track: list[dict[str, float]] = []
    next_frame = 0
    total_steps = n_steps + int(1.0 / (fps * step)) + 2
    for si in range(total_steps):
        t = si * step
        tg = targets_at(t) if t <= dur else {}
        for v in VISEMES:
            cur = w[v]
            tv = tg.get(v, 0.0)
            tau = attack if tv > cur else release
            alpha = 1.0 - math.exp(-step * 1000.0 / tau)
            w[v] = cur + (tv - cur) * alpha
            if w[v] < 0.006:
                w[v] = 0.0
        if next_frame < n_frames and t >= next_frame / fps - 1e-9:
            active = sorted(((k, val) for k, val in w.items() if val > 0.012), key=lambda kv: -kv[1])
            if len(active) > 2:
                active = active[:2]
            total = sum(val for _, val in active)
            vals = {k: val for k, val in active}
            if total > 1.0:
                vals = {k: val / total for k, val in vals.items()}
            if len(vals) == 2:
                weak = min(vals, key=lambda k: vals[k])
                strong = max(vals, key=lambda k: vals[k])
                vals[weak] *= 0.55
                # keep the sum <= 1 after attenuating the transition layer
                if vals[weak] + vals[strong] <= 1.0:
                    vals[strong] = min(1.0, vals[strong] + 0.0)
            track.append({k: round(val, 4) for k, val in vals.items()})
            next_frame += 1
    while len(track) < n_frames:
        track.append({})
    return track[:n_frames]

def viseme_track(timeline: dict, fps: int = 25) -> list[dict]:
    """Mouth animation plan per frame: never a CLOSED/OPEN contour mix, soft open-to-open blends.

    - Only M is a closed mouth shape; F and W are open sprites and blend like the other open visemes.
    - Open-to-open viseme changes (A/E/I/O/U/D/S/L/K/N/SCH/F/W) blend briefly over the still-opaque
      previous shape (22 ms, <= 2 frames at 60 fps) so jaw/lip jumps stay smooth without ever
      double-exposing teeth against lips.
    - Sub-30-ms micro segments are merged into the previous contiguous shape, but a closed M is never
      discarded. Word gaps fade to the base face only on a real pause (gap > 100 ms); otherwise the shape
      is held and the next viseme blends in directly.
    Mirrors web/rig.js.
    """
    duration = float(timeline.get("duration", 0.0))
    count = max(1, int(math.ceil(duration * fps)))
    segs = timeline.get("visemes") or []
    closed = ("M",)
    open_blend_s = 0.022
    onset_pin_s = 0.020
    fadeout_s = 0.035
    gap_fade_s = 0.100
    micro_s = 0.030

    runs: list[dict] = []
    for seg in segs:
        name = seg.get("v")
        if name not in VISEMES:
            continue
        t0 = float(seg.get("t0", 0.0))
        t1 = float(seg.get("t1", 0.0))
        if t1 <= t0:
            continue
        if (t1 - t0) < micro_s and runs and runs[-1]["v"] != name and abs(t0 - runs[-1]["t1"]) < 0.012 and name not in closed:
            runs[-1]["t1"] = t1
            continue
        runs.append({"v": name, "t0": t0, "t1": t1})

    out = []
    for i in range(count):
        t = min(i / fps + 0.022, max(0.0, duration - 0.000001))
        cur = None
        prev = None
        nxt = None
        for idx, r in enumerate(runs):
            if r["t0"] <= t < r["t1"]:
                cur = r
                nxt = runs[idx + 1] if idx + 1 < len(runs) else None
                break
            if r["t1"] <= t:
                prev = r
        if cur is None:
            for r in runs:
                if r["t0"] > t:
                    nxt = r
                    break
        plan = {"under": None, "top": None, "top_a": 0.0}
        if cur is not None:
            alpha = 1.0
            gap_to_prev = (cur["t0"] - prev["t1"]) if prev is not None else float("inf")
            if prev is None or gap_to_prev > gap_fade_s:
                # phrase / word onset after a real pause: open softly from the resting base mouth (single sprite)
                p_in = max(0.0, min(1.0, (t - cur["t0"]) / onset_pin_s))
                alpha = p_in * p_in * (3.0 - 2.0 * p_in)
            if alpha > 0.004:
                contiguous = prev is not None and gap_to_prev <= 0.012 and prev["v"] != cur["v"]
                open_pair = contiguous and prev["v"] not in closed and cur["v"] not in closed
                if open_pair and alpha >= 0.999:
                    p = max(0.0, min(1.0, (t - cur["t0"]) / open_blend_s))
                    psm = p * p * (3.0 - 2.0 * p)   # smoothstep, same as JS smooth()
                    if psm < 0.985:
                        plan["under"] = prev["v"]   # opaque previous OPEN shape underneath
                        plan["top"] = cur["v"]
                        plan["top_a"] = round(psm, 4)
                    else:
                        plan["top"] = cur["v"]
                        plan["top_a"] = 1.0
                else:
                    plan["top"] = cur["v"]
                    plan["top_a"] = round(alpha, 4)
        elif prev is not None:
            gap = t - prev["t1"]
            gap_to_next = (nxt["t0"] - prev["t1"]) if nxt is not None else float("inf")
            if gap_to_next > gap_fade_s:
                # real pause (or end of timeline): fade the mouth back to the base face
                if 0.0 <= gap < fadeout_s:
                    q = gap / fadeout_s
                    alpha = 1.0 - q * q * (3.0 - 2.0 * q)
                    if alpha > 0.02:
                        plan["top"] = prev["v"]
                        plan["top_a"] = round(alpha, 4)
            else:
                # short word gap without a real pause: hold the shape, next viseme blends in directly
                plan["top"] = prev["v"]
                plan["top_a"] = 1.0
        out.append(plan)
    return out

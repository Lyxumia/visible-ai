"""Gemeinsamer Zustand der zehn 3D-Avatare, ohne Blender/Mateo-View-Abhängigkeit.

Adapter übernehmen den zurückgegebenen Zustand und wenden dessen Präsentations-
entscheidung an. Sie behalten die Kontrolle über Meshes, Outfit-Zuordnung und
Timeline; dieses Modul verändert keine Szene und speichert keinen Zustand.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tempfile
import unicodedata
from dataclasses import dataclass, replace
from pathlib import Path
from types import MappingProxyType


# Reihenfolge definiert die stabilen Schnellwahltasten 1–10.
AVATARS = MappingProxyType({
    "mark_phillips": "Mark Phillips",
    "colten_derozen": "Colten DeRozen",
    "anton_drieger": "Anton Drieger",
    "jannik_schumann": "Jannik Schumann",
    "ian_francis": "Ian Francis",
    "johnny_schwarz": "Johnny Schwarz",
    "matthias_schweighoefer": "Matthias Schweighöfer",
    "sun_jian_qi": "Sun Jian Qi",
    "lorenz_walter": "Lorenz Walter",
    "mateo_mateo": "Mateo Mateo",
})

# Nur semantische Tags für spätere Zuordnungen je Avatar, keine Kleidung/Assets.
OUTFITS = MappingProxyType({
    "standard": "Standard",
    "freizeit": "Freizeit",
    "sport": "Sport",
    "formell": "Formell",
})

NEUTRAL_COVER = "neutral_cover"
LIVE = "live"


class CommandError(ValueError):
    """Unbekannte oder nicht unterstützte Eingabe; Zustand bleibt unverändert."""


@dataclass(frozen=True)
class AvatarState:
    avatar_id: str = "mark_phillips"
    privacy_active: bool = True
    outfit_tag: str = "standard"
    animation_id: str = "idle"
    frame: int = 1
    playing: bool = False


def _words(text: str) -> str:
    # Schümann/Schumann und übliche Groß-/Kleinschreibung akzeptieren, aber
    # Satzgrenzen im Inneren nicht entfernen: Es gilt genau ein Befehl.
    text = unicodedata.normalize("NFKD", text.casefold())
    text = "".join(char for char in text if not unicodedata.combining(char))
    return " ".join(text.strip().rstrip(".!?").split())


_AVATAR_NAMES = {_words(name): key for key, name in AVATARS.items()}
_AVATAR_NAMES.update({
    "colten de rozen": "colten_derozen",
    "jannik schuemann": "jannik_schumann",
    "matthias schweighofer": "matthias_schweighoefer",
    "matthias schwaighofer": "matthias_schweighoefer",
})
_SLOT_KEYS = tuple(AVATARS)
_SPOKEN_SLOTS = dict(zip(("eins", "zwei", "drei", "vier", "funf", "sechs", "sieben", "acht", "neun", "zehn"), _SLOT_KEYS))


def quick_switch(state: AvatarState, selection: str | int) -> AvatarState:
    """Wechsle nur die Avatar-ID per stabiler ID, vollständigem Namen oder Taste 1–10."""
    selector = _words(str(selection))
    if len(selector) == 1 and selector in "123456789" or selector == "10":
        avatar_id = _SLOT_KEYS[int(selector) - 1]
    else:
        avatar_id = selector if selector in AVATARS else _AVATAR_NAMES.get(selector)
    if avatar_id is None:
        raise CommandError("Unbekannter Avatar; vollständigen Namen oder Taste 1–10 verwenden.")
    return replace(state, avatar_id=avatar_id)


def set_privacy(state: AvatarState, active: bool) -> AvatarState:
    """Expliziter Schalter, kein Toggle und keine Freigabe ungeprüfter Darstellung."""
    if type(active) is not bool:
        raise CommandError("Privatmodus ausdrücklich an oder aus schalten.")
    return replace(state, privacy_active=active)


def presentation(state: AvatarState, *, verified_safe: bool = False) -> str:
    """NEUTRAL_COVER oder LIVE; die tatsächliche Abdeckung ist Pflicht des Adapters.

    verified_safe darf nur für die gerade anzuwendende, nachweislich unbedenkliche
    Darstellung gesetzt werden, nie anhand eines Outfit-Tags allein. Bei einem
    Kontext-/Outfit-Wechsel erneut prüfen, bevor der Adapter den Körper zeigt.
    """
    return LIVE if state.privacy_active is False and verified_safe is True else NEUTRAL_COVER


def set_outfit(state: AvatarState, tag: str) -> AvatarState:
    """Merke nur den gewünschten Outfit-Tag; Animation und Timeline bleiben erhalten."""
    tag = _words(tag)
    tag = {"sportlich": "sport", "elegant": "formell"}.get(tag, tag)
    if tag not in OUTFITS:
        raise CommandError("Unbekannter Outfit-Tag: standard, freizeit, sport oder formell.")
    return replace(state, outfit_tag=tag)


def set_animation(
    state: AvatarState,
    animation_id: str,
    *,
    frame: int | None = None,
    playing: bool | None = None,
) -> AvatarState:
    """Optional vom Adapter spiegeln; ohne explizite Werte kein Timeline-Reset."""
    if not isinstance(animation_id, str) or not animation_id.strip():
        raise CommandError("Eine Animations-ID ist erforderlich.")
    return replace(
        state,
        animation_id=animation_id,
        frame=state.frame if frame is None else frame,
        playing=state.playing if playing is None else playing,
    )


_PRIVACY_WORD = r"(?:privat ?modus|privatsphare)"
_PRIVACY_ENABLE = re.compile(
    rf"(?:{_PRIVACY_WORD} (?:an|ein|anschalten|einschalten|aktivieren)|"
    rf"(?:aktiviere|schalte ein) (?:den |die )?{_PRIVACY_WORD}|"
    rf"schalte (?:den |die )?{_PRIVACY_WORD} (?:an|ein))"
)
_PRIVACY_DISABLE = re.compile(
    rf"(?:{_PRIVACY_WORD} (?:aus|ausschalten|deaktivieren)|"
    rf"(?:deaktiviere|schalte aus) (?:den |die )?{_PRIVACY_WORD}|"
    rf"schalte (?:den |die )?{_PRIVACY_WORD} aus)"
)
_AVATAR_COMMAND = re.compile(r"(?:avatar|wechsle (?:zu|auf)|zeige) (?:avatar )?(?P<avatar>.+)")
_OUTFIT_COMMAND = re.compile(
    r"(?:outfit|setze (?:das )?outfit auf|wechsle (?:das )?outfit (?:auf|zu)) (?P<tag>.+)"
)


def apply_transcript(state: AvatarState, transcript: str) -> AvatarState:
    """Wende genau einen vollständigen deutschen Befehl an; kein Fuzzy Matching.

    Beispiele: 'Wechsle zu Jannik Schümann', 'Avatar fünf', 'Privatmodus an',
    'Deaktiviere den Privatmodus', 'Setze das Outfit auf Sport'. Unbekannte,
    verneinte oder zusammengesetzte Eingaben lösen CommandError aus.
    """
    command = _words(transcript).removeprefix("bitte ").removesuffix(" bitte")
    if _PRIVACY_ENABLE.fullmatch(command):
        return set_privacy(state, True)
    if _PRIVACY_DISABLE.fullmatch(command):
        return set_privacy(state, False)
    if match := _AVATAR_COMMAND.fullmatch(command):
        selector = match["avatar"]
        return quick_switch(state, _SPOKEN_SLOTS.get(selector, selector))
    if match := _OUTFIT_COMMAND.fullmatch(command):
        return set_outfit(state, match["tag"])
    raise CommandError("Kein eindeutiger Avatar-, Privatmodus- oder Outfit-Befehl.")


def transcribe_local(audio: Path, model: Path) -> str:
    """Transkribiere eine vorhandene Audiodatei lokal mit whisper.cpp, ohne Download."""
    if not audio.is_file() or not model.is_file():
        raise CommandError("Lokale Audio- und Modelldatei erforderlich.")
    with tempfile.TemporaryDirectory(prefix="avatar-asr-") as directory:
        output = Path(directory) / "transcript"
        try:
            subprocess.run(
                ["whisper-cli", "-m", str(model.resolve()), "-l", "de", "-np",
                 "-otxt", "-of", str(output), "-f", str(audio.resolve())],
                capture_output=True, check=True, timeout=120,
            )
            return output.with_suffix(".txt").read_text(encoding="utf-8").strip()
        except FileNotFoundError as exc:
            raise CommandError("whisper-cli fehlt oder lieferte kein Transkript.") from exc
        except (OSError, UnicodeError, subprocess.SubprocessError) as exc:
            raise CommandError("Lokale Transkription fehlgeschlagen.") from exc


def _summary(state: AvatarState) -> str:
    privacy = "an" if state.privacy_active else "aus"
    return (f"{AVATARS[state.avatar_id]} | Privatmodus: {privacy} | "
            f"Darstellung: neutrale Abdeckung (kein Renderer) | "
            f"Outfit-Tag: {OUTFITS[state.outfit_tag]}")


def _interactive(state: AvatarState) -> int:
    print("Schnellwahl: " + " | ".join(f"{i} {name}" for i, name in enumerate(AVATARS.values(), 1)))
    print("Oder: „Privatmodus an/aus“, „Outfit Sport“, „Wechsle zu …“, q zum Beenden.")
    print(_summary(state))
    while True:
        try:
            command = input("Avatar > ").strip()
        except (EOFError, KeyboardInterrupt):
            return 0
        if command in {"q", "quit", "ende"}:
            return 0
        if not command:
            continue
        try:
            if command.isdigit() and 1 <= int(command) <= len(_SLOT_KEYS):
                state = quick_switch(state, command)
            else:
                state = apply_transcript(state, command)
            print(_summary(state))
        except CommandError as exc:
            print(f"Keine Änderung: {exc}", file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lokale Avatar-Schnellwahl ohne Szenenänderung; Zustand nur für diesen Aufruf.",
    )
    commands = parser.add_mutually_exclusive_group()
    commands.add_argument("--switch", metavar="AVATAR", help="Name, ID oder Nummer 1–10")
    commands.add_argument("--command", metavar="TEXT", help="Deutscher Befehl als fertiges Transkript")
    commands.add_argument("--audio", type=Path, help="Audiodatei lokal mit whisper-cli erkennen")
    commands.add_argument("--interactive", action="store_true", help="Sitzung mit Tasten 1–10 + Enter")
    parser.add_argument("--model", type=Path, help="Vorhandenes mehrsprachiges whisper.cpp-Modell für --audio")
    args = parser.parse_args(argv)
    if (args.audio is None) != (args.model is None):
        parser.error("--audio und --model müssen gemeinsam angegeben werden")
    state = AvatarState()
    try:
        if args.switch is not None:
            state = quick_switch(state, args.switch)
        elif args.command is not None:
            state = apply_transcript(state, args.command)
        elif args.audio is not None:
            state = apply_transcript(state, transcribe_local(args.audio, args.model))
        elif args.interactive or sys.stdin.isatty():
            return _interactive(state)
    except CommandError as exc:
        parser.exit(2, f"Keine Änderung: {exc}\n")
    print(_summary(state))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

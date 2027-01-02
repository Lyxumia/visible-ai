import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from Avatare.Skripte import avatar_state as avatars


class AvatarStateTests(unittest.TestCase):
    def test_quick_switch_has_ten_stable_slots_without_mutating_previous_state(self):
        state = avatars.AvatarState()
        names = (
            ("mark_phillips", "Mark Phillips"),
            ("colten_derozen", "Colten DeRozen"),
            ("anton_drieger", "Anton Drieger"),
            ("jannik_schumann", "Jannik Schumann"),
            ("ian_francis", "Ian Francis"),
            ("johnny_schwarz", "Johnny Schwarz"),
            ("matthias_schweighoefer", "Matthias Schweighöfer"),
            ("sun_jian_qi", "Sun Jian Qi"),
            ("lorenz_walter", "Lorenz Walter"),
            ("mateo_mateo", "Mateo Mateo"),
        )
        self.assertEqual(tuple(avatars.AVATARS.items()), names)
        for slot, (key, name) in enumerate(names, 1):
            with self.subTest(slot=slot):
                for selector in (slot, key, name):
                    self.assertEqual(avatars.quick_switch(state, selector).avatar_id, key)
        self.assertEqual(state.avatar_id, "mark_phillips")
        for selector in ("", 0, 11, "17", "Mateo View"):
            with self.subTest(selector=selector), self.assertRaises(avatars.CommandError):
                avatars.quick_switch(state, selector)

    def test_timeline_outfit_and_privacy_are_independent(self):
        playing = avatars.set_animation(avatars.AvatarState(), "walk", frame=73, playing=True)
        dressed = avatars.set_outfit(playing, "freizeit")
        switched = avatars.quick_switch(dressed, 10)
        private_off = avatars.set_privacy(switched, False)
        for state in (dressed, switched, private_off):
            self.assertEqual((state.animation_id, state.frame, state.playing), ("walk", 73, True))
            self.assertEqual(state.outfit_tag, "freizeit")
        changed = avatars.set_animation(private_off, "run")
        self.assertEqual((changed.frame, changed.playing, changed.outfit_tag), (73, True, "freizeit"))
        self.assertEqual((changed.avatar_id, changed.privacy_active), ("mateo_mateo", False))
        self.assertEqual(playing.outfit_tag, "standard")

    def test_presentation_is_fail_closed_and_privacy_is_not_a_toggle(self):
        state = avatars.AvatarState()
        self.assertIs(state.privacy_active, True)
        self.assertEqual(avatars.presentation(state, verified_safe=True), avatars.NEUTRAL_COVER)
        off = avatars.set_privacy(state, False)
        self.assertEqual(avatars.set_privacy(off, False), off)
        self.assertEqual(avatars.presentation(off), avatars.NEUTRAL_COVER)
        self.assertEqual(avatars.presentation(off, verified_safe=1), avatars.NEUTRAL_COVER)
        changed_outfit = avatars.set_outfit(off, "formell")
        self.assertEqual(avatars.presentation(changed_outfit), avatars.NEUTRAL_COVER)
        self.assertEqual(avatars.presentation(off, verified_safe=True), avatars.LIVE)
        on = avatars.set_privacy(off, True)
        self.assertEqual(avatars.set_privacy(on, True), on)
        self.assertEqual(avatars.presentation(on, verified_safe=True), avatars.NEUTRAL_COVER)
        with self.assertRaises(avatars.CommandError):
            avatars.set_privacy(on, "aus")

    def test_german_complete_commands(self):
        state = avatars.AvatarState()
        for text, expected in {
            "Bitte WECHSLE zu Jannik Schümann!": "jannik_schumann",
            "Avatar fünf": "ian_francis",
            "Wechsle auf Avatar 7": "matthias_schweighoefer",
            "Wechsle auf Avatar 10": "mateo_mateo",
            "Avatar zehn": "mateo_mateo",
            "Zeige Sun Jian Qi.": "sun_jian_qi",
            "Wechsle zu Lorenz Walter": "lorenz_walter",
            "Zeige Colten De Rozen bitte.": "colten_derozen",
        }.items():
            with self.subTest(text=text):
                self.assertEqual(avatars.apply_transcript(state, text).avatar_id, expected)
        off = avatars.apply_transcript(state, "Deaktiviere den Privatmodus.")
        self.assertIs(off.privacy_active, False)
        self.assertEqual(avatars.apply_transcript(off, "Privatmodus aus"), off)
        self.assertIs(avatars.apply_transcript(off, "Schalte die Privatsphäre ein.").privacy_active, True)
        self.assertEqual(avatars.apply_transcript(off, "Setze das Outfit auf SPORT!").outfit_tag, "sport")

    def test_rejects_ambiguous_negated_and_out_of_scope_transcripts(self):
        initial = avatars.AvatarState()
        for text in (
            "", "fünf", "Privatmodus", "Privatmodus umschalten", "Nackt",
            "Schalte den Privatmodus nicht aus", "Ich sagte nicht Privatmodus aus",
            "Privatmodus aus. Zeige Mateo Busch.", "Privatmodus aus und Privatmodus an",
            "Aktiviere Nacktheit", "Outfit nackt", "Zeige Mateo", "Avatar elf", "Avatar 11",
            "Setze das Outfit auf Sport und wechsle zu Ian Francis",
        ):
            with self.subTest(text=text), self.assertRaises(avatars.CommandError):
                avatars.apply_transcript(initial, text)
        self.assertEqual(initial, avatars.AvatarState())


class LocalToolsTests(unittest.TestCase):
    def test_local_asr_uses_only_requested_files_and_german(self):
        def fake_whisper(args, **kwargs):
            output = Path(args[args.index("-of") + 1]).with_suffix(".txt")
            output.write_text(" Wechsle zu Johnny Schwarz.\n", encoding="utf-8")
            self.assertEqual(args[0], "whisper-cli")
            self.assertEqual(args[args.index("-l") + 1], "de")
            self.assertEqual(args[args.index("-m") + 1], str(model.resolve()))
            self.assertEqual(args[args.index("-f") + 1], str(audio.resolve()))
            self.assertNotIn("-tr", args)
            self.assertTrue(kwargs["check"])
            self.assertNotIn("shell", kwargs)
            return subprocess.CompletedProcess(args, 0)

        with tempfile.TemporaryDirectory() as directory:
            audio, model = (Path(directory) / name for name in ("command.wav", "test.bin"))
            audio.touch()
            model.touch()
            with patch.object(avatars.subprocess, "run", side_effect=fake_whisper):
                text = avatars.transcribe_local(audio, model)
            self.assertEqual(avatars.apply_transcript(avatars.AvatarState(), text).avatar_id, "johnny_schwarz")
            with patch.object(avatars.subprocess, "run", side_effect=FileNotFoundError):
                with self.assertRaisesRegex(avatars.CommandError, "whisper-cli"):
                    avatars.transcribe_local(audio, model)

    def test_interactive_shortcut_and_commands_share_one_session(self):
        result = subprocess.run(
            [sys.executable, "-B", avatars.__file__, "--interactive"],
            input="7\nOutfit Sport\nPrivatmodus aus\nZeige unbekannt\n1\nq\n",
            capture_output=True, text=True, timeout=5,
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn("Matthias Schweighöfer | Privatmodus: an", result.stdout)
        self.assertIn(
            "Mark Phillips | Privatmodus: aus | Darstellung: neutrale Abdeckung (kein Renderer) "
            "| Outfit-Tag: Sport",
            result.stdout,
        )
        self.assertIn("Keine Änderung", result.stderr)

    def test_one_shot_cli_success_failure_and_reset(self):
        def invoke(*args):
            return subprocess.run(
                [sys.executable, "-B", avatars.__file__, *args],
                stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=5,
            )

        switched = invoke("--switch", "2")
        self.assertEqual(switched.returncode, 0)
        self.assertIn("Colten DeRozen", switched.stdout)
        self.assertIn("Privatmodus: aus", invoke("--command", "Privatmodus aus").stdout)
        self.assertIn("Privatmodus: an", invoke().stdout)
        self.assertEqual(invoke("--command", "Privatmodus nicht aus").returncode, 2)
        self.assertEqual(invoke("--audio", "not-a-file.wav").returncode, 2)


if __name__ == "__main__":
    unittest.main()

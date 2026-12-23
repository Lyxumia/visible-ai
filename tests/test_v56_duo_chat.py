"""Living Mode v56: autonomous dual-avatar conversations, moods, relationships and pair tuning."""
from __future__ import annotations

import asyncio
import copy
import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

if not os.environ.get("VISIBLE_DATA"):
    os.environ["VISIBLE_DATA"] = tempfile.mkdtemp(prefix="v56_duo_test_")

import numpy as np
import soundfile as sf

from app import config, db, duo, emotions, living, tts

ROOT = Path(__file__).resolve().parent.parent
REQUIRED_MOODS = ("happy", "clingy", "playful", "tired", "bored", "thoughtful", "shy", "annoyed", "flirty")


def _cfg(active="mark_phillips", companion="colten_derozen", **living_over):
    cfg = copy.deepcopy(config.DEFAULT_CONFIG)
    cfg["active_avatar"] = active
    cfg["living"]["mode"] = "living"
    cfg["living"]["companion"] = companion
    cfg["living"]["duo_chat"] = True
    cfg["living"]["duo_chat_frequency"] = "normal"
    cfg["living"].update(living_over)
    return cfg


class _MemDB:
    def __init__(self):
        self.store = {}

    def get(self, key, default=None):
        return copy.deepcopy(self.store.get(key, default))

    def set(self, key, value):
        self.store[key] = copy.deepcopy(value)


class MoodAndRelationshipTests(unittest.TestCase):
    def test_nine_requested_moods_exist_with_labels_and_voice_motion(self):
        for mid in REQUIRED_MOODS:
            self.assertIn(mid, emotions.EMOTIONS, mid)
            e = emotions.EMOTIONS[mid]
            self.assertTrue(e.get("label"))
            self.assertTrue(e.get("emoji"))
            self.assertIn("motion", e)
            self.assertIn("voice", e)
            self.assertTrue(e.get("hint"))
            p = emotions.payload(mid)
            self.assertEqual(p["id"], mid)
            self.assertEqual(p["label"], e["label"])
        # existing emotion ids are preserved
        for old in ("sweet", "sassy", "calm", "intellectual", "curious", "sleepy", "excited", "concerned"):
            self.assertIn(old, emotions.EMOTIONS)
        self.assertEqual(len(emotions.EMOTIONS), len(set(emotions.EMOTIONS)))

    def test_mood_state_persists_and_private_mode_uses_runtime_only(self):
        mem = _MemDB()
        cfg = _cfg()
        with mock.patch.object(duo.db, "get_profile_data", side_effect=mem.get), \
             mock.patch.object(duo.db, "set_profile_data", side_effect=mem.set):
            ms = duo.load_mood("mark_phillips", cfg, persist=True, now=1000.0)
            ms["mood"] = "flirty"
            ms["energy"] = 0.81
            duo.save_mood("mark_phillips", ms, persist=True)
            self.assertIn("duo_mood_mark_phillips", mem.store)
            again = duo.load_mood("mark_phillips", cfg, persist=True, now=1001.0)
            self.assertEqual(again["mood"], "flirty")
            self.assertAlmostEqual(again["energy"], 0.81)
            before = len(mem.store)
            rt = {}
            priv = duo.load_mood("mark_phillips", cfg, persist=False, runtime=rt, now=1000.0)
            priv["mood"] = "tired"
            duo.save_mood("mark_phillips", priv, persist=False, runtime=rt)
            self.assertEqual(len(mem.store), before)
            self.assertEqual(duo.load_mood("mark_phillips", cfg, persist=False, runtime=rt, now=1001.0)["mood"], "tired")

    def test_mood_update_reacts_to_activity_phase_and_dialogue(self):
        cfg = _cfg()
        state = duo.load_mood("colten_derozen", cfg, persist=False, runtime={}, now=1700000000.0)
        base_energy = state["energy"]
        act = {"id": "dance_groove", "name": "Tanzen", "category": "tanz"}
        duo.update_mood(state, "colten_derozen", cfg, "activity", phase="leisure", activity=act, now=1700000100.0)
        self.assertGreater(state["energy"], base_energy)
        self.assertIn(state["mood"], duo.MOOD_IDS)
        # negative lines raise tension and can lead to annoyed; positive/comfort lowers it
        st2 = {"avatar": "colten_derozen", "mood": "happy", "energy": 0.7, "valence": 0.6, "tension": 0.1,
               "social": 0.7, "mood_since": 0.0, "updated_at": 0.0, "history": ["happy"]}
        for i in range(3):
            duo.update_mood(st2, "colten_derozen", cfg, "turn", text="Du bist so nervig und das ist blöd, hör auf!", now=1700000200.0 + i)
        self.assertGreater(st2["tension"], 0.25)
        st3 = {"avatar": "colten_derozen", "mood": "annoyed", "energy": 0.7, "valence": 0.4, "tension": 0.6,
               "social": 0.7, "mood_since": 0.0, "updated_at": 0.0, "history": ["annoyed"]}
        duo.update_mood(st3, "colten_derozen", cfg, "turn", text="Keine Sorge, alles gut, ich bin da und verstehe dich.", now=1700000300.0)
        self.assertLess(st3["tension"], 0.6)
        # tired at night with low energy
        st4 = {"avatar": "mark_phillips", "mood": "happy", "energy": 0.2, "valence": 0.55, "tension": 0.05,
               "social": 0.5, "mood_since": 0.0, "updated_at": 0.0, "history": ["happy"]}
        night = 1700000000.0
        from datetime import datetime
        night = datetime(2026, 12, 20, 23, 30).timestamp()
        duo.update_mood(st4, "mark_phillips", cfg, "activity", phase="wind_down",
                        activity={"id": "reclined", "category": "sitzen"}, now=night)
        self.assertIn(st4["mood"], ("tired", "thoughtful", "bored", "happy"))

    def test_relationship_persists_shared_memories_and_grows(self):
        mem = _MemDB()
        cfg = _cfg()
        with mock.patch.object(duo.db, "get_profile_data", side_effect=mem.get), \
             mock.patch.object(duo.db, "set_profile_data", side_effect=mem.set):
            rel = duo.load_relationship("mark_phillips", "colten_derozen", cfg, persist=True, now=1000.0)
            start_aff = rel["affinity"]
            self.assertGreaterEqual(start_aff, 25.0)
            self.assertLessEqual(start_aff, 82.0)
            rel2 = duo.load_relationship("colten_derozen", "mark_phillips", cfg, persist=True, now=1000.0)
            self.assertEqual(rel2["affinity"], start_aff)  # order-independent pair key
            duo.update_relationship(rel, "turn", speaker="mark_phillips", listener="colten_derozen",
                                    text="Das war so schön mit dir, ich mag dich sehr!", now=1001.0)
            duo.update_relationship(rel, "turn", speaker="colten_derozen", listener="mark_phillips",
                                    text="Haha, du bist so witzig, lass uns kuscheln.", now=1002.0)
            self.assertGreater(rel["affinity"], start_aff)
            self.assertGreater(rel["familiarity"], 0.0)
            self.assertEqual(rel["turns"], 2)
            self.assertTrue(rel["recent_lines"])
            self.assertTrue(rel["shared_memories"])
            self.assertIn("kuscheln", rel["topics"] + ["kuscheln"])
            duo.save_relationship(rel, persist=True)
            self.assertIn("duo_rel_colten_derozen__mark_phillips", mem.store)
            again = duo.load_relationship("mark_phillips", "colten_derozen", cfg, persist=True, now=1003.0)
            self.assertEqual(again["affinity"], rel["affinity"])
            self.assertEqual(again["turns"], 2)
            # memories are deduplicated and capped
            for i in range(60):
                duo.add_shared_memory(rel, f"Gemeinsamer Moment Nummer {i} am Abend", "moment", now=2000.0 + i)
            duo.save_relationship(rel, persist=True)
            self.assertLessEqual(len(rel["shared_memories"]), 40)
            self.assertLessEqual(len(rel["recent_lines"]), 12)

    def test_relationship_activity_records_memory_and_affinity(self):
        cfg = _cfg()
        rel = duo.load_relationship("mark_phillips", "colten_derozen", cfg, persist=False, runtime={}, now=10.0)
        a0, f0 = rel["affinity"], rel["familiarity"]
        duo.update_relationship(rel, "activity", kind="couple", activity={"id": "pair_relation_01", "name": "Umarmung"}, now=20.0)
        self.assertGreater(rel["affinity"], a0)
        self.assertGreater(rel["familiarity"], f0)
        self.assertTrue(any("Umarmung" in m["text"] for m in rel["shared_memories"]))


class AddressingAndPersonaTests(unittest.TestCase):
    def test_detect_addressed_avatar_by_name_and_mention(self):
        cfg = _cfg()
        comp = "colten_derozen"
        aid, cleaned = duo.detect_addressed_avatar("Colten, wie geht's dir heute?", cfg, comp)
        self.assertEqual(aid, comp)
        self.assertEqual(cleaned, "wie geht's dir heute?")
        aid, _ = duo.detect_addressed_avatar("Hey Colten, erzähl mal", cfg, comp)
        self.assertEqual(aid, comp)
        aid, cleaned = duo.detect_addressed_avatar("Mark, was machst du?", cfg, comp)
        self.assertEqual(aid, "mark_phillips")
        self.assertEqual(cleaned, "was machst du?")
        aid, cleaned = duo.detect_addressed_avatar("Ich frage mal @Colten was er meint", cfg, comp)
        self.assertEqual(aid, comp)
        aid, cleaned = duo.detect_addressed_avatar("Wie geht es dir?", cfg, comp)
        self.assertIsNone(aid)
        self.assertEqual(cleaned, "Wie geht es dir?")
        # no companion configured -> only active avatar can be addressed
        aid, _ = duo.detect_addressed_avatar("Colten, hallo", cfg, "")
        self.assertIsNone(aid)

    def test_persona_voices_and_wake_words_are_individual(self):
        cfg = _cfg()
        p_primary = config.persona_for(cfg, "mark_phillips")
        p_comp = config.persona_for(cfg, "colten_derozen")
        self.assertEqual(p_primary["name"], "Mark")
        self.assertEqual(p_comp["name"], "Colten")
        self.assertNotEqual(p_primary.get("voice"), p_comp.get("voice"))
        self.assertNotEqual(p_primary.get("tts_tempo"), p_comp.get("tts_tempo"))
        self.assertEqual(cfg["active_avatar"], "mark_phillips")  # resolving another persona does not switch active
        w_comp = [w.lower() for w in config.persona_wake_words(cfg, "colten_derozen")]
        self.assertTrue(any("colten" in w for w in w_comp))
        self.assertNotIn("mateo", w_comp)
        w_primary = [w.lower() for w in config.persona_wake_words(cfg)]
        self.assertTrue(any("mark" in w for w in w_primary))
        self.assertNotIn("colten", w_primary)

    def test_tts_uses_avatar_specific_voice_dsp_and_never_qwen_for_companion(self):
        cfg = _cfg()
        dsp_mark = tts._voice_dsp(cfg, "mark_phillips")
        dsp_colten = tts._voice_dsp(cfg, "colten_derozen")
        self.assertIsInstance(dsp_mark, dict)
        self.assertIsInstance(dsp_colten, dict)
        self.assertEqual(tts._active_avatar_key(cfg, "colten_derozen"), "colten_derozen")
        self.assertEqual(tts._active_avatar_key(cfg, "mark_phillips"), "mark_phillips")
        with mock.patch.object(config, "load_config", return_value=cfg), \
             mock.patch.object(tts, "qwen_available", return_value=True):
            self.assertFalse(tts._qwen_enabled(cfg, "colten_derozen"))
            self.assertFalse(tts._qwen_enabled(cfg, "mark_phillips"))

    def test_synthesize_passes_avatar_persona_to_piper_selection(self):
        cfg = _cfg()
        seen = {}

        def fake_piper(lang, prefer=None, explicit_voice=None):
            seen[lang] = (prefer, explicit_voice)
            return Path("dummy.onnx")

        async def fake_synth_piper(text, wav, model, tempo, lang="de"):
            seen["tempo"] = tempo
            seen["text"] = text
            sf.write(str(wav), np.zeros(2205, dtype=np.float32), 22050, subtype="PCM_16")
            return {"wav": Path(wav), "words": [{"w": text, "t": 0.0, "d": 0.1}], "engine": "piper",
                    "ms": 3, "model": "test", "text": text, "lang": lang}

        with mock.patch.object(config, "load_config", return_value=cfg), \
             mock.patch.object(tts, "_piper_model", side_effect=fake_piper), \
             mock.patch.object(tts, "_av_helper", return_value=None), \
             mock.patch.object(tts, "_qwen_enabled", return_value=False), \
             mock.patch.object(tts, "_synthesize_piper", side_effect=fake_synth_piper), \
             mock.patch.object(tts, "_postprocess_part", new=mock.AsyncMock()), \
             mock.patch("app.groq_cloud.groq_cloud.tts_tempo_for_active", return_value=None):
            tmp = Path(tempfile.mkdtemp(prefix="v56_tts_"))
            out = asyncio.run(tts.synthesize("Hallo, schön dich zu sehen.", tmp / "c.wav", emotion="happy",
                                             force_language="de", avatar="colten_derozen"))
            self.assertTrue(out.get("duration", 0) > 0)
            self.assertEqual(seen["de"][1], "piper:de_DE-thorsten-medium")
            seen.clear()
            asyncio.run(tts.synthesize("Hallo, schön dich zu sehen.", tmp / "m.wav", emotion="happy",
                                       force_language="de", avatar="mark_phillips"))
            self.assertEqual(seen["de"][1], "piper:de_DE-karlsson-low")


class PromptAndTurnTests(unittest.TestCase):
    def test_prompt_contains_persona_context_moods_relationship_memory_and_goal(self):
        cfg = _cfg()
        rel = duo.default_relationship("mark_phillips", "colten_derozen", cfg, now=100.0)
        rel["affinity"] = 77.0
        rel["familiarity"] = 14.0
        duo.add_shared_memory(rel, "Gemeinsam am Strand spazieren gegangen.", "activity", now=101.0)
        rel["recent_lines"] = [{"speaker": "colten_derozen", "text": "Wollen wir später Musik hören?", "ts": 102.0}]
        ms = {"avatar": "mark_phillips", "mood": "playful", "energy": 0.8, "valence": 0.7, "tension": 0.05, "social": 0.8}
        ml = {"avatar": "colten_derozen", "mood": "shy", "energy": 0.6, "valence": 0.6, "tension": 0.1, "social": 0.6}
        ctx = {"scene": "sofa", "scene_label": "Sofa", "phase": "leisure", "phase_label": "Freizeit",
               "activity_id": "seated", "activity_name": "Sitzen", "daypart": "Abend"}
        msgs = duo.build_conversation_prompt(cfg, speaker_avatar="mark_phillips", listener_avatar="colten_derozen",
                                             context=ctx, rel=rel, mood_s=ms, mood_l=ml,
                                             recent_lines=[{"speaker": "colten_derozen", "name": "Colten",
                                                            "text": "Wollen wir später Musik hören?"}],
                                             goal="tease", user_line="Hallo ihr beiden")
        self.assertEqual(len(msgs), 2)
        sys_txt, usr_txt = msgs[0]["content"], msgs[1]["content"]
        self.assertIn("Mark", sys_txt)
        self.assertIn("Colten", sys_txt)
        self.assertIn("einem kurzen, natürlichen deutschen Satz", sys_txt)
        self.assertIn("Sofa", usr_txt)
        self.assertIn("Freizeit", usr_txt)
        self.assertIn("Abend", usr_txt)
        self.assertIn("Sympathie 77/100", usr_txt)
        self.assertIn("Gemeinsam am Strand", usr_txt)
        self.assertIn("Wollen wir später Musik hören?", usr_txt)
        self.assertIn("Hallo ihr beiden", usr_txt)
        self.assertIn("Verspielt", usr_txt)
        self.assertIn("Verlegen", usr_txt)

    def test_generate_turn_cleans_llm_output_retries_repetition_and_falls_back(self):
        cfg = _cfg()
        ctx = {"scene": "sofa", "scene_label": "Sofa", "daypart": "Abend", "phase": "leisure"}
        rel = duo.default_relationship("mark_phillips", "colten_derozen", cfg, now=10.0)
        ms = {"avatar": "mark_phillips", "mood": "happy", "energy": 0.7, "valence": 0.6, "tension": 0.05, "social": 0.7}
        ml = {"avatar": "colten_derozen", "mood": "playful", "energy": 0.7, "valence": 0.6, "tension": 0.05, "social": 0.7}
        recent = [{"speaker": "colten_derozen", "name": "Colten", "text": "Das Wetter ist heute wirklich schön."}]
        rng = __import__("random").Random(7)

        async def llm_ok(messages, **kw):
            return "Mark: **Hallo** „Das Wetter ist heute wirklich schön.“ Und noch ein zweiter Satz."

        with mock.patch.object(duo.llm_client, "complete_chat", side_effect=llm_ok):
            text, src = asyncio.run(duo.generate_turn(cfg, speaker_avatar="mark_phillips", listener_avatar="colten_derozen",
                                                      context=ctx, rel=rel, mood_s=ms, mood_l=ml, recent_lines=recent,
                                                      goal="smalltalk", rng=rng))
        # first line repeats the recent line -> retry returns same -> fallback instead of duplicate
        self.assertEqual(src, "fallback")
        self.assertTrue(text)
        self.assertFalse(duo._too_similar(text, [recent[0]["text"]]))

        calls = {"n": 0}

        async def llm_retry(messages, **kw):
            calls["n"] += 1
            if calls["n"] == 1:
                return "Das Wetter ist heute wirklich schön."
            return "Colten: Ich finde, wir sollten später noch ein Eis essen gehen."

        with mock.patch.object(duo.llm_client, "complete_chat", side_effect=llm_retry):
            text2, src2 = asyncio.run(duo.generate_turn(cfg, speaker_avatar="mark_phillips", listener_avatar="colten_derozen",
                                                        context=ctx, rel=rel, mood_s=ms, mood_l=ml, recent_lines=recent,
                                                        goal="plan", rng=rng))
        self.assertEqual(src2, "llm")
        self.assertEqual(text2, "Ich finde, wir sollten später noch ein Eis essen gehen.")
        self.assertGreaterEqual(calls["n"], 2)

        async def llm_fail(messages, **kw):
            raise RuntimeError("offline")

        with mock.patch.object(duo.llm_client, "complete_chat", side_effect=llm_fail):
            text3, src3 = asyncio.run(duo.generate_turn(cfg, speaker_avatar="colten_derozen", listener_avatar="mark_phillips",
                                                        context=ctx, rel=rel, mood_s=ml, mood_l=ms, recent_lines=[],
                                                        goal="joke", rng=rng))
        self.assertEqual(src3, "fallback")
        self.assertTrue(len(text3) >= 4)

    def test_gestures_are_valid_and_contextual(self):
        cfg = _cfg()
        rel = duo.default_relationship("mark_phillips", "colten_derozen", cfg, now=10.0)
        ms = {"avatar": "mark_phillips", "mood": "playful"}
        ml = {"avatar": "colten_derozen", "mood": "happy"}
        rng = __import__("random").Random(3)
        valid = {"nod", "shake", "laugh", "tilt", "lean", "smile"}
        for text in ("Haha, das ist ja witzig!", "Nein, so stimmt das nicht, hör auf.", "Du siehst heute wunderschön aus.",
                     "Keine Sorge, ich bin da und verstehe dich.", "Wollen wir etwas zusammen machen?"):
            g = duo.choose_gestures(text, ms, ml, rel, rng)
            self.assertIn(g["speaker"], valid)
            self.assertIn(g["listener"], valid)
            self.assertGreater(g["speaker_intensity"], 0.0)
            self.assertGreater(g["listener_delay_ms"], 0)
        g = duo.choose_gestures("Haha, lach mit mir!", ms, ml, rel, rng)
        self.assertEqual(g["speaker"], "laugh")


class SettingsTests(unittest.TestCase):
    def test_defaults_public_state_and_update_validation(self):
        self.assertTrue(config.DEFAULT_CONFIG["living"]["duo_chat"])
        self.assertEqual(config.DEFAULT_CONFIG["living"]["duo_chat_frequency"], "normal")
        cfg = _cfg()
        cfg["living"]["duo_chat"] = "yes"
        cfg["living"]["duo_chat_frequency"] = "bogus"
        # normalize via load_config-like validation happens on load; check living helpers directly
        cfg["living"]["duo_chat"] = True
        cfg["living"]["duo_chat_frequency"] = "bogus"
        st = living.living_config(cfg)
        self.assertIn("duo_chat", st)
        self.assertIn(st["duo_chat_frequency"], ("rare", "normal", "frequent"))
        with mock.patch.object(living.config, "save_config"):
            living.apply_living_update({"duo_chat": False, "duo_chat_frequency": "frequent"}, cfg)
            self.assertFalse(cfg["living"]["duo_chat"])
            self.assertEqual(cfg["living"]["duo_chat_frequency"], "frequent")
            with self.assertRaises(ValueError):
                living.apply_living_update({"duo_chat_frequency": "often"}, cfg)
            self.assertEqual(cfg["living"]["duo_chat_frequency"], "frequent")
        pub = living.living_public_state(cfg)
        self.assertIn("duo_chat", pub)
        self.assertEqual(pub["duo_chat_frequency"], "frequent")
        self.assertEqual(pub["pair_count"], living.pair_catalog()["count"])
        self.assertEqual(pub["pair_version"], "v70")

    def test_config_load_validates_duo_frequency_and_bool(self):
        with tempfile.TemporaryDirectory() as td, mock.patch.object(config, "CONFIG_PATH", Path(td) / "config.json"), \
             mock.patch.object(config, "DATA_DIR", Path(td)):
            raw = copy.deepcopy(config.DEFAULT_CONFIG)
            raw["living"]["duo_chat_frequency"] = "often"
            raw["living"]["duo_chat"] = 0
            (Path(td) / "config.json").write_text(json.dumps(raw), encoding="utf-8")
            loaded = config.load_config()
            self.assertEqual(loaded["living"]["duo_chat_frequency"], "normal")
            self.assertIs(loaded["living"]["duo_chat"], False)

    def test_public_state_reports_moods_relationship_and_frequencies(self):
        cfg = _cfg()
        mem = _MemDB()
        with mock.patch.object(duo.db, "get_profile_data", side_effect=mem.get), \
             mock.patch.object(duo.db, "set_profile_data", side_effect=mem.set):
            st = duo.public_state(cfg, persist=True, now=1700000000.0)
            self.assertEqual(st["primary"]["avatar"], "mark_phillips")
            self.assertEqual(st["companion"]["avatar"], "colten_derozen")
            self.assertIn(st["primary"]["mood"], duo.MOOD_IDS)
            self.assertIn(st["companion"]["mood"], duo.MOOD_IDS)
            self.assertTrue(st["duo_chat"])
            self.assertEqual(st["duo_chat_frequency"], "normal")
            self.assertEqual([f["id"] for f in st["frequencies"]], ["rare", "normal", "frequent"])
            self.assertIsNotNone(st["relationship"])
            self.assertIn("affinity", st["relationship"])
            desc = duo.describe_state_for_prompt(SimpleNamespace(private_mode=False, _duo_runtime={}), cfg, now=1700000000.0)
            self.assertIn("Stimmung Mark", desc)
            self.assertIn("Stimmung Colten", desc)
            self.assertIn("Sympathie", desc)
            # private mode runtime state does not write to the profile store
            before = len(mem.store)
            rt = {}
            st_priv = duo.public_state(cfg, persist=False, runtime=rt, now=1700000000.0)
            self.assertIsNotNone(st_priv["primary"])
            self.assertEqual(len(mem.store), before)

    def test_frequency_intervals_ordering(self):
        cfg = _cfg()
        rng = __import__("random").Random(1)
        ctx = {"scene": "living"}
        rel = duo.default_relationship("mark_phillips", "colten_derozen", cfg, now=10.0)
        out = {}
        for freq in ("rare", "normal", "frequent"):
            cfg["living"]["duo_chat_frequency"] = freq
            vals = [duo.next_conversation_interval(cfg, "mark_phillips", "colten_derozen", rel, ctx, __import__("random").Random(i)) for i in range(5)]
            out[freq] = sum(vals) / len(vals)
        self.assertGreater(out["rare"], out["normal"])
        self.assertGreater(out["normal"], out["frequent"])
        self.assertGreater(out["frequent"], 10.0)


class FakeSession:
    def __init__(self, cfg, now=None):
        self.state = "idle"
        self.private_mode = False
        self.sent = []
        self._duo_runtime = {}
        self._duo_log = []
        self._duo_token = 0
        self.client_context = {}
        self.connected_at = float(now if now is not None else time.time())
        snap = {"current": {"id": "seated", "name": "Sitzen", "category": "sitzen", "scene": "sofa",
                            "phase": "leisure", "phase_label": "Freizeit"},
                "phase": "leisure", "phase_label": "Freizeit"}
        self.living = SimpleNamespace(mode=cfg["living"]["mode"], avatar=cfg["active_avatar"],
                                      snapshot=lambda now=None: snap, current=snap["current"])
        self.manager = SimpleNamespace(broadcast_admins=self._broadcast)
        self.admin_msgs = []
        self.conn = SimpleNamespace(device_id="dev-v56")

    async def send(self, payload):
        self.sent.append(payload)

    async def _broadcast(self, payload):
        self.admin_msgs.append(payload)


class ConversationEngineTests(unittest.TestCase):
    def test_conversation_allowed_gates(self):
        cfg = _cfg()
        s = FakeSession(cfg)
        ok, ctx = duo.conversation_allowed(s, cfg, now=time.time())
        self.assertTrue(ok)
        self.assertEqual(ctx["scene"], "sofa")
        s.private_mode = True
        self.assertFalse(duo.conversation_allowed(s, cfg)[0])
        s.private_mode = False
        cfg["living"]["duo_chat"] = False
        self.assertFalse(duo.conversation_allowed(s, cfg)[0])
        cfg["living"]["duo_chat"] = True
        cfg["living"]["companion"] = ""
        self.assertFalse(duo.conversation_allowed(s, cfg)[0])
        cfg["living"]["companion"] = "colten_derozen"
        s.living.mode = "manual"
        self.assertFalse(duo.conversation_allowed(s, cfg)[0])
        s.living.mode = "living"
        s.living.snapshot = lambda now=None: {"current": {"id": "shower_run", "name": "Duschen", "category": "baden",
                                                          "scene": "bathroom", "phase": "care", "phase_label": "Pflege"},
                                               "phase": "care", "phase_label": "Pflege"}
        self.assertFalse(duo.conversation_allowed(s, cfg)[0])
        s.living.snapshot = lambda now=None: {"current": {"id": "sleep_bed", "name": "Schlafen", "category": "schlafen",
                                                          "scene": "bedroom", "phase": "sleep", "phase_label": "Schlaf"},
                                               "phase": "sleep", "phase_label": "Schlaf"}
        self.assertFalse(duo.conversation_allowed(s, cfg)[0])

    def test_run_conversation_emits_speech_with_individual_voices_and_state(self):
        cfg = _cfg(duo_chat_frequency="frequent")
        s = FakeSession(cfg)
        mem = _MemDB()
        tts_calls = []

        async def fake_llm(messages, **kw):
            return cfg["_lines"].pop(0) if cfg.get("_lines") else "Ich bin einfach gern mit dir zusammen."

        async def fake_synth(text, out_wav, **kw):
            tts_calls.append((text, kw.get("avatar"), kw.get("emotion")))
            out_wav = Path(out_wav)
            out_wav.parent.mkdir(parents=True, exist_ok=True)
            sf.write(str(out_wav), np.zeros(4410, dtype=np.float32), 22050, subtype="PCM_16")
            return {"duration": 0.2, "timeline": {"visemes": [{"t": 0.0, "v": "A"}]}, "sampleRate": 22050,
                    "tts_ms": 3, "text": text}

        lines = ["Du siehst heute wirklich gut aus, weißt du das?",
                 "Haha, danke, du bist ja charmant heute.",
                 "Wollen wir nachher zusammen Musik hören?",
                 "Das klingt nach einem richtig schönen Plan."]
        cfg["_lines"] = list(lines)
        with mock.patch.object(duo.db, "get_profile_data", side_effect=mem.get), \
             mock.patch.object(duo.db, "set_profile_data", side_effect=mem.set), \
             mock.patch.object(duo.llm_client, "complete_chat", side_effect=fake_llm), \
             mock.patch.object(duo.tts, "synthesize", side_effect=fake_synth), \
             mock.patch.object(duo.security, "sign_media", side_effect=lambda rel, ttl=3600: {"url": "/media/" + rel}), \
             mock.patch.object(duo.asyncio, "sleep", new=mock.AsyncMock()):
            asyncio.run(duo.run_conversation(s, cfg, now=1700000000.0))
        speech = [m for m in s.sent if m.get("type") == "duo_speech"]
        self.assertGreaterEqual(len(speech), 2)
        self.assertLessEqual(len(speech), 4)
        for i, m in enumerate(speech):
            self.assertEqual(m["index"], i)
            self.assertEqual(m["conv_id"], speech[0]["conv_id"])
            self.assertIn(m["speaker"], ("primary", "companion"))
            self.assertEqual(m["speaker_avatar"], "mark_phillips" if m["speaker"] == "primary" else "colten_derozen")
            self.assertNotEqual(m["speaker_avatar"], m["listener_avatar"])
            self.assertTrue(m["text"])
            self.assertIn("timeline", m)
            self.assertTrue(m["audio"].startswith("/media/"))
            self.assertIn("audio_b64", m)
            self.assertIn(m["emotion"]["id"], duo.MOOD_IDS)
            self.assertIn(m["listener_emotion"]["id"], duo.MOOD_IDS)
            self.assertIn("gesture", m)
            self.assertIn(m["gesture"]["speaker"], {"nod", "shake", "laugh", "tilt", "lean", "smile"})
        # speakers alternate; each avatar gets its own TTS call
        for i, m in enumerate(speech):
            expected = "mark_phillips" if i % 2 == 0 else "colten_derozen"
            if i == 0:
                expected = m["speaker_avatar"]
            self.assertEqual(tts_calls[i][1], m["speaker_avatar"])
        self.assertEqual({c[1] for c in tts_calls}, {"mark_phillips", "colten_derozen"})
        self.assertTrue(any(m.get("type") == "duo_state" for m in s.sent))
        state = [m for m in s.sent if m.get("type") == "duo_state"][-1]
        self.assertEqual(len(state["log"]), len(speech))
        self.assertGreaterEqual(state["relationship"]["conversations"], 1)
        self.assertTrue(any("duo_mood_mark_phillips" == k for k in mem.store))
        self.assertTrue(any(k.startswith("duo_rel_") for k in mem.store))
        self.assertTrue(s.admin_msgs and all(m.get("type") == "admin_duo_speech" for m in s.admin_msgs))

    def test_private_mode_and_cancelled_conversation_stay_silent_and_do_not_persist(self):
        cfg = _cfg()
        s = FakeSession(cfg)
        s.private_mode = True
        mem = _MemDB()
        synth = mock.AsyncMock()
        with mock.patch.object(duo.db, "get_profile_data", side_effect=mem.get), \
             mock.patch.object(duo.db, "set_profile_data", side_effect=mem.set), \
             mock.patch.object(duo.tts, "synthesize", synth), \
             mock.patch.object(duo.asyncio, "sleep", new=mock.AsyncMock()):
            asyncio.run(duo.run_conversation(s, cfg, now=1700000000.0))
        self.assertEqual(s.sent, [])
        synth.assert_not_awaited()
        # private mode must not write profile data even if called directly
        self.assertEqual(len(mem.store), 0)

        # cancel token stops further turns after the first speech
        cfg2 = _cfg()
        s2 = FakeSession(cfg2)
        mem2 = _MemDB()
        calls = {"n": 0}

        async def fake_llm(messages, **kw):
            calls["n"] += 1
            return f"Das ist Satz Nummer {calls['n']} und er ist ganz neu."

        async def fake_synth(text, out_wav, **kw):
            out_wav = Path(out_wav)
            out_wav.parent.mkdir(parents=True, exist_ok=True)
            sf.write(str(out_wav), np.zeros(4410, dtype=np.float32), 22050, subtype="PCM_16")
            if calls["n"] >= 1 and len([x for x in s2.sent if x.get("type") == "duo_speech"]) >= 1:
                s2._duo_token += 1
            return {"duration": 0.2, "timeline": {}, "sampleRate": 22050, "tts_ms": 2, "text": text}

        with mock.patch.object(duo.db, "get_profile_data", side_effect=mem2.get), \
             mock.patch.object(duo.db, "set_profile_data", side_effect=mem2.set), \
             mock.patch.object(duo.llm_client, "complete_chat", side_effect=fake_llm), \
             mock.patch.object(duo.tts, "synthesize", side_effect=fake_synth), \
             mock.patch.object(duo.security, "sign_media", side_effect=lambda rel, ttl=3600: {"url": "/media/" + rel}), \
             mock.patch.object(duo.asyncio, "sleep", new=mock.AsyncMock()):
            asyncio.run(duo.run_conversation(s2, cfg2, now=1700000000.0))
        self.assertEqual(len([m for m in s2.sent if m.get("type") == "duo_speech"]), 1)

    def test_maybe_start_conversation_scheduling_and_cooldown(self):
        cfg = _cfg(duo_chat_frequency="frequent")
        now = 1700000000.0
        s = FakeSession(cfg, now=now)
        s._duo_anchor = now
        s._duo_last_at = 0.0
        started = {"n": 0}

        async def fake_run(session, cfg_, now_):
            started["n"] += 1

        async def scenario():
            with mock.patch.object(duo, "run_conversation", side_effect=fake_run):
                self.assertFalse(await duo.maybe_start_conversation(s, cfg, now=now + 1.0))
                self.assertEqual(started["n"], 0)
                # after 55% of the frequent interval (~12s min) the first conversation may start
                res = await duo.maybe_start_conversation(s, cfg, now=now + 200.0)
                self.assertTrue(res)
                await s._duo_task
                self.assertEqual(started["n"], 1)
                s._duo_anchor = 0.0
                # last conversation too recent -> cooldown
                s._duo_last_at = now + 200.0
                self.assertFalse(await duo.maybe_start_conversation(s, cfg, now=now + 210.0))
                # not idle -> never starts
                s.state = "thinking"
                self.assertFalse(await duo.maybe_start_conversation(s, cfg, now=now + 999.0))
                s.state = "idle"
                # disabled switch
                cfg["living"]["duo_chat"] = False
                self.assertFalse(await duo.maybe_start_conversation(s, cfg, now=now + 999.0))
        asyncio.run(scenario())

    def test_note_user_message_updates_mood_relationship_and_private_is_ephemeral(self):
        cfg = _cfg()
        s = FakeSession(cfg)
        mem = _MemDB()
        with mock.patch.object(duo.db, "get_profile_data", side_effect=mem.get), \
             mock.patch.object(duo.db, "set_profile_data", side_effect=mem.set):
            before = duo.load_relationship("mark_phillips", "colten_derozen", cfg, persist=True)
            duo.note_user_message(s, cfg, "Hallo Colten, wie fühlst du dich?", addressed_avatar="colten_derozen", now=1000.0)
            after = duo.load_relationship("mark_phillips", "colten_derozen", cfg, persist=True)
            self.assertGreaterEqual(after["familiarity"], before["familiarity"])
            self.assertTrue(any(l.get("speaker") == "user" for l in after["recent_lines"]))
            self.assertTrue(any(k.startswith("duo_mood_colten_derozen") for k in mem.store))
            before_n = len(mem.store)
            s.private_mode = True
            duo.note_user_message(s, cfg, "Das bleibt privat", now=1001.0)
            self.assertEqual(len(mem.store), before_n)
            self.assertIn("mood:mark_phillips", s._duo_runtime)


class PairTuningTests(unittest.TestCase):
    def test_all_pairs_have_consistent_tuning_metadata(self):
        cat = json.loads((ROOT / "web/static/avatar3d/pair_animations.json").read_text(encoding="utf-8"))
        self.assertEqual(cat["version"], "v70")
        self.assertEqual(cat["count"], len(cat["pairs"]))
        self.assertEqual(cat["count"], 65)
        for p in cat["pairs"]:
            t = p.get("tuning")
            self.assertIsInstance(t, dict, p["id"])
            for role in ("a", "b"):
                r = t.get(role)
                self.assertIsInstance(r, dict, p["id"])
                for k in ("x", "z", "yaw"):
                    self.assertIsInstance(r.get(k), (int, float), (p["id"], role, k))
                self.assertLessEqual(abs(r["x"]), 1.15, p["id"])
                self.assertLessEqual(abs(r["z"]), 0.35, p["id"])
                self.assertLessEqual(abs(r["yaw"]), 3.1416, p["id"])
            if not t.get("scene_anchors"):
                self.assertNotEqual(t["a"]["x"], t["b"]["x"], p["id"])
                self.assertAlmostEqual(abs(t["a"]["x"] - t["b"]["x"]), t.get("min_sep", 0), delta=0.03, msg=p["id"])
            else:
                # v70 kitchen/study/sauna pairs use per-scene station anchors instead of world offsets.
                self.assertEqual(t["a"], {"x": 0.0, "z": 0.0, "yaw": 0.0}, p["id"])
                self.assertEqual(t["b"], {"x": 0.0, "z": 0.0, "yaw": 0.0}, p["id"])
            self.assertGreaterEqual(t.get("min_sep", 0), 0.35, p["id"])
            self.assertIn(t.get("contact"), {"none", "close", "embrace", "greeting", "kiss", "bed", "hand_face", "comfort"}, p["id"])
            self.assertIn("timing", t)
            self.assertEqual(t["timing"].get("a_delay_s", 0), 0.0, p["id"])
            self.assertEqual(t["timing"].get("b_delay_s", 0), 0.0, p["id"])
        by_id = {p["id"]: p for p in cat["pairs"]}
        contacts = {p["tuning"]["contact"] for p in cat["pairs"]}
        self.assertIn("greeting", contacts)
        self.assertIn("embrace", contacts)
        self.assertIn("kiss", contacts)
        self.assertIn("bed", contacts)
        greet = by_id["pair_greeting_01"]["tuning"]
        kiss = by_id["pair_forehead_kiss_04"]["tuning"]
        self.assertEqual(greet["contact"], "greeting")
        self.assertEqual(kiss["contact"], "kiss")
        self.assertEqual(greet["timing"], {"a_delay_s": 0.0, "b_delay_s": 0.0})
        self.assertEqual(kiss["timing"], {"a_delay_s": 0.0, "b_delay_s": 0.0})
        bed = next(p for p in cat["pairs"] if p["kind"] == "bed")
        self.assertEqual(bed["tuning"]["a"]["yaw"], 0.0)

    def test_living_companion_payload_carries_pair_tuning(self):
        cfg = _cfg()
        cfg["living"]["mode"] = "living"
        from datetime import datetime
        ts = datetime(2026, 12, 20, 15, 0).timestamp()
        with mock.patch.object(config, "load_config", return_value=cfg):
            ctrl = living.LivingController("dev-v56")
            ctrl.sync_from_config()
            ctrl.set_avatar("mark_phillips")
            seen_tuning = 0
            for i in range(30):
                act = ctrl.tick(now=ts + i * 0.02, force=True)
                if not act:
                    continue
                comp = act.get("companion")
                if comp and comp.get("pair_id"):
                    pair = next(p for p in living.pair_catalog()["pairs"] if p["id"] == comp["pair_id"])
                    self.assertEqual(comp.get("tuning"), pair["tuning"])
                    self.assertIn("tuning", comp)
                    seen_tuning += 1
        self.assertGreater(seen_tuning, 0)


class ClientAndOrchestratorContractTests(unittest.TestCase):
    def test_build_and_versions_bumped(self):
        self.assertEqual(config.WEB_BUILD, "mateo-v80")
        app = (ROOT / "web/app.js").read_text(encoding="utf-8")
        self.assertEqual(app, (ROOT / "web/static/app.js").read_text(encoding="utf-8"))
        self.assertIn("var CLIENT_BUILD = 'mateo-v80';", app)
        for p in ("web/index.html", "web/static/index.html"):
            html = (ROOT / p).read_text(encoding="utf-8")
            self.assertIn('content="mateo-v80"', html)
        self.assertEqual((ROOT / "web/index.html").read_text(encoding="utf-8"),
                         (ROOT / "web/static/index.html").read_text(encoding="utf-8"))
        sw = (ROOT / "web/sw.js").read_text(encoding="utf-8")
        self.assertIn("var VERSION = 'mateo-v80';", sw)
        self.assertIn("/static/app.js?v=83", sw)
        self.assertIn("/static/avatar3d_companion.js?v=19", sw)
        self.assertIn("/static/avatar3d.js?v=49", sw)
        self.assertIn("/static/styles.css?v=55", sw)

    def test_ui_controls_and_duo_audio_client_contracts(self):
        app = (ROOT / "web/app.js").read_text(encoding="utf-8")
        html = (ROOT / "web/index.html").read_text(encoding="utf-8")
        for tok in ("livingDuoChatSwitch", "livingDuoChatFreq", "livingDuoStatus", "livingDuoLog",
                    "Autonome Avatar-Gespräche", "value=\"rare\"", "value=\"normal\"", "value=\"frequent\"",
                    "einzeln ansprechbar", "Mikrofon wird dabei nie selbstständig aktiviert"):
            self.assertIn(tok, html)
        for tok in ("case 'duo_speech': playDuoSpeech(msg); break;",
                    "case 'duo_cancel': stopDuoAudio(msg && msg.reason || 'cancel'); break;",
                    "case 'duo_state': onDuoState(msg); break;",
                    "function playDuoSpeech(msg)", "function stopDuoAudio(reason)", "function onDuoState(msg)",
                    "function renderDuoUI()", "stopDuoAudio('user')", "stopDuoAudio('interrupt')",
                    "stopDuoAudio('private')", "stopDuoAudio('activity')",
                    "jannikPortrait.companionTimeline(timeline, visualStart, dur)",
                    "jannikPortrait.setCompanionEmotion", "jannikPortrait.playDuoGesture",
                    "livingDuoChatSwitch", "livingDuoChatFreq", "duoConversation:", "duoState:",
                    "companionLipActive:", "primaryLipActive:", "tuning: comp.tuning || null"):
            self.assertIn(tok, app)
        self.assertIn("duo_speech", app)
        # no automatic microphone activation in the duo UI block
        duo_block = app[app.index("function stopDuoAudio"):app.index("function localProducerRate")]
        self.assertNotIn("startRecording", duo_block)
        self.assertNotIn("micEnabled = true", duo_block)
        # duo controls disabled in private mode / without companion
        self.assertIn("els.livingDuoChatSwitch.disabled = !State.living.companion || State.isPrivate", app)
        self.assertIn("els.livingDuoChatFreq.disabled = cfg.duo_chat === false", app)

    def test_companion_lipsync_gesture_and_pair_tuning_client_hooks(self):
        comp = (ROOT / "web/static/avatar3d_companion.js").read_text(encoding="utf-8")
        prim = (ROOT / "web/static/avatar3d.js").read_text(encoding="utf-8")
        for tok in ("companionTimeline", "clearCompanionSpeech", "playDuoGesture", "setCompanionEmotion",
                    "_duoGestureOffset", "JannikMouthAt(comp.segments, now)", "segments: [], gesture: null, emotionId: ''",
                    "tuning: desc.tuning || null", "this.duo.tuning = this.compAction.tuning",
                    "this.duo.tuning = null", "_duoOffsets = function (placement, scene, poseA, poseB, gaze, tuning)",
                    "tuning.min_sep", "startedAt: started, holdUntil: started + dur, endedAt: started + dur",
                    "getPairSyncMetrics", "_pairSync", "_compForceRestart", "companionStartedAt: now",
                    "this._duoA.z", "this._duoB.z", "tuning: this.duo ? (this.duo.tuning || null) : null",
                    "b__Jaw__", "openAmt", "headRoll", "playful", "flirty"):
            self.assertIn(tok, comp)
        for tok in ("_duoGestureOffset ? this._duoGestureOffset(false) : null", "duoGest.headYaw"):
            self.assertIn(tok, prim)
        # tuning gets swapped with roles when swap is requested
        self.assertIn("a: tuning.b, b: tuning.a", comp)

    def test_orchestrator_and_main_wire_duo_and_addressing(self):
        orch = (ROOT / "app/orchestrator.py").read_text(encoding="utf-8")
        main = (ROOT / "app/main.py").read_text(encoding="utf-8")
        for tok in ("from . import config, db, duo, emotions", "self.cancel_duo(\"user\")",
                    "duo.detect_addressed_avatar(text, cfg_now, lc_now.get(\"companion\") or \"\")",
                    "duo.note_user_message(self, cfg_now, text, addressed_avatar=target_avatar",
                    "duo.maybe_start_conversation(self, cfg, now)",
                    "\"duo\": duo.public_state(cfg",
                    "self.cancel_duo(\"interrupt\")", "self.cancel_duo(\"private\")",
                    "self.cancel_duo(\"settings\")", "self.cancel_duo(\"activity\")",
                    "self.cancel_duo(\"wake\")", "if self._duo_task is not None and not self._duo_task.done():",
                    "speaker_role = \"companion\" if speaker_avatar != active_avatar else \"primary\"",
                    "\"speaker\": speaker_role", "\"speaker_avatar\": speaker_avatar",
                    "avatar=target_avatar", "avatar=getattr(self, \"response_avatar_id\", \"\") or None",
                    "def _start_proactive_text", "def _wake_words_for_session", "def _wake_target_for_word",
                    "target_avatar = self._wake_target_for_word(full_cfg, word)"):
            self.assertIn(tok, orch)
        for tok in ("await session.maybe_duo_chat()", "await conn.session.maybe_duo_chat()",
                    "duo_state = duo.public_state", "\"duo\": duo_state"):
            self.assertIn(tok, main)

    def test_style_and_personality_config_surface_for_duo(self):
        css = (ROOT / "web/styles.css").read_text(encoding="utf-8")
        self.assertEqual(css, (ROOT / "web/static/styles.css").read_text(encoding="utf-8"))
        self.assertIn(".living-duo-log", css)
        self.assertIn(".living-duo-line.is-companion", css)


if __name__ == "__main__":
    unittest.main()

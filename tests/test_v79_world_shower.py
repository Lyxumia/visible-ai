"""v79: authoritative world state, truthful answers, real shower emitter, calm camera, speech diagnostics."""
from __future__ import annotations

import asyncio
import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from app import orchestrator, world_state as ws

ROOT = Path(__file__).resolve().parent.parent


class WorldStateTruthTests(unittest.TestCase):
    def _fixture(self, *, companion=True, shower=True, next_phase="hygiene"):
        cfg = {
            "active_avatar": "jannik_schumann",
            "avatar_personas": {
                "jannik_schumann": {"name": "Jannik"},
                "johnny_schwarz": {"name": "Johnny"},
                "mateo_busch": {"name": "Mateo"},
            },
            "living": {"companion": "johnny_schwarz" if companion else "", "shared": True},
        }
        actors = {
            "primary": {"avatar": "jannik_schumann", "room": "bathroom",
                        "activity": "bad_shower", "activity_name": "Duschen", "status": "activity"},
            "companion": ({"avatar": "johnny_schwarz", "room": "kitchen",
                           "activity": "k70_cook_idle", "activity_name": "Kochen", "status": "activity"}
                          if companion else {"avatar": "", "room": "living", "status": "off"}),
        }
        apt = {"actors": actors, "history": {"jannik_schumann": {"activities": ["wake_up", "k70_breakfast"]}}}
        snap = {
            "current": {"id": "bad_shower", "name": "Duschen", "scene": "bathroom"},
            "companion_current": ({"id": "k70_cook_idle", "name": "Kochen", "scene": "kitchen"} if companion else None),
            "apartment": apt,
            "next": {"phase": next_phase, "label": "Hygiene & Anziehen"},
        }
        session = SimpleNamespace(
            living=SimpleNamespace(snapshot=lambda now=None: snap),
            client_context={"shower": "run" if shower else ""},
            response_avatar_id="jannik_schumann",
        )
        return session, cfg

    def test_world_state_is_built_from_actual_apartment_and_living_state(self):
        session, cfg = self._fixture()
        catalog = {
            "bad_shower": {"id": "bad_shower", "name": "Duschen", "category": "bad"},
            "k70_cook_idle": {"id": "k70_cook_idle", "name": "Kochen", "category": "kueche"},
        }
        with patch.object(ws.living_mod, "_public_catalog", return_value=catalog):
            world = ws.build_world_state(session, cfg, now=1760000000.0)
        names = [r["name"] for r in world["rooms"]]
        self.assertIn("Badezimmer", names)
        self.assertIn("Küche & Essbereich", names)
        self.assertNotIn("Balkon", names)
        self.assertEqual(world["own"]["avatar"], "jannik_schumann")
        self.assertEqual(world["own"]["room"], "bathroom")
        self.assertEqual(world["own"]["activity_name"], "Duschen")
        block = ws.prompt_block(world)
        for token in ("VERBINDLICHER WELTZUSTAND", "Jannik", "Badezimmer", "Duschen",
                      "Johnny", "Küche & Essbereich", "Kochen", "keine Balkone", "nichts erfinden"):
            self.assertIn(token, block)
        self.assertNotIn("Balkon ·", block)

    def test_answer_validator_rejects_balcony_and_wrong_activity(self):
        session, cfg = self._fixture()
        with patch.object(ws.living_mod, "_public_catalog", return_value={}):
            world = ws.build_world_state(session, cfg, now=1760000000.0)
        bad = ws.validate_answer("Ich habe gerade einen Kaffee auf dem Balkon getrunken.", "Was machst du gerade?", world)
        self.assertFalse(bad["ok"])
        self.assertTrue(any("balkon" in i for i in bad["issues"]))
        self.assertTrue(any("fehlt" in i for i in bad["issues"]))
        good = ws.validate_answer("Ich bin gerade unter der Dusche. Danach ziehe ich mich an.", "Was machst du gerade?", world)
        self.assertTrue(good["ok"], good["issues"])
        negated = ws.validate_answer("Wir haben keinen Balkon, ich bin unter der Dusche.", "Was machst du gerade?", world)
        self.assertTrue(negated["ok"], negated["issues"])
        fallback = ws.factual_answer("Was machst du gerade?", world)
        self.assertIn("unter der Dusche", fallback)
        self.assertIn("Danach ziehe ich mich an", fallback)

    def test_wrong_resident_answer_is_rejected_and_inactive_resident_not_invented(self):
        session, cfg = self._fixture(companion=False)
        with patch.object(ws.living_mod, "_public_catalog", return_value={}):
            world = ws.build_world_state(session, cfg, now=1760000000.0)
        check = ws.validate_answer("Johnny kocht gerade in der Küche.", "Was macht Johnny?", world)
        self.assertFalse(check["ok"])
        ans = ws.factual_answer("Was macht Johnny?", world)
        self.assertIn("nicht in der Wohnung", ans)
        self.assertNotIn("Küche", ans)

    def test_situational_answer_regenerates_once_then_falls_back(self):
        session, cfg = self._fixture()
        with patch.object(ws.living_mod, "_public_catalog", return_value={}):
            world = ws.build_world_state(session, cfg, now=1760000000.0)
        fake = SimpleNamespace(
            _build_messages=AsyncMock(return_value=[{"role": "user", "content": "Was machst du gerade?"}]),
            private_mode=False, response_lang="de",
        )
        with patch.object(orchestrator.llm_client, "complete_chat",
                          new=AsyncMock(side_effect=[
                              "Ich habe gerade einen Kaffee auf dem Balkon getrunken.",
                              "Ich bin gerade unter der Dusche.",
                          ])) as llm:
            answer = asyncio.run(orchestrator.Session._situational_answer(fake, "Was machst du gerade?", world, cfg, []))
        self.assertEqual(llm.await_count, 2)
        self.assertIn("unter der Dusche", answer)
        self.assertNotIn("Balkon", answer)
        with patch.object(orchestrator.llm_client, "complete_chat",
                          new=AsyncMock(side_effect=["Auf dem Balkon.", "Im Garten."])) as llm2:
            fallback = asyncio.run(orchestrator.Session._situational_answer(fake, "Was machst du gerade?", world, cfg, []))
        self.assertEqual(llm2.await_count, 2)
        self.assertIn("unter der Dusche", fallback)
        self.assertNotIn("Balkon", fallback)

    def test_shower_uses_real_head_transform_and_synced_particles(self):
        js = (ROOT / "web/static/avatar3d.js").read_text(encoding="utf-8")
        for token in ("this.showerHead = head", "ShowerHead", "_showerEmitterLocal",
                      "copy(g.matrixWorld).invert().multiply(head.matrixWorld)",
                      "e.center.set(0, -0.022, 0).applyMatrix4(e.m)",
                      "e.dir.set(0, -1, 0).transformDirection(e.m)",
                      "_seedShowerWater", "startShower = function", "this._seedShowerWater();",
                      "_fitShowerBeam", "CylinderGeometry(.092, .255, 1",
                      "arr[i + 1] <= 0.072", "radial > 0.56"):
            self.assertIn(token, js, token)
        # No legacy mid-air emitter below the shower head.
        self.assertNotIn("arr[i] = 1.54 + Math.random()", js)
        self.assertNotIn("pos[i * 3 + 1] = Math.random() * 1.62", js)
        # Head points into the shower interior (towards +Z), not into the wall.
        self.assertIn("head.rotation.x = -.16", js)

    def test_camera_deadband_and_occlusion_hysteresis(self):
        apt = (ROOT / "web/static/avatar3d_apartment.js").read_text(encoding="utf-8")
        for token in ("rawWant = this._aptDesiredCamera()", "_aptWantCache",
                      "cp < 0.045", "ct < 0.038", "cFov < 0.45",
                      "var posRate = want.walking ? 10.0", "var tgtRate = want.walking ? 13.0",
                      "_aptConcealBlockers(hidden, 650, now)", "sustainMs", "__aptCamHiddenAt",
                      "companion's real room stays rendered"):
            self.assertIn(token, apt, token)

    def test_speech_diagnostics_and_duplicate_chunk_guard(self):
        app = (ROOT / "web/app.js").read_text(encoding="utf-8")
        for token in ("speechDiagnostics", "__mateoSpeechDiag", "seenChunks",
                      "T.underruns++", "T.rebuffers++", "speech: speechDiagnostics()"):
            self.assertIn(token, app, token)
        self.assertEqual(app, (ROOT / "web/static/app.js").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()

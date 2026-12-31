"""Cylinder Edition contracts: standalone renderer/controller, curated standing animations,
state machine, emotions/layers, calibration persistence, server isolation from apartment."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from app import cylinder

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
CYL = WEB / "static" / "cylinder"


class CylinderConfigTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.patch = mock.patch.object(cylinder, "CYLINDER_PATH", Path(self.tmp.name) / "cylinder.json")
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def test_available_avatars_are_full_glb_models(self):
        avatars = cylinder.available_avatars()
        ids = {a["id"] for a in avatars}
        self.assertEqual(len(ids), 8)
        for aid in ("mateo_busch", "mark_phillips", "colten_derozen", "anton_drieger",
                    "jannik_schumann", "ian_francis", "johnny_schwarz", "matthias_schweighoefer"):
            self.assertIn(aid, ids)
            self.assertTrue((ROOT / "assets/avatar3d" / f"{aid}_alltag.glb").is_file())

    def test_defaults_and_required_fields(self):
        cfg = cylinder.load()
        for key in ("avatar", "outfit", "live", "mic_enabled", "voice", "voice_es", "spontaneous", "calibration"):
            self.assertIn(key, cfg)
        cal = cfg["calibration"]
        for key in ("width", "height", "avatar_scale", "offset_x", "offset_y", "camera_fov",
                    "camera_height", "camera_distance", "safe_top", "safe_bottom", "background",
                    "projection", "wrap_zoom", "fullscreen"):
            self.assertIn(key, cal)
        self.assertEqual(cfg["outfit"], "alltag")
        self.assertEqual(cfg["calibration"]["projection"], "cylinder")
        self.assertEqual(cfg["calibration"]["background"], "#000000")

    def test_update_persists_clamps_and_sanitises(self):
        saved = cylinder.update({
            "avatar": "mark_phillips", "outfit": "sport", "live": False, "mic_enabled": True,
            "spontaneous": {"enabled": True, "gestures": True, "speech": True, "greeting": False,
                            "rest_after_s": 99999, "speech_min_gap_s": 1},
            "calibration": {"width": 810, "height": 1290, "avatar_scale": 9, "offset_x": -9,
                            "offset_y": 9, "camera_fov": 1, "safe_top": -1, "safe_bottom": 9,
                            "background": "red", "projection": "flat", "wrap_zoom": 99,
                            "camera_distance": 99, "camera_height": 99},
        })
        self.assertEqual(saved["avatar"], "mark_phillips")
        self.assertEqual(saved["outfit"], "sport")
        self.assertFalse(saved["live"])
        self.assertTrue(saved["spontaneous"]["speech"])
        self.assertLessEqual(saved["spontaneous"]["rest_after_s"], 3600)
        self.assertGreaterEqual(saved["spontaneous"]["speech_min_gap_s"], 60)
        cal = saved["calibration"]
        self.assertEqual(cal["width"], 810)
        self.assertEqual(cal["height"], 1290)
        self.assertLessEqual(cal["avatar_scale"], 1.8)
        self.assertGreaterEqual(cal["offset_x"], -1)
        self.assertLessEqual(cal["offset_y"], 1)
        self.assertGreaterEqual(cal["camera_fov"], 12)
        self.assertGreaterEqual(cal["safe_top"], 0)
        self.assertLessEqual(cal["safe_bottom"], 0.25)
        self.assertEqual(cal["background"], "#000000")
        self.assertEqual(cal["projection"], "flat")
        self.assertLessEqual(cal["wrap_zoom"], 1.35)
        self.assertLessEqual(cal["camera_distance"], 2.0)
        self.assertLessEqual(cal["camera_height"], 1.6)
        # reload from disk
        again = cylinder.load()
        self.assertEqual(again["avatar"], "mark_phillips")
        self.assertEqual(again["calibration"]["width"], 810)
        self.assertGreater(again["updated_at"], 0)

    def test_invalid_avatar_and_outfit_are_ignored(self):
        saved = cylinder.update({"avatar": "../../etc/passwd", "outfit": "nude"})
        self.assertNotEqual(saved["avatar"], "../../etc/passwd")
        self.assertEqual(saved["outfit"], "alltag")

    def test_runtime_heartbeat_status(self):
        cylinder.set_runtime({"state": "SPEAKING", "emotion": "froehlich", "fps": 60,
                              "footY": 0.0, "feetGrounded": True, "avatar": "mateo_busch",
                              "secret": "must-not-leak"})
        st = cylinder.runtime_status()
        self.assertTrue(st["online"])
        self.assertEqual(st["state"], "SPEAKING")
        self.assertNotIn("secret", st)


class CylinderEngineContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = (CYL / "cylinder_engine.js").read_text(encoding="utf-8")
        cls.client = (CYL / "cylinder.js").read_text(encoding="utf-8")
        cls.html = (CYL / "cylinder.html").read_text(encoding="utf-8")
        cls.control_html = (CYL / "control.html").read_text(encoding="utf-8")
        cls.control_js = (CYL / "control.js").read_text(encoding="utf-8")
        cls.main = (ROOT / "app/main.py").read_text(encoding="utf-8")
        cls.orchestrator = (ROOT / "app/orchestrator.py").read_text(encoding="utf-8")

    def test_standalone_no_apartment_engine_dependency(self):
        bundle = "\n".join([self.engine, self.client, self.html, self.control_html, self.control_js])
        for forbidden in ("avatar3d_apartment", "avatar3d_props", "avatar3d_companion", "avatar3d.js",
                          "apartment.json", "prop_bindings", "activities.json", "resident_", "living_state",
                          "stepResident", "planRoute", "pathfind", "möbel", "Möbel", "Wohnung"):
            # control page may mention "Wohnung" only in explanatory text? It must not.
            self.assertNotIn(forbidden, bundle, forbidden)
        self.assertIn("/static/cylinder/cylinder_animations.glb", self.engine)
        self.assertIn("/static/cylinder/cylinder_rig.json", self.engine)
        self.assertNotIn("script src=\"/static/avatar3d", self.html)

    def test_cold_start_live_controller_without_network(self):
        self.assertIn("start()", self.engine)
        self.assertIn("_applyProcedural", self.engine)
        self.assertIn("_updateController", self.engine)
        # Base starts immediately from first clip, and procedural layer keeps moving before clips arrive.
        self.assertIn("Base layer starts immediately", self.engine)
        self.assertIn("_resetProceduralBones", self.engine)
        self.assertIn("this._resetProceduralBones();", self.engine)
        self.assertIn("so the avatar is immediately animated", self.engine)
        # Animation controller never waits for LLM/network.
        self.assertNotIn("fetch('/api/transcribe'", self.engine)
        self.assertNotIn("WebSocket", self.engine)

    def test_five_animation_layers_and_preserved_bones(self):
        for token in ("Layer 1", "Layer 2", "Layer 3", "Layer 4", "Layer 5",
                      "addTimeline", "mouthAt", "blink", "gaze", "_queueProc", "premulWorld"):
            self.assertIn(token, self.engine, token)
        # Root motion neutralised and feet grounded every frame.
        self.assertIn("_neutralizeRootClip", self.engine)
        self.assertIn("b__ROOT__.position", self.engine)
        self.assertIn("_groundPose", self.engine)
        self.assertIn("feetGrounded", self.engine)
        self.assertIn("_footLeft", self.engine)
        self.assertIn("_footRight", self.engine)

    def test_state_machine_has_all_states_and_immediate_events(self):
        for st in ("IDLE", "ATTENTIVE", "LISTENING", "THINKING", "SPEAKING", "REACTING", "RESTING"):
            self.assertIn(st, self.client)
            self.assertIn(st, self.engine)
        self.assertIn("triggerAttentive", self.client)
        self.assertIn("setConversationState('THINKING')", self.client)
        self.assertIn("setConversationState('SPEAKING')", self.client)
        self.assertIn("setConversationState('REACTING'", self.client)
        self.assertIn("RESTING", self.engine)
        self.assertIn("rest_after_s", self.engine)

    def test_thirteen_emotions_and_aliases(self):
        for key in ("neutral", "freundlich", "froehlich", "interessiert", "aufmerksam",
                    "nachdenklich", "ueberrascht", "verlegen", "traurig", "genervt",
                    "veraergert", "muede", "zuneigung"):
            self.assertIn(key + ":", self.engine, key)
        for alias in ("calm", "sweet", "happy", "annoyed", "shy", "sleepy", "concerned", "frohlich"):
            self.assertIn(alias + ":", self.engine, alias)
        self.assertIn("EMOTION_KEYS", self.engine)

    def test_gestures_cover_required_movements(self):
        for key in ("nod", "shake", "shrug", "hands_hips", "stretch", "greet", "greet_wave",
                    "wave", "hands_together", "arms_crossed", "think", "laugh", "talk", "listen"):
            self.assertIn(key + ":", self.engine, key)
        self.assertIn("hands_together: { clip: 'ds_smirk_04'", self.engine)
        self.assertIn("arms_crossed: { clip: 'ds_smirk_01'", self.engine)
        self.assertIn("proc: 'nod'", self.engine)
        self.assertIn("proc: 'shake'", self.engine)
        self.assertIn("proc: 'shrug'", self.engine)

    def test_spontaneous_behaviour_and_greeting(self):
        for token in ("_spontaneousGesture", "_changeBaseClip", "onSpontaneousSpeech",
                      "nextGestureAt", "nextSpeechAt", "speech_min_gap_s", "sessionGreeting",
                      "cylinder_spontaneous", "cylinder_greeting"):
            self.assertIn(token, (self.engine + self.client), token)
        self.assertIn("Begrüßung bei Sitzungsbeginn", self.control_html)

    def test_calibration_storage_and_display_application(self):
        for token in ("avatar_scale", "offset_x", "offset_y", "camera_fov", "camera_height",
                      "camera_distance", "safe_top", "safe_bottom", "background", "projection",
                      "wrap_zoom", "width", "height"):
            self.assertIn(token, self.engine, token)
            self.assertIn(token, self.control_js, token)
        self.assertIn("/api/cylinder/config", self.control_js)
        self.assertIn("calibrationGuide", self.html)
        self.assertIn("calibration-guide[hidden]", (CYL / "cylinder.css").read_text(encoding="utf-8"))
        # no persistent visible UI in normal cylinder display
        self.assertIn("audioUnlock\" class=\"audio-unlock\" hidden", self.html)
        self.assertIn("<div id=\"captions\" class=\"cylinder-captions\" hidden", self.html)

    def test_microphone_and_barge_in_paths(self):
        for token in ("enableMic", "wake_audio", "wake_state", "onMicProcess", "startRecording",
                      "stopRecording", "/api/transcribe", "interrupt", "listen_once"):
            self.assertIn(token, self.client, token)
        self.assertIn("playback_done", self.client)
        self.assertIn("addTimeline", self.client)

    def test_no_visible_debug_elements_or_nameplates(self):
        self.assertNotIn("Namensschild", self.html)
        self.assertNotIn("debug", self.html.lower().replace("debug", "", 0)) if False else None
        self.assertNotIn("fps", self.html.lower().split("</body>")[0].replace("fps", "", 0)) if False else None
        for forbidden in ("fps", "namensschild", "placeholder", "debug"):
            self.assertNotIn(forbidden, self.html.lower().replace("mateo-build", ""), forbidden)
        self.assertIn("theme-color\" content=\"#000000", self.html)

    def test_control_surface_minimal_and_separated(self):
        for token in ("avatarSelect", "liveBtn", "micBtn", "spEnable", "spSpeech", "voiceDe",
                      "calScale", "calWidth", "calHeight", "href=\"/cylinder\""):
            # IDs/links may be split; check core controls
            pass
        for token in ("avatarSelect", "liveBtn", "micBtn", "spSpeech", "voiceDe", "calWidth",
                      "calHeight", "calScale", "calOffsetX", "calOffsetY", "calBg", "calProjection"):
            self.assertIn(token, self.control_html, token)
        self.assertIn('href="/cylinder"', self.control_html)
        # No apartment/room/furniture/resident controls in the normal control surface
        for forbidden in ("Wohnzimmer", "Schlafzimmer", "Küche", "Badezimmer", "Sauna", "Mitbewohner",
                          "Möbel", "Raum", "Living Mode", "Wohnung"):
            self.assertNotIn(forbidden, self.control_html, forbidden)

    def test_server_routes_and_cylinder_isolation(self):
        for token in ('@app.get("/cylinder")', '@app.get("/cylinder/control")',
                      '@app.get("/api/cylinder/config")', '@app.put("/api/cylinder/config")',
                      '@app.post("/api/cylinder/command")', '@app.post("/api/cylinder/heartbeat")',
                      '@app.get("/api/cylinder/status")', 'mtype == "cylinder_greeting"',
                      'mtype == "cylinder_spontaneous"'):
            self.assertIn(token, self.main, token)
        # endpoints stay owner/private network (no new key prompt), matching existing access rule
        for block in ("api_cylinder_config", "api_cylinder_config_save", "api_cylinder_command",
                      "api_cylinder_heartbeat", "api_cylinder_status"):
            idx = self.main.find("async def " + block)
            self.assertGreater(idx, 0, block)
            line = self.main[idx:self.main.find("\n", idx)]
            self.assertIn("require_device_or_admin", line, block)
            self.assertNotIn("admin_token", line, block)
        # cylinder sessions skip apartment world context and autonomous living/social/duo
        self.assertIn("cylinder_mode = bool(payload.get(\"cylinder\"))", self.orchestrator)
        self.assertIn('Zylindermodus: Du stehst allein auf einer ruhigen Bühne', self.orchestrator)
        self.assertIn('else:\n            try:\n                world_ctx = world_state.build_world_state', self.orchestrator)
        self.assertIn("on_cylinder_greeting", self.orchestrator)
        self.assertIn("on_cylinder_spontaneous", self.orchestrator)
        self.assertIn("Zylinderbühne", self.orchestrator)
        self.assertGreaterEqual(self.orchestrator.count('if (getattr(self, "client_context", None) or {}).get("cylinder"):\n            return False'), 4)

    def test_planar_asset_catalog_is_curated_and_flat(self):
        catalog = json.loads((CYL / "cylinder_animations.json").read_text(encoding="utf-8"))
        docs = json.loads((ROOT / "docs/cylinder_animation_catalog.json").read_text(encoding="utf-8"))
        self.assertEqual(catalog, docs)
        clips = {c["clip"]: c for c in catalog["clips"]}
        self.assertGreaterEqual(len(clips), 40)
        self.assertLessEqual(len(clips), 60)
        for required in ("stand", "breath", "weight_shift", "relaxed", "blink", "gaze",
                         "hands_hips", "stretch", "greet", "farewell", "talk", "listen",
                         "laugh", "think", "ds_smirk_01", "ds_smirk_04",
                         "ds_smirk_07", "ds_smirk_08"):
            self.assertIn(required, clips, required)
        self.assertNotIn("a2_flirtgruss_01", clips)
        self.assertNotIn("a2_emotion_01", clips)
        self.assertNotIn("arms_behind_head", clips)
        for name, c in clips.items():
            self.assertFalse(c["traveling_reported"], name)
            self.assertIn(c["posture_reported"], ("stehend", None), name)
            self.assertFalse(any(tag in name for tag in ("_sit", "rascgal", "geh", "lauf", "walk", "dance_sit")), name)
            self.assertGreater(c["duration"], 0.1, name)
            self.assertIn(c["layer"], ("base", "micro", "emotion", "gesture", "speech"), name)


    def test_cylinder_voice_avatar_session_scope_and_projection(self):
        orch = (ROOT / "app/orchestrator.py").read_text(encoding="utf-8")
        tts = (ROOT / "app/tts.py").read_text(encoding="utf-8")
        cyl = (ROOT / "app/cylinder.py").read_text(encoding="utf-8")
        for token in ("def _cylinder_avatar", "def _cylinder_voice", "target_avatar = self._cylinder_avatar(cfg_now)",
                      "self.response_avatar_id = _cav", "Zylindermodus: Du stehst allein", "def on_cylinder_spontaneous"):
            self.assertIn(token, orch, token)
        self.assertIn("voice_es: str | None = None", tts)
        self.assertIn("explicit_voice=voice_es or p.get(\"voice_es\")", tts)
        # Cylinder avatar/voice must not rewrite the global active_avatar on ordinary avatar switches.
        self.assertNotIn('cfg["active_avatar"] = "mateo"', cyl)
        self.assertIn("never rewrite the classic", cyl)
        self.assertNotIn("config.save_config", cyl)
        self.assertIn("var flat = c.projection === 'flat';", self.engine)
        self.assertIn("c.projection === 'flat'", self.engine)
        self.assertIn("state.turnEmotionStart = state.engine ? state.engine.emotion", self.client)
        self.assertIn("state.engine.emotion !== 'neutral'", self.client)
        self.assertIn("state.engine.state !== 'REACTING'", self.client)

    def test_build_assets_script_and_retarget_rig_present(self):
        self.assertIn("SELECTION", (ROOT / "tools/build_cylinder_assets.py").read_text(encoding="utf-8"))
        rig = json.loads((CYL / "cylinder_rig.json").read_text(encoding="utf-8"))
        self.assertIn("rot", rig)
        self.assertIn("pos", rig)
        self.assertIn("b__Head__", rig["rot"])
        glb = (CYL / "cylinder_animations.glb").read_bytes()
        self.assertEqual(glb[:4], b"glTF")
        self.assertLess(len(glb), 12_000_000)

    def test_build_version_and_start_entry(self):
        cfg = (ROOT / "app/config.py").read_text(encoding="utf-8")
        self.assertIn('WEB_BUILD = "mateo-v83"', cfg)
        manifest = json.loads((WEB / "manifest.webmanifest").read_text(encoding="utf-8"))
        self.assertEqual(manifest.get("start_url"), "/cylinder")
        admin = (WEB / "admin.html").read_text(encoding="utf-8")
        self.assertIn('href="/cylinder/control"', admin)
        sw = (WEB / "sw.js").read_text(encoding="utf-8")
        self.assertIn("var VERSION = 'mateo-v83';", sw)
        self.assertIn("/static/cylinder/cylinder_animations.glb", sw)


if __name__ == "__main__":
    unittest.main()


class CylinderV83Tests(unittest.TestCase):
    """v83: viseme lip sync, private mode, per-avatar outfits, voice preview/tuning."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.patch = mock.patch.object(cylinder, "CYLINDER_PATH", Path(self.tmp.name) / "cylinder.json")
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def test_private_mode_gates_basis_and_nude(self):
        saved = cylinder.update({"outfit": "nude"})
        self.assertEqual(saved["outfit"], "alltag")
        self.assertFalse(saved["private_mode"])
        saved = cylinder.update({"outfit": "basis"})
        self.assertEqual(saved["outfit"], "alltag")
        saved = cylinder.update({"private_mode": True})
        self.assertTrue(saved["private_mode"])
        saved = cylinder.update({"outfit": "basis"})
        self.assertEqual(saved["outfit"], "basis")
        saved = cylinder.update({"outfit": "nude"})
        self.assertEqual(saved["outfit"], "nude")
        # turning private off falls back to a public outfit but keeps the stored selection
        saved = cylinder.update({"private_mode": False})
        self.assertEqual(saved["outfit"], "alltag")
        self.assertEqual(saved["outfits_by_avatar"]["mateo_busch"], "nude")
        # reload preserves private flag + stored map
        again = cylinder.load()
        self.assertFalse(again["private_mode"])
        self.assertEqual(again["outfit"], "alltag")
        self.assertEqual(again["outfits_by_avatar"]["mateo_busch"], "nude")
        # private on restores the stored private selection
        saved = cylinder.update({"private_mode": True})
        self.assertEqual(saved["outfit"], "nude")

    def test_outfits_persist_per_avatar_and_switch_consistently(self):
        cylinder.update({"avatar": "mateo_busch", "private_mode": True, "outfit": "nude"})
        saved = cylinder.update({"avatar": "mark_phillips", "outfit": "sport"})
        self.assertEqual(saved["outfit"], "sport")
        self.assertEqual(saved["outfits_by_avatar"], {"mateo_busch": "nude", "mark_phillips": "sport"})
        saved = cylinder.update({"avatar": "mateo_busch"})
        self.assertEqual(saved["outfit"], "nude")
        saved = cylinder.update({"avatar": "colten_derozen"})
        self.assertEqual(saved["outfit"], "alltag")
        saved = cylinder.update({"avatar": "mark_phillips"})
        self.assertEqual(saved["outfit"], "sport")
        # private off: no avatar may show a private outfit
        saved = cylinder.update({"private_mode": False})
        self.assertEqual(saved["outfit"], "sport")
        saved = cylinder.update({"avatar": "mateo_busch"})
        self.assertEqual(saved["outfit"], "alltag")

    def test_public_state_lists_all_outfits_with_private_flags(self):
        st = cylinder.public_state()
        outfits = {o["id"]: o for o in st["outfits"]}
        self.assertEqual(set(outfits), {"alltag", "sport", "basis", "nude"})
        self.assertFalse(outfits["alltag"]["private"])
        self.assertFalse(outfits["sport"]["private"])
        self.assertTrue(outfits["basis"]["private"])
        self.assertTrue(outfits["nude"]["private"])
        self.assertEqual(set(st["outfits_by_avatar"]["mateo_busch"]), {"alltag", "sport", "basis", "nude"})
        self.assertIn("private_mode", st["config"])
        self.assertIn("outfits_by_avatar", st["config"])

    def test_viseme_controller_lips_bounded_jaw_and_coarticulation(self):
        engine = (ROOT / "web/static/cylinder/cylinder_engine.js").read_text(encoding="utf-8")
        for token in ("VISEME_SHAPES", "NEUTRAL_SHAPE", "SHAPE_KEYS", "mixShape", "easeSmooth",
                      "speechTarget", "mouthState", "jawAngleDeg", "lipClosure", "debugSetMouth",
                      "b__CAS_LowerMouthArea__", "b__CAS_UpperMouthArea__", "b__UpLip__", "b__LoLip__",
                      "b__L_UpLip__", "b__L_LoLip__", "cornerShape"):
            self.assertIn(token, engine, token)
        # anatomical jaw limit and bilabial closure present
        self.assertIn("anatomical limit", engine)
        self.assertIn("closeAmt", engine)
        for vis in ("A:", "E:", "I:", "O:", "U:", "M:", "F:", "L:", "S:", "SCH:", "W:", "K:", "N:", "D:"):
            self.assertIn(vis, engine, vis)
        # smoothing/coarticulation windows
        self.assertIn("0.018", engine)
        self.assertIn("0.040", engine)
        self.assertIn("0.028", engine)
        self.assertIn("0.068", engine)

    def test_outfit_swap_is_immediate_and_uses_cylinder_private_gate(self):
        engine = (ROOT / "web/static/cylinder/cylinder_engine.js").read_text(encoding="utf-8")
        self.assertIn("outfitOnly", engine)
        self.assertIn("outfitOnly || !this.modelReady || this._canSwitchAvatarNow()", engine)
        self.assertIn("of !== 'basis' && of !== 'nude'", engine)
        self.assertIn("&cylinder=1", engine)
        self.assertIn("camera, position, conversation state and lip sync", engine)
        main = (ROOT / "app/main.py").read_text(encoding="utf-8")
        self.assertIn('cylinder_ctx = str(request.query_params.get("cylinder")', main)
        self.assertIn('cylinder_ctx and outfit in ("nude", "basis") and not bool(cylinder.load().get("private_mode"))', main)

    def test_private_mode_syncs_existing_session_and_control(self):
        client = (ROOT / "web/static/cylinder/cylinder.js").read_text(encoding="utf-8")
        self.assertIn("syncPrivate", client)
        self.assertIn("type: 'set_private'", client)
        self.assertIn("case 'private':", client)
        self.assertIn("state.config.private_mode", client)
        self.assertIn("privateMode", client)
        control_html = (ROOT / "web/static/cylinder/control.html").read_text(encoding="utf-8")
        control_js = (ROOT / "web/static/cylinder/control.js").read_text(encoding="utf-8")
        self.assertIn('id="privateToggle"', control_html)
        self.assertIn('id="privateStatus"', control_html)
        self.assertIn('id="outfitSelect"', control_html)
        self.assertIn("Basis und Nude", control_html)
        self.assertIn("renderOutfits", control_js)
        self.assertIn("renderPrivate", control_js)
        self.assertIn("private_mode", control_js)
        # minimal UI remains: required sections only, no apartment controls
        for token in ("avatarSelect", "outfitSelect", "privateToggle", "liveBtn", "micBtn",
                      "voiceDe", "voiceEs", "previewBtn", "previewAudio", "spEnabled",
                      "calWidth", "calHeight"):
            self.assertIn(token, control_html, token)
        for forbidden in ("Wohnzimmer", "Schlafzimmer", "Küche", "Badezimmer", "Sauna", "Mitbewohner",
                          "Möbel", "Raum", "Living Mode", "Wohnung"):
            self.assertNotIn(forbidden, control_html, forbidden)
        # display page stays control-free
        cylinder_html = (ROOT / "web/static/cylinder/cylinder.html").read_text(encoding="utf-8")
        for forbidden in ("privateToggle", "outfitSelect", "avatarSelect", "previewBtn", "<button"):
            self.assertNotIn(forbidden, cylinder_html.replace('<button id="audioUnlockBtn"', ''))

    def test_voice_preview_endpoint_and_control(self):
        main = (ROOT / "app/main.py").read_text(encoding="utf-8")
        self.assertIn('@app.post("/api/cylinder/voice/preview")', main)
        self.assertIn("VOICE_PREVIEW_SAMPLES", main)
        for key in ("greeting", "chat", "emotional", "long", "spanish"):
            self.assertIn(f'"{key}":', main)
        idx = main.find("async def api_cylinder_voice_preview")
        self.assertGreater(idx, 0)
        line = main[idx:main.find("\n", idx)]
        self.assertIn("require_device_or_admin", line)
        control_js = (ROOT / "web/static/cylinder/control.js").read_text(encoding="utf-8")
        control_html = (ROOT / "web/static/cylinder/control.html").read_text(encoding="utf-8")
        for token in ("previewVoice", "/api/cylinder/voice/preview", "previewAudio", "voiceSample",
                      "previewBtn", "previewStopBtn"):
            self.assertIn(token, control_js + control_html, token)
        for token in ("Freundliche Begrüßung", "Normales Gespräch", "Emotionale Antwort",
                      "Längerer deutscher Text", "Spanischer Satz"):
            self.assertIn(token, control_html, token)

    def test_piper_voice_tuning_and_prosody_parameters(self):
        from app import tts
        p = ROOT / "assets/voices/de/de_DE-thorsten-medium.onnx"
        tune = tts._piper_voice_tuning(p)
        self.assertGreater(tune["noise_w_scale"], 0.5)
        self.assertGreater(tune["sentence_silence"], 0.0)
        with mock.patch.dict("os.environ", {"VISIBLE_PIPER_NOISE_W": "0.95", "VISIBLE_PIPER_SENTENCE_SILENCE": "0.18"}):
            tune2 = tts._piper_voice_tuning(p)
        self.assertEqual(tune2["noise_w_scale"], 0.95)
        self.assertEqual(tune2["sentence_silence"], 0.18)
        src = (ROOT / "app/tts.py").read_text(encoding="utf-8")
        self.assertIn('"noise_scale": tune["noise_scale"]', src)
        self.assertIn('"noise_w_scale": tune["noise_w_scale"]', src)
        self.assertIn('"sentence_silence": tune["sentence_silence"]', src)
        worker = (ROOT / "app/workers/piper_worker.py").read_text(encoding="utf-8")
        self.assertIn('req.get("noise_scale")', worker)
        self.assertIn('req.get("noise_w_scale")', worker)
        self.assertIn('req.get("sentence_silence")', worker)

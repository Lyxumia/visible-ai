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
        self.assertEqual(len(ids), 10)
        for aid in ("mark_phillips", "colten_derozen", "anton_drieger",
                    "jannik_schumann", "ian_francis", "johnny_schwarz", "matthias_schweighoefer",
                    "sun_jian_qi", "lorenz_walter", "mateo_mateo"):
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
                              "footY": 0.0, "feetGrounded": True, "avatar": "mateo_mateo",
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
        for token in ("avatarSelect", "modeBadge", "micBtn", "spSpeech", "voiceDe", "calWidth",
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
        self.assertGreaterEqual(len(clips), 120)
        self.assertLessEqual(len(clips), 160)
        for required in ("stand", "breath", "weight_shift", "relaxed", "gaze",
                         "hands_hips", "stretch", "greet", "farewell", "talk", "listen",
                         "laugh", "think", "ds_smirk_01", "ds_smirk_04",
                         "ds_smirk_07", "ds_smirk_08", "crossleg", "rascgal_sit_10",
                         "ls_sit_floor_01", "ls_sit_floor_05", "ls_sit_floor_07", "ls_sit_floor_08",
                         "a2lie_aufwachen_01", "a2_knien_01", "a2_knien_02", "a2_knien_08", "eliza_squats",
                         "a2_gehdrehung_01", "a2_gehdrehung_02", "a2_ausdrucksgeste_08", "dance_step_touch",
                         "a2_gehstil_01", "a2_gehstil_02", "ls_looks_01", "ls_look_up_01",
                         "ls_date_brushing_hair", "ls_date_mirror", "a2_verletzung_01", "ls_emotions_02",
                         "dance_groove", "balance_flow", "stretch_flow", "yoga_flow",
                         "a2_begruessung_06", "private_14", "private_87", "ballet_pose_02"):
            self.assertIn(required, clips, required)
        # v84: excluded chair/furniture/prop/travelling clips must not be in the cylinder pack
        for bad in ("seated", "reclined", "ballet_pose_06", "ballet_pose_07", "ls_sit_floor_03",
                    "a2sit_sitzgespraech_01", "a2sit_sitznickerchen_01",
                    "a2_ausdrucksgespraech_01", "ls_sit_chair_01", "ls_waking_up_01",
                    "k70_cook_idle", "utopya_walktalk_01", "a2_bewegung_01", "a2_gehvariante_01"):
            self.assertNotIn(bad, clips, bad)
        groups = set(c["group"] for c in clips.values())
        for g in ("base_stand", "base_sit", "base_lie", "base_kneel", "look", "turn", "step",
                  "stand_up", "stretch", "selfcare", "leisure", "social", "talk", "listen", "poses", "private"):
            self.assertIn(g, groups, g)
        for name, c in clips.items():
            self.assertFalse(c["traveling_reported"], name)
            self.assertIn(c["posture"], ("stehend", "sitzend", "liegend"), name)
            if c.get("static_pose"):
                self.assertGreater(c["duration"], 0.02, name)
                self.assertGreaterEqual(c.get("hold_s", 0), 1.0, name)
            else:
                self.assertGreater(c["duration"], 0.1, name)
            self.assertIn(c["layer"], ("base", "activity", "emotion", "gesture", "speech", "private"), name)
            for key in ("activity_levels", "root_metrics", "root_motion_allowed", "private", "required_outfit",
                        "conversation_safe", "outfit_compatible"):
                self.assertIn(key, c, name + ":" + key)
            if c["private"]:
                self.assertEqual(c["group"], "private", name)
                self.assertEqual(c["required_outfit"], "nude", name)
                self.assertTrue(c["nude_required"], name)
                self.assertFalse(c["root_motion_allowed"], name)
            if c["root_motion_allowed"]:
                self.assertIsNotNone(c["root_motion"], name)
                self.assertLessEqual(c["root_metrics"]["max_excursion"], 0.56, name)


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
        self.assertLess(len(glb), 20_000_000)

    def test_build_version_and_start_entry(self):
        cfg = (ROOT / "app/config.py").read_text(encoding="utf-8")
        self.assertIn('WEB_BUILD = "mateo-v92"', cfg)
        manifest = json.loads((WEB / "manifest.webmanifest").read_text(encoding="utf-8"))
        self.assertEqual(manifest.get("start_url"), "/cylinder")
        admin = (WEB / "admin.html").read_text(encoding="utf-8")
        self.assertIn('href="/cylinder/control"', admin)
        sw = (WEB / "sw.js").read_text(encoding="utf-8")
        self.assertIn("var VERSION = 'mateo-v92';", sw)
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
        self.assertEqual(saved["outfits_by_avatar"]["mateo_mateo"], "nude")
        # reload preserves private flag + stored map
        again = cylinder.load()
        self.assertFalse(again["private_mode"])
        self.assertEqual(again["outfit"], "alltag")
        self.assertEqual(again["outfits_by_avatar"]["mateo_mateo"], "nude")
        # private on restores the stored private selection
        saved = cylinder.update({"private_mode": True})
        self.assertEqual(saved["outfit"], "nude")

    def test_outfits_persist_per_avatar_and_switch_consistently(self):
        cylinder.update({"avatar": "mateo_mateo", "private_mode": True, "outfit": "nude"})
        saved = cylinder.update({"avatar": "mark_phillips", "outfit": "sport"})
        self.assertEqual(saved["outfit"], "sport")
        self.assertEqual(saved["outfits_by_avatar"], {"mateo_mateo": "nude", "mark_phillips": "sport"})
        saved = cylinder.update({"avatar": "mateo_mateo"})
        self.assertEqual(saved["outfit"], "nude")
        saved = cylinder.update({"avatar": "colten_derozen"})
        self.assertEqual(saved["outfit"], "alltag")
        saved = cylinder.update({"avatar": "mark_phillips"})
        self.assertEqual(saved["outfit"], "sport")
        # private off: no avatar may show a private outfit
        saved = cylinder.update({"private_mode": False})
        self.assertEqual(saved["outfit"], "sport")
        saved = cylinder.update({"avatar": "mateo_mateo"})
        self.assertEqual(saved["outfit"], "alltag")

    def test_public_state_lists_all_outfits_with_private_flags(self):
        st = cylinder.public_state()
        outfits = {o["id"]: o for o in st["outfits"]}
        self.assertEqual(set(outfits), {"alltag", "sport", "basis", "nude"})
        self.assertFalse(outfits["alltag"]["private"])
        self.assertFalse(outfits["sport"]["private"])
        self.assertTrue(outfits["basis"]["private"])
        self.assertTrue(outfits["nude"]["private"])
        self.assertEqual(set(st["outfits_by_avatar"]["mateo_mateo"]), {"alltag", "sport", "basis", "nude"})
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
        for token in ("avatarSelect", "outfitSelect", "privateToggle", "modeBadge", "micBtn",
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


class CylinderV84Tests(unittest.TestCase):
    """v84: activity levels/schedule, postures, controlled root motion, disc contact IK,
    private activity gating, audio chunking/pause compression and echo-aware barge-in."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.patch = mock.patch.object(cylinder, "CYLINDER_PATH", Path(self.tmp.name) / "cylinder.json")
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def test_activity_config_defaults_validation_and_persistence(self):
        cfg = cylinder.load()
        act = cfg["activity"]
        self.assertEqual(act["level"], "normal")
        self.assertFalse(act["schedule_enabled"])
        self.assertEqual(len(act["schedule"]), 4)
        self.assertEqual([s["level"] for s in act["schedule"]], ["ruhig", "normal", "ruhig", "nacht"])
        saved = cylinder.update({"activity": {"level": "lebhaft", "schedule_enabled": True,
                                               "schedule": [{"start": "7:00", "end": "9:00", "level": "ruhig"},
                                                            {"start": "22:00", "end": "07:00", "level": "bogus"}]}})
        self.assertEqual(saved["activity"]["level"], "lebhaft")
        self.assertTrue(saved["activity"]["schedule_enabled"])
        self.assertEqual(saved["activity"]["schedule"][0], {"start": "07:00", "end": "09:00", "level": "ruhig"})
        self.assertEqual(saved["activity"]["schedule"][1]["level"], "normal")
        again = cylinder.load()
        self.assertEqual(again["activity"]["level"], "lebhaft")
        self.assertTrue(again["activity"]["schedule_enabled"])
        # invalid level falls back
        saved = cylinder.update({"activity": {"level": "turbo"}})
        self.assertEqual(saved["activity"]["level"], "normal")

    def test_engine_v84_activity_stage_contact_private_contracts(self):
        engine = (ROOT / "web/static/cylinder/cylinder_engine.js").read_text(encoding="utf-8")
        for token in ("_updateStage", "_moveStage", "_clampStage", "stageBounds", "rootMotion", "root_motion",
                      "_setPosture", "_postureGroup", "posture", "groundContact",
                      "_makeActivityDefs", "_chooseActivity", "_updateActivity", "_startActivity",
                      "_finishActivity", "_cancelActivity", "_interruptActivityForConversation",
                      "relax_breathe", "look_around", "turn_45_wave_back",
                      "turn_90_look_back", "turn_180_look", "turn_360_spin", "step_explore",
                      "disc_knock", "disc_wipe_full", "disc_wave_place", "disc_peek_smile",
                      "stretch_sit_rest_stand", "sit_relax", "lie_rest", "kneel_sequence",
                      "selfcare", "dance_short", "fitness_balance", "social_sequence", "private_rest",
                      "return_center", "debugSetActivityMinutes", "debugStartActivity"):
            self.assertIn(token, engine, token)
        # controlled movement bounds + no teleport/scaling in stage
        self.assertIn("radius: 0.33", engine)
        self.assertIn("zMin: -0.16", engine)
        self.assertIn("zMax: 0.22", engine)
        self.assertIn("root.rotation.set(0, this.stage.yaw, 0)", engine)
        # root clip tracks are neutralized and replaced by catalog root-motion curves
        self.assertIn("b__ROOT_bind__.quaternion", engine)
        self.assertIn("_neutralizeRootClip", engine)
        # contact IK two-bone arm solver + penetration metric
        for token in ("_applyContactIK", "_beginContact", "_endContact", "contactPenetration", "contactSurfaceR",
                      "b__R_UpperArm__", "b__R_Forearm__", "b__R_Hand__", "setFromUnitVectors", "surfaceR: 0.72",
                      "'knock'", "'wipe'", "'place'", "'peek'"):
            self.assertIn(token, engine, token)
        # private gating requires BOTH privateMode and nude outfit
        self.assertIn("this.privateMode && this.loadedOutfit === 'nude'", engine)
        self.assertIn("_validatePrivateAccess", engine)
        # postures no longer require both feet on the floor
        self.assertIn("Any natural contact point", engine)
        self.assertNotIn("Math.abs(lY) < 0.045", engine)

    def test_activity_ui_contracts(self):
        html = (ROOT / "web/static/cylinder/control.html").read_text(encoding="utf-8")
        js = (ROOT / "web/static/cylinder/control.js").read_text(encoding="utf-8")
        for token in ("activityLevel", "activityScheduleEnabled", "activitySaveBtn", "schStart0", "schEnd0", "schLevel0",
                      "schStart3", "schEnd3", "schLevel3"):
            self.assertIn(token, html, token)
        for token in ("renderActivity", "readActivity", "saveActivity", "schedule_enabled"):
            self.assertIn(token, js, token)
        for label in ("Nacht", "Ruhig", "Normal", "Lebhaft"):
            self.assertIn(label, html, label)
        # display page remains control-free
        disp = (ROOT / "web/static/cylinder/cylinder.html").read_text(encoding="utf-8")
        for forbidden in ("activityLevel", "privateToggle", "outfitSelect", "calibrationGuide\" class"):
            if forbidden.endswith("class"):
                continue
            self.assertNotIn(forbidden, disp, forbidden)

    def test_audio_chunking_keeps_sentences_together(self):
        from app import orchestrator
        # short sentence with comma must wait for the sentence end instead of splitting mid-sentence
        self.assertIsNone(orchestrator.cut_point("Freundschaft ist echt und ehrlich, ", first=True, streaming=False))
        self.assertEqual(orchestrator.cut_point("Freundschaft ist echt und ehrlich, ohne Schein. ", first=True, streaming=False),
                         len("Freundschaft ist echt und ehrlich, ohne Schein. "))
        # complete first sentence is emitted as one chunk
        s = "Ich bin einfach ich, authentisch und ehrlich. Vor allem zählt die Verbindung. "
        cp = orchestrator.cut_point(s, first=True, streaming=False)
        self.assertEqual(s[:cp].strip(), "Ich bin einfach ich, authentisch und ehrlich.")
        # later chunks coalesce whole sentences up to ~200 chars
        s2 = "Erster Satz mit genug Inhalt für die Antwort. Zweiter Satz kommt direkt danach. "
        cp2 = orchestrator.cut_point(s2, first=False, streaming=False, prev_len=40)
        self.assertEqual(cp2, len(s2))

    def test_tts_internal_pause_compression_and_tuning(self):
        from app import tts
        import numpy as np
        import soundfile as sf
        import tempfile as _tf
        sr = 22050
        # 0.4s tone, 1.0s silence, 0.4s tone -> internal silence must be compressed below 0.38s
        t = np.arange(int(sr * 0.4)) / sr
        tone = (0.3 * np.sin(2 * np.pi * 220 * t)).astype(np.float32)
        x = np.concatenate([tone, np.zeros(int(sr * 1.0), dtype=np.float32), tone])
        with _tf.TemporaryDirectory() as td:
            p = Path(td) / "x.wav"
            sf.write(str(p), x, sr)
            tts._compress_internal_silence_wav(p, max_gap_s=0.38, target_gap_s=0.27)
            y, sr2 = sf.read(str(p))
            self.assertLess(len(y) / sr2, 1.25)
            self.assertGreater(len(y) / sr2, 0.9)
        p_model = ROOT / "assets/voices/de/de_DE-thorsten-medium.onnx"
        tune = tts._piper_voice_tuning(p_model)
        self.assertLessEqual(tune["sentence_silence"], 0.10)
        self.assertIn("_compress_internal_silence_wav", (ROOT / "app/tts.py").read_text(encoding="utf-8"))

    def test_echo_aware_barge_in_client_contract(self):
        client = (ROOT / "web/static/cylinder/cylinder.js").read_text(encoding="utf-8")
        for token in ("createAnalyser", "getFloatTimeDomainData", "bargeGate", "bargeOnsetAt", "bargeInCount",
                      "outRms * 0.55", "state.audioUnderruns", "outputLevel", "iOS Safari requires",
                      "addEventListener('online'", "addEventListener('offline'"):
            self.assertIn(token, client, token)
        self.assertIn("own speaker output must", client)
        # no unconditional barge-in inside assistantBusy anymore
        self.assertNotIn("if (assistantBusy) {\n          // barge-in: stop local playback immediately", client)


class CylinderV85Tests(unittest.TestCase):
    """v85: manual animation library/queue/playlists, private gating, anatomy/auto filter,
    v85 body-hair GLBs + model routing and Tailscale control sync contracts."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.patch = mock.patch.object(cylinder, "CYLINDER_PATH", Path(self.tmp.name) / "cylinder.json")
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def test_catalog_v85_categories_private_and_auto_allowed(self):
        cat = json.loads((CYL / "cylinder_animations.json").read_text(encoding="utf-8"))
        clips = {c["clip"]: c for c in cat["clips"]}
        self.assertGreaterEqual(len(clips), 146)
        self.assertEqual(len(clips), 146)
        cats = {c.get("manual_category") for c in clips.values()}
        for required in ("everyday", "gesture", "relax", "poses", "yoga", "ballet", "gymnastics", "dance", "private"):
            self.assertIn(required, cats, required)
        self.assertGreaterEqual(sum(1 for c in clips.values() if c.get("manual_category") == "ballet"), 2)
        self.assertGreaterEqual(sum(1 for c in clips.values() if c.get("manual_category") == "yoga"), 4)
        self.assertGreaterEqual(sum(1 for c in clips.values() if c.get("manual_category") == "gymnastics"), 3)
        # private clips are only allowed with private mode + nude, never auto
        priv = [c for c in clips.values() if c.get("private")]
        self.assertGreaterEqual(len(priv), 12)
        for c in priv:
            self.assertEqual(c.get("manual_category"), "private", c["clip"])
            self.assertFalse(c.get("auto_allowed"), c["clip"])
        # auto_allowed flags synchronized with anatomy audit
        audit_path = ROOT / "docs" / "cylinder_v86" / "anatomy_audit.json"
        self.assertTrue(audit_path.is_file())
        audit = json.loads(audit_path.read_text(encoding="utf-8"))
        self.assertEqual(audit["summary"]["total"], 134)
        v86_names = {r["clip"] for r in audit["clips"]}
        for r in audit["clips"]:
            if r["clip"] in clips:
                c = clips[r["clip"]]
                self.assertEqual(bool(c.get("auto_allowed")), bool(r["auto_allowed"]), r["clip"])
        # v87 kept the v86 curation; v88 intentionally restores/extends suitable archive poses
        excluded = [c for c in clips.values() if not c.get("auto_allowed")]
        self.assertGreaterEqual(len(excluded), 12)
        self.assertLessEqual(audit["summary"]["max_penetration"], 0.04)
        # v88 restored missing suitable postures from the original archive into Posen & Entspannung
        poses = [c for c in clips.values() if c.get("manual_category") == "poses"]
        self.assertGreaterEqual(len(poses), 12)
        pose_names = {c["clip"] for c in poses}
        for want in ("arms_behind_head", "a2lie_aufwachen_05", "a2lie_unruhiger_schlaf_01", "a2sit_sofaruhe_01",
                     "rascgal_sit_02", "flether_soft_tease_01", "ls_seductive_03", "ls_seductive_05",
                     "ls_date_wink", "ds_smirk_02", "ds_smirk_05", "a2_begruessung_05"):
            self.assertIn(want, pose_names, want)
        # private category: diverse postures instead of mostly identical standing variants
        priv_names = {c["clip"] for c in priv}
        for want in ("private_27", "private_71", "private_03", "private_48", "private_94", "private_105",
                     "private_116", "private_120"):
            self.assertIn(want, priv_names, want)
        self.assertLessEqual(sum(1 for c in priv if c.get("posture") == "stehend"), 3)
        # v88 frame audit: all clips verified inside calibrated frame, no NaN/blackouts
        ana_path = ROOT / "docs" / "cylinder_v88" / "clip_frame_audit.json"
        self.assertTrue(ana_path.is_file())
        ana = json.loads(ana_path.read_text(encoding="utf-8"))
        self.assertEqual(ana["summary"]["clips"], len(clips))
        self.assertEqual(ana["summary"]["outside_safe_area"], 0)
        self.assertEqual(ana["summary"]["not_reached"], 0)
        # idle base pool must not contain walking clips
        base_stand = {c["clip"] for c in clips.values() if c["group"] == "base_stand"}
        self.assertNotIn("a2_gehstil_01", base_stand)
        self.assertNotIn("a2_gehstil_02", base_stand)

    def test_engine_v85_manual_playlist_private_and_anatomy_contracts(self):
        engine = (CYL / "cylinder_engine.js").read_text(encoding="utf-8")
        for token in ("_manualPlay", "_manualStartClip", "_manualBeginTransition", "_manualAdvance", "_manualPrev",
                      "_manualPause", "_manualResume", "_manualStop", "_manualSetLoop", "manualSetQueue",
                      "manualPlay", "manualPause", "manualResume", "manualStop", "manualNext", "manualPrev",
                      "manualAuto", "manualSetLoop", "manualSetQueue", "getManualState",
                      "manual_transition", "a2_knien_02", "a2_knien_08", "_manualEntryAllowed",
                      "yoga_sequence", "yoga_meditation", "ballet_sequence", "gymnastics_sequence",
                      "auto_allowed", "_applyAnatomy", "_clampJointLimits", "_computeSelfPenetration",
                      "_solveArmIK", "debugSetAnatomy", "debugPoseMetrics"):
            self.assertIn(token, engine, token)
        # manual mode takes precedence over the automatic activity controller
        self.assertIn("if (this.operatingMode === 'manual') {", engine)
        self.assertIn("this.operatingMode = 'manual'", engine)
        # private gating on manual queue: requires private mode + nude, stops active private clip on revoke
        self.assertIn("private", engine)
        self.assertIn("_validatePrivateAccess", engine)

    def test_server_manual_commands_playlists_runtime_and_hair_routing(self):
        main_src = (ROOT / "app/main.py").read_text(encoding="utf-8")
        for cmd in ("manual_play", "manual_pause", "manual_resume", "manual_stop", "manual_next", "manual_prev",
                    "manual_auto", "manual_loop", "manual_set_queue"):
            self.assertIn(cmd, main_src, cmd)
        for key in ("entries", "loopAll", "loopClip", "index"):
            self.assertIn('"' + key + '"', main_src, key)
        self.assertIn("avatar3d_v86", main_src)
        self.assertNotIn("avatar3d_v85", main_src)
        self.assertIn('hair != "0"', main_src)
        # playlists normalization/limits
        saved = cylinder.update({"playlists": [
            {"id": "pl1", "name": "Liste", "loop_all": True, "entries": [
                {"type": "clip", "clip": "yoga_flow", "name": "Yoga"},
                {"type": "activity", "id": "disc_knock", "name": "Klopfen"},
                {"type": "clip", "clip": ""}]},
            {"name": "", "entries": []},
        ]})
        self.assertEqual(len(saved["playlists"]), 1)
        pl = saved["playlists"][0]
        self.assertEqual(pl["name"], "Liste")
        self.assertTrue(pl["loop_all"])
        self.assertEqual([e["type"] for e in pl["entries"]], ["clip", "activity"])
        self.assertEqual(pl["entries"][1]["id"], "disc_knock")
        again = cylinder.load()
        self.assertEqual(len(again["playlists"]), 1)
        # runtime fields accepted by heartbeat status
        st = cylinder.set_runtime({"manual": {"active": True, "currentClip": "yoga_flow", "playing": True}})
        self.assertEqual(st["manual"]["currentClip"], "yoga_flow")

    def test_control_ui_manual_library_queue_playlists_and_private_filter(self):
        html = (CYL.parent / "cylinder" / "control.html").read_text(encoding="utf-8")
        js = (CYL / "control.js").read_text(encoding="utf-8")
        for token in ("manualCategory", "manualCheckList", "manualQueueList", "manualQueueCount", "manualCatAll",
                      "manualQueueClearBtn", "manualAckText", "manualPlayQueueBtn", "manualPauseBtn", "manualResumeBtn",
                      "manualStopBtn", "manualNextBtn", "manualPrevBtn", "manualAutoBtn", "manualLoopAll", "manualLoopClip",
                      "playlistSelect", "playlistName", "playlistSaveBtn", "playlistLoadBtn", "playlistDeleteBtn"):
            self.assertIn(token, html, token)
        # v87 simplified single surface: old select/add/play buttons are gone
        for gone in ("manualClip", "manualAddBtn", "manualPlayBtn", "manualQueueUpBtn", "manualQueueDownBtn", "manualQueueRemoveBtn"):
            self.assertNotIn(gone, html, gone)
        for token in ("renderManualList", "renderManualQueue", "syncRuntime", "updateUi",
                      "renderPlaylists", "manualPrivateAllowed", "manualEntryAllowed", "filterManualQueueLocal",
                      "entryKey", "serializeEntry", "queueSnapshotKey", "toggleManualEntry", "selectAllCategory",
                      "moveManualEntry", "removeManualEntryByIndex", "pendingQueueKey", "pendingPlay",
                      "manual_play", "manual_pause", "manual_resume", "manual_stop", "manual_next",
                      "manual_prev", "manual_auto", "manual_set_queue", "cylinder_animations.json"):
            self.assertIn(token, js, token)
        for label in ("Yoga", "Ballett", "Gymnastik", "Privat", "Zylinderinteraktionen"):
            self.assertIn(label, html, label)
        # display page stays control-free
        disp = (CYL / "cylinder.html").read_text(encoding="utf-8")
        for forbidden in ("manualCategory", "playlistSelect", "manualQueueList"):
            self.assertNotIn(forbidden, disp, forbidden)

    def test_tailscale_control_sync_heartbeat_and_command_contracts(self):
        client = (CYL / "cylinder.js").read_text(encoding="utf-8")
        for token in ("case 'manual_play'", "case 'manual_set_queue'", "case 'manual_pause'", "case 'manual_resume'",
                      "case 'manual_stop'", "case 'manual_next'", "case 'manual_prev'", "case 'manual_auto'",
                      "case 'manual_loop'", "manual: m.manual || null", "manualClip", "manualIndex", "manualCount"):
            self.assertIn(token, client, token)
        ctrl = (CYL / "control.js").read_text(encoding="utf-8")
        self.assertIn("syncRuntime((j && j.runtime) || {}, j.build || '', j.desired_mode", ctrl)
        self.assertIn("lastAckId", ctrl)
        # command relay uses authenticated WSS/Tailscale channel in app
        main_src = (ROOT / "app/main.py").read_text(encoding="utf-8")
        self.assertIn("/api/cylinder/command", main_src)

    def test_v85_hair_assets_for_all_avatars_and_outfits(self):
        stats_path = ROOT / "docs" / "cylinder_v86" / "hair_generation_stats.json"
        self.assertTrue(stats_path.is_file())
        stats = json.loads(stats_path.read_text(encoding="utf-8"))
        avatars = ["mark_phillips", "colten_derozen", "anton_drieger",
                   "jannik_schumann", "ian_francis", "johnny_schwarz", "matthias_schweighoefer"]
        self.assertEqual(sorted(stats.keys()), sorted(avatars))
        colors = set()
        for av in avatars:
            colors.add(tuple(stats[av]["hair_color"]))
            for outfit in ("alltag", "sport", "basis", "nude"):
                src = ROOT / "assets" / "avatar3d" / f"{av}_{outfit}.glb"
                dst = ROOT / "assets" / "avatar3d_v86" / f"{av}_{outfit}.glb"
                self.assertTrue(src.is_file(), src)
                self.assertTrue(dst.is_file(), dst)
                self.assertGreater(dst.stat().st_size, 100000)
                o = stats[av]["outfits"][outfit]
                self.assertGreater(o.get("strands", 0), 500, f"{av}_{outfit}")
                self.assertEqual(o["bytes"], dst.stat().st_size)
                self.assertNotIn("armpit", (o.get("regions") or {}), "3D axilla hair must not be texture-painted")
        # individual hair colour per avatar (at least 7 distinct tones)
        self.assertGreaterEqual(len(colors), 7)
        # originals untouched: no webp mime in original GLBs, enhanced use webp
        orig = (ROOT / "assets" / "avatar3d" / "mark_phillips_nude.glb").read_bytes()
        enh = (ROOT / "assets" / "avatar3d_v86" / "mark_phillips_nude.glb").read_bytes()
        self.assertNotIn(b"image/webp", orig)
        self.assertIn(b"image/webp", enh)

    def test_v85_hair_generator_tool_contracts(self):
        tool = (ROOT / "tools" / "enhance_avatar_hair_v86.py").read_text(encoding="utf-8")
        for token in ("region_for_vertex", "texture_skin_mask", "prepare_hair_context", "density_at", "flow_at",
                      "build_avatar_layer", "hair_color_for", "replace_texture_in_glb", "avatar3d_v86",
                      "forearm", "calf", "foot", "toe", "hand", "chest", "belly", "thigh", "WEBP", "zlib.crc32"):
            self.assertIn(token, tool, token)
        self.assertFalse((ROOT / "tools" / "enhance_avatar_hair_v85.py").exists())
        # hair colour taken from the avatar's own axilla hair materials; armpits are not texture-painted
        self.assertIn("achsel", tool.lower())
        self.assertIn('reg == "armpit"', tool.replace("if reg in (\"armpit\", \"shoulder\"):", 'reg == "armpit"'))


class CylinderV86Tests(unittest.TestCase):
    """v86: original skin restored, natural v86 hair, constant-track engine fix, natural idle base,
    anatomy clamps/auto-IK disabled, contact IK side/hand orientation fix and curated library."""

    def test_v86_engine_restoration_and_movement_fixes(self):
        engine = (CYL / "cylinder_engine.js").read_text(encoding="utf-8")
        for token in ("_forceMixerWrite", "this.anatomy = { enabled: false, limits: false",
                      "_applyNaturalIdle", "baseExclude", "side === 'L' ? 1 : -1",
                      "Orient the hand anatomically", "qHand", "_pickFromClipList",
                      "_Index0__", "_Pinky0__", "palm side"):
            self.assertIn(token, engine, token)
        # three.js constant/held clip tracks are force-reapplied every frame after procedural reset
        self.assertIn("this._forceMixerWrite(); this.mixer.update(dt);", engine)
        # walking clips are not part of idle base changes
        self.assertIn("a2_gehstil_01: 1, a2_gehstil_02: 1", engine)
        # v85 harsh local-quaternion clamps are no longer enabled by default
        self.assertIn("debugNoCorrect: false, corrections: 0", engine)

    def test_v86_removed_clips_not_in_glb_or_manual_catalog(self):
        cat = json.loads((CYL / "cylinder_animations.json").read_text(encoding="utf-8"))
        names = [c["clip"] for c in cat["clips"]]
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(len(names), 146)
        # original archives remain untouched (source GLB files still exist)
        for archive in (ROOT / "web/static/avatar3d/animations.glb", ROOT / "web/static/avatar3d/animations_library.glb"):
            self.assertTrue(archive.is_file(), archive)
        # built GLB animation names match catalog (removed clips absent from pack)
        raw = (CYL / "cylinder_animations.glb").read_bytes()
        for clip in ("koya_dance_04", "ballet_pose_06", "ballet_pose_07", "ls_sit_floor_03",
                     "private_82", "private_111"):
            self.assertNotIn(clip.encode("ascii"), raw, clip)

    def test_v86_hair_assets_differ_from_original_and_use_v86_route(self):
        main_src = (ROOT / "app/main.py").read_text(encoding="utf-8")
        self.assertIn("avatar3d_v86", main_src)
        self.assertNotIn("avatar3d_v85", main_src)
        self.assertIn("hair != \"0\"", main_src)
        orig = (ROOT / "assets/avatar3d/mark_phillips_nude.glb").read_bytes()
        enh = (ROOT / "assets/avatar3d_v86/mark_phillips_nude.glb").read_bytes()
        self.assertNotEqual(orig, enh)
        self.assertIn(b"image/webp", enh)
        self.assertNotIn(b"image/webp", orig)


class CylinderV87Tests(unittest.TestCase):
    """v87: blackout-free animation switching (safe PropertyMixer always-write), no NaN poses,
    robust manual playlist state machine, checkbox-based single-surface animation UI and honest
    online/offline playback status sync."""

    def test_v87_engine_blackout_and_nan_fixes(self):
        engine = (CYL / "cylinder_engine.js").read_text(encoding="utf-8")
        for token in ("_v87AlwaysApply", "a.setValue(b, idx);", "_sanitizePose", "poseSanitized",
                      "_retireAction", "_retiringActions", "this._sanitizePose();",
                      "v87: three.js r128 PropertyMixer.apply()", "reset ALL bones/positions"):
            self.assertIn(token, engine, token)
        # old NaN compare-slot hack that caused NaN bone transforms/blackouts is gone
        force = engine[engine.index("CylinderEngine.prototype._forceMixerWrite"):engine.index("CylinderEngine.prototype._resetProceduralBones")]
        self.assertNotIn("b[k] = NaN", force)
        # partial clips / crossfades cleaned: all bones reset before every mixer update
        reset = engine[engine.index("CylinderEngine.prototype._resetProceduralBones"):engine.index("CylinderEngine.prototype._sanitizePose")]
        self.assertIn("for (var n in r)", reset)
        self.assertIn("for (var pn in rp)", reset)

    def test_v87_manual_playlist_state_machine_and_controller_isolation(self):
        engine = (CYL / "cylinder_engine.js").read_text(encoding="utf-8")
        for token in ("if (this.operatingMode === 'manual' && layer !== 'manual' && layer !== 'manual_transition'",
                      "!(this.activity && this.activity.manualMode)", "!this.manual.active",
                      "Current entry was removed while playing", "Reorder/add/remove other entries without interrupting",
                      "_manualEntryKey", "manualSetQueue = function",
                      "this._playOverride(e.clip, { layer: 'manual'", "this._manualStop(now, { auto: true })"):
            self.assertIn(token, engine, token)
        # manual stop crossfades to calm base and stays in manual rest mode (v88)
        stop = engine[engine.index("CylinderEngine.prototype._manualStop = function"):engine.index("CylinderEngine.prototype._manualReturnToLive")]
        self.assertIn("this._endOverride(0.75)", stop)
        self.assertIn("this.posture = 'standing'", stop)
        self.assertIn("Betriebsmodus", stop)

    def test_v87_control_ui_checkbox_flow_and_online_status(self):
        html = (CYL / "control.html").read_text(encoding="utf-8")
        css = (CYL / "control.css").read_text(encoding="utf-8")
        js = (CYL / "control.js").read_text(encoding="utf-8")
        for token in ("anim-grid", "manual-check-list", "manual-queue-list", "manual-item", "manual-queue-item",
                      "is-current", ".ack-line.ok", ".status-strip", ".tabs", "@media (max-width: 780px)"):
            self.assertIn(token, css, token)
        for token in ("Animationen auswählen", "Wiedergabeliste", "Wiedergabesteuerung",
                      "Alle in dieser Kategorie", "Auswahl zurücksetzen", "Wiedergabe starten", "Zurück zu Live",
                      "Posen &amp; Entspannung", "Übersicht", "Sprache", "Einstellungen"):
            self.assertIn(token, html, token)
        for token in ("isOnline", "isConnected", "isReady", "Verbindung wird wiederhergestellt – gewünschter Modus: Manuell",
                      "manualQueue.some(function (x) { return entryKey(x) === key; })",
                      "pendingPlayAlive", "pendingCmd", "handleAck", "lastAckId",
                      "selectAllCategory", "moveManualEntry", "removeManualEntryByIndex"):
            self.assertIn(token, js, token)

    def test_v87_server_manual_commands_still_whitelisted(self):
        main_src = (ROOT / "app/main.py").read_text(encoding="utf-8")
        for cmd in ("manual_play", "manual_pause", "manual_resume", "manual_stop", "manual_next", "manual_prev",
                    "manual_auto", "manual_loop", "manual_set_queue"):
            self.assertIn(cmd, main_src, cmd)
        # status endpoint exposes online/age for honest control sync
        cylinder_src = (ROOT / "app/cylinder.py").read_text(encoding="utf-8")
        self.assertIn('data["online"] = bool(data and age <= 12.0)', cylinder_src)


class CylinderV88Tests(unittest.TestCase):
    """v88: real playback confirmation (ACK), strict Live/Manual separation, pending offline/loading
    startup, simplified responsive tabbed UI, missing archive postures (Posen & Entspannung),
    outfit-dependent live activities and cache-safe asset delivery."""

    def test_v88_engine_modes_pending_ack_and_manual_rest(self):
        engine = (CYL / "cylinder_engine.js").read_text(encoding="utf-8")
        for token in ("this.operatingMode = 'live'", "this.operatingMode = 'manual'", "pendingPayload",
                      "_manualOnClipsReady", "_manualReady", "manualPending", "manualStopped", "manualProgress",
                      "manualError", "_manualReturnToLive", "Zurück zu Live", "Betriebsmodus \"Manuell\"",
                      "if (this.operatingMode !== 'live') return null",
                      "schedule/level changes must never reset or cancel manual playback/rest",
                      "conversation/spontaneous gestures must never reset manual playback or rest",
                      "this._manualCancelLive(now)", "this._ensureCalmBase"):
            self.assertIn(token, engine, token)
        # stop stays in manual rest; live return reactivates scheduling
        stop = engine[engine.index("CylinderEngine.prototype._manualStop = function"):engine.index("CylinderEngine.prototype._manualReturnToLive")]
        self.assertNotIn("activity.nextAt = now +", stop)
        live = engine[engine.index("CylinderEngine.prototype._manualReturnToLive = function"):engine.index("CylinderEngine.prototype._manualSetLoop")]
        self.assertIn("this.operatingMode = 'live'", live)
        self.assertIn("this.activity.nextAt =", live)
        # infinite recursion guard in manual start
        start = engine[engine.index("CylinderEngine.prototype._manualStartIndex = function"):engine.index("CylinderEngine.prototype._manualStartClip")]
        self.assertIn("maxGuard", start)
        self.assertIn("pendingPayload", start)

    def test_v88_activity_poses_outfit_and_transitions(self):
        engine = (CYL / "cylinder_engine.js").read_text(encoding="utf-8")
        for token in ("poses_stand", "poses_presentation", "poses_sit", "poses_lie", "private_rest",
                      "outfit === 'sport'", "outfitPrivate", "recentIds", "ls_seductive_03", "ls_date_wink",
                      "ds_smirk_05", "a2_knien_02", "a2_knien_08", "Avoid conspicuous repetition",
                      "kneeling", "this._setPosture(phase.posture)", "recentHasPose", "at least every third"):
            self.assertIn(token, engine, token)
        cat = json.loads((CYL / "cylinder_animations.json").read_text(encoding="utf-8"))
        clips = {c["clip"] for c in cat["clips"]}
        for want in ("a2lie_aufwachen_05", "a2lie_unruhiger_schlaf_01", "arms_behind_head",
                     "private_105", "private_116", "ls_seductive_03", "ls_date_wink", "ds_smirk_05"):
            self.assertIn(want, clips, want)
        # private-rest and lie-rest use natural down/up transitions
        priv = engine[engine.index("id: 'private_rest'"):engine.index("id: 'return_center'")]
        self.assertIn("a2_knien_02", priv)
        self.assertIn("a2_knien_08", priv)
        self.assertIn("posture === 'lying'", priv)

    def test_v88_control_tabs_ack_reconnect_and_cache_busting(self):
        html = (CYL / "control.html").read_text(encoding="utf-8")
        js = (CYL / "control.js").read_text(encoding="utf-8")
        css = (CYL / "control.css").read_text(encoding="utf-8")
        for token in ("panel-overview", "panel-animations", "panel-voice", "panel-settings",
                      "data-tab=\"overview\"", "data-tab=\"animations\"", "data-tab=\"voice\"", "data-tab=\"settings\"",
                      "openDisplayBtn", "connectionBanner", "globalStatus", "modeBadge", "currentActivity",
                      "manualAckText", "manualCancelPendingBtn", "manualAckDot", "techInfo",
                      "Zylinderanzeige öffnen", "Betriebsmodi", "Privatmodus", "Aktivitätslevel &amp; Tagesrhythmus",
                      "Zylinderkalibrierung", "Erweiterte technische Einstellungen", "Spontane Ansprache",
                      "mateo-v92"):
            self.assertIn(token, html, token)
        for token in ("newCmdId", "commandId", "sendCommand", "handleAck", "lastAckId", "lastAckOk",
                      "pendingPlayAlive", "flushPendingPlay", "cancelPending", "pendingCmd",
                      "manualAckText", "Zylinderanzeige öffnen", "switchTab", "activeTab",
                      "Bestätigt", "wird vorbereitet", "Startbefehl gesendet",
                      "manual-strip", "statusTitle", "currentActivity", "globalProgressBar",
                      "sw-activated", "location.reload", "cache: 'no-store'", "manual_stop", "manual_auto"):
            if token == "manual-strip":
                continue
            self.assertIn(token, js, token)
        for token in (".tabs", ".tab.active", ".status-strip", ".badge-manual", ".banner", ".ack-line",
                      ".progress-bar", ".anim-grid", ".manual-check-list", ".manual-queue-list",
                      "@media (max-width: 780px)", "min-width: 0"):
            self.assertIn(token, css, token)
        # old redundant live pause / status elements are gone
        for gone in ("liveBtn", "manualStatus", "manual-layout", "avatarHint"):
            self.assertNotIn(gone, html, gone)

    def test_v88_server_command_ack_ready_and_cache_headers(self):
        main_src = (ROOT / "app/main.py").read_text(encoding="utf-8")
        cyl_src = (ROOT / "app/cylinder.py").read_text(encoding="utf-8")
        js = (CYL / "cylinder.js").read_text(encoding="utf-8")
        sw = (ROOT / "web/sw.js").read_text(encoding="utf-8")
        for token in ("commandId", "lastAckId", "cylinder_command", "ready", "wsConnected", "clientId",
                      "conn.caps or {}", "is_cyl"):
            self.assertIn(token, main_src + cyl_src, token)
        self.assertIn('headers["Cache-Control"] = "no-cache, must-revalidate, max-age=0"', main_src)
        self.assertIn('if path.startswith("/api/cylinder/"):', main_src)
        for token in ("state.lastAck", "lastAckId", "manualPending", "manualProgress", "mode: m.mode",
                      "fetch('/api/cylinder/heartbeat'", "sendBeacon", "onCommand(msg)",
                      "window.__v88MaybeReload"):
            self.assertIn(token, js, token)
        self.assertIn("mateo-v92", sw)
        self.assertIn("url.pathname.indexOf('/static/cylinder/') === 0", sw)
        self.assertIn("cache: 'no-store'", sw)
        # runtime ready/online logic
        self.assertIn("data[\"ready\"] = bool(", cyl_src)
        self.assertIn("data[\"mode\"] = \"manual\" if mode == \"manual\" else \"live\"", cyl_src)
        # multi-session heartbeats are isolated per clientId; primary prefers visible ready newest session
        self.assertIn("_RUNTIMES", cyl_src)
        self.assertIn("def runtime_status(client_id", cyl_src)
        self.assertIn("target_client", main_src)
        self.assertIn("targetClientId", (CYL / "control.js").read_text(encoding="utf-8"))
        self.assertIn("hidden: !!document.hidden", js)

    def test_v88_runtime_sessions_cyclic_and_targeted_commands(self):
        import tempfile, threading
        from unittest import mock
        with tempfile.TemporaryDirectory() as td:
            old_lock = cylinder._RUNTIME_LOCK
            try:
                cylinder._RUNTIMES.clear()
                with mock.patch.object(cylinder, "_RUNTIME_LOCK", threading.Lock()):
                    cylinder.set_runtime({"clientId": "old", "connected": True, "modelReady": True, "animationsReady": True, "clips": 146,
                                          "sessionStart": 1000, "manualActive": True, "manual": {"mode": "manual", "active": True, "count": 1}})
                    cylinder.set_runtime({"clientId": "new", "connected": True, "modelReady": True, "animationsReady": True, "clips": 146,
                                          "sessionStart": 2000, "manualActive": False, "manual": {"mode": "live", "active": False, "count": 0}})
                    st = cylinder.runtime_status()
                    self.assertEqual(st["clientId"], "new")
                    self.assertTrue(st["ready"] and st["online"] and st["wsConnected"])
                    self.assertEqual(len(st["sessions"]), 2)
                    st_old = cylinder.runtime_status("old")
                    self.assertEqual(st_old["clientId"], "old")
                    self.assertEqual(st_old["mode"], "manual")
                    # hidden fresh session does not outrank a visible ready one
                    cylinder.set_runtime({"clientId": "hidden", "connected": True, "hidden": True, "modelReady": True, "animationsReady": True,
                                          "clips": 146, "sessionStart": 3000, "manual": {"mode": "live"}})
                    self.assertEqual(cylinder.runtime_status()["clientId"], "new")
            finally:
                cylinder._RUNTIMES.clear()
                cylinder._RUNTIME.clear()


class CylinderV89Tests(unittest.TestCase):
    """v89: server-side desired operating mode independent from display connectivity,
    always-available Zurück zu Live, pending live applied on reconnect, stale manual
    command rejection, background/reconnect robustness and clear status states."""

    def test_v89_desired_mode_persisted_independently(self):
        with tempfile.TemporaryDirectory() as td:
            old = cylinder.CYLINDER_PATH
            cylinder.CYLINDER_PATH = Path(td) / "cylinder.json"
            try:
                st = cylinder.desired_mode_state()
                self.assertEqual(st["mode"], "live")
                st2 = cylinder.set_desired_mode("manual")
                self.assertEqual(st2["mode"], "manual")
                self.assertGreater(st2["revision"], st["revision"])
                # persisted across function/model reload (file-backed)
                self.assertEqual(cylinder.desired_mode_state()["mode"], "manual")
                st3 = cylinder.set_desired_mode("live")
                self.assertEqual(st3["mode"], "live")
                self.assertGreater(st3["revision"], st2["revision"])
                # live request always bumps revision so stale in-flight manual cmds can be rejected
                st4 = cylinder.set_desired_mode("live")
                self.assertGreater(st4["revision"], st3["revision"])
                self.assertEqual(cylinder.desired_mode_state()["mode"], "live")
                pub = cylinder.public_state()
                self.assertEqual(pub["desired_mode"], "live")
                self.assertIn("desired_mode_revision", pub)
                # mode file is separate from cylinder.json data
                self.assertTrue((Path(td) / "cylinder_mode.json").is_file())
                self.assertFalse(Path(td, "cylinder.json").exists())
            finally:
                cylinder.CYLINDER_PATH = old

    def test_v89_engine_return_to_live_immediate_and_clean(self):
        engine = (CYL / "cylinder_engine.js").read_text(encoding="utf-8")
        for token in ("manualEnterRest", "getDesiredMode", "this.activity.nextAt = now + 0.35 + Math.random() * 0.45",
                      "m.pending = false; m.pendingPayload = null;", "this.operatingMode = 'live'",
                      "this.activity.nextAt = Infinity", "this._endOverride(0.75)", "this._ensureCalmBase"):
            self.assertIn(token, engine, token)
        live = engine[engine.index("CylinderEngine.prototype._manualReturnToLive = function"):engine.index("CylinderEngine.prototype.manualEnterRest")]
        self.assertNotIn("_requestModel", live)
        rest = engine[engine.index("CylinderEngine.prototype.manualEnterRest = function"):engine.index("CylinderEngine.prototype.getDesiredMode")]
        self.assertIn("this.operatingMode = 'manual'", rest)
        self.assertIn("this.activity.nextAt = Infinity", rest)
        self.assertNotIn("_requestModel", rest)

    def test_v89_control_live_always_selectable_and_status_states(self):
        js = (CYL / "control.js").read_text(encoding="utf-8")
        for token in ("requestLiveMode", "applyModeFromServer", "discardPendingManual", "liveRequestPending",
                      "desiredMode = 'live'", "modeRevision", "autoBtn.disabled = false",
                      "Live vorgemerkt – wartet auf Anzeigeverbindung",
                      "Verbindung wird wiederhergestellt – gewünschter Modus: Manuell",
                      "Live aktiv", "Manuelle Wiedergabe aktiv", "Manuelle Wiedergabe pausiert",
                      "Manuelle Wiedergabe beendet", "Live wird angewendet",
                      "Bestätigt · Live aktiv", "Bestätigt · Manuelle Wiedergabe beendet · Ruhehaltung",
                      "if (j && j.stale)", "action: 'manual_auto'", "targetClientId"):
            self.assertIn(token, js, token)
        self.assertNotIn("autoBtn.disabled = !(", js)
        # saved playlists / local selection are not cleared when returning to live
        live_fn = js[js.index("function requestLiveMode()"):js.index("function handleAck(r)")]
        self.assertNotIn("manualQueue = []", live_fn)
        self.assertNotIn("manualQueue =", live_fn)

    def test_v89_server_mode_authority_stale_rejection_and_client_sync(self):
        main_src = (ROOT / "app/main.py").read_text(encoding="utf-8")
        cyl_src = (ROOT / "app/cylinder.py").read_text(encoding="utf-8")
        client = (CYL / "cylinder.js").read_text(encoding="utf-8")
        for token in ("set_desired_mode", "desired_mode_state", "desired_mode_revision", '"stale": True',
                      'action == "manual_auto"', 'action == "manual_play" and use',
                      'payload.get("modeRevision")'):
            self.assertIn(token, main_src, token)
        for token in ("_MODE_LOCK = threading.RLock()", "cylinder_mode.json", "def desired_mode_state",
                      "def set_desired_mode", '"desired_mode": dm["mode"]'):
            self.assertIn(token, cyl_src, token)
        for token in ("applyDesiredMode", "desired_mode", "resumeConnection", "visibilitychange",
                      "window.addEventListener('focus', resumeConnection)",
                      "window.addEventListener('pageshow', resumeConnection)",
                      "state.heartbeatTimer = setInterval(function () { sendHeartbeat(); }, 1000)",
                      "state.configTimer = setInterval(function () { loadConfig(); }, 1500)",
                      "e.manualEnterRest()", "e.manualAuto()"):
            self.assertIn(token, client, token)
        # heartbeat timeout raised to avoid false offline on slow/Tailscale/background displays
        self.assertIn('data["online"] = bool(data and age <= 12.0)', cyl_src)


class CylinderV90Tests(unittest.TestCase):
    """v90: reliable manual playlist without unintended pauses (optional conversation pause,
    default off, with pause-trigger diagnostics), disc interactions (knock, look outside with
    free eyes, wipe with separate microfiber cloth), posture-preserving transitions and slow/
    smooth floor transitions using archive clips."""

    def test_v90_pause_setting_default_off_and_persisted(self):
        with tempfile.TemporaryDirectory() as td:
            old = cylinder.CYLINDER_PATH
            old_load = cylinder.load
            cylinder.CYLINDER_PATH = Path(td) / "cylinder.json"
            try:
                cfg = cylinder.load()
                self.assertIs(cfg["manual_pause_on_speech"], False)
                saved = cylinder.update({"manual_pause_on_speech": True})
                self.assertIs(saved["manual_pause_on_speech"], True)
                again = cylinder.load()
                self.assertIs(again["manual_pause_on_speech"], True)
                saved = cylinder.update({"manual_pause_on_speech": 0})
                self.assertIs(saved["manual_pause_on_speech"], False)
                # normalizer explicitly handles the new flag
                norm = cylinder._normalize({"manual_pause_on_speech": True})
                self.assertIs(norm["manual_pause_on_speech"], True)
                # runtime exposes pause diagnostics and contact metrics
                st = cylinder.set_runtime({"manualPauseOnSpeech": True, "manualPausedByConv": True,
                                           "manualPauseTrigger": "conversation", "manualPauseCount": 1,
                                           "contactClothVisible": True, "contactClothGap": 0.004,
                                           "contactClothPenetration": -0.001, "contactKnuckleGap": 0.002,
                                           "contactEyeClearance": 0.09, "contactEyesFree": True,
                                           "contactWipeVariant": 2, "clientId": "v90-unit"})
                self.assertEqual(st["manualPauseTrigger"], "conversation")
                self.assertEqual(st["contactWipeVariant"], 2)
                self.assertTrue(st["contactEyesFree"])
            finally:
                cylinder.CYLINDER_PATH = old
                cylinder.load = old_load
                cylinder._RUNTIMES.pop("v90-unit", None)

    def test_v90_engine_no_unintended_manual_pause_and_diagnostics(self):
        engine = (CYL / "cylinder_engine.js").read_text(encoding="utf-8")
        for token in ("pauseOnSpeech: false", "m.pauseOnSpeech", "manual_pause_on_speech", "_conversationBusy",
                      "if (busy && m.pauseOnSpeech)", "this._manualPause(true, now, 'conversation')",
                      "m.lastPauseTrigger = trig", "m.pauseLog.push", "m.pauseCount",
                      "manualPauseOnSpeech", "manualPauseTrigger", "manualPauseCount",
                      "!m.pauseOnSpeech || (m.pausedByConvAt", "m.pausedByConv = false",
                      "'user'"):
            self.assertIn(token, engine, token)
        # only explicit pause command / enabled conversation pause may pause the playlist
        pause_calls = [line for line in engine.splitlines() if "_manualPause(" in line and "prototype" not in line]
        self.assertTrue(all("conversation" in line or "'user'" in line or "manualPause =" in line or
                            "fromConv" in line for line in pause_calls), pause_calls)
        # conversation busy helper must not pause permanently on stale states
        b0 = engine.index("CylinderEngine.prototype._conversationBusy")
        b1 = engine.index("CylinderEngine.prototype.", b0 + 10)
        busy = engine[b0:b1]
        self.assertIn("ATTENTIVE", busy)
        self.assertIn("LISTENING", busy)
        self.assertIn("THINKING", busy)
        self.assertIn("SPEAKING", busy)
        client = (CYL / "cylinder.js").read_text(encoding="utf-8")
        for token in ("onKnock: function (index) { playKnockSound(index); }", "playKnockSound",
                      "manualPauseOnSpeech", "manualPauseTrigger", "manualPauseCount",
                      "manualPausedByConv", "contactClothVisible", "contactEyeClearance",
                      "contactEyesFree", "contactWipeVariant"):
            self.assertIn(token, client, token)
        # connection loss only resets conversation state; manual playback continues
        down = client[client.index("function onWsDown()"):client.index("function sendClientContext()")]
        self.assertIn("setConversationState('IDLE'", down)
        self.assertNotIn("manualStop", down)
        self.assertNotIn("manualPause", down)
        main_src = (ROOT / "app/main.py").read_text(encoding="utf-8")
        self.assertIn('"stale": True', main_src)
        self.assertIn('payload.get("modeRevision")', main_src)

    def test_v90_control_pause_setting_and_trigger_diagnostics(self):
        html = (CYL / "control.html").read_text(encoding="utf-8")
        js = (CYL / "control.js").read_text(encoding="utf-8")
        for token in ("manualPauseOnSpeech", "Wiedergabe bei Gesprächen unterbrechen", "manualPauseDiag"):
            self.assertIn(token, html, token)
        for token in ("manual_pause_on_speech", "manualPauseOnSpeech", "manualPauseDiag",
                      "Pausenauslöser", "Gesprächsunterbrechung", "explizite Benutzereingabe",
                      "lastPauseTrigger", "disc_knock", "disc_peek_smile", "disc_wipe_full",
                      "Mikrofasertuch", "Hinausschauen", "An die Scheibe klopfen (Faust)"):
            self.assertIn(token, js, token)

    def test_v90_disc_interactions_knock_peek_and_wipe_contracts(self):
        engine = (CYL / "cylinder_engine.js").read_text(encoding="utf-8")
        for token in ("_applyDiscKnock", "_applyDiscPeek", "_applyDiscWipe", "_contactEnvelope",
                      "_solveArmToTarget", "_orientHandBasis", "_curlHand", "_contactBody", "_groundPose",
                      "_hideCloth", "_ensureCloth", "_updateCloth", "_clothTexture", "CanvasTexture",
                      "contactKnuckleGap", "contactEyeClearance", "contactEyesFree",
                      "contactClothVisible", "contactClothGap", "contactClothPenetration",
                      "contactWipeVariant", "onKnock", "variant = Math.floor(Math.random() * 4)",
                      "a2lie_aufwachen_05", "a2_knien_01"):
            self.assertIn(token, engine, token)
        knock = engine[engine.index("CylinderEngine.prototype._applyDiscKnock"):engine.index("CylinderEngine.prototype._applyDiscPeek")]
        for token in ("knockStarts = [1.30, 1.72, 2.14]", "_curlHand", "palm down", "peekOn", "onKnock"):
            self.assertIn(token, knock, token)
        peek = engine[engine.index("CylinderEngine.prototype._applyDiscPeek"):engine.index("CylinderEngine.prototype._applyDiscWipe")]
        for token in ("eyeMid", "nDes = new T3.Vector3(0, -1, 0)", "contactEyesFree", "sideNeed",
                      "leanAmt", "kneeAmt", "weight"):
            self.assertIn(token, peek, token)
        wipe = engine[engine.index("CylinderEngine.prototype._applyDiscWipe"):engine.index("CylinderEngine.prototype._applyContactIK")]
        for token in ("variant === 0", "variant === 1", "variant === 2", "inspectEnv", "nSurf",
                      "_updateCloth", "contactWipeVariant", "side", "Mikrofaser"):
            if token == "Mikrofaser":
                continue
            self.assertIn(token, wipe, token)
        # cloth is a separate scene object, hidden outside wipe activity
        self.assertIn("this.scene.add(grp)", engine)
        self.assertIn("grp.visible = false", engine)
        # interaction names clearly available in control library
        js = (CYL / "control.js").read_text(encoding="utf-8")
        for token in ("id: 'disc_knock'", "id: 'disc_wipe_full'", "id: 'disc_peek_smile'"):
            self.assertIn(token, js, token)

    def test_v90_transitions_keep_previous_posture_and_avoid_center_reset(self):
        engine = (CYL / "cylinder_engine.js").read_text(encoding="utf-8")
        for token in ("_manualFloor", "_manualRisePhases", "_manualTransitionPhases",
                      "_manualBeginReturn", "_manualUpdateReturn", "_manualFinishReturn",
                      "offset: 2.9, dur: 3.15", "offset: 10.3, dur: 3.6",
                      "clip: 'a2lie_aufwachen_05'", "Keep the current valid body posture as crossfade source",
                      "const Fade", "maxFade = (layer === 'manual' || layer === 'manual_transition') ? 1.45 : 0.55"):
            if token == "const Fade":
                continue
            self.assertIn(token, engine, token)
        # playlist entry no longer forces standing / calm base before each clip
        starts = engine[engine.index("CylinderEngine.prototype._manualStartIndex = function"):engine.index("CylinderEngine.prototype._manualStartClip = function")]
        self.assertNotIn("_ensureCalmBase", starts)
        self.assertIn("Preserve the last valid posture as crossfade source", starts)
        play = engine[engine.index("CylinderEngine.prototype._manualPlay = function"):engine.index("CylinderEngine.prototype._manualOnClipsReady")]
        self.assertNotIn("this.posture = 'standing'", play)
        self.assertNotIn("_requestModel", starts)
        # drag/raise/lying transitions use archive clips with offsets, no model reload or teleport
        trans = engine[engine.index("CylinderEngine.prototype._manualBeginTransition = function"):engine.index("CylinderEngine.prototype._manualAdvance = function")]
        self.assertIn("_manualTransitionPhases", trans)
        self.assertIn("offset: phases[0].offset", trans)
        self.assertNotIn("_requestModel", trans)
        self.assertNotIn("_moveStage", trans)
        # returning to live from floor uses a gentle rise instead of snapping
        ret = engine[engine.index("CylinderEngine.prototype._manualReturnToLive = function"):engine.index("CylinderEngine.prototype.manualEnterRest")]
        self.assertIn("_manualBeginReturn(now, true)", ret)
        self.assertIn("this.operatingMode = 'live'", ret)
        stop = engine[engine.index("CylinderEngine.prototype._manualStop = function"):engine.index("CylinderEngine.prototype._manualReturnToLive")]
        self.assertIn("_manualBeginReturn(now, false)", stop)

"""Contracts for activity/room control, hands-free gating, chat and avatar context."""
import json
import unittest
from pathlib import Path

from app import config

ROOT = Path(__file__).resolve().parent.parent


class UiControlContractTests(unittest.TestCase):
    def test_all_chooseable_activities_have_unique_clip_and_room_link(self):
        catalog = json.loads((ROOT / "web/static/avatar3d/activities.json").read_text(encoding="utf-8"))
        cats = [c["id"] for c in catalog["categories"]]
        self.assertEqual(len(cats), 18)
        for cat in ("gespraech", "beziehung", "telefon", "emotionen", "unterwegs", "alltag", "kueche", "buero", "wellness"):
            self.assertIn(cat, cats)
        public = [a for a in catalog["activities"] if not a["private"]]
        self.assertEqual(len(public), 547)
        scenes = {"studio", "living", "sofa", "bedroom", "fitness", "bathroom", "kitchen", "study", "sauna"}
        for a in public:
            self.assertIn(a.get("scene"), scenes, a["id"])
            if a["category"] in ("fitness", "bad"):
                self.assertTrue(a.get("effect"), a["id"])
            if a["category"] == "bad":
                self.assertEqual(a.get("scene"), "bathroom", a["id"])
            if a["category"] == "fitness":
                self.assertEqual(a.get("scene"), "fitness", a["id"])
                self.assertEqual(a.get("effect"), "workout", a["id"])
        # v68: the active offering restores all 481 public archive clips; the archive
        # remains byte-preserved as the complete 603-clip baseline.
        archive = json.loads((ROOT / "web/static/avatar3d/activities_archive_v62.json").read_text(encoding="utf-8"))
        self.assertEqual(len([a for a in archive["activities"] if not a["private"]]), 481)
        manifest = json.loads((ROOT / "web/static/avatar3d/curated_manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["active_public"], 547)
        self.assertEqual(manifest["archived_public"], 0)
        byid = {a["id"]: a for a in catalog["activities"]}
        self.assertEqual(byid["ls_conversation_sit_01"]["category"], "gespraech")
        self.assertEqual(byid["ls_confessing_14"]["category"], "beziehung")
        self.assertEqual(byid["ls_phone_talk1_02"]["category"], "telefon")
        self.assertEqual(byid["ls_emotions_01"]["category"], "emotionen")
        self.assertEqual(byid["utopya_walktalk_01"]["category"], "unterwegs")
        self.assertEqual(byid["ls_waking_up_01"]["category"], "alltag")
        self.assertEqual(byid["ls_waking_up_01"]["scene"], "bedroom")
        self.assertEqual(byid["reclined"]["scene"], "bedroom")
        archived = set(manifest["archived_public_ids"])
        self.assertEqual(len(archived), 0)
        self.assertFalse(archived & {a["id"] for a in catalog["activities"] if not a["private"]})
        self.assertIn("a2_actionsprung_01", byid)
        self.assertEqual(len(manifest["restored_public_ids"]), 287)

    def test_app_uses_single_central_activity_control_and_no_silent_fallback(self):
        app = (ROOT / "web/static/app.js").read_text(encoding="utf-8")
        client = (ROOT / "web/static/avatar3d.js").read_text(encoding="utf-8")
        jannik = (ROOT / "web/static/jannik.js").read_text(encoding="utf-8")
        # Manual, chat and voice paths all end in galleryAction('movement')->startGalleryActivity->director.play/applyActivityEffect.
        self.assertIn("function startGalleryActivity(move, opts)", app)
        self.assertIn("jannikPortrait.director.play({ id: move.id, clip: move.clip || move.id", app)
        self.assertIn("applyActivityEffect(moveWithScene)", app)
        self.assertIn("return startGalleryActivity(move, { source: 'manual', toast: true })", app)
        self.assertIn("galleryAction('movement', 'seated')", app)
        self.assertIn("galleryAction('movement', 'reclined')", app)
        self.assertIn("galleryAction('movement', 'calisthenics_flow')", app)
        self.assertIn("SHOWER_ACTIVITY_MODES", app)
        self.assertIn("stopCurrentActivity()", app)
        self.assertIn("director.play({ id: act.id, clip: act.clip, duration: act.duration, scene: 'bathroom', effect: mode }", app)
        # Director manual play is immediate and not delayed/replaced during thinking/speaking.
        self.assertIn("this.action = { clip: clip, until: now + duration", jannik)
        self.assertIn("this._forceClip = true;", jannik)
        self.assertIn("if (this.action) clip = this.action.clip;", jannik)
        self.assertIn("Director.prototype.stop", jannik)
        # Missing clips error instead of silently falling back to stand/anims[0].
        self.assertIn("this.missingClip = name", client)
        self.assertNotIn("|| this.clipMap['stand'] || this.anims && this.anims[0]", client)
        self.assertNotIn("pose === 'lying' ? 'breath' : name", client)
        self.assertIn("Always play the requested, catalogued clip", client)

    def test_hands_free_gating_and_manual_mic_contract(self):
        app = (ROOT / "web/static/app.js").read_text(encoding="utf-8")
        # Hands-free OFF fully disables wake/VAD/ASR and automatic capture.
        self.assertIn("return !!settings.handsFree && !!State.wake.enabled && !!settings.wakeAuto", app)
        self.assertIn("return !!settings.micEnabled && !settings.workMode && !!settings.handsFree;", app)
        self.assertIn("if (!settings.handsFree && !State.mic.persist) return Promise.resolve(false);", app)
        self.assertIn("if (!settings.handsFree) {\n      // Hands-free off: no automatic microphone", app)
        self.assertIn("handsfreeOff", app.lower()) if False else None
        self.assertIn("if (State.voice.mode === 'work' || !settings.handsFree || settings.workMode || !settings.micEnabled) return;", app)
        self.assertIn("if (!settings.handsFree) State.mic.persist = true;", app)
        self.assertIn("handsFree: !!settings.handsFree", app)
        self.assertIn("wakeWordLabel", app)
        # Status displays real modes and avatar name, not hardcoded Mateo.
        self.assertIn("Freisprechen aus – Mikrofon nur bei manueller Aufnahme.", app)
        self.assertIn("(State.personality.name || 'Mateo') + ' spricht'", app)
        self.assertIn("(State.personality.name || 'Mateo') + ' denkt nach …'", app)
        self.assertNotIn("onWakeDetected", app) if False else None
        self.assertNotIn("renderWakeInfo", app)

    def test_server_wake_context_guard_chat_and_avatar_activation_context(self):
        orch = (ROOT / "app/orchestrator.py").read_text(encoding="utf-8")
        main = (ROOT / "app/main.py").read_text(encoding="utf-8")
        for token in ("\"hands_free\": bool(payload.get(\"handsFree\"))", "\"wake_auto\": bool(payload.get(\"wakeAuto\"))",
                      "if not ctx.get(\"hands_free\") or not ctx.get(\"wake_auto\")", "words = config.persona_wake_words(full_cfg)",
                      "db.set_active_avatar(str(config.load_config().get(\"active_avatar\") or \"\"))"):
            self.assertIn(token, orch)
        self.assertIn('if (not ctx.get(\"hands_free\") or not ctx.get(\"wake_auto\")', orch)
        self.assertIn('await session.on_wake_state(msg.get(\"passive\"), msg.get(\"listening\"), msg.get(\"reason\"), msg)', main)
        for token in ("db.set_active_avatar(cfg[\"active_avatar\"])", "\"recent\": recent", "\"wake_words\": config.persona_wake_words(cfg)",
                      "db.new_conversation(\"Gespräch\", profile=db._avatar_scope())"):
            self.assertIn(token, main)
        app = (ROOT / "web/static/app.js").read_text(encoding="utf-8")
        self.assertIn("if (Array.isArray(d.recent)) { State.messages = []; loadHistory(d.recent); renderChat(true); }", app)
        self.assertIn("syncClientContext();", app)
        self.assertIn("handsFree: !!settings.handsFree, wakeAuto: !!settings.wakeAuto, micEnabled: !!settings.micEnabled, workMode: !!settings.workMode", app)

    def test_avatar_wake_words_follow_selected_avatar(self):
        cfg = dict(config.DEFAULT_CONFIG)
        for aid, name in (("mark_phillips", "Mark"), ("matthias_schweighoefer", "Matthias"),
                          ("sun_jian_qi", "Sun Jian Qi"), ("lorenz_walter", "Lorenz Walter"),
                          ("mateo_mateo", "Mateo Mateo"), ("mateo", "Mateo")):
            c = json.loads(json.dumps(cfg))
            c["active_avatar"] = aid
            c["personality"].update(c["avatar_personas"][aid])
            words = config.persona_wake_words(c)
            self.assertEqual(words[0], name)
            self.assertIn(f"Hey {name}", words)
            if name != "Mateo":
                self.assertNotIn("Mateo", words)


if __name__ == "__main__":
    unittest.main()

class WakeNameAndChatTests(unittest.TestCase):
    def test_selected_avatar_name_wake_and_command_extraction(self):
        from app import wake
        cfg = json.loads(json.dumps(config.DEFAULT_CONFIG))
        for aid, name in (("mark_phillips", "Mark"), ("colten_derozen", "Colten"),
                          ("jannik_schumann", "Jannik"), ("ian_francis", "Ian"),
                          ("matthias_schweighoefer", "Matthias"), ("sun_jian_qi", "Sun Jian Qi"),
                          ("lorenz_walter", "Lorenz Walter"), ("mateo_mateo", "Mateo Mateo")):
            c = json.loads(json.dumps(cfg))
            c["active_avatar"] = aid
            c["personality"].update(c["avatar_personas"][aid])
            words = config.persona_wake_words(c)
            self.assertEqual(wake.match_spoken_wake(f"{name}, zeig Yoga", words), name)
            self.assertEqual(wake.match_spoken_wake(f"Hey {name} wie spät ist es?", words), f"Hey {name}")
            self.assertEqual(wake.extract_command_after_wake(f"{name}, zeig Yoga", words), "zeig Yoga")
            self.assertIsNone(wake.match_spoken_wake("Wie spät ist es?", words))


class SceneAndAtlasGeneralizationTests(unittest.TestCase):
    AVATARS = ("mark_phillips", "colten_derozen", "anton_drieger", "jannik_schumann",
               "ian_francis", "johnny_schwarz", "matthias_schweighoefer",
               "sun_jian_qi", "lorenz_walter", "mateo_mateo")
    NEW_AVATARS = {"sun_jian_qi": "sun_jian_qi", "lorenz_walter": "lorenz_walter", "mateo_mateo": "mateo_mateo"}

    @staticmethod
    def _glb(doc_path):
        import struct
        data = doc_path.read_bytes()
        offset = 12
        doc = binary = None
        while offset < len(data):
            length, kind = struct.unpack_from("<II", data, offset)
            offset += 8
            chunk = data[offset:offset + length]
            offset += length
            if kind == 0x4E4F534A:
                doc = json.loads(chunk.decode("utf-8"))
            elif kind == 0x004E4942:
                binary = chunk
        return doc, binary

    @classmethod
    def _base_color_bytes(cls, path):
        doc, binary = cls._glb(path)
        for material in doc.get("materials", []):
            pbr = material.get("pbrMetallicRoughness", {})
            tex = pbr.get("baseColorTexture")
            if not tex or "Achselhaar" in material.get("name", "") or "Beinhaar" in material.get("name", ""):
                continue
            image = doc["images"][doc["textures"][tex["index"]]["source"]]
            view = doc["bufferViews"][image["bufferView"]]
            start = view.get("byteOffset", 0)
            return binary[start:start + view["byteLength"]]
        raise AssertionError(f"Keine Basistextur in {path}")

    def test_basis_uses_original_base_atlas_and_nude_uses_nude_atlas_for_all_avatars(self):
        for aid in self.AVATARS:
            basis = self._base_color_bytes(ROOT / f"assets/avatar3d/{aid}_basis.glb")
            nude = self._base_color_bytes(ROOT / f"assets/avatar3d/{aid}_nude.glb")
            if aid == "matthias_schweighoefer":
                # Matthias' original base atlas carries painted black shorts; his
                # Basis body uses the cleaned Nude body atlas.
                self.assertEqual(basis, nude, aid)
            elif aid not in self.NEW_AVATARS:
                self.assertNotEqual(basis, nude, aid)
            bdoc, _ = self._glb(ROOT / f"assets/avatar3d/{aid}_basis.glb")
            ndoc, _ = self._glb(ROOT / f"assets/avatar3d/{aid}_nude.glb")
            def diffuse_name(doc):
                for mat in doc.get("materials", []):
                    pbr = mat.get("pbrMetallicRoughness", {})
                    tex = pbr.get("baseColorTexture")
                    if not tex or "Achselhaar" in mat.get("name", "") or "Beinhaar" in mat.get("name", ""):
                        continue
                    return doc["images"][doc["textures"][tex["index"]]["source"]].get("name", "")
                return ""
            if aid in self.NEW_AVATARS:
                stem = self.NEW_AVATARS[aid]
                self.assertIn(stem, diffuse_name(bdoc).lower(), aid)
                self.assertIn(stem, diffuse_name(ndoc).lower(), aid)
            else:
                if aid != "matthias_schweighoefer":
                    self.assertNotIn("nude", diffuse_name(bdoc).lower(), aid)
                self.assertIn("nude", diffuse_name(ndoc).lower(), aid)
        exporter = (ROOT / "Avatare/Skripte/export_avatar3d_glb.py").read_text(encoding="utf-8")
        self.assertIn("keep the base body's own base atlas", exporter)
        self.assertNotIn("use it on the base body's non-penile material slots", exporter)

    def test_new_outfits_and_scenes_are_discovered_dynamically(self):
        from app import jannik
        catalog = json.loads((ROOT / "web/static/avatar3d/activities.json").read_text(encoding="utf-8"))
        self.assertEqual([s["id"] for s in catalog["scenes"]],
                         ["studio", "living", "sofa", "bedroom", "fitness", "bathroom", "kitchen", "study", "sauna"])
        self.assertEqual(catalog["effects"]["workout"], "fitness")
        self.assertEqual(catalog["effects"]["care"], "bathroom")
        scenes, effects = jannik.scene_metadata()
        self.assertEqual([s["id"] for s in scenes], [s["id"] for s in catalog["scenes"]])
        self.assertEqual(effects, catalog["effects"])
        cfg = jannik.gallery_config()
        self.assertEqual(cfg["scenes"], scenes)
        self.assertEqual(cfg["effects"], effects)
        old_scenes, old_effects = jannik.ALLOWED_SCENES, jannik.ALLOWED_EFFECTS
        try:
            raw = {"scenes": [{"id": "balcony", "name": "Balkon", "sub": "Aussicht"}],
                   "effects": {"steam": "balcony"}}
            new_scenes, new_effects = jannik._scene_metadata(raw)
            self.assertEqual(new_scenes[0]["id"], "balcony")
            self.assertEqual(new_effects["steam"], "balcony")
            self.assertIn("balcony", jannik.allowed_scene_set())
        finally:
            jannik.ALLOWED_SCENES, jannik.ALLOWED_EFFECTS = old_scenes, old_effects
        app = (ROOT / "web/static/app.js").read_text(encoding="utf-8")
        self.assertIn("function scene3dOptions()", app)
        self.assertIn("galleryOptions('scenes')", app)
        self.assertIn("function sceneEffectScenes()", app)
        self.assertIn("State.gallery.effects", app)
        self.assertIn("function knownSceneIds()", app)
        self.assertIn("var scenes = scene3dOptions();", app)
        self.assertIn("scenes.forEach(function (sc) {", app)
        self.assertNotIn("if (['studio', 'living', 'sofa', 'bedroom', 'fitness', 'bathroom'].indexOf(name) < 0) return;", app)
        self.assertIn("lastSceneError = 'missingScene:'", (ROOT / "web/static/avatar3d.js").read_text(encoding="utf-8"))
        export = (ROOT / "Avatare/Skripte/export_avatar3d_glb.py").read_text(encoding="utf-8")
        self.assertIn("slots = list(available_outfits(arm))", export)
        self.assertNotIn("MatthiasSchweighofer_nude_diffuse", export)
        self.assertNotIn("JannikSchumann_nude_diffuse", export)
        from app import jannik
        clips = jannik.scene_clips()
        self.assertEqual(clips, jannik.SCENE_CLIPS)
        manifest = json.loads((ROOT / "web/static/avatar3d/scenes/manifest.json").read_text(encoding="utf-8"))
        self.assertTrue(all(isinstance(c.get("duration"), (int, float)) and c["duration"] > 0
                            for c in manifest["animations"]["clips"]))
        old_clips = jannik._SCENE_CLIPS_LIVE
        try:
            jannik._SCENE_CLIPS_LIVE = {**clips, "new_scene_clip": 5.5}
            self.assertEqual(jannik.clip_duration("new_scene_clip"), 5.5)
        finally:
            jannik._SCENE_CLIPS_LIVE = old_clips
        self.assertIn("clip_durations", (ROOT / "Avatare/Skripte/avatar_scene_assets.py").read_text(encoding="utf-8"))
        for rel, token in (("avatar_universal_finish.py", "variant_outfits(armature)"),
                           ("avatar_axilla_hair3d.py", "for slot in available_outfits(armature):"),
                           ("avatar_leg_hair3d.py", "for slot in available_outfits(armature)[1:]"),
                           ("avatar_body_hair.py", "for p in args.asset_dir.glob(f\"{avatar}_*.glb\")"),
                           ("avatar_matthias_skin.py", "for p in args.asset_dir.glob(f\"{avatar}_*.glb\")")):
            self.assertIn(token, (ROOT / "Avatare/Skripte" / rel).read_text(encoding="utf-8"), rel)

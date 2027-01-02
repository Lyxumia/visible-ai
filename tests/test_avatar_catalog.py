import json
import os
from pathlib import Path
import struct
import unittest
from unittest.mock import patch

import numpy as np
from app import config, jannik, tts

ROOT = Path(__file__).resolve().parent.parent


def glb_animation_names(path: Path) -> list[str]:
    data = path.read_bytes()
    magic, version, length = struct.unpack_from("<III", data, 0)
    assert magic == 0x46546C67 and version == 2
    offset = 12
    while offset < len(data):
        clen, ctype = struct.unpack_from("<II", data, offset)
        offset += 8
        chunk = data[offset:offset + clen]
        offset += clen
        if ctype == 0x4E4F534A:
            doc = json.loads(chunk.decode("utf-8"))
            return [a.get("name") for a in doc.get("animations", [])]
    raise AssertionError("no JSON chunk")


class _TempJson:
    """Small context helper exposing temporary JSON file content with a path-like open()."""
    def __init__(self, payload):
        import tempfile
        handle = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8")
        json.dump(payload, handle, ensure_ascii=False)
        handle.close()
        self._path = Path(handle.name)
    def __fspath__(self):
        return str(self._path)
    def read_text(self, encoding="utf-8"):
        return self._path.read_text(encoding=encoding)


class ActivityCatalogTests(unittest.TestCase):
    def setUp(self):
        self.catalog = json.loads((ROOT / "web/static/avatar3d/activities.json").read_text(encoding="utf-8"))
        self.ids = [a["id"] for a in self.catalog["activities"]]

    def test_catalog_covers_all_animation_packages_without_duplicates(self):
        base_packs = ("web/static/avatar3d/animations.glb", "web/static/avatar3d/animations_extra.glb",
                      "web/static/avatar3d/animations_scenes.glb",
                      "web/static/avatar3d/animations_library.glb",
                      "assets/avatar3d/animations_private.glb")
        expected_base = []
        for rel in base_packs:
            names = glb_animation_names(ROOT / rel)
            self.assertEqual(len(names), len(set(names)), f"duplicate clip in {rel}")
            expected_base.extend(names)
        self.assertEqual(len(expected_base), len(set(expected_base)), "clip duplicates across packages")
        self.assertEqual(len(expected_base), 643)
        v70_names = glb_animation_names(ROOT / "web/static/avatar3d/animations_v70.glb")
        self.assertEqual(len(v70_names), len(set(v70_names)))
        self.assertEqual(len(v70_names), 53)
        expected = list(dict.fromkeys(expected_base + v70_names))
        self.assertEqual(len(expected), 696)
        self.assertFalse(set(expected_base) & set(v70_names))
        # Sanierung v62: the full v53 catalogue is archived; the active catalogue is a
        # reviewed subset (105 public + 41 private) whose clips all exist in the packs.
        archive = json.loads((ROOT / "web/static/avatar3d/activities_archive_v62.json").read_text(encoding="utf-8"))
        self.assertEqual(len(archive["activities"]), 603)
        used = {}
        for item in archive["activities"]:
            clip = item.get("clip", item["id"])
            self.assertIn(clip, expected_base, item["id"])
            used.setdefault(clip, []).append(item["id"])
        # The v62 archive is the preserved 603-entry baseline (481 public +
        # private_01..122); private_123..162 were imported later and exist only
        # in the active catalogue. Together archive + active cover every clip
        # in all base packages (crossleg stays the documented rascgal_sit_10 remap).
        active_clips = {item.get("clip", item["id"]) for item in self.catalog["activities"]}
        missing_from_both = sorted((set(expected_base) - {"crossleg"}) - set(used) - active_clips)
        self.assertEqual(missing_from_both, [], "archive+active must cover every base clip")
        self.assertEqual(len(self.ids), len(set(self.ids)))
        self.assertEqual(len(self.ids), 709)
        self.assertEqual(len([a for a in self.catalog["activities"] if not a["private"]]), 547)
        self.assertEqual(len([a for a in self.catalog["activities"] if a["private"]]), 162)
        active_used = {}
        for item in self.catalog["activities"]:
            clip = item.get("clip", item["id"])
            self.assertIn(clip, expected, item["id"])
            active_used.setdefault(clip, []).append(item["id"])
        # v68 restores rascgal_sit_10 as its own archive activity; crossleg keeps
        # its established remap to the same clip (no archive activity is dropped).
        self.assertEqual(sorted(active_used["rascgal_sit_10"]), ["crossleg", "rascgal_sit_10"])
        library_names = set(glb_animation_names(ROOT / "web/static/avatar3d/animations_library.glb"))
        self.assertEqual(len(library_names), 394)
        for name in library_names:
            self.assertEqual(len(used[name]), 1, f"library clip {name} must map to exactly one activity: {used.get(name)}")
        by_id = {a["id"]: a for a in archive["activities"]}
        active_by_id = {a["id"]: a for a in self.catalog["activities"]}
        self.assertEqual(by_id["bad_shower"]["clip"], "ds_getready_shower")
        self.assertEqual(by_id["bad_hair"]["clip"], "ls_date_brushing_hair")
        self.assertEqual(by_id["bad_bath"]["clip"], "ls_date_bathtub_talk")
        self.assertEqual(by_id["bad_shave"]["clip"], "ds_getready_02")
        self.assertEqual(by_id["bad_care"]["clip"], "ds_getready_01")
        self.assertEqual(by_id["bad_shave_talk"]["clip"], "ds_getready_03")
        self.assertEqual(by_id["bad_stubble_check_01"]["clip"], "ds_getready_need_shave_01")
        self.assertEqual(by_id["bad_stubble_check_02"]["clip"], "ds_getready_need_shave_02")
        self.assertEqual(by_id["bad_shaving"]["clip"], "ls_date_shaving")
        self.assertEqual(by_id["bad_leg_waxing"]["clip"], "ls_date_leg_waxing")
        self.assertEqual(by_id["ls_date_mirror"]["clip"], "ls_date_mirror")
        self.assertEqual(by_id["fitness_dumbbell"]["clip"], "rascgal_workout_03")
        self.assertEqual(by_id["fitness_curl_sitting"]["clip"], "rascgal_workout_01")
        self.assertEqual(by_id["fitness_curl_talking"]["clip"], "rascgal_workout_02")
        self.assertEqual(by_id["fitness_deadlift"]["clip"], "eliza_deadlift")
        self.assertEqual(by_id["fitness_squats"]["clip"], "eliza_squats")
        for retired in ("bad_soap", "bad_rinse", "fitness_kettlebell", "fitness_circuit"):
            self.assertNotIn(retired, active_by_id)

    def test_every_activity_has_category_and_unique_activation_words(self):
        categories = {c["id"] for c in self.catalog["categories"]}
        self.assertEqual(len(categories), 18)
        for _cat in ("bad", "gespraech", "beziehung", "telefon", "emotionen", "unterwegs", "alltag", "kueche", "buero", "wellness"):
            self.assertIn(_cat, categories)
        self.assertEqual(next(c for c in self.catalog["categories"] if c["id"] == "bad")["name"], "Bad & Pflege")
        self.assertEqual(next(c for c in self.catalog["categories"] if c["id"] == "gespraech")["name"], "Gespräch & Kommunikation")
        # Every non-private activity has a deliberate room/effect link.
        for item in self.catalog["activities"]:
            if item["private"]:
                self.assertIsNone(item.get("scene"))
                self.assertIsNone(item.get("effect"))
            else:
                self.assertIn(item.get("scene"), {"studio", "living", "sofa", "bedroom", "fitness", "bathroom", "kitchen", "study", "sauna"}, item["id"])
                if item["category"] in ("fitness", "bad"):
                    self.assertTrue(item.get("effect"), item["id"])
                if item.get("scene") == "sauna" or item["id"].startswith("w70_"):
                    self.assertEqual(item.get("required_outfit"), "basis", item["id"])
                    self.assertEqual(item.get("outfits"), ["basis"], item["id"])
        owners = {}
        for item in self.catalog["activities"]:
            self.assertIn(item["category"], categories, item["id"])
            self.assertTrue(item["command"].strip(), item["id"])
            self.assertTrue(item["alternatives"], item["id"])
            self.assertEqual(item["private"], item["category"] in ("privat", "nude"), item["id"])
            if item["private"]:
                self.assertEqual(item["category"], "nude", item["id"])
                self.assertEqual(item.get("required_outfit"), "nude", item["id"])
            for phrase in [item["command"], *item["alternatives"]]:
                key = jannik.phrase_key(phrase)
                self.assertTrue(key, (item["id"], phrase))
                self.assertNotIn(key, owners, f"ambiguous phrase {phrase!r}: {item['id']} vs {owners.get(key)}")
                owners[key] = item["id"]
        # German number words normalize to the same activation key as digits.
        self.assertEqual(jannik.phrase_key("Koya Tanz zwei"), jannik.phrase_key("Koya Tanz 2"))

    def test_gallery_config_includes_all_ten_avatars_and_all_four_looks(self):
        with patch.dict(os.environ, {"VISIBLE_AVATARS_3D": "1"}):
            cfg = jannik.gallery_config()
        ids = [a["id"] for a in cfg["avatars"]]
        self.assertIn("matthias_schweighoefer", ids)
        for aid in ("sun_jian_qi", "lorenz_walter", "mateo_mateo"):
            self.assertIn(aid, ids)
        self.assertNotIn("mateo_busch", ids)
        self.assertEqual(len(ids), 10)
        for av in ids:
            looks = cfg["outfits_by_avatar"][av]
            self.assertEqual([o["id"] for o in looks], ["alltag", "sport", "nude", "basis"], av)
            self.assertEqual([o["private_only"] for o in looks], [False, False, True, True], av)
        for av in ids:
            for slug in ("alltag", "sport", "nude", "basis"):
                self.assertTrue((ROOT / f"assets/avatar3d/{av}_{slug}.glb").is_file(), (av, slug))
        self.assertEqual(len(cfg["movements"]), 547)
        self.assertEqual(len(cfg["private_movements"]), 162)
        self.assertEqual(cfg["bathroom_outfit"], "basis")
        self.assertEqual(cfg["sauna_outfit"], "basis")
        self.assertEqual(cfg["sauna_required_outfit"], "basis")
        self.assertEqual({m["category"] for m in cfg["movements"]} | {"nude"},
                         {c["id"] for c in cfg["activity_categories"]})
        self.assertTrue(all(m.get("required_outfit") == "nude" for m in cfg["private_movements"]))
        for item in cfg["movements"]:
            self.assertIn("command", item)
            self.assertIn("alternatives", item)
            self.assertEqual(item["customized"], False)

    def test_schneidersitz_uses_rascgal_sit_10_and_keeps_name_and_command(self):
        by_id = {a["id"]: a for a in self.catalog["activities"]}
        cross = by_id["crossleg"]
        self.assertEqual(cross["id"], "crossleg")
        self.assertEqual(cross["name"], "Schneidersitz")
        self.assertEqual(cross["clip"], "rascgal_sit_10")
        self.assertEqual(cross["duration"], 3.03)
        self.assertEqual(cross["command"], "Setz dich in den Schneidersitz")
        self.assertIn("Schneidersitz", cross["alternatives"])
        # Besides Schneidersitz only the new scene/care entries map directly to generated/pack clips;
        # every original animation keeps its own clip.
        remapped = {k: v["clip"] for k, v in by_id.items() if v.get("clip") and v["clip"] != k}
        expected_remap = {
            "crossleg": "rascgal_sit_10",
            "bad_shower": "ds_getready_shower", "bad_hair": "ls_date_brushing_hair",
            "bad_bath": "ls_date_bathtub_talk",
            "bad_choosing_clothes": "ls_date_choosing_clothes",
            "fitness_deadlift": "eliza_deadlift",
            "fitness_squats": "eliza_squats",
            "bad_bathtub_phone": "ls_date_bathtub_text", "bad_bathtub_relax": "ls_date_bathtub_listen",
            "bad_care": "ds_getready_01", "bad_shave": "ds_getready_02", "bad_shave_talk": "ds_getready_03",
            "bad_shaving": "ls_date_shaving", "bad_leg_waxing": "ls_date_leg_waxing",
            "bad_stubble_check_01": "ds_getready_need_shave_01",
            "bad_stubble_check_02": "ds_getready_need_shave_02",
            "fitness_curl_sitting": "rascgal_workout_01",
            "fitness_curl_talking": "rascgal_workout_02",
            "fitness_dumbbell": "rascgal_workout_03",
        }
        for restored_id in ("bad_stubble_check_01", "bad_stubble_check_02", "bad_leg_waxing",
                            "bad_shaving", "bad_bathtub_phone", "bad_bathtub_relax",
                            "bad_shave", "bad_shave_talk", "bad_care",
                            "fitness_curl_sitting", "fitness_curl_talking", "fitness_dumbbell"):
            self.assertIn(restored_id, by_id)
        self.assertEqual({k: v for k, v in remapped.items() if k in expected_remap}, expected_remap)
        sauna_remaps = {k: v for k, v in remapped.items() if k.startswith("w70_")}
        self.assertEqual(len(sauna_remaps), 13)
        for k in sauna_remaps:
            self.assertNotIn(k, expected_remap)
        self.assertEqual(set(remapped) - set(expected_remap) - set(sauna_remaps), set())
        archive_by_id = {a["id"]: a for a in json.loads((ROOT / "web/static/avatar3d/activities_archive_v62.json").read_text(encoding="utf-8"))["activities"]}
        self.assertEqual(archive_by_id["rascgal_sit_10"]["name"], "RASCGAL Sitzen 10")
        clean = jannik.effective_activities({})
        clean_by_id = {a["id"]: a for a in clean}
        self.assertEqual(clean_by_id["crossleg"]["clip"], "rascgal_sit_10")
        self.assertIn("rascgal_sit_10", clean_by_id)
        cfg = jannik.gallery_config({})
        move = next(m for m in cfg["movements"] if m["id"] == "crossleg")
        self.assertEqual((move["name"], move["clip"], move["duration"], move["command"]),
                         ("Schneidersitz", "rascgal_sit_10", 3.03, "Setz dich in den Schneidersitz"))
        # Server-side legacy/gallery frame validation accepts the replacement clip.
        frame = jannik.frame_request({"avatar": "jannik_schumann", "outfit": "alltag", "view": "full",
                                      "clip": "rascgal_sit_10", "time": 0.5, "clock": 1, "mouth": [0, 0, 0]},
                                     gallery=True)
        self.assertEqual(frame["clip"], "rascgal_sit_10")

    def test_override_validation_persists_effective_words_and_rejects_duplicates(self):
        clean = jannik.apply_activity_override({}, {"id": "stand", "command": "Steh ganz still",
                                                   "alternatives": ["Ganz still stehen", "Bleib ruhig"]})
        cfg = jannik.gallery_config(clean)
        stand = next(m for m in cfg["movements"] if m["id"] == "stand")
        self.assertEqual(stand["command"], "Steh ganz still")
        self.assertEqual(stand["alternatives"], ["Ganz still stehen", "Bleib ruhig"])
        self.assertTrue(stand["customized"])
        self.assertEqual(stand["default_command"], "Steh ruhig")
        with self.assertRaisesRegex(ValueError, "belegt"):
            jannik.apply_activity_override(clean, {"id": "weight_shift", "command": "Yoga", "alternatives": []})
        with self.assertRaisesRegex(ValueError, "leer"):
            jannik.apply_activity_override(clean, {"id": "weight_shift", "command": "  ", "alternatives": []})
        reset = jannik.apply_activity_override(clean, {"id": "stand", "reset": True})
        stand2 = next(m for m in jannik.gallery_config(reset)["movements"] if m["id"] == "stand")
        self.assertEqual(stand2["command"], "Steh ruhig")
        self.assertFalse(stand2["customized"])

    def test_scene_vfx_catalog_metadata_is_global_and_playlist_schedule_ready(self):
        scene_ids = {"fitness", "bathroom"}
        effects = {"workout", "run", "hair", "soap", "rinse", "bath", "shave", "care", "brush"}
        by_id = {a["id"]: a for a in self.catalog["activities"]}
        expected = {
            "fitness_deadlift": ("fitness", "workout"),
            "fitness_squats": ("fitness", "workout"),
            "bad_shower": ("bathroom", "run"), "bad_hair": ("bathroom", "brush"),
            "bad_bath": ("bathroom", "bath"),
            "bad_choosing_clothes": ("bathroom", "care"),
        }
        for cid, (scene, effect) in expected.items():
            item = by_id[cid]
            self.assertEqual((item.get("scene"), item.get("effect")), (scene, effect), cid)
            self.assertFalse(item.get("private"), cid)
            self.assertEqual(item.get("category"), "fitness" if scene == "fitness" else "bad", cid)
            self.assertTrue(item["command"].strip() and item["alternatives"], cid)
        cfg = jannik.gallery_config({})
        public = {m["id"]: m for m in cfg["movements"]}
        private_ids = {m["id"] for m in cfg["private_movements"]}
        for cid, (scene, effect) in expected.items():
            self.assertIn(cid, public)
            self.assertNotIn(cid, private_ids)
            self.assertEqual((public[cid].get("scene"), public[cid].get("effect")), (scene, effect))
            self.assertGreaterEqual(public[cid]["duration"], 2.3, cid)
            frame = jannik.frame_request({"avatar": "mateo_mateo", "outfit": "alltag", "view": "full",
                                          "clip": public[cid]["clip"], "time": 0.5, "clock": 1,
                                          "mouth": [0, 0, 0]}, gallery=True)
            self.assertEqual(frame["clip"], public[cid]["clip"])
        for public_item in cfg["movements"]:
            self.assertNotIn(public_item["id"], private_ids)
        # Every metadata value is in the validated allow-list and future schedules/playlists can
        # group by category/scene/effect without private-only gates for these entries.
        self.assertEqual({by_id[cid]["scene"] for cid in expected}, scene_ids)
        self.assertTrue({by_id[cid]["effect"] for cid in expected}
                        <= effects | {"workout"})
        self.assertTrue({"workout", "run", "brush", "bath", "care"}
                        <= {by_id[cid]["effect"] for cid in expected})
        self.assertEqual({by_id[cid]["scene"] for cid in expected}, {"fitness", "bathroom"})
        # Invalid scene/effect metadata is rejected by catalog validation.
        raw = (ROOT / "web/static/avatar3d/activities.json").read_text(encoding="utf-8")
        tampered = json.loads(raw)
        tampered["activities"][-1]["scene"] = "unbekannt"
        with patch.object(jannik, "_ACTIVITY_CATALOG", None), patch.object(jannik, "ACTIVITY_CATALOG_PATH", _TempJson(tampered)):
            with self.assertRaisesRegex(ValueError, "Unbekannte Szene"):
                jannik._catalog()
        jannik._ACTIVITY_CATALOG = None

    def test_scene_animation_glb_and_web_scene_sources(self):
        data = (ROOT / "web/static/avatar3d/animations_scenes.glb").read_bytes()
        self.assertEqual(struct.unpack_from("<I", data, 0)[0], 0x46546C67)
        clen, ctype = struct.unpack_from("<II", data, 12)
        self.assertEqual(ctype, 0x4E4F534A)
        doc = json.loads(data[20:20 + clen].decode("utf-8"))
        names = [a["name"] for a in doc["animations"]]
        self.assertEqual(names, ["rascgal_workout_01", "rascgal_workout_02", "rascgal_workout_03",
                                 "ds_getready_01", "ds_getready_02", "ds_getready_03"])
        durations = {}
        for anim in doc["animations"]:
            self.assertGreater(len(anim["channels"]), 300, anim["name"])
            self.assertEqual(len(anim["channels"]), manifest_channels := len(doc["animations"][0]["channels"]), anim["name"])
            # verify accessor timing bounds
            times = set()
            for ch in anim["channels"]:
                samp = anim["samplers"][ch["sampler"]]
                acc = doc["accessors"][samp["input"]]
                times.add(round(acc["max"][0], 3))
            durations[anim["name"]] = max(times)
        for name, expected in jannik.SCENE_CLIPS.items():
            self.assertAlmostEqual(durations[name], expected, places=2, msg=name)
        client = (ROOT / "web/static/avatar3d.js").read_text(encoding="utf-8")
        for token in ("animations_scenes.glb", "addGroup('fitness'", "addGroup('bathroom'",
                      "gym_rubber.png", "bath_floor_mosaic.png", "bath_wall_mosaic.png",
                      "poster_1.png", "timer_face.png", "setSceneEffect", "_buildRazor",
                      "razorGroup", "bathFx", "gym.beltTex", "gym.pressBar", "gym.rowerSeat",
                      "gym.bikeCrank", "Outer", "addGroup('studio'", "addGroup('living'",
                      "addGroup('sofa'", "addGroup('bedroom'"):
            if token == "Outer":
                continue
            self.assertIn(token, client)
        self.assertNotIn("Crosstrainer", client)  # missing asset is documented, never faked
        app = (ROOT / "web/app.js").read_text(encoding="utf-8")
        for token in ("applyActivityEffect", "sceneEffectMode", "setSceneEffect", "'bathroom'",
                      "Fitnessstudio", "Badezimmer", "SHOWER_EFFECTS"):
            self.assertIn(token, app)
        self.assertIn("Fitnessstudio", (ROOT / "web/index.html").read_text(encoding="utf-8"))
        self.assertIn("Badezimmer", (ROOT / "web/index.html").read_text(encoding="utf-8"))
        manifest = json.loads((ROOT / "web/static/avatar3d/scenes/manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["animations"]["file"], "animations_scenes.glb")
        self.assertEqual(manifest["animations"]["channels_per_clip"], len(doc["animations"][0]["channels"]))
        self.assertEqual([c["name"] for c in manifest["animations"]["clips"]], names)
        self.assertEqual(manifest["diagnostics"]["getready_clip_resources"], 6)
        self.assertEqual(manifest["diagnostics"]["getready_compatible"], 6)
        self.assertEqual(len(manifest["diagnostics"]["getready_rejected"]), 0)
        missing = manifest["diagnostics"]["missing_devices"]
        self.assertIn("Crosstrainer", missing["crosstrainer"])
        self.assertIn("Kein Crosstrainer-Paket", missing["crosstrainer"])
        self.assertIn("Hantel-Bizeps-Curl", missing["equipment_specific_animations"])
        self.assertIn("kein DDS", missing["razor_geometry"])
        self.assertIn("Partikel", missing["water_steam_audio"])
        self.assertIn("SHOWER", missing["bath_shower_animation"])
        self.assertIn("animations_library.glb", missing["bath_shower_animation"])
        self.assertIn("Rasierclips", missing["razor_animation"])
        self.assertTrue(manifest["source_policies"]["no_body_hair_or_avatar_master_changes"])
        for tex in ("gym_rubber.png", "bath_floor_mosaic.png", "bath_wall_mosaic.png",
                    "bath_shower_mosaic.png", "poster_1.png", "poster_2.png", "poster_3.png", "timer_face.png"):
            self.assertTrue((ROOT / "web/static/avatar3d/scenes" / tex).is_file(), tex)
            self.assertGreater(manifest["textures"][tex]["bytes"], 1000)
            self.assertEqual(len(manifest["textures"][tex]["sha256_package"]), 64)
        script = (ROOT / "Avatare/Skripte/avatar_scene_assets.py").read_text(encoding="utf-8")
        for token in ("decode_dst", "DST5", "build_textures", "build_animations", "missing_devices",
                      "crosstrainer", "getready_rejected", "bath_shower_animation", "razor_animation"):
            self.assertIn(token, script)
        self.assertNotIn("if False", script)

    def test_matthias_registry_persona_voice_and_new_avatar_sources(self):
        from Avatare.Skripte import avatar_state
        self.assertEqual(len(avatar_state.AVATARS), 10)
        self.assertEqual(avatar_state.quick_switch(avatar_state.AvatarState(), 7).avatar_id, "matthias_schweighoefer")
        self.assertEqual(avatar_state.quick_switch(avatar_state.AvatarState(), "Matthias Schweighofer").avatar_id,
                         "matthias_schweighoefer")
        self.assertEqual(avatar_state.quick_switch(avatar_state.AvatarState(), 10).avatar_id, "mateo_mateo")
        self.assertIn("matthias_schweighoefer", config.load_config()["avatar_personas"])
        self.assertIn("matthias_schweighoefer", tts._VOICE_DSP)
        for aid, name in (("sun_jian_qi", "Sun Jian Qi"), ("lorenz_walter", "Lorenz Walter"),
                          ("mateo_mateo", "Mateo Mateo")):
            self.assertIn(aid, config.load_config()["avatar_personas"])
            self.assertIn(aid, tts._VOICE_DSP)
            self.assertEqual(avatar_state.quick_switch(avatar_state.AvatarState(), name).avatar_id, aid)
        sims = Path.home() / "Documents/Electronic Arts/Die Sims 4/Avatare/Matthias Schweighöfer"
        if sims.is_dir():
            for slot, slug in (("Alltag", "alltag"), ("Sport", "sport"), ("Nude", "nude")):
                for suffix in (".dae", "_diffuse.png", "_normalmap.png", "_specular.png"):
                    self.assertTrue((sims / slot / f"MatthiasSchweighofer_{slug}{suffix}").is_file(), (slot, suffix))

    def test_web_asset_copies_and_build_versions_consistent(self):
        for left, right in (("web/app.js", "web/static/app.js"), ("web/index.html", "web/static/index.html"),
                            ("web/styles.css", "web/static/styles.css")):
            self.assertEqual((ROOT / left).read_text(encoding="utf-8"), (ROOT / right).read_text(encoding="utf-8"), left)
        index = (ROOT / "web/index.html").read_text(encoding="utf-8")
        sw = (ROOT / "web/sw.js").read_text(encoding="utf-8")
        appjs = (ROOT / "web/static/app.js").read_text(encoding="utf-8")
        self.assertIn(f'<meta name="mateo-build" content="{config.WEB_BUILD}">', index)
        self.assertIn(f"var VERSION = '{config.WEB_BUILD}';", sw)
        self.assertIn(f"var CLIENT_BUILD = '{config.WEB_BUILD}';", appjs)
        for asset in ("app.js", "jannik.js", "avatar3d.js", "styles.css"):
            self.assertIn(f"/static/{asset}?v=", index, asset)
            self.assertIn(f"/static/{asset}?v=", sw, asset)

    def test_all_avatar_glbs_use_matte_skin_without_legacy_roughness_atlas(self):
        avatars = ("mark_phillips", "colten_derozen", "anton_drieger", "jannik_schumann",
                   "ian_francis", "johnny_schwarz", "matthias_schweighoefer",
                   "sun_jian_qi", "lorenz_walter", "mateo_mateo")
        for avatar in avatars:
            for outfit in ("alltag", "sport", "nude", "basis"):
                path = ROOT / f"assets/avatar3d/{avatar}_{outfit}.glb"
                data = path.read_bytes()
                offset = 12
                doc = None
                while offset < len(data):
                    clen, ctype = struct.unpack_from("<II", data, offset)
                    offset += 8
                    chunk = data[offset:offset + clen]
                    offset += clen
                    if ctype == 0x4E4F534A:
                        doc = json.loads(chunk.decode("utf-8"))
                        break
                self.assertIsNotNone(doc, path)
                self.assertTrue(doc.get("materials"), path)
                for material in doc["materials"]:
                    pbr = material.get("pbrMetallicRoughness", {})
                    self.assertNotIn("metallicRoughnessTexture", pbr, path)
                    self.assertEqual(pbr.get("metallicFactor"), 0, path)
                    self.assertAlmostEqual(pbr.get("roughnessFactor"), 0.8, places=4, msg=str(path))
                    if ("Achselhaar 3D" not in material.get("name", "")
                            and "Beinhaar 3D" not in material.get("name", "")):
                        self.assertIn("baseColorTexture", pbr, path)

    def test_body_hair_rules_keep_cloth_clean_and_cover_arm_and_axilla(self):
        import importlib.util
        import numpy as np
        spec = importlib.util.spec_from_file_location(
            "avatar_body_hair", ROOT / "Avatare/Skripte/avatar_body_hair.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        # Bright pale skin (Matthias) and dark warm skin (Mateo/Johnny) pass;
        # warm-grey T-shirt sleeve texels are rejected.
        for rgb in ((255, 182, 153), (243, 177, 148), (190, 125, 95), (130, 80, 58)):
            self.assertTrue(bool(module.skin_mask(np.array([[rgb]], dtype=np.uint8))[0, 0]), rgb)
        for rgb in ((205, 200, 192), (207, 203, 195), (240, 240, 240), (30, 30, 40), (205, 55, 38)):
            self.assertFalse(bool(module.skin_mask(np.array([[rgb]], dtype=np.uint8))[0, 0]), rgb)
        weight, _, kind = module.region_weight((0.45, 0.03, 1.19))
        self.assertGreater(weight, 0.5)
        self.assertEqual(kind, "arm")
        weight, _, kind = module.region_weight((0.170, 0.008, 1.436))
        self.assertGreater(weight, 0.5)
        self.assertEqual(kind, "ax")
        self.assertEqual(module.region_weight((0.0, 0.0, 1.3))[0], 0)
        import inspect
        self.assertIs(inspect.signature(module.paint_texture).parameters['include_axilla'].default, False)

    def test_existing_avatars_have_skinned_3d_axilla_hair_in_glbs(self):
        avatars = ("mark_phillips", "colten_derozen", "anton_drieger", "jannik_schumann",
                   "ian_francis", "johnny_schwarz", "matthias_schweighoefer")
        # Fold profiles: compact hollow-fitted curl profiles, 6 rings x 4 sides = 24 vertices / 40 triangles per lock.
        expected = {
            "mark_phillips": (1240, 29760, 49600), "colten_derozen": (1160, 27840, 46400),
            "anton_drieger": (1080, 25920, 43200), "jannik_schumann": (1200, 28800, 48000),
            "ian_francis": (1240, 29760, 49600), "johnny_schwarz": (1040, 24960, 41600),
            "matthias_schweighoefer": (1040, 24960, 41600),
        }
        with_hair = 0
        for avatar in avatars:
            avatar_outfits_with_hair = 0
            for outfit in ("basis", "alltag", "sport", "nude"):
                path = ROOT / f"assets/avatar3d/{avatar}_{outfit}.glb"
                data = path.read_bytes()
                offset = 12
                doc = binary = None
                while offset < len(data):
                    clen, ctype = struct.unpack_from("<II", data, offset)
                    offset += 8
                    chunk = data[offset:offset + clen]
                    offset += clen
                    if ctype == 0x4E4F534A:
                        doc = json.loads(chunk.decode("utf-8"))
                    elif ctype == 0x004E4942:
                        binary = chunk
                self.assertIsNotNone(doc, path)
                self.assertIsNotNone(binary, path)
                hair_meshes = [m for m in doc.get("meshes", []) if "AxillaHair" in m.get("name", "")]
                if avatar == "matthias_schweighoefer" and outfit == "alltag":
                    self.assertEqual(len(hair_meshes), 0, "T-Shirt bedeckt die Achsel vollständig")
                    continue
                self.assertEqual(len(hair_meshes), 1, path)
                avatar_outfits_with_hair += 1
                with_hair += 1
                mesh = hair_meshes[0]
                self.assertEqual(len(mesh["primitives"]), 3, path)
                skin_joints = len(doc["skins"][0]["joints"])
                px = []
                total_verts = total_tris = 0

                def acc(index, comps):
                    a = doc["accessors"][index]
                    view = doc["bufferViews"][a["bufferView"]]
                    off = view.get("byteOffset", 0) + a.get("byteOffset", 0)
                    dtype = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16,
                             5125: np.uint32, 5126: np.float32}[a["componentType"]]
                    stride = view.get("byteStride", comps * np.dtype(dtype).itemsize)
                    if stride == comps * np.dtype(dtype).itemsize:
                        arr = np.frombuffer(binary, dtype=dtype, count=a["count"] * comps, offset=off)
                        arr = arr.reshape(a["count"], comps)
                    else:
                        arr = np.stack([np.frombuffer(binary, dtype=dtype, count=comps,
                                                      offset=off + i * stride)
                                        for i in range(a["count"])])
                    if a.get("normalized"):
                        arr = arr.astype(np.float32) / np.iinfo(dtype).max
                    return arr

                for prim in mesh["primitives"]:
                    attrs = prim["attributes"]
                    for key in ("POSITION", "NORMAL", "JOINTS_0", "WEIGHTS_0"):
                        self.assertIn(key, attrs, path)
                    joints = acc(attrs["JOINTS_0"], 4)
                    weights = acc(attrs["WEIGHTS_0"], 4).astype(np.float32)
                    self.assertLess(int(joints.max()), skin_joints, path)
                    self.assertTrue(np.all(weights >= -1e-5), path)
                    self.assertTrue(np.allclose(weights.sum(axis=1), 1.0, atol=0.002), path)
                    positions = acc(attrs["POSITION"], 3)
                    px.append(positions)
                    total_verts += len(joints)
                    total_tris += doc["accessors"][prim["indices"]]["count"] // 3
                    material = doc["materials"][prim["material"]]
                    pbr = material["pbrMetallicRoughness"]
                    self.assertIn("baseColorFactor", pbr, path)
                    self.assertNotIn("baseColorTexture", pbr, path)
                    self.assertEqual(pbr.get("roughnessFactor"), 0.8, path)
                    self.assertEqual(pbr.get("metallicFactor"), 0, path)
                # Geometry-derived hollow sampling: profile locks/side × 2 sides × 24 verts (6 rings × 4 sides) / 40 tris.
                locks, verts, tris = expected[avatar]
                self.assertEqual(total_verts, verts, path)
                self.assertEqual(total_tris, tris, path)
                positions = np.concatenate(px, axis=0)
                # Both armpits carry real 3D locks (GLB is Y-up; X stays left/right).
                self.assertGreater(np.count_nonzero((positions[:, 0] > 0.09) & (positions[:, 0] < 0.27)), 1000, path)
                self.assertGreater(np.count_nonzero((positions[:, 0] < -0.09) & (positions[:, 0] > -0.27)), 1000, path)
                self.assertGreater(float(positions[:, 1].max()), 1.30, path)
                self.assertLess(float(positions[:, 1].min()), 1.60, path)
                # Bilateral anatomical hollow placement: locks sit in the anterior
                # axillary floor below the glenohumeral joint and inside the
                # lateral torso wall, never on shoulder or upper arm.
                self.assertLess(float(positions[:, 1].max()), 1.500, path)  # below shoulder joint (1.523)
                self.assertLess(float(np.abs(positions[:, 0]).max()), 0.225, path)
            self.assertEqual(avatar_outfits_with_hair, 4 if avatar != "matthias_schweighoefer" else 3, avatar)
        self.assertEqual(with_hair, 27)

    def test_bilateral_hollow_leg_geometry_basis_penis(self):
        # Growth surface is derived from the individual torso wall + shoulder joint;
        # hard hollow/arm bounds keep roots below the shoulder and off lateral chest.
        axilla = (ROOT / "Avatare/Skripte/avatar_axilla_hair3d.py").read_text(encoding="utf-8")
        for token in ("z_cap = S[2] - 0.032", "x_limit = x_anchor * sign + 0.034",
                      "cavity_nodes", "(node_normals[:, 2] < -0.45)", "(spine_w < 0.28)",
                      "radii = np.array([0.021, 0.041, 0.024]", "share < 0.70", "embed_depth = 0.0013"):
            self.assertIn(token, axilla)
        # v66: fine supersampled texture groom replaces the aliasing 3D leg tubes.
        skin = (ROOT / "Avatare/Skripte/avatar_matthias_skin.py").read_text(encoding="utf-8")
        self.assertIn('"matthias_schweighoefer": {"tone": True, "warm": 0.66, "chest": 14500.0, "legs": 90000.0}', skin)
        self.assertIn('"jannik_schumann": {"tone": False, "warm": 0.95, "chest": 0.0, "legs": 88000.0}', skin)
        self.assertIn("def warm_skin", skin)
        self.assertIn("strict_skin_mask", skin)
        self.assertIn("skin_ref_path", skin)
        groom = (ROOT / "Avatare/Skripte/avatar_hair_v66.py").read_text(encoding="utf-8")
        for token in ("PROFILES", "SS = 2", "_stroke_layers", "_leg_field", "_arm_field",
                      "_chest_field", "_dorsal_hand_field", "_dorsal_foot_field",
                      "strict_skin_mask", "Image.LANCZOS", "mask.astype(np.float32)",
                      "avatar_leg_hair_variant", "_mark_legacy_grade"):
            self.assertIn(token, groom)
        import ast, re
        block = re.search(r"PROFILES = (\{.*?\n\})", groom, re.S).group(1)
        leg_profiles = ast.literal_eval(block)
        avatars = ("mark_phillips", "colten_derozen", "anton_drieger", "jannik_schumann",
                   "ian_francis", "johnny_schwarz", "matthias_schweighoefer")
        self.assertEqual(set(leg_profiles), set(avatars))
        self.assertEqual(len({(v["leg_density"], v["arm_density"], v["rgb"]) for v in leg_profiles.values()}), 7)
        self.assertLess(leg_profiles["ian_francis"]["leg_density"], 70000.0)
        self.assertGreater(leg_profiles["matthias_schweighoefer"]["leg_density"], 120000.0)
        for avatar in avatars:
            for outfit in ("basis", "alltag", "sport", "nude"):
                path = ROOT / f"assets/avatar3d/{avatar}_{outfit}.glb"
                raw = path.read_bytes()
                off, doc = 12, None
                while off < len(raw):
                    clen, ctype = struct.unpack_from("<II", raw, off)
                    off += 8
                    chunk = raw[off:off + clen]
                    off += clen
                    if ctype == 0x4E4F534A:
                        doc = json.loads(chunk.decode("utf-8"))
                self.assertFalse(any("LegHair" in m.get("name", "") for m in doc.get("meshes", [])), path)
                self.assertFalse(any("Beinhaar 3D" in m.get("name", "") for m in doc.get("materials", [])), path)
                for material in doc.get("materials", []):
                    pbr = material.get("pbrMetallicRoughness", {})
                    self.assertNotIn("metallicRoughnessTexture", pbr, path)
                    self.assertEqual(pbr.get("metallicFactor"), 0, path)
                    self.assertAlmostEqual(pbr.get("roughnessFactor"), 0.8, places=4, msg=str(path))
                # Total geometry stays far below the old 3D-tube budget.
                total_v = sum(p["attributes"]["POSITION"] and doc["accessors"][p["attributes"]["POSITION"]]["count"]
                              for m in doc.get("meshes", []) for p in m["primitives"])
                self.assertLess(total_v, 150000, path)
        # The same penile mesh/material is attached to Matthias' Nude and Basis bodies.
        # v65: Basis uses a separate cleaned penis material so Nude stays untouched.
        penis = (ROOT / "Avatare/Skripte/avatar_matthias_penis.py").read_text(encoding="utf-8")
        self.assertIn('("basis", base_obj)', penis)
        for name, expected in (("matthias_schweighoefer_nude", "MatthiasSchweighofer_penis"),
                               ("matthias_schweighoefer_basis", "MatthiasSchweighofer_penis_basis_v65"),
                               ("jannik_schumann_basis", "JannikSchumann_Material_001")):
            path = ROOT / f"assets/avatar3d/{name}.glb"
            data = path.read_bytes()
            _magic, _version, _length = struct.unpack_from("<III", data, 0)
            clen, ctype = struct.unpack_from("<II", data, 12)
            self.assertEqual(ctype, 0x4E4F534A, path)
            doc = json.loads(data[20:20 + clen].decode("utf-8"))
            mat_names = [m.get("name", "") for m in doc.get("materials", [])]
            self.assertIn(expected, mat_names, path)
            if name == "matthias_schweighoefer_nude":
                self.assertNotIn("MatthiasSchweighofer_penis_basis_v65", mat_names, path)
            if name == "matthias_schweighoefer_basis":
                self.assertNotIn("MatthiasSchweighofer_penis", mat_names, path)

    def test_v43_private_toggle_is_always_beside_control_and_grounded_avatar_client(self):
        index = (ROOT / "web/index.html").read_text(encoding="utf-8")
        app = (ROOT / "web/app.js").read_text(encoding="utf-8")
        styles = (ROOT / "web/styles.css").read_text(encoding="utf-8")
        client = (ROOT / "web/static/avatar3d.js").read_text(encoding="utf-8")
        self.assertIn('id="controlFabs"', index)
        self.assertIn('id="btnControl"', index)
        self.assertIn('id="btnPrivate"', index)
        self.assertLess(index.index('id="btnControl"'), index.index('id="btnPrivate"'))
        self.assertIn("on(els.btnPrivate, 'click', togglePrivate)", app)
        self.assertIn("show(els.btnPrivate, hasGallery)", app)
        self.assertIn("setAttr(fab, 'aria-pressed'", app)
        self.assertIn(".control-fabs", styles)
        self.assertIn(".control-fab-private[aria-pressed=\"true\"]", styles)
        # Every clip stays on the floor/ground surface and root/pelvis offsets cannot drift it off-scene.
        for token in ("_neutralizeRootClip", "_captureRootFrames", "_groundPose", "_groundY", "_fitCamera", "_requiredCameraDist",
                      "animations_library.glb", "_inBathroomContext", "basisContext", "context="):
            self.assertIn(token, client)
        self.assertIn("isBathroomBaseOnly", app)
        self.assertIn("bathroom: bathOnly", app)
        self.assertIn("nur das Basismodell (Basis)", app)
        # Private-only original base model (Basis) is available in the client/UI/server.
        self.assertIn("basis", client)
        self.assertIn("outfitOptionsForAvatar", app)
        self.assertIn("value === 'basis'", app)
        server = (ROOT / "app/main.py").read_text(encoding="utf-8")
        self.assertIn('outfit not in ("alltag", "sport", "nude", "basis")', server)
        self.assertIn('outfit in ("nude", "basis")', server)
        jannik_src = (ROOT / "app/jannik.py").read_text(encoding="utf-8")
        self.assertIn('("basis", "Original")', jannik_src)
        self.assertIn('oid in ("nude", "basis")', jannik_src)
        for scene in ("studio", "living", "sofa", "bedroom", "fitness"):
            self.assertIn("'" + scene + "'", client)
        # Root clip handling must never mutate shared raw tracks (multi-avatar cache safe).
        block = client[client.index("_neutralizeRootClip = function"):client.index("_retargetClip = function")]
        self.assertNotIn("clip._mateoRootNeutral", block)
        self.assertIn("new T.VectorKeyframeTrack", block)

    def test_web_avatar_switch_and_model_cache_never_fall_back_to_mateo(self):
        app = (ROOT / "web/static/app.js").read_text(encoding="utf-8")
        start = app.index("function on3DError")
        end = app.index("function syncJannik", start)
        error_block = app[start:end]
        self.assertNotIn("visualAvatar = 'mateo'", error_block)
        self.assertNotIn("settings.visualAvatar", error_block)
        self.assertIn("on3DLoading", app)
        self.assertIn("loading: on3DLoading", app)
        self.assertIn("function on3DError", app)
        client = (ROOT / "web/static/avatar3d.js").read_text(encoding="utf-8")
        self.assertIn("meta[name=\"mateo-build\"]", client)
        self.assertIn("avatarModelUrl", client)
        self.assertIn("self._retryAt", client)
        self.assertIn("_loadingNow", client)
        styles = (ROOT / "web/styles.css").read_text(encoding="utf-8")
        self.assertIn(".sheet.control-sheet", styles)
        self.assertIn("avatar-loading", styles)
        index = (ROOT / "web/index.html").read_text(encoding="utf-8")
        self.assertIn('id="avatarLoading"', index)



if __name__ == "__main__":
    unittest.main()

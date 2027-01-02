"""v91: integration of Sun Jian Qi, Lorenz Walter and Mateo Mateo; complete removal of Mateo Busch.

Checks the three original Sims-4 avatars (graphics, original textures, skeleton/weights,
all four outfits), their individual personas/voices/living profiles, and the absence of
artificial hair overlays or Mateo Busch in the active runtime catalogue.
"""
from __future__ import annotations

import hashlib
import json
import random
import struct
import unittest
from pathlib import Path
from unittest.mock import patch

from app import config, cylinder, jannik, living, personas, tts, wake

ROOT = Path(__file__).resolve().parent.parent
NEW = ("sun_jian_qi", "lorenz_walter", "mateo_mateo")
OLD = ("mark_phillips", "colten_derozen", "anton_drieger", "jannik_schumann",
       "ian_francis", "johnny_schwarz", "matthias_schweighoefer")
ALL = OLD + NEW
OUTFITS = ("alltag", "sport", "basis", "nude")
EXPECTED_TRIS = {
    ("sun_jian_qi", "alltag"): 10088, ("sun_jian_qi", "sport"): 18766,
    ("sun_jian_qi", "basis"): 15232, ("sun_jian_qi", "nude"): 26944,
    ("lorenz_walter", "alltag"): 88174, ("lorenz_walter", "sport"): 102388,
    ("lorenz_walter", "basis"): 104588, ("lorenz_walter", "nude"): 104588,
    ("mateo_mateo", "alltag"): 63571, ("mateo_mateo", "sport"): 56973,
    ("mateo_mateo", "basis"): 61459, ("mateo_mateo", "nude"): 61623,
}
# v91 source diffuse hashes (before the v92 skin tone pass) and the final v92 graded hashes.
ORIGINAL_SOURCE_DIFFUSE_SHA = {
    ("sun_jian_qi", "alltag"): "25b489eac275e5b7", ("sun_jian_qi", "sport"): "15fa317be274c2a1",
    ("sun_jian_qi", "basis"): "36ad92421d1fdd7a", ("sun_jian_qi", "nude"): "84992d7e12e38d27",
    ("lorenz_walter", "alltag"): "d8c12c1e1e444f94", ("lorenz_walter", "sport"): "db63644a4cdb8ba5",
    ("lorenz_walter", "basis"): "1941b9c530b9718e", ("lorenz_walter", "nude"): "1941b9c530b9718e",
    ("mateo_mateo", "alltag"): "f63c87d0396894d7", ("mateo_mateo", "sport"): "fa0842573e8eb336",
    ("mateo_mateo", "basis"): "9d9502894277028f", ("mateo_mateo", "nude"): "a141761706498ef8",
}
EXPECTED_DIFFUSE_SHA = {
    ("sun_jian_qi", "alltag"): "429bbaead7699f8f", ("sun_jian_qi", "sport"): "81dd5887a5657688",
    ("sun_jian_qi", "basis"): "692e9f54b1103f99", ("sun_jian_qi", "nude"): "1f9803c4bca00fb3",
    ("lorenz_walter", "alltag"): "f82457e48940f094", ("lorenz_walter", "sport"): "83701ead74f80d2a",
    ("lorenz_walter", "basis"): "edfc44b0abbf4036", ("lorenz_walter", "nude"): "9035eb0535307653",
    ("mateo_mateo", "alltag"): "d653d40103d0dad9", ("mateo_mateo", "sport"): "39f83837a689f638",
    ("mateo_mateo", "basis"): "ee64a96b212bd1f3", ("mateo_mateo", "nude"): "36b783957837510a",
}


def load_glb(path: Path):
    raw = path.read_bytes()
    magic, version, _ = struct.unpack_from("<III", raw, 0)
    assert magic == 0x46546C67 and version == 2
    off, doc, binc = 12, None, None
    while off < len(raw):
        ln, kind = struct.unpack_from("<II", raw, off)
        off += 8
        chunk = raw[off:off + ln]
        off += ln
        if kind == 0x4E4F534A:
            doc = json.loads(chunk)
        elif kind == 0x004E4942:
            binc = chunk
    return doc, binc


class NewAvatarCatalogTests(unittest.TestCase):
    def test_registry_cylinder_and_remove_mateo_busch(self):
        from Avatare.Skripte import avatar_state
        self.assertEqual(set(avatar_state.AVATARS), set(ALL))
        self.assertEqual(tuple(avatar_state.AVATARS), ALL)
        self.assertNotIn("mateo_busch", avatar_state.AVATARS)
        state = cylinder.public_state()
        self.assertEqual([a["id"] for a in state["avatars"]], list(ALL))
        self.assertNotIn("mateo_busch", cylinder.AVATAR_LABELS)
        for aid in NEW:
            self.assertEqual(state["outfits_by_avatar"][aid], list(OUTFITS))
            self.assertEqual(cylinder.available_outfits(aid), [
                {"id": "alltag", "name": "Alltag", "private": False},
                {"id": "sport", "name": "Sport", "private": False},
                {"id": "basis", "name": "Basis", "private": True},
                {"id": "nude", "name": "Nude", "private": True},
            ])
            for token in ("alltag", "sport", "basis", "nude"):
                self.assertTrue((ROOT / f"assets/avatar3d/{aid}_{token}.glb").is_file())
                self.assertFalse((ROOT / f"assets/avatar3d_v86/{aid}_{token}.glb").exists(),
                                 "new avatars keep original source textures (no v86 overlay)")
        self.assertFalse(list((ROOT / "assets/avatar3d").glob("mateo_busch_*.glb")))
        self.assertFalse(list((ROOT / "assets/avatar3d_v86").glob("mateo_busch_*.glb")))

    def test_gallery_config_and_personas_cover_ten_3d_avatars(self):
        with patch.dict("os.environ", {"VISIBLE_AVATARS_3D": "1"}):
            cat = jannik.gallery_config()
        ids = [a["id"] for a in cat["avatars"]]
        self.assertEqual(ids, list(ALL))
        self.assertNotIn("mateo_busch", ids)
        personas_cfg = config.DEFAULT_CONFIG["avatar_personas"]
        self.assertNotIn("mateo_busch", personas_cfg)
        for aid in NEW:
            self.assertIn(aid, personas_cfg)
            self.assertIn(aid, tts._VOICE_DSP)
            self.assertIn(aid, living.DEFAULT_LIVING_PROFILES)
            self.assertIn(aid, living.DEFAULT_ROOM_BIAS)
            self.assertTrue(personas_cfg[aid]["voice"].startswith("piper:"))
            self.assertTrue(personas_cfg[aid]["voice_es"].startswith("piper:"))
        # Individual voice DSP profiles and personas (not copies of each other).
        self.assertEqual(len({(tts._VOICE_DSP[a]["base"], tts._VOICE_DSP[a]["pitch"], tts._VOICE_DSP[a]["eq"]) for a in NEW}), 3)
        cfg = config.load_config()
        profiles = {a: personas.behavior_profile(cfg, a) for a in NEW}
        self.assertEqual(len({json.dumps(p, sort_keys=True) for p in profiles.values()}), 3)
        lp = {a: living.profile_for(a, cfg) for a in NEW}
        self.assertGreaterEqual(len({(p["chronotype"], p["energy"], p["favorite_activity"]) for p in lp.values()}), 2)
        fallback = {a: personas.fallback_line(cfg, a, "tease", [], random.Random(1)) for a in NEW}
        self.assertEqual(len(set(fallback.values())), 3)
        for aid in NEW:
            plan = living.day_plan(aid, cfg)
            self.assertEqual(len(plan), 14)
            phases = {b["phase"] for b in plan}
            for required in ("wakeup", "hygiene", "breakfast", "sport", "wellness",
                             "leisure", "relaxation", "wind_down", "sleep"):
                self.assertIn(required, phases, aid)
            for block in plan:
                self.assertTrue(block["activities"])
                for act in block["activities"]:
                    self.assertFalse(any(a["id"] == act and a["private"] for a in jannik.effective_activities()), (aid, act))

    def test_new_avatar_wake_words_and_voice_commands(self):
        cfg = config.load_config()
        for aid, name in (("sun_jian_qi", "Sun Jian Qi"), ("lorenz_walter", "Lorenz Walter"),
                          ("mateo_mateo", "Mateo Mateo")):
            words = config.persona_wake_words(cfg, aid)
            self.assertEqual(words[0], name)
            self.assertEqual(wake.match_spoken_wake(f"Hey {name} wie spät ist es?", words), f"Hey {name}")
            self.assertEqual(wake.match_spoken_wake(f"{name}, zeig Yoga", words), name)
            self.assertEqual(wake.extract_command_after_wake(f"Hey {name}, zeig Yoga", words), "zeig Yoga")
            self.assertEqual(wake.extract_command_after_wake(f"{name}, zeig Yoga", words), "zeig Yoga")
        # Similar-sounding words must not wake the endpoint for any new persona.
        for aid in NEW:
            words = config.persona_wake_words(cfg, aid)
            for text in ("Möchtest du einen Mathe-Tee trinken?", "Wie wird das Wetter morgen?",
                         "Erzähl mir mal einen lustigen Witz."):
                self.assertIsNone(wake.match_spoken_wake(text, words), (aid, text))
        # Persona activation accepts all new ids and not the removed one.
        allowed = {"mateo", "jannik"} | set(jannik.AVATARS)
        for aid in NEW:
            self.assertIn(aid, allowed)
        self.assertNotIn("mateo_busch", allowed)

    def test_new_glbs_are_faithful_original_models_without_artificial_hair(self):
        for aid in NEW:
            for slot in OUTFITS:
                doc, binc = load_glb(ROOT / f"assets/avatar3d/{aid}_{slot}.glb")
                key = (aid, slot)
                # One body mesh; v92 adds real 3D axilla hair for bare-arm outfits
                # (Alltag shirts cover the axilla completely and carry no hair).
                body_meshes = [m for m in doc.get("meshes", []) if "AxillaHair" not in m.get("name", "")]
                hair_meshes = [m for m in doc.get("meshes", []) if "AxillaHair" in m.get("name", "")]
                self.assertEqual(len(body_meshes), 1, key)
                self.assertEqual(len(body_meshes[0]["primitives"]), 1, key)
                self.assertEqual(len(hair_meshes), 0 if slot == "alltag" else 1, key)
                tris = sum(doc["accessors"][p["indices"]]["count"] // 3
                           for m in body_meshes for p in m["primitives"])
                self.assertEqual(tris, EXPECTED_TRIS[key])
                # Original 185-joint skeleton and skinned body geometry.
                self.assertEqual(len(doc.get("skins", [{}])[0].get("joints", [])), 185, key)
                prim = body_meshes[0]["primitives"][0]
                for attr in ("POSITION", "NORMAL", "TEXCOORD_0", "JOINTS_0", "WEIGHTS_0"):
                    self.assertIn(attr, prim["attributes"], (key, attr))
                # Matte, non-metallic materials without legacy roughness atlas.
                for mat in doc["materials"]:
                    pbr = mat["pbrMetallicRoughness"]
                    self.assertNotIn("metallicRoughnessTexture", pbr, key)
                    self.assertEqual(pbr.get("metallicFactor"), 0, key)
                    self.assertAlmostEqual(pbr.get("roughnessFactor"), 0.8, places=4, msg=str(key))
                    if "Achselhaar 3D" not in mat.get("name", ""):
                        self.assertIn("baseColorTexture", pbr, key)
                # v92 skin grade changed the skin pixels; original source atlas hash differs.
                mat = doc["materials"][prim["material"]]
                tex_index = mat["pbrMetallicRoughness"]["baseColorTexture"]["index"]
                image_index = doc["textures"][tex_index]["source"]
                diffuse = doc["images"][image_index]
                view = doc["bufferViews"][diffuse["bufferView"]]
                data = binc[view.get("byteOffset", 0):view.get("byteOffset", 0) + view["byteLength"]]
                digest = hashlib.sha256(data).hexdigest()[:16]
                self.assertEqual(digest, EXPECTED_DIFFUSE_SHA[key], key)
                self.assertNotEqual(digest, ORIGINAL_SOURCE_DIFFUSE_SHA[key], key)
        # Existing seven avatars remain present in assets (4 outfits each).
        for aid in OLD:
            for slot in OUTFITS:
                self.assertTrue((ROOT / f"assets/avatar3d/{aid}_{slot}.glb").is_file(), (aid, slot))


if __name__ == "__main__":
    unittest.main()

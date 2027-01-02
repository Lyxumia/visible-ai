"""Regression checks for night-order improvements: hair/skin, face, personality, avatar memories."""
import copy
import json
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from app import config, db, orchestrator

ROOT = Path(__file__).resolve().parent.parent


def load_glb(path):
    data = Path(path).read_bytes()
    off = 12
    doc = binary = None
    while off < len(data):
        ln, tp = struct.unpack_from("<II", data, off)
        off += 8
        ch = data[off:off + ln]
        off += ln
        if tp == 0x4E4F534A:
            doc = json.loads(ch.decode("utf-8"))
        elif tp == 0x004E4942:
            binary = ch
    return doc, binary


def accessor(doc, binary, idx):
    a = doc["accessors"][idx]
    v = doc["bufferViews"][a["bufferView"]]
    off = v.get("byteOffset", 0) + a.get("byteOffset", 0)
    comps = {"SCALAR": 1, "VEC3": 3, "VEC4": 4}[a["type"]]
    dt = {5121: "u1", 5123: "<u2", 5125: "<u4", 5126: "<f4"}[a["componentType"]]
    arr = np.frombuffer(binary, dtype=dt, count=a["count"] * comps, offset=off)
    return arr.reshape(-1, comps) if comps > 1 else arr


class NightImprovementTests(unittest.TestCase):
    def test_library_manifest_and_all_clips_catalogued(self):
        manifest = json.loads((ROOT / "web/static/avatar3d/library_manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["clip_count"], 394)
        self.assertEqual(len(manifest["clips"]), 394)
        self.assertEqual(len({c["name"] for c in manifest["clips"]}), 394)
        self.assertEqual(manifest["channels_per_clip"], 200)
        self.assertTrue(manifest["diagnostics"]["all_planned_clips_found"])
        self.assertEqual(len(manifest["diagnostics"]["rejected_clips"]), 11)
        self.assertEqual(manifest["diagnostics"]["static_skipped_count"], 14)
        self.assertEqual(manifest["diagnostics"]["unmapped_compatible_clips"], [])
        archive = json.loads((ROOT / "web/static/avatar3d/activities_archive_v62.json").read_text(encoding="utf-8"))
        by_clip = {}
        for a in archive["activities"]:
            by_clip.setdefault(a.get("clip", a["id"]), []).append(a["id"])
        for clip in manifest["clips"]:
            self.assertEqual(len(by_clip[clip["name"]]), 1, clip["name"])
        active = json.loads((ROOT / "web/static/avatar3d/activities.json").read_text(encoding="utf-8"))
        active_ids = {a["id"] for a in active["activities"]}
        self.assertTrue({a["id"] for a in archive["activities"]} <= active_ids)
        source = (ROOT / "Avatare/Skripte/avatar_animation_library.py").read_text(encoding="utf-8")
        for token in ("dedupe_normalized_full_channel_hash", "skip_static_ticks_le_2", "_clip_hash", "full-bone"):
            pass
        self.assertIn("_clip_hash", source)
        self.assertIn("clip.ticks <= 2", source)

    def test_matthias_basis_penis_matches_jannik_basis_geometry_and_attachment(self):
        jdoc, jbin = load_glb(ROOT / "assets/avatar3d/jannik_schumann_basis.glb")
        jpos = None
        for mesh in jdoc["meshes"]:
            if mesh.get("name") == "JannikSchumann_Mesh":
                jpos = accessor(jdoc, jbin, mesh["primitives"][0]["attributes"]["POSITION"])
        self.assertIsNotNone(jpos)
        mdoc, mbin = load_glb(ROOT / "assets/avatar3d/matthias_schweighoefer_basis.glb")
        penis = None
        penis_prim = None
        for mesh in mdoc["meshes"]:
            for prim in mesh["primitives"]:
                if "penis" in mdoc["materials"][prim["material"]].get("name", "").lower():
                    penis = accessor(mdoc, mbin, prim["attributes"]["POSITION"])
                    penis_prim = prim
        self.assertIsNotNone(penis)
        self.assertEqual(len(penis), 2186)
        # Every Matthias base penis vertex is identical to a Jannik base vertex.
        from scipy.spatial import cKDTree
        distances = cKDTree(jpos).query(penis)[0]
        self.assertLess(float(distances.max()), 1e-4)
        # Anatomically attached only to the pelvis bone (weights normalized, no helper dangling).
        skin = mdoc["skins"][0]
        joint_names = [mdoc["nodes"][i].get("name") for i in skin["joints"]]
        joints = accessor(mdoc, mbin, penis_prim["attributes"]["JOINTS_0"]).astype(int)
        weights = accessor(mdoc, mbin, penis_prim["attributes"]["WEIGHTS_0"])
        self.assertTrue(np.allclose(weights.sum(axis=1), 1.0, atol=1e-4))
        used = {joint_names[joints[i, k]] for i in range(len(joints)) for k in range(4) if weights[i, k] > 0.001}
        self.assertEqual(used, {"b__Pelvis__"})

    def test_all_avatars_have_individual_fine_body_hair_and_warm_skin_config(self):
        import re
        body_hair = (ROOT / "Avatare/Skripte/avatar_body_hair.py").read_text(encoding="utf-8")
        skin_src = (ROOT / "Avatare/Skripte/avatar_matthias_skin.py").read_text(encoding="utf-8")
        groom_src = (ROOT / "Avatare/Skripte/avatar_hair_v66.py").read_text(encoding="utf-8")
        avatars = ("mark_phillips", "colten_derozen", "anton_drieger", "jannik_schumann",
                   "ian_francis", "johnny_schwarz", "matthias_schweighoefer")
        hair_rgb = {m[0]: m[1:] for m in re.findall(r'"([a-z_]+)": \((\d+), (\d+), (\d+)\)', body_hair)}
        self.assertEqual(set(hair_rgb), set(avatars))
        skin_cfg = {m[0]: m[1:] for m in re.findall(
            r'"([a-z_]+)": \{"tone": (?:True|False), "warm": ([0-9.]+), "chest": [0-9.]+(?:, "legs": ([0-9.]+))?[^}]*\}',
            skin_src)}
        self.assertEqual(set(skin_cfg), set(avatars))
        for avatar, (w, l) in skin_cfg.items():
            self.assertGreater(float(w), 0)
            # v54/v66: Ian's leg skin stays lifted to match his torso tone.
            self.assertGreaterEqual(float(l), 40000 if avatar == "ian_francis" else 80000)
        import ast
        block = re.search(r"PROFILES = (\{.*?\n\})", groom_src, re.S).group(1)
        profiles = ast.literal_eval(block)
        self.assertEqual(set(profiles), set(avatars))
        self.assertEqual(len({(v["leg_density"], v["arm_density"], v["rgb"]) for v in profiles.values()}), len(avatars), "individuelle Profile")
        self.assertEqual(len({v["rgb"] for v in profiles.values()}), len(avatars), "individuelle Haarfarben")
        # Ian deliberately stays lighter/sparser; Matthias is the densest; all keep visible density.
        self.assertLess(profiles["ian_francis"]["leg_density"], profiles["jannik_schumann"]["leg_density"])
        self.assertLess(profiles["ian_francis"]["opacity"], 0.9)
        self.assertGreaterEqual(profiles["matthias_schweighoefer"]["leg_density"], 140000.0)
        for avatar in avatars:
            for outfit in ("basis", "alltag", "sport", "nude"):
                doc, _ = load_glb(ROOT / f"assets/avatar3d/{avatar}_{outfit}.glb")
                legs = [m for m in doc["meshes"] if "LegHair" in m.get("name", "")]
                self.assertEqual(legs, [], (avatar, outfit))
                self.assertFalse(any("Beinhaar 3D" in m.get("name", "") for m in doc["materials"]), (avatar, outfit))
                for m in doc["materials"]:
                    if "Achselhaar 3D" in m.get("name", ""):
                        continue
                    pbr = m["pbrMetallicRoughness"]
                    self.assertEqual(pbr.get("roughnessFactor"), 0.8)
                    self.assertEqual(pbr.get("metallicFactor"), 0)
                    self.assertNotIn("metallicRoughnessTexture", pbr)

    def test_three_d_face_jaw_is_lateral_hinge_and_additive(self):
        client = (ROOT / "web/static/avatar3d.js").read_text(encoding="utf-8")
        for token in ("_restAxisInParent", "_restGlobalDeltaInParent", "_resetFaceForMixer",
                      "premultiply(new T.Quaternion().setFromAxisAngle(hinge, -open * 0.25))",
                      "self._resetFaceForMixer(); self.mixer.update(dt);"):
            self.assertIn(token, client)
        # No rest overwrite in additive face animation.
        face = client[client.index("Avatar3DClient.prototype._applyFace = function"):]
        self.assertNotIn("b.quaternion.copy(hq)", face)

    def test_independent_persona_prompt_wake_and_avatar_scoped_memories(self):
        cfg = copy.deepcopy(config.DEFAULT_CONFIG)
        cfg["llm"]["prompt_compact"] = True
        cfg["emotions"] = {"enabled": False}
        avatars = ("mark_phillips", "colten_derozen", "anton_drieger", "jannik_schumann",
                   "ian_francis", "johnny_schwarz", "matthias_schweighoefer",
                   "sun_jian_qi", "lorenz_walter", "mateo_mateo")
        for aid in avatars:
            c = copy.deepcopy(cfg)
            c["active_avatar"] = aid
            c["personality"] = {**copy.deepcopy(cfg["personality"]), **{k: v for k, v in c["avatar_personas"][aid].items() if v not in (None, "")}}
            prompt = orchestrator.build_static_system_prompt(c, use_memory=False)
            name = c["personality"]["name"]
            self.assertIn(name, prompt)
            self.assertLess(len(prompt), 1700, aid)
            self.assertIn(c["avatar_personas"][aid]["traits"].split(",")[0], prompt)
            if not name.startswith("Mateo"):
                self.assertNotIn("Du bist Mateo", prompt, aid)
            words = config.persona_wake_words(c)
            self.assertEqual(words[0], name, aid)
            self.assertIn(f"Hey {name}", words, aid)
            if name != "Mateo":
                self.assertNotIn("Mateo", words)
        # Every edit window field exists in both HTML copies.
        for rel in ("web/index.html", "web/static/index.html"):
            html = (ROOT / rel).read_text(encoding="utf-8")
            for field in ("personaSpeechStyle", "personaLikes", "personaDislikes", "personaFlirtStyle", "personaFavorite"):
                self.assertIn(f'id="{field}"', html)

    def test_avatar_scoped_conversations_memories_and_vocab(self):
        with tempfile.TemporaryDirectory() as td, patch.object(db, "DB_PATH", Path(td) / "isolated.db"):
            old = db._initialized
            db._initialized = False
            try:
                db.set_active_profile("marco")
                db.set_active_avatar("mark_phillips")
                m1 = db.add_memory("Mark mag Bergwandern", "vorliebe", 4)
                c1 = db.active_conversation()
                self.assertIsNotNone(m1)
                db.set_active_avatar("colten_derozen")
                self.assertEqual(db.list_memories(), [])
                self.assertNotEqual(db.active_conversation()["id"], c1["id"])
                db.add_memory("Colten tanzt gern", "vorliebe", 4)
                self.assertEqual([m["content"] for m in db.list_memories()], ["Colten tanzt gern"])
                db.set_active_avatar("mark_phillips")
                self.assertEqual([m["content"] for m in db.list_memories()], ["Mark mag Bergwandern"])
                self.assertEqual(db.active_conversation()["id"], c1["id"])
                db.set_active_avatar("")
                self.assertNotIn("Mark mag Bergwandern", [m["content"] for m in db.list_memories()])
            finally:
                db._initialized = old


if __name__ == "__main__":
    unittest.main()

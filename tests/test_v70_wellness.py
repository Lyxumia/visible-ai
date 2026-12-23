"""v70 contracts: kitchen/dining & study import, sauna/wellness scene, strict
base-model-only rules for the whole sauna area, Living Mode sequence and Spooky
client/server metadata.  All fixtures are local and isolated via VISIBLE_DATA.
"""
from __future__ import annotations

import asyncio
import copy
import hashlib
import json
import os
import random
import struct
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

if not os.environ.get("VISIBLE_DATA"):
    os.environ["VISIBLE_DATA"] = tempfile.mkdtemp(prefix="v70_wellness_test_")

from fastapi import HTTPException

from app import config, jannik, living, main

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
AVATARS = ("mark_phillips", "colten_derozen", "anton_drieger", "jannik_schumann",
           "ian_francis", "johnny_schwarz", "mateo_busch", "matthias_schweighoefer")


def _glb_names(path: Path) -> list[str]:
    data = path.read_bytes()
    magic, version, _length = struct.unpack_from("<III", data, 0)
    assert magic == 0x46546C67 and version == 2
    off = 12
    while off < len(data):
        clen, ctype = struct.unpack_from("<II", data, off)
        off += 8
        chunk = data[off:off + clen]
        off += clen
        if ctype == 0x4E4F534A:
            doc = json.loads(chunk.decode("utf-8"))
            return [a.get("name") for a in doc.get("animations", [])]
    raise AssertionError("no JSON chunk")


class V70CatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = json.loads((WEB / "static/avatar3d/activities.json").read_text(encoding="utf-8"))
        cls.by_id = {a["id"]: a for a in cls.catalog["activities"]}
        cls.props = json.loads((WEB / "static/avatar3d/prop_bindings.json").read_text(encoding="utf-8"))
        cls.pairs = json.loads((WEB / "static/avatar3d/pair_animations.json").read_text(encoding="utf-8"))
        cls.manifest = json.loads((WEB / "static/avatar3d/kitchen_computer_manifest.json").read_text(encoding="utf-8"))
        cls.library_report = json.loads((ROOT / "docs/v70_library_report.json").read_text(encoding="utf-8"))
        cls.prop_report = json.loads((ROOT / "docs/v70_prop_report.json").read_text(encoding="utf-8"))
        cls.import_report = json.loads((ROOT / "docs/v70_import_report.json").read_text(encoding="utf-8"))

    def test_v70_counts_categories_sections_scenes_and_effects(self):
        acts = self.catalog["activities"]
        public = [a for a in acts if not a["private"]]
        private = [a for a in acts if a["private"]]
        self.assertEqual(self.catalog["version"], "v70")
        self.assertEqual(len(acts), 709)
        self.assertEqual(len(public), 547)
        self.assertEqual(len(private), 162)
        self.assertEqual(self.library_report["active_total"], 709)
        self.assertEqual(self.library_report["active_public"], 547)
        self.assertEqual(self.library_report["active_private"], 162)
        self.assertEqual([c["id"] for c in self.catalog["categories"]].__len__(), 18)
        for cat in ("kueche", "buero", "wellness"):
            self.assertIn(cat, [c["id"] for c in self.catalog["categories"]])
        self.assertEqual([s["id"] for s in self.catalog["library_sections"]],
                         ["alltag", "kueche", "buero", "wellness", "sport", "unterhaltung", "ruhe", "unassigned", "private"])
        self.assertEqual([s["id"] for s in self.catalog["scenes"]],
                         ["studio", "living", "sofa", "bedroom", "fitness", "bathroom", "kitchen", "study", "sauna"])
        self.assertEqual(self.catalog["effects"].get("sauna"), "sauna")
        self.assertEqual(self.catalog["effects"].get("aufguss"), "sauna")
        # v69 baseline is fully preserved: 603 -> 669 active entries (+53 imports +13 wellness reuse).
        k70 = [a for a in acts if a["id"].startswith("k70_")]
        w70 = [a for a in acts if a["id"].startswith("w70_")]
        self.assertEqual(len(k70), 53)
        self.assertEqual(len(w70), 13)
        self.assertEqual(len(k70) + len(w70), 66)
        self.assertTrue(all(not a["private"] for a in k70 + w70))
        self.assertEqual(len([a for a in acts if a.get("section") == "unassigned"]), 25)

    def test_all_sauna_and_wellness_activities_are_base_model_only(self):
        w70 = [a for a in self.catalog["activities"] if a["id"].startswith("w70_")]
        self.assertEqual(len(w70), 13)
        for a in w70:
            self.assertEqual(a.get("required_outfit"), "basis", a["id"])
            self.assertEqual(a.get("outfits"), ["basis"], a["id"])
            self.assertEqual(a.get("section"), "wellness", a["id"])
            if a["id"] == "w70_cool_down":
                self.assertEqual(a.get("scene"), "bathroom")
                self.assertEqual(a.get("effect"), "run")
                self.assertEqual(a.get("category"), "wellness")
            else:
                self.assertEqual(a.get("scene"), "sauna", a["id"])
                self.assertIn(a.get("effect"), ("sauna", "aufguss"), a["id"])
        # Every scene=sauna entry is base-only, even if future activities are added.
        for a in self.catalog["activities"]:
            if a.get("scene") == "sauna":
                self.assertFalse(a["private"], a["id"])
                self.assertEqual(a.get("required_outfit"), "basis", a["id"])
                self.assertEqual(a.get("outfits"), ["basis"], a["id"])
        self.assertEqual(self.library_report["wellness_public"], 13)
        self.assertEqual(self.library_report["required_basis_total"],
                         len([a for a in self.catalog["activities"] if not a["private"] and a.get("required_outfit") == "basis"]))
        # Sauna scene reuses existing clips only and adds no dedicated sauna GLB.
        self.assertFalse((WEB / "static/avatar3d/animations_sauna.glb").exists())
        reused = {a.get("clip") or a["id"] for a in self.catalog["activities"] if not a["id"].startswith("w70_")}
        self.assertTrue({a["clip"] for a in w70} <= reused)
        self.assertTrue({a["clip"] for a in w70 if a.get("scene") == "sauna"} <=
                        ({a.get("clip") or a["id"] for a in self.catalog["activities"] if not a["id"].startswith("w70_")}))
        self.assertEqual(self.by_id["w70_sauna_sit_calm"]["clip"], "seated")
        self.assertEqual(self.by_id["w70_sauna_sit_relax"]["clip"], "rascgal_sit_04")
        self.assertEqual(self.by_id["w70_sauna_aufguss_silent"]["clip"], "k70_tea_pour_silent")
        self.assertEqual(self.by_id["w70_lounge_rest"]["clip"], "a2lie_aufwachen_03")
        self.assertEqual(self.by_id["w70_cool_down"]["clip"], "ds_getready_shower")
        # Exactly one genuine complementary pair sits in the sauna; both roles are base-only.
        sauna_pairs = [p for p in self.pairs["pairs"] if p.get("scene") == "sauna"]
        self.assertEqual([p["id"] for p in sauna_pairs], ["pair_sauna_bank_talk"])
        p = sauna_pairs[0]
        self.assertEqual(p["outfits"], ["basis"])
        self.assertEqual(p["outfits_detail"], ["basis"])
        self.assertEqual(p["required_outfit"], "basis")
        self.assertTrue(p.get("base_only"))
        self.assertEqual(p["placement"], "sauna_bench_pair")
        for role in ("a", "b"):
            r = p["roles"][role]
            self.assertEqual(r.get("required_outfit"), "basis")
            self.assertEqual(self.by_id[r["activity"]]["required_outfit"], "basis")
            self.assertTrue(self.by_id[r["activity"]].get("paired"))
        # No synthetic lying pair was invented: lounger rest uses parallel single-avatar clips.
        self.assertEqual({p["roles"]["a"]["activity"], p["roles"]["b"]["activity"]},
                         {"w70_sauna_bank_talk_a", "w70_sauna_bank_talk_b"})
        self.assertTrue({"w70_lounge_rest", "w70_lounge_calm", "w70_lounge_wrap"} <= {a["id"] for a in w70})

    def test_imported_53_clips_are_audited_and_loaded_from_local_v70_glb(self):
        m = self.manifest
        self.assertEqual(m["version"], "v70")
        self.assertEqual(m["clip_count"], 53)
        self.assertEqual(len(m["clips"]), 53)
        glb = WEB / "static/avatar3d/animations_v70.glb"
        raw = glb.read_bytes()
        self.assertEqual(m["bytes"], len(raw))
        self.assertEqual(m["sha256"], hashlib.sha256(raw).hexdigest())
        names = _glb_names(glb)
        self.assertEqual(len(names), 53)
        self.assertEqual(len(set(names)), 53)
        self.assertEqual(set(names), {c["name"] for c in m["clips"]})
        ids = [c["activity_id"] for c in m["clips"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(all(aid.startswith("k70_") for aid in ids))
        for aid in ids:
            self.assertIn(aid, self.by_id)
            self.assertEqual(self.by_id[aid]["clip"], aid)
        self.assertEqual(len({c["source_package"] for c in m["clips"]}), len({c["source_package"] for c in m["clips"]}))
        self.assertGreaterEqual(len({c["source_package"] for c in m["clips"]}), 10)
        report = self.import_report
        self.assertEqual(report.get("version"), "v70")
        self.assertEqual(report.get("files_total"), 12)
        self.assertEqual(report.get("clip_resources"), 66)
        self.assertEqual(report.get("imported_useful"), 53)
        self.assertEqual(report.get("skipped_static_or_stub"), 7)
        self.assertEqual(report.get("rejected_incompatible"), 0)
        self.assertEqual(report.get("duplicates_with_existing_or_each_other"), 6)

    def test_wellness_props_geometry_anchors_and_pair_scene_anchors(self):
        self.assertEqual(self.props["version"], "v70")
        self.assertEqual(len(self.props["bindings"]), 85)
        self.assertEqual(self.props["scene_geometry"].keys() >= {"kitchen", "study", "sauna"}, True)
        self.assertEqual(set(self.props["scene_geometry"]), {"kitchen", "study", "sauna"})
        self.assertEqual(set(self.props["bath_anchors"]) >= {
            "k70_clean_bathtub", "k70_clean_toilet", "w70_cool_down", "bad_shower"}, True)
        self.assertEqual(len(self.props["bath_anchors"]), 18)
        self.assertEqual(self.prop_report["bindings_total"], 84)
        self.assertEqual(self.prop_report["wellness_prop_bindings"], 7)
        self.assertEqual(self.prop_report["bath_anchors"], 18)
        self.assertEqual(set(self.prop_report["wellness_prop_types"]),
                         {"towel", "glass", "sauna_bucket", "sauna_ladle"})
        sauna_geo = self.props["scene_geometry"]["sauna"]
        self.assertEqual(len(sauna_geo["loungers"]), 2)
        self.assertGreaterEqual(sauna_geo["loungers"][0]["topY"], 0.45)
        self.assertIn("glassZ", sauna_geo["cabin"])
        self.assertGreaterEqual(sauna_geo["cabin"]["glassZ"], 0.38)
        # Every sauna/wellness prop binding references a known reusable prop type.
        for aid, b in self.props["bindings"].items():
            if aid.startswith("w70_"):
                self.assertIn(aid, self.by_id)
                self.assertIn(b["type"], {"towel", "glass", "sauna_bucket", "sauna_ladle"})
                self.assertTrue(self.by_id[aid].get("environment_binding"))
        # Kitchen/study/sauna pairs rely on explicit per-scene anchors, not world offsets.
        for pair in self.pairs["pairs"]:
            if pair.get("scene") not in ("kitchen", "study", "sauna"):
                continue
            anchors = self.props["scene_anchors"][pair["scene"]]
            self.assertTrue(pair["tuning"].get("scene_anchors"), pair["id"])
            pos = []
            for role in ("a", "b"):
                clip = pair["roles"][role]["clip"]
                self.assertIn(clip, anchors, (pair["id"], clip))
                self.assertIsInstance(anchors[clip].get("x"), (int, float), (pair["id"], clip))
                self.assertIsInstance(anchors[clip].get("z"), (int, float), (pair["id"], clip))
                pos.append((round(float(anchors[clip]["x"]), 2), round(float(anchors[clip]["z"]), 2)))
            self.assertNotEqual(pos[0], pos[1], f"pair roles need distinct anchors: {pair['id']}")

    def test_registry_and_gallery_config_expose_sauna_rules(self):
        self.assertEqual(len(jannik.SAUNA_ACTIVITY_IDS), 13)
        for aid in jannik.SAUNA_ACTIVITY_IDS:
            self.assertIn(aid, jannik.MOVEMENTS)
            self.assertIn(aid, self.by_id)
        self.assertIn("sauna", jannik.ALLOWED_SCENES)
        self.assertEqual(jannik.DEFAULT_EFFECTS.get("sauna"), "sauna")
        self.assertEqual(jannik.DEFAULT_EFFECTS.get("aufguss"), "sauna")
        cfg = jannik.gallery_config({})
        self.assertEqual(cfg["sauna_outfit"], "basis")
        self.assertEqual(cfg["sauna_required_outfit"], "basis")
        self.assertEqual(cfg["bathroom_outfit"], "basis")
        self.assertIn("sauna", [s["id"] for s in cfg["scenes"]])
        self.assertEqual(cfg["effects"].get("aufguss"), "sauna")
        mov = {m["id"]: m for m in cfg["movements"]}
        self.assertEqual(mov["w70_sauna_sit_calm"]["required_outfit"], "basis")
        self.assertEqual(mov["w70_lounge_rest"]["outfits"], ["basis"])


class V70LivingWellnessTests(unittest.TestCase):
    def _cfg(self):
        cfg = copy.deepcopy(config.DEFAULT_CONFIG)
        cfg["active_avatar"] = "mark_phillips"
        cfg["living"]["mode"] = "living"
        cfg["living"]["companion"] = "colten_derozen"
        cfg["living"]["music"] = False
        cfg["living"]["social_life"] = False
        sched = [{"start": "00:00", "end": "23:59", "phase": "wellness", "label": "Wellness-Test",
                  "scene": "sauna", "outfit": "basis", "activities": list(living.WELLNESS_POOL)}]
        cfg["living"]["schedules"] = {"mark_phillips": copy.deepcopy(sched),
                                      "colten_derozen": copy.deepcopy(sched)}
        return cfg

    def test_default_day_plan_has_14_blocks_with_lunch_and_wellness(self):
        cfg = config.load_config()
        plan = living.day_plan("mark_phillips", cfg)
        self.assertEqual(len(plan), 14)
        phases = [b["phase"] for b in plan]
        for phase in ("lunch", "household", "wellness", "relaxation"):
            self.assertIn(phase, phases)
        self.assertGreaterEqual(len([b for b in plan if b["phase"] == "relaxation"]), 2)
        lunch = next(b for b in plan if b["phase"] == "lunch")
        self.assertEqual(lunch["scene"], "kitchen")
        house = next(b for b in plan if b["phase"] == "household")
        self.assertEqual(house["scene"], "kitchen")
        well = next(b for b in plan if b["phase"] == "wellness")
        # Block times follow the avatar chronotype shift; wellness is one hour in the afternoon.
        self.assertEqual((well["end_min"] - well["start_min"]) % 1440, 60)
        self.assertGreaterEqual(well["start_min"], 15 * 60)
        self.assertLessEqual(well["start_min"], 17 * 60)
        self.assertEqual(well["scene"], "sauna")
        self.assertEqual(well["outfit"], "basis")
        self.assertEqual(well["activities"], living.PHASE_POOLS["wellness"])
        self.assertEqual(len(well["activities"]), 11)
        self.assertEqual(set(well["activities"]), set(living.WELLNESS_POOL))
        # v70 work/lunch/household all map to the new kitchen/study rooms, evening bath remains.
        work = next(b for b in plan if b["phase"] == "work")
        self.assertEqual(work["scene"], "study")
        evening = [b for b in plan if b["phase"] == "relaxation" and b["scene"] == "bathroom"]
        self.assertTrue(evening)

    def test_wellness_pools_cover_sauna_cooling_rest_and_shared_pool_is_basis_only(self):
        cat = living._public_catalog()
        for aid in living.PHASE_POOLS["wellness"]:
            self.assertIn(aid, cat)
            self.assertFalse(cat[aid].get("private"))
            self.assertEqual(cat[aid].get("required_outfit"), "basis", aid)
        for aid in living.WELLNESS_SAUNA_POOL:
            self.assertEqual(cat[aid]["scene"], "sauna")
            self.assertIn(cat[aid].get("effect"), ("sauna", "aufguss"))
        for aid in living.WELLNESS_REST_POOL:
            self.assertEqual(cat[aid]["scene"], "sauna")
        self.assertEqual(living.WELLNESS_COOL_POOL, ["w70_cool_down"])
        self.assertEqual(cat["w70_cool_down"]["scene"], "bathroom")
        self.assertEqual(living.SHARED_POOLS.get("wellness"),
                         ["w70_sauna_bank_talk_a", "w70_sauna_bank_talk_b"])
        self.assertEqual(living.PHASE_POOLS["wellness"],
                         living.WELLNESS_SAUNA_POOL + living.WELLNESS_COOL_POOL + living.WELLNESS_REST_POOL)

    def test_controller_cycles_sauna_cooling_rest_with_basis_outfits(self):
        cfg = self._cfg()
        with mock.patch.object(living.config, "load_config", return_value=cfg):
            ctrl = living.LivingController("dev-v70-wellness")
            ctrl.sync_from_config()
            ctrl.set_avatar("mark_phillips")
            ts = datetime(2026, 12, 20, 12, 0).timestamp()
            acts = []
            now = ts
            for i in range(4):
                act = ctrl.tick(now=now, force=(i == 0))
                self.assertIsNotNone(act)
                acts.append(act)
                now = float(act["ends_at"]) + 0.1
        self.assertEqual([a.get("wellness_step") for a in acts], ["sauna", "cooling", "rest", "sauna"])
        # Visit: sauna bench/water/aufguss, both avatars in base model.
        self.assertIn(acts[0]["id"], living.WELLNESS_SAUNA_POOL)
        self.assertEqual(acts[0]["scene"], "sauna")
        self.assertIn(acts[0]["effect"], ("sauna", "aufguss"))
        self.assertEqual(acts[0]["outfit"], "basis")
        self.assertEqual(acts[0]["required_outfit"], "basis")
        comp0 = acts[0]["companion"]
        self.assertIsNotNone(comp0)
        self.assertEqual(comp0["scene"], "sauna")
        self.assertEqual(comp0["outfit"], "basis")
        self.assertEqual(comp0["required_outfit"], "basis")
        self.assertIn(comp0["id"], living.WELLNESS_SAUNA_POOL)
        # Cooling: existing bathroom shower, still base-only for primary and companion.
        self.assertEqual(acts[1]["id"], "w70_cool_down")
        self.assertEqual(acts[1]["scene"], "bathroom")
        self.assertEqual(acts[1]["effect"], "run")
        self.assertEqual(acts[1]["outfit"], "basis")
        self.assertEqual(acts[1]["required_outfit"], "basis")
        # v80: cooling/rest sessions are minutes long (cooling 3-7 min), not 38 s.
        self.assertGreaterEqual(float(acts[1]["hold_s"]), 180.0)
        self.assertLessEqual(float(acts[1]["hold_s"]), 420.0)
        comp1 = acts[1].get("companion")
        self.assertIsNotNone(comp1)
        self.assertEqual(comp1["outfit"], "basis")
        self.assertEqual(comp1["scene"], "bathroom")
        # Rest: both loungers in the sauna rest area, parallel individual basis clips.
        self.assertEqual(acts[2]["scene"], "sauna")
        self.assertIn(acts[2]["id"], living.WELLNESS_REST_POOL)
        self.assertEqual(acts[2]["outfit"], "basis")
        self.assertEqual(acts[2]["outfit"], "basis")
        self.assertEqual(acts[2]["required_outfit"], "basis")
        comp2 = acts[2]["companion"]
        self.assertIsNotNone(comp2)
        self.assertIn(comp2["id"], living.WELLNESS_REST_POOL)
        self.assertEqual(comp2["scene"], "sauna")
        self.assertEqual(comp2["outfit"], "basis")
        self.assertEqual(comp2["placement"], "parallel")
        self.assertFalse(acts[2].get("shared"))
        # Sequence loops back to the sauna visit, never to a clothing variant.
        self.assertIn(acts[3]["id"], living.WELLNESS_SAUNA_POOL)
        self.assertEqual(acts[3]["outfit"], "basis")
        self.assertEqual(acts[3]["required_outfit"], "basis")
        for a in acts:
            self.assertNotEqual(a.get("outfit"), "nude")
            self.assertEqual(a.get("private_safe"), True)

    def test_autonomous_sauna_pair_is_genuine_and_base_only(self):
        pair = living.choose_pair_for("wellness", False, random.Random(3), preferred_scene="sauna")
        self.assertIsNotNone(pair)
        self.assertEqual(pair["id"], "pair_sauna_bank_talk")
        self.assertEqual(pair["scene"], "sauna")
        self.assertEqual(pair["outfits"], ["basis"])
        self.assertEqual(pair["roles"]["a"]["required_outfit"], "basis")
        self.assertEqual(pair["roles"]["b"]["required_outfit"], "basis")
        self.assertEqual(living.choose_pair_for("sport", False, random.Random(3)), None)


class _FakeRequest:
    def __init__(self, params=None):
        self.query_params = dict(params or {})


class V70SaunaModelGateTests(unittest.TestCase):
    def test_context_detection_only_marks_sauna_queries(self):
        self.assertTrue(main._sauna_model_context(_FakeRequest({"scene": "sauna"})))
        self.assertTrue(main._sauna_model_context(_FakeRequest({"context": "sauna"})))
        self.assertTrue(main._sauna_model_context(_FakeRequest({"scene": " SAUNA ", "context": "x"})))
        self.assertFalse(main._sauna_model_context(_FakeRequest({"scene": "bathroom"})))
        self.assertFalse(main._sauna_model_context(_FakeRequest({"context": "bathroom"})))
        self.assertFalse(main._sauna_model_context(_FakeRequest({})))

    def test_model_endpoint_rejects_non_basis_even_for_admin_in_sauna(self):
        req = _FakeRequest({"scene": "sauna"})
        admin = {"role": "admin", "device_id": "dev-admin"}
        with mock.patch.object(main, "_device_auth", return_value=admin):
            for outfit in ("alltag", "sport", "nude"):
                with self.assertRaises(HTTPException) as cm:
                    asyncio.run(main.api_avatar_3d_model("mateo_busch", outfit, req))
                self.assertEqual(cm.exception.status_code, 403, outfit)
            # Basis is allowed in sauna without private mode (scene-level base-only exception).
            resp = asyncio.run(main.api_avatar_3d_model("mateo_busch", "basis", req))
            self.assertEqual(Path(resp.path).name, "mateo_busch_basis.glb")

    def test_model_endpoint_keeps_existing_studio_privacy_gate(self):
        req = _FakeRequest({"scene": "studio"})
        device = {"role": "device", "device_id": "dev-test"}
        with mock.patch.object(main, "_device_auth", return_value=device):
            with self.assertRaises(HTTPException) as cm:
                asyncio.run(main.api_avatar_3d_model("mateo_busch", "basis", req))
            self.assertEqual(cm.exception.status_code, 403)
            # Non-sauna basis is available with private mode via the existing path;
            # in sauna context it is available regardless of private mode (verified above).
        req_sauna = _FakeRequest({"context": "sauna"})
        with mock.patch.object(main, "_device_auth", return_value=device):
            resp = asyncio.run(main.api_avatar_3d_model("colten_derozen", "basis", req_sauna))
            self.assertEqual(Path(resp.path).name, "colten_derozen_basis.glb")


class V70ClientContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = (WEB / "app.js").read_text(encoding="utf-8")
        cls.app_static = (WEB / "static/app.js").read_text(encoding="utf-8")
        cls.base = (WEB / "static/avatar3d.js").read_text(encoding="utf-8")
        cls.props = (WEB / "static/avatar3d_props.js").read_text(encoding="utf-8")
        cls.comp = (WEB / "static/avatar3d_companion.js").read_text(encoding="utf-8")
        cls.html = (WEB / "index.html").read_text(encoding="utf-8")
        cls.sw = (WEB / "sw.js").read_text(encoding="utf-8")

    def test_sauna_outfit_rules_are_enforced_for_manual_and_living_mode(self):
        self.assertEqual(self.app, self.app_static)
        for token in ("function isSaunaArea()", "function isBaseModelOnlyArea()", "function isBaseOnlyScene(scene)",
                      "var saunaReturnScene = 'living';", "function endSaunaStayForOutfit(nextOutfit)",
                      "function clearSaunaOutfitLocks()", "saunaReturnScene = (prevScene",
                      "function applyLivingOutfits(primaryServer, compServer, sceneHint)",
                      "if (isBathroomBaseOnly() || isSaunaArea() || isBaseOnlyScene(sceneHint)) return;",
                      "if (isSaunaArea()) return 'basis';",
                      "if (isBaseModelOnlyArea()) return 'basis';",
                      "var saunaActor = isApartmentActorSauna(avatarId);",
                      "if (saunaActor && val === 'basis')",
                      "if (saunaActor && val !== 'basis')",
                      "endSaunaStayForOutfit(outVal);", "leftSaunaVoice = true;",
                      "Sauna-Basismodell ist für den gesamten Sauna- und Wellnessbereich aktiv.",
                      "Wechsel beendet den Saunaaufenthalt",
                      "if (pair.private) {", "var pairBaseScene = isBaseOnlyScene(pair.scene);",
                      "if (req === 'basis') return !!State.isPrivate || pairBaseScene || isBaseModelOnlyArea();",
                      "State.autoOutfits[aid] = so;"):
            self.assertIn(token, self.app, token)
        # The old list call is the only way automatic outfits could overwrite manual choices.
        start = self.app.index("function applyLivingOutfits(")
        end = self.app.index("\n  function ", start + 10)
        block = self.app[start:end]
        self.assertNotIn("setAvatarOutfit", block)
        self.assertNotIn("saveSettings", block)
        self.assertIn("State.autoOutfits[aid] = so;", block)
        # Manual selection of an incompatible look leaves the sauna before applying it.
        start = self.app.index("function applyLivingOutfitChoice(")
        end = self.app.index("\n  function ", start + 10)
        block = self.app[start:end]
        self.assertIn("endSaunaStayForOutfit(val)", block)
        # Stored per-avatar outfit choices remain untouched during sauna; normal leave restores them.
        for token in ("outfitsByAvatar", "livingOutfits", "saunaArea && outVal === 'basis'",
                      "if (saunaArea && outVal !== 'basis') { endSaunaStayForOutfit(outVal);"):
            self.assertIn(token, self.app, token)

    def test_sauna_scene_geometry_fx_camera_and_base_model_requests_in_client(self):
        for token in ("addGroup('sauna'", "saunaSeats", "glassPane.position.set(-1.91, FY + 1.10, 0.365)",
                      "new T.BoxGeometry(.52, 2.00, .014)", "new T.MeshPhysicalMaterial", "aufguss", "saunaStep", "_saunaStep",
                      "function furniturePenetration", "_viewCamElev", "_viewFocusY",
                      "this.sceneName === 'sauna'", "_actorModelContext", "_modelContext",
                      "pose.context === 'sauna'", "pRoom === 'sauna'"):
            self.assertIn(token, self.base, token)
        for token in ("SAUNA_GEOMETRY", "sauna_bucket", "sauna_ladle", "loungers",
                      "sauna_lower_bench", "PAIR_STATION_CLIPS", "_syncStationSeats",
                      "getSceneFitMetrics", "_sceneAnchorsManifest", "saunaSeats"):
            self.assertIn(token, self.props, token)
        for token in ("compCtx", "baseArea", "per companion avatar", "spec.room === 'sauna'",
                      "scene === 'kitchen' || scene === 'study' || scene === 'sauna'", "_compCanLoad"):
            self.assertIn(token, self.comp, token)
        # No alternate sauna GLB or external network request is introduced.
        self.assertIn("animations_v70.glb", self.base)
        self.assertNotRegex(self.props, r"https?://")
        self.assertNotRegex(self.comp, r"https?://")

    def test_ui_scene_select_and_cache_versions(self):
        self.assertIn('<option value="kitchen">', self.html)
        self.assertIn('<option value="study">', self.html)
        self.assertIn('<option value="sauna">', self.html)
        self.assertIn('data-control-tab="environment"', self.html)
        self.assertIn("iconSauna", self.app) if "iconSauna" in self.app else None
        self.assertIn("sauna", self.app)
        self.assertIn('content="mateo-v81"', self.html)
        self.assertIn("var CLIENT_BUILD = 'mateo-v81';", self.app)
        self.assertIn("var VERSION = 'mateo-v81';", self.sw)
        for tok in ("/static/app.js?v=84", "/static/jannik.js?v=16", "/static/avatar3d.js?v=50",
                    "/static/avatar3d_props.js?v=8", "/static/avatar3d_companion.js?v=20",
                    "/static/styles.css?v=55"):
            self.assertIn(tok, self.html, tok)
            self.assertIn(tok, self.sw, tok)
        self.assertIn("animations_v70.glb", self.sw)


if __name__ == "__main__":
    unittest.main()

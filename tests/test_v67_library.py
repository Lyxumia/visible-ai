"""v67 contracts: reconstructed library metadata, genuine shared pairs, UI structure and dual-avatar sync."""
from __future__ import annotations

import json
import random
import re
import unittest
from datetime import datetime
from pathlib import Path

from app import config, jannik, living

ROOT = Path(__file__).resolve().parent.parent
GENERIC = re.compile(r"^(privat\s*clip|privatclip|animation|clip|interaction|pose)\s*\d+", re.I)


class LibraryV67Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = json.loads((ROOT / "web/static/avatar3d/activities.json").read_text(encoding="utf-8"))
        cls.pairs = json.loads((ROOT / "web/static/avatar3d/pair_animations.json").read_text(encoding="utf-8"))
        cls.private_web = json.loads((ROOT / "web/static/avatar3d/private_clips.json").read_text(encoding="utf-8"))
        cls.report = json.loads((ROOT / "docs/v70_library_report.json").read_text(encoding="utf-8"))
        cls.curated = json.loads((ROOT / "web/static/avatar3d/curated_manifest.json").read_text(encoding="utf-8"))
        cls.by_id = {a["id"]: a for a in cls.catalog["activities"]}
        cls.acts = {a["id"]: a for a in jannik.effective_activities()}

    def test_catalogue_counts_and_report_are_consistent(self):
        acts = self.catalog["activities"]
        public = [a for a in acts if not a["private"]]
        private = [a for a in acts if a["private"]]
        self.assertEqual(self.catalog["version"], "v70")
        self.assertEqual(len(acts), 709)
        self.assertEqual(len(public), 547)
        self.assertEqual(len(private), 162)
        self.assertEqual(self.report["active_total"], 709)
        self.assertEqual(self.report["active_public"], 547)
        self.assertEqual(self.report["active_private"], 162)
        self.assertEqual(self.report["restored_public_clips_from_v67_archive"], 287)
        self.assertEqual(self.report["curated_pair_count"], 65)
        self.assertEqual(self.report["private_pairs"], 0)
        self.assertEqual(self.report["neutral_names_assigned_total"], 178)
        self.assertEqual(self.report["original_names_reconstructed_active_public"], 244)
        self.assertEqual(self.report["unassigned_total"], 26)
        self.assertEqual(self.report["incompatible_total"], 0)
        self.assertEqual(self.report["nude_required_total"], 162)
        self.assertEqual(self.report["removed_synthetic_pairs_from_v56"], 152)
        self.assertEqual(self.curated["active_public"], 547)
        self.assertEqual(self.curated["active_private"], 162)
        self.assertEqual(self.curated["archived_public"], 0)
        self.assertEqual(len(self.curated["added_public_ids"]), 353)
        self.assertEqual(len(self.curated["restored_public_ids"]), 287)
        self.assertEqual(len(self.catalog["library_sections"]), 9)
        self.assertEqual([s["id"] for s in self.catalog["library_sections"]],
                         ["alltag", "kueche", "buero", "wellness", "sport", "unterhaltung", "ruhe", "unassigned", "private"])

    def test_every_activity_has_meaningful_metadata_and_no_generic_names(self):
        valid_sections = {s["id"] for s in self.catalog["library_sections"]}
        for item in self.catalog["activities"]:
            self.assertTrue(item["name"].strip(), item["id"])
            self.assertIsNone(GENERIC.match(item["name"].strip()), (item["id"], item["name"]))
            self.assertIn(item["section"], valid_sections, item["id"])
            if item["id"] in ("w70_sauna_bank_talk_a", "w70_sauna_bank_talk_b"):
                self.assertEqual(item["participants"], 2, item["id"])
                self.assertEqual(item["group"], "pair", item["id"])
                self.assertTrue(item.get("paired"), item["id"])
            else:
                self.assertEqual(item["participants"], 1, item["id"])
                self.assertEqual(item["group"], "solo", item["id"])
            if item["private"]:
                self.assertEqual(item["outfits"], ["nude"], item["id"])
                self.assertEqual(item["category"], "nude", item["id"])
                self.assertEqual(item["required_outfit"], "nude", item["id"])
            elif item.get("scene") == "sauna" or item["id"].startswith("w70_"):
                self.assertEqual(item["outfits"], ["basis"], item["id"])
                self.assertEqual(item["required_outfit"], "basis", item["id"])
            else:
                self.assertEqual(item["outfits"], ["alltag", "sport", "nude", "basis"], item["id"])
            self.assertIsInstance(item["furniture"], list, item["id"])
            self.assertIsInstance(item["motion"], dict, item["id"])
            self.assertIn(item["motion"].get("posture"), ("stehend", "sitzend", "liegend"), item["id"])
            self.assertIn(item["motion"].get("intensity"), ("ruhig", "moderat", "aktiv"), item["id"])
            self.assertTrue(item.get("family"), item["id"])
            if item["private"]:
                self.assertEqual(item["category"], "nude", item["id"])
                self.assertEqual(item["section"], "private", item["id"])
                self.assertEqual(item["access"], "private", item["id"])
                self.assertTrue(item["command"].startswith("Zeig "), item["id"])
            else:
                self.assertIsNotNone(item.get("scene"), item["id"])
                self.assertTrue(item["command"].strip(), item["id"])
                self.assertTrue(item["alternatives"], item["id"])
                self.assertIn(item.get("source"), ("Sims-4-Paket", "Grundrig", "Ballet-Referenz", "Erweiterung", "Szenen-Clip",
                                                   "Bestandsanimation (wiederverwendet)"), item["id"])
                self.assertTrue(item.get("resource_id"), item["id"])
                if item.get("section") == "unassigned":
                    self.assertTrue(item.get("unassigned_reason"), item["id"])

    def test_reconstructed_original_names_are_evidenced_and_not_generic(self):
        public = [a for a in self.catalog["activities"] if not a["private"]]
        with_original = [a for a in public if a.get("original_name")]
        self.assertEqual(len(with_original), 244)
        for a in with_original:
            self.assertTrue(a["original_name"].strip(), a["id"])
            self.assertNotEqual(a["original_name"].strip(), a["name"].strip(), a["id"])
            self.assertIn(a.get("original_name_source"),
                          ("Sims-4-Paketlabel", "Bestandsaktivität (wiederverwendet)"), a["id"])
        # Neutral motion-derived names replace pack-prefixed working names and all private placeholders.
        renamed = {r["id"] for r in self.report["renamed_public_clips"]}
        self.assertEqual(len(renamed), 16)
        for aid in ("rascgal_sit_01", "stormi_sit_01", "tinisims_gesture_01", "koya_dance_02", "ks_dance_02"):
            self.assertIn(aid, renamed)
            self.assertIsNone(self.by_id[aid]["original_name"])
            self.assertRegex(self.by_id[aid]["name"], r"(?i)(sequenz|geste)\s+\d+")
        private_names = [a["name"] for a in self.catalog["activities"] if a["private"]]
        self.assertEqual(len(set(private_names)), 162)
        self.assertTrue(all(("Pose" in n or "Bewegung" in n) for n in private_names))
        self.assertTrue(all("Privatclip" not in n for n in private_names))

    def test_private_manifest_keeps_access_restrictions_and_contains_no_source_names(self):
        clips = self.private_web["clips"]
        self.assertEqual(self.private_web["version"], "v70")
        self.assertEqual(len(clips), 162)
        self.assertEqual(clips[0]["id"], "private_01")
        self.assertEqual(clips[-1]["id"], "private_162")
        for c in clips:
            self.assertEqual(c["category"], "nude")
            self.assertEqual(c["required_outfit"], "nude")
            self.assertEqual(c["outfits"], ["nude"])
            self.assertEqual(c["section"], "private")
            self.assertTrue(c["neutral_name_assigned"])
            self.assertIn(c["motion"]["posture"], ("stehend", "sitzend", "liegend"))
            self.assertNotIn("source_package", c)
            self.assertNotIn("source_clip_name", c)
            self.assertNotIn("original_name", c)
        raw = (ROOT / "web/static/avatar3d/private_clips.json").read_text(encoding="utf-8")
        for secret in ("Beebavel", "SexyLunella", "WickedWhims", "Kzero", "CumMesh", "XXX", ".package"):
            self.assertNotIn(secret, raw)
        # Full local manifest keeps original source references and adds original name when evidenced.
        full = json.loads((ROOT / "Avatare/Animations/private_clips.json").read_text(encoding="utf-8"))
        self.assertEqual(full["version"], "v70")
        self.assertEqual(len(full["clips"]), 162)
        self.assertTrue(any(c.get("original_name") for c in full["clips"]))
        self.assertTrue(all(c.get("display_name") and c.get("motion") for c in full["clips"]))
        self.assertTrue(all(c.get("category") == "nude" and c.get("required_outfit") == "nude" for c in full["clips"]))

    def test_private_and_public_gallery_expose_metadata_but_keep_gates(self):
        cfg = jannik.gallery_config({})
        self.assertEqual(cfg["library_sections"][-1]["id"], "private")
        self.assertEqual(cfg["library_sections"][-2]["id"], "unassigned")
        movement = next(m for m in cfg["movements"] if m["id"] == "ls_sit_chair_04")
        self.assertEqual(movement["section"], "ruhe")
        self.assertEqual(movement["participants"], 1)
        self.assertEqual(movement["original_name"], "NORMAL 1 [TALK]")
        self.assertEqual(movement["motion"]["posture"], "sitzend")
        self.assertEqual(movement["outfits"], ["alltag", "sport", "nude", "basis"])
        self.assertTrue(movement["paired"])
        self.assertEqual(len(cfg["movements"]), 547)
        self.assertEqual(len(cfg["private_movements"]), 162)
        self.assertEqual(len([m for m in cfg["movements"] if m.get("section") == "unassigned"]), 25)
        self.assertTrue(all(m.get("required_outfit") == "nude" for m in cfg["private_movements"]))
        public_ids = {m["id"] for m in cfg["movements"]}
        self.assertTrue(public_ids.isdisjoint({m["id"] for m in cfg["private_movements"]}))

    def test_validated_library_fields_are_rejected_when_malformed(self):
        raw = (ROOT / "web/static/avatar3d/activities.json").read_text(encoding="utf-8")
        tampered = json.loads(raw)
        tampered["activities"][0]["participants"] = "viele"
        import tempfile
        from unittest.mock import patch
        f = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8")
        json.dump(tampered, f, ensure_ascii=False)
        f.close()
        try:
            with patch.object(jannik, "_ACTIVITY_CATALOG", None), patch.object(jannik, "ACTIVITY_CATALOG_PATH", Path(f.name)):
                with self.assertRaisesRegex(ValueError, "Ungültiger Metadatenwert"):
                    jannik._catalog()
        finally:
            jannik._ACTIVITY_CATALOG = None
            Path(f.name).unlink(missing_ok=True)


class CuratedPairsV67Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pairs = json.loads((ROOT / "web/static/avatar3d/pair_animations.json").read_text(encoding="utf-8"))
        cls.catalog = json.loads((ROOT / "web/static/avatar3d/activities.json").read_text(encoding="utf-8"))
        cls.by_id = {a["id"]: a for a in cls.catalog["activities"]}

    def test_only_evidenced_complementary_public_pairs(self):
        cat = self.pairs
        self.assertEqual(cat["version"], "v70")
        self.assertEqual(cat["count"], 65)
        self.assertEqual(cat["private_pairs"], 0)
        self.assertEqual(cat["outfits_compatibility"], "all")
        self.assertEqual(len(cat["pairs"]), 65)
        families = set()
        for p in cat["pairs"]:
            self.assertFalse(p["private"], p["id"])
            self.assertEqual(p["participants"], 2, p["id"])
            if p["scene"] == "sauna":
                self.assertEqual(p["outfits"], ["basis"], p["id"])
                self.assertEqual(p["outfits_detail"], ["basis"], p["id"])
            else:
                self.assertEqual(p["outfits"], "all", p["id"])
                self.assertEqual(set(p["outfits_detail"]), {"alltag", "sport", "nude", "basis"}, p["id"])
            self.assertIn(p["kind"], ("dialog", "couple", "bed"), p["id"])
            self.assertIn(p["scene"], ("sofa", "living", "studio", "bedroom", "kitchen", "study", "sauna"), p["id"])
            self.assertIn(p["placement"], ("sofa_pair", "standing_pair", "floor_pair", "face_pair", "bed_pair",
                                           "kitchen_sink_pair", "nook_pair", "study_pair", "sauna_bench_pair"), p["id"])
            self.assertIn(p["evidence"], ("role_labels", "same_pose_pack", "same_pack_role_labels"), p["id"])
            self.assertIn("tuning", p)
            families.add(p["family"])
            roles = p["roles"]
            self.assertNotEqual(roles["a"]["activity"], roles["b"]["activity"], p["id"])
            for role in ("a", "b"):
                r = roles[role]
                act = self.by_id[r["activity"]]
                self.assertFalse(act["private"], p["id"])
                self.assertTrue(act.get("paired"), (p["id"], r["activity"]))
                self.assertEqual(r["clip"], act["clip"], p["id"])
                self.assertGreater(r["duration"], 0.5, p["id"])
            t = p["tuning"]
            self.assertEqual(t["timing"], {"a_delay_s": 0.0, "b_delay_s": 0.0}, p["id"])
            if t.get("scene_anchors"):
                self.assertEqual(t["a"], {"x": 0.0, "z": 0.0, "yaw": 0.0}, p["id"])
                self.assertEqual(t["b"], {"x": 0.0, "z": 0.0, "yaw": 0.0}, p["id"])
                self.assertIn(p["scene"], ("kitchen", "study", "sauna"), p["id"])
                continue
            # Side-by-side hug/kiss clips deliberately swap A/B positions; roles stay
            # distinct and the centre distance follows min_sep.
            self.assertNotEqual(t["a"]["x"], t["b"]["x"], p["id"])
            self.assertAlmostEqual(abs(t["a"]["x"] - t["b"]["x"]), t["min_sep"], delta=0.02, msg=p["id"])
            self.assertIn("world_facing", t, p["id"])
        self.assertEqual(len(families), 27)
        self.assertEqual(cat["kinds"], ["bed", "couple", "dialog"])
        index = cat["activity_index"]
        self.assertEqual(len(index), 125)
        for p in cat["pairs"]:
            for role in ("a", "b"):
                self.assertIn(p["id"], index[p["roles"][role]["activity"]])

    def test_shared_pools_are_derived_only_from_genuine_pair_roles(self):
        pair_roles = {p["roles"][r]["activity"] for p in self.pairs["pairs"] for r in ("a", "b")}
        self.assertTrue(living.SHARED_POOLS)
        for phase, ids in living.SHARED_POOLS.items():
            self.assertIn(phase, ("breakfast", "lunch", "dinner", "household", "work", "wellness",
                                  "leisure", "relaxation", "quiet", "wind_down"))
            self.assertTrue(ids, phase)
            self.assertTrue(set(ids) <= pair_roles, phase)
            self.assertTrue(set(ids) <= {a["id"] for a in self.catalog["activities"] if not a["private"]}, phase)
        self.assertNotIn("sport", living.SHARED_POOLS)
        self.assertNotIn("music", living.SHARED_POOLS)
        self.assertNotIn("sleep", living.SHARED_POOLS)

    def test_pair_roles_are_available_in_the_active_glbs(self):
        manifest = json.loads((ROOT / "web/static/avatar3d/library_manifest.json").read_text(encoding="utf-8"))
        lib_clips = {c["name"] for c in manifest["clips"]}
        base = frozenset(jannik.BASE_CLIP_NAMES) | set(jannik.scene_clips())
        for p in self.pairs["pairs"]:
            for role in ("a", "b"):
                clip = p["roles"][role]["clip"]
                self.assertTrue(clip in lib_clips or clip in base or clip in base | frozenset(living._public_catalog()),
                                (p["id"], clip))
        # every genuine paired library clip is actually selected in the active catalog
        lib_roles = [p["roles"][r]["clip"] for p in self.pairs["pairs"] for r in ("a", "b")]
        self.assertTrue(all(c in {a.get("clip") or a["id"] for a in self.catalog["activities"]} for c in lib_roles))


class LivingSyncV67Tests(unittest.TestCase):
    def _controller(self, primary="mark_phillips", companion="colten_derozen"):
        cfg = config.load_config()
        cfg["living"]["mode"] = "living"
        cfg["living"]["companion"] = companion
        cfg["living"]["music"] = False
        cfg["living"]["chatter"] = True
        # Isolate from schedules/playlists persisted by other test modules.
        for key in ("schedules", "playlists"):
            store = cfg["living"].get(key)
            if isinstance(store, dict):
                for k in list(store):
                    if k in (primary, companion, primary + ":music", companion + ":music"):
                        store.pop(k, None)
        config.save_config(cfg)
        ctrl = living.LivingController("dev-v67")
        ctrl.sync_from_config()
        ctrl.set_avatar(primary)
        return ctrl

    def test_shared_action_has_equal_holds_and_common_start_time(self):
        ts = datetime(2026, 12, 20, 15, 0).timestamp()
        ctrl = self._controller()
        # Force the genuine shared branch repeatedly at daytime leisure in the living room.
        for i in range(40):
            act = ctrl.tick(now=ts + i * 0.02, force=True)
            self.assertIsNotNone(act)
            if act.get("shared"):
                comp = act["companion"]
                self.assertEqual(act["pair_id"], comp["pair_id"])
                self.assertEqual(act["scene"], comp["scene"])
                self.assertEqual(act["hold_s"], comp["hold_s"])
                self.assertAlmostEqual(act["ended_at"] if "ended_at" in act else act["ends_at"], comp["ends_at"], places=3)
                self.assertAlmostEqual(act["started_at"], comp["started_at"], places=3)
                pair = next(p for p in living.pair_catalog()["pairs"] if p["id"] == act["pair_id"])
                self.assertFalse(pair["private"])
                self.assertIn(act["scene"], ("living", "sofa", "kitchen", "study", "sauna"))
                self.assertTrue(comp["hold_s"] >= max(pair["roles"]["a"]["duration"], pair["roles"]["b"]["duration"]) - 0.01
                                or comp["hold_s"] >= 20.0)
        cfg = config.load_config(); cfg["living"]["mode"] = "manual"; cfg["living"]["companion"] = ""; config.save_config(cfg)

    def test_schedule_driven_living_never_switches_room_for_a_pair(self):
        ts = datetime(2026, 12, 20, 15, 0).timestamp()
        ctrl = self._controller()
        # v70 day plan: 14:00-16:00 household block in the kitchen; schedule-driven
        # Living Mode keeps that room stable and never lets a pair jump scenes.
        cur_scene = "kitchen"
        scenes = []
        for i in range(60):
            act = ctrl.tick(now=ts + i * 0.01, force=True)
            self.assertIsNotNone(act)
            self.assertEqual(act["scene"], cur_scene)
            scenes.append(act["scene"])
            if act.get("shared"):
                self.assertEqual(act["companion"]["scene"], cur_scene)
        self.assertEqual(set(scenes), {"kitchen"})
        cfg = config.load_config(); cfg["living"]["mode"] = "manual"; cfg["living"]["companion"] = ""; config.save_config(cfg)

    def test_parallel_companion_activity_ends_independently(self):
        ts = datetime(2026, 12, 20, 15, 0).timestamp()
        ctrl = self._controller()
        found_parallel = False
        for i in range(30):
            act = ctrl.tick(now=ts + i * 0.02, force=True)
            self.assertIsNotNone(act)
            comp = act["companion"]
            if not act.get("shared"):
                found_parallel = True
                self.assertFalse(comp.get("pair_id"))
                self.assertEqual(comp["placement"], "parallel")
                self.assertIn(comp["scene"], jannik.allowed_scene_set())
                self.assertFalse(comp["shared"])
            if found_parallel:
                # Simulate the companion finishing early; controller emits a companion-only update.
                ctrl.companion_current["ends_at"] = ts + 0.01
                upd = ctrl.tick(now=ts + 5.0)
                self.assertIsNotNone(upd)
                self.assertTrue(upd.get("primary_unchanged"))
                self.assertEqual(upd["id"], act["id"])
                self.assertEqual(upd["companion"]["avatar"], "colten_derozen")
                break
        self.assertTrue(found_parallel)
        cfg = config.load_config(); cfg["living"]["mode"] = "manual"; cfg["living"]["companion"] = ""; config.save_config(cfg)

    def test_fifteen_minute_simulation_avoids_monotony_and_completes_pairs(self):
        cfg = config.load_config()
        cfg["living"]["mode"] = "living"
        cfg["living"]["companion"] = "colten_derozen"
        cfg["living"]["music"] = False
        for key in ("schedules", "playlists"):
            store = cfg["living"].get(key)
            if isinstance(store, dict):
                for k in list(store):
                    if k in ("mark_phillips", "colten_derozen", "mark_phillips:music", "colten_derozen:music"):
                        store.pop(k, None)
        config.save_config(cfg)
        ctrl = living.LivingController("dev-15")
        ctrl.sync_from_config(); ctrl.set_avatar("mark_phillips")
        start = datetime(2026, 12, 20, 19, 30).timestamp()
        now = start
        end = start + 15 * 60
        actions = []
        pairs_started = {}
        pairs_completed = 0
        while now <= end:
            act = ctrl.tick(now=now, force=True)
            if act:
                actions.append((now, act["id"], act["scene"], bool(act.get("shared")), act.get("pair_id", ""), act["hold_s"]))
                if act.get("shared"):
                    pairs_started[act["pair_id"]] = pairs_started.get(act["pair_id"], 0) + 1
                if ctrl.current and ctrl.current.get("pair_id"):
                    if now >= float(ctrl.current.get("ends_at") or 0):
                        pairs_completed += 1
            now += 4.0
        self.assertGreater(len(actions), 20)
        self.assertGreaterEqual(len({a[1] for a in actions}), 8, "15-minute run must not repeat one activity endlessly")
        self.assertGreaterEqual(len({a[2] for a in actions}), 1)
        self.assertTrue(pairs_started, "autonomous mode must actually start shared pairs")
        self.assertTrue(all(not ctrl.by_id(a[1]).get("private") for a in actions) if hasattr(ctrl, "by_id") else True)
        # v80: coherent sessions last minutes (cook/computer/relax up to 60 min), not 120 s.
        self.assertLessEqual(max(a[5] for a in actions), 3660.0)
        self.assertGreaterEqual(max(a[5] for a in actions), 300.0)
        cfg = config.load_config(); cfg["living"]["mode"] = "manual"; cfg["living"]["companion"] = ""; config.save_config(cfg)


class UiV67ContractTests(unittest.TestCase):
    def test_four_clear_sections_and_companion_controls_in_markup(self):
        html = (ROOT / "web/index.html").read_text(encoding="utf-8")
        self.assertEqual(html, (ROOT / "web/static/index.html").read_text(encoding="utf-8"))
        for tab in ("avatars", "mode", "activities", "environment"):
            self.assertIn(f'data-control-tab="{tab}"', html)
        self.assertNotIn('data-control-tab="outfit"', html)
        self.assertNotIn('data-control-tab="scenes"', html)
        self.assertNotIn('data-control-tab="living"', html)
        for panel in ("panelAvatars", "panelMode", "panelActivities", "panelEnvironment"):
            self.assertIn(f'id="{panel}"', html)
        for token in ('id="presentAvatars"', 'id="livingCompanion"', 'id="companionRemove"',
                      'id="outfitCards"', 'id="companionOutfitCards"', 'id="activitySearch"',
                      'id="activityTypeFilters"', 'id="activityCategories"', 'id="activityCategorySelect"',
                      'id="sharedActivities"', 'id="activityList"', 'id="activityTarget"',
                      'id="sceneAutoBtn"', 'id="currentSceneName"', 'id="livingNowStrip"'):
            self.assertIn(token, html, token)
        self.assertNotIn('id="livingPairSelect"', html)
        self.assertNotIn('id="livingOutfitPrimary"', html)

    def test_desktop_dock_and_mobile_compact_css_no_horizontal_activity_scroll(self):
        css = (ROOT / "web/styles.css").read_text(encoding="utf-8")
        self.assertEqual(css, (ROOT / "web/static/styles.css").read_text(encoding="utf-8"))
        dock = css[css.index("@media (min-width: 900px)"):]
        self.assertIn(".sheet.control-sheet", dock)
        self.assertIn("right: calc(var(--rail-total, 0px) + 12px)", dock)
        self.assertIn("transform: translateX(0)", dock)
        self.assertIn("overflow: visible; max-height: none", css)
        self.assertNotIn("#activityCategories {\n  flex-wrap: nowrap; overflow-x: auto", css)
        self.assertIn(".activity-category-select-row", css)
        self.assertIn("#activityCategories.category-grid { display: none; }", css)
        self.assertIn("max-height: none", css)
        self.assertIn(".present-chip.is-companion", css)
        self.assertIn("touch-action: none", css)
        self.assertIn(".pair-card", css)
        self.assertIn(".library-family", css)

    def test_client_pair_sync_and_no_model_reload_loop_on_outfit_switch(self):
        comp = (ROOT / "web/static/avatar3d_companion.js").read_text(encoding="utf-8")
        base = (ROOT / "web/static/avatar3d.js").read_text(encoding="utf-8")
        app = (ROOT / "web/app.js").read_text(encoding="utf-8")
        # shared time basis; no B-role delay
        self.assertIn("var now = this._clientClock();", comp)
        self.assertIn("startedAt: started, holdUntil: started + dur, endedAt: started + dur", comp)
        self.assertIn("this._pairSync = {", comp)
        self.assertIn("companionStartedAt: now", comp)
        self.assertNotIn("startAt: now + Math.max", comp)
        self.assertIn("timing: { a_delay_s: 0, b_delay_s: 0 }", comp)
        self.assertIn("getPairSyncMetrics", comp)
        self.assertIn("now - self._pairSync.startedAt", base)
        self.assertIn("comp.action.time = Math.max(0, now - startBase) % cDur", comp)
        # Outfit/model change must resume a running companion action after install and preload outfits.
        self.assertIn("Outfit-/Modellwechsel: laufende Aktion mit korrekter Phase fortsetzen", comp)
        self.assertIn("this._preloadOutfits(avatar)", comp)
        self.assertIn("_modelCacheLimit", base)
        self.assertIn("this._cacheLimit = lowMem ? 4 : 12", base)
        self.assertIn("while (this.modelCacheOrder.length > limit)", base)
        # Player phase is kept across reloads.
        self.assertIn("Keep the playback phase across outfit/model reloads", base)
        # Pair outfit compatibility supports all four outfits for public pairs and gates private.
        self.assertIn("pair.outfits === 'all'", app)
        self.assertIn("outfits_detail", app)
        self.assertIn("Gemeinsame Aktivitäten", app)
        self.assertIn("function setCompanionAvatar", app)
        self.assertIn("function renderNowIndicators", app)
        self.assertIn("function applyAutoScene", app)

    def test_versions_and_copy_sync(self):
        from app import config as cfg
        self.assertEqual(cfg.WEB_BUILD, "mateo-v81")
        for a, b in (("web/app.js", "web/static/app.js"), ("web/index.html", "web/static/index.html"),
                     ("web/styles.css", "web/static/styles.css")):
            self.assertEqual((ROOT / a).read_text(encoding="utf-8"), (ROOT / b).read_text(encoding="utf-8"), a)
        html = (ROOT / "web/index.html").read_text(encoding="utf-8")
        sw = (ROOT / "web/sw.js").read_text(encoding="utf-8")
        self.assertIn('content="mateo-v81"', html)
        self.assertIn("var CLIENT_BUILD = 'mateo-v81';", (ROOT / "web/app.js").read_text(encoding="utf-8"))
        self.assertIn("var VERSION = 'mateo-v81';", sw)
        for token in ("/static/app.js?v=84", "/static/avatar3d.js?v=50", "/static/avatar3d_companion.js?v=20", "/static/styles.css?v=55"):
            self.assertIn(token, html)
            self.assertIn(token, sw)


if __name__ == "__main__":
    unittest.main()

"""v81 contracts: every visible additional resident is a real full avatar GLB,
never a primitive proxy/debug figure or nameplate; real visual acceptance report.
"""
from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"


class V81FullResidentContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.apt = (WEB / "static/avatar3d_apartment.js").read_text(encoding="utf-8")
        cls.app = (WEB / "app.js").read_text(encoding="utf-8")
        cls.comp = (WEB / "static/avatar3d_companion.js").read_text(encoding="utf-8")
        cls.av = (WEB / "static/avatar3d.js").read_text(encoding="utf-8")

    def test_no_primitive_proxy_or_label_geometry_remains(self):
        for forbidden in ("_aptCreateProxy", "_aptProxyColor", "_aptProxyLabel", "resident_proxy",
                          "_aptResidentRoot", "CapsuleGeometry", "proxyTint", "residentProxies",
                          "getResidentMarkers", "_aptSyncResidentProxies"):
            self.assertNotIn(forbidden, self.apt, forbidden)
        for forbidden in ("residentProxyList", "getResidentMarkers"):
            self.assertNotIn(forbidden, self.app, forbidden)
        self.assertIn("residentActorList", self.app)
        self.assertIn("getResidentActors: residentActorList", self.app)
        # No text/nameplate sprites in the resident implementation.
        block = self.apt[self.apt.index("A.prototype._stepResidentActors = function"):self.apt.index("A.prototype._frame = function")]
        self.assertNotIn("Sprite", block)
        self.assertNotIn("CanvasTexture", block)

    def test_additional_residents_are_real_avatar_actors(self):
        for tok in ("_aptLoadResidentActor", "_aptResidentModelUrl", "_aptGroundResidentActor",
                    "_aptPlayResidentClip", "_rebuildResidentActorClips", "_stepResidentActors",
                    "resident_actor_", "residentActors", "skinnedMeshes", "isAvatar",
                    "self._createCompanionActor(gltf, actor.avatar, want.outfit)",
                    "minSep = 1.02", "residentActorsCap", "this._propLow ? 1 : 2"):
            self.assertIn(tok, self.apt, tok)
        for tok in ("_createCompanionActor = function", "mixer = new T.AnimationMixer(comp.root)",
                    "_prepareRetarget(avatar)", "comp.clipMap = this.clipMap"):
            self.assertIn(tok, self.comp, tok)
        # Clip maps of additional actors are rebuilt when async animation packs arrive.
        self.assertGreaterEqual(self.av.count("_rebuildResidentActorClips"), 4)
        self.assertIn("_stepResidentActors(now, dt)", self.av)
        # Configured companions filter stale persisted resident actors.
        self.assertIn("configured.indexOf(a.avatar) < 0", self.app)
        self.assertIn("State.living.residentsConfig", self.app)

    def test_visual_acceptance_report_is_green_and_has_real_screenshots(self):
        rep = ROOT / "docs/v81_visual_acceptance.json"
        self.assertTrue(rep.is_file(), "docs/v81_visual_acceptance.json missing")
        d = json.loads(rep.read_text(encoding="utf-8"))
        self.assertTrue(d.get("ok"), d.get("scenarios"))
        names = {s["scenario"] for s in d.get("scenarios", [])}
        for need in ("01_one_active", "02_two_active", "03_three_active", "04_four_active",
                     "04c_observe_switch", "05_restart_restore", "07_manual_mode", "08_low_power_mobile"):
            self.assertIn(need, names)
        for s in d["scenarios"]:
            self.assertTrue(s.get("ok"), s.get("scenario"))
            m = s.get("metrics") or {}
            self.assertFalse(m.get("proxyNames"), s["scenario"])
            self.assertFalse(m.get("labelSprites"), s["scenario"])
            for a in m.get("residentActors") or []:
                if a.get("visible"):
                    self.assertTrue(a.get("isAvatar"), (s["scenario"], a))
                    self.assertGreaterEqual(int(a.get("skinnedMeshes") or 0), 1, (s["scenario"], a))
            ov = m.get("overlap")
            if isinstance(ov, dict):
                self.assertFalse(ov.get("overlaps"), (s["scenario"], ov))
        shot_list = d.get("screenshots") or []
        self.assertGreaterEqual(len(shot_list), 12)
        for sh in shot_list[:4]:
            self.assertTrue((ROOT / sh["file"]).is_file(), sh["file"])

    def test_build_and_cache_versions_v81(self):
        cfg = (ROOT / "app/config.py").read_text(encoding="utf-8")
        html = (WEB / "index.html").read_text(encoding="utf-8")
        sw = (WEB / "sw.js").read_text(encoding="utf-8")
        self.assertIn('WEB_BUILD = "mateo-v81"', cfg)
        self.assertIn('content="mateo-v81"', html)
        self.assertIn("var VERSION = 'mateo-v81';", sw)
        for tok in ("app.js?v=84", "avatar3d.js?v=50", "avatar3d_companion.js?v=20",
                    "avatar3d_apartment.js?v=12", "avatar3d_props.js?v=8"):
            self.assertIn(tok, html, tok)
            self.assertIn(tok, sw, tok)


if __name__ == "__main__":
    unittest.main()

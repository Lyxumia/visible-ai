"""v57: sofa/bed anti-sink grounding, companion parity, scanner diagnostics and regression contracts."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

if not os.environ.get("VISIBLE_DATA"):
    os.environ["VISIBLE_DATA"] = tempfile.mkdtemp(prefix="v57_furniture_test_")

ROOT = Path(__file__).resolve().parent.parent


class FurnitureGroundingContractTests(unittest.TestCase):
    def test_shared_penetration_metric_and_client_scanners_exist(self):
        js = (ROOT / "web/static/avatar3d.js").read_text(encoding="utf-8")
        comp = (ROOT / "web/static/avatar3d_companion.js").read_text(encoding="utf-8")
        app = (ROOT / "web/app.js").read_text(encoding="utf-8")
        for tok in ("function furniturePenetration(body, indices, scene, floor)",
                    "furniturePenetration: furniturePenetration",
                    "Avatar3DClient.prototype._furniturePenetration",
                    "Avatar3DClient.prototype.scanFurniture",
                    "Avatar3DClient.prototype._furnitureIndices",
                    "box(x, y, z, -1.12, 1.12, 0.28, 0.44, -1.58, -0.68)",
                    "box(x, y, z, -1.265, 1.265, 0.105, 0.285, -1.76, -0.67)",
                    "box(x, y, z, 1.12, 1.28, 0.15, 0.63, -1.755, -0.675)",
                    "box(x, y, z, -1.12, 1.12, 0.275, 0.925, -1.795, -1.585)",
                    "box(x, y, z, -0.98, 0.98, 0.35, 0.55, -2.60, -0.40)",
                    "box(x, y, z, -1.02, 1.02, 0.12, 0.35, -2.63, -0.37)",
                    "box(x, y, z, -0.93, 0.93, 0.005, 0.145, -2.54, -0.46)",
                    "v57: no body part (especially legs/feet) may sink into sofa or bed volumes",
                    "this.root.position.y += Math.max(0.002, 0.443 - w.y)",
                    "this.root.position.y += Math.max(0.002, 0.553 - w.y)",
                    "this._sofaFoldCache"):
            self.assertIn(tok, js)
        for tok in ("I.furniturePenetration(body, comp._furnitureIdx, furScene, floor)",
                    "v57", "this._sofaFoldCache", "A.prototype.scanCompanionFurniture",
                    "this._applyCompanionLegFold(comp, bestA, bestS)",
                    "Math.max(0.002, 0.443 - w.y)", "Math.max(0.002, 0.553 - w.y)"):
            self.assertIn(tok, comp)
        self.assertIn("window.__mateoDebugFurnitureScan", app)
        self.assertIn("scanCompanionFurniture", app)
        self.assertEqual(app, (ROOT / "web/static/app.js").read_text(encoding="utf-8"))

    def test_seat_tuning_turns_backfacing_clips_and_removes_standing_rejection_14(self):
        js = (ROOT / "web/static/avatar3d.js").read_text(encoding="utf-8")
        for cid in ("ls_rejection_03", "ls_rejection_04", "ls_rejection_05", "ls_rejection_11",
                    "ls_rejection_12", "ls_sit_chair_03", "ls_sit_chair_05"):
            self.assertIn(f"'{cid}': {{z: -1.00, yaw: Math.PI}}", js, cid)
        self.assertNotIn("'ls_rejection_14': {z: -1.00, feet: true}", js)
        self.assertIn("/^ls_rejection_(?:0[3-5]|09|1[12])$/", js)
        self.assertNotIn("1[124]", js)

    def test_bed_edge_and_hanging_legs_placement(self):
        js = (ROOT / "web/static/avatar3d.js").read_text(encoding="utf-8")
        comp = (ROOT / "web/static/avatar3d_companion.js").read_text(encoding="utf-8")
        for src in (js, comp):
            self.assertIn("var bedEdgeZ = -0.40;", src)
            self.assertIn("top - 0.015 - ", src)
            self.assertIn("Math.max(top - 0.015 - bedSeatY, floor - bounds.minY)" if src is js
                          else "Math.max(top - 0.015 - bedSeatY, floor - b.minY)", src)
            self.assertIn("centerZ - (b.minZ + b.maxZ) / 2" if src is comp else
                          "centerZ + (info.z || 0) - (bounds.minZ + bounds.maxZ) / 2", src)
            self.assertIn("(-0.355) - w.z + 0.01", src)

    def test_v54_fixed_furniture_constants_and_scan_findings_are_preserved(self):
        js = (ROOT / "web/static/avatar3d.js").read_text(encoding="utf-8")
        for needle in ("var top = bed ? 0.55 : 0.44;", "var centerZ = bed ? -1.50 : -1.13;",
                       "support.scale.set(1, 1, 1);", "_groundFurniturePose", "SEAT_TUNING", "SOFA_LIE",
                       "_applyLegFold", "uprightBed", "camZoom"):
            self.assertIn(needle, js)

    def test_build_and_cache_versions_bumped(self):
        from app import config
        self.assertEqual(config.WEB_BUILD, "mateo-v58")
        app = (ROOT / "web/app.js").read_text(encoding="utf-8")
        self.assertEqual(app, (ROOT / "web/static/app.js").read_text(encoding="utf-8"))
        self.assertIn("var CLIENT_BUILD = 'mateo-v58';", app)
        html = (ROOT / "web/index.html").read_text(encoding="utf-8")
        self.assertEqual(html, (ROOT / "web/static/index.html").read_text(encoding="utf-8"))
        self.assertIn('content="mateo-v58"', html)
        for tok in ("/static/avatar3d.js?v=27", "/static/avatar3d_companion.js?v=5", "/static/app.js?v=59"):
            self.assertIn(tok, html)
            self.assertIn(tok, (ROOT / "web/sw.js").read_text(encoding="utf-8"))
        self.assertIn("var VERSION = 'mateo-v58';", (ROOT / "web/sw.js").read_text(encoding="utf-8"))

    def test_pair_catalog_still_192_pairs_with_tuning(self):
        cat = json.loads((ROOT / "web/static/avatar3d/pair_animations.json").read_text(encoding="utf-8"))
        self.assertEqual(cat["count"], 192)
        self.assertTrue(all(isinstance(p.get("tuning"), dict) for p in cat["pairs"]))

    def test_furniture_penetration_node_unit(self):
        node = shutil.which("node")
        if not node:
            cand = Path.home() / ".lmstudio/.internal/utils/node"
            node = str(cand) if cand.exists() else None
        if not node:
            self.skipTest("node not available")
        res = subprocess.run([node, str(ROOT / "tests/test_furniture_penetration.js")],
                             cwd=str(ROOT), capture_output=True, text=True, timeout=30)
        self.assertEqual(res.returncode, 0, res.stderr or res.stdout)
        self.assertIn("Sofa/Bett-Penetrationsmetrik", res.stdout)


if __name__ == "__main__":
    unittest.main()

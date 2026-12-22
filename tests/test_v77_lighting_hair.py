"""v77: always-bright avatar lighting and clearly visible dorsal foot hair."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "Avatare/Skripte"))

from test_v65_basis_finish import ROIS, _hair_pixels  # noqa: E402
from test_v66_body_hair import AVATARS, _atlas  # noqa: E402


class V77LightingHairTests(unittest.TestCase):
    def test_all_day_phases_keep_bright_avatar_lighting(self):
        layout = json.loads((ROOT / "web/static/avatar3d/apartment.json").read_text(encoding="utf-8"))
        phases = layout["lighting"]["phases"]
        for phase in ("morning", "day", "evening", "night"):
            p = phases[phase]
            self.assertGreaterEqual(p["ambient"], 0.90, phase)
            self.assertGreaterEqual(p["key"], 1.18, phase)
            self.assertGreaterEqual(p["fill"], 0.62, phase)
            self.assertGreaterEqual(p["rim"], 0.48, phase)
            self.assertGreaterEqual(p["exposure"], 1.04, phase)
        js = (ROOT / "web/static/avatar3d.js").read_text(encoding="utf-8")
        apt = (ROOT / "web/static/avatar3d_apartment.js").read_text(encoding="utf-8")
        for token in ("HemisphereLight(0xfff7ef, 0x4a5260, 0.98)",
                      "DirectionalLight(0xfff3e4, 1.32)", "avatarFill",
                      "self.avatarFill.position.copy(self.camera.position)",
                      "toneMappingExposure = 1.10"):
            self.assertIn(token, js)
        for token in ("AVATAR_LIGHT_FLOOR", "Math.max(AVATAR_LIGHT_FLOOR.ambient",
                      "Math.max(AVATAR_LIGHT_FLOOR.key", "Math.max(AVATAR_LIGHT_FLOOR.fill",
                      "Math.max(AVATAR_LIGHT_FLOOR.rim", "Math.max(AVATAR_LIGHT_FLOOR.exposure"):
            self.assertIn(token, apt)

    def test_dorsal_foot_field_covers_forefoot_and_uses_visible_groom(self):
        import avatar_hair_v66 as hair
        # Forefoot/toe base (previously cut off at y=-0.155) is now covered.
        w_new, flow, _ls = hair._dorsal_foot_field(0.09, -0.166, 0.065, nz=0.9)
        self.assertGreater(w_new, 0.25)
        self.assertIsNotNone(flow)
        w_instep, _flow, _ls = hair._dorsal_foot_field(0.09, -0.05, 0.075, nz=0.9)
        self.assertGreater(w_instep, 0.65)
        src = (ROOT / "Avatare/Skripte/avatar_hair_v66.py").read_text(encoding="utf-8")
        for token in ("density *= 2.85", "if is_foot:", "length_m *= 1.85",
                      "rng.uniform(0.34, 0.64)", "w_base *= 1.65", "w_ss = max(2, w_ss)"):
            self.assertIn(token, src)

    def test_all_avatars_have_visible_dorsal_foot_hair_in_basis_and_nude(self):
        for av in AVATARS:
            for slot in ("basis", "nude"):
                count = _hair_pixels(_atlas(av, slot), ROIS["foot"])
                self.assertGreaterEqual(count, 30000, (av, slot, count))


if __name__ == "__main__":
    unittest.main()

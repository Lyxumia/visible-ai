#!/usr/bin/env python3
"""Build labelled contact sheets from the final evidence stills."""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
EV = ROOT / "evidence"


def sheet(items, out_path: Path, cell_w: int, cell_h: int, label_h: int = 30):
    n = len(items)
    sheet = Image.new("RGB", (n * cell_w, cell_h + label_h), (10, 10, 10))
    d = ImageDraw.Draw(sheet)
    for i, (img_path, label) in enumerate(items):
        im = Image.open(img_path).convert("RGB").resize((cell_w, cell_h), Image.LANCZOS)
        sheet.paste(im, (i * cell_w, 0))
        d.text((i * cell_w + 8, cell_h + 8), label, fill=(225, 225, 225))
    sheet.save(out_path, optimize=True)
    print("wrote", out_path.relative_to(ROOT), sheet.size)


def main():
    godot = [
        (EV / "godot" / "godot_idle_full.png", "Godot 4.7 - Idle (800x1280)"),
        (EV / "godot" / "godot_wave_a.png", "Wave - raise / sweep A"),
        (EV / "godot" / "godot_wave_peak.png", "Wave - peak B"),
        (EV / "godot" / "godot_wave_b.png", "Wave - return sweep C"),
        (EV / "godot" / "godot_bust_idle.png", "Godot bust view"),
    ]
    if all(p.exists() for p, _ in godot):
        sheet(godot, EV / "godot" / "contact_godot.png", 300, 480)

    blender = [
        (EV / "renders" / "blender_idle_front.png", "Blender Idle f0"),
        (EV / "renders" / "blender_wave_raise.png", "Wave raise f22"),
        (EV / "renders" / "blender_wave_a.png", "Wave f38"),
        (EV / "renders" / "blender_wave_b.png", "Wave f53"),
        (EV / "renders" / "blender_closeup.png", "Closeup"),
        (EV / "renders" / "blender_idle_back.png", "Back view"),
    ]
    if all(p.exists() for p, _ in blender):
        sheet(blender, EV / "renders" / "contact_blender.png", 240, 384)


if __name__ == "__main__":
    main()

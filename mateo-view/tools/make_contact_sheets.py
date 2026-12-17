#!/usr/bin/env python3
"""Build labelled contact sheets from the final evidence stills."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
EV = ROOT / "evidence"


def sheet(items, out_path: Path, cell_w: int, cell_h: int, label_h: int = 30):
    items = [(p, label) for p, label in items if p.is_file()]
    if not items:
        print("WARN: no images for", out_path.name)
        return
    n = len(items)
    out = Image.new("RGB", (n * cell_w, cell_h + label_h), (10, 10, 10))
    d = ImageDraw.Draw(out)
    for i, (img_path, label) in enumerate(items):
        im = Image.open(img_path).convert("RGB").resize((cell_w, cell_h), Image.LANCZOS)
        out.paste(im, (i * cell_w, 0))
        d.text((i * cell_w + 8, cell_h + 8), label, fill=(225, 225, 225))
    out.save(out_path, optimize=True)
    print("wrote", out_path.relative_to(ROOT), out.size)


def main():
    godot = [
        (EV / "godot" / "godot_idle_full.png", "Godot 4.7 - Idle (800x1280)"),
        (EV / "godot" / "godot_wave_a.png", "Wave - raise / sweep A"),
        (EV / "godot" / "godot_wave_peak.png", "Wave - peak B"),
        (EV / "godot" / "godot_wave_b.png", "Wave - return sweep C"),
        (EV / "godot" / "godot_bust_idle.png", "Godot bust view (smile + idle)"),
        (EV / "godot" / "godot_idle_after.png", "Idle after waves"),
    ]
    sheet(godot, EV / "godot" / "contact_godot.png", 260, 416)

    blender = [
        (EV / "renders" / "blender_idle_front.png", "EEVEE Idle f0"),
        (EV / "renders" / "blender_wave_raise.png", "Wave raise f22"),
        (EV / "renders" / "blender_wave_a.png", "Wave f38"),
        (EV / "renders" / "blender_wave_b.png", "Wave f53"),
        (EV / "renders" / "blender_closeup.png", "Closeup"),
        (EV / "renders" / "blender_idle_back.png", "Back view"),
    ]
    sheet(blender, EV / "renders" / "contact_blender.png", 240, 384)

    shirtless = [
        (EV / "godot" / "shirtless_idle_front.png", "Shirtless - Idle front"),
        (EV / "godot" / "shirtless_arms_behind_head_front.png", "Arms behind head - front"),
        (EV / "godot" / "shirtless_arms_behind_head_upper.png", "Arms behind head - upper"),
        (EV / "godot" / "shirtless_arms_behind_head_tq.png", "Arms behind head - 3/4"),
        (EV / "godot" / "shirtless_arms_behind_head_side.png", "Arms behind head - side"),
        (EV / "godot" / "shirtless_idle_back.png", "Shirtless - back"),
    ]
    sheet(shirtless, EV / "godot" / "contact_shirtless.png", 260, 416)

    # ensure the face comparison / expression evidence is current
    for script in ("make_face_compare.py", "make_fullbody_compare.py"):
        try:
            subprocess.run([sys.executable, str(ROOT / "tools" / script)], check=True)
        except Exception as exc:
            print(f"WARN: {script} failed:", exc)


if __name__ == "__main__":
    main()

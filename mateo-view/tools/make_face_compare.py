#!/usr/bin/env python3
"""Build equal-size master-vs-model face comparison and facial-expression sheets.

Uses the approved reference `assets/avatar/mateo_v2/face_master.png` read-only from the
parent repository and the real Godot face-QC captures in `evidence/godot/face_*.png`.
Outputs:
  evidence/reports/face_compare_master_vs_model.png
  evidence/godot/face_expression_sheet.png
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
EV = ROOT / "evidence"
GODOT = EV / "godot"
REPORTS = EV / "reports"
MASTER = ROOT.parent / "assets" / "avatar" / "mateo_v2" / "face_master.png"


def _tile(path: Path, size: int) -> Image.Image:
    im = Image.open(path).convert("RGB")
    # center-crop if aspect differs, then scale to the common tile size
    w, h = im.size
    side = min(w, h)
    im = im.crop(((w - side) // 2, (h - side) // 2, (w + side) // 2, (h + side) // 2))
    return im.resize((size, size), Image.LANCZOS)


def build_face_compare():
    if not MASTER.is_file():
        print("WARN: master reference not found, skipping face comparison sheet")
        return
    panels = [
        ("Master reference (approved)", _tile(MASTER, 620)),
        ("Model - smile (Godot QC studio)", _tile(GODOT / "face_front_smile.png", 620)),
        ("Model - neutral", _tile(GODOT / "face_front_neutral.png", 620)),
        ("Model - three-quarter", _tile(GODOT / "face_tq_smile.png", 620)),
    ]
    pad, label_h = 8, 30
    w = len(panels) * 620 + (len(panels) + 1) * pad
    sheet = Image.new("RGB", (w, 620 + label_h + 2 * pad), (18, 18, 18))
    d = ImageDraw.Draw(sheet)
    for i, (label, im) in enumerate(panels):
        x = pad + i * (620 + pad)
        sheet.paste(im, (x, pad))
        d.text((x + 4, pad + 620 + 7), label, fill=(232, 232, 232))
    REPORTS.mkdir(parents=True, exist_ok=True)
    out = REPORTS / "face_compare_master_vs_model.png"
    sheet.save(out, optimize=True)
    print("wrote", out.relative_to(ROOT), sheet.size)


def build_expression_sheet():
    shots = [
        ("front_neutral", "neutral"),
        ("front_smile", "smile 0.75"),
        ("front_smile_full", "smile 1.0"),
        ("front_blink", "smile + blink"),
        ("front_wink_L", "wink L"),
        ("front_brow_up", "brow up"),
        ("front_jaw_open", "jaw open"),
        ("front_jaw_open_smile", "jaw open + smile"),
        ("front_mouth_wide", "mouth wide"),
        ("front_mouth_round", "mouth round"),
        ("front_jaw_wide", "jaw wide"),
        ("front_smile_blink", "smile + half blink"),
    ]
    files = [(GODOT / f"face_{name}.png", label) for name, label in shots]
    files = [(p, label) for p, label in files if p.is_file()]
    if not files:
        print("WARN: no face QC captures found, skipping expression sheet")
        return
    cell, cols, label_h, pad = 340, 4, 24, 6
    rows = (len(files) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * cell, rows * (cell + label_h)), (18, 18, 18))
    d = ImageDraw.Draw(sheet)
    for i, (p, label) in enumerate(files):
        x = (i % cols) * cell
        y = (i // cols) * (cell + label_h)
        sheet.paste(Image.open(p).convert("RGB").resize((cell - pad, cell - pad), Image.LANCZOS), (x + 3, y + 3))
        d.text((x + 8, y + cell - 8), label, fill=(230, 230, 230))
    GODOT.mkdir(parents=True, exist_ok=True)
    out = GODOT / "face_expression_sheet.png"
    sheet.save(out, optimize=True)
    print("wrote", out.relative_to(ROOT), sheet.size)


if __name__ == "__main__":
    build_face_compare()
    build_expression_sheet()

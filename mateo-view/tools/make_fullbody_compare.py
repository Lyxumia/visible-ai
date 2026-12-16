#!/usr/bin/env python3
"""Build the direct full-body master-vs-model comparison sheet.

Master reference: assets/avatar/mateo_v2/base_standing.jpg (read-only, parent repo).
Model: real Godot runtime capture evidence/godot/godot_idle_full.png (800x1280, black bg).
Both figures are cropped to the same displayed body height and placed side by side.
Output: evidence/reports/character_compare_fullbody.png
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
EV = ROOT / "evidence"
MASTER = ROOT.parent / "assets" / "avatar" / "mateo_v2" / "base_standing.jpg"
MODEL = EV / "godot" / "godot_idle_full.png"
OUT = EV / "reports" / "character_compare_fullbody.png"

# crop boxes chosen around the standing figure (head top -> feet, plus small margin)
MASTER_CROP = (285, 145, 810, 1485)   # 525 x 1340
MODEL_CROP = (185, 80, 615, 1215)     # 430 x 1135


def fit_crop(im: Image.Image, crop: tuple[int, int, int, int], target_h: int) -> Image.Image:
    w, h = im.size
    box = (max(0, crop[0]), max(0, crop[1]), min(w, crop[2]), min(h, crop[3]))
    part = im.crop(box)
    nw = max(1, int(round(part.width * (target_h / part.height))))
    return part.resize((nw, target_h), Image.LANCZOS)


def main():
    if not MASTER.is_file():
        print("WARN: master reference not found; skipping full-body comparison")
        return
    if not MODEL.is_file():
        print("WARN: Godot idle capture missing; skipping full-body comparison")
        return
    H = 920
    master = fit_crop(Image.open(MASTER).convert("RGB"), MASTER_CROP, H)
    model = fit_crop(Image.open(MODEL).convert("RGB"), MODEL_CROP, H)
    pad, top, label_h = 18, 54, 34
    W = pad * 3 + master.width + model.width
    sheet = Image.new("RGB", (W, top + H + label_h + pad), (16, 16, 16))
    d = ImageDraw.Draw(sheet)
    d.text((pad, 16), "MATEO VIEW - full-body comparison (same displayed body height)", fill=(240, 240, 240))
    sheet.paste(master, (pad, top))
    sheet.paste(model, (pad * 2 + master.width, top))
    d.text((pad + 4, top + H + 9), "Master reference (approved): base_standing.jpg", fill=(225, 225, 225))
    d.text((pad * 2 + master.width + 4, top + H + 9), "Godot runtime: idle, 800x1280, black bg, smile 0.75", fill=(225, 225, 225))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(OUT, optimize=True)
    print("wrote", OUT.relative_to(ROOT), sheet.size)


if __name__ == "__main__":
    main()

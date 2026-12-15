#!/usr/bin/env python3
"""Generate app icons from the authoritative young Mateo face (replaces any old identity icons)."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter
ROOT = Path(__file__).resolve().parent.parent
src = Image.open(ROOT / 'assets/avatar/mateo_rig_base.jpg').convert('RGB')
W = src.size[0]
# face circle: center slightly above image center, covering hair + chin
cx, cy, r = int(W * 0.50), int(W * 0.365), int(W * 0.335)

def make(size, maskable=False):
    S = size * 4
    im = Image.new('RGBA', (S, S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    inset = int(S * (0.10 if maskable else 0.045))
    d.rounded_rectangle((inset, inset, S - inset, S - inset), radius=int(S * 0.235), fill=(22, 15, 12, 255))
    # copper ring
    ccx = ccy = S // 2; rr = int(S * (0.325 if maskable else 0.355))
    d.ellipse((ccx - rr, ccy - rr, ccx + rr, ccy + rr), fill=(232, 166, 108, 255))
    d.ellipse((ccx - rr + int(S * 0.016), ccy - rr + int(S * 0.016), ccx + rr - int(S * 0.016), ccy + rr - int(S * 0.016)), fill=(15, 11, 9, 255))
    inner = rr - int(S * 0.036)
    crop = src.crop((cx - r, cy - r, cx + r, cy + r)).resize((inner * 2, inner * 2), Image.LANCZOS).convert('RGBA')
    mask = Image.new('L', (inner * 2, inner * 2), 0); ImageDraw.Draw(mask).ellipse((0, 0, inner * 2 - 1, inner * 2 - 1), fill=255)
    im.paste(crop, (ccx - inner, ccy - inner), mask)
    return im.resize((size, size), Image.LANCZOS)

out = ROOT / 'web/icons'; out.mkdir(parents=True, exist_ok=True)
dst = ROOT / 'web/static/icons'; dst.mkdir(parents=True, exist_ok=True)
for size, name in [(180, 'apple-touch-icon-180.png'), (192, 'icon-192.png'), (512, 'icon-512.png')]:
    im = make(size); im.save(out / name); im.save(dst / name)
im = make(512, maskable=True); im.save(out / 'icon-maskable-512.png'); im.save(dst / 'icon-maskable-512.png')
print('icons regenerated from mateo_rig_base.jpg')

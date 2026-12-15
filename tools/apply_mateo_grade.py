#!/usr/bin/env python3
"""Apply the warm Mediterranean colour grade to the photoreal face rig (base + sprites) so all assets share one look."""
from pathlib import Path
from PIL import Image
import numpy as np

ROOT = Path(__file__).resolve().parent.parent


def grade_rgb(a: np.ndarray) -> np.ndarray:
    x = a.astype(np.float32) / 255.0
    out = x.copy()
    out[..., 0] = np.clip(out[..., 0] * 1.045 + 0.012, 0, 1)
    out[..., 1] = np.clip(out[..., 1] * 0.925 + 0.002, 0, 1)
    out[..., 2] = np.clip(out[..., 2] * 0.78, 0, 1)
    out = np.clip(out, 0, 1) ** 1.045
    mean = out.mean(axis=2, keepdims=True)
    out = np.clip(mean + (out - mean) * 1.06, 0, 1)
    return (out * 255.0 + 0.5).astype(np.uint8)


def main():
    src = ROOT / 'assets/avatar/_original_untoned_lukas.jpg'
    if not src.exists():
        src = ROOT / 'assets/avatar/lukas.jpg'
    im = Image.open(src).convert('RGB')
    arr = grade_rgb(np.asarray(im))
    graded = Image.fromarray(arr, 'RGB')
    for p in [ROOT / 'assets/avatar/lukas.jpg', ROOT / 'assets/avatar/mateo.jpg', ROOT / 'web/static/avatar/lukas.jpg', ROOT / 'web/static/avatar/mateo.jpg']:
        p.parent.mkdir(parents=True, exist_ok=True)
        graded.save(p, quality=95, subsampling=0)
    poster = graded.copy(); poster.thumbnail((900, 900)); poster.save(ROOT / 'web/static/avatar/lukas-poster.jpg', quality=88, optimize=True); poster.save(ROOT / 'web/static/avatar/mateo-poster.jpg', quality=88, optimize=True)
    n = 0
    for directory in [ROOT / 'assets/rig/atlas', ROOT / 'web/static/rig']:
        for p in sorted(directory.glob('*.webp')):
            sp = Image.open(p).convert('RGBA')
            a = np.asarray(sp).copy()
            a[..., :3] = grade_rgb(a[..., :3])
            Image.fromarray(a, 'RGBA').save(p, 'WEBP', quality=92, method=5, exact=True)
            n += 1
    print('graded; sprites:', n)

if __name__ == '__main__':
    main()

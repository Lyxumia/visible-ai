"""Remove painted hair on the penis and groin shadow artifacts from the Basis/Nude atlas.

The exported Basis GLB reuses each avatar's Nude diffuse atlas (see
``export_avatar3d_glb.py``).  This helper cleans that atlas in the canonical
Blender masters in a reproducible three-step workflow:

1. Blender (extract packed diffuse images from the masters)::

       /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup \
           --disable-autoexec --python-exit-code 1 \
           --python Avatare/Skripte/avatar_basis_penis_clean.py -- --extract /tmp/penis_clean

2. Texture cleaning (project venv, Pillow + OpenCV + NumPy)::

       .venv/bin/python Avatare/Skripte/avatar_basis_penis_clean.py --texture /tmp/penis_clean

3. Blender (replace packed atlas, save master, export Basis + Nude GLBs)::

       /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup \
           --disable-autoexec --python-exit-code 1 \
           --python Avatare/Skripte/avatar_basis_penis_clean.py -- --apply /tmp/penis_clean

Affected avatars: Mateo Busch, Matthias Schweighöfer, Johnny Schwarz, Ian Francis,
Jannik Schümann, Colten DeRozen.  Mateo and Colten additionally lose the dark
painted shadow left of the penis.  Penis hair tufts on the separate penile UV
island are removed for all avatars that use the shared nude atlas island; the
body hair ring around the penile root is replaced with clean skin of the same
atlas (smooth polynomial skin surface + donor skin grain).  Mark and Anton are
not part of this request and stay untouched.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))

AVATARS_CLEAN = ("mateo_busch", "matthias_schweighoefer", "johnny_schwarz",
                 "ian_francis", "jannik_schumann", "colten_derozen")

# Ellipse(s) around the penile root in the 2048x4096 nude atlas (x, y, rx, ry; top-left origin).
# Johnny's master uses two UV layouts for the groin area, so both regions are cleaned.
RING = {
    "mateo_busch": (290, 2960, 106, 106),
    "colten_derozen": (298, 2950, 100, 92),
    "jannik_schumann": (292, 2945, 100, 90),
    "ian_francis": (292, 2940, 102, 94),
    "johnny_schwarz": [(775, 2975, 128, 118), (292, 2958, 112, 110)],
    "matthias_schweighoefer": (292, 2945, 100, 94),
}
# Painted shadow to the left of the penis on the body atlas (x0, y0, x1, y1).
SHADOW = {"mateo_busch": (212, 3025, 290, 3245), "colten_derozen": (216, 3020, 292, 3240)}
ISLAND_ROI = (1015, 3195, 1530, 3720)
# Matthias uses a separate penile mesh/texture; its shared atlas has no penile island.
NO_ISLAND = {"matthias_schweighoefer"}


def _nude_image_name(avatar: str) -> str:
    from avatar_registry import AVATARS
    # Canonical names in the masters; resolved dynamically in Blender below.
    return {
        "mateo_busch": "MateoBusch_nude_diffuse.png",
        "matthias_schweighoefer": "MatthiasSchweighofer_nude_diffuse.png",
        "johnny_schwarz": "JohnnySchwarz_nude_diffuse.png",
        "ian_francis": "IanFrancis_nude_diffuse.png",
        "jannik_schumann": "JannikSchumann_nude_diffuse.png",
        "colten_derozen": "ColtenDeRozen_nude_diffuse.png",
    }[avatar]


def _master_path(avatar: str) -> Path:
    """Prefer the canonical build masters in Avatare/Master when present."""
    repo_master = ROOT / "Avatare" / "Master" / f"{avatar}.blend"
    if repo_master.is_file():
        return repo_master
    from avatar_registry import AVATARS
    return Path(AVATARS[avatar][1])


def _find_nude_image():
    import bpy
    for img in bpy.data.images:
        n = img.name.lower()
        if "nude" in n and "diffuse" in n and "normal" not in n and "specular" not in n:
            return img
    raise RuntimeError("Nude-Diffuse-Bild im Master nicht gefunden")


def extract(out_dir: Path):
    import bpy
    from avatar_registry import AVATARS
    out_dir.mkdir(parents=True, exist_ok=True)
    report = {}
    for av in AVATARS_CLEAN:
        master = _master_path(av)
        bpy.ops.wm.open_mainfile(filepath=str(master), load_ui=False, use_scripts=False)
        img = _find_nude_image()
        raw = img.packed_file.data if img.packed_file else b""
        out = out_dir / f"{av}_nude.png"
        if raw[:8] == b"\x89PNG\r\n\x1a\n":
            out.write_bytes(raw)
        else:
            # Fallback: render the image to PNG without modifying the master.
            img.filepath_raw = str(out)
            img.file_format = "PNG"
            img.save()
        report[av] = {"master": str(master), "image": img.name, "size": list(img.size), "path": str(out)}
        print("EXTRACTED", av, img.name, img.size, out.stat().st_size, flush=True)
    (out_dir / "extract.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")


# ---------------------------------------------------------------------------
# Texture cleaning (venv mode)
# ---------------------------------------------------------------------------
def _fit_surface(rgb, clean, degree=3):
    import numpy as np
    H, W = rgb.shape[:2]
    ys, xs = np.where(clean)
    if len(xs) > 90000:
        sel = np.random.RandomState(1).choice(len(xs), 90000, replace=False)
        xs, ys = xs[sel], ys[sel]

    def feats(xn, yn):
        arr = []
        for d in range(degree + 1):
            for i in range(d + 1):
                arr.append((xn ** (d - i)) * (yn ** i))
        return np.stack(arr, axis=-1)

    xn = (xs - W / 2) / (W / 2)
    yn = (ys - H / 2) / (H / 2)
    A = feats(xn, yn)
    vals = rgb[ys, xs].astype(np.float64)
    keep = np.ones(len(xs), bool)
    coef = None
    for _ in range(4):
        A2 = A[keep]
        v2 = vals[keep]
        coef = [np.linalg.lstsq(A2, v2[:, c], rcond=None)[0] for c in range(3)]
        pred = np.stack([A @ coef[c] for c in range(3)], axis=1)
        err = np.abs(pred - vals).max(axis=1)
        thr = max(6.0, np.percentile(err, 80) * 1.6)
        keep = err < thr
        if keep.sum() < max(1000, len(xs) * 0.3):
            break
    gy, gx = np.mgrid[0:H, 0:W].astype(np.float64)
    gxn = (gx - W / 2) / (W / 2)
    gyn = (gy - H / 2) / (H / 2)
    Aall = feats(gxn, gyn)
    out = np.stack([Aall @ coef[c] for c in range(3)], axis=-1).astype(np.float32)
    return np.clip(out, 0, 255)


def _clean_island(img):
    import cv2
    import numpy as np
    x0, y0, x1, y1 = ISLAND_ROI
    roi = img[y0:y1, x0:x1].copy()
    rgb = roi[..., :3]
    a = roi[..., 3]
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    skin = a > 10
    bg = cv2.morphologyEx(gray, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (35, 35)))
    bg = cv2.GaussianBlur(bg, (0, 0), 10)
    diff = bg.astype(np.float32) - gray.astype(np.float32)
    mask = (skin & ((diff > 24) | (gray < bg * 0.62))).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
    mask = cv2.dilate(mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
    mask = (mask > 0) & skin
    if mask.sum() > 0:
        bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
        inp = cv2.inpaint(bgr, mask.astype(np.uint8) * 255, 5, cv2.INPAINT_NS)
        rgb2 = cv2.cvtColor(inp, cv2.COLOR_BGR2RGB).astype(np.float32)
        rng = np.random.RandomState(7)
        noise = cv2.GaussianBlur(rng.normal(0, 2.2, (mask.shape[0], mask.shape[1])).astype(np.float32), (0, 0), 0.8)
        rgb2 = np.clip(rgb2 + noise[..., None] * mask[..., None], 0, 255).astype(np.uint8)
        roi2 = roi.copy()
        roi2[..., :3] = rgb2
        img[y0:y1, x0:x1] = roi2
    return img, int(mask.sum())


def _find_donor_residual(rgb, clean, target_rgb, size=160):
    import cv2
    import numpy as np
    H, W = rgb.shape[:2]
    integ = cv2.integral(clean.astype(np.uint8))
    best = None
    for y in range(0, H - size, 20):
        for x in range(0, W - size, 20):
            cnt = integ[y + size, x + size] - integ[y, x + size] - integ[y + size, x] + integ[y, x]
            frac = cnt / (size * size)
            if frac < 0.97:
                continue
            patch = rgb[y:y + size, x:x + size].astype(np.float32)
            low = cv2.GaussianBlur(patch, (0, 0), 8)
            diff = abs(float(low.mean()) - target_rgb.mean())
            score = frac * 100 - diff * 0.5 - float(low.std()) * 0.1
            if best is None or score > best[0]:
                best = (score, x, y)
    if best is None:
        return np.zeros((size, size, 3), np.float32)
    _, x, y = best
    patch = rgb[y:y + size, x:x + size].astype(np.float32)
    low = cv2.GaussianBlur(patch, (0, 0), 6)
    return np.clip(patch - low, -9, 9)


def _clean_region(img, avatar, cx, cy, rx, ry, shadow=None):
    import cv2
    import numpy as np
    H, W = img.shape[:2]
    x0, x1 = max(0, cx - 230), min(W, cx + 250)
    y0, y1 = 2700, 3340
    roi = img[y0:y1, x0:x1].copy()
    rgb = roi[..., :3]
    a = roi[..., 3]
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)
    bh = cv2.morphologyEx(gray.astype(np.uint8), cv2.MORPH_BLACKHAT,
                          cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (19, 19))).astype(np.float32)
    med = np.percentile(gray[a > 10], 65)
    clean = (a > 10) & (gray > med * 0.78) & (bh < 10)
    yy, xx = np.ogrid[:rgb.shape[0], :rgb.shape[1]]
    srcx, srcy = xx + x0, yy + y0
    clean &= ~((srcx > cx - 55) & (srcx < cx + 65) & (srcy > cy + 55))
    clean &= ~(srcy > 3110)
    clean &= ~((srcx > cx - 115) & (srcx < cx + 115) & (srcy > cy - 140) & (srcy < cy + 60))
    surf = _fit_surface(rgb, clean, degree=3)
    lx, ly = cx - x0, cy - y0
    mask = (((xx - lx) / rx) ** 2 + ((yy - ly) / ry) ** 2) <= 1.0
    if shadow:
        sx0, sy0, sx1, sy1 = shadow
        mask |= (srcx >= sx0) & (srcx <= sx1) & (srcy >= sy0) & (srcy <= sy1)
    m = cv2.GaussianBlur(mask.astype(np.float32), (0, 0), 5.0)
    m = np.clip(m * 1.1, 0, 1)
    m *= (a > 10).astype(np.float32)
    h, w = rgb.shape[:2]
    target = surf[m > 0.4].mean(axis=0) if (m > 0.4).any() else surf.mean(axis=(0, 1))
    res = _find_donor_residual(rgb, clean, target, size=160)
    tiled = np.zeros_like(rgb, dtype=np.float32)
    rng = np.random.RandomState(31 + len(avatar) + int(cx))
    ph, pw = res.shape[:2]
    for ty in range(0, h, ph):
        for tx in range(0, w, pw):
            tile = res.copy()
            if rng.rand() < 0.5:
                tile = tile[:, ::-1]
            if rng.rand() < 0.5:
                tile = tile[::-1, :]
            dy, dx = min(ph, h - ty), min(pw, w - tx)
            tiled[ty:ty + dy, tx:tx + dx] = tile[:dy, :dx]
    fill = np.clip(surf + tiled, 0, 255)
    out = rgb.astype(np.float32) * (1 - m[..., None]) + fill * m[..., None]
    roi2 = roi.copy()
    roi2[..., :3] = np.clip(out, 0, 255).astype(np.uint8)
    img[y0:y1, x0:x1] = roi2
    return img, int(mask.sum())


def clean_textures(work_dir: Path):
    import numpy as np
    from PIL import Image
    work_dir = Path(work_dir)
    report = {}
    for av in AVATARS_CLEAN:
        src = work_dir / f"{av}_nude.png"
        if not src.is_file():
            raise FileNotFoundError(src)
        im = np.asarray(Image.open(src).convert("RGBA")).copy()
        island_px = 0
        if av not in NO_ISLAND:
            im, island_px = _clean_island(im)
        rings = RING[av]
        rings = [rings] if isinstance(rings, tuple) else rings
        ring_px = 0
        for idx, (cx, cy, rx, ry) in enumerate(rings):
            im, n = _clean_region(im, av, cx, cy, rx, ry, SHADOW.get(av) if idx == 0 else None)
            ring_px += n
        out = work_dir / f"{av}_nude_clean.png"
        Image.fromarray(im, "RGBA").save(out)
        report[av] = {"island_px": island_px, "region_px": ring_px, "output": str(out)}
        print("CLEANED", av, "island_px", island_px, "region_px", ring_px, flush=True)
    (work_dir / "clean.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")


def apply_and_export(work_dir: Path, only: list[str] | None = None):
    import bpy
    from avatar_registry import AVATARS
    import export_avatar3d_glb as exporter
    work_dir = Path(work_dir)
    for av in (only or AVATARS_CLEAN):
        master = _master_path(av)
        clean_path = work_dir / f"{av}_nude_clean.png"
        if not clean_path.is_file():
            raise FileNotFoundError(clean_path)
        bpy.ops.wm.open_mainfile(filepath=str(master), load_ui=False, use_scripts=False)
        old = _find_nude_image()
        old_name = old.name
        new = bpy.data.images.load(str(clean_path))
        new.colorspace_settings.name = "sRGB"
        new.name = old_name + "_clean"
        users = 0
        for mat in bpy.data.materials:
            if not mat.use_nodes:
                continue
            for node in mat.node_tree.nodes:
                if node.type == "TEX_IMAGE" and node.image == old:
                    node.image = new
                    users += 1
        if not users:
            raise RuntimeError(f"Kein Materialknoten nutzt {old_name} ({av})")
        new.pack()
        bpy.data.images.remove(old)
        new.name = old_name
        bpy.ops.wm.save_mainfile()
        print("MASTER_SAVED", av, old_name, "nodes", users, flush=True)
        exporter.AVATARS[av] = (exporter.AVATARS[av][0], master)
        for slot in ("basis", "nude"):
            exporter.export_one(av, slot)
        print("EXPORTED_AVATAR", av, flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--extract", metavar="DIR")
    ap.add_argument("--texture", metavar="DIR")
    ap.add_argument("--apply", metavar="DIR")
    ap.add_argument("--only", nargs="*", default=None)
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    args = ap.parse_args(argv)
    if args.extract:
        extract(Path(args.extract))
    elif args.texture:
        clean_textures(Path(args.texture))
    elif args.apply:
        apply_and_export(Path(args.apply), args.only)
    else:
        ap.error("Bitte --extract, --texture oder --apply angeben")


if __name__ == "__main__":
    main()

"""v60: restore original pubic hair, remove penile hair cards/texture remnants and groin shadow.

This script supersedes the v58 ``avatar_basis_penis_clean.py`` workflow.  The v58
cleanup replaced a large circular area around the penile root with smooth skin,
which erased the painted pubic hair (and one buttock hair region on Johnny).  v60
starts again from the pre-v58 masters, restores the original body atlas, keeps
the already cleaned penile UV island from v58, removes the painted groin shadow
for Mateo/Colten via frequency-separated skin-tone correction, and deletes the
3D hair cards weighted to the penis/testicle bones for the requested avatars.

Workflow (headless Blender + project venv)::

    # 1. Extract original (pre-v58) and current diffuse atlases
    blender -b --factory-startup --disable-autoexec --python-exit-code 1 \
        --python Avatare/Skripte/avatar_basis_texture_v60.py -- \
        --extract "$WORK" --original-dir "$BACKUP_MASTERS"

    # 2. Build the v60 atlases (Pillow + OpenCV + NumPy)
    .venv/bin/python Avatare/Skripte/avatar_basis_texture_v60.py --texture "$WORK"

    # 3. Apply to the canonical masters, trim 3D hair cards, export GLBs
    blender -b --factory-startup --disable-autoexec --python-exit-code 1 \
        --python Avatare/Skripte/avatar_basis_texture_v60.py -- \
        --apply "$WORK" --original-dir "$BACKUP_MASTERS"
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))

AVATARS = (
    "mateo_busch",
    "matthias_schweighoefer",
    "johnny_schwarz",
    "ian_francis",
    "jannik_schumann",
    "colten_derozen",
    "mark_phillips",
    "anton_drieger",
)
RESTORE_AVATARS = (
    "mateo_busch",
    "matthias_schweighoefer",
    "johnny_schwarz",
    "ian_francis",
    "jannik_schumann",
    "colten_derozen",
)
ISLAND_CLEAN_AVATARS = (
    "mateo_busch",
    "johnny_schwarz",
    "ian_francis",
    "jannik_schumann",
    "colten_derozen",
)
# Avatars whose LegHair objects contain cards weighted to the penis/testicle
# bones that remain visible after the painted hair was removed.
HAIR_TRIM_AVATARS = (
    "jannik_schumann",
    "ian_francis",
    "matthias_schweighoefer",
    "colten_derozen",
    "johnny_schwarz",
    "mateo_busch",
)
# Penile UV island shared by the Sims-4 nude atlases (x0, y0, x1, y1).
ISLAND_ROI = (1015, 3195, 1530, 3720)
# Groin shadow bands painted into the diffuse atlas (x0, y0, x1, y1).
SHADOW_ROI = {
    "mateo_busch": (212, 3030, 314, 3345),
    "colten_derozen": (212, 3015, 314, 3345),
}
# Alltag/Sport atlases of the same two avatars also carry the painted crotch
# shadow below the clothing hem; start below the hem so clothes stay untouched.
SHADOW_EXTRA_ROI = {
    "mateo_busch": {"alltag": (212, 3065, 314, 3345), "sport": (212, 3015, 314, 3345)},
    "colten_derozen": {"alltag": (212, 3112, 314, 3345), "sport": (212, 3015, 314, 3345)},
}
# Matthias' separate penile/root material: the 156 root polygons use the left
# body-atlas area (x44..98, y86..170) of MatthiasSchweighofer_penis_diffuse.png.
MATTHIAS_PENIS_ROOT_ROI = (22, 68, 138, 192)
# Jannik: subtle natural hair on the backs of the hands and feet (dorsal UV islands).
JANNIK_HAND_HAIR_ROI = (1040, 2860, 2048, 3190)
JANNIK_FOOT_HAIR_ROI = (0, 3750, 1024, 4096)
JANNIK_HAND_WINDOW = (2945, 2965, 3020, 3062)
JANNIK_FOOT_WINDOW = (3820, 3840, 3985, 4035)
JANNIK_HAND_STROKES = 560
JANNIK_FOOT_STROKES = 700
JANNIK_HAIR_RGB = (58.0, 38.0, 26.0)
JANNIK_DORSAL_POLYS = "jannik_dorsal_polys.json"


def _master_path(avatar: str, original_dir: Path | None = None) -> Path:
    if original_dir is not None:
        candidate = Path(original_dir) / f"{avatar}.blend"
        if candidate.is_file():
            return candidate
    if avatar == "mark_phillips":
        return ROOT / "Avatare" / "Mark_Phillips" / "Modell" / "mark_phillips_basis.blend"
    return ROOT / "Avatare" / "Master" / f"{avatar}.blend"


def _canonical_master_path(avatar: str) -> Path:
    if avatar == "mark_phillips":
        return ROOT / "Avatare" / "Mark_Phillips" / "Modell" / "mark_phillips_basis.blend"
    return ROOT / "Avatare" / "Master" / f"{avatar}.blend"


def _safe_image_name(avatar: str) -> str:
    return {
        "mateo_busch": "MateoBusch",
        "matthias_schweighoefer": "MatthiasSchweighofer",
        "johnny_schwarz": "JohnnySchwarz",
        "ian_francis": "IanFrancis",
        "jannik_schumann": "JannikSchumann",
        "colten_derozen": "ColtenDeRozen",
        "mark_phillips": "MarkPhillips",
        "anton_drieger": "AntonDrieger",
    }[avatar]


# ---------------------------------------------------------------------------
# Blender extraction
# ---------------------------------------------------------------------------
def _extract_from_master(master: Path, out_dir: Path) -> dict:
    import bpy
    out_dir.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(master), load_ui=False, use_scripts=False)
    report = {}
    for img in bpy.data.images:
        n = img.name.lower()
        if "diffuse" not in n:
            continue
        if "normal" in n or "specular" in n:
            continue
        if not any(k in n for k in ("nude", "penis")):
            continue
        raw = img.packed_file.data if img.packed_file else b""
        safe = img.name.replace("/", "_").replace(" ", "_")
        out = out_dir / (safe if safe.lower().endswith(".png") else safe + ".png")
        if raw[:8] == b"\x89PNG\r\n\x1a\n":
            out.write_bytes(raw)
        else:
            img.filepath_raw = str(out)
            img.file_format = "PNG"
            img.save()
        report[img.name] = {"size": list(img.size), "path": str(out), "bytes": out.stat().st_size}
        print("EXTRACT", master.name, img.name, tuple(img.size), out.stat().st_size, flush=True)
    return report


def _extract_base_atlas(master: Path, out_path: Path):
    """Extract the original base-material diffuse atlas (first-version Basis look)."""
    import bpy
    bpy.ops.wm.open_mainfile(filepath=str(master), load_ui=False, use_scripts=False)
    for img in bpy.data.images:
        n = img.name.lower()
        if "diffuse" not in n or "normal" in n or "specular" in n:
            continue
        if any(k in n for k in ("nude", "penis", "alltag", "sport")):
            continue
        raw = img.packed_file.data if img.packed_file else b""
        out_path.parent.mkdir(parents=True, exist_ok=True)
        if raw[:8] == b"\x89PNG\r\n\x1a\n":
            out_path.write_bytes(raw)
        else:
            img.filepath_raw = str(out_path)
            img.file_format = "PNG"
            img.save()
        print("BASE_EXTRACT", master.name, img.name, out_path.stat().st_size, flush=True)
        return
    raise RuntimeError(f"Kein Basis-Diffusbild in {master}")


def _dump_jannik_dorsal_polys(work_dir: Path, original_dir: Path):
    """Dump UV polygons of Jannik's dorsal hand/foot surfaces for the hair overlay."""
    import bpy
    from avatar_rig import rest_pair
    from avatar_outfits import select_outfit

    master = _master_path("jannik_schumann", original_dir)
    bpy.ops.wm.open_mainfile(filepath=str(master), load_ui=False, use_scripts=False)
    body, arm = rest_pair(bpy.context.scene)
    select_outfit(arm, "nude")
    bpy.context.view_layer.update()
    vis = [o for o in bpy.context.scene.objects if o.type == "MESH" and any(m.type == "ARMATURE" for m in o.modifiers)
           and not o.get("avatar_hair_variant") and not o.get("avatar_leg_hair_variant")
           and not o.hide_render and not o.hide_viewport][0]
    me = vis.data
    uv = me.uv_layers[0].data
    mw = vis.matrix_world
    items = []
    for p in me.polygons:
        c = mw @ p.center
        n = (mw.to_3x3() @ p.normal).normalized()
        is_hand = 0.50 < abs(c.x) < 0.80 and 0.90 < c.z < 1.10
        is_foot = c.z < 0.13
        if not (is_hand or is_foot):
            continue
        pts = [(uv[li].uv[0], uv[li].uv[1]) for li in p.loop_indices]
        items.append({"kind": "hand" if is_hand else "foot", "c": [c.x, c.y, c.z],
                      "n": [n.x, n.y, n.z], "uv": pts, "area": p.area})
    out = Path(work_dir) / JANNIK_DORSAL_POLYS
    out.write_text(json.dumps(items), encoding="utf-8")
    print("DORSAL_POLYS", len(items), out, flush=True)


def extract(work_dir: Path, original_dir: Path):
    work_dir = Path(work_dir)
    orig_dir = work_dir / "orig"
    cur_dir = work_dir / "cur"
    manifest = {"orig": {}, "cur": {}}
    for av in AVATARS:
        orig_master = _master_path(av, original_dir)
        manifest["orig"][av] = _extract_from_master(orig_master, orig_dir)
        cur_master = _canonical_master_path(av)
        manifest["cur"][av] = _extract_from_master(cur_master, cur_dir)
        _extract_base_atlas(orig_master, work_dir / "base" / f"{av}_base.png")
    _dump_jannik_dorsal_polys(work_dir, original_dir)
    (work_dir / "extract_v60.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")


# ---------------------------------------------------------------------------
# Texture processing (venv)
# ---------------------------------------------------------------------------
def _remove_groin_shadow(rgb, box):
    """Remove the painted low-frequency groin shadow while keeping hair detail.

    The shadow is a smooth dark vertical band in the diffuse atlas.  We replace
    the low-frequency illumination inside a feathered rectangle with a smooth
    target interpolated from the unshadowed skin on both sides, and add back the
    high-frequency detail (hair strokes, pores) of the original.
    """
    import cv2
    import numpy as np

    x0, y0, x1, y1 = box
    rx0, ry0, rx1, ry1 = max(0, x0 - 160), max(0, y0 - 160), min(rgb.shape[1], x1 + 160), min(rgb.shape[0], y1 + 120)
    roi = rgb[ry0:ry1, rx0:rx1].astype(np.float32)
    h, w = roi.shape[:2]
    lx0, lx1, ly0, ly1 = x0 - rx0, x1 - rx0, y0 - ry0, y1 - ry0

    def side_tone(a, b):
        band = roi[:, max(0, a):min(w, b)]
        lum = band.mean(2)
        out = np.zeros((h, 3), np.float32)
        for yy in range(h):
            th = np.percentile(lum[yy], 60)
            sel = lum[yy] >= th
            out[yy] = band[yy][sel].mean(0)
        return out

    left = side_tone(lx0 - 75, lx0 - 8)
    right = side_tone(lx1 + 8, lx1 + 75)
    left = cv2.GaussianBlur(left.reshape(-1, 1, 3), (0, 0), 6).reshape(-1, 3)
    right = cv2.GaussianBlur(right.reshape(-1, 1, 3), (0, 0), 6).reshape(-1, 3)
    xs = np.arange(w)
    t = np.clip((xs - (lx0 - 30)) / ((lx1 + 30) - (lx0 - 30)), 0, 1)
    target = np.zeros_like(roi)
    for c in range(3):
        target[:, :, c] = left[:, c][:, None] * (1 - t[None, :]) + right[:, c][:, None] * t[None, :]
    low = cv2.GaussianBlur(roi, (0, 0), 2.2)
    detail = roi - low
    fill = np.clip(target + detail, 0, 255)
    mask = np.zeros((h, w), np.float32)
    mask[ly0:ly1, lx0:lx1] = 1.0
    mask = cv2.GaussianBlur(mask, (0, 0), 8)
    m = mask[..., None]
    out = rgb.copy()
    out[ry0:ry1, rx0:rx1] = np.clip(roi * (1 - m) + fill * m, 0, 255).astype(np.uint8)
    return out


def _clean_matthias_penis_texture(img):
    """Replace the hair-ring area used by the 156 penile root polygons with skin."""
    import cv2
    import numpy as np

    out = img.copy()
    cx, cy, rx, ry = 78, 128, 64, 62
    pad = 60
    x0, y0 = max(0, cx - rx - pad), max(0, cy - ry - pad)
    x1, y1 = min(out.shape[1], cx + rx + pad), min(out.shape[0], cy + ry + pad)
    crop = out[y0:y1, x0:x1].astype(np.float32)
    h, w = crop.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    ellipse = (((xx - (cx - x0)) / rx) ** 2 + ((yy - (cy - y0)) / ry) ** 2) <= 1.0
    gray = cv2.cvtColor(crop.astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32)
    clean = (~ellipse) & (gray > np.percentile(gray[~ellipse], 45))
    xn = (xx - w / 2) / (w / 2)
    yn = (yy - h / 2) / (h / 2)

    def feats(x, y):
        arr = []
        for d in range(4):
            for i in range(d + 1):
                arr.append((x ** (d - i)) * (y ** i))
        return np.stack(arr, axis=-1)

    A = feats(xn[clean], yn[clean])
    target = np.zeros_like(crop)
    for c in range(3):
        vals = crop[..., c][clean]
        keep = np.ones(len(vals), bool)
        for _ in range(4):
            coef = np.linalg.lstsq(A[keep], vals[keep], rcond=None)[0]
            pred = A @ coef
            err = np.abs(pred - vals)
            keep = err < max(3.0, np.percentile(err, 85) * 1.4)
            if keep.sum() < 300:
                break
        target[..., c] = np.tensordot(feats(xn, yn), coef, axes=([-1], [0]))
    target = np.clip(target, 0, 255)
    # Add donor skin grain residual (pores) from clean skin of the same atlas copy.
    donor = out[70:190, 155:275].astype(np.float32)
    donor_res = donor - cv2.GaussianBlur(donor, (0, 0), 6)
    grain = np.zeros_like(crop)
    dh, dw = donor_res.shape[:2]
    for ty in range(0, h, dh):
        for tx in range(0, w, dw):
            dy, dx = min(dh, h - ty), min(dw, w - tx)
            grain[ty:ty + dy, tx:tx + dx] = donor_res[:dy, :dx]
    fill = np.clip(target + grain * 0.7, 0, 255)
    mask = cv2.GaussianBlur(ellipse.astype(np.float32), (0, 0), 16.0)[..., None]
    out[y0:y1, x0:x1] = np.clip(crop * (1 - mask) + fill * mask, 0, 255).astype(np.uint8)
    return out


def _clean_mateo_glans(rgb):
    """Replace the residual painted hair smudges on Mateo's glans/shaft with smooth skin."""
    import cv2
    import numpy as np

    out = rgb.copy()
    cx, cy, rx, ry = 1390, 3460, 86, 76
    pad = 50
    x0, y0 = max(0, cx - rx - pad), max(0, cy - ry - pad)
    x1, y1 = min(out.shape[1], cx + rx + pad), min(out.shape[0], cy + ry + pad)
    crop = out[y0:y1, x0:x1].astype(np.float32)
    h, w = crop.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    ellipse = (((xx - (cx - x0)) / rx) ** 2 + ((yy - (cy - y0)) / ry) ** 2) <= 1.0
    gray = cv2.cvtColor(crop.astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32)
    clean = (~ellipse) & (gray > np.percentile(gray[~ellipse], 45))
    xn = (xx - w / 2) / (w / 2)
    yn = (yy - h / 2) / (h / 2)

    def feats(x, y):
        arr = []
        for d in range(4):
            for i in range(d + 1):
                arr.append((x ** (d - i)) * (y ** i))
        return np.stack(arr, axis=-1)

    A = feats(xn[clean], yn[clean])
    target = np.zeros_like(crop)
    for c in range(3):
        vals = crop[..., c][clean]
        keep = np.ones(len(vals), bool)
        for _ in range(4):
            coef = np.linalg.lstsq(A[keep], vals[keep], rcond=None)[0]
            pred = A @ coef
            err = np.abs(pred - vals)
            keep = err < max(3.0, np.percentile(err, 85) * 1.4)
            if keep.sum() < 300:
                break
        target[..., c] = np.tensordot(feats(xn, yn), coef, axes=([-1], [0]))
    target = np.clip(target, 0, 255)
    donor = out[3500:3580, 1220:1300].astype(np.float32)
    dres = donor - cv2.GaussianBlur(donor, (0, 0), 5)
    grain = np.zeros_like(crop)
    dh, dw = dres.shape[:2]
    for ty in range(0, h, dh):
        for tx in range(0, w, dw):
            dy, dx = min(dh, h - ty), min(dw, w - tx)
            grain[ty:ty + dy, tx:tx + dx] = dres[:dy, :dx]
    fill = np.clip(target + grain * 0.7, 0, 255)
    mask = cv2.GaussianBlur(ellipse.astype(np.float32), (0, 0), 14.0)[..., None]
    out[y0:y1, x0:x1] = np.clip(crop * (1 - mask) + fill * mask, 0, 255).astype(np.uint8)
    return out


def _smooth_window(y, a0, a1, b0, b1):
    if y <= a0 or y >= b1:
        return 0.0
    if y < a1:
        return (y - a0) / (a1 - a0)
    if y <= b0:
        return 1.0
    return max(0.0, (b1 - y) / (b1 - b0))


def _make_dorsal_hair_overlay(polys, kind, roi, window, n_strokes, seed):
    """Create an antialiased alpha mask of natural hair strokes on a dorsal UV island."""
    import cv2
    import numpy as np
    from PIL import Image, ImageDraw

    W, H = 2048, 4096
    x0, y0, x1, y1 = roi
    w, h = x1 - x0, y1 - y0
    mask_im = Image.new("L", (w, h), 0)
    draw = ImageDraw.Draw(mask_im)
    for p in polys:
        if p["kind"] != kind or p["n"][2] <= 0.3:
            continue
        pts = [(u * W - x0, (1.0 - v) * H - y0) for u, v in p["uv"]]
        draw.polygon(pts, fill=255)
    mask = cv2.erode(np.asarray(mask_im), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
    dens = np.zeros((h, w), np.float32)
    for yy in range(h):
        dens[yy, :] = _smooth_window(y0 + yy, *window)
    dens *= mask.astype(np.float32) / 255.0
    ys, xs = np.where(dens > 0.05)
    if len(xs) == 0:
        return np.zeros((h, w), np.float32)
    probs = dens[ys, xs]
    probs = probs / probs.sum()
    rng = np.random.RandomState(seed)
    sc = 3
    canvas = Image.new("L", (w * sc, h * sc), 0)
    d = ImageDraw.Draw(canvas)
    count = 0
    attempts = 0
    while count < n_strokes and attempts < n_strokes * 20:
        attempts += 1
        idx = rng.choice(len(xs), p=probs)
        sx, sy = xs[idx], ys[idx]
        side = -1 if sx < w / 2 else 1
        ang = np.pi / 2 + rng.normal(0, 0.32) + side * rng.normal(0, 0.14)
        length = rng.uniform(4.5, 10.5)
        px, py = float(sx), float(sy)
        pts = [(px, py)]
        for _ in range(3):
            ang += rng.normal(0, 0.24)
            px += np.cos(ang) * length / 3
            py += np.sin(ang) * length / 3
            pts.append((px, py))
        pts = [(px * sc, py * sc) for px, py in pts]
        width = rng.uniform(0.75, 1.35)
        alpha = int(rng.uniform(0.30, 0.64) * 255)
        d.line(pts, fill=alpha, width=max(1, int(round(width * sc))), joint="curve")
        count += 1
    alpha = np.asarray(canvas.resize((w, h), Image.LANCZOS)).astype(np.float32) / 255.0
    alpha *= np.clip(dens * 1.15, 0, 1)
    return alpha


def _apply_dorsal_hair(rgb, hand_alpha, foot_alpha, apply_hand=True, apply_foot=True):
    import numpy as np

    out = rgb.astype(np.float32).copy()
    hair = np.asarray(JANNIK_HAIR_RGB, np.float32)
    if apply_hand and hand_alpha is not None:
        x0, y0, x1, y1 = JANNIK_HAND_HAIR_ROI
        a = hand_alpha[..., None]
        out[y0:y1, x0:x1] = out[y0:y1, x0:x1] * (1 - a) + hair * a
    if apply_foot and foot_alpha is not None:
        x0, y0, x1, y1 = JANNIK_FOOT_HAIR_ROI
        a = foot_alpha[..., None]
        out[y0:y1, x0:x1] = out[y0:y1, x0:x1] * (1 - a) + hair * a
    return np.clip(out, 0, 255).astype(np.uint8)


def _clean_base_atlases(work_dir: Path):
    """Clean the penile hair on the two base atlases that carry it (Johnny, Mateo)."""
    import cv2
    import numpy as np
    from PIL import Image

    work_dir = Path(work_dir)
    base_dir = work_dir / "base"
    out_dir = work_dir / "out"
    out_dir.mkdir(parents=True, exist_ok=True)
    report = {}
    # Johnny: base atlas shares the Nude penile UV layout; use the cleaned Nude island.
    jb_path = base_dir / "johnny_schwarz_base.png"
    jn_path = out_dir / "johnny_schwarz_nude_v60.png"
    if jb_path.is_file() and jn_path.is_file():
        jb = np.asarray(Image.open(jb_path).convert("RGBA")).copy()
        jn = np.asarray(Image.open(jn_path).convert("RGBA"))
        x0, y0, x1, y1 = ISLAND_ROI
        jb[y0:y1, x0:x1] = jn[y0:y1, x0:x1]
        out = out_dir / "johnny_schwarz_base_v61.png"
        Image.fromarray(jb, "RGBA").save(out)
        report["johnny_schwarz"] = str(out)
    # Mateo: remove the small painted hair scribble on the old-layout base penile island
    # and the painted groin shadow (first-version base atlas, body region unchanged).
    mb_path = base_dir / "mateo_busch_base.png"
    if mb_path.is_file():
        mb = np.asarray(Image.open(mb_path).convert("RGBA")).copy()
        mb[..., :3] = _remove_groin_shadow(mb[..., :3], SHADOW_ROI["mateo_busch"])
        rgb = mb[..., :3].copy()
        x0, y0, x1, y1 = 1330, 3320, 1520, 3530
        roi = rgb[y0:y1, x0:x1].copy()
        skin = roi.max(2) > 20
        gray = cv2.cvtColor(roi, cv2.COLOR_RGB2GRAY).astype(np.float32)
        med = cv2.medianBlur(gray.astype(np.uint8), 15).astype(np.float32)
        mask = (skin & ((med - gray) > 5.0)).astype(np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)))
        mask = cv2.dilate(mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
        mask &= skin.astype(np.uint8)
        inp = cv2.inpaint(roi, mask * 255, 4, cv2.INPAINT_TELEA)
        rng = np.random.RandomState(9)
        grain = cv2.GaussianBlur(rng.normal(0, 1.8, roi.shape[:2]).astype(np.float32), (0, 0), 0.7)
        m = cv2.GaussianBlur(mask.astype(np.float32), (0, 0), 1.0)[..., None]
        res = np.clip(inp.astype(np.float32) + grain[..., None] * m, 0, 255)
        res = np.clip(roi.astype(np.float32) * (1 - m) + res * m, 0, 255).astype(np.uint8)
        res[~skin] = roi[~skin]
        rgb[y0:y1, x0:x1] = res
        mb[..., :3] = rgb
        out = out_dir / "mateo_busch_base_v61.png"
        Image.fromarray(mb, "RGBA").save(out)
        report["mateo_busch"] = str(out)
    # Colten: same painted groin shadow on the first-version base atlas.
    cb_path = base_dir / "colten_derozen_base.png"
    if cb_path.is_file():
        cb = np.asarray(Image.open(cb_path).convert("RGBA")).copy()
        cb[..., :3] = _remove_groin_shadow(cb[..., :3], SHADOW_ROI["colten_derozen"])
        out = out_dir / "colten_derozen_base_v61.png"
        Image.fromarray(cb, "RGBA").save(out)
        report["colten_derozen"] = str(out)
    return report


def texture(work_dir: Path):
    import numpy as np
    from PIL import Image

    work_dir = Path(work_dir)
    orig_dir = work_dir / "orig"
    cur_dir = work_dir / "cur"
    out_dir = work_dir / "out"
    out_dir.mkdir(parents=True, exist_ok=True)
    report = {}

    for av in AVATARS:
        pre = _safe_image_name(av)
        orig_path = orig_dir / f"{pre}_nude_diffuse.png"
        if not orig_path.is_file():
            raise FileNotFoundError(orig_path)
        orig = np.asarray(Image.open(orig_path).convert("RGBA")).copy()
        new = orig.copy()
        if av in RESTORE_AVATARS:
            # Keep the v58-cleaned penile island (no painted hair on the penis),
            # but restore all body/pubic/buttock hair from the pre-v58 atlas.
            if av in ISLAND_CLEAN_AVATARS:
                cur_path = cur_dir / f"{pre}_nude_diffuse.png"
                cur = np.asarray(Image.open(cur_path).convert("RGBA"))
                x0, y0, x1, y1 = ISLAND_ROI
                new[y0:y1, x0:x1] = cur[y0:y1, x0:x1]
            if av in SHADOW_ROI:
                new[..., :3] = _remove_groin_shadow(new[..., :3], SHADOW_ROI[av])
            if av == "mateo_busch":
                new[..., :3] = _clean_mateo_glans(new[..., :3])
            hand_alpha = foot_alpha = None
            if av == "jannik_schumann":
                polys_path = work_dir / JANNIK_DORSAL_POLYS
                if not polys_path.is_file():
                    raise FileNotFoundError(polys_path)
                polys = json.loads(polys_path.read_text(encoding="utf-8"))
                hand_alpha = _make_dorsal_hair_overlay(
                    polys, "hand", JANNIK_HAND_HAIR_ROI, JANNIK_HAND_WINDOW, JANNIK_HAND_STROKES, 601)
                foot_alpha = _make_dorsal_hair_overlay(
                    polys, "foot", JANNIK_FOOT_HAIR_ROI, JANNIK_FOOT_WINDOW, JANNIK_FOOT_STROKES, 602)
                new[..., :3] = _apply_dorsal_hair(new[..., :3], hand_alpha, foot_alpha, True, True)
            out = out_dir / f"{av}_nude_v60.png"
            Image.fromarray(new, "RGBA").save(out)
            report[av] = {"nude": str(out), "restored_pubic_hair": True, "shadow_removed": av in SHADOW_ROI,
                          "island_from_v58": av in ISLAND_CLEAN_AVATARS}
            for slot, box in SHADOW_EXTRA_ROI.get(av, {}).items():
                extra_path = orig_dir / f"{pre}_{slot}_diffuse.png"
                if not extra_path.is_file():
                    raise FileNotFoundError(extra_path)
                extra = np.asarray(Image.open(extra_path).convert("RGB")).copy()
                extra = _remove_groin_shadow(extra, box)
                extra_out = out_dir / f"{av}_{slot}_v60.png"
                Image.fromarray(extra, "RGB").save(extra_out)
                report[av][slot] = str(extra_out)
            if av == "jannik_schumann":
                # Alltag covers the feet with shoes (hands only); Sport shows bare feet.
                for slot, use_foot in (("alltag", False), ("sport", True)):
                    extra_path = orig_dir / f"{pre}_{slot}_diffuse.png"
                    if not extra_path.is_file():
                        raise FileNotFoundError(extra_path)
                    extra = np.asarray(Image.open(extra_path).convert("RGBA")).copy()
                    extra[..., :3] = _apply_dorsal_hair(extra[..., :3], hand_alpha, foot_alpha, True, use_foot)
                    extra_out = out_dir / f"{av}_{slot}_v60.png"
                    Image.fromarray(extra, "RGBA").save(extra_out)
                    report[av][slot] = str(extra_out)
                report[av]["hand_foot_hair"] = True
        else:
            out = out_dir / f"{av}_nude_v60.png"
            Image.fromarray(new, "RGBA").save(out)
            report[av] = {"nude": str(out), "restored_pubic_hair": False, "shadow_removed": False,
                          "island_from_v58": False, "unchanged_original": True}
        if av == "matthias_schweighoefer":
            p_orig = orig_dir / "MatthiasSchweighofer_penis_diffuse.png"
            if not p_orig.is_file():
                raise FileNotFoundError(p_orig)
            p_img = np.asarray(Image.open(p_orig).convert("RGB"))
            p_new = _clean_matthias_penis_texture(p_img)
            p_out = out_dir / "matthias_penis_v60.png"
            Image.fromarray(p_new, "RGB").save(p_out)
            report[av]["penis"] = str(p_out)
    base_report = _clean_base_atlases(work_dir)
    for av, path in base_report.items():
        report.setdefault(av, {})["base_cleaned"] = path
    (out_dir / "texture_v60.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print("TEXTURE_OK", len(report), "avatars ->", out_dir, flush=True)


# ---------------------------------------------------------------------------
# Blender apply + 3D hair card trimming + GLB export
# ---------------------------------------------------------------------------
def _find_image(prefix: str):
    import bpy
    for img in bpy.data.images:
        n = img.name.lower()
        if prefix == "nude":
            if "nude" in n and "diffuse" in n and "normal" not in n and "specular" not in n:
                return img
        elif prefix == "penis":
            if "penis" in n and "diffuse" in n and "normal" not in n and "specular" not in n:
                return img
    raise RuntimeError(f"Bild {prefix} im Master nicht gefunden")


def _find_outfit_image(slot: str):
    import bpy
    for img in bpy.data.images:
        n = img.name.lower()
        if slot in n and "diffuse" in n and "normal" not in n and "specular" not in n:
            return img
    raise RuntimeError(f"Outfit-Bild {slot} im Master nicht gefunden")


def _find_base_image():
    import bpy
    for img in bpy.data.images:
        n = img.name.lower()
        if "diffuse" in n and "normal" not in n and "specular" not in n and not any(
                k in n for k in ("nude", "penis", "alltag", "sport")):
            return img
    raise RuntimeError("Basis-Diffusbild im Master nicht gefunden")


def _replace_image(old, new_path: Path):
    import bpy
    old_name = old.name
    new = bpy.data.images.load(str(new_path))
    new.colorspace_settings.name = "sRGB"
    new.name = old_name + "_v60"
    users = 0
    for mat in bpy.data.materials:
        if not mat.use_nodes:
            continue
        for node in mat.node_tree.nodes:
            if node.type == "TEX_IMAGE" and node.image == old:
                node.image = new
                users += 1
    if not users:
        raise RuntimeError(f"Kein Materialknoten nutzt {old_name}")
    new.pack()
    bpy.data.images.remove(old)
    new.name = old_name
    return users


def _trim_hair_cards(avatar: str) -> int:
    """Delete LegHair components weighted to penis/testicle bones (and Ian's pubic cards)."""
    import bmesh
    import bpy
    from mathutils import Vector

    removed_total = 0
    for obj in list(bpy.context.scene.objects):
        if obj.type != "MESH" or not obj.get("avatar_leg_hair_variant"):
            continue
        me = obj.data
        mw = obj.matrix_world
        n = len(me.vertices)
        if n == 0:
            continue
        parent = list(range(n))

        def find(a):
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a

        def union(a, b):
            ra, rb = find(a), find(b)
            if ra != rb:
                parent[rb] = ra

        for e in me.edges:
            union(e.vertices[0], e.vertices[1])
        comps = {}
        for i in range(n):
            comps.setdefault(find(i), []).append(i)
        coords = [mw @ v.co for v in me.vertices]

        def dom_group(v):
            if not v.groups:
                return ""
            return obj.vertex_groups[max(v.groups, key=lambda g: g.weight).group].name

        kill = set()
        for vs in comps.values():
            groups = {dom_group(me.vertices[i]) for i in vs}
            pts = [coords[i] for i in vs]
            c = sum(pts, Vector()) / len(pts)
            penis_weighted = any(("Penis" in g or "Testicle" in g) for g in groups)
            pubic_region = abs(c.x) < 0.09 and c.y < -0.03 and c.z > 0.83
            if penis_weighted or (avatar == "ian_francis" and pubic_region):
                kill.update(vs)
        if not kill:
            continue
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.verts.ensure_lookup_table()
        geom = [bm.verts[i] for i in sorted(kill) if i < len(bm.verts)]
        bmesh.ops.delete(bm, geom=geom, context="VERTS")
        bm.to_mesh(me)
        bm.free()
        me.update()
        removed_total += len(kill)
        print("TRIM_HAIR", avatar, obj.name, "removed_verts", len(kill), flush=True)
    return removed_total


def apply(work_dir: Path, original_dir: Path, only: list[str] | None = None):
    import bpy
    from avatar_registry import AVATARS as REG_AVATARS
    import export_avatar3d_glb as exporter

    work_dir = Path(work_dir)
    out_dir = work_dir / "out"
    targets = [a for a in (only or AVATARS) if a in RESTORE_AVATARS]
    for av in targets:
        src_master = _master_path(av, original_dir)
        if not src_master.is_file():
            raise FileNotFoundError(src_master)
        canonical = _canonical_master_path(av)
        bpy.ops.wm.open_mainfile(filepath=str(src_master), load_ui=False, use_scripts=False)
        nude_png = out_dir / f"{av}_nude_v60.png"
        if not nude_png.is_file():
            raise FileNotFoundError(nude_png)
        old = _find_image("nude")
        users = _replace_image(old, nude_png)
        if av == "matthias_schweighoefer":
            p_png = out_dir / "matthias_penis_v60.png"
            if not p_png.is_file():
                raise FileNotFoundError(p_png)
            old_p = _find_image("penis")
            users += _replace_image(old_p, p_png)
        base_png = out_dir / f"{av}_base_v61.png"
        if base_png.is_file():
            users += _replace_image(_find_base_image(), base_png)
        extra_slots = list(SHADOW_EXTRA_ROI.get(av, {}).keys())
        if av == "jannik_schumann":
            extra_slots = ["alltag", "sport"]
        for slot in extra_slots:
            extra_png = out_dir / f"{av}_{slot}_v60.png"
            if not extra_png.is_file():
                raise FileNotFoundError(extra_png)
            users += _replace_image(_find_outfit_image(slot), extra_png)
        trimmed = 0
        if av in HAIR_TRIM_AVATARS:
            trimmed = _trim_hair_cards(av)
        canonical.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_mainfile(filepath=str(canonical))
        print("MASTER_SAVED", av, "image_nodes", users, "hair_verts_removed", trimmed, flush=True)
        REG_AVATARS[av] = (REG_AVATARS[av][0], canonical)
        exporter.AVATARS[av] = REG_AVATARS[av]
        slots = ["basis", "nude"] + extra_slots
        if av == "ian_francis":
            slots.append("alltag")
        for slot in slots:
            exporter.export_one(av, slot)
            print("EXPORTED", av, slot, flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--extract", metavar="WORK_DIR")
    ap.add_argument("--texture", metavar="WORK_DIR")
    ap.add_argument("--apply", metavar="WORK_DIR")
    ap.add_argument("--original-dir", metavar="DIR", help="Pre-v58 master backup directory")
    ap.add_argument("--only", nargs="*", default=None)
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    args = ap.parse_args(argv)
    original_dir = Path(args.original_dir) if args.original_dir else None
    if args.extract:
        if original_dir is None:
            ap.error("--extract benötigt --original-dir")
        extract(Path(args.extract), original_dir)
    elif args.texture:
        texture(Path(args.texture))
    elif args.apply:
        if original_dir is None:
            ap.error("--apply benötigt --original-dir")
        apply(Path(args.apply), original_dir, args.only)
    else:
        ap.error("Bitte --extract, --texture oder --apply angeben")


if __name__ == "__main__":
    main()

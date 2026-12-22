"""Finish Matthias Schweighöfer's skin/chest hair and densify leg hair for
Matthias Schweighöfer and Jannik Schümann.

Run with the project Python after ``avatar_body_hair.py --original-sources``
has written the arm-hair atlases into ``--textures-dir`` and before
``avatar_axilla_hair3d.py --textures-dir`` embeds them into the master:

    .venv/bin/python Avatare/Skripte/avatar_matthias_skin.py \
        --textures-dir /tmp/hair_textures

* **Matthias:** the clipped, overexposed skin is tone-mapped on skin texels only
  (garment pixels stay untouched), fine chest hair is projected through the mesh
  UV/tangent frames, and thigh/knee/shin/calf hair is densified uniformly over
  the exposed leg skin. The first pre-tone atlas is kept next to the output as
  ``*.pretone.png`` so repeated runs stay deterministic.
* **Jannik:** the existing source leg hair is densified with his own hair colour
  across thighs, knees, shins and calves in every outfit atlas. His skin tone is
  left untouched.

All strokes follow the 3D surface tangent frame (mostly downward along the
limb), vary in length/curvature and use only subtle per-strand shade variation
around the avatar's own hair colour. Skin-only sampling rejects cloth texels so
shorts/trousers stay clean and transitions stay natural. No extra model or
master is created.
"""

from __future__ import annotations

import argparse
import math
import random
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import avatar_body_hair as bh  # noqa: E402

OUTFITS = ("alltag", "sport", "nude")
# All eight avatars receive dense, individually varied leg hair and a warm,
# sun-tanned skin grade; clothing, hair and existing chest/arm/axilla layers stay intact.
AVATAR_CONFIG = {
    "mark_phillips": {"tone": False, "warm": 0.72, "chest": 0.0, "legs": 82000.0},
    "colten_derozen": {"tone": False, "warm": 1.00, "chest": 0.0, "legs": 86000.0},
    "anton_drieger": {"tone": False, "warm": 0.82, "chest": 0.0, "legs": 84000.0},
    "jannik_schumann": {"tone": False, "warm": 0.95, "chest": 0.0, "legs": 88000.0},
    "ian_francis": {"tone": False, "warm": 1.00, "chest": 0.0, "legs": 46000.0,
                    "leg_lift": 1.24, "leg_rgb": (88, 64, 46), "leg_alpha": 0.55},
    "johnny_schwarz": {"tone": False, "warm": 0.58, "chest": 0.0, "legs": 80000.0},
    "mateo_busch": {"tone": False, "warm": 0.68, "chest": 0.0, "legs": 80000.0},
    "matthias_schweighoefer": {"tone": True, "warm": 0.66, "chest": 14500.0, "legs": 90000.0},
}


def smooth(lo, hi, x):
    t = np.clip((x - lo) / (hi - lo), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def tone_skin(img):
    a = np.array(img).astype(np.float32)
    rgb = a[..., :3]
    alpha = a[..., 3]
    m = (alpha > 0) & bh.skin_mask(rgb.astype(np.uint8))
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    # Reconstruct clipped highlight red from green/blue detail, then lower
    # overexposed exposure with a gentle shoulder on skin texels only.
    r_est = 1.12 * g + 0.42 * b - 8.0
    clipped = smooth(238, 254, r)
    r2 = r * (1 - clipped) + np.clip(r_est, 0, 255) * clipped
    out = np.stack([r2, g, b], axis=-1) / 255.0
    out = 255.0 * 0.87 * np.power(np.clip(out, 0, 1), 1.22)
    rgb2 = rgb.copy()
    rgb2[m] = out[m]
    a[..., :3] = np.clip(rgb2, 0, 255)
    return Image.fromarray(a.astype(np.uint8), "RGBA")


def warm_skin(img, strength=0.8, relaxed_highlights=False, relaxed_ref_rgb=None):
    """Warm sun-tanned skin grade on skin-masked texels only (zero cloth spill).

    ``relaxed_highlights`` includes bright, less saturated skin highlights
    (washes on the glutes/feet) that fail the strict cloth-rejection ratio but
    are still warm skin. If ``relaxed_ref_rgb`` is supplied, relaxed pixels
    must also match the raw nude skin reference within 30 levels, so coloured
    or beige garment texels in outfit atlases stay untouched.
    """
    if strength <= 0:
        return img
    a = np.array(img).astype(np.float32)
    rgb = a[..., :3]
    skin8 = rgb.astype(np.uint8)
    m = (a[..., 3] > 0) & strict_skin_mask(skin8)
    if relaxed_highlights:
        r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
        relax = ((a[..., 3] > 0) & bh.skin_mask(skin8)
                 & (r >= g * 1.14) & (g >= b * 1.05) & ((r - b) >= 22)
                 & (r > 140) & (r < 248))
        if relaxed_ref_rgb is not None and relaxed_ref_rgb.shape[:2] == rgb.shape[:2]:
            ref = relaxed_ref_rgb[..., :3] if relaxed_ref_rgb.ndim == 3 else relaxed_ref_rgb
            relax &= np.abs(rgb - ref).max(axis=2) <= 30
        m |= relax
    x = np.clip(rgb / 255.0, 0.0, 1.0)
    # gentle warm bronze: deepen slightly, lift red, keep green natural, soften blue
    x = np.power(x, 1.035 + 0.025 * strength)
    x[..., 0] = np.clip(x[..., 0] * (1.035 + 0.055 * strength), 0, 1)
    x[..., 1] = np.clip(x[..., 1] * (1.0 + 0.018 * strength), 0, 1)
    x[..., 2] = np.clip(x[..., 2] * (1.0 - 0.075 * strength), 0, 1)
    rgb2 = rgb.copy()
    rgb2[m] = x[m] * 255.0
    a[..., :3] = np.clip(rgb2, 0, 255)
    return Image.fromarray(a.astype(np.uint8), "RGBA")


def strict_skin_mask(rgb):
    """Stricter skin test for body-hair projection (rejects beige/khaki cloth).

    Global arm-hair skin_mask stays intentionally permissive for all eight
    avatars; for leg/chest strokes a warm skin ratio is required in addition so
    skin-coloured shorts cannot receive painted hair.
    """
    a = rgb.astype(np.float32)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    return bh.skin_mask(rgb) & (r >= g * 1.22) & (g >= b * 1.07) & ((r - b) >= 22)


def region_weight(p, kind):
    x, y, z = p
    ax = abs(x)
    # Never project body hair onto the genitals (penis shaft/glans in rest pose).
    if kind in ("legs", "chest") and ax < 0.050 and y < -0.025 and z > 0.780:
        return 0.0, None
    if kind == "chest":
        if y > -0.012 or ax > 0.205 or z < 1.00 or z > 1.50:
            return 0.0, None
        w = smooth(1.00, 1.17, z) * (1.0 - smooth(1.44, 1.50, z))
        w *= 1.0 - smooth(0.13, 0.205, ax)
        pec = math.exp(-((z - 1.32) / 0.12) ** 2) * math.exp(-((ax - 0.075) / 0.075) ** 2)
        w *= 0.42 + 0.58 * max(0.0, min(1.0, pec * 1.3))
        flow = (0.22 * (1 if x >= 0 else -1), 0.0, -1.0)
        ln = math.sqrt(sum(v * v for v in flow))
        return w, tuple(v / ln for v in flow)
    if kind == "legs":
        # Thigh, knee, shin and calf share one even weight; only the ankle and
        # the top of the thigh fade softly.  There is intentionally no knee or
        # mid-leg band that could produce a blotchy transition.
        if ax > 0.245 or z < 0.050 or z > 0.895:
            return 0.0, None
        w = smooth(0.055, 0.120, z) * (1.0 - smooth(0.760, 0.895, z))
        # Natural leg hair grows downward along the limb with a small outward
        # and anterior bias; the tangent projection turns this into UV space.
        flow = (0.10 * (1 if x >= 0 else -1), 0.02, -1.0)
        ln = math.sqrt(sum(v * v for v in flow))
        return w, tuple(v / ln for v in flow)
    return 0.0, None


def leg_region_mask(glb_path: Path, width: int, height: int) -> np.ndarray:
    """Rasterise the exposed leg-skin UV triangles of a body GLB into a texel mask."""
    doc, binary = bh.load_glb(glb_path)
    prim = None
    for mesh in doc.get("meshes", []):
        if "AxillaHair" in mesh.get("name", "") or "LegHair" in mesh.get("name", ""):
            continue
        for cand in mesh.get("primitives", []):
            mat = doc["materials"][cand["material"]]
            if ("baseColorTexture" in mat.get("pbrMetallicRoughness", {})
                    and "penis" not in mat.get("name", "").lower()):
                prim = cand
                break
        if prim is not None:
            break
    if prim is None:
        raise ValueError("no body primitive")
    attrs = prim["attributes"]
    pos_gltf = bh.read_float_accessor(doc, binary, attrs["POSITION"], 3)
    pos = [(p[0], -p[2], p[1]) for p in pos_gltf]
    uv = bh.read_float_accessor(doc, binary, attrs["TEXCOORD_0"], 2)
    idx = bh.read_indices(doc, binary, prim["indices"])
    mask_img = Image.new("L", (width, height), 0)
    draw = ImageDraw.Draw(mask_img)
    for i in range(0, len(idx) - 2, 3):
        i0, i1, i2 = idx[i], idx[i + 1], idx[i + 2]
        cen = tuple((pos[i0][k] + pos[i1][k] + pos[i2][k]) / 3.0 for k in range(3))
        if region_weight(cen, "legs")[0] <= 0 or cen[2] < 0.125:
            continue
        poly = [(uv[j][0] * width, uv[j][1] * height) for j in (i0, i1, i2)]
        draw.polygon(poly, fill=255)
    return np.array(mask_img) > 0


def lift_leg_skin(img, mask, gain):
    """Lighten only leg skin texels toward the torso tone (cloth untouched)."""
    if gain <= 1.0:
        return img
    a = np.array(img).astype(np.float32)
    rgb = a[..., :3]
    # Soften the rasterised mask boundary (ankle) so there is no polygonal
    # bright patch on the foot/ankle; feet themselves stay outside the mask.
    soft = np.asarray(Image.fromarray((np.asarray(mask).astype(np.uint8) * 255))
                      .filter(ImageFilter.GaussianBlur(7)), dtype=np.float32) / 255.0
    sel = (a[..., 3] > 0) & strict_skin_mask(rgb.astype(np.uint8))
    blend = np.clip(soft * sel.astype(np.float32), 0.0, 1.0)
    lifted = rgb * float(gain)
    lifted = np.where(lifted > 235.0, 235.0 + (lifted - 235.0) * 0.35, lifted)
    rgb2 = rgb * (1.0 - blend[..., None]) + lifted * blend[..., None]
    a[..., :3] = np.clip(rgb2, 0, 255)
    return Image.fromarray(a.astype(np.uint8), "RGBA")


def paint_regions(glb_path: Path, png_path: Path, seed: int, hair_rgb, regions,
                  skin_ref_path: Path | None = None, leg_rgb=None, leg_alpha=1.0):
    base = Image.open(png_path).convert("RGBA")
    a = np.array(base)
    rgb = a[..., :3]
    skin = strict_skin_mask(rgb)
    if skin_ref_path is not None and skin_ref_path.is_file():
        ref = np.array(Image.open(skin_ref_path).convert("RGB"))
        if ref.shape[:2] == skin.shape:
            # Exposed skin in an outfit atlas keeps the Nude atlas values; cloth
            # overlays (even skin-coloured khaki/pattern) differ.  Restrict leg
            # strokes to texels matching the exposed Nude skin reference.
            diff = np.abs(rgb.astype(np.int16) - ref.astype(np.int16)).max(axis=2)
            skin &= diff <= 24
    h, w = skin.shape
    doc, binary = bh.load_glb(glb_path)
    prim = None
    for mesh in doc.get("meshes", []):
        if "AxillaHair" in mesh.get("name", ""):
            continue
        for cand in mesh.get("primitives", []):
            mat = doc["materials"][cand["material"]]
            if ("baseColorTexture" in mat.get("pbrMetallicRoughness", {})
                    and "penis" not in mat.get("name", "").lower()):
                prim = cand
                break
        if prim is not None:
            break
    if prim is None:
        raise ValueError("no body primitive")
    attrs = prim["attributes"]
    pos_gltf = bh.read_float_accessor(doc, binary, attrs["POSITION"], 3)
    pos = [(p[0], -p[2], p[1]) for p in pos_gltf]
    uv = bh.read_float_accessor(doc, binary, attrs["TEXCOORD_0"], 2)
    idx = bh.read_indices(doc, binary, prim["indices"])
    tris = [(idx[i], idx[i + 1], idx[i + 2]) for i in range(0, len(idx) - 2, 3)]
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    rng = random.Random(seed)
    counts = {name: 0 for name, _ in regions}
    rejected = 0
    for i0, i1, i2 in tris:
        p0, p1, p2 = pos[i0], pos[i1], pos[i2]
        cen = tuple((p0[k] + p1[k] + p2[k]) / 3.0 for k in range(3))
        if not any(region_weight(cen, name)[0] > 0 for name, _ in regions):
            continue
        ax = (p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2])
        bx = (p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2])
        cx = (ax[1] * bx[2] - ax[2] * bx[1],
              ax[2] * bx[0] - ax[0] * bx[2],
              ax[0] * bx[1] - ax[1] * bx[0])
        area = 0.5 * math.sqrt(sum(v * v for v in cx))
        if area < 1e-10:
            continue
        u0, v0 = uv[i0]
        u1, v1 = uv[i1]
        u2, v2 = uv[i2]
        du1, dv1, du2, dv2 = u1 - u0, v1 - v0, u2 - u0, v2 - v0
        det = du1 * dv2 - du2 * dv1
        if abs(det) < 1e-12:
            continue
        dpdu = tuple((ax[k] * dv2 - bx[k] * dv1) / det for k in range(3))
        dpdv = tuple((-ax[k] * du2 + bx[k] * du1) / det for k in range(3))
        m00 = sum(v * v for v in dpdu)
        m01 = sum(dpdu[k] * dpdv[k] for k in range(3))
        m11 = sum(v * v for v in dpdv)
        mdet = m00 * m11 - m01 * m01
        if mdet <= 1e-12:
            continue
        im00, im01, im11 = m11 / mdet, -m01 / mdet, m00 / mdet
        texels_per_m = math.sqrt(max(1e-12, abs(det) * w * h / (2.0 * area)))
        for kind, density in regions:
            w0, flow = region_weight(cen, kind)
            if w0 <= 0:
                continue
            wm0 = region_weight(((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2, (p0[2] + p1[2]) / 2), kind)[0]
            wm1 = region_weight(((p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2, (p1[2] + p2[2]) / 2), kind)[0]
            w0 = max(w0, (wm0 + wm1) / 2)
            flow = flow or (0, 0, -1)
            n_exp = area * density * w0
            n = int(n_exp) + (1 if rng.random() < n_exp % 1 else 0)
            if n <= 0:
                continue
            drawn = 0
            attempts = 0
            while drawn < n and attempts < n * 8 + 6:
                attempts += 1
                r1, r2 = rng.random(), rng.random()
                if r1 + r2 > 1:
                    r1, r2 = 1 - r1, 1 - r2
                p = tuple(p0[k] + (p1[k] - p0[k]) * r1 + (p2[k] - p0[k]) * r2 for k in range(3))
                wp, _ = region_weight(p, kind)
                if wp <= 0 or rng.random() > wp:
                    continue
                u = u0 + (u1 - u0) * r1 + (u2 - u0) * r2
                v = v0 + (v1 - v0) * r1 + (v2 - v0) * r2
                px = int(u * w) % w
                py = int(v * h) % h
                if not skin[py, px]:
                    rejected += 1
                    continue
                if kind == "legs":
                    fx = flow[0] + rng.gauss(0, 0.20)
                    fy = flow[1] + rng.gauss(0, 0.14)
                    fz = flow[2] + rng.gauss(0, 0.16)
                    length_m = rng.triangular(0.0052, 0.019, 0.0115)
                    bend = rng.uniform(-0.24, 0.24)
                    shade = rng.uniform(0.76, 1.18)
                    alpha = int(rng.uniform(100, 196) * (0.65 + 0.35 * wp) * 0.96 * leg_alpha)
                    width = 1 if rng.random() < 0.80 else 2
                else:
                    fx = flow[0] + rng.gauss(0, 0.30)
                    fy = flow[1] + rng.gauss(0, 0.18)
                    fz = flow[2] + rng.gauss(0, 0.24)
                    length_m = rng.triangular(0.004, 0.014, 0.008)
                    bend = rng.uniform(-0.28, 0.28)
                    shade = rng.uniform(0.70, 1.25)
                    alpha = int(rng.uniform(64, 165) * (0.62 + 0.38 * wp))
                    width = 1 if rng.random() < 0.86 else 2
                gx = dpdu[0] * fx + dpdu[1] * fy + dpdu[2] * fz
                gy = dpdv[0] * fx + dpdv[1] * fy + dpdv[2] * fz
                du = (im00 * gx + im01 * gy) * w
                dv = (im01 * gx + im11 * gy) * h
                ln = math.hypot(du, dv)
                if ln < 1e-6:
                    continue
                du /= ln
                dv /= ln
                lpix = max(2.0, min(10.5, length_m * texels_per_m))
                x0, y0 = px, py
                x1, y1 = x0 + du * lpix, y0 + dv * lpix
                xm = x0 + du * lpix * 0.5 - dv * lpix * bend
                ym = y0 + dv * lpix * 0.5 + du * lpix * bend
                src_rgb = (leg_rgb or hair_rgb) if kind == "legs" else hair_rgb
                hr = min(140, int(src_rgb[0] * shade))
                hg = min(96, int(src_rgb[1] * shade))
                hb = min(72, int(src_rgb[2] * shade))
                draw.line([(x0, y0), (xm, ym), (x1, y1)], fill=(hr, hg, hb, alpha), width=width)
                counts[kind] += 1
                drawn += 1
    Image.alpha_composite(base, overlay).save(png_path)
    print("SKIN_HAIR", glb_path.name, counts, "rejected", rejected, flush=True)
    return counts


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--textures-dir", type=Path, required=True)
    ap.add_argument("--asset-dir", type=Path, default=ROOT / "assets" / "avatar3d")
    ap.add_argument("--masks-out", type=Path, default=None,
                    help="optional directory for leg-skin eligibility masks (3D leg hair)")
    ap.add_argument("--avatars", nargs="*", default=list(AVATAR_CONFIG))
    args = ap.parse_args()
    for avatar in args.avatars:
        if avatar not in AVATAR_CONFIG:
            raise SystemExit(f"Unbekannter Avatar: {avatar}")
        cfg = AVATAR_CONFIG[avatar]
        found = sorted({p.stem[len(avatar) + 1:] for p in args.asset_dir.glob(f"{avatar}_*.glb")})
        outfits = [slot for slot in found if slot and slot != "basis"]
        if not outfits:
            outfits = list(OUTFITS)
        for slot in outfits:
            png = args.textures_dir / f"{avatar}_{slot}.png"
            if not png.is_file():
                raise SystemExit(f"Textur fehlt: {png}")
            sidecar = png.with_suffix(".pretone.png")
            if not sidecar.exists():
                Image.open(png).convert("RGBA").save(sidecar)
            staged = Image.open(sidecar).convert("RGBA")
            if cfg["tone"]:
                staged = tone_skin(staged)
            if cfg.get("warm", 0) > 0:
                staged = warm_skin(staged, cfg["warm"])
            if cfg.get("leg_lift", 1.0) > 1.0:
                glb = args.asset_dir / f"{avatar}_{slot}.glb"
                if glb.is_file():
                    staged = lift_leg_skin(staged, leg_region_mask(glb, *staged.size), cfg["leg_lift"])
            staged.save(png)
            # Phase-1 reference before any projected chest/leg strokes.
            Image.open(png).convert("RGBA").save(png.with_suffix(".preleg.png"))
        ref_path = args.textures_dir / f"{avatar}_nude.preleg.png"
        if args.masks_out is not None:
            args.masks_out.mkdir(parents=True, exist_ok=True)
            ref_rgb = np.array(Image.open(ref_path).convert("RGB"))
            for slot in outfits:
                pre = np.array(Image.open(args.textures_dir / f"{avatar}_{slot}.preleg.png").convert("RGB"))
                diff = np.abs(pre.astype(np.int16) - ref_rgb.astype(np.int16)).max(axis=2)
                mask = strict_skin_mask(pre) & (diff <= 24)
                np.save(args.masks_out / f"{avatar}_{slot}.npy", mask.astype(np.uint8))
        hair_rgb = bh.HAIR_RGB[avatar]
        for slot in outfits:
            png = args.textures_dir / f"{avatar}_{slot}.png"
            glb = args.asset_dir / f"{avatar}_{slot}.glb"
            if not glb.is_file():
                raise SystemExit(f"GLB fehlt: {glb}")
            base_img = Image.open(png.with_suffix(".preleg.png")).convert("RGBA")
            base_img.save(png)
            regions = [(k, cfg[k]) for k in ("chest", "legs") if cfg[k] > 0]
            paint_regions(glb, png, bh.seed_for(avatar, slot), hair_rgb, regions,
                          skin_ref_path=ref_path if cfg["legs"] > 0 else None,
                          leg_rgb=cfg.get("leg_rgb"), leg_alpha=cfg.get("leg_alpha", 1.0))
            print("SKIN_DONE", avatar, slot, flush=True)


if __name__ == "__main__":
    main()

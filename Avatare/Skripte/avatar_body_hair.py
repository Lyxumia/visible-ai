"""Paint natural arm hair into the diffuse atlases and export skin lookup masks.

Run with the project Python (Pillow + NumPy required), reading the exported GLB
meshes and writing 2048 x 4096 RGBA PNGs plus boolean texel masks for the 3D
axilla groom:

    .venv/bin/python Avatare/Skripte/avatar_body_hair.py \
        --out-dir /tmp/avatar_hair_textures --masks-dir /tmp/avatar_hair_masks \
        --original-sources

By default only the bare arm skin is painted; the axilla is left clean because
`avatar_axilla_hair3d.py` grows real skinned 3D hair geometry there (the old
painted axilla strokes are replaced). `--include-axilla` restores the previous
painted axilla variant for comparison. `--original-sources` reads the untouched
outfit textures from the Sims-4 source folders so re-running after a previous
paint pass never double-paints.

Roots are sampled on the rest mesh inside the anatomical arm volume; each
fibre is projected into the triangle's UV tangent frame so strands follow the
limb instead of a texture-space direction. Skin-coloured texels only are
painted, so garment texels (including pale warm-grey T-shirt sleeves) stay
untouched. The painted PNGs are embedded into all outfit materials by the
master finish script; no duplicate master or model file is created.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import random
import struct
from pathlib import Path

from PIL import Image, ImageDraw
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
AVATARS = (
    "mark_phillips", "colten_derozen", "anton_drieger", "jannik_schumann",
    "ian_francis", "johnny_schwarz", "mateo_busch", "matthias_schweighoefer",
)
OUTFITS = ("alltag", "sport", "nude")

# Natural hair tone per avatar (sRGB, rendered through the skin texture).
HAIR_RGB = {
    "mark_phillips": (56, 40, 27),
    "colten_derozen": (42, 31, 23),
    "anton_drieger": (78, 56, 36),
    "jannik_schumann": (70, 49, 32),
    "ian_francis": (34, 26, 20),
    "johnny_schwarz": (102, 72, 43),
    "mateo_busch": (58, 40, 27),
    "matthias_schweighoefer": (88, 62, 38),
}

# Arm centre lines in the shared Sims-4 rest A-pose (original x, y, z metres).
ARM_SEGMENTS = (
    ((0.16, 0.021, 1.523), (0.387, 0.037, 1.297), 0.072),
    ((0.387, 0.037, 1.297), (0.59, 0.020, 1.094), 0.055),
)
ARM_DENSITY = 46000.0      # accepted fibres per square metre of 3D skin
AXILLA_DENSITY = 105000.0
SOURCE_DIRS = {
    "mark_phillips": "Mark Phillips", "colten_derozen": "ColtenDeRozen",
    "anton_drieger": "Anton Drieger", "jannik_schumann": "Jannik Schümann",
    "ian_francis": "Ian Francis", "johnny_schwarz": "Johnny Schwarz",
    "mateo_busch": "Mateo Busch", "matthias_schweighoefer": "Matthias Schweighöfer",
}
SLOT_DIRS = {"alltag": "Alltag", "sport": "Sport", "nude": "Nude"}


def original_diffuse(avatar: str, outfit: str) -> Path:
    base = Path.home() / "Documents" / "Electronic Arts" / "Die Sims 4" / "Avatare"
    slot_dir = base / SOURCE_DIRS[avatar] / SLOT_DIRS.get(outfit, outfit.capitalize())
    matches = sorted(slot_dir.glob(f"*_{outfit}_diffuse.png"))
    if len(matches) != 1:
        matches = sorted(slot_dir.glob("*_diffuse.png"))
    if len(matches) != 1:
        raise FileNotFoundError(f"Urtextur nicht eindeutig: {slot_dir} ({len(matches)} Treffer)")
    return matches[0]


def load_glb(path: Path):
    data = path.read_bytes()
    offset = 12
    doc = binary = None
    while offset < len(data):
        clen, ctype = struct.unpack_from("<II", data, offset)
        offset += 8
        chunk = data[offset:offset + clen]
        offset += clen
        if ctype == 0x4E4F534A:
            doc = json.loads(chunk.decode("utf-8"))
        elif ctype == 0x004E4942:
            binary = chunk
    if doc is None or binary is None:
        raise ValueError(f"Invalid GLB: {path}")
    return doc, binary


def accessor(doc, binary, index, comps=None):
    accessor_def = doc["accessors"][index]
    view = doc["bufferViews"][accessor_def["bufferView"]]
    offset = view.get("byteOffset", 0) + accessor_def.get("byteOffset", 0)
    if comps is None:
        comps = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}[accessor_def["type"]]
    return doc, binary, accessor_def, view, offset, comps


def read_float_accessor(doc, binary, index, comps):
    a = doc["accessors"][index]
    view = doc["bufferViews"][a["bufferView"]]
    offset = view.get("byteOffset", 0) + a.get("byteOffset", 0)
    if a["componentType"] != 5126:
        raise ValueError("Expected float accessor")
    stride = view.get("byteStride", comps * 4)
    if stride == comps * 4:
        raw = struct.unpack_from(f"<{a['count'] * comps}f", binary, offset)
        return [raw[i * comps:(i + 1) * comps] for i in range(a["count"])]
    return [struct.unpack_from(f"<{comps}f", binary, offset + i * stride) for i in range(a["count"])]


def read_indices(doc, binary, index):
    a = doc["accessors"][index]
    view = doc["bufferViews"][a["bufferView"]]
    offset = view.get("byteOffset", 0) + a.get("byteOffset", 0)
    fmt = {5121: "B", 5123: "H", 5125: "I"}[a["componentType"]]
    stride = view.get("byteStride", struct.calcsize(fmt))
    if stride == struct.calcsize(fmt):
        return list(struct.unpack_from(f"<{a['count']}{fmt}", binary, offset))
    return [struct.unpack_from(f"<{fmt}", binary, offset + i * stride)[0] for i in range(a["count"])]


def _seg_dist(p, a, b):
    abx, aby, abz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    denom = abx * abx + aby * aby + abz * abz
    t = ((p[0] - a[0]) * abx + (p[1] - a[1]) * aby + (p[2] - a[2]) * abz) / denom
    t = 0.0 if t < 0 else (1.0 if t > 1 else t)
    dx, dy, dz = p[0] - (a[0] + abx * t), p[1] - (a[1] + aby * t), p[2] - (a[2] + abz * t)
    return math.sqrt(dx * dx + dy * dy + dz * dz)


def arm_retention(p):
    """Probability and opacity for an existing strand along the A-pose arm."""
    start, elbow, _ = ARM_SEGMENTS[0]
    axis = tuple(b - a for a, b in zip(start, elbow))
    q = (abs(p[0]), p[1], p[2])
    t = sum((x - a) * d for x, a, d in zip(q, start, axis)) / sum(d*d for d in axis)

    def smooth(value, lo, hi):
        u = max(0.0, min(1.0, (value - lo) / (hi - lo)))
        return u*u*(3.0 - 2.0*u)

    # Feather the original lateral cutoff even on the underside of the
    # deltoid, where the axial distance alone advances too early.
    edge = smooth(q[0], 0.185, 0.325)
    shoulder = smooth(t, 0.05, 0.53)
    elbow_fade = smooth(t, 0.49, 1.07)
    return (0.08 + 0.30 * shoulder + 0.62 * elbow_fade,
            0.72 * edge + 0.28 * elbow_fade)


def region_weight(p):
    """Return (paint weight, 3D hair flow, kind 'arm'|'ax') in original coords."""
    x = abs(p[0])
    q = (x, p[1], p[2])
    best = 0.0
    flow = None
    for a, b, radius in ARM_SEGMENTS:
        dist = _seg_dist(q, a, b)
        w = max(0.0, min(1.0, (radius - dist) / 0.014))
        if a[0] < 0.3:
            w *= max(0.0, min(1.0, (x - 0.185) / 0.050))
        if w > best:
            best = w
            length = math.sqrt(sum((b[i] - a[i]) ** 2 for i in range(3)))
            flow = tuple((b[i] - a[i]) / length for i in range(3))
    kind = "arm"
    # Tight axilla hollow between the chest wall and the inner upper arm.
    rr = (((x - 0.170) / 0.052) ** 2 + ((p[1] - 0.008) / 0.085) ** 2
          + ((p[2] - 1.436) / 0.064) ** 2)
    if rr < 1.0:
        w_ax = max(0.0, min(1.0, (1.0 - rr) / 0.50)) ** 1.3
        w_ax *= (max(0.0, min(1.0, (x - 0.110) / 0.040))
                 * max(0.0, min(1.0, (0.235 - x) / 0.025)))
        if w_ax > best:
            best = w_ax
            sign = 1.0 if p[0] >= 0 else -1.0
            fx, fy, fz = 0.55 * sign, -0.05, -0.55
            fl = math.sqrt(fx * fx + fy * fy + fz * fz)
            flow = (fx / fl, fy / fl, fz / fl)
            kind = "ax"
    return best, flow, kind


def skin_mask(rgb):
    """Reject cool/warm-grey garment texels while keeping all eight skin tones.

    The old pale T-shirt sleeves (e.g. RGB 205,200,192) pass a loose
    "R >= G >= B" test; real skin in these atlases has R-G >= 10 and G-B >= 4.
    """
    r = rgb[..., 0].astype(np.int16)
    g = rgb[..., 1].astype(np.int16)
    b = rgb[..., 2].astype(np.int16)
    rg, gb, rb = r - g, g - b, r - b
    return (r > 60) & (rg >= 10) & (gb >= 4) & (rb >= 18) & (rb < 150)


def paint_texture(glb_path: Path, out_png: Path, hair_rgb, seed: int, *,
                  base_path: Path | None = None, include_axilla: bool = False,
                  mask_path: Path | None = None, preserve_v47: bool = False) -> dict:
    doc, binary = load_glb(glb_path)
    prim = None
    for mesh in doc.get("meshes", []):
        if "AxillaHair" in mesh.get("name", ""):
            continue
        for candidate in mesh.get("primitives", []):
            material = doc["materials"][candidate["material"]]
            if "baseColorTexture" in material.get("pbrMetallicRoughness", {}):
                prim = candidate
                break
        if prim is not None:
            break
    if prim is None:
        raise ValueError(f"Kein texturiertes Basismesh in {glb_path}")
    attrs = prim["attributes"]
    pos_gltf = read_float_accessor(doc, binary, attrs["POSITION"], 3)
    # glTF y-up -> original Z-up Sims coordinates: (x, -z, y)
    pos = [(p[0], -p[2], p[1]) for p in pos_gltf]
    uv = read_float_accessor(doc, binary, attrs["TEXCOORD_0"], 2)
    idx = read_indices(doc, binary, prim["indices"])
    tris = [(idx[i], idx[i + 1], idx[i + 2]) for i in range(0, len(idx) - 2, 3)]

    if preserve_v47 and (base_path is None or include_axilla):
        raise ValueError("v47 needs the unpainted source and the 3D axilla variant")
    if base_path is None or preserve_v47:
        material = doc["materials"][prim["material"]]
        tex_index = material["pbrMetallicRoughness"]["baseColorTexture"]["index"]
        image_def = doc["images"][doc["textures"][tex_index]["source"]]
        view = doc["bufferViews"][image_def["bufferView"]]
        offset = view.get("byteOffset", 0)
        finished = Image.open(io.BytesIO(binary[offset:offset + view["byteLength"]])).convert("RGBA")
    base = Image.open(base_path).convert("RGBA") if base_path is not None else finished
    width, height = base.size
    skin = skin_mask(np.asarray(base)[..., :3])
    if mask_path is not None:
        mask_path.parent.mkdir(parents=True, exist_ok=True)
        np.save(mask_path, skin.astype(np.uint8))
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    # Keep the original stroke stream intact, including every downstream
    # forearm stroke. Rejection inside the sampling loop would refill gaps.
    thinning = random.Random(seed ^ 0xA471)
    if preserve_v47:
        original = Image.new("RGBA", base.size)
        old_draw = ImageDraw.Draw(original)
    rng = random.Random(seed)
    counts = {"arm": 0, "ax": 0}
    rejected_skin = 0

    for i0, i1, i2 in tris:
        p0, p1, p2 = pos[i0], pos[i1], pos[i2]
        cen = ((p0[0] + p1[0] + p2[0]) / 3.0, (p0[1] + p1[1] + p2[1]) / 3.0,
               (p0[2] + p1[2] + p2[2]) / 3.0)
        if region_weight(cen)[0] <= 0 and max(region_weight(p0)[0], region_weight(p1)[0],
                                               region_weight(p2)[0]) <= 0:
            continue
        ax = (p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2])
        bx = (p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2])
        cx = (ax[1] * bx[2] - ax[2] * bx[1], ax[2] * bx[0] - ax[0] * bx[2], ax[0] * bx[1] - ax[1] * bx[0])
        area3 = 0.5 * math.sqrt(cx[0] ** 2 + cx[1] ** 2 + cx[2] ** 2)
        if area3 < 1e-10:
            continue
        u0, v0 = uv[i0]; u1, v1 = uv[i1]; u2, v2 = uv[i2]
        du1, dv1, du2, dv2 = u1 - u0, v1 - v0, u2 - u0, v2 - v0
        det = du1 * dv2 - du2 * dv1
        if abs(det) < 1e-12:
            continue
        # dP/du and dP/dv from the triangle's affine UV mapping
        dpdu = tuple((ax[k] * dv2 - bx[k] * dv1) / det for k in range(3))
        dpdv = tuple((-ax[k] * du2 + bx[k] * du1) / det for k in range(3))
        m00 = sum(dpdu[k] * dpdu[k] for k in range(3))
        m01 = sum(dpdu[k] * dpdv[k] for k in range(3))
        m11 = sum(dpdv[k] * dpdv[k] for k in range(3))
        mdet = m00 * m11 - m01 * m01
        if mdet <= 1e-12:
            continue
        im00, im01, im11 = m11 / mdet, -m01 / mdet, m00 / mdet
        mids = [((p0[k] + p1[k]) / 2.0) for k in range(3)]
        wmax = max(region_weight(p0)[0], region_weight(p1)[0], region_weight(p2)[0],
                   region_weight(cen)[0], region_weight(mids)[0])
        if wmax <= 0:
            continue
        expected = area3 * ARM_DENSITY * wmax
        n = int(expected) + (1 if rng.random() < expected % 1 else 0)
        if n <= 0:
            continue
        texels_per_m = math.sqrt(max(1e-12, abs(det) * width * height / (2.0 * area3)))
        drawn_here = 0
        attempts = 0
        attempt_limit = max(n * 6, n + 8)
        while drawn_here < n and attempts < attempt_limit:
            attempts += 1
            r1, r2 = rng.random(), rng.random()
            if r1 + r2 > 1:
                r1, r2 = 1 - r1, 1 - r2
            p = tuple(p0[k] + (p1[k] - p0[k]) * r1 + (p2[k] - p0[k]) * r2 for k in range(3))
            weight, flow, kind = region_weight(p)
            if weight <= 0 or kind == "ax" and not include_axilla or rng.random() > weight:
                continue
            u = u0 + (u1 - u0) * r1 + (u2 - u0) * r2
            v = v0 + (v1 - v0) * r1 + (v2 - v0) * r2
            px = int(u * width) % width
            py = int(v * height) % height
            if not skin[py, px]:
                rejected_skin += 1
                continue
            fx = flow[0] + rng.gauss(0, 0.20)
            fy = flow[1] + rng.gauss(0, 0.18)
            fz = flow[2] + rng.gauss(0, 0.18)
            gx = dpdu[0] * fx + dpdu[1] * fy + dpdu[2] * fz
            gy = dpdv[0] * fx + dpdv[1] * fy + dpdv[2] * fz
            du = (im00 * gx + im01 * gy) * width
            dv = (im01 * gx + im11 * gy) * height
            length = math.hypot(du, dv)
            if length < 1e-6:
                continue
            du /= length
            dv /= length
            if kind == "ax":
                length_m = rng.triangular(0.006, 0.017, 0.010)
            else:
                length_m = rng.triangular(0.007, 0.021, 0.012)
            lpix = max(3.0, min(14.0, length_m * texels_per_m))
            bend = rng.uniform(-0.25, 0.25)
            x0, y0 = px, py
            x1, y1 = x0 + du * lpix, y0 + dv * lpix
            xm = x0 + du * lpix * 0.5 - dv * lpix * bend
            ym = y0 + dv * lpix * 0.5 + du * lpix * bend
            shade = rng.uniform(0.65, 1.25)
            hr = min(110, int(hair_rgb[0] * shade))
            hg = min(90, int(hair_rgb[1] * shade))
            hb = min(70, int(hair_rgb[2] * shade))
            alpha = int(rng.uniform(70, 185) * (0.65 + 0.35 * weight))
            width_px = 1 if rng.random() < 0.82 else 2
            points = [(x0, y0), (xm, ym), (x1, y1)]
            if preserve_v47:
                old_draw.line(points, fill=(hr, hg, hb, alpha), width=width_px)
            drawn_here += 1
            if kind == "arm":
                keep, opacity = arm_retention(p)
                if thinning.random() >= keep:
                    continue
                alpha = round(alpha * opacity)
            draw.line(points, fill=(hr, hg, hb, alpha), width=width_px)
            counts[kind] += 1
    painted = Image.alpha_composite(base, overlay)
    if preserve_v47:
        previous = Image.alpha_composite(base, original)
        if glb_path.stem.startswith("matthias_schweighoefer_"):
            from avatar_matthias_skin import tone_skin
            previous, painted = tone_skin(previous), tone_skin(painted)
        # Reconstruct the original arm layer only. Keep the actual v47 atlas
        # everywhere else, including subsequent leg and torso retouching.
        before, after = np.asarray(previous), np.asarray(painted)
        pixels = np.array(finished)
        changed = np.any(before != after, axis=2)
        if pixels.shape != before.shape or not np.array_equal(pixels[changed], before[changed]):
            raise ValueError(f"{glb_path.name}: unexpected v47 arm pixels")
        pixels[changed] = after[changed]
        painted = Image.fromarray(pixels)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    painted.save(out_png, optimize=False)
    result = {"arm": counts["arm"], "ax": counts["ax"], "skin_rejected": rejected_skin}
    print(f"HAIR_PAINTED {glb_path.name} arm={counts['arm']} ax={counts['ax']} "
          f"cloth_or_bg_rejected={rejected_skin} -> {out_png.name}", flush=True)
    return result


def seed_for(avatar: str, outfit: str) -> int:
    return int(hashlib.sha256(f"mateo-hair-v1:{avatar}:{outfit}".encode()).hexdigest()[:8], 16)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--asset-dir", type=Path, default=ROOT / "assets" / "avatar3d")
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--masks-dir", type=Path, default=None)
    ap.add_argument("--original-sources", action="store_true",
                    help="Urtexturen aus den Sims-4-Quellordnern als Hintergrund nutzen")
    ap.add_argument("--preserve-v47", action="store_true",
                    help="Nur die Oberarmstriche einer fertigen v47-Textur ersetzen")
    ap.add_argument("--include-axilla", action="store_true",
                    help="Zusätzlich die früheren gemalten Achselstriche auftragen")
    ap.add_argument("--avatars", nargs="*", default=list(AVATARS))
    ap.add_argument("--outfits", nargs="*", default=None,
                    help="Outfit-Slots (Standard: alle vorhandenen GLB-Varianten)")
    args = ap.parse_args()
    for avatar in args.avatars:
        if avatar not in HAIR_RGB:
            raise SystemExit(f"Unbekannter Avatar: {avatar}")
        outfits = args.outfits
        if outfits is None:
            found = sorted({p.stem[len(avatar) + 1:] for p in args.asset_dir.glob(f"{avatar}_*.glb")})
            found = [slot for slot in found if slot and slot != "basis"]
            outfits = found or list(OUTFITS)
        for outfit in outfits:
            glb = args.asset_dir / f"{avatar}_{outfit}.glb"
            if not glb.is_file():
                raise SystemExit(f"GLB fehlt: {glb}")
            base_path = original_diffuse(avatar, outfit) if args.original_sources or args.preserve_v47 else None
            mask_path = (args.masks_dir / f"{avatar}_{outfit}.npy") if args.masks_dir else None
            paint_texture(glb, args.out_dir / f"{avatar}_{outfit}.png",
                          HAIR_RGB[avatar], seed_for(avatar, outfit),
                          base_path=base_path, include_axilla=args.include_axilla,
                          mask_path=mask_path, preserve_v47=args.preserve_v47)


if __name__ == "__main__":
    main()

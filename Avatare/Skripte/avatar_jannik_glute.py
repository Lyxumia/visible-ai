"""Reshape the glutes of Jannik Schümann and all other Sims avatars naturally.

Two modes in one reproducible helper:

* Blender (default, all avatars or ``--avatar NAME``): rebuilds the posterior
  pelvis/glute surface on the base body and all outfit variants (Nude, Alltag,
  Sport, Basis) from a smoothed anatomical target profile.  Jannik keeps his
  specific v2 target profile; the other seven avatars use the same normalized
  profile scaled to their own measured glute projection (smoothed peak × 1.045,
  clipped cleft depth), so smaller/flatter bodies do not receive an inflated
  Jannik-shaped seat.  Skin meshes snap their outer back surface to the target;
  sparse clothing meshes move all back layers together by a smooth per-position
  field (upper waistband untouched) because vertex normals alone cannot keep
  shirt hem, shorts waistband and underlying skin aligned.  All edits are
  idempotent through the ``glute_fix`` custom property (``v2_natural``; Jannik
  legacy ``jannik_butt_fix = v2``).
* ``--texture PNG`` (project venv; Pillow + NumPy + SciPy): flattens the dark
  cleft/crease shading in an older Jannik nude diffuse atlas.  The current
  v66 body-hair build applies its approved base reconstruction directly; this
  mode remains available for standalone atlas retouching.

Example reproduction (from the repository root)::

    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup \
        --disable-autoexec --python-exit-code 1 \
        --python Avatare/Skripte/avatar_jannik_glute.py -- --avatar all

Only the canonical build masters (`Avatare/Master/*.blend`, Mark under
`Avatare/Mark_Phillips/Modell/`) are edited in place; no second model or
master copy is created.
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))

FIX_VERSION = "v2_natural"
AVATARS = (
    "mark_phillips", "colten_derozen", "anton_drieger", "jannik_schumann",
    "ian_francis", "johnny_schwarz", "mateo_busch", "matthias_schweighoefer",
)
OUTFITS = ("nude", "alltag", "sport")
LEG_BONES = ("b__L_Thigh__", "b__R_Thigh__", "b__L_ThighTwist__", "b__R_ThighTwist__")

# Anatomical target profile at the cheek centre x = 0.07 m (z, back y in m).
# A gentle fold at z 0.84, convex lower cheek rising to the maximum near
# z 0.98, then a smooth concave transition into the lower back at z 1.10.
TARGET_PROFILE = (
    (0.78, 0.094), (0.80, 0.097), (0.82, 0.094), (0.84, 0.091),
    (0.86, 0.093), (0.88, 0.102), (0.90, 0.111), (0.92, 0.119),
    (0.94, 0.126), (0.96, 0.130), (0.98, 0.132), (1.00, 0.131),
    (1.02, 0.127), (1.04, 0.119), (1.06, 0.108), (1.08, 0.094),
    (1.10, 0.079),
)
TEMPLATE_PEAK = 0.132
CLEFT_DEPTH = 0.014       # extra groove depth in metres (Jannik baseline)
SURFACE_SMOOTH = 0.012    # target map gaussian sigma in metres
SKIN_SMOOTH = 0.016       # skin outer-map smoothing sigma
CLOTH_ENV_SMOOTH = 0.004  # sparse clothing outer-map sigma (keeps folds exact)
CLOTH_OFFSET = 0.002      # shorts/briefs sit slightly outside the skin
MAX_SHIFT = 0.045


def master_path(avatar: str) -> Path:
    if avatar == "mark_phillips":
        return ROOT / "Avatare/Mark_Phillips/Modell/mark_phillips_basis.blend"
    return ROOT / "Avatare/Master" / f"{avatar}.blend"


def smooth(lo, hi, x):
    t = max(0.0, min(1.0, (x - lo) / (hi - lo)))
    return t * t * (3.0 - 2.0 * t)


def _pchip_eval(pts, z):
    zs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    if z <= zs[0]:
        return ys[0]
    if z >= zs[-1]:
        return ys[-1]
    i = 0
    while i + 1 < len(zs) - 1 and z > zs[i + 1]:
        i += 1
    dt = zs[i + 1] - zs[i]
    t = (z - zs[i]) / dt

    def slope(j):
        if j <= 0:
            return (ys[1] - ys[0]) / (zs[1] - zs[0])
        if j >= len(zs) - 1:
            return (ys[-1] - ys[-2]) / (zs[-1] - zs[-2])
        return 0.5 * ((ys[j + 1] - ys[j]) / (zs[j + 1] - zs[j])
                      + (ys[j] - ys[j - 1]) / (zs[j] - zs[j - 1]))

    m0, m1 = slope(i) * dt, slope(i + 1) * dt
    h00 = 2 * t ** 3 - 3 * t ** 2 + 1
    h10 = t ** 3 - 2 * t ** 2 + t
    h01 = -2 * t ** 3 + 3 * t ** 2
    h11 = t ** 3 - t ** 2
    return h00 * ys[i] + h10 * m0 + h01 * ys[i + 1] + h11 * m1


def leg_factor(z):
    pts = [(0.80, 1.0), (0.84, 0.62), (0.88, 0.28), (0.92, 0.12), (0.96, 0.05), (1.0, 0.0)]
    if z <= pts[0][0]:
        return 1.0
    if z >= pts[-1][0]:
        return 0.0
    for (z0, f0), (z1, f1) in zip(pts, pts[1:]):
        if z <= z1:
            t = (z - z0) / (z1 - z0)
            t = t * t * (3.0 - 2.0 * t)
            return f0 + (f1 - f0) * t
    return 0.0


def retouch_texture(path: Path):
    import numpy as np
    from PIL import Image
    from scipy.ndimage import gaussian_filter

    im = Image.open(path).convert("RGBA")
    a = np.array(im).astype(np.float32)
    h, w = a.shape[:2]
    rgb = a[..., :3]
    alpha = a[..., 3].copy()
    x0, x1, y0, y1 = 480, 1060, 2740, 3160
    yy, xx = np.mgrid[0:h, 0:w]

    def ss(lo, hi, x):
        t = np.clip((x - lo) / (hi - lo), 0, 1)
        return t * t * (3 - 2 * t)

    mask = (ss(x0, x0 + 70, xx) * (1 - ss(x1 - 70, x1, xx))
            * ss(y0, y0 + 70, yy) * (1 - ss(y1 - 70, y1, yy)))
    m = mask * (alpha > 1)
    low = np.stack([gaussian_filter(rgb[..., c], sigma=28) for c in range(3)], axis=-1)
    detail = rgb - low
    out_flat = low + detail * 0.72
    lum = 0.2126 * out_flat[..., 0] + 0.7152 * out_flat[..., 1] + 0.0722 * out_flat[..., 2]
    low_lum = 0.2126 * low[..., 0] + 0.7152 * low[..., 1] + 0.0722 * low[..., 2]
    min_lum = low_lum * 0.68
    scale = np.where(lum < min_lum, np.maximum(0.55, min_lum / np.maximum(lum, 1)), 1.0)
    out_lift = out_flat * scale[..., None]
    a[..., :3] = np.clip(rgb * (1 - m[..., None]) + out_lift * m[..., None], 0, 255)
    backup = path.with_suffix(".orig.png")
    if not backup.exists():
        im.save(backup)
    Image.fromarray(a.astype(np.uint8), "RGBA").save(path)
    print(f"JANNIK_GLUTE_TEXTURE {path}", flush=True)


def _reweight_v1(body, armature):
    """Carry the approved Jannik v1 thigh->pelvis weight transfer if absent."""
    if body.get("jannik_butt_fix") in ("v1", "v2") or armature.get("jannik_butt_fix") in ("v1", "v2"):
        return
    variants = {o.get("visible_outfit_variant"): o for o in armature.children
                if o.type == "MESH" and o.get("visible_outfit_variant")}
    for slot in OUTFITS:
        obj = variants.get(slot)
        if obj is None:
            continue
        names = [g.name for g in obj.vertex_groups]
        idx = {n: obj.vertex_groups[n].index for n in names}
        leg_idx = {idx[n] for n in LEG_BONES if n in idx}
        if "b__Pelvis__" not in idx:
            continue
        pel = idx["b__Pelvis__"]
        cnt = 0
        for v in obj.data.vertices:
            x, y, z = v.co
            if z < 0.80 or z > 1.04 or abs(x) > 0.25 or y < -0.04:
                continue
            fy = smooth(-0.035, 0.012, y)
            f = 1.0 - (1.0 - leg_factor(z)) * fy
            if f >= 0.999:
                continue
            rem = 0.0
            op = 0.0
            changed = False
            for g in v.groups:
                if g.group == pel:
                    op = g.weight
                elif g.group in leg_idx:
                    nw = g.weight * f
                    rem += g.weight - nw
                    if nw != g.weight:
                        g.weight = nw
                        changed = True
            if changed and rem > 1e-7:
                obj.vertex_groups["b__Pelvis__"].add([v.index], op + rem, "REPLACE")
                cnt += 1
        print("JANNIK_GLUTE_REWEIGHT", slot, cnt, flush=True)


def _apply_geometry(body, armature, avatar: str):
    import bpy
    import numpy as np

    objs = {}
    for o in bpy.context.scene.objects:
        if o.type == "MESH" and "Body" in o.name:
            key = o.get("visible_outfit_variant") or "basis"
            if key in ("basis", "nude", "alltag", "sport"):
                objs[key] = o
    if "basis" not in objs or body not in objs.values():
        objs["basis"] = body
    if len(objs) < 2:
        raise RuntimeError(f"Körpervarianten fehlen im Master ({avatar}).")

    x0, x1, dx = -0.18, 0.18, 0.005
    z0, z1, dz = 0.79, 1.11, 0.005
    nx = int(round((x1 - x0) / dx)) + 1
    nz = int(round((z1 - z0) / dz)) + 1

    def gaussian_blur(a, sig):
        if sig <= 0:
            return a
        rad = int(math.ceil(3 * sig))
        k = np.exp(-0.5 * (np.arange(-rad, rad + 1) / sig) ** 2)
        k /= k.sum()
        out = np.apply_along_axis(
            lambda v: np.convolve(np.pad(v, rad, mode="edge"), k, mode="valid"), 0, a)
        out = np.apply_along_axis(
            lambda v: np.convolve(np.pad(v, rad, mode="edge"), k, mode="valid"), 1, out)
        return out

    def outer_map(mesh, sig_m):
        n = len(mesh.vertices)
        co = np.empty(n * 3)
        mesh.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        no = np.empty(n * 3)
        mesh.vertices.foreach_get("normal", no)
        no = no.reshape(-1, 3)
        grid = np.full((nx, nz), np.nan)
        sel = ((co[:, 1] > 0.02) & (np.abs(co[:, 0]) < 0.17)
               & (co[:, 2] > z0) & (co[:, 2] < z1) & (no[:, 1] > 0.05))
        for x, y, z in co[sel]:
            ix = int(round((x - x0) / dx))
            iz = int(round((z - z0) / dz))
            if 0 <= ix < nx and 0 <= iz < nz:
                if np.isnan(grid[ix, iz]) or y > grid[ix, iz]:
                    grid[ix, iz] = y
        for ix in range(nx // 2):
            jx = nx - 1 - ix
            a, b = grid[ix], grid[jx]
            both = ~np.isnan(a) & ~np.isnan(b)
            av = 0.5 * (a + b)
            grid[ix] = np.where(both, av, np.where(np.isnan(a), b, a))
            grid[jx] = grid[ix]
        for _ in range(400):
            nan = np.isnan(grid)
            if not nan.any():
                break
            g = np.pad(grid, 1, mode="edge")
            neigh = np.stack([g[:-2, 1:-1], g[2:, 1:-1], g[1:-1, :-2], g[1:-1, 2:]], 0)
            with np.errstate(invalid="ignore"):
                m = np.nanmean(neigh, axis=0)
            grid[nan & ~np.isnan(m)] = m[nan & ~np.isnan(m)]
        grid = np.where(np.isnan(grid), 0.0, grid)
        s = gaussian_blur(grid, sig_m / dx * 0.75)
        s = gaussian_blur(s.T, sig_m / dz).T
        return s, co

    def sample(g, x, z):
        fx = min(max((x - x0) / dx, 0.0), nx - 1.001)
        fz = min(max((z - z0) / dz, 0.0), nz - 1.001)
        ix, iz = int(fx), int(fz)
        tx, tz = fx - ix, fz - iz
        return (g[ix, iz] * (1 - tx) * (1 - tz) + g[ix + 1, iz] * tx * (1 - tz)
                + g[ix, iz + 1] * (1 - tx) * tz + g[ix + 1, iz + 1] * tx * tz)

    grid_base, _ = outer_map(body.data, SURFACE_SMOOTH)
    if avatar == "jannik_schumann":
        scale = 1.0
        cleft_depth = CLEFT_DEPTH
        target_peak = TEMPLATE_PEAK
    else:
        peak_smooth = max(float(sample(grid_base, 0.07, z))
                          for z in np.arange(0.88, 1.055, 0.005))
        target_peak = peak_smooth * 1.045
        scale = target_peak / TEMPLATE_PEAK
        cleft_depth = CLEFT_DEPTH * min(1.2, max(0.75, scale))
    print("GLUTE_TARGET", avatar, round(target_peak, 4), round(scale, 3),
          round(cleft_depth, 4), flush=True)

    def target_y(x, z, cleft=True):
        ax = abs(x)
        zc = min(max(z, 0.785), 1.095)
        base_y = sample(grid_base, ax, zc)
        delta = _pchip_eval(TARGET_PROFILE, zc) * scale - sample(grid_base, 0.07, zc)
        edge = smooth(0.785, 0.815, z) * (1.0 - smooth(1.065, 1.095, z))
        y = base_y + delta * edge
        cdep = cleft_depth * smooth(0.895, 0.945, z) * (1.0 - smooth(1.050, 1.095, z))
        if cleft and cdep > 0:
            w = 0.020 + 0.008 * smooth(0.98, 1.07, z)
            y -= cdep * math.exp(-(ax / w) ** 2)
        return y

    for label in ("basis", "nude", "alltag", "sport"):
        obj = objs.get(label)
        if obj is None:
            continue
        mesh = obj.data
        clothing = label in ("alltag", "sport")
        grid_obj, co = outer_map(mesh, CLOTH_ENV_SMOOTH if clothing else SKIN_SMOOTH)
        n = len(mesh.vertices)
        delta = np.zeros((n, 3))
        moved = 0
        offset = CLOTH_OFFSET if clothing else 0.0
        for i in range(n):
            x, y, z = co[i]
            ax = abs(x)
            if ax > 0.178 or z < 0.795 or z > 1.10 or y < -0.03:
                continue
            cur_outer = sample(grid_obj, ax, z)
            if clothing:
                # Move outer garment and the underlying skin/body layer by the
                # same per-(x,z) shift; all layers near the back envelope stay
                # locked together, and the upper waistband (z>1.0) stays untouched.
                depth = cur_outer - y
                w = 1.0 - smooth(0.045, 0.120, depth)
                w *= smooth(-0.030, 0.000, y)
                w *= 1.0 - smooth(0.150, 0.178, ax)
                w *= smooth(0.795, 0.825, z) * (1.0 - smooth(0.965, 1.015, z))
                if w <= 1e-4:
                    continue
                dy = (target_y(x, z, cleft=False) + offset - cur_outer) * w
            else:
                # Only the outer back surface snaps to the target; inner/fold
                # vertices fade out by their depth below the local envelope.
                depth = cur_outer - y
                w = 1.0 - smooth(0.008, 0.045, depth)
                w *= smooth(-0.025, 0.020, y)
                w *= 1.0 - smooth(0.150, 0.178, ax)
                w *= smooth(0.795, 0.825, z) * (1.0 - smooth(1.068, 1.100, z))
                if w <= 1e-4:
                    continue
                dy = (target_y(x, z) - y) * w
            delta[i, 1] = max(-MAX_SHIFT, min(MAX_SHIFT, dy))
            moved += 1
        new = co + delta
        mesh.vertices.foreach_set("co", new.ravel())
        if mesh.shape_keys:
            for kb in mesh.shape_keys.key_blocks:
                kco = np.empty(n * 3)
                kb.data.foreach_get("co", kco)
                kco = kco.reshape(-1, 3) + delta
                kb.data.foreach_set("co", kco.ravel())
        mesh.update()
        print("GLUTE_RESHAPE", avatar, label, moved,
              "maxdy", round(float(np.abs(delta[:, 1]).max()), 5), flush=True)


def apply_to_master(avatar: str, master=None):
    import bpy
    from avatar_rig import rest_pair

    master = Path(master) if master is not None else master_path(avatar)
    if not master.is_file():
        raise FileNotFoundError(master)
    bpy.ops.wm.open_mainfile(filepath=str(master), load_ui=False, use_scripts=False)
    body, arm = rest_pair(bpy.context.scene)
    if body.get("glute_fix") == FIX_VERSION or arm.get("glute_fix") == FIX_VERSION:
        print("GLUTE_SKIP", avatar, FIX_VERSION, flush=True)
        return
    if avatar == "jannik_schumann" and (body.get("jannik_butt_fix") == "v2"
                                         or arm.get("jannik_butt_fix") == "v2"):
        print("GLUTE_SKIP", avatar, "jannik v2", flush=True)
        return
    if avatar == "jannik_schumann":
        _reweight_v1(body, arm)
    _apply_geometry(body, arm, avatar)
    body["glute_fix"] = FIX_VERSION
    arm["glute_fix"] = FIX_VERSION
    if avatar == "jannik_schumann":
        body["jannik_butt_fix"] = "v2"
        arm["jannik_butt_fix"] = "v2"
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(master), check_existing=False)
    print("GLUTE_SAVED", avatar, master, FIX_VERSION, flush=True)


def main():
    if "--" in sys.argv:
        argv = sys.argv[sys.argv.index("--") + 1:]
    elif any(a in ("-b", "--background") for a in sys.argv):
        argv = []  # bare Blender invocation without explicit script arguments
    else:
        argv = sys.argv[1:]
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--texture", type=Path, default=None,
                    help="retouch a Jannik nude diffuse PNG (venv mode)")
    ap.add_argument("--avatar", choices=("all",) + AVATARS, default="all")
    ap.add_argument("--master", type=Path, default=None,
                    help="optional alternate master for a single avatar")
    args = ap.parse_args(argv)
    if args.texture is not None:
        if not args.texture.is_file():
            raise SystemExit(f"Textur fehlt: {args.texture}")
        if str(ROOT) not in sys.path:
            sys.path.insert(0, str(ROOT))
        retouch_texture(args.texture)
        return
    try:
        import bpy  # noqa: F401
    except ImportError as exc:
        raise SystemExit("Blender-Modus erfordert Blender (bpy); Texturmodus: --texture") from exc
    if args.master is not None and args.avatar == "all":
        raise SystemExit("--master verlangt ein einzelnes --avatar.")
    targets = AVATARS if args.avatar == "all" else (args.avatar,)
    for avatar in targets:
        apply_to_master(avatar, args.master if args.master is not None else None)


if __name__ == "__main__":
    main()

"""v62: remove all 3D hair cards touching the penis/glans and clean residual painted glans hair.

The v60/v61 cleanup removed cards weighted to the penis/testicle bones, but pubic
hair cards weighted to the pelvis/thigh bones still overlap the long Basis penis
and (for some avatars) the Nude glans.  v62 removes every hair-card component
whose vertices come within 10 mm of the penile geometry (from Basis + Nude) or
that is weighted to a penis/testicle bone, and cleans the remaining painted hair
tufts on Jannik's and Anton's Nude penile islands.

Stages (headless Blender + project venv)::

    blender -b --factory-startup --disable-autoexec --python-exit-code 1 \
        --python Avatare/Skripte/avatar_glans_fix_v62.py -- --extract WORK
    .venv/bin/python Avatare/Skripte/avatar_glans_fix_v62.py --texture WORK
    blender -b --factory-startup --disable-autoexec --python-exit-code 1 \
        --python Avatare/Skripte/avatar_glans_fix_v62.py -- --apply WORK
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))

AVATARS = (
    "mateo_busch", "matthias_schweighoefer", "johnny_schwarz", "ian_francis",
    "jannik_schumann", "colten_derozen", "mark_phillips", "anton_drieger",
)
NEAR_THRESHOLD = 0.010  # metres: cards within 1 cm of penile/glans geometry are removed
ISLAND_ROI = (1015, 3195, 1530, 3720)
# Ellipses covering residual painted hair tufts on the Nude penile island (cx, cy, rx, ry).
NUDE_TUFT_ELLIPSES = {
    "jannik_schumann": [(1410, 3230, 72, 50), (1410, 3675, 72, 46)],
    "anton_drieger": [(1468, 3282, 70, 58), (1076, 3524, 70, 62)],
}


def _master_path(avatar: str) -> Path:
    if avatar == "mark_phillips":
        return ROOT / "Avatare" / "Mark_Phillips" / "Modell" / "mark_phillips_basis.blend"
    return ROOT / "Avatare" / "Master" / f"{avatar}.blend"


def _safe_name(avatar: str) -> str:
    return {
        "mateo_busch": "MateoBusch", "matthias_schweighoefer": "MatthiasSchweighofer",
        "johnny_schwarz": "JohnnySchwarz", "ian_francis": "IanFrancis",
        "jannik_schumann": "JannikSchumann", "colten_derozen": "ColtenDeRozen",
        "mark_phillips": "MarkPhillips", "anton_drieger": "AntonDrieger",
    }[avatar]


# ---------------------------------------------------------------------------
# Blender extraction of current Nude atlases (Jannik/Anton)
# ---------------------------------------------------------------------------
def extract(work_dir: Path):
    import bpy

    work_dir = Path(work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    for av in ("jannik_schumann", "anton_drieger"):
        bpy.ops.wm.open_mainfile(filepath=str(_master_path(av)), load_ui=False, use_scripts=False)
        img = None
        for im in bpy.data.images:
            n = im.name.lower()
            if "nude" in n and "diffuse" in n and "normal" not in n and "specular" not in n:
                img = im
                break
        if img is None:
            raise RuntimeError(f"Nude-Bild fehlt: {av}")
        raw = img.packed_file.data if img.packed_file else b""
        out = work_dir / f"{av}_nude_current.png"
        if raw[:8] == b"\x89PNG\r\n\x1a\n":
            out.write_bytes(raw)
        else:
            img.filepath_raw = str(out)
            img.file_format = "PNG"
            img.save()
        print("EXTRACT", av, img.name, tuple(img.size), out.stat().st_size, flush=True)


# ---------------------------------------------------------------------------
# Texture cleaning (venv: Pillow + OpenCV + NumPy)
# ---------------------------------------------------------------------------
def _clean_tuft_ellipses(img, ellipses):
    import cv2
    import numpy as np

    out = img.copy()
    for cx, cy, rx, ry in ellipses:
        pad = 70
        x0, y0 = max(0, cx - rx - pad), max(0, cy - ry - pad)
        x1, y1 = min(out.shape[1], cx + rx + pad), min(out.shape[0], cy + ry + pad)
        crop = out[y0:y1, x0:x1, :3].astype(np.float32)
        h, w = crop.shape[:2]
        yy, xx = np.mgrid[0:h, 0:w]
        ellipse = (((xx - (cx - x0)) / rx) ** 2 + ((yy - (cy - y0)) / ry) ** 2) <= 1.0
        # Only skin pixels (non-black atlas background) are filled.
        skin = crop.max(2) > 24
        clean = (~ellipse) & skin
        if clean.sum() < 200:
            continue
        gray = cv2.cvtColor(crop.astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32)
        clean &= gray > np.percentile(gray[clean], 35)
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
                if keep.sum() < 150:
                    break
            target[..., c] = np.tensordot(feats(xn, yn), coef, axes=([-1], [0]))
        target = np.clip(target, 0, 255)
        # Fine, low-amplitude skin grain (no tiled donor patches/patterns).
        rng = np.random.RandomState(17 + int(cx) + int(cy))
        noise = cv2.GaussianBlur(rng.normal(0, 1.4, (h, w)).astype(np.float32), (0, 0), 0.7)
        grain = np.repeat(noise[..., None], 3, axis=2)
        fill = np.clip(target + grain, 0, 255)
        mask = cv2.GaussianBlur((ellipse & skin).astype(np.float32), (0, 0), 9.0)
        mask *= skin.astype(np.float32)
        mask = mask[..., None]
        new_crop = np.clip(crop * (1 - mask) + fill * mask, 0, 255).astype(np.uint8)
        new_crop[~skin] = crop[~skin].astype(np.uint8)
        out[y0:y1, x0:x1, :3] = new_crop
    return out


def texture(work_dir: Path):
    import numpy as np
    from PIL import Image

    work_dir = Path(work_dir)
    report = {}
    for av, ellipses in NUDE_TUFT_ELLIPSES.items():
        src = work_dir / f"{av}_nude_current.png"
        if not src.is_file():
            raise FileNotFoundError(src)
        im = np.asarray(Image.open(src).convert("RGBA")).copy()
        im = _clean_tuft_ellipses(im, ellipses)
        out = work_dir / f"{av}_nude_v62.png"
        Image.fromarray(im, "RGBA").save(out)
        report[av] = str(out)
        print("CLEANED_GLANS", av, out, flush=True)
    (work_dir / "texture_v62.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")


# ---------------------------------------------------------------------------
# Blender apply: trim 3D cards, replace atlases, save masters, export GLBs
# ---------------------------------------------------------------------------
def _penile_vertices(arm):
    import bpy
    from avatar_outfits import select_outfit
    from mathutils import Vector

    pts = []
    for slot in ("basis", "nude"):
        select_outfit(arm, slot)
        bpy.context.view_layer.update()
        vis = [o for o in bpy.context.scene.objects if o.type == "MESH"
               and any(m.type == "ARMATURE" for m in o.modifiers)
               and not o.get("avatar_hair_variant") and not o.get("avatar_leg_hair_variant")
               and not o.hide_render and not o.hide_viewport][0]
        me = vis.data
        uv = me.uv_layers[0].data
        mw = vis.matrix_world
        for p in me.polygons:
            mat = me.materials[p.material_index] if p.material_index < len(me.materials) else None
            is_pen = bool(mat and "penis" in mat.name.lower())
            if not is_pen:
                us = [uv[li].uv[0] for li in p.loop_indices]
                vs = [uv[li].uv[1] for li in p.loop_indices]
                uc, vc = sum(us) / len(us), sum(vs) / len(vs)
                c = mw @ p.center
                is_pen = (0.45 < uc < 0.80 and 0.04 < vc < 0.27
                          and abs(c.x) < 0.10 and c.y < 0.08 and 0.68 < c.z < 1.06)
            if is_pen:
                for vi in p.vertices:
                    pts.append(mw @ me.vertices[vi].co)
    uniq = []
    seen = set()
    for p in pts:
        k = (round(p.x, 4), round(p.y, 4), round(p.z, 4))
        if k not in seen:
            seen.add(k)
            uniq.append(p)
    return uniq


def _trim_cards(avatar: str):
    import bmesh
    import bpy
    from mathutils import kdtree

    body, arm = __import__("avatar_rig").rest_pair(bpy.context.scene)
    pen = _penile_vertices(arm)
    kd = kdtree.KDTree(len(pen))
    for i, p in enumerate(pen):
        kd.insert(p, i)
    kd.balance()
    removed = {}
    for obj in list(bpy.context.scene.objects):
        if obj.type != "MESH" or not obj.get("avatar_leg_hair_variant"):
            continue
        slot = obj.get("avatar_leg_hair_variant")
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
            penis_weighted = any(("Penis" in g or "Testicle" in g) for g in groups)
            min_dist = min(kd.find(coords[i])[2] for i in vs)
            if penis_weighted or min_dist < NEAR_THRESHOLD:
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
        removed[slot] = removed.get(slot, 0) + len(kill)
        print("TRIM_CARDS", avatar, obj.name, slot, "removed_verts", len(kill), flush=True)
    return removed


def _find_nude_image():
    import bpy
    for img in bpy.data.images:
        n = img.name.lower()
        if "nude" in n and "diffuse" in n and "normal" not in n and "specular" not in n:
            return img
    raise RuntimeError("Nude-Bild fehlt")


def _replace_image(old, new_path: Path):
    import bpy
    old_name = old.name
    new = bpy.data.images.load(str(new_path))
    new.colorspace_settings.name = "sRGB"
    new.name = old_name + "_v62"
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


def apply(work_dir: Path, only: list[str] | None = None):
    import bpy
    from avatar_registry import AVATARS as REG_AVATARS
    from avatar_rig import rest_pair
    import export_avatar3d_glb as exporter

    work_dir = Path(work_dir)
    summary = {}
    for av in (only or AVATARS):
        master = _master_path(av)
        bpy.ops.wm.open_mainfile(filepath=str(master), load_ui=False, use_scripts=False)
        rest_pair(bpy.context.scene)
        atlas = work_dir / f"{av}_nude_v62.png"
        atlas_changed = False
        if atlas.is_file():
            old = _find_nude_image()
            _replace_image(old, atlas)
            atlas_changed = True
        removed = _trim_cards(av)
        bpy.ops.wm.save_mainfile(filepath=str(master))
        REG_AVATARS[av] = (REG_AVATARS[av][0], master)
        exporter.AVATARS[av] = REG_AVATARS[av]
        slots = list(removed.keys())
        if atlas_changed and "nude" not in slots:
            slots.append("nude")
        # Keep a stable export order.
        slots = [s for s in ("basis", "nude", "alltag", "sport") if s in slots]
        for slot in slots:
            exporter.export_one(av, slot)
            print("EXPORTED", av, slot, flush=True)
        summary[av] = {"removed": removed, "atlas_changed": atlas_changed, "exported": slots}
        print("SAVED_MASTER", av, summary[av], flush=True)
    (work_dir / "apply_v62.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--extract", metavar="WORK_DIR")
    ap.add_argument("--texture", metavar="WORK_DIR")
    ap.add_argument("--apply", metavar="WORK_DIR")
    ap.add_argument("--only", nargs="*", default=None)
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    args = ap.parse_args(argv)
    if args.extract:
        extract(Path(args.extract))
    elif args.texture:
        texture(Path(args.texture))
    elif args.apply:
        apply(Path(args.apply), args.only)
    else:
        ap.error("Bitte --extract, --texture oder --apply angeben")


if __name__ == "__main__":
    main()

"""v54: rebuild Mark's alltag shorts waistband (texture + geometry + skin weights).

The v52 shorts shell ended below the torso shell and its upper UV rows were
painted skin-coloured, so the torso edge was visible as a hard skin/fabric cut.
This script restores the lavender shorts fabric, paints a curved ribbed elastic
waistband with a soft contact shadow, raises the shorts top ring onto the torso
rim, tucks the hidden torso part inside the shorts and copies matching skin
weights across the seam (including all shape-key blocks).

Run inside Blender against a master copy:

    Blender -b --factory-startup --disable-autoexec --python-exit-code 1 \
      --python Avatare/Skripte/avatar_mark_waist.py -- \
      --master /path/to/mark_phillips_basis.blend \
      --fabric-png /path/to/pre_v52_alltag_diffuse.png \
      --texture-out /path/to/alltag_v54.png
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from PIL import Image
from scipy.ndimage import median_filter, uniform_filter1d

sys.path.insert(0, str(Path(__file__).resolve().parent))
from avatar_outfits import select_outfit
from avatar_rig import rest_pair


def rebuild_texture(master: Path, fabric_png: Path, out_png: Path) -> None:
    """Extract the current atlas, restore the shorts top and paint the waistband."""
    # Extract current packed alltag diffuse from the master via a temporary save.
    img = bpy.data.images.get("MarkPhillips_alltag_diffuse.png")
    if img is None:
        raise SystemExit("MarkPhillips_alltag_diffuse.png fehlt im Master")
    tmp_cur = out_png.with_suffix(".current.png")
    img.filepath_raw = str(tmp_cur)
    img.file_format = "PNG"
    img.save()
    cur = np.array(Image.open(tmp_cur).convert("RGBA")).astype(np.float32)
    orig = np.array(Image.open(fabric_png).convert("RGBA")).astype(np.float32)
    if cur.shape != orig.shape:
        raise SystemExit(f"Texturgröße weicht ab: {cur.shape} vs {orig.shape}")
    W, H = img.size
    x0, x1 = 0, 1024
    xs = np.arange(x0, x1)
    # v52 waistline curve: first lavender fabric row per column, smoothed.
    curve = np.zeros(x1 - x0)
    for x in range(x0, x1):
        col = cur[2740:2900, x, :3].astype(int)
        rows = np.where((col[:, 2] > col[:, 1] + 3) & (col[:, 0] > col[:, 1] + 1))[0]
        curve[x - x0] = (2740 + rows[0]) if len(rows) else 2802
    curve = uniform_filter1d(median_filter(curve, size=15, mode="nearest"), 11, mode="nearest")
    for x in range(x0, x1):
        top = int(round(curve[x - x0]))
        cur[top:2892, x] = orig[top:2892, x]
    # Ribbed elastic waistband follows the curved boundary.
    base = orig[2810:2860, x0:x1, :3].mean(axis=0)
    base_s = np.stack([uniform_filter1d(base[:, k], 9) for k in range(3)], axis=1)
    rib = 1.0 + 0.055 * np.sin(xs * 2 * np.pi / 7.0) + 0.015 * np.sin(xs * 2 * np.pi / 3.1 + 0.7)
    rib = uniform_filter1d(rib, 2)
    for xi, x in enumerate(range(x0, x1)):
        top = int(round(curve[xi]))
        for d in range(72):
            y = top + d
            if y < 0 or y >= H:
                continue
            if d < 4:
                shade = 1.06 - 0.02 * d
            elif d < 9:
                shade = 0.94 + 0.025 * (d - 4)
            elif d < 54:
                shade = 1.0 + 0.015 * np.sin(d * 0.18)
            elif d < 60:
                shade = 0.91 + 0.015 * (d - 54)
            elif d < 66:
                shade = 0.96 + 0.008 * (d - 60)
            else:
                shade = 1.0
            row = np.clip(base_s[xi] * rib[xi] * shade, 0, 255)
            if d > 54:
                w = max(0.0, min(1.0, (d - 54) / 12.0))
                row = row * (1 - w) + orig[y, x, :3] * w
            cur[y, x, :3] = row
    # Soft contact shadow on torso skin just above the waistband (skin texels only).
    for xi, x in enumerate(range(x0, x1)):
        top = int(round(curve[xi]))
        y0 = max(0, top - 150)
        for y in range(y0, top):
            d = (y - y0) / max(1, (top - y0))
            strength = 0.16 * (d ** 1.5)
            row = cur[y, x, :3]
            if row[0] > row[1] * 1.15 and row[1] > row[2] * 1.05 and row[0] > 90:
                cur[y, x, :3] = row * np.array([1 - 0.55 * strength, 1 - 0.72 * strength, 1 - 0.80 * strength])
    out = Image.fromarray(np.clip(cur, 0, 255).astype(np.uint8), "RGBA")
    out.save(out_png)
    tmp_cur.unlink(missing_ok=True)


def fix_geometry(body) -> None:
    """Raise the shorts top ring and tuck the torso under it with shared weights."""
    me = body.data
    uv = me.uv_layers[0].data
    old_co = {i: v.co.copy() for i, v in enumerate(me.vertices)}
    vuv = {}
    for poly in me.polygons:
        for li in poly.loop_indices:
            vuv.setdefault(me.loops[li].vertex_index, []).append(tuple(uv[li].uv))
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    seen = set()
    comps = []
    for v in bm.verts:
        if v.index in seen:
            continue
        stack = [v]
        comp = []
        seen.add(v.index)
        while stack:
            u = stack.pop()
            comp.append(u.index)
            for e in u.link_edges:
                w = e.other_vert(u)
                if w.index not in seen:
                    seen.add(w.index)
                    stack.append(w)
        comps.append(comp)
    bm.free()
    torso, shorts = [], []
    for c in comps:
        if len(c) < 20:
            continue
        z = [me.vertices[i].co.z for i in c]
        vs = [vuv.get(i, [(0, 0)])[0][1] for i in c]
        if 1.00 <= min(z) <= 1.08 and max(z) > 1.5 and min(vs) >= 0.321:
            torso += c
        if min(z) < 0.9 and 1.05 <= max(z) <= 1.12 and 0.24 <= max(vs) <= 0.319:
            shorts += c
    print("MARK_WAIST torso", len(torso), "shorts", len(shorts))

    def ang_of(v):
        return math.atan2(v.co.y, v.co.x)

    def angdiff(a, b):
        return abs((a - b + math.pi) % (2 * math.pi) - math.pi)

    def ztop(a):
        return 1.098 + 0.010 * max(0.0, math.sin(a)) - 0.024 * (max(0.0, -math.sin(a)) ** 1.3)

    torso_data = []
    for i in torso:
        co = me.vertices[i].co.copy()
        torso_data.append((i, ang_of(me.vertices[i]), co.z, math.hypot(co.x, co.y)))
    top = [i for i in shorts if vuv.get(i, [(0, 0)])[0][1] >= 0.3175]
    top_src = {}
    for i in top:
        co = me.vertices[i].co
        a = ang_of(me.vertices[i])
        zt = ztop(a)
        best = min(torso_data, key=lambda t: (0.13 * angdiff(a, t[1])) ** 2 + (t[2] - zt) ** 2)
        top_src[i] = (best[0], zt, best[3] + 0.0022)
    for i, (src, zt, rt) in top_src.items():
        co = me.vertices[i].co
        a = ang_of(me.vertices[i])
        co.x = math.cos(a) * rt
        co.y = math.sin(a) * rt
        co.z = zt

    def smooth(lo, hi, x):
        t = max(0.0, min(1.0, (x - lo) / (hi - lo)))
        return t * t * (3 - 2 * t)

    for i in torso:
        co = me.vertices[i].co
        a = ang_of(me.vertices[i])
        below = ztop(a) - co.z
        if below > 0:
            f = 1.0 - 0.14 * smooth(0.0, 0.018, below)
            co.x *= f
            co.y *= f

    def getw(i):
        v = me.vertices[i]
        return {body.vertex_groups[g.group].name: g.weight for g in v.groups if g.weight > 0.0005}

    def setw(i, wd):
        for g in body.vertex_groups:
            g.remove([i])
        for name, w in wd.items():
            body.vertex_groups[name].add([i], w, "REPLACE")

    for i, (src, zt, rt) in top_src.items():
        setw(i, getw(src))
    shorts_data = [(i, ang_of(me.vertices[i]), me.vertices[i].co.z) for i in shorts]
    for i in torso:
        co = me.vertices[i].co
        a = ang_of(me.vertices[i])
        if co.z < ztop(a) - 0.001:
            best = min(shorts_data, key=lambda t: (0.13 * angdiff(a, t[1])) ** 2 + (t[2] - co.z) ** 2)
            setw(i, getw(best[0]))
    if me.shape_keys:
        for i in range(len(me.vertices)):
            d = me.vertices[i].co - old_co[i]
            if abs(d.x) > 1e-9 or abs(d.y) > 1e-9 or abs(d.z) > 1e-9:
                for kb in me.shape_keys.key_blocks:
                    kb.data[i].co = kb.data[i].co + d
    me.update()


def main() -> int:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--master", type=Path, required=True)
    ap.add_argument("--fabric-png", type=Path, required=True)
    ap.add_argument("--texture-out", type=Path, required=True)
    args = ap.parse_args(argv)
    bpy.ops.wm.open_mainfile(filepath=str(args.master), load_ui=False, use_scripts=False)
    rebuild_texture(args.master, args.fabric_png, args.texture_out)
    img = bpy.data.images.get("MarkPhillips_alltag_diffuse.png")
    if img.packed_file is not None:
        img.unpack(method="REMOVE")
    img.filepath = str(args.texture_out)
    img.source = "FILE"
    img.reload()
    img.pack()
    _body, arm = rest_pair(bpy.context.scene)
    select_outfit(arm, "alltag")
    bpy.context.view_layer.update()
    body = next(o for o in arm.children if o.get("visible_outfit_variant") == "alltag")
    fix_geometry(body)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(args.master), check_existing=False)
    print("MARK_WAIST_SAVED", args.master)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

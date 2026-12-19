"""Attach Jannik Schümann's anatomical mesh seamlessly to Matthias Schweighöfer.

Two modes in one reproducible helper:

* Texture mode (project venv; Pillow + NumPy)::

      .venv/bin/python Avatare/Skripte/avatar_matthias_penis.py --texture \
          --jannik-texture /tmp/hair/jannik_schumann_nude.png \
          --matthias-texture /tmp/hair/matthias_schweighoefer_nude.png \
          --out-png /tmp/hair/matthias_penis_diffuse.png \
          --out-meta /tmp/hair/matthias_penis_uv.json

  Crops the Jannik texture UV island used by the Penis-weighted vertices and
  tint-gains it against Matthias' current skin medians.

* Blender mode (default): loads the original Jannik Nude geometry (vertices
  with Penis weight sum > 0.20), adds the eight missing ``b__Penis_*`` helper
  bones to the 165-joint Matthias rig in the same hierarchy, copies the skin
  weights, remaps UVs into the cropped texture and appends a second material +
  faces to the existing Matthias Nude variant. The edit is skipped when the
  helper bone already exists per target object. The Nude variant and the
  preserved base body (`Basis`/Original) each receive the same penile mesh,
  weights and material. No second model/master is created.

Example::

    Blender -b --factory-startup --disable-autoexec --python-exit-code 1 \
        --python Avatare/Skripte/avatar_matthias_penis.py -- \
        --penis-png /tmp/hair/matthias_penis_diffuse.png \
        --meta /tmp/hair/matthias_penis_uv.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))

BONE_NAMES = [
    "b__Penis_Testicles", "b__Penis_L_Testicle", "b__Penis_R_Testicle",
    "b__Penis_Base", "b__Penis_Base01", "b__Penis_Mid", "b__Penis_Mid01", "b__Penis_Tip",
]
UV_BOX = {"u0": 0.10, "v0": 0.08, "u1": 0.75, "v1": 0.31}
WEIGHT_THRESHOLD = 0.20


def build_texture(args):
    import numpy as np
    from PIL import Image

    for path in (args.jannik_texture, args.matthias_texture):
        if path is None or not path.is_file():
            raise SystemExit(f"Textur fehlt: {path}")
    j = np.array(Image.open(args.jannik_texture).convert("RGBA"))
    m = np.array(Image.open(args.matthias_texture).convert("RGBA"))

    def med_skin(a):
        rgb = a[..., :3]
        alpha = a[..., 3]
        sel = ((alpha > 200) & (rgb[..., 0] > 70)
               & ((rgb[..., 0].astype(int) - rgb[..., 1]) >= 8)
               & ((rgb[..., 1].astype(int) - rgb[..., 2]) >= 2))
        return np.median(rgb[sel], axis=0)

    jm, mm = med_skin(j), med_skin(m)
    gain = np.clip(mm / np.maximum(jm, 1), 0.7, 2.2)
    h, w = j.shape[:2]
    x0, x1 = int(UV_BOX["u0"] * w), int(UV_BOX["u1"] * w)
    y0, y1 = int((1 - UV_BOX["v1"]) * h), int((1 - UV_BOX["v0"]) * h)
    crop = j[y0:y1, x0:x1].astype(np.float32)
    crop[..., :3] = np.clip(crop[..., :3] * gain[None, None, :], 0, 255)
    out = Image.fromarray(crop.astype(np.uint8), "RGBA")
    args.out_png.parent.mkdir(parents=True, exist_ok=True)
    out.save(args.out_png)
    meta = dict(UV_BOX)
    meta["gain"] = [float(v) for v in gain]
    args.out_meta.parent.mkdir(parents=True, exist_ok=True)
    args.out_meta.write_text(json.dumps(meta, indent=1), encoding="utf-8")
    print("MATTHIAS_PENIS_TEXTURE", out.size, "gain", gain.tolist(), flush=True)


def _extract_nude_source(jobj):
    """Existing Jannik Nude penile geometry with its anatomical joint weights."""
    import numpy as np
    jme = jobj.data
    jnames = [g.name for g in jobj.vertex_groups]
    pidx = {jobj.vertex_groups[n].index for n in jnames if "Penis" in n}
    pweight = np.array([sum(g.weight for g in v.groups if g.group in pidx) for v in jme.vertices])
    sel_polys = [p for p in jme.polygons if all(pweight[v] > WEIGHT_THRESHOLD for v in p.vertices)]
    if not sel_polys:
        raise RuntimeError("Jannik Nude: keine Penis-gewichteten Polygone gefunden")
    return _source_arrays(jobj, jnames, sel_polys, None)


def _extract_basis_source(jobj):
    """Jannik's original base-model penile island (Pelvis-weighted, no helper bones).

    The base body has no Penis_* helper groups; its original genital island is a
    separate, connected mesh component. Detect it from geometry instead of
    relying on vertex-group names so the copied mesh matches Jannik's basis exactly.
    """
    jme = jobj.data
    n = len(jme.vertices)
    parent = list(range(n))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for edge in jme.edges:
        ra, rb = find(edge.vertices[0]), find(edge.vertices[1])
        if ra != rb:
            parent[rb] = ra
    from collections import defaultdict
    comps = defaultdict(list)
    for i in range(n):
        comps[find(i)].append(i)
    matches = []
    for root, verts in comps.items():
        coords = [jme.vertices[i].co for i in verts]
        xs = [c.x for c in coords]
        ys = [c.y for c in coords]
        zs = [c.z for c in coords]
        if (len(verts) >= 1500 and max(xs) - min(xs) < 0.11
                and max(ys) <= -0.04 and min(ys) < -0.08
                and 0.70 < min(zs) < 0.82 and max(zs) < 1.01):
            matches.append(verts)
    if len(matches) != 1:
        raise RuntimeError(f"Jannik Basis: Penis-Insel nicht eindeutig gefunden ({len(matches)})")
    vset = set(matches[0])
    sel_polys = [p for p in jme.polygons if all(v in vset for v in p.vertices)]
    if len(sel_polys) < 1000:
        raise RuntimeError("Jannik Basis: Penis-Insel ohne Polygone")
    jnames = [g.name for g in jobj.vertex_groups]
    return _source_arrays(jobj, jnames, sel_polys, vset)


def _source_arrays(jobj, jnames, sel_polys, allowed_verts):
    jme = jobj.data
    used = sorted({v for p in sel_polys for v in p.vertices})
    vmap = {v: i for i, v in enumerate(used)}
    verts = [tuple(jme.vertices[v].co) for v in used]
    face_idx = [[vmap[v] for v in p.vertices] for p in sel_polys]
    uvlayer = jme.uv_layers[0]
    u0, v0, u1, v1 = UV_BOX["u0"], UV_BOX["v0"], UV_BOX["u1"], UV_BOX["v1"]
    face_uvs = [[((uvlayer.data[li].uv[0] - u0) / (u1 - u0),
                  (uvlayer.data[li].uv[1] - v0) / (v1 - v0))
                 for li in p.loop_indices] for p in sel_polys]
    weights = [[(jnames[g.group], g.weight) for g in jme.vertices[v].groups if g.weight > 1e-6]
               for v in used]
    return {"verts": verts, "faces": face_idx, "uvs": face_uvs, "weights": weights}


def _remove_penis_geometry(obj, mat_name):
    """Remove a previously appended penile island/material faces before reattaching."""
    import bmesh
    mme = obj.data
    mat_names = [m.name for m in mme.materials if m]
    if mat_name not in mat_names:
        return
    index = mat_names.index(mat_name)
    bm = bmesh.new()
    bm.from_mesh(mme)
    bm.faces.ensure_lookup_table()
    faces = [f for f in bm.faces if f.material_index == index]
    if faces:
        bmesh.ops.delete(bm, geom=faces, context="FACES")
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bm.to_mesh(mme)
    bm.free()
    mme.update()


def apply_to_master(args):
    import bmesh
    import bpy
    from mathutils import Vector

    from avatar_registry import AVATARS
    from avatar_rig import rest_pair

    if args.meta is not None and not args.meta.is_file():
        raise SystemExit(f"UV-Meta fehlt: {args.meta}")

    _jl, jp = AVATARS["jannik_schumann"]
    bpy.ops.wm.open_mainfile(filepath=str(jp), load_ui=False, use_scripts=False)
    _jbody, jarm = rest_pair(bpy.context.scene)
    jarm_world = jarm.matrix_world.copy()
    jvar = {o.get("visible_outfit_variant"): o for o in jarm.children
            if o.type == "MESH" and o.get("visible_outfit_variant") is not None}
    jbase = _jbody
    if jbase is None or "nude" not in jvar:
        raise RuntimeError("Jannik Basis/Nude Mesh nicht gefunden")
    sources = {
        "nude": _extract_nude_source(jvar["nude"]),
        "basis": _extract_basis_source(jbase),
    }
    jbones = {}
    for bn in BONE_NAMES:
        b = jarm.data.bones[bn]
        jbones[bn] = {"head": b.head_local.copy(), "tail": b.tail_local.copy(),
                      "parent": b.parent.name if b.parent else None,
                      "zaxis": (b.matrix_local.to_3x3() @ Vector((0, 0, 1)))}

    _ml, mp = AVATARS["matthias_schweighoefer"]
    master = args.master if args.master is not None else mp
    bpy.ops.wm.open_mainfile(filepath=str(master), load_ui=False, use_scripts=False)
    mbase, marm = rest_pair(bpy.context.scene)
    mvar = {o.get("visible_outfit_variant"): o for o in marm.children
            if o.type == "MESH" and o.get("visible_outfit_variant")}
    nude_obj = mvar["nude"]
    base_obj = mbase if (mbase is not None and mbase.get("visible_outfit_variant") is None
                         and mbase.type == "MESH") else None
    if base_obj is None:
        raise RuntimeError("Matthias base body mesh not found")
    expected_tags = {"nude": "jannik_v1", "basis": "jannik_basis_v1"}
    targets = [("nude", nude_obj), ("basis", base_obj)]
    pending = []
    for slot, obj in targets:
        current = obj.get("matthias_penis")
        if current == expected_tags[slot]:
            continue
        if current in ("jannik_v1", "jannik_basis_v1", "jannik_nude_v1"):
            _remove_penis_geometry(obj, "MatthiasSchweighofer_penis")
        pending.append((slot, obj))
    if not pending:
        print("MATTHIAS_PENIS_SKIP already attached (nude + basis)", flush=True)
        return

    missing = [bn for bn in BONE_NAMES if bn not in marm.data.bones]
    if missing:
        bpy.context.view_layer.objects.active = marm
        marm.select_set(True)
        bpy.ops.object.mode_set(mode="EDIT")
        ebs = marm.data.edit_bones
        rel = marm.matrix_world.inverted() @ jarm_world
        rel3 = rel.to_3x3()
        for bn in BONE_NAMES:
            eb = ebs.new(bn)
            jb = jbones[bn]
            eb.head = rel @ jb["head"]
            eb.tail = rel @ jb["tail"]
            eb.align_roll(rel3 @ jb["zaxis"])
        for bn in BONE_NAMES:
            eb = ebs[bn]
            pn = jbones[bn]["parent"]
            if pn and pn in ebs:
                eb.parent = ebs[pn]
            eb.use_connect = False
        bpy.ops.object.mode_set(mode="OBJECT")

    mat_new = bpy.data.materials.get("MatthiasSchweighofer_penis")
    if mat_new is None:
        if args.penis_png is None or not args.penis_png.is_file():
            raise SystemExit(f"Penis-Textur fehlt für neues Material: {args.penis_png}")
        img_new = bpy.data.images.load(str(args.penis_png), check_existing=False)
        img_new.name = "MatthiasSchweighofer_penis_diffuse.png"
        img_new.pack()
        mat_new = bpy.data.materials.new("MatthiasSchweighofer_penis")
        mat_new.use_nodes = True
        nt = mat_new.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img_new
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        bsdf.inputs["Roughness"].default_value = 0.8
        bsdf.inputs["Metallic"].default_value = 0.0
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = 0.3

    for slot, mobj in pending:
        src = sources[slot]
        verts, face_idx, face_uvs, jweights = src["verts"], src["faces"], src["uvs"], src["weights"]
        all_groups = sorted({n for ws in jweights for n, _ in ws})
        mme = mobj.data
        mat_names = [m.name for m in mme.materials if m]
        if mat_new.name in mat_names:
            mat_index = mat_names.index(mat_new.name)
        else:
            mme.materials.append(mat_new)
            mat_index = len(mme.materials) - 1
        for n in all_groups:
            if n not in mobj.vertex_groups:
                mobj.vertex_groups.new(name=n)
        gidx = {n: mobj.vertex_groups[n].index for n in all_groups}
        bm = bmesh.new()
        bm.from_mesh(mme)
        dv = bm.verts.layers.deform.verify()
        uvl = bm.loops.layers.uv.verify()
        bm.verts.ensure_lookup_table()
        bm.faces.ensure_lookup_table()
        new_verts = [bm.verts.new(pos) for pos in verts]
        bm.verts.index_update()
        for i, v in enumerate(new_verts):
            for bn, weight in jweights[i]:
                if bn in gidx:
                    v[dv][gidx[bn]] = weight
        added_faces = 0
        for fi, fidx in enumerate(face_idx):
            try:
                f = bm.faces.new([new_verts[k] for k in fidx])
            except ValueError:
                continue
            f.material_index = mat_index
            f.smooth = True
            for li, loop in enumerate(f.loops):
                if li < len(face_uvs[fi]):
                    loop[uvl].uv = face_uvs[fi][li]
            added_faces += 1
        bm.to_mesh(mme)
        bm.free()
        mme.update()
        mobj["matthias_penis"] = expected_tags[slot]
        print("MATTHIAS_PENIS_ADDED", slot, "source", slot, "verts_added", len(new_verts),
              "faces_added", added_faces, "mesh_verts", len(mme.vertices),
              "materials", [m.name for m in mme.materials], flush=True)

    marm["matthias_penis"] = "jannik_basis_v1+nude_v1"
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(master), check_existing=False)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--texture", action="store_true", help="texture crop/tint mode (venv)")
    ap.add_argument("--jannik-texture", type=Path, default=None)
    ap.add_argument("--matthias-texture", type=Path, default=None)
    ap.add_argument("--out-png", type=Path, default=None)
    ap.add_argument("--out-meta", type=Path, default=None)
    ap.add_argument("--penis-png", type=Path, default=None)
    ap.add_argument("--meta", type=Path, default=None)
    ap.add_argument("--master", type=Path, default=None, help="optional alternate master for Blender mode")
    args = ap.parse_args(argv)
    if args.texture:
        if args.out_png is None or args.out_meta is None:
            ap.error("--texture requires --out-png and --out-meta")
        build_texture(args)
        return
    try:
        import bpy  # noqa: F401
    except ImportError as exc:
        raise SystemExit("Blender-Modus erfordert Blender (bpy); Texturmodus: --texture") from exc
    apply_to_master(args)


if __name__ == "__main__":
    main()

"""v65 targeted avatar finish: Basis glans hair cleanup, Sport axilla hair on Basis+Nude,
and dorsal hand/foot hair on Jannik/Johnny Basis.

Stages (Blender for extract/apply, project venv for texture):
    blender -b --factory-startup --disable-autoexec --python-exit-code 1 \
        --python Avatare/Skripte/avatar_v65_finish.py -- --extract WORK
    .venv/bin/python Avatare/Skripte/avatar_v65_finish.py --texture WORK
    blender -b --factory-startup --disable-autoexec --python-exit-code 1 \
        --python Avatare/Skripte/avatar_v65_finish.py -- --apply WORK

Only the documented ROIs / AxillaHair meshes are changed; all other pixels and
geometry stay untouched.
"""
from __future__ import annotations

import argparse
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))

AVATARS = ("mark_phillips", "colten_derozen", "anton_drieger", "jannik_schumann",
           "ian_francis", "johnny_schwarz", "mateo_busch", "matthias_schweighoefer")
GLANS_AVATARS = ("jannik_schumann", "colten_derozen", "mateo_busch", "matthias_schweighoefer")
DORSAL_AVATARS = ("jannik_schumann", "johnny_schwarz")

# Basis glans UV pixel boxes (from the actual penile tip UV mapping).
GLANS_BOX = {
    "jannik_schumann": (1050, 3385, 1134, 3520),
    "colten_derozen": (1051, 3395, 1146, 3520),
    "mateo_busch": (1051, 3395, 1146, 3515),
    "matthias_schweighoefer": (845, 558, 928, 692),
}
DORSAL_ROIS = {"hand": (1040, 2860, 2048, 3190), "foot": (0, 3750, 1024, 4096)}
# Source variant for dorsal hair per avatar/region.
DORSAL_SOURCE = {
    "jannik_schumann": {"hand": "sport", "foot": "sport"},
    "johnny_schwarz": {"hand": "sport", "foot": "nude"},
}
# Material image names in the worktree masters.
IMAGES = {
    "jannik_schumann": {"basis": "JannikSchumann_diffuse", "sport": "JannikSchumann_sport_diffuse.png"},
    "colten_derozen": {"basis": "ColtenDeRozen_diffuse"},
    "mateo_busch": {"basis": "baseqa_Mateo_diffuse_fixed.png"},
    "matthias_schweighoefer": {"basis": "MatthiasSchweighofer_penis_diffuse.png"},
    "johnny_schwarz": {"basis": "JohnnySchwarz_diffuse", "sport": "JohnnySchwarz_sport_diffuse.png",
                       "nude": "JohnnySchwarz_nude_diffuse.png"},
}
PENIS_MATERIAL = "MatthiasSchweighofer_penis"
PENIS_BASIS_MATERIAL = "MatthiasSchweighofer_penis_basis_v65"


def master_path(avatar: str) -> Path:
    if avatar == "mark_phillips":
        return ROOT / "Avatare/Mark_Phillips/Modell/mark_phillips_basis.blend"
    return ROOT / "Avatare/Master" / f"{avatar}.blend"


def _find_image(name: str):
    import bpy
    for img in bpy.data.images:
        if img.name == name:
            return img
    raise RuntimeError(f"Bild fehlt: {name}")


def _packed_bytes(img) -> bytes:
    if img.packed_file and img.packed_file.data:
        return bytes(img.packed_file.data)
    buf = io.BytesIO()
    img.file_format = "PNG"
    img.save_render(buf)
    return buf.getvalue()


def _extract(work: Path) -> None:
    import bpy
    work = Path(work)
    (work / "in").mkdir(parents=True, exist_ok=True)
    report = {}
    for av in AVATARS:
        bpy.ops.wm.open_mainfile(filepath=str(master_path(av)), load_ui=False, use_scripts=False)
        report[av] = {}
        for variant in ("basis", "sport", "nude"):
            if variant not in IMAGES.get(av, {}):
                continue
            name = IMAGES[av][variant]
            try:
                img = _find_image(name)
            except RuntimeError:
                if variant != "basis":
                    continue
                raise
            raw = _packed_bytes(img)
            out = work / "in" / f"{av}_{variant}.png"
            out.write_bytes(raw)
            report[av][variant] = {"image": name, "file": out.name}
    (work / "extract.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print("EXTRACTED", sum(len(v) for v in report.values()), flush=True)


def _clean_glans(arr, box):
    import cv2
    import numpy as np
    out = arr.copy()
    x0, y0, x1, y1 = box
    roi = out[y0:y1, x0:x1, :3].astype(np.float32)
    g = cv2.cvtColor(roi.astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32)
    bg = cv2.medianBlur(g.astype(np.uint8), 21).astype(np.float32)
    dark = bg - g
    skin = roi.max(2) > 30
    col = np.where(skin, np.clip(dark, 0, None), 0).sum(0)
    peak = int(np.argmax(col))
    thr = col[peak] * 0.18
    l = r = peak
    while l > 0 and col[l - 1] > thr:
        l -= 1
    while r < len(col) - 1 and col[r + 1] > thr:
        r += 1
    l = max(2, l - 2)
    r = min(roi.shape[1] - 3, r + 2)
    rowdark = np.where(skin[:, l:r + 1], np.clip(dark[:, l:r + 1], 0, None), 0).sum(1)
    rows = np.where(rowdark > 2.0)[0]
    if len(rows) == 0:
        rows = np.array([0, roi.shape[0] - 1])
    ty0 = max(0, int(rows.min()) - 3)
    ty1 = min(roi.shape[0] - 1, int(rows.max()) + 3)
    left = roi[:, max(0, l - 1):l, :]
    right = roi[:, min(roi.shape[1] - 1, r + 1):r + 2, :]
    t = np.linspace(0, 1, r - l + 1)[None, :, None]
    fill = left * (1 - t) + right * t
    mask = np.zeros((roi.shape[0], r - l + 1), np.float32)
    feather = 4
    for yy in range(ty0, ty1 + 1):
        w = 1.0
        if yy - ty0 < feather:
            w = min(w, (yy - ty0 + 1) / (feather + 1))
        if ty1 - yy < feather:
            w = min(w, (ty1 - yy + 1) / (feather + 1))
        mask[yy, :] = w
    mask *= np.array([min(1, (i + 1) / 3, (r - l + 1 - i) / 3)
                      for i in range(r - l + 1)], np.float32)[None, :]
    rng = np.random.RandomState(65 + sum(map(ord, "glans")))
    noise = cv2.GaussianBlur(rng.normal(0, 1.3, roi.shape[:2]).astype(np.float32), (0, 0), 0.7)[
        :, l:r + 1, None].repeat(3, 2)
    fill = np.clip(fill + noise, 0, 255)
    m = mask[..., None]
    roi[:, l:r + 1, :] = roi[:, l:r + 1, :] * (1 - m) + fill * m
    out[y0:y1, x0:x1, :3] = np.clip(roi, 0, 255).astype(np.uint8)
    return out


def _transfer_dorsal(src_arr, tgt_arr, roi):
    import cv2
    import numpy as np
    out = tgt_arr.copy()
    x0, y0, x1, y1 = roi
    s = src_arr[y0:y1, x0:x1, :3]
    t = out[y0:y1, x0:x1, :3].astype(np.float32)
    sg = cv2.cvtColor(s, cv2.COLOR_RGB2GRAY).astype(np.float32)
    sbg = cv2.medianBlur(sg.astype(np.uint8), 15).astype(np.float32)
    dark = np.clip((sbg - sg) / np.maximum(sbg, 1), 0, 0.85)
    skin_s = s.max(2) > 24
    skin_t = tgt_arr[y0:y1, x0:x1, :3].max(2) > 24
    m = np.clip((dark - 0.03) / 0.10, 0, 1) * skin_s.astype(np.float32) * skin_t.astype(np.float32)
    ratio = np.clip(sg / np.maximum(sbg, 1), 0.35, 1.0)
    eff = (1 - m) + m * ratio
    out[y0:y1, x0:x1, :3] = np.clip(t * eff[..., None], 0, 255).astype(np.uint8)
    return out


def _texture(work: Path) -> None:
    import cv2
    import numpy as np
    from PIL import Image
    work = Path(work)
    out_dir = work / "out"
    out_dir.mkdir(parents=True, exist_ok=True)
    report = {}
    for av in AVATARS:
        files = {v: work / "in" / f"{av}_{v}.png" for v in ("basis", "sport", "nude")
                 if (work / "in" / f"{av}_{v}.png").is_file()}
        if not files:
            continue
        arrays = {v: np.asarray(Image.open(p).convert("RGBA")).copy() for v, p in files.items()}
        if av in GLANS_AVATARS:
            before = arrays["basis"].copy()
            arrays["basis"] = _clean_glans(arrays["basis"], GLANS_BOX[av])
            diff = np.any(arrays["basis"] != before, axis=2)
            ys, xs = np.where(diff)
            report[f"{av}:glans_basis"] = {
                "changed_pixels": int(diff.sum()),
                "bbox": [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())] if len(xs) else None,
            }
        if av in DORSAL_AVATARS:
            for region, src_slot in DORSAL_SOURCE[av].items():
                before = arrays["basis"].copy()
                arrays["basis"] = _transfer_dorsal(arrays[src_slot], arrays["basis"], DORSAL_ROIS[region])
                diff = np.any(arrays["basis"] != before, axis=2)
                report[f"{av}:dorsal_{region}"] = {
                    "source": src_slot, "changed_pixels": int(diff.sum()),
                }
        out = out_dir / f"{av}_basis.png"
        Image.fromarray(arrays["basis"], "RGBA").save(out)
        report[f"{av}:output"] = str(out.name)
    (work / "texture_v65.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print("TEXTURE_OK", json.dumps(report, ensure_ascii=False))


def _replace_image_nodes(old_img, new_img) -> int:
    users = 0
    for mat in __import__("bpy").data.materials:
        if not mat.use_nodes:
            continue
        for node in mat.node_tree.nodes:
            if node.type == "TEX_IMAGE" and node.image == old_img:
                node.image = new_img
                users += 1
    return users


def _replace_packed_image(old_img, png_path: Path, new_name: str | None = None):
    import bpy
    old_name = old_img.name
    new = bpy.data.images.load(str(png_path))
    new.colorspace_settings.name = old_img.colorspace_settings.name or "sRGB"
    new.name = new_name or (old_name + "_v65")
    new.pack()
    users = _replace_image_nodes(old_img, new)
    if not users:
        bpy.data.images.remove(new)
        raise RuntimeError(f"Kein Material nutzt {old_name}")
    bpy.data.images.remove(old_img)
    new.name = new_name or old_name
    return new


def _copy_axilla(sport, target) -> None:
    import bpy
    # Clear the target's own vertex groups before assigning the copied mesh so
    # the deform-weight layer of sport.data (group indices) stays intact.
    target.vertex_groups.clear()
    target.data = sport.data.copy()
    target.data.name = f"{target.name}_v65"
    for group in sport.vertex_groups:
        target.vertex_groups.new(name=group.name)
    target.parent = sport.parent
    target.matrix_parent_inverse = sport.matrix_parent_inverse.copy()
    target.matrix_world = sport.matrix_world.copy()
    for mod in target.modifiers:
        if mod.type == "ARMATURE":
            mod.object = next((m.object for m in sport.modifiers if m.type == "ARMATURE"), mod.object)


def _apply(work: Path) -> None:
    import bpy
    from avatar_outfits import select_outfit
    from avatar_rig import rest_pair
    work = Path(work)
    for av in AVATARS:
        bpy.ops.wm.open_mainfile(filepath=str(master_path(av)), load_ui=False, use_scripts=False)
        # --- Axilla hair: copy Sport mesh/weights to Basis and Nude -------------
        sport = next((o for o in bpy.context.scene.objects
                      if o.type == "MESH" and "AxillaHair_sport" in o.name), None)
        if sport is None:
            raise RuntimeError(f"Keine AxillaHair_sport bei {av}")
        for variant in ("basis", "nude"):
            target = next((o for o in bpy.context.scene.objects
                           if o.type == "MESH" and f"AxillaHair_{variant}" in o.name), None)
            if target is None:
                target = sport.copy()
                target.data = sport.data.copy()
                target.name = sport.name.replace("_sport", f"_{variant}")
                target["avatar_hair_variant"] = variant
                bpy.context.scene.collection.objects.link(target)
            _copy_axilla(sport, target)
            print("AXILLA", av, variant, "verts", len(target.data.vertices), flush=True)
        # --- Basis images: glans cleanup and Jannik/Johnny dorsal hair --------
        tex = work / "out" / f"{av}_basis.png"
        if av in GLANS_AVATARS or av in DORSAL_AVATARS:
            if not tex.is_file():
                raise FileNotFoundError(tex)
            if av == "matthias_schweighoefer":
                body_obj = bpy.data.objects.get("MatthiasSchweighofer_Body")
                if body_obj is None:
                    raise RuntimeError("Matthias Basis-Body fehlt")
                old_mat = bpy.data.materials.get(PENIS_MATERIAL)
                if old_mat is None:
                    raise RuntimeError("Matthias Penis-Material fehlt")
                old_img = _find_image(IMAGES[av]["basis"])
                new_mat = old_mat.copy()
                new_mat.name = PENIS_BASIS_MATERIAL
                new_img = bpy.data.images.load(str(tex))
                new_img.colorspace_settings.name = old_img.colorspace_settings.name or "sRGB"
                new_img.name = "matthias_penis_basis_v65"
                new_img.pack()
                replaced = 0
                for node in new_mat.node_tree.nodes:
                    if node.type == "TEX_IMAGE" and node.image == old_img:
                        node.image = new_img
                        replaced += 1
                if not replaced:
                    raise RuntimeError("Matthias Penis-Bildknoten nicht ersetzt")
                # Assign only on the Basis body object; Nude keeps the old material.
                for slot in body_obj.material_slots:
                    if slot.material == old_mat:
                        slot.link = "DATA"
                        slot.material = new_mat
                print("MATTHIAS_BASIS_PENIS_MAT", new_mat.name, new_img.name, flush=True)
            else:
                old_img = _find_image(IMAGES[av]["basis"])
                _replace_packed_image(old_img, tex)
                print("REPLACED", av, IMAGES[av]["basis"], flush=True)
        bpy.ops.wm.save_mainfile(filepath=str(master_path(av)))
        print("SAVED", av, flush=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--extract", metavar="WORK")
    ap.add_argument("--texture", metavar="WORK")
    ap.add_argument("--apply", metavar="WORK")
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    args = ap.parse_args(argv)
    if args.extract:
        _extract(Path(args.extract))
    elif args.texture:
        _texture(Path(args.texture))
    elif args.apply:
        _apply(Path(args.apply))
    else:
        ap.error("Bitte --extract, --texture oder --apply angeben")


if __name__ == "__main__":
    main()

"""Export runtime GLB files for the WebGL gallery from the unchanged Blender masters.

Run headless from the repository root (read-only for the masters; only the output
`assets/avatar3d/<avatar>_<outfit>.glb` is written; no model copies are created):

    blender -b --factory-startup --disable-autoexec --python-exit-code 1 \
        --python Avatare/Skripte/export_avatar3d_glb.py -- --avatar jannik_schumann --slot alltag

New Sims-4 outfits: import them first with `avatar_import_outfits.py --write`
(DAE slot files in `Outfits/<Slot>/`), then export the same slot under a new
outfit id, e.g. `--slot 4 --outfit-id winter --avatar all`.  The client catalog
(`GET /api/avatar/3d/catalog`) and `outfits_by_avatar` pick the GLB up
automatically; the protected private mode still gates `nude`.
"""
from __future__ import annotations

import argparse
import sys
import json
import struct
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from avatar_outfits import available_outfits, select_outfit
from avatar_registry import AVATARS
from avatar_rig import rest_pair

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "assets" / "avatar3d"
# Map internal slots to the runtime outfit ids used by the client and API.
DEFAULT_OUTFIT_IDS = {"basis": "basis", "alltag": "alltag", "sport": "sport", "nude": "nude"}


def finalize_matte_glb(path: Path) -> None:
    """Remove the legacy dark specular/roughness atlas from the exported GLB.

    Sims-4 masters map a dark specular image inversely to skin roughness. The
    glTF exporter writes that atlas into metallicRoughnessTexture; its near-zero
    values become mirror-like highlights in WebGL. A matte skin/outfit response
    is written directly to the material factors (metallic 0, roughness 0.8) so
    every client gets natural skin without relying on a local override.
    """
    raw = path.read_bytes()
    magic, version, _length = struct.unpack_from("<III", raw, 0)
    if magic != 0x46546C67 or version != 2:
        raise ValueError(f"Ungültige GLB-Datei: {path}")
    offset = 12
    doc = binary = None
    while offset < len(raw):
        clen, ctype = struct.unpack_from("<II", raw, offset)
        offset += 8
        chunk = raw[offset:offset + clen]
        offset += clen
        if ctype == 0x4E4F534A:
            doc = json.loads(chunk.decode("utf-8"))
        elif ctype == 0x004E4942:
            binary = chunk
    if doc is None or binary is None:
        raise ValueError(f"GLB ohne JSON/BIN: {path}")
    for material in doc.get("materials", []):
        pbr = material.setdefault("pbrMetallicRoughness", {})
        pbr.pop("metallicRoughnessTexture", None)
        pbr["metallicFactor"] = 0
        pbr["roughnessFactor"] = 0.8
    js = json.dumps(doc, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    js += b" " * ((4 - len(js) % 4) % 4)
    bin_chunk = binary + b"\0" * ((4 - len(binary) % 4) % 4)
    total = 12 + 8 + len(js) + 8 + len(bin_chunk)
    path.write_bytes(struct.pack("<III", 0x46546C67, 2, total)
                     + struct.pack("<II", len(js), 0x4E4F534A) + js
                     + struct.pack("<II", len(bin_chunk), 0x004E4942) + bin_chunk)


def export_one(avatar: str, slot: str, outfit_id: str | None = None, out_dir: Path = OUT_DIR) -> Path:
    if avatar not in AVATARS:
        raise ValueError(f"Unbekannter Avatar: {avatar}")
    label, master = AVATARS[avatar]
    if not master.is_file():
        raise FileNotFoundError(master)
    oid = outfit_id or DEFAULT_OUTFIT_IDS.get(slot, slot)
    bpy.ops.wm.open_mainfile(filepath=str(master), load_ui=False, use_scripts=False)
    body, armature = rest_pair(bpy.context.scene)
    if slot not in available_outfits(armature):
        raise ValueError(f"Outfit-Slot {slot} fehlt im Master {avatar}: {available_outfits(armature)}")
    select_outfit(armature, slot)
    bpy.context.view_layer.update()
    if slot == "basis":
        # Export the preserved original base body with its neutral original material.
        # Jannik's base object carries a preview override that is not glTF-safe.
        if avatar == "jannik_schumann":
            original = bpy.data.materials.get("JannikSchumann_Material_001")
            if original is not None and body is not None:
                if body.data.materials:
                    body.data.materials[0] = original
                else:
                    body.data.materials.append(original)
                for slot_obj in body.material_slots:
                    slot_obj.link = "DATA"
                    slot_obj.material = original
        # Important (v61): keep the base body's own base atlas.  The base body
        # mesh uses a different penile UV layout than the Nude variant; forcing
        # the Nude atlas onto it deformed the Basis penis and mapped hair onto
        # the glans.  The original base atlas is the first-version "Original"
        # look and matches the base body's UVs exactly.
        # Exception (v62): Matthias' old base atlas contains painted black
        # shorts.  His Basis must stay unclothed (origin look), so only his
        # non-penile body material uses the cleaned Nude atlas; the separate
        # penis material keeps its cleaned penis texture.
        if avatar == "matthias_schweighoefer" and body is not None:
            nude_img = next((im for im in bpy.data.images
                             if "nude" in im.name.lower() and "diffuse" in im.name.lower()
                             and "normal" not in im.name.lower() and "specular" not in im.name.lower()), None)
            if nude_img is not None:
                for mat in body.data.materials:
                    if not mat or not mat.use_nodes or "penis" in mat.name.lower():
                        continue
                    for node in mat.node_tree.nodes:
                        if (node.type == "TEX_IMAGE" and node.image
                                and "diffuse" in node.image.name.lower()
                                and "normal" not in node.image.name.lower()
                                and "specular" not in node.image.name.lower()):
                            node.image = nude_img
    # Select armature + the visible body/outfit mesh; export only selected objects.
    bpy.ops.object.select_all(action="DESELECT")
    armature.select_set(True)
    bpy.context.view_layer.objects.active = armature
    visible_meshes = []
    for obj in list(bpy.context.scene.objects):
        if obj.type == "MESH" and obj.parent == armature and not obj.hide_render and not obj.hide_viewport:
            obj.select_set(True)
            visible_meshes.append(obj)
    if body not in visible_meshes:
        # body is normally visible; if the master uses another base object name keep at least one mesh
        if body and not body.hide_render:
            body.select_set(True)
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{avatar}_{oid}.glb"
    # Export only the two reusable arm correctives. This scene is a
    # disposable in-memory load; leave other keys intact in the master.
    arm_morphs = False
    for obj in visible_meshes:
        keys = obj.data.shape_keys
        if not keys or not obj.get("arm_finish"):
            continue
        required = {"ArmFlex_L", "ArmFlex_R"}
        if not required.issubset(keys.key_blocks.keys()):
            raise ValueError(f"Missing arm targets on {obj.name}")
        for key in list(keys.key_blocks)[1:]:
            if key.name not in required:
                obj.shape_key_remove(key)
        arm_morphs = True
    bpy.ops.export_scene.gltf(
        filepath=str(out), export_format="GLB", use_selection=True, export_animations=False,
        export_skins=True, export_morph=arm_morphs, export_morph_normal=True, export_apply=False, export_yup=True,
        export_materials="EXPORT", export_texcoords=True, export_normals=True,
        export_cameras=False, export_lights=False,
    )
    finalize_matte_glb(out)
    print(f"EXPORTED {avatar}/{oid} -> {out} ({out.stat().st_size} bytes, meshes={len(visible_meshes)})", flush=True)
    return out


def main() -> int:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--avatar", default="all", help="Avatar-ID oder 'all'")
    ap.add_argument("--slot", default="all", help="basis|alltag|sport|nude|Ziffer")
    ap.add_argument("--outfit-id", default=None, help="Abweichende Laufzeit-ID (z. B. winter)")
    ap.add_argument("--out-dir", type=Path, default=OUT_DIR)
    ap.add_argument("--master-dir", type=Path,
                    help="Separate master set, including Mark, named <avatar>.blend")
    args = ap.parse_args(argv)
    avatars = list(AVATARS) if args.avatar == "all" else [args.avatar]
    if args.master_dir:
        for avatar in avatars:
            AVATARS[avatar] = (AVATARS[avatar][0], args.master_dir.resolve() / f"{avatar}.blend")
    for avatar in avatars:
        if args.slot == "all":
            # Discover every outfit variant actually present in the master so a
            # newly imported outfit is exported without editing a slot list.
            _label, master = AVATARS[avatar]
            bpy.ops.wm.open_mainfile(filepath=str(master), load_ui=False, use_scripts=False)
            _body, arm = rest_pair(bpy.context.scene)
            slots = list(available_outfits(arm))
        else:
            slots = [args.slot]
        for slot in slots:
            try:
                export_one(avatar, slot, args.outfit_id if args.avatar != "all" else None, args.out_dir)
            except Exception as exc:
                print(f"EXPORT_FAILED {avatar}/{slot}: {exc}", file=sys.stderr, flush=True)
                return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

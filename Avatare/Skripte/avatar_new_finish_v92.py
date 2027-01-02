#!/usr/bin/env python3
"""v92: embed the toned skin textures into the three new Blender masters only.

Run in Blender background after avatar_new_skin_v92.py has written the toned
PNGs:
    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup \
        --disable-autoexec --python-exit-code 1 \
        --python Avatare/Skripte/avatar_new_finish_v92.py -- \
        --textures-dir /tmp/avatar_new_v92/textures --avatars sun_jian_qi lorenz_walter mateo_mateo --write

Never touches the original Sims-4 source folders or the existing seven masters.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from avatar_outfits import available_outfits
from avatar_registry import AVATARS
from avatar_rig import rest_pair
from avatar_universal_finish import diffuse_nodes, replace_diffuse

NEW_AVATARS = ("sun_jian_qi", "lorenz_walter", "mateo_mateo")


def finish(avatar: str, textures_dir: Path, write: bool) -> None:
    if avatar not in NEW_AVATARS:
        raise ValueError(f"v92 ist nur für die drei neuen Avatare freigegeben: {avatar}")
    label, master = AVATARS[avatar]
    if not master.is_file():
        raise FileNotFoundError(master)
    bpy.ops.wm.open_mainfile(filepath=str(master), load_ui=False, use_scripts=False)
    body, armature = rest_pair(bpy.context.scene)
    variants = {o.get("visible_outfit_variant"): o for o in armature.children
                if o.type == "MESH" and o.get("visible_outfit_variant")}
    for slot in available_outfits(armature):
        obj = body if slot == "basis" else variants.get(slot)
        if obj is None:
            continue
        png = textures_dir / f"{avatar}_{slot}.png"
        if not png.is_file():
            raise FileNotFoundError(png)
        mats = [m for m in obj.data.materials if m]
        if len(mats) != 1:
            raise ValueError(f"{avatar}/{slot}: erwartet genau ein Hautmaterial, gefunden {len(mats)}")
        if len(diffuse_nodes(mats[0])) != 1:
            raise ValueError(f"{avatar}/{slot}: erwartet genau einen Diffuse-Knoten")
        name, size = replace_diffuse(mats[0], png)
        obj["skin_grade"] = "v92_warm_natural"
        print(f"NEW_SKIN_EMBED {avatar}/{slot}: {name} {size[0]}x{size[1]}", flush=True)
    armature["skin_grade"] = "v92_warm_natural"
    body["skin_grade"] = "v92_warm_natural"
    bpy.context.preferences.filepaths.save_version = 0
    if write:
        bpy.ops.wm.save_as_mainfile(filepath=str(master), check_existing=False)
        print(f"NEW_SKIN_SAVED {avatar}: {master}", flush=True)
    else:
        print(f"NEW_SKIN_DRY_RUN {avatar}: {master}", flush=True)


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--textures-dir", type=Path, required=True)
    ap.add_argument("--avatars", nargs="*", default=list(NEW_AVATARS))
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args(argv)
    for avatar in args.avatars:
        finish(avatar, args.textures_dir, args.write)


if __name__ == "__main__":
    main()

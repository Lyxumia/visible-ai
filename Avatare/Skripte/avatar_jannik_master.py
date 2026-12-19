"""Bake Jannik's approved still look and axilla correction into his existing master.

Run headless from the repository root:
  Blender -b --factory-startup --disable-autoexec --python-exit-code 1 \
    --python Avatare/Skripte/avatar_jannik_master.py
No second model file is created; the registered master is saved in place after
a safety check. Re-running on an already baked master is a no-op.
"""

from pathlib import Path
import sys

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from avatar_jannik_colour import _PREVIEW, apply_colour
from avatar_jannik_pose import JannikRig
from avatar_rig import AVATARS, rest_pair


BAKE_ID = "2026-12-18-achsel-und-optik"


def bake_master(master):
    if not master.is_file():
        raise FileNotFoundError(master)
    bpy.ops.wm.open_mainfile(filepath=str(master), load_ui=False, use_scripts=False)
    body, armature = rest_pair(bpy.context.scene)
    if body.name.split(".")[0] != "JannikSchumann_Body":
        raise ValueError("Die Masterdatei enthält nicht Janniks Grundmesh.")
    if body.get("jannik_master_bake"):
        print("JANNIK_MASTER_BAKE bereits vorhanden:", body["jannik_master_bake"])
        return False
    rig = JannikRig(body, armature)
    rig.still_finish = True
    rig.axilla_finish = True
    rig.armature.data.pose_position = "POSE"
    key = rig.soften_skin()
    if key is None:
        raise RuntimeError("Beckenkorrektur fehlt nach dem Backen.")
    key.value = 0.0
    rig.deformation_preview(preserve_volume=True)
    material = apply_colour(rig, still_finish=True)
    if not material.get(_PREVIEW):
        raise RuntimeError("Farbmaterial wurde nicht als Vorschau-Material markiert.")
    for image in bpy.data.images:
        if image.name.startswith("Jannik – ") and not image.packed_file:
            image.pack()
    rig.clear()
    body["jannik_master_bake"] = BAKE_ID
    # Avoid a versioned .blend1 copy next to the single registered master.
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(master), check_existing=False)
    print("JANNIK_MASTER_BAKE gespeichert:", master)
    print("material", material.name, "packed_images",
          sorted(im.name for im in bpy.data.images if im.name.startswith("Jannik – ") and im.packed_file))
    return True


if __name__ == "__main__":
    master = AVATARS["jannik_schumann"][1]
    bake_master(master)

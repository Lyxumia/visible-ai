"""Verify the private menu, applied pose, immediate fallback and viewport gate."""
from hashlib import sha256
from math import isfinite
from pathlib import Path
import sys
from unittest.mock import patch

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import avatar_blender_player as player
from avatar_outfits import PROPERTY
from avatar_rig import AVATARS, b


def audit():
    original = {key: sha256(path.read_bytes()).digest() for key, (_, path) in AVATARS.items()}
    player._allow_mesh = True
    player.start()
    scene = bpy.context.scene
    opts = scene.avatar_phase2
    expected_count = None
    for key in AVATARS:
        opts.avatar = key
        assert not player.AVATAR_MT_private.poll(bpy.context)
        assert player._private_mesh and player._private_mesh.hide_viewport and player._private_mesh.hide_render
        assert next(m.object for m in player._private_mesh.modifiers if m.type == "ARMATURE") == player._rig
        assert bpy.ops.avatar_phase2.privacy(active=False) == {"FINISHED"}
        opts.private_mode = True
        assert player._rig[PROPERTY] == 3 and player.AVATAR_MT_private.poll(bpy.context)
        assert not player._private_mesh.hide_viewport and player._private_mesh.hide_render
        count = len(player._private_clips)
        expected_count = expected_count or count
        assert count == expected_count and count > 0
        for sample in player._private_clips.values():
            for fraction in (0., .5, 1.):
                assert player._private_solver.apply(sample, fraction * sample.ticks * sample.tick)
                assert all(isfinite(x) for bone in player._rig.pose.bones
                           for row in bone.matrix_basis for x in row)
        player._private_solver.clear()
        clip = next(iter(player._private_clips))
        assert bpy.ops.avatar_phase2.private_clip(clip=clip) == {"FINISHED"}
        assert player._private_key == clip
        scene.frame_set(scene.frame_current + 3)
        private = player._rig.pose.bones[b("ROOT_bind")].matrix_basis.copy()
        # Direct property edits must take effect even if the timeline is paused.
        player._rig[PROPERTY] = 2
        player._rig.update_tag()
        bpy.context.view_layer.update()
        normal = player._rig.pose.bones[b("ROOT_bind")].matrix_basis.copy()
        assert (private.translation - normal.translation).length > .01
        assert not player._private_key and not opts.private_mode
        assert not player.AVATAR_MT_private.poll(bpy.context)
        assert not player.AVATAR_OT_private_clip.poll(bpy.context)
        assert player._private_mesh.hide_viewport and player._private_mesh.hide_render
        assert player._rig[PROPERTY] == 2  # leave requested non-private slot intact
        opts.private_mode = True
        assert bpy.ops.avatar_phase2.private_clip(clip=clip) == {"FINISHED"}
        opts.private_mode = False
        assert player._rig[PROPERTY] == 0 and not player._private_key
        assert player._private_mesh.hide_viewport and player._private_mesh.hide_render
        assert player._clip in player.CLIPS
        print("PRIVATE_PLAYER_OK", key, count, "clips × 3 full rig samples", flush=True)
    for result in ({"return_value": {}}, {"side_effect": ValueError("invalid test library")}):
        with patch.object(player, "catalog", **result), \
                patch.object(player._solver, "pose_clip", wraps=player._solver.pose_clip) as normal_playback:
            opts.private_mode = True
            assert opts.private_mode and player._rig[PROPERTY] == 3
            assert player._private_error and not player._private_mesh.hide_viewport
            assert player._private_mesh.hide_render
            assert not player.AVATAR_MT_private.poll(bpy.context)
            assert not player.AVATAR_OT_private_clip.poll(bpy.context)
            assert normal_playback.call_args.args[0] == player._clip
            player._rig[PROPERTY] = 1
            player._rig.update_tag()
            bpy.context.view_layer.update()
            assert not opts.private_mode and player._rig[PROPERTY] == 1
            assert player._private_mesh.hide_viewport
    print("PRIVATE_PLAYER_CATALOG_FAILURE_PRESERVES_OUTFIT_OK")
    assert not bpy.data.filepath
    assert all(sha256(path.read_bytes()).digest() == original[key] for key, (_, path) in AVATARS.items())


if __name__ == "__main__":
    audit()

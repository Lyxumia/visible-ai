"""Local Blender rig player: start with --factory-startup --python this-file.

Controls live in View3D > Sidebar > Avatare. The open master is never a save
target. The default preview is skeleton-only; -- --private-preview also
allows the selected private mesh locally in the viewport, never in renders.
"""

from dataclasses import replace
from pathlib import Path
import sys

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from avatar_motion import CLIPS
from avatar_outfits import PROPERTY, VARIANT
from avatar_private_clips import CATEGORY, allowed, catalog
from avatar_private_pose import PrivatePose
from avatar_rig import AVATARS, SimsRig
from avatar_state import (AvatarState, CommandError, LIVE, OUTFITS, apply_transcript,
                          presentation, quick_switch, set_outfit, set_privacy, transcribe_local)
from avatar_transitions import plan_transition


_state = AvatarState(animation_id="stand")
_solver = None
_rig = None
_last_frame = None
_wraps = 0
_clip = "stand"
_clip_start = 0.0
_fade = None
_private_mesh = None
_has_nude = False
_private_clips = {}
_private_solver = None
_private_key = None
_private_started = 0.0
_private_error = ""
_allow_mesh = "--" in sys.argv and "--private-preview" in sys.argv[sys.argv.index("--") + 1:]


def _clock(scene):
    global _last_frame, _wraps, _clip_start, _fade
    screen = bpy.context.screen
    if _last_frame is not None and scene.frame_current < _last_frame:
        if screen and screen.is_animation_playing and scene.frame_current == scene.frame_start:
            _wraps += 1
        else:
            _wraps = 0
            _clip_start = 0.0
            _fade = None
    _last_frame = scene.frame_current
    count = scene.frame_end - scene.frame_start + 1
    return (_wraps * count + scene.frame_current - scene.frame_start) / scene.render.fps


def _activate(avatar_id):
    global _solver, _rig, _private_mesh, _has_nude
    _leave_private()
    _, path = AVATARS[avatar_id]
    with bpy.data.libraries.load(str(path), link=False) as (available, loaded):
        names = [name for name in available.objects if name.endswith(("_Rig", "_Body"))]
        if len(names) != 2:
            raise RuntimeError("Das Mastermodell enthält kein eindeutiges Rig-/Mesh-Paar.")
        meshes = [name for name in available.objects if name.endswith("_Body · Nude")]
        _has_nude = len(meshes) == 1
        if _allow_mesh and _has_nude:
            names += meshes
        loaded.objects = names
    body = next(o for o in loaded.objects if o.type == "MESH" and not o.get(VARIANT))
    rig = next(o for o in loaded.objects if o.type == "ARMATURE")
    nude = next((o for o in loaded.objects if o.get(VARIANT) == "nude"), None)
    if _private_mesh:
        bpy.data.objects.remove(_private_mesh, do_unlink=True)
    _private_mesh = None
    if nude:
        # Override the appended object's drivers before linking it to the startup scene.
        nude.driver_remove("hide_render")
        nude.driver_remove("hide_viewport")
        nude.hide_render = nude.hide_viewport = True
        bpy.context.scene.collection.objects.link(nude)
        _private_mesh = nude
    bpy.context.scene.collection.objects.link(rig)
    solver = SimsRig(body, rig)
    bpy.data.objects.remove(body, do_unlink=True)
    if _rig:
        old_data = _rig.data
        bpy.data.objects.remove(_rig, do_unlink=True)
        if not old_data.users:
            bpy.data.armatures.remove(old_data)
    _rig, _solver = rig, solver
    _rig[PROPERTY] = 0
    _rig.data.display_type = "STICK"
    _rig.show_in_front = True
    _rig.select_set(False)


def _leave_private():
    global _private_key, _private_solver, _private_clips, _fade, _private_error
    _private_key = None
    _private_clips = {}
    _private_error = ""
    if _private_mesh:
        _private_mesh.hide_viewport = True
    if _private_solver:
        _private_solver.clear()
        _private_solver = None
        _fade = None


def _private_mode_changed(opts, context):
    global _private_clips, _private_solver, _private_error
    if not _rig:
        return
    enabled = opts.private_mode and _has_nude
    _rig[PROPERTY] = 3 if enabled else 0
    _leave_private()
    if allowed(_rig):
        try:
            _private_clips = catalog(_rig)
            if _private_clips:
                _private_solver = PrivatePose(_state.avatar_id, _rig)
            else:
                _private_error = "Keine kompatiblen lokalen Clips gefunden."
        except (OSError, ValueError, RuntimeError) as error:
            _private_clips = {}
            _private_error = f"Privatbibliothek konnte nicht geladen werden: {type(error).__name__}."
        # A missing clip library disables only private playback, not the selected outfit.
        # _frame uses the normal clip when no private solver is ready.
    _frame(context.scene)


def _private_guard(scene, *_):
    # Also handle direct edits of the rig property while playback is paused.
    opts = scene.avatar_phase2
    if _rig and not allowed(_rig) and (opts.private_mode or _private_clips or _private_solver):
        opts["private_mode"] = False
        _leave_private()
        _frame(scene)


def _frame(scene, *_):
    global _fade, _clip_start
    if not _solver or not _rig:
        return
    opts = scene.avatar_phase2
    # animate while covered so privacy and outfit changes do not reset playback
    now = _clock(scene)
    if not allowed(_rig) and (_private_solver or _private_clips):
        _leave_private()
        _clip_start = now
    private = (_private_solver and allowed(_rig) and _private_key in _private_clips
               and _private_solver.apply(_private_clips[_private_key], max(0, now - _private_started)))
    if not private:
        elapsed = max(0, now - _clip_start)
        if _fade and elapsed < _fade.duration:
            _solver.pose_transition(_fade, elapsed)
        else:
            _fade = None
            _solver.pose_clip(_clip, elapsed, bpm=opts.bpm, intensity=opts.strength)
    show = presentation(_state, verified_safe=True) == LIVE
    _rig.hide_viewport = not show
    _rig.hide_render = True
    if _private_mesh:
        _private_mesh.hide_viewport = not (show and allowed(_rig) and opts.private_mode)


def _clip_changed(opts, context):
    global _clip, _clip_start, _fade, _private_key
    if _private_key is not None:
        _private_key = None
        _private_solver.clear()
    if opts.clip == _clip:
        _frame(context.scene)
        return
    now = _clock(context.scene)
    # No interpolation across unrelated surfaces: these transitions need a
    # dedicated get-up or lowering clip, not a path through chair or mat.
    if CLIPS[_clip]["posture"] == CLIPS[opts.clip]["posture"]:
        _fade = plan_transition(_clip, opts.clip, source_time=max(0, now-_clip_start),
                                bpm=opts.bpm, intensity=opts.strength)
    else:
        _fade = None
    _clip = opts.clip
    _clip_start = now
    _frame(context.scene)


def _avatar_changed(opts, context):
    global _state
    before = _state
    requested = quick_switch(_state, opts.avatar)
    if requested.avatar_id != before.avatar_id or _solver is None:
        opts.private_mode = False
        _activate(requested.avatar_id)
        _state = requested
    _frame(context.scene)


class AvatarOptions(bpy.types.PropertyGroup):
    avatar: bpy.props.EnumProperty(name="Avatar", items=[(k, name, "") for k, (name, _) in AVATARS.items()],
                                  update=_avatar_changed)
    clip: bpy.props.EnumProperty(name="Bewegung", items=[(k, d["label"], d["category"]) for k, d in CLIPS.items()],
                                 default="stand", update=_clip_changed)
    bpm: bpy.props.FloatProperty(name="Tempo (BPM)", default=110, min=45, max=200)
    strength: bpy.props.FloatProperty(name="Intensität", default=1, min=0, max=1)
    outfit: bpy.props.EnumProperty(name="Outfit-Merkzettel", items=[(k, label, "") for k, label in OUTFITS.items()])
    transcript: bpy.props.StringProperty(name="Transkript")
    audio: bpy.props.StringProperty(name="Sprachaufnahme", subtype="FILE_PATH")
    whisper_model: bpy.props.StringProperty(name="Lokales Whisper-Modell", subtype="FILE_PATH")
    private_mode: bpy.props.BoolProperty(name="Privatmodus (Nude)", default=False,
                                         options={"SKIP_SAVE"}, update=_private_mode_changed)


class AVATAR_OT_privacy(bpy.types.Operator):
    bl_idname = "avatar_phase2.privacy"
    bl_label = "Privatmodus"
    active: bpy.props.BoolProperty()

    def execute(self, context):
        global _state
        _state = set_privacy(_state, self.active)
        _frame(context.scene)
        return {"FINISHED"}


class AVATAR_OT_command(bpy.types.Operator):
    bl_idname = "avatar_phase2.command"
    bl_label = "Befehl anwenden"
    from_audio: bpy.props.BoolProperty(default=False)

    def execute(self, context):
        global _state
        opts = context.scene.avatar_phase2
        try:
            text = opts.transcript
            if self.from_audio:
                text = transcribe_local(Path(bpy.path.abspath(opts.audio)),
                                        Path(bpy.path.abspath(opts.whisper_model)))
            next_state = apply_transcript(_state, text)
            if next_state.avatar_id != _state.avatar_id:
                opts.avatar = next_state.avatar_id
            opts.outfit = next_state.outfit_tag
            _state = next_state
            _frame(context.scene)
        except (CommandError, OSError, RuntimeError) as error:
            self.report({"WARNING"}, str(error))
            return {"CANCELLED"}
        return {"FINISHED"}


class AVATAR_OT_outfit(bpy.types.Operator):
    bl_idname = "avatar_phase2.outfit_tag"
    bl_label = "Outfit vormerken"

    def execute(self, context):
        global _state
        _state = set_outfit(_state, context.scene.avatar_phase2.outfit)
        return {"FINISHED"}


class AVATAR_OT_private_clip(bpy.types.Operator):
    bl_idname = "avatar_phase2.private_clip"
    bl_label = "Privaten Clip abspielen"
    clip: bpy.props.StringProperty(options={"SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        return allowed(_rig) and _private_solver is not None

    def execute(self, context):
        global _private_key, _private_started, _fade
        if not allowed(_rig) or self.clip not in _private_clips:
            return {"CANCELLED"}
        _solver.clear()
        _private_key = self.clip
        _private_started = _clock(context.scene)
        _fade = None
        _frame(context.scene)
        return {"FINISHED"}


class AVATAR_MT_private(bpy.types.Menu):
    bl_idname = "AVATAR_MT_private"
    bl_label = CATEGORY

    @classmethod
    def poll(cls, context):
        return allowed(_rig) and bool(_private_clips)

    def draw(self, context):
        if allowed(_rig):
            for number, (key, clip) in enumerate(_private_clips.items(), 1):
                button = self.layout.operator(AVATAR_OT_private_clip.bl_idname,
                    text=f"Clip {number:02d} · {clip.ticks * clip.tick:.1f} s",
                    icon="PLAY" if key != _private_key else "CHECKMARK")
                button.clip = key


class AVATAR_PT_player(bpy.types.Panel):
    bl_label = "Avatar-Studie"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Avatare"

    def draw(self, context):
        opts = context.scene.avatar_phase2
        col = self.layout.column()
        col.prop(opts, "avatar")
        col.prop(opts, "clip")
        col.prop(opts, "bpm")
        col.prop(opts, "strength")
        col.operator("screen.animation_play", text="Abspielen / Pause")
        col.label(text="Abdeckung aktiv" if _state.privacy_active else "Lokale Vorschau sichtbar")
        row = col.row()
        row.operator("avatar_phase2.privacy", text="Abdeckung an").active = True
        row.operator("avatar_phase2.privacy", text="Abdeckung aus").active = False
        if _has_nude:
            col.prop(opts, "private_mode")
            if allowed(_rig) and _private_clips:
                col.menu(AVATAR_MT_private.bl_idname)
            elif _private_error:
                col.label(text=_private_error)
        col.prop(opts, "outfit")
        col.operator("avatar_phase2.outfit_tag")
        col.prop(opts, "transcript")
        col.operator("avatar_phase2.command")
        col.prop(opts, "audio")
        col.prop(opts, "whisper_model")
        col.operator("avatar_phase2.command", text="Lokale Aufnahme verarbeiten").from_audio = True


def start():
    allowed = {("Cube", "MESH"), ("Light", "LIGHT"), ("Camera", "CAMERA")}
    if bpy.data.filepath or any((obj.name, obj.type) not in allowed for obj in bpy.context.scene.objects):
        raise RuntimeError("Avatar-Studie im leeren Blender-Startzustand starten, nicht im Master.")
    for cls in (AvatarOptions, AVATAR_OT_privacy, AVATAR_OT_command, AVATAR_OT_outfit,
                AVATAR_OT_private_clip, AVATAR_MT_private, AVATAR_PT_player):
        bpy.utils.register_class(cls)
    bpy.types.Scene.avatar_phase2 = bpy.props.PointerProperty(type=AvatarOptions)
    scene = bpy.context.scene
    for obj in tuple(scene.objects):
        # Unmodified startup scene only. Keep other unsaved work out of this player.
        bpy.data.objects.remove(obj, do_unlink=True)
    scene.render.fps = 30
    scene.frame_end = 240
    _activate(_state.avatar_id)
    bpy.app.handlers.frame_change_post.append(_frame)
    bpy.app.handlers.depsgraph_update_post.append(_private_guard)
    _frame(scene)


if __name__ == "__main__":
    start()

"""Read-only Blender worker for the Visible AI gallery; stdout carries JPEG frames."""
import base64
import json
import os
from math import sin
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import bpy
from mathutils import Vector, Matrix, Quaternion
from bisect import bisect_right
import gzip

sys.path.insert(0, str(Path(__file__).resolve().parent))
from avatar_jannik_pose import JannikRig
from avatar_motion import CLIPS
from avatar_outfits import VARIANT, select_outfit
from avatar_rig import AVATARS, SimsRig, b, rest_pair
from avatar_textured_preview import aim, stage_light
from avatar_transitions import plan_transition


def cut_portrait_mesh(rig):
    """Exclude the lower body in rest coordinates before any frame is sent."""
    body = rig.body
    mesh = body.data
    to_rig = rig.armature.matrix_world.inverted() @ body.matrix_world
    arm_groups = {g.index for g in body.vertex_groups if any(
        word in g.name for word in ("UpperArm", "Forearm", "Hand", "Index", "Mid", "Ring", "Pinky", "Thumb"))}
    keep = [(to_rig @ v.co).z > rig.floor + .72 * rig.height or
            sum(g.weight for g in v.groups if g.group in arm_groups) > .5 for v in mesh.vertices]
    attr = mesh.attributes.new("visible_live_portrait_cut", "BOOLEAN", "FACE")
    for poly in mesh.polygons:
        attr.data[poly.index].value = not all(keep[i] for i in poly.vertices)
    graph = bpy.data.node_groups.new("Live portrait cut", "GeometryNodeTree")
    graph.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    graph.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    source, output = graph.nodes.new("NodeGroupInput"), graph.nodes.new("NodeGroupOutput")
    cut = graph.nodes.new("GeometryNodeDeleteGeometry")
    cut.domain = "FACE"
    select = graph.nodes.new("GeometryNodeInputNamedAttribute")
    select.data_type = "BOOLEAN"
    select.inputs["Name"].default_value = attr.name
    graph.links.new(source.outputs["Geometry"], cut.inputs["Geometry"])
    graph.links.new(select.outputs["Attribute"], cut.inputs["Selection"])
    graph.links.new(cut.outputs["Geometry"], output.inputs["Geometry"])
    body.modifiers.new("Live portrait cut", "NODES").node_group = graph


def load(avatar_id, gallery):
    master = AVATARS[avatar_id][1]
    bpy.ops.wm.open_mainfile(filepath=str(master), load_ui=False, use_scripts=False)
    if gallery:
        rig = SimsRig(*rest_pair(bpy.context.scene))
    else:
        rig = JannikRig(*rest_pair(bpy.context.scene))
        select_outfit(rig.armature, "basis")
        if not rig.body.get("jannik_master_bake"):
            raise RuntimeError("Jannik master bake missing")
        rig.still_finish = rig.axilla_finish = True
        rig.soften_skin()
        rig.deformation_preview()
        cut_portrait_mesh(rig)
    rig.armature.data.pose_position = "POSE"
    scene = bpy.context.scene
    engine = os.environ.get("VISIBLE_AVATAR_ENGINE", "EEVEE").upper()
    if engine == "CYCLES":
        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.use_denoising = os.environ.get("VISIBLE_AVATAR_DENOISE", "0") == "1"
        scene.cycles.use_adaptive_sampling = False
        scene.cycles.max_bounces = 1
        scene.cycles.diffuse_bounces = 1
        scene.cycles.glossy_bounces = 1
        scene.cycles.transmission_bounces = 0
        scene.cycles.volume_bounces = 0
        scene.cycles.transparent_max_bounces = 4
        scene.render.use_persistent_data = True
        scene.cycles.samples = int(os.environ.get("VISIBLE_AVATAR_SAMPLES", "4"))
    else:
        scene.render.engine = "BLENDER_EEVEE"
        scene.eevee.taa_render_samples = 2 if gallery else 4
        scene.eevee.shadow_pool_size = "64"
    scene.render.resolution_x = 384
    scene.render.resolution_y = 384
    scene.render.resolution_percentage = int(os.environ.get("VISIBLE_AVATAR_SCALE", "100"))
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 84
    scene.render.use_stamp = False
    scene.view_settings.view_transform = "AgX"
    scene.world = bpy.data.worlds.new("Live studio")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs[1].default_value = 0
    camera = bpy.data.objects.new("Live portrait", bpy.data.cameras.new("Live portrait"))
    scene.collection.objects.link(camera)
    scene.camera = camera
    camera.data.type = "ORTHO"
    camera.data.sensor_fit = "VERTICAL"
    for name, pos, watts, size, colour in (
        ("Key", (-1.6, -2.7, 3.0), 240, 2.2, (1, .94, .88)),
        ("Fill", (1.7, -2.0, 2.3), 110, 2.0, (.88, .94, 1)),
        ("Rim", (.7, 1.4, 2.8), 180, 1.8, (.9, .94, 1)),
    ):
        stage_light(name, pos, (0, 0, 1.55), watts, size, colour).data.use_shadow = False
    return scene, camera, rig


def set_gallery_outfit(rig, outfit):
    if outfit not in ("alltag", "sport"):
        raise ValueError("This outfit may not be streamed")
    select_outfit(rig.armature, outfit)
    graph = bpy.context.evaluated_depsgraph_get()
    visible = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"
               and not obj.evaluated_get(graph).hide_render]
    if len(visible) != 1 or visible[0].get(VARIANT) != outfit:
        raise RuntimeError("Expected one clothed render mesh")


def frame_camera(camera, rig, view):
    if view == "full":
        root = rig.armature.matrix_world @ rig._solved(b("ROOT_bind")).translation
        focus = Vector((root.x * .35, root.y * .22, rig.floor + 1.07))
        camera.data.ortho_scale = 2.42
        camera.location = focus + Vector((.11, -4, .06))
    else:
        head = rig.armature.matrix_world @ rig._solved(b("Head")).translation
        focus = head + Vector((0, -.015, .015))
        camera.data.ortho_scale = .48
        camera.location = focus + Vector((0, -3, .035))
    aim(camera, focus)



_BALLET = None


def _ballet_frames(rig, clip, at, avatar):
    global _BALLET
    if _BALLET is None:
        path = Path(__file__).resolve().parents[1] / "Animations" / "ballet01.json.gz"
        with gzip.open(path, "rt", encoding="utf-8") as fh:
            _BALLET = json.load(fh)
    local_rest = _BALLET["rest_local"][avatar]
    offset = _BALLET["rest_offset"][avatar]
    bones = rig.armature.data.bones
    parents = {b.name: (b.parent.name if b.parent else None) for b in bones}
    def mat(flat):
        return Matrix([flat[i*4:(i+1)*4] for i in range(4)])
    def sample(frames, vals, width, convert):
        i = bisect_right(frames, at)
        if i == 0: return convert(vals[0:width])
        a = convert(vals[(i-1)*width:i*width])
        if i >= len(frames): return a
        b = convert(vals[i*width:(i+1)*width])
        phase = (at - frames[i-1]) / (frames[i] - frames[i-1])
        return a.slerp(b, phase) if isinstance(a, Quaternion) else a.lerp(b, phase)
    def quat(v): return Quaternion((v[3], v[0], v[1], v[2]))
    joints, posed = {}, {}
    def depth(b):
        n = 0
        while b.parent:
            b = b.parent; n += 1
        return n
    for bone in sorted(bones, key=depth):
        name = bone.name
        local = mat(local_rest[name])
        tr = clip["channels"].get(name)
        if tr:
            loc = local.translation
            rot = local.to_quaternion()
            if tr.get("lf"): loc = sample(tr["lf"], tr["lv"], 3, Vector)
            if tr.get("rf"): rot = sample(tr["rf"], tr["rv"], 4, quat)
            local = Matrix.Translation(loc) @ rot.to_matrix().to_4x4()
        par = parents[name]
        joints[name] = (joints[par] @ local) if par else local
        posed[name] = joints[name] @ mat(offset[name])
    for pose_bone in rig.armature.pose.bones:
        bone = pose_bone.bone
        name = bone.name
        par = parents[name]
        transform = (posed[par].inverted() @ posed[name]) if par else posed[name]
        base = (bones[par].matrix_local.inverted() @ bone.matrix_local) if par else bone.matrix_local
        pose_bone.matrix_basis = base.inverted() @ transform
    rig.cache = {}
    rig.local = {pb.name: pb.matrix_basis.copy() for pb in rig.armature.pose.bones}
    rig._changed = set(rig.local)


def pose_ballet(rig, state, clip):
    global _BALLET
    path = Path(__file__).resolve().parents[1] / "Animations" / "ballet01.json.gz"
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        data = json.load(fh)
    spec = next(c for c in data["clips"] if c["id"] == state["clip"])
    duration = spec["ticks"] * spec["tick"]
    at = 0.0 if spec["static"] else (max(0.0, state["time"]) % duration) / spec["tick"]
    _ballet_frames(rig, spec, at, state.get("avatar") or "jannik_schumann")

def pose(rig, state):
    clip, t = state["clip"], state["time"]
    if clip.startswith("ballet_"):
        pose_ballet(rig, state, clip)
        return
    previous = state.get("previous")
    if previous:
        plan = plan_transition(previous["clip"], clip, source_time=previous["time"], duration=.55)
        frame = plan.sample(t)
        channels, hands = frame.controls.copy(), frame.hand_targets
        if "dance_step_touch" in (previous["clip"], clip):
            older, _ = rig.channels_for_clip(previous["clip"], previous["time"] + t)
            newer, _ = rig.channels_for_clip(clip, t)
            for side in "lr":
                for attr in ("foot_x", "foot_y", "foot_lift"):
                    key = f"{side}_{attr}"
                    channels[key] = frame.source_weight * older.get(key, 0) + frame.target_weight * newer.get(key, 0)
    else:
        channels, _ = rig.channels_for_clip(clip, t)
        hands = CLIPS[clip]["hand_targets"]
    clock = state["clock"]
    # Keep an independent blink and fixation clock through all body transitions.
    phase = clock % 17.3
    blink = max(max(0., 1 - max(0., abs(phase - center) - .038) / .076)
                for center in (2.7, 7.3, 13.1))
    channels["blink"] = blink * blink * (3 - 2 * blink)
    channels.pop("blink_l", None)
    channels.pop("blink_r", None)
    channels["head_pitch"] += .65 * sin(clock * 1.11)
    channels["head_roll"] += .70 * sin(clock * .77)
    channels["gaze_x"] = max(-17, min(17, -channels["head_yaw"] - channels["spine_yaw"])) + 1.1 * sin(clock * .8)
    channels["gaze_y"] = 1.3 + .8 * sin(clock * .63)
    if clip != "laugh" or state["mouth"][0] > 0:
        channels["jaw_open"] = state["mouth"][0]
    channels["lip_width"], channels["lip_round"] = state["mouth"][1:]
    rig.apply(channels, hands=hands)


def run():
    current = outfit = None
    with TemporaryDirectory(prefix="visible-avatar-") as directory:
        target = Path(directory) / "frame.jpg"
        was_ballet = False
        for line in sys.stdin:
            state = json.loads(line)
            is_ballet = str(state.get("clip", "")).startswith("ballet_")
            gallery = "avatar" in state
            selected = state.get("avatar", "jannik_schumann"), gallery
            if selected != current:
                scene, camera, rig = load(*selected)
                scene.render.filepath = str(target)
                current, outfit = selected, None
                was_ballet = False
            if gallery and state["outfit"] != outfit:
                set_gallery_outfit(rig, state["outfit"])
                outfit = state["outfit"]
            view = state["view"] if gallery else "portrait"
            height, samples = (576, 1) if view == "full" else (384, 2 if gallery else 4)
            if scene.render.resolution_y != height:
                scene.render.resolution_y = height
            if scene.render.engine == "CYCLES":
                pass
            elif scene.eevee.taa_render_samples != samples:
                scene.eevee.taa_render_samples = samples
            if was_ballet and not is_ballet:
                rig.clear()
            pose(rig, state)
            was_ballet = is_ballet
            frame_camera(camera, rig, view)
            bpy.ops.render.render(write_still=True)
            print("JANNIK_FRAME " + base64.b64encode(target.read_bytes()).decode("ascii"), flush=True)


if __name__ == "__main__":
    run()

"""Render temporary, textured Blender rehearsals without saving any master file."""

import argparse
from hashlib import sha256
from math import cos, log2, radians, sin
from pathlib import Path
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from avatar_cylinder import CYLINDER
from avatar_rig import AVATARS, SimsRig, b, rest_pair
from avatar_transitions import plan_transition


FPS = 30


def aim(obj, point):
    obj.rotation_euler = (Vector(point) - obj.location).to_track_quat("-Z", "Y").to_euler()


def stage_light(name, position, focus, watts, size, colour):
    light = bpy.data.lights.new(name, "AREA")
    light.energy, light.shape, light.size, light.color = watts, "DISK", size, colour
    obj = bpy.data.objects.new(name, light)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = position
    aim(obj, focus)
    return obj


def platform(name, pos, dimensions, material):
    bpy.ops.mesh.primitive_cube_add(size=1, location=pos)
    o = bpy.context.object
    o.name = name
    o.dimensions = dimensions
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bevel = o.modifiers.new("Kanten", "BEVEL")
    bevel.width, bevel.segments = .034, 3
    o.data.materials.append(material)
    return o


def studio(solver, engine, scale, *, jannik=False):
    sc = bpy.context.scene
    sc.render.engine = engine
    sc.render.resolution_x = CYLINDER.width
    sc.render.resolution_y = CYLINDER.height
    sc.render.resolution_percentage = scale
    sc.render.fps = FPS
    sc.render.film_transparent = False
    sc.render.image_settings.color_mode = "RGB"
    sc.view_settings.view_transform = "AgX"
    sc.world = bpy.data.worlds.new("Zylinder – Schwarzer Hintergrund")
    sc.world.use_nodes = True
    sc.world.node_tree.nodes["Background"].inputs[0].default_value = (0, 0, 0, 1)
    sc.world.node_tree.nodes["Background"].inputs[1].default_value = 0.0
    if engine == "CYCLES":
        choices = bpy.context.preferences.addons["cycles"].preferences
        choices.compute_device_type = "METAL"
        choices.refresh_devices()
        for dev in choices.devices:
            dev.use = dev.type == "METAL"
        if not any(d.use for d in choices.devices):
            raise RuntimeError("Kein lokales Metal-Gerät für Cycles.")
        sc.cycles.device = "GPU"
        sc.cycles.samples = 10
        sc.cycles.use_denoising = True
        sc.cycles.transparent_max_bounces = 24
    else:
        sc.eevee.taa_render_samples = 8 if jannik and scale < 80 else 16
        if jannik:
            sc.eevee.shadow_pool_size = "128" if scale >= 80 else "64"
            if scale < 80:
                sc.eevee.shadow_ray_count = 1
                sc.eevee.shadow_step_count = 3
    sc.render.dither_intensity = 0
    cam_data = bpy.data.cameras.new("Zylinder-Orthografie")
    cam_data.type = "ORTHO"
    cam_data.sensor_fit = "VERTICAL"
    cam = bpy.data.objects.new("Zylinder-Orthografie", cam_data)
    sc.collection.objects.link(cam)
    sc.camera = cam
    stage_light("Hauptlicht", (-2.5, -3.1, 3.2), (0, 0, 1.1),
                340 if jannik else 360, 3.0 if jannik else 2.4, (1, .94, .88))
    fill = stage_light("Aufhellung", (2.1, -2.7, 2.4), (0, 0, 1.0),
                       225 if jannik else 145, 2.9 if jannik else 2.55, (.85, .92, 1))
    stage_light("Kontur", (.65, 1.3, 3.15), (0, 0, 1.1),
                310 if jannik else 205, 2.0, (.90, .94, 1))
    if jannik:
        fill.data.use_shadow = False
        for lamp in (
            stage_light("Knie- und Achselaufhellung", (.6, -2.15, .55), (0, 0, .95),
                        77, 2.05, (.96, .97, 1)),
            stage_light("Weiches Seitenlicht", (-2.1, .75, 1.72), (0, 0, 1.1),
                        135, 2.35, (1, .92, .85)),
        ):
            lamp.data.use_shadow = False
    matte = bpy.data.materials.new("Studie – Sitzfläche")
    matte.diffuse_color = (.028, .037, .048, 1)
    matte.use_nodes = True
    coat = matte.node_tree.nodes["Principled BSDF"]
    coat.inputs["Base Color"].default_value = matte.diffuse_color
    coat.inputs["Roughness"].default_value = .82
    floor = solver.floor
    chair = [
        platform("Sitz", (0, .068, floor + .398), (.49, .49, .09), matte),
        platform("Stuhlfuß L", (-.17, .092, floor + .18), (.055, .38, .36), matte),
        platform("Stuhlfuß R", (.17, .092, floor + .18), (.055, .38, .36), matte),
        platform("Lehne", (0, .235, floor + .68), (.47, .085, .50), matte),
    ]
    chair[-1].rotation_euler.x = radians(-19)
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=.452, depth=.028,
                                      location=(0, -.107, floor-.016))
    mat = bpy.context.object
    mat.name = "Studie – Sitzmatte"
    mat.data.materials.append(matte)
    bevel = mat.modifiers.new("Kante", "BEVEL")
    bevel.width, bevel.segments = .009, 3
    return cam, chair, mat


def camera_setup(cam, posture, angle):
    centre, span = {"standing": (1.075, 2.48), "floor": (.69, 1.88), "reclined": (.84, 2.15)}[posture]
    theta = radians(angle)
    cam.location = (4.8*sin(theta), -4.8*cos(theta), centre + (.49 if posture == "floor" else .13))
    aim(cam, (0, 0, centre))
    cam.data.ortho_scale = span


def jannik_still_detail(cam, detail):
    """Fixed diagnostic views; never applied to a release movie."""
    location, focus, span = {
        "schneidersitz": ((.38, -3.60, 2.15), (0., -.30, .44), 1.53),
        "achseln": ((1.38, -3.85, 1.68), (.030, .20, 1.13), .69),
        "haare": ((.93, -3.20, 1.64), (0., -.08, .285), .81),
        "portrait": ((.43, -3.70, 1.68), (.034, -.01, 1.58), .72),
        "iris": ((.24, -3.7, 1.695), (.010, -.02, 1.689), .245),
        "fusskontakt": ((-.57, -2.16, 1.80), (.012, -.465, .235), .98),
    }[detail]
    cam.location = location
    aim(cam, focus)
    cam.data.ortho_scale = span


def sample_case(solver, sequence, t, bpm):
    """Study timing; a cut across different support surfaces is deliberate."""
    if sequence == "crossleg":
        solver.pose_clip("crossleg", t, bpm=bpm, intensity=.73)
        return "floor", 22
    if sequence == "arms":
        if 1.15 <= t < 2.65:
            transition(solver, "reclined", "arms_behind_head", t, t-1.15, (t-1.15)/1.50, bpm)
        elif 2.65 <= t < 5.15:
            solver.pose_clip("arms_behind_head", t-1.15, bpm=bpm, intensity=.78)
        elif 5.15 <= t < 6.7:
            transition(solver, "arms_behind_head", "reclined", t-1.15, t-5.15, (t-5.15)/1.55, bpm)
        else:
            solver.pose_clip("reclined", t if t < 1.15 else t-5.15, bpm=bpm, intensity=.78)
        return "reclined", 24
    if sequence == "dance":
        if t < 1.45:
            solver.pose_clip("relaxed", t, bpm=bpm, intensity=.78)
        elif t < 2.85:
            transition(solver, "relaxed", "dance_groove", t, t-1.45, (t-1.45)/1.4, bpm)
        elif t < 4.7:
            solver.pose_clip("dance_groove", t-1.45, bpm=bpm, intensity=.78)
        elif t < 6.15:
            transition(solver, "dance_groove", "dance_step_touch", t-1.45, t-4.7, (t-4.7)/1.45, bpm)
        elif t < 9.1:
            solver.pose_clip("dance_step_touch", t-4.7, bpm=bpm, intensity=.78)
        elif t < 10.55:
            transition(solver, "dance_step_touch", "relaxed", t-4.7, t-9.1, (t-9.1)/1.45, bpm)
        else:
            solver.pose_clip("relaxed", t-9.1, bpm=bpm, intensity=.78)
        return "standing", 10
    raise ValueError(sequence)


def transition(solver, a, b, ta, tb, fraction, bpm):
    duration = tb / fraction if fraction > 0 else 1.0
    plan = plan_transition(a, b, duration=duration, source_time=ta-tb,
                           bpm=bpm, intensity=.78)
    solver.pose_transition(plan, tb)


def render(args):
    if args.out.exists() or args.out.is_symlink():
        raise FileExistsError(args.out)
    suffix = ".png" if args.still is not None else ".mp4"
    if args.out.suffix.lower() != suffix:
        raise ValueError(f"Vorschau-Zieldatei muss auf {suffix} enden: {args.out}")
    path = AVATARS[args.avatar][1]
    digest = sha256(path.read_bytes()).digest()
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
    revised = args.avatar == "jannik_schumann"
    still_finish = revised and args.still is not None
    if args.detail and (not revised or args.still is None):
        raise ValueError("Detailkameras sind ausschließlich für Janniks Standbilder vorgesehen.")
    if args.no_axilla_hair and not still_finish:
        raise ValueError("Die achselhaarfreie Prüfoption ist nur für Janniks Standbilder vorgesehen.")
    cushion = groom = None
    if revised:
        from avatar_jannik_pose import JannikRig, ease, sample_jannik
    solver = (JannikRig if revised else SimsRig)(*rest_pair(bpy.context.scene))
    if revised:
        solver.still_finish = still_finish
        solver.axilla_finish = still_finish and args.clip == "arms"
    floor_corrective = solver.soften_skin() if revised else None
    assert len(solver.bones) == 185
    assert all(im.packed_file for mat in solver.body.data.materials for im in
               (n.image for n in mat.node_tree.nodes if n.type == "TEX_IMAGE" and n.image))
    sc = bpy.context.scene
    solver.armature.data.pose_position = "POSE"
    solver.armature.hide_render = True
    solver.deformation_preview()
    original_lights = set(sc.objects)
    cam, chair, mat = studio(solver, args.engine, args.scale, jannik=revised)
    if args.detail == "achseln":
        sc.render.resolution_x, sc.render.resolution_y = CYLINDER.height, CYLINDER.width
    lighting = [(o, o.location.copy()) for o in sc.objects
                if o not in original_lights and o.type == "LIGHT"]
    if revised:
        if not args.original_colour:
            from avatar_jannik_colour import apply_colour
            apply_colour(solver, still_finish=still_finish)
        # A continuous surface at the rig's floor datum.
        mat.location.z = solver.floor - .014
        mat.location.y = -.175
        mat.scale.x, mat.scale.y = 1.16, 1.22
        cushion = platform("Gefaltete Sitzunterlage", (0, -.10, solver.floor + solver.cushion_height/2),
                           (.427, .337, solver.cushion_height), mat.data.materials[0])
        cushion.modifiers[0].width, cushion.modifiers[0].segments = .013, 6
        chair[0].location.z -= .096
        for leg in chair[1:3]:
            leg.scale.z *= .75
            leg.location.z -= .045
        chair[-1].location.z -= .085
        if not args.no_hair:
            from avatar_jannik_hair import attach_hair
            groom = attach_hair(solver, still_finish=still_finish, include_axilla=not args.no_axilla_hair)
    clip = args.clip
    lengths = {"crossleg": 3.9, "arms": 7.45, "dance": 11.30, "sitzstudie": 11.35}
    motions = []
    sequence = None
    ground = None
    if args.mocap_trim and (clip != "exercise" or not args.mocap):
        raise ValueError("--mocap-trim gilt nur für die Übungssequenz mit --mocap.")
    if args.mocap:
        if not revised or clip not in ("dance", "alltag", "exercise"):
            raise ValueError("Mocap ist nur für Janniks Tanz-, Übungs- oder Alltagsvorschau verfügbar.")
        from avatar_jannik_mocap import CMUMotion, MocapSequence
        if clip == "exercise":
            if len(args.mocap_trim) not in (0, len(args.mocap)):
                raise ValueError("Bitte je --mocap keine oder genau eine --mocap-trim-Angabe machen.")
            ranges = []
            for i, mocap_path in enumerate(args.mocap):
                start, end = args.mocap_start, None
                if args.mocap_trim:
                    first, _, second = args.mocap_trim[i].partition(":")
                    if not _:
                        raise ValueError("--mocap-trim erwartet START:ENDE in Quellsekunden.")
                    start = float(first) if first else 0.
                    end = float(second) if second else None
                ranges.append((mocap_path, start, end))
            sequence = MocapSequence(ranges, solver, crossfade=args.mocap_crossfade)
            lengths[clip] = sequence.duration
        else:
            # Hahne's release prepends a calibration T-pose; play captured frames only.
            motions = [CMUMotion(path, solver, start=args.mocap_start) for path in args.mocap]
            lengths[clip] = sum(motion.duration for motion in motions)
        ground = platform("Mocap – dunkler Boden", (0, 0, solver.floor-.035),
                          (25., 25., .07), mat.data.materials[0])
        ground.data.materials[0] = ground.data.materials[0].copy()
        floor_surface = ground.data.materials[0].node_tree.nodes["Principled BSDF"]
        floor_surface.inputs["Base Color"].default_value = (.0015, .0019, .0026, 1)
        floor_surface.inputs["Roughness"].default_value = .95
        floor_surface.inputs["Specular IOR Level"].default_value = .02
    elif clip in ("alltag", "exercise"):
        raise ValueError("Diese Vorschau benötigt mindestens eine --mocap-Datei.")

    def frame(scene, *_):
        frame_time = (scene.frame_current - 1) / FPS
        case = ("crossleg" if frame_time < lengths["crossleg"] else "arms") if clip == "sitzstudie" else clip
        t = frame_time - lengths["crossleg"] if clip == "sitzstudie" and case == "arms" else frame_time
        if sequence is not None:
            sequence.apply(t)
            posture, angle = "standing", 18
            root = solver._solved(b("ROOT_bind")).translation
            gain = ease(t/.30) * ease((sequence.duration - t)/.30)
            scene.view_settings.exposure = log2(max(1/65536, gain))
        elif motions:
            local_t = t
            i = 0
            while i < len(motions)-1 and local_t >= motions[i].duration:
                local_t -= motions[i].duration
                i += 1
            motion = motions[i]
            motion.apply(local_t)
            posture, angle = "standing", 15 if clip == "dance" else (28 if i == 0 else 14)
            root = solver._solved(b("ROOT_bind")).translation
            gain = ease(local_t/.24)*ease((motion.duration-local_t)/.24)
            scene.view_settings.exposure = log2(max(1/65536, gain))
        else:
            sampler = sample_jannik if revised else sample_case
            posture, angle = sampler(solver, case, t, args.bpm)
        if revised:
            solver.update_shoulder_fairing(solver._solved)
        if floor_corrective is not None:
            floor_corrective.value = float(posture == "floor")
        solver.deformation_preview(preserve_volume=revised or posture != "floor")
        if revised and clip == "sitzstudie":
            # The mat and chair are separate shots, not a teleporting pose.
            gain = ease((lengths["crossleg"] - t) / .32) if case == "crossleg" else ease(t / .32)
            scene.view_settings.exposure = log2(max(1/65536, gain))
        camera_setup(cam, posture, angle)
        if revised and posture == "floor":
            cam.location.y -= .17
            cam.location.z += .14
            aim(cam, (0, -.17, .61))
            cam.data.ortho_scale = 2.03
        elif revised and posture == "reclined":
            # Keep the fullest reach inside the cylinder's portrait margin.
            cam.data.ortho_scale = 2.28
        if motions or sequence is not None:
            if sequence is not None:
                follow, span, light_follow = .9, 3.45, .8
            else:
                follow = .95 if clip == "dance" else .85
                span = 3.42 if clip == "dance" else 2.59
                light_follow = .78
            cam.location += Vector((root.x, root.y, 0)) * follow
            cam.data.ortho_scale = span
            # Keep a soft key on the performer as they move downstage.
            travel = Vector((root.x, root.y, 0)) * light_follow
            for lamp, home in lighting:
                lamp.location = home + travel
        if args.detail:
            jannik_still_detail(cam, args.detail)
        for object_ in chair:
            object_.hide_render = posture != "reclined"
        mat.hide_render = posture != "floor"
        if cushion is not None:
            cushion.hide_render = posture != "floor"
        if groom is not None:
            bpy.context.view_layer.update()
            groom.sync(bpy.context.evaluated_depsgraph_get())

    sc.render.use_lock_interface = True
    # Blender logs handler failures without necessarily failing the render;
    # validate the first setup directly and surface any later failure too.
    frame(sc)
    frame_errors = []

    def checked_frame(scene, *_):
        try:
            frame(scene)
        except Exception as error:
            frame_errors.append(error)
            raise

    bpy.app.handlers.frame_change_pre.append(checked_frame)
    sc.render.use_file_extension = False
    if args.still is not None:
        sc.render.image_settings.file_format = "PNG"
        sc.render.filepath = str(args.out)
        sc.frame_set(round(args.still * FPS) + 1)
        bpy.ops.render.render(write_still=True)
    else:
        sc.render.image_settings.media_type = "VIDEO"
        sc.render.image_settings.file_format = "FFMPEG"
        sc.render.ffmpeg.format = "MPEG4"
        sc.render.ffmpeg.codec = "H264"
        sc.render.ffmpeg.constant_rate_factor = "HIGH"
        sc.render.ffmpeg.ffmpeg_preset = "REALTIME"
        sc.render.filepath = str(args.out)
        sc.frame_start, sc.frame_end = 1, round(lengths[clip] * FPS)
        if args.frames is not None:
            sc.frame_end = min(sc.frame_end, args.frames)
        sc.frame_set(1)
        bpy.ops.render.render(animation=True)
    if frame_errors:
        raise RuntimeError("Fehler beim Animationssampling.") from frame_errors[0]
    if sha256(path.read_bytes()).digest() != digest:
        raise RuntimeError("Die Basisdatei hat sich während des Renderns geändert.")
    if not args.out.is_file():
        raise FileNotFoundError(args.out)
    print("VORSCHAU", args.out.name, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--avatar", default="jannik_schumann", choices=AVATARS)
    p.add_argument("--clip", choices=("crossleg", "arms", "dance", "sitzstudie", "alltag", "exercise"), required=True)
    p.add_argument("--mocap", type=Path, action="append", help="CMU-BVH; Reihenfolge = Shot-Reihenfolge")
    p.add_argument("--mocap-start", default=.01, type=float, help="Quellsekunde für den Shotbeginn (nach T-Pose)")
    p.add_argument("--mocap-trim", action="append", default=[], metavar="START:ENDE",
                   help="Übungssequenz: Quellfenster in Sekunden je --mocap")
    p.add_argument("--mocap-crossfade", default=1.2, type=float,
                   help="Übungssequenz: überblendete Übergangsdauer in Sekunden")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--bpm", default=110., type=float)
    p.add_argument("--scale", default=100, type=int, choices=range(20, 101))
    p.add_argument("--engine", default="BLENDER_EEVEE", choices=("BLENDER_EEVEE", "CYCLES"))
    p.add_argument("--still", type=float)
    p.add_argument("--detail", choices=("schneidersitz", "achseln", "haare", "portrait", "iris", "fusskontakt"))
    p.add_argument("--frames", type=int)
    hair_flags = p.add_mutually_exclusive_group()
    hair_flags.add_argument("--no-hair", action="store_true", help="Jannik: Haut- und Kontaktprüfung ohne 3D-Haare")
    hair_flags.add_argument("--no-axilla-hair", action="store_true", help="Nur die Achselfasern für die Mesh-Prüfung ausblenden")
    p.add_argument("--original-colour", action="store_true", help="Jannik: ungeänderte Atlasfarben zum Vergleich")
    render(p.parse_args(sys.argv[sys.argv.index("--") + 1:]))

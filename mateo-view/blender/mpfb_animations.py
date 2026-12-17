"""Procedural Idle + Wave actions for the MPFB game_engine rig (MATEO VIEW) — v2.

Drop-in replacement for blender/mpfb_animations.py.

Changes vs. v1 (root cause of the "kink"):
  * The v1 arm used a q_total/"_basis" framework whose invariant
    (world == q_total @ rest) only holds for identity rest rotations, so the
    elbow was left with an acute interior angle (~48 deg, a sharp "V") and the
    supination helper ``_twist_for_max_forward`` maximised the +Y (backward)
    component, turning the palm away from the viewer.
  * v2 uses a correct world-orientation pose solver: every bone receives a full
    world orientation, converted to a local quaternion with the exact Blender
    pose formula (``pb.matrix = parent @ parent_rest^-1 @ bone_rest @ R_local``).
  * The left arm is built from explicit orthonormal bases (bone axis + anterior
    reference), so the forearm supination is continuous and bounded, the palm
    normal points toward the viewer (-Y) at the peak, and the elbow sits in a
    natural interior angle (~115 deg) instead of a sharp fold.
  * The wave sweep rotates the hand around the viewer axis so the palm stays
    forward while the fingers sweep, and the envelope no longer saturates into
    a frozen hold before the return.

Coordinate system (armature space, character at origin): front/viewer = -Y,
up = +Z, character's left = +X. The waving arm is "l".
"""
from __future__ import annotations

import math

import bpy
from mathutils import Matrix, Quaternion, Vector

FPS = 60
IDLE_DURATION = 8.0
WAVE_DURATION = 4.0
ARMS_BEHIND_HEAD_DURATION = 4.0

# --------------------------------------------------------------------------- helpers
def _axis_angle(axis, angle_rad):
    return Quaternion(Vector(axis).normalized(), angle_rad)


def _rest_rotations(rig):
    return {b.name: b.matrix_local.to_3x3().to_quaternion() for b in rig.data.bones}


def _basis(rest_q, q_total, q_parent):
    r = rest_q.to_matrix()
    m = r.transposed() @ q_parent.to_matrix().transposed() @ q_total.to_matrix() @ r
    return m.to_quaternion().normalized()


def _apply_pose(rig, q_map, rest_q):
    """Legacy cumulative local-rotation solver used by the Idle breathing loop."""
    parents = {b.name: (b.parent.name if b.parent else None) for b in rig.data.bones}
    totals = {}
    order = []

    def visit(bone):
        order.append(bone.name)
        for ch in bone.children:
            visit(ch)

    for b in rig.data.bones:
        if b.parent is None:
            visit(b)
    for name in order:
        par = parents[name]
        qp = totals.get(par, Quaternion((1, 0, 0, 0)))
        qt = q_map.get(name, qp)
        totals[name] = qt
        pb = rig.pose.bones[name]
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = _basis(rest_q[name], qt, qp)


def _rest_dir(rig, name):
    b = rig.data.bones[name]
    return (b.tail_local - b.head_local).normalized()


def _apply_world_pose(rig, world, rest_q):
    """Set each bone's local rotation so its world orientation == world[name].

    world: dict name -> world-orientation quaternion (missing bones keep rest).
    Uses the exact Blender pose formula:
        pb.matrix = parent_pose @ parent_rest^-1 @ bone_rest @ R_local
    """
    parents = {b.name: (b.parent.name if b.parent else None) for b in rig.data.bones}
    order = []

    def visit(bone):
        order.append(bone.name)
        for ch in bone.children:
            visit(ch)

    for b in rig.data.bones:
        if b.parent is None:
            visit(b)

    identity = Quaternion((1, 0, 0, 0))
    posed = {}
    for name in order:
        par = parents[name]
        parent_world = posed.get(par, identity) if par else identity
        parent_rest = rest_q[par] if par else identity
        w = world.get(name, rest_q[name])
        r_local = rest_q[name].inverted() @ parent_rest @ parent_world.inverted() @ w
        pb = rig.pose.bones[name]
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = r_local.normalized()
        posed[name] = w


def _key_all(rig, frame):
    for pb in rig.pose.bones:
        pb.keyframe_insert(data_path="rotation_quaternion", frame=frame)


def _set_linear(act):
    for layer in act.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for fc in bag.fcurves:
                    for kp in fc.keyframe_points:
                        kp.interpolation = "LINEAR"


def _smooth(edge0, edge1, x):
    if edge1 <= edge0:
        return 1.0 if x >= edge1 else 0.0
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def _smoother(edge0, edge1, x):
    if edge1 <= edge0:
        return 1.0 if x >= edge1 else 0.0
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def _basis_from_axes(bone_dir, ref_dir):
    """Rotation whose local +Y points along ``bone_dir`` and local +Z is as
    close as possible to ``ref_dir`` (both world/armature space)."""
    y = Vector(bone_dir).normalized()
    z = Vector(ref_dir).normalized()
    z = z - y * z.dot(y)
    if z.length < 1e-5:
        z = Vector((0, 0, 1)) - y * y.z
        if z.length < 1e-5:
            z = Vector((1, 0, 0))
    z = z.normalized()
    x = y.cross(z).normalized()
    z = x.cross(y).normalized()  # re-orthonormalize, right-handed (x = y x z)
    return Matrix((x, y, z)).transposed().to_quaternion().normalized()


def _set_fingers(world, hand_world, sfx):
    for f in ("index", "middle", "pinky", "ring", "thumb"):
        for i in (1, 2, 3):
            world[f"{f}_{i:02d}_{sfx}"] = hand_world


def _set_fingers_world(world, delta, sfx, rest_q):
    for f in ("index", "middle", "pinky", "ring", "thumb"):
        for i in (1, 2, 3):
            bn = f"{f}_{i:02d}_{sfx}"
            world[bn] = delta @ rest_q[bn]


# --------------------------------------------------------------------------- idle
def _idle_state(rig, rest_q, t):
    wb = 2 * math.pi / 4.0
    ws = 2 * math.pi / 8.0
    br = (0.5 - 0.5 * math.cos(wb * t)) ** 1.15
    sway = math.sin(ws * t + 0.5)
    sway2 = math.sin(ws * t + 1.9)
    twist = math.sin(ws * t - 0.4)
    deg = math.radians

    q = {"Root": Quaternion((1, 0, 0, 0)), "pelvis": Quaternion((1, 0, 0, 0))}
    d = _axis_angle((1, 0, 0), deg(-0.20) * br) @ _axis_angle((0, 1, 0), deg(0.30) * sway + deg(0.12) * sway2)
    q["spine_01"] = d @ q["pelvis"]
    d = _axis_angle((1, 0, 0), deg(-0.34) * br) @ _axis_angle((0, 1, 0), deg(-0.22) * sway) @ _axis_angle((0, 0, 1), deg(0.40) * twist)
    q["spine_02"] = d @ q["spine_01"]
    d = _axis_angle((1, 0, 0), deg(-0.52) * br) @ _axis_angle((0, 1, 0), deg(-0.26) * sway) @ _axis_angle((0, 0, 1), deg(-0.70) * twist)
    q["spine_03"] = d @ q["spine_02"]
    d = _axis_angle((1, 0, 0), deg(0.36) * br + deg(0.20) * math.sin(ws * t + 2.6)) @ _axis_angle((0, 0, 1), deg(0.80) * twist)
    q["neck_01"] = d @ q["spine_03"]
    d = (_axis_angle((1, 0, 0), deg(0.18) * br + deg(0.36) * math.sin(ws * t + 2.9))
         @ _axis_angle((0, 1, 0), deg(0.50) * math.sin(ws * t + 0.2))
         @ _axis_angle((0, 0, 1), deg(1.00) * math.sin(ws * t - 1.1)))
    q["head"] = d @ q["neck_01"]

    # clavicles rise with the inhale
    q["clavicle_l"] = (_axis_angle((0, 1, 0), deg(-0.65) * br) @ _axis_angle((0, 0, 1), deg(-0.22) * br)) @ q["spine_03"]
    q["clavicle_r"] = (_axis_angle((0, 1, 0), deg(0.65) * br) @ _axis_angle((0, 0, 1), deg(0.22) * br)) @ q["spine_03"]

    # relaxed arms: gentle breathing/sway, elbows/hands follow without extra rotations
    for sfx, sx in (("l", 1.0), ("r", -1.0)):
        qp = q[f"clavicle_{sfx}"]
        swing = deg(0.45) * math.sin(ws * t + (0.9 if sfx == "l" else 2.4)) + deg(0.20) * br
        extra = _axis_angle((1, 0, 0), swing * sx * 0.7) @ _axis_angle((0, 1, 0), deg(-0.28) * br * sx)
        qu = extra @ qp
        q[f"upperarm_{sfx}"] = qu
        q[f"lowerarm_{sfx}"] = qu
        q[f"hand_{sfx}"] = qu
        for f in ("index", "middle", "pinky", "ring", "thumb"):
            for i in (1, 2, 3):
                q[f"{f}_{i:02d}_{sfx}"] = qu
    return q


# --------------------------------------------------------------------------- wave
_FWD = Vector((0.0, -1.0, 0.0))          # -Y = toward the viewer
# Left-arm raised targets (armature space). "l" = character's left = +X.
_U_UP = Vector((0.94, -0.16, -0.30))     # upper arm: ~75 deg abduction, elbow just below shoulder
_F_UP = Vector((0.30, -0.10, 0.95))      # forearm: up + slightly out, elbow interior ~91 deg
_H_UP = Vector((0.10, -0.06, 0.99))      # hand: fingers point up beside the head

_AMP_SWEEP = math.radians(28.0)          # hand sweep around the viewer axis
_AMP_FORE = math.radians(7.0)            # forearm secondary swing
_PHASE_LEAD = 0.55                       # hand leads forearm (radians)


def _wave_state(rig, rest_q, t, duration=WAVE_DURATION):
    deg = math.radians
    # slower eased raise/hold/return for a fluid, less mechanical gesture
    raise_e = _smoother(0.0, 0.85, t)
    return_e = 1.0 - _smoother(2.90, duration, t)
    e = raise_e * return_e

    # three lateral waves inside the hold, with a soft amplitude window
    phase = 2.0 * math.pi * 3.0 * max(0.0, min(1.0, (t - 0.85) / 2.05))
    wamp = _smoother(0.85, 1.15, t) * (1.0 - _smoother(2.62, 2.90, t))
    wsin = math.sin(phase) * wamp
    wsin_hand = math.sin(phase + _PHASE_LEAD) * wamp

    world = {"Root": rest_q["Root"], "pelvis": rest_q["pelvis"]}
    acc = Quaternion((1, 0, 0, 0))

    def chain(name, d):
        nonlocal acc
        acc = d @ acc
        world[name] = acc @ rest_q[name]

    # modest lean toward the waving side + slight forward
    chain("spine_01", _axis_angle((1, 0, 0), deg(-0.10) * e) @ _axis_angle((0, 1, 0), deg(0.35) * e))
    chain("spine_02", _axis_angle((1, 0, 0), deg(-0.18) * e) @ _axis_angle((0, 1, 0), deg(0.50) * e))
    chain("spine_03", _axis_angle((1, 0, 0), deg(-0.24) * e) @ _axis_angle((0, 1, 0), deg(0.65) * e))
    chain("neck_01", _axis_angle((1, 0, 0), deg(0.10) * e) @ _axis_angle((0, 0, 1), deg(0.35) * e))
    d_spine3 = acc.copy()
    chain("head", _axis_angle((0, 1, 0), deg(-1.4) * e + deg(0.30) * wsin) @ _axis_angle((0, 0, 1), deg(0.70) * e))

    # clavicles lift slightly to open the shoulder. World orientations are D @ rest_q
    # where D is the accumulated armature-space rotation delta for each bone.
    d_clav_l = _axis_angle((0, -1, 0), deg(6.0) * e) @ d_spine3
    d_clav_r = _axis_angle((0, -1, 0), deg(-2.0) * e) @ d_spine3
    world["clavicle_l"] = d_clav_l @ rest_q["clavicle_l"]
    world["clavicle_r"] = d_clav_r @ rest_q["clavicle_r"]

    # --- right arm: relaxed, follows the small torso lean without any big rotation ---
    d_arm_r = _axis_angle((1, 0, 0), deg(-0.30) * e) @ d_clav_r
    for bn in ("upperarm_r", "lowerarm_r", "hand_r"):
        world[bn] = d_arm_r @ rest_q[bn]
    _set_fingers_world(world, d_arm_r, "r", rest_q)

    # --- left arm: explicit, continuous orientation solve ---
    rq_u = rest_q["upperarm_l"]
    rq_f = rest_q["lowerarm_l"]
    rq_h = rest_q["hand_l"]

    # target world orientations at full raise (anterior/palm faces -Y)
    u_world = _basis_from_axes(_U_UP, _FWD)
    f_world = _basis_from_axes(_F_UP, _FWD)
    h_world = _basis_from_axes(_H_UP, _FWD)

    # smooth blend rest -> raised (exact rest at e=0, exact target at e=1)
    u_cur = rq_u.slerp(u_world, e)
    f_cur = rq_f.slerp(f_world, e)
    h_cur = rq_h.slerp(h_world, e)

    # wave sweep around the viewer axis (-Y): palm stays forward, fingers sweep
    f_cur = _axis_angle(_FWD, _AMP_FORE * wsin * e) @ f_cur
    h_cur = _axis_angle(_FWD, _AMP_SWEEP * wsin_hand * e) @ h_cur

    world["upperarm_l"] = u_cur
    world["lowerarm_l"] = f_cur
    world["hand_l"] = h_cur
    _set_fingers(world, h_cur, "l")
    return world


def _make_action(rig, rest_q, name, duration, state_fn, fps=FPS, world_space=False):
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    rig.animation_data.action = act
    frames = int(round(duration * fps))
    for f in range(frames + 1):
        if world_space:
            world = state_fn(rig, rest_q, f / fps, duration)
            _apply_world_pose(rig, world, rest_q)
        else:
            q = state_fn(rig, rest_q, f / fps)
            _apply_pose(rig, q, rest_q)
        _key_all(rig, f)
    _set_linear(act)
    rig.animation_data.action = None
    return act


def _arms_behind_head_state(rig, rest_q, t, duration=ARMS_BEHIND_HEAD_DURATION):
    """Relaxed 'arms crossed behind the head' loop exposing both armpits.

    Elbows flare out/up, forearms fold behind the head and hands meet/cross near the
    back of the skull. Uses the same world-orientation solver as Wave.
    """
    deg = math.radians
    wb = 2.0 * math.pi / max(1e-5, duration)
    br = 0.5 - 0.5 * math.cos(wb * t)
    sway = math.sin(wb * t)

    world = {"Root": rest_q["Root"], "pelvis": rest_q["pelvis"]}
    acc = Quaternion((1, 0, 0, 0))

    def chain(name, d):
        nonlocal acc
        acc = d @ acc
        world[name] = acc @ rest_q[name]

    # open, slightly proud chest with gentle breathing loop
    chain("spine_01", _axis_angle((1, 0, 0), deg(-0.45) * br) @ _axis_angle((0, 1, 0), deg(0.20) * sway))
    chain("spine_02", _axis_angle((1, 0, 0), deg(-0.75) * br) @ _axis_angle((0, 1, 0), deg(0.25) * sway))
    chain("spine_03", _axis_angle((1, 0, 0), deg(-0.95) * br) @ _axis_angle((0, 1, 0), deg(0.30) * sway))
    d_spine3 = acc.copy()
    chain("neck_01", _axis_angle((1, 0, 0), deg(0.35) * br) @ _axis_angle((0, 0, 1), deg(0.35) * sway))
    chain("head", _axis_angle((1, 0, 0), deg(0.35) * br)
          @ _axis_angle((0, 1, 0), deg(0.35) * sway)
          @ _axis_angle((0, 0, 1), deg(0.55) * sway))

    # lift and open the shoulders so the armpits face the camera
    d_clav_l = _axis_angle((0, -1, 0), deg(13.0)) @ _axis_angle((0, 0, 1), deg(-3.0)) @ d_spine3
    d_clav_r = _axis_angle((0, -1, 0), deg(-13.0)) @ _axis_angle((0, 0, 1), deg(3.0)) @ d_spine3
    world["clavicle_l"] = d_clav_l @ rest_q["clavicle_l"]
    world["clavicle_r"] = d_clav_r @ rest_q["clavicle_r"]

    # small pose breathing: elbows/hands bob by <1 degree around the held pose
    bob = deg(0.5) * math.sin(wb * t)
    bob_q = _axis_angle((1, 0, 0), bob)
    for sfx, sx in (("l", 1.0), ("r", -1.0)):
        u_dir = (bob_q @ Vector((sx * 0.65, 0.15, 0.74))).normalized()
        f_dir = (bob_q @ Vector((-sx * 0.94, 0.21, 0.22))).normalized()
        h_dir = (bob_q @ Vector((-sx * 0.97, 0.10, 0.18))).normalized()
        u_world = _basis_from_axes(u_dir, _FWD)
        f_world = _basis_from_axes(f_dir, _FWD)
        h_world = _basis_from_axes(h_dir, _FWD)
        world[f"upperarm_{sfx}"] = u_world
        world[f"lowerarm_{sfx}"] = f_world
        world[f"hand_{sfx}"] = h_world
        _set_fingers(world, h_world, sfx)
    return world


def create_actions(rig, fps=FPS):
    """Create and return Idle (8 s loop), Wave (3.4 s) and ArmsBehindHead (4 s loop)."""
    scene = bpy.context.scene
    scene.render.fps = fps
    scene.frame_start = 0
    scene.frame_end = int(round(IDLE_DURATION * fps))
    rest_q = _rest_rotations(rig)
    if rig.animation_data is None:
        rig.animation_data_create()
    idle = _make_action(rig, rest_q, "Idle", IDLE_DURATION, _idle_state, fps, world_space=False)
    wave = _make_action(rig, rest_q, "Wave", WAVE_DURATION, _wave_state, fps, world_space=True)
    arms = _make_action(rig, rest_q, "ArmsBehindHead", ARMS_BEHIND_HEAD_DURATION,
                        _arms_behind_head_state, fps, world_space=True)
    rig.animation_data.action = idle
    if idle.slots:
        rig.animation_data.action_slot = idle.slots[0]
    scene.frame_set(0)
    return idle, wave, arms

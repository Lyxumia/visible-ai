"""Procedural Idle + Wave actions for the MPFB game_engine rig (MATEO VIEW)."""
from __future__ import annotations

import math

import bpy
from mathutils import Quaternion, Vector

FPS = 30
IDLE_DURATION = 8.0
WAVE_DURATION = 3.4


def _axis_angle(axis, angle_rad):
    return Quaternion(Vector(axis).normalized(), angle_rad)


def _rest_rotations(rig):
    return {b.name: b.matrix_local.to_3x3().to_quaternion() for b in rig.data.bones}


def _rest_dir(rig, name):
    b = rig.data.bones[name]
    return (b.tail_local - b.head_local).normalized()


def _basis(rest_q, q_total, q_parent):
    r = rest_q.to_matrix()
    m = r.transposed() @ q_parent.to_matrix().transposed() @ q_total.to_matrix() @ r
    return m.to_quaternion().normalized()


def _align(parent_total, rest_dir, target_dir):
    cur = (parent_total @ rest_dir).normalized()
    tgt = Vector(target_dir).normalized()
    return cur.rotation_difference(tgt) @ parent_total


def _apply_pose(rig, q_map, rest_q):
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


def _rot_y(v, angle):
    return (Quaternion((0, 1, 0), angle) @ Vector(v)).normalized()


def _twist_for_max_forward(palm, axis):
    a = Vector(axis).normalized()
    v = Vector(palm).normalized()
    kv = k = a.dot(v)
    A = v.y - a.y * kv
    B = a.cross(v).y
    return math.atan2(B, A)


_WAVE_UP = Vector((0.725, 0.20, -0.655)).normalized()
_WAVE_FORE = Vector((-0.16, 0.30, 0.94)).normalized()
_WAVE_HAND = Vector((-0.10, 0.26, 0.96)).normalized()


def _clamp01(x):
    return 0.0 if x < 0.0 else (1.0 if x > 1.0 else x)


def _wave_state(rig, rest_q, t, duration=WAVE_DURATION):
    deg = math.radians
    e = _smoother(0.0, 0.60, t) * (1.0 - _smoother(duration - 0.64, duration, t))
    wave_env = _smooth(0.60, 0.72, t) * (1.0 - _smooth(2.26, 2.42, t))
    ph = 2.0 * math.pi * 3.0 * _clamp01((t - 0.60) / 1.70)
    wsin = math.sin(ph) * wave_env
    wlead = math.sin(ph + 0.55) * wave_env

    q = {"Root": Quaternion((1, 0, 0, 0)), "pelvis": Quaternion((1, 0, 0, 0))}
    d = _axis_angle((0, 1, 0), deg(0.35) * e) @ _axis_angle((1, 0, 0), deg(-0.10) * e)
    q["spine_01"] = d @ q["pelvis"]
    d = _axis_angle((0, 1, 0), deg(0.60) * e + deg(0.18) * wsin) @ _axis_angle((0, 0, 1), deg(-0.70) * e)
    q["spine_02"] = d @ q["spine_01"]
    d = (_axis_angle((0, 1, 0), deg(0.85) * e + deg(0.25) * wsin) @ _axis_angle((1, 0, 0), deg(-0.25) * e)
         @ _axis_angle((0, 0, 1), deg(-1.30) * e))
    q["spine_03"] = d @ q["spine_02"]
    d = _axis_angle((0, 1, 0), deg(0.35) * e) @ _axis_angle((0, 0, 1), deg(0.60) * e) @ _axis_angle((1, 0, 0), deg(0.15) * e)
    q["neck_01"] = d @ q["spine_03"]
    d = (_axis_angle((0, 1, 0), deg(-1.55) * e + deg(0.35) * wsin) @ _axis_angle((0, 0, 1), deg(1.05) * e)
         @ _axis_angle((1, 0, 0), deg(0.55) * e))
    q["head"] = d @ q["neck_01"]
    q["clavicle_l"] = (_axis_angle((0, 1, 0), deg(-2.8) * e) @ _axis_angle((0, 0, 1), deg(1.2) * e)) @ q["spine_03"]
    q["clavicle_r"] = _axis_angle((0, 1, 0), deg(0.30) * e) @ q["spine_03"]

    # relaxed right arm
    qp = q["clavicle_r"]
    qu = _axis_angle((1, 0, 0), deg(-0.30) * e) @ qp
    q["upperarm_r"] = qu
    q["lowerarm_r"] = qu
    q["hand_r"] = qu
    for f in ("index", "middle", "pinky", "ring", "thumb"):
        for i in (1, 2, 3):
            q[f"{f}_{i:02d}_r"] = qu

    # left arm raises sideways (~48 deg abduction), elbow bends upward, forearm + hand wave
    qp = q["clavicle_l"]
    u0 = _rest_dir(rig, "upperarm_l")
    f0 = _rest_dir(rig, "lowerarm_l")
    h0 = _rest_dir(rig, "hand_l")
    cur_u = (qp @ u0).normalized()
    d_u = cur_u.slerp(_WAVE_UP, e).normalized()
    q_up = _align(qp, u0, d_u)
    q["upperarm_l"] = q_up

    lo_peak = _rot_y(_WAVE_FORE, math.radians(20.0) * wsin)
    cur_f = (q_up @ f0).normalized()
    d_f = cur_f.slerp(lo_peak, e).normalized()
    q_fore = _align(q_up, f0, d_f)

    # supination around the forearm axis so the palm faces the viewer at the wave peak
    if e > 1e-4:
        axis = (q_fore @ f0).normalized()
        ref_q_fore = _align(q_up, f0, _WAVE_FORE)
        ref_q_hand = _align(ref_q_fore, h0, _WAVE_HAND)
        palm_world = (ref_q_hand.to_matrix() @ rest_q["hand_l"].to_matrix()) @ Vector((0.0, 0.0, 1.0))
        fore_axis = (ref_q_fore.to_matrix() @ rest_q["lowerarm_l"].to_matrix()) @ Vector((0.0, 1.0, 0.0))
        twist_ref = _twist_for_max_forward(palm_world, fore_axis)
        q_fore = Quaternion(axis, twist_ref * e) @ q_fore
    q["lowerarm_l"] = q_fore

    ha_peak = _rot_y(_WAVE_HAND, math.radians(24.0) * wlead)
    cur_h = (q_fore @ h0).normalized()
    d_h = cur_h.slerp(ha_peak, e).normalized()
    q_hand = _align(q_fore, h0, d_h)
    q["hand_l"] = q_hand
    for f in ("index", "middle", "pinky", "ring", "thumb"):
        for i in (1, 2, 3):
            q[f"{f}_{i:02d}_l"] = q_hand
    return q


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


def _make_action(rig, rest_q, name, duration, state_fn, fps=FPS):
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    rig.animation_data.action = act
    frames = int(round(duration * fps))
    for f in range(frames + 1):
        q = state_fn(rig, rest_q, f / fps, duration) if state_fn is _wave_state else state_fn(rig, rest_q, f / fps)
        _apply_pose(rig, q, rest_q)
        _key_all(rig, f)
    _set_linear(act)
    rig.animation_data.action = None
    return act


def create_actions(rig, fps=FPS):
    """Create and return the Idle (8 s loop) and Wave (3.4 s) actions."""
    scene = bpy.context.scene
    scene.render.fps = fps
    scene.frame_start = 0
    scene.frame_end = int(round(IDLE_DURATION * fps))
    rest_q = _rest_rotations(rig)
    if rig.animation_data is None:
        rig.animation_data_create()
    idle = _make_action(rig, rest_q, "Idle", IDLE_DURATION, _idle_state, fps)
    wave = _make_action(rig, rest_q, "Wave", WAVE_DURATION, _wave_state, fps)
    rig.animation_data.action = idle
    if idle.slots:
        rig.animation_data.action_slot = idle.slots[0]
    scene.frame_set(0)
    return idle, wave

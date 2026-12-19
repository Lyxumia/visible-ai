"""Semantic choreography shared by the seven Sims rigs registered in Avatare/README.md.

Contract
--------
``sample`` returns a fresh, dense float dictionary with the keys in ``CONTROLS``.
Controls are absolute *semantic* values relative to an upright anatomical
neutral pose, not Blender Euler angles or bind A-pose offsets. Sides are the
avatar's own left/right. Paired body controls have ``l_``/``r_`` prefixes.

* ``pelvis_x/y/z``: translation left/back/up respectively, in fractions of
  standing body height (the avatar faces -Y). There is no accumulated travel.
  ``{pelvis,spine,head}_pitch/yaw/roll``: bend forward, turn left, tilt toward
  the left shoulder respectively, in degrees. Spine denotes the total bend
  across the torso, not an angle to apply at every spine joint.
* ``shoulder_drop/front``: upper-arm direction relative to the torso. Drop is
  elevation below the T-plane (+90 down, 0 horizontal, -90 up); front is
  azimuth from same-side lateral toward forward (+90 straight forward,
  -90 straight back, +/-180 toward the midline). In torso-relative
  (out, forward, up) coordinates the unit vector is
  ``(cos(drop)*cos(front), cos(drop)*sin(front), -sin(drop))``.
  A bind A-pose is typically near +35 drop; standing here is near +85, so
  neither value is a bone-local delta. ``shoulder_twist`` and ``hip_twist``
  are positive for anatomical external rotation; ``clavicle_elevate`` lifts
  the shoulder girdle. All are in degrees.
* ``elbow_bend`` and ``knee_flex``: positive anatomical flexion.
  ``hip_flex``: forward; ``hip_open``: away from the midline;
  ``ankle_pitch``: dorsiflexion (toes toward shin); ``wrist_pitch``:
  extension (back of hand toward forearm); ``wrist_deviate``: toward thumb;
  ``forearm_supinate``: turns the palm toward anatomical forward/up.
  All are in degrees.
* ``gaze_x/y``: eye rotation relative to head, positive left/up in degrees.
  ``jaw_open`` is 0–25 degrees; expressive, not phonemes. ``blink_l/r``,
  ``smile``, ``brow_raise``, ``l/r_finger_curl`` and ``breath`` are [0, 1]:
  open eyes -> closed lids, neutral -> full expression or finger closure,
  exhale -> inhale, respectively.

CLIPS metadata: label, category, posture (standing/chair/floor/reclined),
loop, duration (seconds or None), duration_beats (beats or None), and support
(surface intent), and hand_targets (side -> backend target ID, otherwise empty).
``contact_hand_l/r`` are optional [0, 1] IK weights for those targets; zero
means use FK only. ``head_back_l/r`` are head-relative targets just behind
the corresponding side of the skull, ``hip_side_l/r`` are pelvis-relative at
the corresponding lateral hip, and ``chin`` is head-relative beneath the chin.
The adapter supplies actual coordinates and may ignore contact hints.
BPM is used only by beat clips;
their duration in seconds is duration_beats * 60 / bpm. Chair, floor and
reclined targets assume suitable surfaces; the adapter owns retargeting, contact
IK, seat heights and collision handling. This module does not promise planted
feet or hand contact on any particular skeleton.

Track time wraps for loops and clamps for one-shots. Procedural breath/blink/gaze
use absolute clip time for non-mechanical variation, so a body loop need not
repeat the entire sample. Negative time samples time zero. Intensity is clamped
to [0, 1]; 0 keeps the clip's base posture and its static contacts with no
acting or ambient motion.
Unknown clips raise KeyError; nonfinite inputs and nonpositive BPM raise
ValueError. Callers own transitions between postures and clip clocks.
"""

from bisect import bisect_right
from math import asin, atan2, cos, degrees, isfinite, pi, radians, sin


_SIDES = ("l", "r")
_PAIRED = (
    "clavicle_elevate", "shoulder_flex", "shoulder_abduct", "shoulder_twist",
    "elbow_flex", "forearm_supinate", "wrist_extend", "wrist_deviate",
    "finger_curl", "hip_flex", "hip_abduct", "hip_twist", "knee_flex",
    "ankle_flex", "blink",
)
_AUTHOR_CONTROLS = (
    "root_x", "root_y", "root_z",
    "pelvis_pitch", "pelvis_yaw", "pelvis_roll",
    "spine_pitch", "spine_yaw", "spine_roll",
    "head_pitch", "head_yaw", "head_roll", "gaze_yaw", "gaze_pitch",
    "jaw_open", "smile", "brow_raise", "breath",
) + tuple(f"{name}_{side}" for name in _PAIRED for side in _SIDES)

_PUBLIC_PAIRED = {
    "clavicle_elevate": "clavicle_elevate",
    "shoulder_twist": "shoulder_twist",
    "elbow_flex": "elbow_bend",
    "forearm_supinate": "forearm_supinate",
    "wrist_extend": "wrist_pitch",
    "wrist_deviate": "wrist_deviate",
    "finger_curl": "finger_curl",
    "hip_flex": "hip_flex",
    "hip_abduct": "hip_open",
    "hip_twist": "hip_twist",
    "knee_flex": "knee_flex",
    "ankle_flex": "ankle_pitch",
}
_CENTRAL_ROTATIONS = _AUTHOR_CONTROLS[3:12]
_FOOT_CONTROLS = tuple(f"{side}_{name}" for side in _SIDES
                       for name in ("foot_x", "foot_y", "foot_lift"))
CONTROLS = (
    "pelvis_x", "pelvis_y", "pelvis_z", *_CENTRAL_ROTATIONS,
    "gaze_x", "gaze_y", "jaw_open", "smile", "brow_raise", "breath",
    "blink_l", "blink_r", "contact_hand_l", "contact_hand_r",
) + tuple(f"{side}_{name}" for side in _SIDES
          for name in ("shoulder_drop", "shoulder_front", *_PUBLIC_PAIRED.values())) + _FOOT_CONTROLS

_UNIT_CONTROLS = (
    "jaw_open", "smile", "brow_raise", "breath",
    "blink_l", "blink_r", "finger_curl_l", "finger_curl_r",
)
_TAU = 2 * pi


def _both(**values):
    return {f"{key}_{side}": value for key, value in values.items() for side in _SIDES}


_STAND = dict(
    pelvis_pitch=1, spine_pitch=-1, head_pitch=1,
    **_both(shoulder_abduct=5, shoulder_flex=2, elbow_flex=9,
            finger_curl=.18, hip_abduct=1, hip_twist=4, knee_flex=3),
)
_RELAXED = dict(
    _STAND, root_x=.022, pelvis_yaw=4, pelvis_roll=3, spine_yaw=-4,
    spine_roll=-4, head_roll=3, shoulder_flex_r=-4, elbow_flex_l=14,
    knee_flex_l=3, knee_flex_r=9, hip_flex_r=5, ankle_flex_r=4,
)
_SEATED = dict(
    _STAND, root_y=-.045, root_z=-.245, pelvis_pitch=-6, spine_pitch=9,
    head_pitch=-3,
)
_SEATED.update(_both(hip_flex=90, hip_abduct=9, hip_twist=7, knee_flex=94,
                     ankle_flex=4, shoulder_flex=28, shoulder_abduct=8,
                     elbow_flex=33, forearm_supinate=-30, wrist_extend=-6))
_CROSSLEG = dict(
    _SEATED, root_z=-.43, root_y=-.055, pelvis_pitch=-12, spine_pitch=20,
    head_pitch=-5, pelvis_yaw=3, spine_yaw=-3, knee_flex_l=118,
    knee_flex_r=125, ankle_flex_l=-8, ankle_flex_r=-13,
)
_CROSSLEG.update(_both(hip_flex=94, hip_abduct=45, hip_twist=55,
                        shoulder_flex=32, shoulder_abduct=18, elbow_flex=36))
_RECLINED = dict(
    _SEATED, root_z=-.275, root_y=-.085, pelvis_pitch=-21, spine_pitch=-19,
    head_pitch=20, shoulder_flex_l=14, shoulder_flex_r=20, elbow_flex_l=31,
    elbow_flex_r=40, hip_flex_l=65, hip_flex_r=71, knee_flex_l=73,
    knee_flex_r=82, ankle_flex_l=-12, ankle_flex_r=-3,
)
_BEHIND_HEAD = dict(_RECLINED, spine_pitch=-23, head_pitch=22, head_roll=4)
_BEHIND_HEAD.update(_both(
    shoulder_abduct=102, shoulder_flex=18, shoulder_twist=74, elbow_flex=119,
    forearm_supinate=-22, wrist_extend=-12, finger_curl=.32,
))
_HIPS = dict(_RELAXED, head_pitch=-1, spine_pitch=-3)
_HIPS.update(_both(shoulder_abduct=26, shoulder_flex=-13, shoulder_twist=-23,
                   elbow_flex=73, forearm_supinate=-45, wrist_extend=12,
                   wrist_deviate=13, finger_curl=.27))

_BASES = {
    "stand": _STAND,
    "relaxed": _RELAXED,
    "seated": _SEATED,
    "crossleg": _CROSSLEG,
    "reclined": _RECLINED,
    "arms_behind_head": _BEHIND_HEAD,
    "hands_hips": _HIPS,
}


def _meta(label, category, *, duration=None, beats=None, loop=True,
          posture="standing", support="floor_feet", hand_targets=None):
    return dict(label=label, category=category, posture=posture, loop=loop,
                duration=duration, duration_beats=beats, support=support,
                hand_targets={} if hand_targets is None else hand_targets)


CLIPS = {
    "stand": _meta("Natural stand", "pose", duration=8),
    "weight_shift": _meta("Transfer weight", "pose", duration=8),
    "relaxed": _meta("Relaxed stand", "pose", duration=8),
    "seated": _meta("Chair sit", "pose", posture="chair", duration=8,
                    support="seat_feet"),
    "crossleg": _meta("Cross-legged on floor", "pose", posture="floor",
                      duration=8, support="floor_seat_legs"),
    "reclined": _meta("Reclined", "pose", posture="reclined", duration=8,
                      support="seat_back_feet"),
    "arms_behind_head": _meta("Reclined, arms behind head", "pose",
                              posture="reclined", duration=8, support="seat_back_feet",
                              hand_targets={"l": "head_back_l", "r": "head_back_r"}),
    "hands_hips": _meta("Hands on hips", "pose", duration=8,
                       hand_targets={"l": "hip_side_l", "r": "hip_side_r"}),
    "stretch": _meta("Overhead stretch", "gesture", duration=5.8, loop=False),
    "yoga_flow": _meta("Standing yoga flow", "exercise", duration=12),
    "calisthenics_flow": _meta("Mobility and squat flow", "exercise", duration=12),
    "stretch_flow": _meta("Neck, shoulder and side stretch flow", "exercise", duration=12),
    "balance_flow": _meta("One-leg balance flow", "exercise", duration=12),
    "dance_groove": _meta("Planted groove", "dance", beats=4),
    "dance_step_touch": _meta("Side step-touch", "dance", beats=8,
                              support="alternating_feet"),
    "greet": _meta("Greeting wave", "social", duration=3.1, loop=False),
    "farewell": _meta("Parting wave", "social", duration=3.5, loop=False),
    "talk": _meta("Conversational emphasis", "social", duration=5.8),
    "listen": _meta("Attentive listening", "social", duration=6.4),
    "laugh": _meta("Laugh and recover", "social", duration=3.5, loop=False),
    "think": _meta("Thinking pause", "social", duration=5.6, loop=False,
                   hand_targets={"r": "chin"}),
    "breath": _meta("Quiet breathing", "ambient", duration=5.2),
    "blink": _meta("Single blink", "ambient", duration=.48, loop=False),
    "gaze": _meta("Look aside and back", "ambient", duration=4.2, loop=False),
}


def _frames(*keys):
    """Compile sparse additive poses; omissions at each key mean zero."""
    times, poses = zip(*keys)
    channels = tuple(sorted(set().union(*poses)))
    return times, {name: tuple(pose.get(name, 0.) for pose in poses) for name in channels}


def _wave(*, arm=0, wrist=0, elbow=0, **extra):
    return dict(
        shoulder_flex_r=.37 * arm, shoulder_abduct_r=.53 * arm,
        shoulder_twist_r=.34 * arm, elbow_flex_r=elbow,
        forearm_supinate_r=25 * arm / 100, wrist_deviate_r=wrist,
        finger_curl_r=-.15 * arm / 100, **extra,
    )


def _reach(amount, **extra):
    return dict(**_both(shoulder_flex=140 * amount, shoulder_abduct=27 * amount,
                        elbow_flex=20 * amount, clavicle_elevate=11 * amount,
                        wrist_extend=13 * amount, finger_curl=-.13 * amount),
                **extra)


def _step(side, *, lift=0, travel=0, transfer=0, accent=0):
    sign = 1 if side == "l" else -1
    other = "r" if side == "l" else "l"
    return {
        "root_x": sign * transfer, "root_z": -.009 * accent + .007 * lift,
        "pelvis_roll": 4 * sign * accent, "pelvis_yaw": 8 * sign * transfer / .065,
        "spine_roll": -6 * sign * accent, "spine_yaw": -7 * sign * accent,
        "head_roll": 3 * sign * accent, "head_yaw": 3 * sign * accent,
        f"hip_abduct_{side}": 18 * travel, f"hip_abduct_{other}": -5 * travel,
        f"hip_flex_{side}": 15 * lift, f"knee_flex_{side}": 30 * lift,
        f"ankle_flex_{side}": 12 * lift - 5 * travel, f"knee_flex_{other}": 8 * accent,
        f"shoulder_flex_{side}": -16 * accent,
        f"shoulder_flex_{other}": 25 * accent, f"elbow_flex_{side}": 37 * accent,
        f"elbow_flex_{other}": 49 * accent, f"shoulder_abduct_{other}": 11 * accent,
    }


def _merge(base, extra):
    return {**base, **extra}


def _arms_overhead(amount=1., **extra):
    return _merge(_both(shoulder_flex=166 * amount, shoulder_abduct=22 * amount,
                        elbow_flex=12 * amount, clavicle_elevate=12 * amount,
                        wrist_extend=6 * amount, finger_curl=-.08 * amount), extra)


def _arms_forward(amount=1., **extra):
    return _merge(_both(shoulder_flex=84 * amount, shoulder_abduct=9 * amount,
                        elbow_flex=14 * amount, forearm_supinate=6 * amount,
                        finger_curl=.06), extra)


def _prayer(amount=1., **extra):
    return _merge(_both(shoulder_flex=160 * amount, shoulder_abduct=28 * amount,
                        shoulder_twist=8 * amount, elbow_flex=106 * amount,
                        forearm_supinate=76 * amount, wrist_extend=8 * amount,
                        finger_curl=.2 * amount, clavicle_elevate=8 * amount), extra)


def _forward_fold(amount=1., **extra):
    return _merge(dict(
        root_z=-.15 * amount, root_y=.03 * amount,
        pelvis_pitch=32 * amount, spine_pitch=44 * amount, head_pitch=12 * amount,
        **_both(hip_flex=82 * amount, knee_flex=14 * amount, ankle_flex=15 * amount,
                shoulder_flex=110 * amount, shoulder_abduct=11 * amount,
                elbow_flex=16 * amount, forearm_supinate=8 * amount,
                wrist_extend=8 * amount, finger_curl=.22 * amount)), extra)


def _half_lift(amount=1., **extra):
    return _merge(dict(
        root_z=-.08 * amount, root_y=.025 * amount,
        pelvis_pitch=17 * amount, spine_pitch=21 * amount, head_pitch=-11 * amount,
        **_both(hip_flex=61 * amount, knee_flex=18 * amount, ankle_flex=10 * amount,
                shoulder_flex=83 * amount, shoulder_abduct=10 * amount,
                elbow_flex=8 * amount, finger_curl=.1 * amount)), extra)


def _lunge(front, **extra):
    back = "r" if front == "l" else "l"
    sign = 1 if front == "l" else -1
    return _merge(dict(
        root_x=-sign * .028, root_y=.02, root_z=-.10,
        pelvis_pitch=8, spine_pitch=4, pelvis_yaw=-sign * 6, spine_yaw=sign * 6,
        **{f"hip_flex_{front}": 92., f"knee_flex_{front}": 96.,
           f"ankle_flex_{front}": 12., f"hip_flex_{back}": -8.,
           f"knee_flex_{back}": 12., f"ankle_flex_{back}": -18.,
           f"hip_abduct_{back}": 5.}), extra)


def _squat(depth=1., **extra):
    return _merge(dict(
        root_z=-.235 * depth, root_y=.058 * depth,
        pelvis_pitch=21 * depth, spine_pitch=24 * depth, head_pitch=-11 * depth,
        **_both(hip_flex=92 * depth, knee_flex=104 * depth, ankle_flex=27 * depth,
                hip_abduct=14 * depth, hip_twist=8 * depth)), extra)


def _cross_body(side, **extra):
    holding = "r" if side == "l" else "l"
    sign = 1 if side == "l" else -1
    return _merge(dict(
        spine_yaw=-sign * 7, head_yaw=sign * 10,
        **{f"shoulder_flex_{side}": 82., f"shoulder_abduct_{side}": -28.,
           f"shoulder_twist_{side}": 38., f"elbow_flex_{side}": 84.,
           f"shoulder_flex_{holding}": 74., f"shoulder_abduct_{holding}": -16.,
           f"elbow_flex_{holding}": 96., f"forearm_supinate_{holding}": 22.,
           f"finger_curl_{holding}": .28}), extra)


def _side_bend(side, **extra):
    sign = 1 if side == "l" else -1
    other = "r" if side == "l" else "l"
    return _merge(dict(
        root_x=-sign * .016, pelvis_roll=sign * 4., spine_roll=sign * 20.,
        spine_pitch=2., head_roll=sign * 6.,
        **{f"shoulder_flex_{side}": 164., f"shoulder_abduct_{side}": 26.,
           f"clavicle_elevate_{side}": 9., f"elbow_flex_{side}": 15.,
           f"shoulder_flex_{other}": 8., f"shoulder_abduct_{other}": 12.,
           f"elbow_flex_{other}": 14.}), extra)


def _knee_lift(side, **extra):
    stand = 1 if side == "r" else -1
    standing = "l" if side == "r" else "r"
    return _merge(dict(
        root_x=stand * .03, root_z=.003, pelvis_roll=stand * 3.5,
        spine_roll=-stand * 4.5,
        **_both(shoulder_abduct=52, shoulder_flex=10, elbow_flex=16,
                forearm_supinate=14),
        **{f"hip_flex_{side}": 36., f"knee_flex_{side}": 62.,
           f"ankle_flex_{side}": -6., f"hip_abduct_{side}": 8.,
           f"knee_flex_{standing}": 3.}), extra)


def _tree(side, **extra):
    stand = 1 if side == "r" else -1
    standing = "l" if side == "r" else "r"
    return _merge(dict(
        root_x=stand * .041, root_z=.002, root_y=.005,
        pelvis_roll=stand * 4.5, spine_roll=-stand * 5., head_roll=-stand * 2.,
        **{f"hip_abduct_{side}": 34., f"hip_twist_{side}": 38.,
           f"hip_flex_{side}": 42., f"knee_flex_{side}": 108.,
           f"ankle_flex_{side}": 12., f"knee_flex_{standing}": 2.,
           f"ankle_flex_{standing}": 2.}), extra)


_K = {
    "yoga_flow": _frames(
        (0, {}),
        (1.5, _arms_overhead(1, spine_pitch=-7, head_pitch=-6, root_z=.012,
                             **_both(hip_flex=2, knee_flex=2))),
        (2.9, _forward_fold(1)),
        (4.1, _half_lift(1)),
        (5.5, _arms_overhead(1, **_lunge("l"))),
        (6.5, _arms_overhead(1, **_lunge("l", root_z=-.105, pelvis_pitch=10))),
        (7.6, _arms_overhead(1, **_lunge("r"))),
        (8.6, _arms_overhead(1, **_lunge("r", root_z=-.105, pelvis_pitch=10))),
        (9.7, _forward_fold(.92)),
        (11.0, _half_lift(.9)),
        (12, {}),
    ),
    "calisthenics_flow": _frames(
        (0, {}),
        (1.2, {**_squat(.28), **_arms_forward(1)}),
        (2.4, {**_squat(.72), **_arms_forward(1, **_both(elbow_flex=18))}),
        (3.5, {**_squat(1, spine_pitch=28, head_pitch=-13, knee_flex_l=108,
                        knee_flex_r=106),
               **_arms_forward(1, **_both(elbow_flex=24, forearm_supinate=30,
                                                 finger_curl=.2))}),
        (5.0, {**_squat(.97, root_z=-.228, pelvis_roll=2, spine_roll=-2,
                        spine_pitch=27, head_pitch=-12, knee_flex_l=107,
                        knee_flex_r=105),
               **_arms_forward(1, **_both(elbow_flex=25, forearm_supinate=32,
                                                 finger_curl=.22))}),
        (6.2, {**_squat(.55), **_arms_forward(1, **_both(elbow_flex=16))}),
        (7.3, {**_squat(.08), **_arms_forward(.6)}),
        (8.0, _arms_overhead(1, root_z=.012, spine_pitch=-6, head_pitch=-6,
                             **_both(ankle_flex=-8, knee_flex=2))),
        (9.1, _side_bend("l")),
        (10.2, _side_bend("r")),
        (11.2, {**_squat(.07), **_arms_forward(.38)}),
        (12, {}),
    ),
    "stretch_flow": _frames(
        (0, {}),
        (1.3, dict(head_roll=25, head_yaw=-8, head_pitch=4, spine_roll=-3,
                   root_x=-.008,
                   **_both(shoulder_abduct=4, shoulder_flex=2, elbow_flex=8))),
        (2.7, dict(head_roll=-25, head_yaw=8, head_pitch=4, spine_roll=3,
                   root_x=.008,
                   **_both(shoulder_abduct=4, shoulder_flex=2, elbow_flex=8))),
        (3.9, _cross_body("r")),
        (5.2, _cross_body("l")),
        (6.5, _side_bend("l")),
        (7.8, _side_bend("r")),
        (9.2, _forward_fold(.78)),
        (10.6, _half_lift(.82)),
        (12, {}),
    ),
    "balance_flow": _frames(
        (0, {}),
        (1.4, _knee_lift("r")),
        (2.9, {**_tree("r"), **_prayer(1)}),
        (4.5, {**_tree("r", root_x=.038, pelvis_roll=3.5, spine_roll=-6,
                       head_roll=-3), **_prayer(1)}),
        (5.9, dict(root_x=.014, root_z=-.004, hip_flex_r=14, knee_flex_r=28,
                   hip_abduct_r=6, knee_flex_l=4,
                   **_both(shoulder_abduct=30, shoulder_flex=8, elbow_flex=14))),
        (7.2, _knee_lift("l")),
        (8.5, {**_tree("l"), **_prayer(1)}),
        (9.7, {**_tree("l", root_x=-.037, pelvis_roll=-3.5, spine_roll=6,
                       head_roll=3), **_prayer(1)}),
        (10.8, dict(root_x=-.018, root_z=-.004, hip_flex_l=18, knee_flex_l=36,
                    hip_abduct_l=12, hip_twist_l=10, knee_flex_r=4,
                    spine_roll=2,
                    **_both(shoulder_abduct=18, shoulder_flex=5, elbow_flex=30))),
        (12, {}),
    ),
    "weight_shift": _frames(
        (0, {}),
        (1.45, dict(root_x=.041, root_z=-.006, pelvis_roll=5, pelvis_yaw=4,
                    spine_roll=-6, head_roll=2, knee_flex_l=2, knee_flex_r=11,
                    hip_flex_r=7, ankle_flex_r=4, shoulder_flex_l=-4)),
        (2.9, dict(root_x=.038, pelvis_roll=4, pelvis_yaw=3, spine_roll=-5,
                   head_roll=3, knee_flex_r=9, hip_flex_r=5, ankle_flex_r=3)),
        (4.1, {}),
        (5.7, dict(root_x=-.037, root_z=-.007, pelvis_roll=-4, pelvis_yaw=-5,
                   spine_roll=5, head_roll=-2, knee_flex_l=10, hip_flex_l=8,
                   ankle_flex_l=5, elbow_flex_l=6)),
        (6.7, dict(root_x=-.034, pelvis_roll=-3, pelvis_yaw=-4, spine_roll=4,
                   head_roll=-2, knee_flex_l=8, hip_flex_l=6, ankle_flex_l=3)),
        (8, {}),
    ),
    "stretch": _frames(
        (0, {}), (.34, dict(head_pitch=5, spine_pitch=5, elbow_flex_l=14,
                            elbow_flex_r=19, shoulder_flex_r=11)),
        (1.15, _reach(.58, head_pitch=-8, spine_pitch=-6, root_z=.006)),
        (2.1, _reach(1, head_pitch=-11, spine_pitch=-12, root_z=.014,
                     ankle_flex_l=-4, ankle_flex_r=-4)),
        (3.15, _reach(.96, spine_pitch=-10, spine_roll=-8, head_roll=4,
                      root_x=-.014, root_z=.011)),
        (3.85, _reach(.9, spine_pitch=-7, spine_roll=6, head_roll=-3, root_x=.012)),
        (4.8, _reach(.29, spine_pitch=4, head_pitch=5)),
        (5.8, {}),
    ),
    "dance_groove": _frames(
        (0, dict(root_x=.024, root_z=-.026, pelvis_yaw=10, pelvis_roll=6,
                 spine_yaw=-12, spine_roll=-7, head_yaw=8, shoulder_flex_l=26,
                 shoulder_flex_r=-10, elbow_flex_l=54, elbow_flex_r=33,
                 knee_flex_l=19, knee_flex_r=22, ankle_flex_l=8, ankle_flex_r=9)),
        (.5, dict(root_x=.012, root_z=.002, pelvis_yaw=4, spine_yaw=-6,
                  shoulder_flex_l=16, elbow_flex_l=45, elbow_flex_r=37,
                  shoulder_abduct_r=13, knee_flex_l=5, knee_flex_r=7)),
        (1, dict(root_x=-.027, root_z=-.028, pelvis_yaw=-11, pelvis_roll=-6,
                 spine_yaw=13, spine_roll=8, head_yaw=-7, shoulder_flex_l=-9,
                 shoulder_flex_r=28, elbow_flex_l=31, elbow_flex_r=57,
                 knee_flex_l=23, knee_flex_r=18, ankle_flex_l=10, ankle_flex_r=7)),
        (1.5, dict(root_x=-.01, elbow_flex_l=36, elbow_flex_r=46, knee_flex_r=8)),
        (2, dict(root_x=.027, root_z=-.031, pelvis_yaw=8, pelvis_roll=7,
                 spine_yaw=-10, spine_roll=-9, head_roll=5, shoulder_abduct_l=24,
                 shoulder_flex_l=22, elbow_flex_l=61, elbow_flex_r=35,
                 knee_flex_l=22, knee_flex_r=25, ankle_flex_l=9, ankle_flex_r=10)),
        (2.5, dict(root_x=.01, root_z=.003, head_pitch=-4, shoulder_flex_l=12,
                   elbow_flex_l=38, elbow_flex_r=42, knee_flex_r=6)),
        (3, dict(root_x=-.025, root_z=-.024, pelvis_yaw=-9, pelvis_roll=-6,
                 spine_yaw=12, spine_roll=7, head_pitch=7, shoulder_abduct_r=22,
                 shoulder_flex_r=34, elbow_flex_l=32, elbow_flex_r=60,
                 knee_flex_l=21, knee_flex_r=18, ankle_flex_l=9, ankle_flex_r=7)),
        (3.5, dict(root_x=-.008, elbow_flex_l=42, elbow_flex_r=35, knee_flex_l=8)),
        (4, dict(root_x=.024, root_z=-.026, pelvis_yaw=10, pelvis_roll=6,
                 spine_yaw=-12, spine_roll=-7, head_yaw=8, shoulder_flex_l=26,
                 shoulder_flex_r=-10, elbow_flex_l=54, elbow_flex_r=33,
                 knee_flex_l=19, knee_flex_r=22, ankle_flex_l=8, ankle_flex_r=9)),
    ),
    "dance_step_touch": _frames(
        (0, _step("r", accent=.35)),
        (.48, _step("l", lift=1, travel=.75, transfer=.019, accent=.48)),
        (1, _step("l", travel=1, transfer=.058, accent=1)),
        (1.47, _step("r", lift=.74, travel=-.35, transfer=-.061, accent=.46)),
        (2, _step("l", travel=.23, transfer=.054, accent=.86)),
        (2.49, _step("r", lift=1, travel=.71, transfer=.022, accent=.58)),
        (3, _step("r", travel=1, transfer=.061, accent=1)),
        (3.48, _step("l", lift=.77, travel=-.34, transfer=-.062, accent=.49)),
        (4, _step("r", travel=.24, transfer=.054, accent=.84)),
        (4.51, _step("l", lift=.93, travel=.81, transfer=.022, accent=.54)),
        (5, _step("l", travel=1, transfer=.063, accent=1.09)),
        (5.49, _step("r", lift=.83, travel=-.4, transfer=-.063, accent=.42)),
        (6, _step("l", travel=.2, transfer=.053, accent=.92)),
        (6.47, _step("r", lift=.95, travel=.75, transfer=.019, accent=.56)),
        (7, _step("r", travel=1, transfer=.059, accent=1.04)),
        (7.5, _step("l", lift=.75, travel=-.35, transfer=-.04, accent=.45)),
        (8, _step("r", accent=.35)),
    ),
    "greet": _frames(
        (0, {}), (.23, dict(brow_raise=.48, smile=.27, head_pitch=-4, head_yaw=-5)),
        (.68, _wave(arm=100, wrist=-13, elbow=100, smile=.66, head_roll=-5,
                    spine_yaw=-8, root_x=-.014, brow_raise=.35)),
        (.95, _wave(arm=102, wrist=20, elbow=107, smile=.73, head_pitch=4,
                    spine_yaw=-6, root_x=-.017)),
        (1.21, _wave(arm=98, wrist=-21, elbow=94, smile=.7, head_pitch=7,
                     spine_yaw=-5, root_x=-.016)),
        (1.46, _wave(arm=98, wrist=17, elbow=99, smile=.69, head_pitch=2,
                     spine_yaw=-4, root_x=-.015)),
        (1.71, _wave(arm=85, wrist=-12, elbow=90, smile=.61, head_roll=-3)),
        (2.18, _wave(arm=37, wrist=4, elbow=39, smile=.42)),
        (3.1, {}),
    ),
    "farewell": _frames(
        (0, {}), (.36, dict(head_yaw=-9, spine_yaw=-9, root_x=-.016, smile=.3)),
        (.91, _wave(arm=80, wrist=-15, elbow=86, smile=.59, head_roll=8,
                    spine_yaw=-14, root_x=-.026)),
        (1.28, _wave(arm=80, wrist=18, elbow=79, smile=.61, head_pitch=4,
                    spine_yaw=-16, root_x=-.03)),
        (1.67, _wave(arm=72, wrist=-14, elbow=80, smile=.54, head_pitch=8,
                    spine_yaw=-18, root_x=-.031)),
        (2.05, _wave(arm=58, wrist=11, elbow=64, smile=.45, head_yaw=-9,
                    spine_yaw=-17, root_x=-.027)),
        (2.58, dict(smile=.3, head_yaw=-16, gaze_yaw=-15, spine_yaw=-10)),
        (3.5, {}),
    ),
    "talk": _frames(
        (0, {}), (.42, dict(brow_raise=.44, head_pitch=-5, head_yaw=5,
                            shoulder_flex_r=18, elbow_flex_r=46, jaw_open=.09)),
        (.94, dict(spine_pitch=6, spine_yaw=-6, head_pitch=6, shoulder_flex_r=34,
                   shoulder_abduct_r=11, elbow_flex_r=74, forearm_supinate_r=54,
                   wrist_extend_r=13, finger_curl_r=-.14, jaw_open=.12)),
        (1.46, dict(head_yaw=-5, shoulder_flex_r=19, elbow_flex_r=50,
                    forearm_supinate_r=25, smile=.19)),
        (2.17, dict(head_roll=5, gaze_yaw=11, elbow_flex_r=19, brow_raise=.16)),
        (2.75, dict(root_x=.014, spine_yaw=7, head_pitch=-6, shoulder_flex_l=25,
                    elbow_flex_l=54, forearm_supinate_l=41, jaw_open=.09)),
        (3.35, dict(root_x=.022, spine_pitch=5, spine_yaw=9, head_pitch=6,
                    shoulder_flex_l=40, shoulder_abduct_l=16, elbow_flex_l=50,
                    forearm_supinate_l=60, wrist_extend_l=8, finger_curl_l=-.1,
                    jaw_open=.15, smile=.29)),
        (4.2, dict(head_yaw=5, shoulder_flex_l=9, elbow_flex_l=23, smile=.15)),
        (4.85, dict(head_pitch=4, smile=.08)),
        (5.8, {}),
    ),
    "listen": _frames(
        (0, {}), (.61, dict(spine_pitch=5, head_pitch=-4, head_roll=-7, smile=.09)),
        (1.51, dict(spine_pitch=6, head_pitch=8, head_roll=-6, brow_raise=.22)),
        (1.83, dict(spine_pitch=5, head_pitch=-2, head_roll=-5)),
        (2.13, dict(spine_pitch=5, head_pitch=6, head_roll=-5, smile=.2)),
        (2.59, dict(spine_pitch=4, head_pitch=1, head_roll=-3, smile=.24)),
        (3.85, dict(head_roll=6, head_yaw=4, gaze_yaw=-5, brow_raise=.19)),
        (4.88, dict(head_roll=4, head_pitch=4, smile=.15)),
        (6.4, {}),
    ),
    "laugh": _frames(
        (0, {}), (.31, dict(smile=.66, brow_raise=.42, head_pitch=-9, jaw_open=.22)),
        (.68, dict(smile=1, jaw_open=.61, head_pitch=-13, spine_pitch=-7,
                   clavicle_elevate_l=7, clavicle_elevate_r=9, elbow_flex_r=28)),
        (1.16, dict(smile=.96, jaw_open=.5, head_pitch=9, spine_pitch=16,
                    root_z=-.022, shoulder_flex_r=31, elbow_flex_r=55,
                    knee_flex_l=9, knee_flex_r=13)),
        (1.63, dict(smile=.88, jaw_open=.42, head_pitch=8, head_roll=6,
                    spine_pitch=13, shoulder_flex_r=29, elbow_flex_r=56)),
        (2.21, dict(smile=.63, jaw_open=.27, spine_pitch=6, head_roll=-4,
                    shoulder_flex_r=21, elbow_flex_r=35)),
        (2.8, dict(smile=.38, head_pitch=-3, brow_raise=.12)),
        (3.5, {}),
    ),
    "think": _frames(
        (0, {}), (.41, dict(gaze_yaw=16, gaze_pitch=12, brow_raise=.31, head_roll=6)),
        (1.21, dict(gaze_yaw=19, gaze_pitch=9, head_yaw=7, head_pitch=5,
                    shoulder_flex_r=45, shoulder_abduct_r=-4, shoulder_twist_r=-17,
                    elbow_flex_r=112, forearm_supinate_r=-22, wrist_extend_r=11,
                    finger_curl_r=.25, contact_hand_r=.83)),
        (2.6, dict(gaze_yaw=13, gaze_pitch=5, head_yaw=9, head_roll=7,
                   shoulder_flex_r=48, shoulder_abduct_r=-5, shoulder_twist_r=-20,
                   elbow_flex_r=115, forearm_supinate_r=-21, wrist_extend_r=13,
                   finger_curl_r=.27, contact_hand_r=1.)),
        (3.43, dict(gaze_yaw=-3, gaze_pitch=-8, head_pitch=9, head_roll=7,
                    shoulder_flex_r=46, shoulder_abduct_r=-5, shoulder_twist_r=-19,
                    elbow_flex_r=114, forearm_supinate_r=-19, wrist_extend_r=12,
                    finger_curl_r=.28, contact_hand_r=.94)),
        (4.32, dict(gaze_yaw=-6, head_pitch=3, shoulder_flex_r=20, elbow_flex_r=51,
                    brow_raise=.3, smile=.2)),
        (5.6, {}),
    ),
    "blink": _frames(
        (0, {}), (.105, {}), (.174, dict(blink_l=1, blink_r=.96)),
        (.191, dict(blink_l=.98, blink_r=1)), (.34, {}), (.48, {}),
    ),
    "gaze": _frames(
        (0, {}), (.34, dict(gaze_yaw=21, gaze_pitch=6)),
        (.71, dict(gaze_yaw=14, gaze_pitch=4, head_yaw=15, head_pitch=-3)),
        (1.59, dict(gaze_yaw=11, gaze_pitch=3, head_yaw=16, head_roll=4)),
        (2.06, dict(gaze_yaw=-17, gaze_pitch=-9, head_yaw=12, head_roll=3)),
        (2.63, dict(gaze_yaw=-11, gaze_pitch=-5, head_yaw=-13, head_pitch=5)),
        (3.14, dict(gaze_yaw=6, gaze_pitch=1, head_yaw=-11, head_pitch=3)),
        (4.2, {}),
    ),
}


def _ease(value):
    return value * value * (3 - 2 * value)


def _track(track, time):
    times, channels = track
    i = max(0, min(bisect_right(times, time) - 1, len(times) - 2))
    fraction = _ease((time - times[i]) / (times[i + 1] - times[i]))
    return {name: values[i] + fraction * (values[i + 1] - values[i])
            for name, values in channels.items()}


def _pulse(time, start, attack, release):
    age = time - start
    if not 0 < age < attack + release:
        return 0.
    return _ease(age / attack) if age < attack else _ease(1 - (age - attack) / release)


# Irregular blink spacing, including a double blink; modulo keeps random access
# cheap while guaranteeing the same result regardless of sample order.
_BLINKS = (1.41, 5.36, 8.29, 8.66, 13.82, 17.45, 22.17, 26.81)
_GLANCES = _frames(
    (0, {}), (.71, {}),
    (.89, dict(gaze_yaw=2.7, gaze_pitch=.8)),
    (1.61, dict(gaze_yaw=2.5, gaze_pitch=.9)),
    (1.82, {}),
    (3.12, dict(gaze_yaw=-1.2)),
    (3.29, dict(gaze_yaw=-3.5, gaze_pitch=-1.3)),
    (3.87, dict(gaze_yaw=-3.1, gaze_pitch=-1.4)),
    (4.12, {}),
    (5.6, {}), (5.81, dict(gaze_yaw=1.7, gaze_pitch=1.6)),
    (6.25, dict(gaze_yaw=1.9, gaze_pitch=1.3)),
    (6.52, {}), (7.7, {}),
)


def _add(pose, **offsets):
    for key, value in offsets.items():
        pose[key] = pose.get(key, 0.) + value


def _ambient(clip, seconds, time, motion):
    # A slow two-frequency inhale; compute phases using bounded times.
    cycle = _TAU * (seconds % 5.2) / 5.2
    drift = _TAU * (seconds % 17.3) / 17.3
    inhale = .5 - .5 * cos(cycle + .29 * sin(drift))
    quiet = .45 if CLIPS[clip]["category"] == "dance" else 1.
    _add(motion, breath=inhale, spine_pitch=-.9 * quiet * inhale,
         clavicle_elevate_l=.75 * quiet * inhale,
         clavicle_elevate_r=.68 * quiet * inhale)
    if clip in _BASES:
        standing = CLIPS[clip]["posture"] == "standing"
        _add(motion, root_x=.003 * sin(drift) if standing else 0.,
             spine_roll=.65 * sin(drift), head_roll=-.45 * sin(drift),
             head_yaw=1.15 * sin(drift - cycle))
    if clip != "blink":
        local = seconds % 29.7
        left = max(_pulse(local, onset, .064, .127) for onset in _BLINKS)
        right = max(_pulse(local, onset + .009, .066, .133) for onset in _BLINKS)
        _add(motion, blink_l=left, blink_r=right)
    if clip not in ("gaze", "blink"):
        _add(motion, **_track(_GLANCES, seconds % 7.7))
    if clip == "talk":
        # Separate short syllable-like mouth accents from slower gesture phrasing.
        cues = ((.24, .20), (.51, .29), (.81, .34), (1.13, .22), (1.41, .18),
                (2.52, .23), (2.8, .32), (3.13, .39), (3.44, .23), (3.72, .19),
                (4.52, .18), (4.79, .20))
        jaw = sum(gain * _pulse(time, onset, .067, .158) for onset, gain in cues)
        _add(motion, jaw_open=jaw, head_pitch=3.6 * jaw)
    if clip == "laugh":
        bursts = sum(gain * _pulse(time, onset, .068, .14) for onset, gain in
                     ((.53, 1.), (.79, 1.), (1.04, .94), (1.34, .78),
                      (1.64, .62), (2.02, .38)))
        _add(motion, jaw_open=.25 * bursts, spine_pitch=5 * bursts,
             clavicle_elevate_l=7 * bursts, clavicle_elevate_r=8 * bursts,
             blink_l=.72 * bursts, blink_r=.68 * bursts, root_z=-.009 * bursts)


def _public_pose(pose):
    result = dict(
        pelvis_x=pose["root_x"], pelvis_y=-pose["root_y"], pelvis_z=pose["root_z"],
        **{name: pose[name] for name in _CENTRAL_ROTATIONS},
        gaze_x=pose["gaze_yaw"], gaze_y=pose["gaze_pitch"], jaw_open=25 * pose["jaw_open"],
        **{name: pose[name] for name in ("smile", "brow_raise", "breath", "blink_l",
                                        "blink_r", "contact_hand_l", "contact_hand_r")},
    )
    for side in _SIDES:
        # Convert the authored lateral/forward arcs into an upper-arm direction.
        abduction = radians(pose[f"shoulder_abduct_{side}"])
        flexion = radians(pose[f"shoulder_flex_{side}"])
        out = sin(abduction)
        front = cos(abduction) * sin(flexion)
        down = cos(abduction) * cos(flexion)
        result[f"{side}_shoulder_drop"] = degrees(asin(max(-1., min(1., down))))
        result[f"{side}_shoulder_front"] = degrees(atan2(front, out))
        for authored, public in _PUBLIC_PAIRED.items():
            result[f"{side}_{public}"] = pose[f"{authored}_{side}"]
        for name in ("foot_x", "foot_y", "foot_lift"):
            result[f"{side}_{name}"] = pose.get(f"foot_{side}_{name}", 0.)
    return result


def sample(clip: str, seconds: float, *, bpm: float = 110,
           intensity: float = 1.0) -> dict[str, float]:
    """Sample semantic pose controls without mutating state or accessing a rig."""
    meta = CLIPS[clip]
    if not all(isfinite(value) for value in (seconds, bpm, intensity)) or bpm <= 0:
        raise ValueError("seconds, bpm and intensity must be finite; bpm must be positive")
    seconds = max(0., float(seconds))
    strength = max(0., min(1., float(intensity)))
    base = _BASES.get(clip, _STAND)
    pose = dict.fromkeys((*_AUTHOR_CONTROLS, "contact_hand_l", "contact_hand_r"), 0.)
    pose.update((name, float(value)) for name, value in base.items())
    if clip in _BASES:
        for side in meta["hand_targets"]:
            pose[f"contact_hand_{side}"] = 1.
    if strength == 0:
        return _public_pose(pose)

    beats = meta["duration_beats"]
    if beats is None:
        duration = meta["duration"]
        time = seconds % duration if meta["loop"] else min(seconds, duration)
    else:
        # Reduce before scaling to support even very long times or extreme BPM.
        period = (beats * 60.) / bpm
        time = (seconds % period) / period * beats
    motion = _track(_K[clip], time) if clip in _K else {}
    _ambient(clip, seconds, time, motion)
    for name, offset in motion.items():
        pose[name] += strength * offset
    for name in (*_UNIT_CONTROLS, "contact_hand_l", "contact_hand_r"):
        pose[name] = max(0., min(1., pose[name]))
    return _public_pose(pose)

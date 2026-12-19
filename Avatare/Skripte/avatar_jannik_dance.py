"""Jannik's standing rehearsal, sampled directly on the preview score's clock."""

from math import cos, floor, isfinite, pi, sin, tau

from avatar_motion import sample


DURATION = 11.30
_BEAT_START = 1.45
_BEAT_STOP = 9.10
# Shuttle left, close the right foot, then lead right back to the home mark.
# Each entry is an absolute offset from the same rest-foot anchor in SimsRig.
_STEPS = {
    "l": (0., 1., 1., 1., 0.),
    "r": (0., 0., 1., 0., 0.),
}


def _ease(value):
    p = max(0., min(1., value))
    return p**3 * (10. + p * (-15. + 6. * p))


def _mix(a, b, weight):
    return a + (b - a) * weight


def _load(beat):
    """Signed load of a four-beat shuttle; limbs can follow it with a lag."""
    wave = sin(.5 * pi * (beat - .84))
    return wave * (1.5 - .5 * wave * wave)


def _foot(side, step_beat, cycles):
    if not 0. <= step_beat < 4 * cycles:
        return 0., 0., 0.
    beat = floor(step_beat)
    start, end = _STEPS[side][beat % 4:beat % 4 + 2]
    # Hold the takeoff anchor before toe-off and the landing anchor after
    # contact. These intervals do not overlap across the two feet.
    phase = max(0., min(1., (step_beat - beat - .16) / .76))
    width = .058 if beat // 4 % 2 == 0 else .069
    offset = width * _mix(start, end, _ease(phase))
    lift = .024 * abs(end - start) * (4 * phase * (1 - phase))**3
    return offset, .12 * offset, lift


def sample_dance(solver, t, bpm):
    """Apply and return Jannik's 11.30-second pose using the standing rig IK."""
    if not isfinite(t) or not isfinite(bpm) or bpm <= 0.:
        raise ValueError("Dance time and BPM must be finite; BPM must be positive.")
    t = max(0., min(DURATION, t))
    rate = bpm / 60.
    beat = (t - _BEAT_START) * rate
    # Start near the old 4.7 s phrase change on an even beat. Fit only
    # complete shuttles into the score so no swing is frozen at the outro.
    step_start = 2 * round((4.70 - _BEAT_START) * rate / 2)
    cycles = max(0, floor(((_BEAT_STOP - _BEAT_START) * rate - step_start) / 4))
    step_beat = beat - step_start
    stepping = (_ease((step_beat + .75) / 1.16)
                * (1. - _ease((step_beat - 4 * cycles + .08) / 1.21))) if cycles else 0.
    energy = _ease((t - .85) / 1.78) * (1. - _ease((t - _BEAT_STOP) / 1.62))

    def weight(lag=0.):
        groove = -cos(pi * (beat - lag - .12))
        return _mix(groove, _load(step_beat - lag), stepping)

    load = weight()
    rebound = .5 + .5 * cos(tau * (beat - .055))
    rocking = sin(pi * beat / 4 + .46)
    sway = weight(.13)
    channels = sample("relaxed", t, intensity=.78)
    dance = {
        "pelvis_x": _mix(.033 * load, .030 + .068 * load, stepping),
        "pelvis_y": -.005 + .009 * sin(pi * beat + .4),
        "pelvis_z": -.010 - .012 * rebound - .011 * stepping,
        "pelvis_pitch": 2. + 1.8 * rebound,
        "pelvis_roll": -4.1 * load,
        "pelvis_yaw": 7.4 * weight(.015) + 1.7 * rocking,
        "spine_pitch": 1.2 - 3.4 * sin(tau * (beat - .11)),
        "spine_roll": 6.8 * sway,
        "spine_yaw": -10.0 * sway + 2.4 * rocking,
        "head_pitch": .7 - 2.8 * cos(tau * (beat - .17)),
        "head_roll": -2.2 * weight(.24),
        "head_yaw": 1.7 * weight(.26) - 2.1 * rocking,
    }

    for side, sign in (("l", 1.), ("r", -1.)):
        # Clavicle leads, elbow follows, then the small hand response. The
        # asymmetry and slower arc prevent symmetrical, metronomic arm swings.
        swing = sign * weight(.24 if side == "l" else .19)
        elbow = sign * weight(.34)
        hand = sign * weight(.45)
        sweep = sin(pi * beat / 4 + sign * .85)
        dance.update({
            f"{side}_clavicle_elevate": 1.7 + 4.2 * sign * sway + 1.3 * sweep,
            f"{side}_shoulder_drop": 69. - 10.5 * swing - 4.5 * sweep,
            f"{side}_shoulder_front": 15. + 42. * swing + 9. * sweep,
            f"{side}_shoulder_twist": 1. + 7. * swing - 3. * sweep,
            f"{side}_elbow_bend": 32. + 17. * elbow + 5. * sweep,
            f"{side}_forearm_supinate": -7. + 12. * elbow,
            f"{side}_wrist_pitch": -1.5 + 2.5 * hand,
            f"{side}_wrist_deviate": 1.6 * hand,
            f"{side}_finger_curl": .21 + .045 * hand,
            f"{side}_ankle_pitch": 4.5 * sign * load,
        })
        x, y, lift = _foot(side, step_beat, cycles)
        channels.update({f"{side}_foot_x": x, f"{side}_foot_y": y,
                         f"{side}_foot_lift": lift})

    for channel, target in dance.items():
        channels[channel] = _mix(channels[channel], target, energy)
    solver.apply(channels)
    return channels

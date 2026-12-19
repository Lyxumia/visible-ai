"""Stateless semantic transitions for renderers using :mod:`avatar_motion`.

The quintic blend envelopes have zero slope and curvature at their edges.
This does not smooth discontinuities already present in an input clip, nor
does it solve geometry, plant feet, or establish actual chair contact.
"""

from dataclasses import dataclass
from math import isfinite

from avatar_motion import CLIPS, CONTROLS, sample


def _ease(progress):
    """Clamped quintic smoothstep with symmetric evaluation near the ends."""
    if progress <= 0.:
        return 0.
    if progress >= 1.:
        return 1.
    if progress > .5:
        return 1. - _ease(1. - progress)
    return progress**3 * (10. + progress * (-15. + 6. * progress))


def _mix(a, b, weight):
    if weight == 0.:
        return a
    if weight == 1.:
        return b
    return (1. - weight) * a + weight * b


def _supports(a, b, weight):
    return {a: 1.} if a == b else {a: 1. - weight, b: weight}


def blend_controls(source, target, progress):
    """Blend dense semantic scalar samples, including numeric hand IK weights.

    Progress is normalized and clamps to [0, 1]. This low-level helper does
    not know target IDs; use a transition plan to resolve hand target changes.
    """
    if not isfinite(progress):
        raise ValueError("progress must be finite")
    weight = _ease(progress)
    return {name: _mix(source[name], target[name], weight) for name in CONTROLS}


@dataclass(frozen=True)
class TransitionFrame:
    controls: dict[str, float]
    hand_targets: dict[str, str]  # Only sides with a positive IK weight.
    support_weights: dict[str, float]  # CLIPS support IDs; intent, not contacts.
    stage: str
    source_weight: float  # Clip contribution, e.g. for backend foot offsets.
    target_weight: float


def _frame(a, b, progress, hands_a, hands_b, support_weights, stage,
           source_weight, target_weight):
    controls = blend_controls(a, b, progress)
    hands = {}
    for side in ("l", "r"):
        key = f"contact_hand_{side}"
        old, new = hands_a.get(side), hands_b.get(side)
        if old is not None and new is not None and old != new:
            # Discrete targets may change only while influence is zero. Release
            # through FK, then acquire the new target from FK.
            if progress <= .5:
                controls[key] = a[key] * _ease(1. - 2. * progress)
                target = old
            else:
                controls[key] = b[key] * _ease(2. * progress - 1.)
                target = new
        else:
            target = old or new
        if target is not None and controls[key] > 0.:
            hands[side] = target
    return TransitionFrame(controls, hands, support_weights, stage,
                           source_weight, target_weight)


def _chair_poses():
    # Forward is -Y. Hinge before dropping; reach seat height still leaning
    # forward, then settle the torso. Reverse the poses to stand up.
    hinge = sample("stand", 0., intensity=0.)
    hinge.update(pelvis_y=-.025, pelvis_z=-.034, pelvis_pitch=8.,
                 spine_pitch=16., head_pitch=-5.)
    for side in ("l", "r"):
        hinge.update({f"{side}_hip_flex": 25., f"{side}_knee_flex": 19.,
                      f"{side}_ankle_pitch": 9., f"{side}_elbow_bend": 24.})
    approach = sample("seated", 0., intensity=0.)
    approach.update(pelvis_pitch=5., spine_pitch=21., head_pitch=-8.)
    return hinge, approach


@dataclass(frozen=True)
class TransitionPlan:
    source: str
    target: str
    duration: float
    source_time: float
    target_time: float
    bpm: float
    intensity: float

    def sample(self, elapsed: float) -> TransitionFrame:
        """Evaluate at seconds relative to the transition start.

        Both clip clocks are their corresponding time offset plus elapsed.
        Before/after the transition only the source/target plays, respectively.
        All returned dictionaries are fresh and sampling order is immaterial.
        """
        if not isfinite(elapsed):
            raise ValueError("elapsed must be finite")
        src, dst = CLIPS[self.source], CLIPS[self.target]

        def pose(clip, offset):
            return sample(clip, offset + elapsed, bpm=self.bpm, intensity=self.intensity)

        if elapsed <= 0. or elapsed >= self.duration:
            first = elapsed <= 0.
            meta, clip, offset = ((src, self.source, self.source_time) if first
                                  else (dst, self.target, self.target_time))
            controls = pose(clip, offset)
            hands = {side: target for side, target in meta["hand_targets"].items()
                     if controls[f"contact_hand_{side}"] > 0.}
            return TransitionFrame(controls, hands, {meta["support"]: 1.},
                                   "source" if first else "target",
                                   float(first), float(not first))

        progress = elapsed / self.duration
        if src["posture"] == dst["posture"]:
            weight = _ease(progress)
            return _frame(pose(self.source, self.source_time),
                          pose(self.target, self.target_time), progress,
                          src["hand_targets"], dst["hand_targets"],
                          _supports(src["support"], dst["support"], weight),
                          "crossfade", 1. - weight, weight)

        hinge, approach = _chair_poses()
        sitting = src["posture"] == "standing"
        first_end, second_end = .24, .76
        first_pose, second_pose = (hinge, approach) if sitting else (approach, hinge)
        if progress < first_end:
            t = progress / first_end
            weight = _ease(t)
            return _frame(pose(self.source, self.source_time), first_pose, t,
                          src["hand_targets"], {}, _supports(src["support"], "floor_feet", weight),
                          "prepare_sit" if sitting else "lean_forward",
                          1. - weight, 0.)
        if progress < second_end:
            t = (progress - first_end) / (second_end - first_end)
            return _frame(first_pose, second_pose, t, {}, {}, {"floor_feet": 1.},
                          "lower" if sitting else "rise", 0., 0.)
        t = (progress - second_end) / (1. - second_end)
        weight = _ease(t)
        return _frame(second_pose, pose(self.target, self.target_time), t,
                      {}, dst["hand_targets"], _supports("floor_feet", dst["support"], weight),
                      "settle" if sitting else "recover", 0., weight)


def plan_transition(source, target, *, duration=None, source_time=0., target_time=0.,
                    bpm=110., intensity=1.):
    """Plan a same-posture crossfade or staged standing ↔ chair transition.

    Unknown clips raise KeyError; unsupported posture pairs and invalid timing
    raise ValueError. Default duration is 0.8 s for fades, 1.8 s for chair moves.
    """
    postures = CLIPS[source]["posture"], CLIPS[target]["posture"]
    same = postures[0] == postures[1]
    if not same and set(postures) != {"standing", "chair"}:
        raise ValueError(f"unsupported posture transition: {postures[0]} -> {postures[1]}")
    if duration is None:
        duration = .8 if same else 1.8
    if (not all(isfinite(x) for x in (duration, source_time, target_time, bpm, intensity))
            or duration <= 0. or bpm <= 0.):
        raise ValueError("transition parameters must be finite; duration and bpm must be positive")
    return TransitionPlan(source, target, duration, source_time, target_time, bpm, intensity)

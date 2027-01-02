"""Retarget semantic movements to the seven Sims bodies without editing their masters."""

from __future__ import annotations

from math import asin, degrees, cos, pi, radians, sin, sqrt

from mathutils import Matrix, Quaternion, Vector
from avatar_registry import AVATARS, _SIMS


X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
FRONT = -Y
_MIN = 1e-6
# Per-body seat offsets and twist stabilizers, measured on the evaluated mesh.
# Values are metres, then rotation-blend fractions. They never alter bind data.
_SEAT_PROFILE = {
    "MarkPhillips_Body": (.000, .003, .30),
    "ColtenDeRozen_Body": (.021, .002, .35),
    "AntonDrieger_Body": (.001, .001, .30),
    "JannikSchumann_Body": (.000, .000, .35),
    "IanFrancis_Body": (.000, .009, .31),
    "JohnnySchwarz_Body": (.019, .011, .56),
    "SunJianQi_Body": (.000, .003, .30),
    "LorenzWalter_Body": (.004, .003, .32),
    "MateoMateo_Body": (.004, .003, .32),
}


def b(short):
    return f"b__{short}__"


def rest_pair(scene):
    meshes = [o for o in scene.objects if o.type == "MESH" and not o.get("visible_outfit_variant")
              and not o.get("avatar_hair_variant") and not o.get("avatar_leg_hair_variant")
              and any(m.type == "ARMATURE" and m.object for m in o.modifiers)]
    if len(meshes) != 1:
        raise ValueError("Eine Szene mit genau einem geriggten Avatar-Grundmesh öffnen.")
    body = meshes[0]
    return body, next(m.object for m in body.modifiers if m.type == "ARMATURE" and m.object)


def _quat(axis, amount):
    return Quaternion(axis, radians(amount))


def _unit(v, fallback):
    return v.normalized() if v.length_squared > _MIN * _MIN else fallback.copy()


def _clamp(value, lo, hi):
    return max(lo, min(hi, value))


class SimsRig:
    """Solve using rest joint locations, not the differing Blender display-bone axes."""

    def __init__(self, body, armature):
        self.body, self.armature = body, armature
        self.bones = {p.name: p for p in armature.pose.bones}
        required = ("ROOT_bind", "Spine0", "Spine1", "Spine2", "Neck", "Head", "Pelvis", "Jaw")
        for side in "LR":
            required += tuple(side + "_" + n for n in
                              ("UpperArm", "Forearm", "Hand", "Thigh", "Calf", "Foot",
                               "Toe", "Eye", "UpLid", "LoLid"))
        missing = [b(n) for n in required if b(n) not in self.bones]
        if missing:
            raise ValueError(f"Fehlende Sims-Gelenke: {', '.join(missing)}")
        self.rest = {n: p.bone.matrix_local.copy() for n, p in self.bones.items()}
        self.parent = {n: p.parent.name if p.parent else None for n, p in self.bones.items()}
        self.rel = {n: self.rest[self.parent[n]].inverted() @ m if self.parent[n] else m
                    for n, m in self.rest.items()}
        self.arms = {s: [b(s + "_" + n) for n in ("UpperArm", "Forearm", "Hand")] for s in "LR"}
        self.legs = {s: [b(s + "_" + n) for n in ("Thigh", "Calf", "Foot")] for s in "LR"}
        points = [armature.matrix_world.inverted() @ body.matrix_world @ Vector(v) for v in body.bound_box]
        self.floor = min(v.z for v in points)
        self.height = max(v.z for v in points) - self.floor
        self.floor_seat_lift, self.floor_heel_lift, self.thigh_twist_release = _SEAT_PROFILE.get(
            body.name.split(".")[0], (0., 0., .30))
        self._changed = set()

    def clear(self):
        for name in self._changed:
            self.bones[name].matrix_basis = Matrix.Identity(4)
        self._changed.clear()

    def deformation_preview(self, *, preserve_volume=True):
        """Enable volume-preserving skinning in the temporary scene, never on disk."""
        for modifier in self.body.modifiers:
            if modifier.type == "ARMATURE" and modifier.object == self.armature:
                modifier.use_deform_preserve_volume = preserve_volume

    def _base(self, n):
        return (self._solved(self.parent[n]) @ self.rel[n]) if self.parent[n] else self.rel[n].copy()

    def _solved(self, n):
        if n not in self.cache:
            self.cache[n] = self._base(n) @ self.local.get(n, Matrix.Identity(4))
        return self.cache[n]

    def _set_world(self, n, position=None, turn=None):
        base = self._base(n)
        mat = base.copy()
        if turn is not None:
            mat = (turn @ base.to_quaternion()).to_matrix().to_4x4()
        mat.translation = base.translation if position is None else position
        self.local[n] = base.inverted() @ mat
        self.cache.clear()

    def _rot(self, n, x=0, y=0, z=0):
        if x or y or z:
            self._set_world(n, turn=_quat(Z, z) @ _quat(Y, y) @ _quat(X, x))

    def _dir(self, a, child, direction):
        base = self._base(a)
        child_offset = self.rest[a].inverted() @ self.rest[child].translation
        current = base.to_3x3() @ child_offset
        self._set_world(a, turn=current.normalized().rotation_difference(direction.normalized()))

    def _align(self, n, desired):
        base = self._base(n)
        self._set_world(n, turn=desired @ base.to_quaternion().inverted())

    def _ik(self, chain, target, pole):
        a, joint, end = chain
        start = self._base(a).translation
        rest = [self.rest[n].translation for n in chain]
        upper, lower = (rest[1] - rest[0]).length, (rest[2] - rest[1]).length
        to_target = target - start
        forward = _unit(to_target, -Z)
        distance = _clamp(to_target.length, abs(upper - lower) + .0005, upper + lower - .0005)
        centre = (upper * upper + distance * distance - lower * lower) / (2 * distance)
        bend = _unit(pole - forward * pole.dot(forward), FRONT)
        middle = start + forward * centre + bend * sqrt(max(upper * upper - centre * centre, 0))
        self._dir(a, joint, middle - start)
        self._dir(joint, end, start + forward * distance - middle)

    def _standing_leg(self, chain, s, get):
        a, knee, foot = chain
        p = self.rest[foot].translation.copy()
        dx, dy = get(s + "_foot_x", 0), get(s + "_foot_y", 0)
        p.x += self.height * dx
        p.y += self.height * dy
        lift = max(0, get(s + "_foot_lift", 0))
        p.z += self.height * lift
        side_sign = 1 if s == "l" else -1
        self._ik(chain, p, FRONT + X * side_sign * .13)
        t = _clamp(lift / .025, 0, 1)
        swing = t*t*(3 - 2*t)
        self._align(foot, _quat(X, swing * get(s + "_ankle_pitch")) @ self.rest[foot].to_quaternion())

    def _seat_leg(self, chain, s, get, cross):
        a, knee, foot = chain
        sign = 1 if s == "l" else -1
        hip = self._base(a).translation
        if cross:
            # Separate crossing ankles by depth and height, while leaving room
            # between the calves. A wide forward-outward knee pole opens the hips.
            point = Vector((-sign * self.height * .033, hip.y - self.height * (.140 if sign > 0 else .040),
                            self.floor + self.height * (.05912 if sign > 0 else .115)
                            + (self.floor_heel_lift if sign > 0 else 0)))
            self._ik(chain, point, Vector((sign, -.58, .08)))
            self._align(foot, _quat(Z, sign * 44) @ _quat(Y, sign * -30) @ self.rest[foot].to_quaternion())
            self._soften_hip_twist(s)
            return
        h = radians(get(s + "_hip_flex", 78))
        k = radians(get(s + "_knee_flex", 83))
        opening = radians(get(s + "_hip_open", 8))
        # A relaxed thigh points toward the front of the seat. The lower leg
        # pitches back toward vertical rather than bending through the chair.
        upper = Vector((sign * sin(opening), -sin(h) * cos(opening), -cos(h) * cos(opening)))
        lower = Vector((sign * sin(opening) * .17, -sin(h - k), -cos(h - k)))
        rest_hip, rest_knee, rest_foot = (self.rest[n].translation for n in chain)
        p = hip + (rest_knee - rest_hip).length * upper + (rest_foot - rest_knee).length * lower
        p.z = rest_foot.z
        self._ik(chain, p, FRONT + X * sign * .14)
        self._align(foot, self.rest[foot].to_quaternion())
        self._soften_hip_twist(s)

    def _soften_hip_twist(self, side):
        helper = b(side.upper() + "_ThighTwist")
        if helper in self.bones:
            pelvis = b("Pelvis")
            anchored = (self._solved(pelvis).to_quaternion() @ self.rest[pelvis].to_quaternion().inverted()
                        @ self.rest[helper].to_quaternion())
            bone_turn = self._solved(helper).to_quaternion()
            self._align(helper, bone_turn.slerp(anchored, self.thigh_twist_release))

    def _arm(self, chain, s, get):
        upper, elbow, hand = chain
        sign = 1 if s == "l" else -1
        offset = get(s + "_wrist_pitch")
        rest = self.rest[elbow].translation - self.rest[upper].translation
        # neutral is per-avatar, so zero input can reproduce the imported A-pose.
        neutral_drop = -degrees(asin(rest.normalized().z))
        down = radians(get(s + "_shoulder_drop", neutral_drop))
        forward = radians(get(s + "_shoulder_front"))
        v = Vector((sign * cos(down) * cos(forward), -sin(forward) * cos(down), -sin(down)))
        torso = self._solved(b("Spine2")).to_quaternion() @ self.rest[b("Spine2")].to_quaternion().inverted()
        v = torso @ v
        self._dir(upper, elbow, v)
        self._set_world(upper, turn=_quat(v, sign * get(s + "_shoulder_twist")) @
                        self._solved(upper).to_quaternion() @ self._base(upper).to_quaternion().inverted())
        preferred = torso @ (FRONT + Z * (1.55 * max(0, 1 - degrees(down) / 55)))
        bend_dir = _unit(preferred - v * v.dot(preferred), -sign * X)
        angle = radians(get(s + "_elbow_bend"))
        fore = v * cos(angle) + bend_dir * sin(angle)
        self._dir(elbow, hand, fore)
        self._align(elbow, _quat(fore, sign * get(s + "_forearm_supinate")) @ self._solved(elbow).to_quaternion())
        self._rot(hand, x=offset, z=sign * get(s + "_wrist_deviate"))

    def apply(self, channels, *, seat=None, hands=None):
        self.cache = {}
        self.local = {}
        get = channels.get
        root = b("ROOT_bind")
        z = self.height * .004 + self.floor_seat_lift if seat == "cross" else (0 if seat else -.012)
        pos = self.rest[root].translation + self.height * Vector((get("pelvis_x", 0), get("pelvis_y", 0),
                                                                 get("pelvis_z", 0))) + Z * z
        self._set_world(root, position=pos, turn=_quat(Z, get("pelvis_yaw", 0)))
        self._rot(b("Pelvis"), x=get("pelvis_pitch", 0), y=get("pelvis_roll", 0))
        for n, w in (("Spine0", .26), ("Spine1", .38), ("Spine2", .36)):
            self._rot(b(n), x=w * (get("spine_pitch", 0) - .55 * get("breath", 0)), y=w * get("spine_roll", 0),
                      z=w * get("spine_yaw", 0))
        for n, w in (("Neck", .25), ("Head", .75)):
            self._rot(b(n), x=w * get("head_pitch", 0), y=w * get("head_roll", 0),
                      z=w * get("head_yaw", 0))
        for side in "LR":
            s = side.lower()
            if seat:
                self._seat_leg(self.legs[side], s, get, seat == "cross")
            else:
                self._standing_leg(self.legs[side], s, get)
        for side in "LR":
            s = side.lower()
            channel = lambda key, default=0.0: get(key, default)
            clav = b(side + "_Clavicle")
            sign = 1 if s == "l" else -1
            target = (hands or {}).get(s)
            weight = get("contact_hand_" + s, 0)
            # Scapular upward rotation carries some of the reach, so the
            # extreme pose no longer concentrates deformation at one joint.
            elevation = get(s + "_clavicle_elevate", 0)
            elevation += (6 * weight if target and target.startswith("head_back")
                          else 3.5 * max(0, min(1, (52 - get(s + "_shoulder_drop", 85)) / 65)))
            self._rot(clav, y=-sign * elevation)
            self._arm(self.arms[side], s, channel)
            if target and weight > 0:
                upper, elbow, hand = self.arms[side]
                hip = self._solved(b("Pelvis"))
                head = self._solved(b("Head"))
                start = self._base(upper).translation
                p = self._solved(hand).translation
                old_elbow = self._solved(elbow).translation
                if target.startswith("head_back"):
                    shift, pole, origin = Vector((sign * .067, .153, .071 + sign*.009)), Vector((sign, -.34, .05)), head
                elif target.startswith("hip_side"):
                    shift, pole, origin = Vector((sign * self.height * .096, -.027, .048)), Vector((sign, .13, .08)), hip
                elif target.startswith("knee_rest"):
                    shift, pole, origin = Vector((sign * .004, .064, .052)), Vector((sign, .2, -.55)), None
                else:
                    shift, pole, origin = Vector((sign * .02, -.09, -.049)), Vector((sign, -.18, -.35)), head
                rest_origin = self.rest[b("Pelvis" if target.startswith("hip_side") else "Head")]
                goal = (origin.translation + (origin.to_quaternion() @ rest_origin.to_quaternion().inverted()) @ shift
                        if origin else self._solved(self.legs[side][1]).translation + shift)
                self._ik(self.arms[side], p.lerp(goal, weight),
                         _unit(old_elbow - start, X * sign).lerp(pole, weight))
                if target.startswith(("head_back", "knee_rest")):
                    # The wrist aims toward the middle of the occiput. Use the
                    # thumb/fingers as an anatomical reference rather than a Blender axis.
                    finger = b(side + "_Mid0")
                    if finger not in self.bones:
                        finger = b(side + "_Index0")
                    base = self._base(hand)
                    finger_rest = self.rest[hand].inverted() @ self.rest[finger].translation
                    existing = base.to_3x3() @ finger_rest
                    head_rot = head.to_quaternion() @ self.rest[b("Head")].to_quaternion().inverted()
                    aim = (head_rot @ Vector((-sign, .48, .10)) if origin else Vector((-sign*.20, -1, -.28)))
                    self._dir(hand, finger, existing.normalized().lerp(aim.normalized(), .92 * weight))
            for finger in ("Index", "Mid", "Ring", "Pinky"):
                for i, spread in enumerate((24, 35, 18)):
                    name = b(f"{side}_{finger}{i}")
                    if name in self.bones:
                        self._rot(name, x=spread * get(s + "_finger_curl", 0))
            blink = _clamp(get(f"blink_{s}", get("blink", 0)), 0, 1)
            head_rotation = self._solved(b("Head")).to_quaternion() @ self.rest[b("Head")].to_quaternion().inverted()
            for suffix, pitch, yaw in (("UpLid", 21 * blink, 0), ("LoLid", -8 * blink, 0),
                                       ("Eye", -get("gaze_y", 0), get("gaze_x", 0))):
                if pitch or yaw:
                    self._set_world(b(side + "_" + suffix),
                                    turn=_quat(head_rotation @ Z, yaw) @ _quat(head_rotation @ X, pitch))
            for suffix, dz, dx in (("InBrow", .0033 * get("brow_raise", 0), 0),
                                   ("MidBrow", .0038 * get("brow_raise", 0), 0),
                                   ("OutBrow", .0027 * get("brow_raise", 0), 0),
                                   ("Mouth", .0032 * get("smile", 0), sign * .0023 * get("smile", 0))):
                name = b(side + "_" + suffix)
                if name in self.bones and (dx or dz):
                    self._set_world(name, position=self._base(name).translation + head_rotation @ Vector((dx, 0, dz)))
        self._rot(b("Jaw"), x=_clamp(get("jaw_open", 0), 0, 19))
        # Optional speech controls; existing semantic clips have neither channel.
        width, rounding = get("lip_width", 0), get("lip_round", 0)
        if width or rounding:
            axis = self._solved(b("Head")).to_quaternion() @ self.rest[b("Head")].to_quaternion().inverted()
            for name in ("L_UpLip", "R_UpLip", "L_LoLip", "R_LoLip", "UpLip", "LoLip"):
                bone = b(name)
                if bone not in self.bones:
                    continue
                sign = 1 if name.startswith("L_") else (-1 if name.startswith("R_") else 0)
                offset = axis @ Vector((sign * (.0025 * width - .0028 * rounding), -.0024 * rounding, 0))
                self._set_world(bone, position=self._base(bone).translation + offset)
        for name in self._changed - self.local.keys():
            self.bones[name].matrix_basis = Matrix.Identity(4)
        for name, matrix in self.local.items():
            self.bones[name].matrix_basis = matrix
        self._changed = set(self.local)

    def channels_for_clip(self, clip, seconds, *, bpm=110, intensity=1.0):
        from avatar_motion import CLIPS, sample

        meta = CLIPS[clip]
        channels = sample(clip, seconds, bpm=bpm, intensity=intensity)
        if clip == "dance_step_touch":
            # Move one foot at a time; each beat ends in a planted contact.
            beat = (max(0, seconds) * bpm / 60) % 4
            step = int(beat)
            t = beat - step
            blend = t**3 * (10 + t * (-15 + 6*t))
            amplitude = .085 * _clamp(intensity, 0, 1)
            for side, offsets in (("l", (0, 1, 1, 0, 0)), ("r", (0, 0, 1, 1, 0))):
                a, c = offsets[step:step + 2]
                channels[side + "_foot_x"] = amplitude * (a + (c - a) * blend)
                channels[side + "_foot_lift"] = abs(c-a) * amplitude * .33 * sin(pi*t)**4
            channels["pelvis_x"] += (channels["l_foot_x"] + channels["r_foot_x"]) * .45
        return channels, meta

    def pose_clip(self, clip, seconds, *, bpm=110, intensity=1.0):
        channels, meta = self.channels_for_clip(clip, seconds, bpm=bpm, intensity=intensity)
        seat = {"chair": "seat", "floor": "cross", "reclined": "reclined"}.get(meta["posture"])
        targets = meta["hand_targets"]
        if clip == "crossleg":
            channels["contact_hand_l"] = .92
            channels["contact_hand_r"] = .92
            targets = {"l": "knee_rest_l", "r": "knee_rest_r"}
        self.apply(channels, seat=seat, hands=targets)
        return channels

    def pose_transition(self, plan, elapsed):
        """Retarget the same continuous semantic transition on any registered body."""
        from avatar_motion import CLIPS, sample

        frame = plan.sample(elapsed)
        a, meta_a = self.channels_for_clip(plan.source, plan.source_time + elapsed,
                                           bpm=plan.bpm, intensity=plan.intensity)
        c, meta_c = self.channels_for_clip(plan.target, plan.target_time + elapsed,
                                           bpm=plan.bpm, intensity=plan.intensity)
        pose = frame.controls.copy()
        # Animated foot goals and the pelvis adjustment contributed by steps
        # are backend channels; transition the extras with the same envelope.
        for side in "lr":
            for name in ("foot_x", "foot_y", "foot_lift"):
                name = f"{side}_{name}"
                pose[name] = frame.source_weight * a.get(name, 0) + frame.target_weight * c.get(name, 0)
        for clip, clock, contribution, channels in (
            (plan.source, plan.source_time + elapsed, frame.source_weight, a),
            (plan.target, plan.target_time + elapsed, frame.target_weight, c),
        ):
            if contribution and clip == "dance_step_touch":
                raw = sample(clip, clock, bpm=plan.bpm, intensity=plan.intensity)
                pose["pelvis_x"] += contribution * (channels["pelvis_x"] - raw["pelvis_x"])
        posture = CLIPS[plan.source]["posture"]
        if posture != meta_c["posture"]:
            # Chair rises/descents keep fixed standing foot anchors until the
            # semantic transition reaches its seated endpoint.
            posture = meta_a["posture"] if elapsed <= 0 else (
                meta_c["posture"] if elapsed >= plan.duration else "standing")
        seat = {"chair": "seat", "floor": "cross", "reclined": "reclined"}.get(posture)
        self.apply(pose, seat=seat, hands=frame.hand_targets)
        return pose

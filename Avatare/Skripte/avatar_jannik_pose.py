"""Jannik's contact poses; all corrections are made on the working rig."""

from math import atan2, degrees, pi, sin

from mathutils import Matrix, Vector

from avatar_rig import FRONT, X, Y, Z, SimsRig, _quat, b


def ease(t):
    t = max(0., min(1., t))
    return t**3 * (10 + t * (-15 + 6*t))


def _frame(along, across):
    u = along.normalized()
    v = (across - u * across.dot(u)).normalized()
    return Matrix((u, v, u.cross(v))).transposed().to_quaternion()


class JannikRig(SimsRig):
    floor_z = -.407547
    cushion_height = .0485
    front_leg = (.089452, -.561128, .085659, -2.844399, .211040, 144.7377, 76.0432)
    back_leg = (.094537, -.396050, .077724, -2.789996, .502703, 45.6516, 79.1842)
    still_front_ankle = (.025, -.515, .12804)
    floor_foot_pitch = (-11.464, -22.)
    still_left_foot = (-101., -22., 2.)
    floor_twist_release = .701667
    floor_wrists = (.114, .107)
    still_left_wrist_clearance = .021
    chair_wrists = (.108, .108)
    head_wrists = ((.12180, .16344, .14777), (-.14328, .10242, .05155))
    head_fingers = ((-1., -.01276, .09161), (1., .39003, .17906))

    def soften_skin(self):
        """Soften only the bend envelopes; don't smooth face, hands or feet."""
        from avatar_jannik_shoulder import add_axilla_fairing, soften_shoulder_weights

        if self.body.get("jannik_master_bake"):
            # Reuse the permanent master correction instead of stacking duplicates.
            import numpy as np

            modifier = self.body.modifiers.get("Jannik – Achselfläche über UV-Nähte entspannen")
            key = (self.body.data.shape_keys.key_blocks.get("Jannik – Beckenauflage")
                   if self.body.data.shape_keys else None)
            attrs = self.body.data.attributes
            if modifier is None or key is None or "j_axilla_mask_l" not in attrs or "j_axilla_mask_r" not in attrs:
                raise ValueError("Der gebackene Jannik-Master ist unvollständig.")
            masks = np.empty((len(self.body.data.vertices), 2), dtype=np.float32)
            for column, label in enumerate(("l", "r")):
                attrs[f"j_axilla_mask_{label}"].data.foreach_get("value", masks[:, column])
            self.axilla_fairing = (modifier, "j_axilla_fairing", masks)
            return key
        axilla_finish = getattr(self, "axilla_finish", False)
        soften_shoulder_weights(self.body, {name for name, p in self.bones.items() if p.bone.use_deform},
                                axilla_finish=axilla_finish)
        group = self.body.vertex_groups.new(name="Jannik – Gelenkglättung Vorschau")
        for vert in self.body.data.vertices:
            x, _, z = vert.co
            x = abs(x)
            shoulder = max(0., 1-abs(x-.198)/.13)*max(0., 1-abs(z-1.446)/.16)
            elbow = max(0., 1-abs(x-.385)/.105)*max(0., 1-abs(z-1.295)/.12)
            knee = max(0., 1-abs(z-.53)/.12)*(1. if x < .20 else 0.)
            w = max(shoulder, elbow, knee)
            if w > 0.:
                group.add([vert.index], w, "REPLACE")
        smooth = self.body.modifiers.new("Jannik – weiche Gelenkdeformation", "CORRECTIVE_SMOOTH")
        smooth.vertex_group = group.name
        smooth.smooth_type = "LENGTH_WEIGHTED"
        smooth.use_pin_boundary = True
        smooth.factor, smooth.iterations = .72, 7
        self.axilla_fairing = add_axilla_fairing(self.body, axilla_finish=axilla_finish)
        # The imported rigid pelvis island otherwise points through the mat.
        # A pose-only corrective keeps its lower surface above the support
        # without raising the seated hips or touching the neutral mesh.
        if self.body.data.shape_keys is None:
            self.body.shape_key_add(name="Basis")
        key = self.body.shape_key_add(name="Jannik – Beckenauflage", from_mix=False)
        pelvis_group = self.body.vertex_groups[b("Pelvis")].index
        for vert in self.body.data.vertices:
            x, y, z = vert.co
            weight = next((g.weight for g in vert.groups if g.group == pelvis_group), 0.)
            if weight > .85 and abs(x) < .078 and y < -.083 and z < .91:
                w = ease((.902-z)/.094) * ease((-.083-y)/.058) * ease((.078-abs(x))/.052)
                key.data[vert.index].co.z += .059*w
                key.data[vert.index].co.y += .017*w
        return key

    def update_shoulder_fairing(self, matrix):
        _, attribute, masks = self.axilla_fairing
        gains = []
        for side in "LR":
            humerus, elbow, _ = self.arms[side]
            lift = (matrix(elbow).translation - matrix(humerus).translation).normalized().z
            if getattr(self, "axilla_finish", False) or self.body.get("jannik_master_bake"):
                # The fold is already visible in a partially raised arm.
                gains.append(.94 * ease((lift+.79)/.35))
            else:
                gains.append(.94 * ease((lift+.18)/.59))
        if gains != getattr(self, "_last_axilla_gains", None):
            self.body.data.attributes[attribute].data.foreach_set(
                "value", masks[:, 0]*gains[0] + masks[:, 1]*gains[1])
            self.body.data.update()
            self._last_axilla_gains = gains

    def _arm_ik(self, side, target, pole, twist):
        chain = self.arms[side]
        self._ik(chain, target, pole)
        upper, elbow, hand = chain
        upper_axis = self._solved(elbow).translation - self._solved(upper).translation
        lower_axis = self._solved(hand).translation - self._solved(elbow).translation
        plane = upper_axis.cross(lower_axis)
        bind_u = self.rest[elbow].translation - self.rest[upper].translation
        bind_l = self.rest[hand].translation - self.rest[elbow].translation
        bind_plane = bind_u.cross(FRONT)
        for joint, rest_axis, posed_axis in ((upper, bind_u, upper_axis), (elbow, bind_l, lower_axis)):
            if joint == elbow:
                # The upper-arm roll also changes the child's base. Restore
                # the lower-arm direction before adding its axial twist.
                self._dir(elbow, hand, lower_axis)
            rot = _frame(posed_axis, plane) @ _frame(rest_axis, bind_plane).inverted()
            wanted = rot @ self.rest[joint].to_quaternion()
            self._align(joint, self._solved(joint).to_quaternion().slerp(wanted, twist))
        # A partial elbow roll distributes twist rather than leaving its
        # entire swing to the shoulder and wrist skin.
        for suffix, driven in (("UpperArmTwist", upper), ("ForearmTwist", elbow)):
            helper = b(f"{side}_{suffix}")
            if helper in self.bones:
                delta = self._solved(driven).to_quaternion() @ self.rest[driven].to_quaternion().inverted()
                wanted = delta @ self.rest[helper].to_quaternion()
                self._align(helper, self._base(helper).to_quaternion().slerp(wanted, .46))

    def _seat_leg(self, chain, side, get, cross):
        if not cross:
            return super()._seat_leg(chain, side, get, cross)
        thigh, calf, foot = chain
        sign = 1 if side == "l" else -1
        # Both ankles are across the midline, with a front/back separation
        # so the visible crossing doesn't force the calves into each other.
        x, y, z, pole_y, pole_z, yaw, roll = self.front_leg if side == "l" else self.back_leg
        revised_left = side == "l" and getattr(self, "still_finish", False)
        if revised_left:
            x, y, z = self.still_front_ankle
        target = Vector((-sign*x, y, self.floor + z))
        pole = Vector((sign, pole_y, pole_z))
        self._ik(chain, target, pole)
        knee, ankle = self._solved(calf).translation, self._solved(foot).translation
        hip = self._solved(thigh).translation
        upper, lower = knee - hip, ankle - knee
        normal = upper.cross(lower)
        bind_u = self.rest[calf].translation - self.rest[thigh].translation
        bind_l = self.rest[foot].translation - self.rest[calf].translation
        bind_normal = bind_u.cross(-FRONT)
        for joint, rest_axis, posed_axis in ((thigh, bind_u, upper), (calf, bind_l, lower)):
            rot = _frame(posed_axis, normal) @ _frame(rest_axis, bind_normal).inverted()
            self._align(joint, rot @ self.rest[joint].to_quaternion())
        if revised_left:
            # Tuck behind the ankle and under the opposite shin. Spread the
            # axial rotation over the calf so it does not all land at the ankle.
            yaw, bank, pitch = self.still_left_foot
            turn = _quat(Z, yaw) @ _quat(FRONT, bank) @ _quat(X, pitch)
            neutral = (self._solved(calf).to_quaternion() @ self.rest[calf].to_quaternion().inverted()
                       @ self.rest[foot].to_quaternion())
            delta = turn @ self.rest[foot].to_quaternion() @ neutral.inverted()
            axis = lower.normalized()
            twist = degrees(2*atan2(Vector((delta.x, delta.y, delta.z)).dot(axis), delta.w))
            twist = (twist+180.) % 360. - 180.
            release = max(-32., min(32., .57*twist))
            self._align(calf, _quat(axis, release) @ self._solved(calf).to_quaternion())
        else:
            turn = (_quat(Z, -sign*yaw) @ _quat(Y, sign*roll)
                    @ _quat(X, self.floor_foot_pitch[side == "r"]))
        self._align(foot, turn @ self.rest[foot].to_quaternion())
        default_release = self.thigh_twist_release
        try:
            self.thigh_twist_release = self.floor_twist_release
            self._soften_hip_twist(side)
        finally:
            self.thigh_twist_release = default_release

    def _palm(self, side, along, inward):
        hand, mid, index, pinky = (b(f"{side}_{n}") for n in ("Hand", "Mid0", "Index0", "Pinky0"))
        start = self.rest[hand].translation
        forward = self.rest[mid].translation - start
        wide = self.rest[index].translation - self.rest[pinky].translation
        sign = 1 if side == "L" else -1
        normal = sign * forward.cross(wide)
        self._align(hand, _frame(along, inward) @ _frame(forward, normal).inverted()
                    @ self.rest[hand].to_quaternion())

    def _fingers(self, side, curl):
        # Curl around each phalanx's bind-space flexion axis carried through
        # its parents, rather than around a fixed scene axis.
        sign = 1 if side == "L" else -1
        for digit, bias in (("Index", .82), ("Mid", 1.), ("Ring", 1.15), ("Pinky", 1.28)):
            for i, angle in enumerate((20, 32, 19)):
                name = b(f"{side}_{digit}{i}")
                if name not in self.bones:
                    continue
                base = self._base(name)
                base_rot = base.to_quaternion() @ self.rest[name].to_quaternion().inverted()
                hand = b(side + "_Hand")
                wide = (self.rest[b(side + "_Index0")].translation
                        - self.rest[b(side + "_Pinky0")].translation)
                self._set_world(name, turn=_quat(base_rot @ wide, -sign * curl * angle * bias))
        thumb, distal = (b(f"{side}_Thumb{i}") for i in range(2))
        if thumb in self.bones and distal in self.bones:
            axis = self._base(distal).translation - self._base(thumb).translation
            hand_inward = self._solved(b(side + "_Hand")).to_quaternion()
            rest_hand = self.rest[b(side + "_Hand")].to_quaternion()
            across = (self.rest[b(side + "_Pinky0")].translation -
                      self.rest[b(side + "_Index0")].translation)
            self._set_world(thumb, turn=_quat(axis.cross(hand_inward @ rest_hand.inverted() @ across),
                                              20 * curl))

    def _publish_hands(self):
        for name, matrix in self.local.items():
            self.bones[name].matrix_basis = matrix
        self._changed = set(self.local)

    def floor_pose(self, t, bpm):
        channels, _ = self.channels_for_clip("crossleg", t, bpm=bpm, intensity=.60)
        channels.update(pelvis_z=self.floor_z, pelvis_y=-.024, pelvis_yaw=1.8,
                        pelvis_pitch=-2.8, pelvis_roll=0., spine_pitch=4.4 + 1.3*sin(1.38*t),
                        spine_yaw=-1. + 1.6*sin(1.23*t), head_yaw=5.*sin(1.05*t-.7),
                        head_pitch=-2.+1.9*sin(1.52*t), head_roll=2.2*sin(1.10*t+.2))
        self.apply(channels, seat="cross")
        for side, sign in (("L", 1), ("R", -1)):
            knee = self._solved(self.legs[side][1]).translation
            hip = self._solved(self.legs[side][0]).translation
            clearance = self.floor_wrists[side == "R"]
            if side == "L" and getattr(self, "still_finish", False):
                clearance += self.still_left_wrist_clearance
            wrist = knee.lerp(hip, .36) + Vector((sign*.009, .034, clearance))
            self._arm_ik(side, wrist, Vector((sign, .49, -.51)), .26)
            self._palm(side, Vector((sign*.62, -.88, -.13)), -Z)
            self._fingers(side, .35 if side == "L" else .39)
        self._publish_hands()

    def recline_pose(self, t, bpm):
        body = ease((t-1.0)/1.70) * ease((7.04-t)/1.60)
        channels, _ = self.channels_for_clip("reclined", t, bpm=bpm, intensity=.65)
        channels.update(spine_pitch=channels["spine_pitch"] - 3.0*body,
                        head_roll=1.4*body + 1.7*sin(1.62*t),
                        head_yaw=3.0*sin(1.22*t-.5),
                        l_clavicle_elevate=9.*body, r_clavicle_elevate=8.*body)
        self.apply(channels, seat="reclined")
        head = self._solved(b("Head"))
        head_turn = head.to_quaternion() @ self.rest[b("Head")].to_quaternion().inverted()
        for side, sign, lag in (("L", 1, 0.), ("R", -1, .14)):
            lift = ease((t-.97-lag)/1.69) * ease((6.98+lag-t)/1.68)
            hip = self._solved(self.legs[side][0]).translation
            knee = self._solved(self.legs[side][1]).translation
            down = hip.lerp(knee, .59) + Vector((sign*.043, .020, self.chair_wrists[side == "R"]))
            up = head.translation + head_turn @ Vector(self.head_wrists[side == "R"])
            arc = Vector((sign*.189, .058, .047)) * sin(pi*lift)
            # Move around the skull first and tuck the hands in only after
            # they have cleared the ears and each other.
            approach = 22.*lift**7*(1-lift)
            arc += head_turn @ Vector((sign*.051, .059, sign*.024)) * approach
            self._arm_ik(side, down.lerp(up, lift) + arc,
                         Vector((sign, .64, -.62)).lerp(Vector((sign, -.28, -.25)), lift), .24 + .26*lift)
            _, elbow, wrist = self.arms[side]
            fore = (self._solved(wrist).translation - self._solved(elbow).translation).normalized()
            contact = ease((lift-.67)/.33)
            along = Vector((-sign*.26, -1, -.055)).lerp(fore, ease(lift/.48)).lerp(
                head_turn @ Vector(self.head_fingers[side == "R"]), contact)
            inward = (-Z).lerp(head_turn @ -Y, ease((lift-.22)/.78))
            self._palm(side, along, inward)
            self._fingers(side, .28 + .13*lift)
        self._publish_hands()


def sample_jannik(solver, case, t, bpm):
    if case == "crossleg":
        solver.floor_pose(t, bpm)
        return "floor", 22 - 12*ease(t/3.9)
    if case == "arms":
        solver.recline_pose(t, bpm)
        return "reclined", 23 + 22*ease((t-2.6)/1.50)*ease((6.4-t)/1.60)
    if case == "dance":
        from avatar_jannik_dance import sample_dance
        sample_dance(solver, t, bpm)
        return "standing", 10
    raise ValueError(case)

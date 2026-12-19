"""CMU MotionBuilder BVH retargeting to the existing Jannik working rig."""

from hashlib import sha256
import re
from math import atan2, floor, isfinite, radians
from pathlib import Path
from urllib.request import urlopen

from mathutils import Matrix, Quaternion, Vector

from avatar_jannik_pose import _frame, ease
from avatar_rig import FRONT, X, Y, Z, b


# CMU Graphics Lab Motion Capture Database, mirrored as BVH by una-dinosauria.
# Free for research/commercial use; resale of the motion files is not allowed.
CMU_REVISION = "09a07f54f3bbb58797325f009282d0b2048a2871"
CMU_URL = ("https://raw.githubusercontent.com/una-dinosauria/cmu-mocap/"
           f"{CMU_REVISION}/data")
CMU_SOURCES = {
    "111_32": "92df8d8ced5d00cafe432dffbdda74f32dd7d466d31d2c7b32ccc464d9c687db",
    "111_38": "22024f2e8c1e4076c8a360c8e5942ccfd3f75716b1b6d8bd1fbbd59609bdc2f2",
    "111_39": "e05b93768ee9783141d8a7728173c31ceb468cdc95356115a4e0836d82a7da99",
    "111_40": "05840391e6fcf5e9b882d5fa682c57761c2f5538d44b80d0f7a7202deac37bb3",
    "111_41": "b3a80b538dc390d38e5fe92f370e9649cf09d99e05baf67f4f2c005c2797c416",
    "113_23": "2ff82f09544ee3d38d4ff6a6544a37e6d244b7f73a39a057d05088201871a9de",
    "113_28": "bab0b19847e10974bd1443a24546593778c8ab341b7b95917ae6791567892970",
    "113_29": "e47116c1caebc103692e48d66966ed60fe24ac9085cd01a85804db943ffbbfa3",
    "14_06": "e75bcdec4d6fdeac91571020d0b75d45cd4b2532113e699f465b5b297373ac05",
    "14_20": "ca26341f6aeb9002b7255da23fafd0cd0bdf94ffbf5a46084e3f2c355a905ffc",
    "49_18": "3c5a6c300713f8e712ed47978ee3058e3867e9be6bf5518a6a598e4244d9b484",
    "49_19": "26e4f2a517f648c8feace5130f14fbfbfce15801f557b3f6eb2829e9d11066f5",
    "49_20": "779ffb908b10c370fe765fdf931c239ea814137d0ca70a92a327b5be6afa252f",
    "49_22": "398ba5e0afc144653831dd37e9055e3284ba17aef22ed6147d6c703ec0b33c08",
    "86_03": "deea4f160a0c2b19edd2c1a04b5ba4665c69a9323b306f8beaa26de9d14ec83d",
    "86_08": "4451bbe16e6c8e55897a9cb0fee887b02167a1b5b1001f248ff4c852559114cc",
}
# Chosen source windows (seconds) after a read-only skeleton review of the
# frame-0 T-pose and the captured motion; rounded to the 120 Hz source clock.
EXERCISE_MOCAP = (
    ("yoga", "113_29", 4.5, 8.0),
    ("calisthenics", "14_06", 8.8, 13.3),
    ("stretch", "111_32", .02, 5.2),
    ("balance", "49_18", 4.0, 8.8),
)


def fetch_cmu(name, directory):
    """Download a pinned CMU BVH into ``directory`` and verify its checksum.

    Returns the existing file unchanged when its SHA-256 matches, so callers
    can keep the downloaded motion in a temporary directory between runs.
    """
    key = str(name).removesuffix(".bvh")
    expected = CMU_SOURCES.get(key)
    if expected is None:
        raise ValueError(f"Unbekannte CMU-Quelle: {name}")
    target = Path(directory) / f"{key}.bvh"
    if target.is_file() and sha256(target.read_bytes()).hexdigest() == expected:
        return target
    subject = f"{int(key.split('_')[0]):03d}"
    with urlopen(f"{CMU_URL}/{subject}/{key}.bvh", timeout=30) as response:
        payload = response.read()
    actual = sha256(payload).hexdigest()
    if actual != expected:
        raise ValueError(f"CMU-Prüfsumme für {key} stimmt nicht: {actual}")
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.name + ".part")
    temporary.write_bytes(payload)
    temporary.replace(target)
    return target


# MotionBuilder is Y-up, +Z-forward and +X toward the performer's left.
# Jannik is Z-up, -Y-forward, also +X toward his left.
_AXES = (X, Z, -Y)
_CONVERT = Matrix(_AXES).transposed()
_SIDE = {"L": "Left", "R": "Right"}
_TORSO = (("ROOT_bind", "Hips"), ("Spine0", "LowerBack"), ("Spine1", "Spine"),
          ("Spine2", "Spine1"), ("Neck", "Neck1"), ("Head", "Head"))


class _BVH:
    def __init__(self, path):
        header, motion = re.split(r"(?m)^\s*MOTION\s*$", Path(path).read_text(), maxsplit=1)
        tokens = iter(re.findall(r"[{}]|[^\s{}]+", header))
        self.names, self.parents, self.offsets, channels = [], [], [], []

        def expect(word):
            if next(tokens, None) != word:
                raise ValueError(f"Expected {word} in BVH hierarchy")

        def joint(name, parent, site=False):
            index = len(self.names)
            self.names.append(name)
            self.parents.append(parent)
            expect("{")
            expect("OFFSET")
            self.offsets.append(_CONVERT @ Vector(tuple(float(next(tokens)) for _ in range(3))))
            axes = []
            if not site:
                expect("CHANNELS")
                for _ in range(int(next(tokens))):
                    channel = next(tokens)
                    if channel[0] not in "XYZ" or channel[1:] not in ("position", "rotation"):
                        raise ValueError(f"Unsupported BVH channel: {channel}")
                    axes.append((_AXES["XYZ".index(channel[0])], channel.endswith("rotation")))
            channels.append(axes)
            for entry in tokens:
                if entry == "}":
                    return
                if entry == "JOINT":
                    joint(next(tokens), index)
                elif entry == "End":
                    expect("Site")
                    joint(name + ":end", index, site=True)
                else:
                    raise ValueError(f"Unexpected BVH hierarchy token: {entry}")
            raise ValueError(f"Unclosed BVH joint: {name}")

        expect("HIERARCHY")
        expect("ROOT")
        joint(next(tokens), -1)
        self.index = {name: i for i, name in enumerate(self.names)}
        lines = [line.strip() for line in motion.splitlines() if line.strip()]
        count = int(lines[0].removeprefix("Frames:").strip())
        self.dt = float(lines[1].removeprefix("Frame Time:").strip())
        if count < 1 or len(lines) != count + 2 or not isfinite(self.dt) or self.dt <= 0:
            raise ValueError("Invalid BVH frame count or frame time")
        width = sum(map(len, channels))
        self.frames = []
        for line in lines[2:]:
            values = tuple(map(float, line.split()))
            if len(values) != width or not all(map(isfinite, values)):
                raise ValueError("Invalid BVH motion row")
            row, values = [], iter(values)
            for offset, axes in zip(self.offsets, channels):
                p, q = offset.copy(), Quaternion()
                for axis, rotation in axes:
                    value = next(values)
                    if rotation:
                        # BVH specifies the intrinsic composition order per joint.
                        q = q @ Quaternion(axis, radians(value))
                    else:
                        p += axis * value
                row.append((p, q))
            self.frames.append(row)

    def pose(self, frame):
        lo = min(floor(frame), len(self.frames) - 1)
        hi = min(lo + 1, len(self.frames) - 1)
        mix = frame - lo
        positions, rotations = [], []
        for i, parent in enumerate(self.parents):
            p, q = self.frames[lo][i]
            if mix and hi != lo:
                other_p, other_q = self.frames[hi][i]
                p, q = p.lerp(other_p, mix), q.slerp(other_q, mix)
            if parent >= 0:
                p, q = positions[parent] + rotations[parent] @ p, rotations[parent] @ q
            positions.append(p)
            rotations.append(q.normalized())
        return positions, rotations


class CMUMotion:
    """Sample source seconds in ``[start, end]``; ``apply`` takes elapsed seconds.

    Samples are stateless (including contacts), so stills can render in any
    order. The first sampled root X/Y is the scene origin; subsequent root
    translation and heading are retained. The source file is never edited.
    """

    def __init__(self, path, solver, start=0., end=None, *, face_camera=False, yaw=0.):
        self.solver = solver
        self._source = src = _BVH(path)
        self.frame_count = len(src.frames)
        self.frame_time = src.dt
        self.fps = 1. / src.dt
        self.source_duration = (self.frame_count - 1) * src.dt
        self.start = start
        self.end = self.source_duration if end is None else end
        if not (isfinite(start) and isfinite(self.end) and 0 <= start <= self.end <= self.source_duration):
            raise ValueError("CMU trim must be within the source duration (seconds)")
        self.duration = self.end - self.start
        required = {joint for _, joint in _TORSO}
        for name in _SIDE.values():
            required.update(name + suffix for suffix in
                            ("Shoulder", "Arm", "ForeArm", "Hand", "UpLeg", "Leg", "Foot", "ToeBase"))
        missing = required - src.index.keys()
        if missing:
            raise ValueError(f"Missing MotionBuilder BVH joints: {', '.join(sorted(missing))}")
        p0, q0 = src.pose(start * self.fps)
        self._origin = p0[0]
        if face_camera:
            # CMU captures keep varying root headings; rotate the whole
            # performance about the vertical so it opens toward the camera.
            facing = q0[0] @ Vector((0., -1., 0.))
            if facing.x * facing.x + facing.y * facing.y > 1e-8:
                yaw -= atan2(facing.x, -facing.y)
        self.yaw = Quaternion(Z, yaw)
        self._leg = {}
        self._arm = {}
        self._sole = {}
        source_length = target_length = 0.
        root = solver.rest[b("ROOT_bind")].translation
        root_adjust, ankle_adjust = 0., 0.
        for side, name in _SIDE.items():
            leg = tuple(src.index[name + part] for part in ("UpLeg", "Leg", "Foot", "ToeBase"))
            arm = tuple(src.index[name + part] for part in ("Shoulder", "Arm", "ForeArm", "Hand"))
            self._leg[side], self._arm[side] = leg, arm
            a, k, f = (solver.rest[n].translation for n in solver.legs[side])
            target_length += (k-a).length + (f-k).length
            source_length += src.offsets[leg[1]].length + src.offsets[leg[2]].length
            root_adjust += (root.z - f.z) * .5
            ankle_adjust += sum(src.offsets[i].z for i in leg[:3]) * .5
        self.scale = target_length / source_length
        self._root_adjust = root_adjust + ankle_adjust * self.scale
        self._prepare_feet()

    def _prepare_feet(self):
        """Find ground height and quiet heel/ball intervals on the source clock."""
        src, rig = self._source, self.solver
        markers = {side: [] for side in _SIDE}
        self._ground = {}
        for side in _SIDE:
            foot, toe = self._leg[side][2:]
            to_ball = src.offsets[toe]
            # BVH lacks a heel joint: estimate it behind/below the ankle.
            self._sole[side] = Vector((-to_ball.x * .4, -to_ball.y * .45, to_ball.z))
            ankle = rig.rest[b(side + "_Foot")].translation
            ball = rig.rest[b(side + "_Toe")].translation
            heel = ball.lerp(ankle, 1.45)
            heel.z = rig.floor
            self._ground[side] = (heel, ball)
        for i in range(self.frame_count):
            p, q = src.pose(i)
            for side, points in markers.items():
                foot, toe = self._leg[side][2:]
                tip = src.index.get(src.names[toe] + ":end", toe)
                ankle = rig.rest[b(side + "_Foot")].translation
                target_markers = tuple(p[foot] * self.scale + q[foot] @ (g-ankle)
                                       for g in self._ground[side])
                points.append((p[foot] + q[foot] @ self._sole[side], p[toe], p[tip], target_markers))

        # Estimate support once per instant rather than counting both swing
        # feet equally. The bounded bias compensates marker height drift
        # without flattening actual aerial dance phases.
        lowest = sorted(min(mark.z for side in sample for mark in side[:3])
                        for sample in zip(*markers.values()))
        low = lowest[int(.14 * (len(lowest) - 1))]
        usual = lowest[int(.61 * (len(lowest) - 1))]
        self.source_floor = low + min(.026/self.scale, usual-low)
        self._contacts = {}
        self._skin = {}
        self._heel_skin = {}
        self._sole_points = {}
        to_armature = rig.armature.matrix_world.inverted() @ rig.body.matrix_world
        for side, points in markers.items():
            ankle = rig.rest[b(side + "_Foot")].translation
            ball = rig.rest[b(side + "_Toe")].translation
            foot_dist = (ball - ankle).length
            # Include the edges of the sole and mixed toe/foot weights, not
            # just the lowest rest vertices: these can lead on a tilted foot.
            groups = tuple(rig.body.vertex_groups.get(b(side + "_" + part)) for part in ("Foot", "Toe"))
            ids = [g.index if g else -1 for g in groups]
            calf_group = rig.body.vertex_groups.get(b(side + "_Calf"))
            self._skin[side] = samples = []
            self._heel_skin[side] = heel_samples = []
            self._sole_points[side] = sole_points = []
            for vert in rig.body.data.vertices:
                weights = {g.group: g.weight for g in vert.groups}
                w_foot, w_toe = (weights.get(i, 0.) for i in ids)
                if w_foot + w_toe >= .97:
                    point = to_armature @ vert.co
                    if point.z <= ankle.z:
                        w = w_foot / (w_foot + w_toe)
                        samples.append((w, (point - ankle) * w, (point - ball) * (1.-w)))
                        sole_points.append((w, point))
                elif calf_group is not None and w_foot >= .45:
                    w_calf = weights.get(calf_group.index, 0.)
                    if w_foot + w_calf >= .97:
                        point = to_armature @ vert.co
                        if point.z <= ankle.z:
                            heel_samples.append((point, w_calf / (w_foot + w_calf)))
            self._contacts[side] = contacts = []
            window = max(1, round(.025 / src.dt))
            # Height and velocity thresholds are in target metres, not BVH units.
            for marker in (0, 1):
                quiet = []
                for i, pair in enumerate(points):
                    point = pair[marker]
                    a, c = max(0, i-window), min(self.frame_count-1, i+window)
                    speed = (points[c][marker]-points[a][marker]).length * self.scale / max(src.dt, (c-a)*src.dt)
                    quiet.append(speed < .23 and (point.z-self.source_floor)*self.scale < min(.035, foot_dist*.24))
                begin = 0
                while begin < len(quiet):
                    if not quiet[begin]:
                        begin += 1
                        continue
                    stop = begin + 1
                    while stop < len(quiet) and quiet[stop]:
                        stop += 1
                    if (stop-begin) * src.dt >= .055:
                        anchor = sum((p[3][marker] for p in points[begin:stop]), Vector()) / (stop-begin)
                        contacts.append((begin, stop-1, marker, anchor))
                    begin = stop

    def _align(self, name, rotation):
        rig = self.solver
        rig._align(name, rotation @ rig.rest[name].to_quaternion())

    def _direction(self, name, child, src_child, q):
        """Carry the measured axial twist, with a calibration for the target bind."""
        rest = self.solver.rest
        target_axis = rest[child].translation - rest[name].translation
        source_axis = self._source.offsets[src_child]
        return q @ target_axis.normalized().rotation_difference(source_axis.normalized())

    def _foot_goal(self, side, frame, p, q):
        rig = self.solver
        foot, toe = self._leg[side][2:]
        ankle = rig.rest[b(side + "_Foot")].translation
        ball = rig.rest[b(side + "_Toe")].translation
        stick = self._sole[side]
        src_heel = p[foot] + q[foot] @ stick
        src_tip = p[self._source.index.get(self._source.names[toe] + ":end", toe)]
        clearance = (min(src_heel.z, p[toe].z, src_tip.z) - self.source_floor) * self.scale
        toe_position = q[foot] @ (ball - ankle)
        foot_up, toe_up = q[foot].inverted() @ Z, q[toe].inverted() @ Z
        low = min((foot_up.dot(v_foot) + toe_up.dot(v_toe) + (1.-w) * toe_position.z
                   for w, v_foot, v_toe in self._skin[side]),
                  default=min((q[foot] @ (self._ground[side][0] - ankle)).z, toe_position.z))
        goal = (p[foot] - self._origin) * self.scale
        goal.z = rig.floor + max(0., clearance) - low

        # Blend stable toe or heel anchors in/out over a few frames. Toe contact
        # still permits the heel to roll up; it does not freeze the ankle.
        delta, total = Vector(), 0.
        ramp = .035 / self.frame_time
        for first, last, marker, anchor in self._contacts[side]:
            weight = ease((frame-first+ramp)/ramp) * ease((last+ramp-frame)/ramp)
            if weight:
                point = goal + q[foot] @ (self._ground[side][marker] - ankle)
                delta += (anchor - self._origin * self.scale - point) * weight
                total += weight
        if total:
            goal.x += delta.x / max(1., total)
            goal.y += delta.y / max(1., total)
        return goal

    def _solve_leg(self, side, goal, pole, q):
        rig = self.solver
        joints = rig.legs[side]
        thigh, knee, foot = joints
        a, k, f, toe = self._leg[side]
        rig._ik(joints, goal, pole)
        # Snapshot both directions: the thigh's axial twist rotates the
        # lower leg too, so reading its direction after the twist moves the foot.
        targets = [rig._solved(name).translation for name in joints]
        for i, (source, src_child) in enumerate(((a, k), (k, f))):
            name, child = joints[i:i+2]
            wanted = (targets[i+1] - targets[i]).normalized()
            turn = self._direction(name, child, src_child, q[source])
            axis = (rig.rest[child].translation - rig.rest[name].translation).normalized()
            self._align(name, (turn @ axis).rotation_difference(wanted) @ turn)
        rig._soften_hip_twist(side)
        self._align(foot, q[f])
        self._align(b(side + "_Toe"), q[toe])

    def _heel_clearance(self, side):
        rig = self.solver
        _, knee, foot = rig.legs[side]
        matrices = [rig._solved(n) @ rig.rest[n].inverted() for n in (knee, foot)]
        calf, foot = (mat[2] for mat in matrices)
        # A small buffer for the corrective-smooth and preserve-volume
        # modifiers, which do not follow the linear weight estimate exactly.
        return min((w * (calf.xyz.dot(p) + calf.w) + (1.-w) * (foot.xyz.dot(p) + foot.w)
                    for p, w in self._heel_skin[side]), default=rig.floor + .008) - rig.floor - .008

    def apply(self, seconds):
        """Retarget an elapsed time to Jannik; finite times clamp to the trim."""
        if not isfinite(seconds):
            raise ValueError("CMU sample time must be finite")
        rig, src = self.solver, self._source
        frame = min(self.end, self.start + max(0., seconds)) * self.fps
        p, q = src.pose(frame)
        rig.clear()
        rig.local, rig.cache = {}, {}
        root = b("ROOT_bind")
        pos = (p[0] - self._origin) * self.scale
        pos.z = rig.floor + (p[0].z - self.source_floor) * self.scale + self._root_adjust
        pos = self.yaw @ pos
        turn = self.yaw @ q[0]
        rig._set_world(root, position=pos, turn=turn)
        rot = [self.yaw @ rotation for rotation in q]
        for dest, source in _TORSO[1:]:
            self._align(b(dest), rot[src.index[source]])

        goals = {side: self.yaw @ self._foot_goal(side, frame, p, q) for side in _SIDE}
        # Prevent source/target proportion differences from stretching a planted
        # leg; only lower the hip as far as required to reach a captured step.
        lower = 0.
        for side, goal in goals.items():
            thigh, knee, foot = rig.legs[side]
            a, k, f = (rig.rest[n].translation for n in (thigh, knee, foot))
            reach = (k-a).length + (f-k).length - .001
            d = rig._base(thigh).translation - goal
            z = max(0., reach**2 - d.x**2 - d.y**2)**.5
            lower = max(lower, d.z - z)
        if lower > 0.:
            rig._set_world(root, position=pos - Z * lower, turn=turn)

        for side in _SIDE:
            a, k, f, _ = self._leg[side]
            knee_dir = p[k] - p[a]
            chain_dir = (p[f] - p[a]).normalized()
            pole = knee_dir - chain_dir * knee_dir.dot(chain_dir)
            if pole.length * self.scale < .012:
                pole = pole.lerp(q[a] @ FRONT, 1. - pole.length * self.scale / .012)
            goal = goals[side]
            self._solve_leg(side, goal, self.yaw @ pole, rot)
            for _ in range(3):
                clearance = self._heel_clearance(side)
                if clearance >= -.0005:
                    break
                goal -= Z * clearance
                self._solve_leg(side, goal, pole, q)

            clav, a, k, f = self._arm[side]
            upper, elbow, hand = rig.arms[side]
            self._align(b(side + "_Clavicle"), rot[clav])
            for name, child, source, src_child in ((upper, elbow, a, k), (elbow, hand, k, f)):
                self._align(name, self._direction(name, child, src_child, rot[source]))
            # The proxy forefinger/thumb channels are not individual fingers.
            # Calibrate palm orientation to the source T-pose, then relax digits.
            palm = rig.rest[hand].translation
            along = rig.rest[b(side + "_Mid0")].translation - palm
            wide = rig.rest[b(side + "_Index0")].translation - rig.rest[b(side + "_Pinky0")].translation
            sign = 1 if side == "L" else -1
            self._align(hand, rot[f] @ _frame(X * sign, -Z) @ _frame(along, along.cross(wide) * sign).inverted())
            for suffix, driven in (("UpperArmTwist", upper), ("ForearmTwist", elbow)):
                helper = b(f"{side}_{suffix}")
                if helper in rig.bones:
                    rotation = rig._solved(driven).to_quaternion() @ rig.rest[driven].to_quaternion().inverted()
                    desired = rotation @ rig.rest[helper].to_quaternion()
                    rig._align(helper, rig._base(helper).to_quaternion().slerp(desired, .46))
            rig._fingers(side, .28)
        rig._publish_hands()


def _blend_local(a, b, weight):
    """Interpolate two local pose-bone snapshots, missing bones at identity."""
    identity = Matrix.Identity(4)
    blended = {}
    for name in set(a) | set(b):
        loc_a, rot_a, scale_a = a.get(name, identity).decompose()
        loc_b, rot_b, scale_b = b.get(name, identity).decompose()
        blended[name] = Matrix.LocRotScale(
            loc_a.lerp(loc_b, weight), rot_a.slerp(rot_b, weight),
            scale_a.lerp(scale_b, weight))
    return blended


def _lowest_sole(solver, motion):
    """Lowest evaluated sole point of a posed rig in armature space."""
    lowest = None
    for side, samples in motion._sole_points.items():
        if not samples:
            continue
        foot, toe = b(side + "_Foot"), b(side + "_Toe")
        df = solver._solved(foot) @ solver.rest[foot].inverted()
        dt = solver._solved(toe) @ solver.rest[toe].inverted()
        rf, cf = df[2].xyz, df[2][3]
        rt, ct = dt[2].xyz, dt[2][3]
        for w, point in samples:
            z = w * (rf.dot(point) + cf) + (1. - w) * (rt.dot(point) + ct)
            lowest = z if lowest is None or z < lowest else lowest
    return lowest


def _publish_local(rig, local):
    rig.clear()
    rig.local = local
    rig.cache = {}
    for name, matrix in local.items():
        if name in rig.bones:
            rig.bones[name].matrix_basis = matrix
    rig._changed = set(local)


class MocapSequence:
    """Play trimmed CMU motions back to back with smooth pose crossfades.

    Each clip keeps its source timing; only the transition region blends the
    outgoing tail with the incoming head. The outgoing clip keeps advancing and
    the incoming clip starts at its own beginning, so no captured motion is
    stretched or skipped inside a clip. Blended frames lift the whole pose just
    enough to keep both evaluated soles above the floor.
    """

    def __init__(self, clips, solver, *, crossfade=1.2, face_camera=True):
        if not clips:
            raise ValueError("MocapSequence benötigt mindestens einen Clip.")
        if not isfinite(crossfade) or crossfade <= 0.:
            raise ValueError("Die Übergangsdauer muss positiv und endlich sein.")
        self.solver = solver
        self.motions = [CMUMotion(path, solver, start=start, end=end,
                                  face_camera=face_camera)
                        for path, start, end in clips]
        if len(self.motions) > 1:
            shortest = min(m.duration for m in self.motions)
            if crossfade > .45 * shortest:
                raise ValueError("Der Übergang ist für die kürzeste Aufnahme zu lang.")
        self.crossfade = float(crossfade)
        self.starts = []
        start = 0.
        for i, motion in enumerate(self.motions):
            self.starts.append(start)
            if i < len(self.motions) - 1:
                start += motion.duration - self.crossfade
        self.duration = start + self.motions[-1].duration

    def apply(self, seconds):
        if not isfinite(seconds):
            raise ValueError("Mocap-Sequenzzeit muss endlich sein.")
        t = max(0., min(float(seconds), self.duration))
        index = max(i for i, start in enumerate(self.starts) if start <= t)
        local = t - self.starts[index]
        if index > 0 and local < self.crossfade:
            weight = ease(local / self.crossfade)
            previous = self.motions[index - 1]
            previous.apply(t - self.starts[index - 1])
            old = {name: matrix.copy() for name, matrix in self.solver.local.items()}
            self.motions[index].apply(local)
            new = {name: matrix.copy() for name, matrix in self.solver.local.items()}
            blended = _blend_local(old, new, weight)
            # A blended pose need not respect either clip's foot contacts;
            # lift the whole pose just enough to keep both soles above the floor.
            self.solver.clear()
            self.solver.local = blended
            self.solver.cache = {}
            lowest = _lowest_sole(self.solver, self.motions[index])
            if lowest is not None and lowest < self.solver.floor:
                root = b("ROOT_bind")
                rest = self.solver.rest[root]
                lift = self.solver.floor - lowest
                blended[root] = (rest.inverted()
                                 @ Matrix.Translation((0., 0., lift))
                                 @ rest @ blended[root])
            _publish_local(self.solver, blended)
        else:
            self.motions[index].apply(local)
        return local

"""Transfer Sims absolute local joint tracks onto the existing Blender bones."""
from bisect import bisect_right
import xml.etree.ElementTree as ET

from mathutils import Matrix, Quaternion, Vector

from avatar_private_clips import ROTATION, TRANSLATION, allowed
from avatar_rig import AVATARS, _SIMS

NS = {"c": "http://www.collada.org/2005/11/COLLADASchema"}


def source_rest(avatar_id):
    directory = (_SIMS / "Mark Phillips" if avatar_id == "mark_phillips"
                 else AVATARS[avatar_id][1].parent)
    paths = sorted((directory / "Nude").glob("*.dae"))
    if len(paths) != 1:
        raise ValueError("Keine eindeutige Sims-Rig-Quelle für diesen Avatar")
    try:
        root = ET.parse(paths[0])
    except ET.ParseError as error:
        raise ValueError("Ungültige Sims-Rig-Quelle") from error
    scene = root.find(".//c:visual_scene", NS)
    skin = root.find(".//c:skin", NS)
    source_id = skin.find('c:joints/c:input[@semantic="JOINT"]', NS).get("source")[1:]
    skin_bones = set(skin.find(f'c:source[@id="{source_id}"]/c:Name_array', NS).text.split())
    local, world, parents = {}, {}, {}

    def walk(node, transform, joint):
        elem = node.find("c:matrix", NS)
        if elem is not None:
            values = tuple(map(float, elem.text.split()))
            transform = transform @ Matrix([values[i:i+4] for i in range(0, 16, 4)])
        if node.get("type") == "JOINT":
            name = node.attrib["id"]
            parents[name] = joint
            world[name] = transform
            local[name] = world[joint].inverted() @ transform if joint else transform
            joint = name
        for child in node.findall("c:node", NS):
            walk(child, transform, joint)

    walk(scene, Matrix.Identity(4), None)
    return local, world, parents, skin_bones


def sample(track, at, convert):
    i = bisect_right(track.frames, at)
    if i == 0:
        return convert(track.values[0])
    a = convert(track.values[i - 1])
    if i == len(track.frames):
        return a
    phase = (at - track.frames[i-1]) / (track.frames[i] - track.frames[i-1])
    b = convert(track.values[i])
    return a.slerp(b, phase) if isinstance(a, Quaternion) else a.lerp(b, phase)


def rotation(xyzw):
    x, y, z, w = xyzw
    return Quaternion((w, x, y, z))


class PrivatePose:
    def __init__(self, avatar_id, rig):
        self.rig = rig
        self.local, self.rest, self.parents, skin_bones = source_rest(avatar_id)
        if set(self.rest) != set(rig.data.bones.keys()):
            raise ValueError("Sims- und Blender-Knochen sind nicht deckungsgleich")
        self.offset = {}
        self.inverse_rel = {}
        for name, parent in self.parents.items():
            bone = rig.data.bones[name]
            if (bone.parent.name if bone.parent else None) != parent:
                raise ValueError(f"Abweichende Knochenhierarchie: {name}")
            if name in skin_bones and (bone.head_local - self.rest[name].translation).length > .001:
                raise ValueError(f"Abweichende Bindeposition: {name}")
            self.offset[name] = self.rest[name].inverted() @ bone.matrix_local
            rel = bone.parent.matrix_local.inverted() @ bone.matrix_local if parent else bone.matrix_local
            self.inverse_rel[name] = rel.inverted()

    def _sample(self, clip, seconds):
        # A role's first and last poses need not form a loop.
        at = min(clip.ticks, max(0, seconds) / clip.tick)
        joints, pose = {}, {}
        for name, parent in self.parents.items():
            transform = self.local[name]
            tracks = clip.channels.get(name)
            if tracks:
                loc = sample(tracks[TRANSLATION], at, Vector) if TRANSLATION in tracks else transform.translation
                rot = sample(tracks[ROTATION], at, rotation) if ROTATION in tracks else transform.to_quaternion()
                transform = Matrix.Translation(loc) @ rot.to_matrix().to_4x4()
            joints[name] = joints[parent] @ transform if parent else transform
            pose[name] = joints[name] @ self.offset[name]
        return joints, pose

    def apply(self, clip, seconds):
        if not allowed(self.rig):
            return False
        _, pose = self._sample(clip, seconds)
        for name, parent in self.parents.items():
            transform = pose[parent].inverted() @ pose[name] if parent else pose[name]
            self.rig.pose.bones[name].matrix_basis = self.inverse_rel[name] @ transform
        return True

    def clear(self):
        for bone in self.rig.pose.bones:
            bone.matrix_basis = Matrix.Identity(4)

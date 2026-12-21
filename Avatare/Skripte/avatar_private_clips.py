"""Local read-only TS4 DBPF/S3CLIP reader for the private Blender category.

Only the two observed skeletal channel encodings are supported. No events,
props, scripts or external IK are executed. Format references: SimsWiki
0x6B20C4F3 and the Sims4Tools S3CLIP codec documentation.
"""
from dataclasses import dataclass
from math import isfinite, sqrt
from pathlib import Path
import struct
import zlib

from avatar_outfits import PROPERTY


PACKAGE = (Path.home() / "Documents/Electronic Arts/Die Sims 4/Avatare/Animations"
           / "WW_Desireee_Animations.package")
CATEGORY = "Privat"
CLIP = 0x6B20C4F3
HEADER = 0xBC4A5044
MAGIC = b"_pilC3S_"
TRANSLATION, ROTATION = 0x112, 0x214
# Core humanoid joints required for a usable clip. Some valid Sims 4 clips
# (e.g. DS Get Ready SHOWER / I NEED TO SHAVE) omit the optional Head rotation;
# such clips are still compatible with the shared skeleton and keep Head at rest.
REQUIRED = ("b__ROOT_bind__", "b__Pelvis__", "b__L_Hand__", "b__R_Hand__",
            "b__L_Foot__", "b__R_Foot__")
OPTIONAL = ("b__Head__",)


def allowed(rig):
    return rig is not None and type(rig.get(PROPERTY)) is int and rig[PROPERTY] == 3


def bone_hash(name):
    value = 2166136261
    for byte in name.lower().encode("ascii"):
        value = ((value * 16777619) ^ byte) & 0xFFFFFFFF
    return value


def resources(path):
    if path.stat().st_size > 64 * 1024**2:
        raise ValueError("Sims-Paket zu groß")
    data = path.read_bytes()
    if len(data) < 96 or struct.unpack_from("<4sII", data) != (b"DBPF", 2, 1):
        raise ValueError("DBPF-Format nicht unterstützt")
    count = struct.unpack_from("<I", data, 36)[0]
    index = struct.unpack_from("<Q", data, 64)[0]
    if not 1 <= count <= 4096 or not 96 <= index <= len(data) - 4:
        raise ValueError("Ungültiger DBPF-Index")
    index_flags = struct.unpack_from("<I", data, index)[0]
    if index_flags == 0:
        if index + 4 + 32 * count > len(data):
            raise ValueError("Ungültiger DBPF-Index")
        entry_size, header_size = 32, 4
    elif index_flags == 2:
        # Compact v2 index used by newer Sims 4 packages: 8-byte header,
        # 28-byte entries (type, group, instance, offset, size|flags, expanded, codec).
        if index + 8 + 28 * count > len(data):
            raise ValueError("Ungültiger DBPF-Index")
        entry_size, header_size = 28, 8
    else:
        raise ValueError("DBPF-Index mit gemeinsamen Feldern nicht unterstützt")
    records = {}
    headers = set()
    total = 0
    for j in range(count):
        pos = index + header_size + j * entry_size
        if index_flags == 0:
            typ, group, high, low, offset, size, expanded, codec, _ = struct.unpack_from("<7I2H", data, pos)
            key = group, high, low
            codec &= 0xFFFF
        else:
            typ, group, instance, offset, size, expanded, codec_word = struct.unpack_from("<7I", data, pos)
            key = group, instance, 0
            codec = codec_word & 0xFFFF
        if typ == HEADER:
            headers.add(key)
        if typ != CLIP:
            continue
        size &= 0x7FFFFFFF
        total += expanded
        if (key in records or not 96 <= offset <= offset + size <= index
                or not 1 <= expanded <= 4_000_000 or total > 256 * 1024**2):
            raise ValueError("Ungültiger CLIP-Eintrag")
        raw = data[offset:offset + size]
        if codec == 0x5A42:
            try:
                decoder = zlib.decompressobj()
                raw = decoder.decompress(raw, expanded + 1)
            except zlib.error as error:
                raise ValueError("Ungültige CLIP-Kompression") from error
            if not decoder.eof or decoder.unused_data or decoder.unconsumed_tail:
                raise ValueError("Ungültige CLIP-Kompression")
        elif codec != 0:
            raise ValueError("Unbekannte CLIP-Kompression")
        if len(raw) != expanded:
            raise ValueError("Ungültige CLIP-Länge")
        records[key] = raw
    return {key: raw for key, raw in records.items() if key in headers}


@dataclass(frozen=True)
class Track:
    frames: tuple
    values: tuple


@dataclass(frozen=True)
class Clip:
    key: str
    tick: float
    ticks: int
    channels: dict


def parse(key, raw, names):
    pos = raw.find(MAGIC)
    if pos < 0:
        raise ValueError("CLIP ohne S3CLIP-Spuren")
    data = raw[pos:]
    _, version, _, tick, ticks, _, count, _, table, _, _, _ = struct.unpack_from("<8sIIfHH6I", data)
    if version != 2 or not .001 <= tick <= .1 or not 1 <= ticks <= 9000 or not 48 <= table <= len(data) - 20 * count:
        raise ValueError("Ungültige S3CLIP-Zeitachse")
    hashes = {bone_hash(name): name for name in names}
    if len(hashes) != len(names):
        raise ValueError("Mehrdeutige Knochenkennungen")
    channels = {}
    for i in range(count):
        offset, hash_id, bias, scale, frames, form = struct.unpack_from("<IIffHH", data, table + i * 20)
        name = hashes.get(hash_id)
        if name is None:
            continue
        if not isfinite(bias) or not isfinite(scale) or form not in (TRANSLATION, ROTATION):
            raise ValueError("Nicht unterstützte S3CLIP-Spur")
        width = 8 if form == TRANSLATION else 12
        if not frames or not table + 20 * count <= offset <= len(data) - width * frames:
            raise ValueError("Ungültiger S3CLIP-Framebereich")
        series, times = [], []
        for j in range(frames):
            at = offset + j * width
            frame, signs = struct.unpack_from("<HH", data, at)
            if frame > ticks or (times and frame <= times[-1]):
                raise ValueError("S3CLIP-Keyframes außerhalb des gültigen Zeitrasters")
            if form == TRANSLATION:
                packed = struct.unpack_from("<I", data, at + 4)[0]
                codes = tuple((packed >> (10 * k)) & 1023 for k in range(3))
                divisor = 1023
            else:
                codes = struct.unpack_from("<4H", data, at + 4)
                divisor = 4095
                if max(codes) > divisor:
                    raise ValueError("Ungültiges Quaternionformat")
            values = tuple(bias + (-1 if signs >> k & 1 else 1) * scale * v / divisor
                           for k, v in enumerate(codes))
            if form == ROTATION:
                norm = sqrt(sum(v*v for v in values))
                if not .99 <= norm <= 1.01:
                    raise ValueError("Ungültiges CLIP-Quaternion")
                values = tuple(v / norm for v in values)
            elif any(abs(v) > 10 for v in values):
                raise ValueError("Ungültige CLIP-Verschiebung")
            times.append(frame)
            series.append(values)
        tracks = channels.setdefault(name, {})
        if form in tracks:
            raise ValueError("Doppelte S3CLIP-Spur")
        tracks[form] = Track(tuple(times), tuple(series))
    if not all(name in channels and ROTATION in channels[name] for name in REQUIRED):
        raise ValueError("CLIP passt nicht zum humanoiden Rig")
    return Clip(key, tick, ticks, channels)


def catalog(rig, path=PACKAGE):
    if not allowed(rig) or not path.is_file():
        return {}
    names = tuple(rig.data.bones.keys())
    clips = {}
    for key, raw in resources(path).items():
        label = f"{key[0]:08x}_{key[1]:08x}{key[2]:08x}"
        try:
            clips[label] = parse(label, raw, names)
        except (ValueError, struct.error):
            continue
    return clips

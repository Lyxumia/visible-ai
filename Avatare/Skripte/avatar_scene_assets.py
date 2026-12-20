"""Build the local Fitnessstudio/Badezimmer runtime assets from approved TS4 packs.

Reads only the explicitly approved local packs (SYB_Crossfit_reborn, SYB_Mozaic_Set,
RASCGAL Workout Animation Pack, iyaS Razor accessory metadata, DS Get Ready Animation
Pack), never modifies a source package, avatar master/GLB, or any body-hair texture.
Outputs compact runtime files under ``web/static/avatar3d/scenes/`` and
``web/static/avatar3d/animations_scenes.glb`` plus a provenance/diagnostics manifest.
"""
from __future__ import annotations

import gzip
import hashlib
import io
import json
import struct
import sys
import zlib
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
from avatar_private_clips import parse, resources as clip_resources  # noqa: E402

SOURCE = Path.home() / "Documents/Electronic Arts/Die Sims 4/Avatare/Animations"
OUT = ROOT / "web/static/avatar3d/scenes"
OUT.mkdir(parents=True, exist_ok=True)
EXTRA = ROOT / "web/static/avatar3d/animations_extra.glb"
SCENE_GLB = ROOT / "web/static/avatar3d/animations_scenes.glb"
REF = ROOT / "Avatare/Animations/ballet01.json.gz"

APPROVED = {
    "workout": "[RASCGAL] WORKOUT Animation Pack.package",
    "getready": "DS_GETREADYANIMATIONPACK.package.crdownload",
    "razor": "iyaS_TS4RazorAcc_BraceletRightUNI/iyaS_TS4RazorAcc_BraceletRightUNI.package",
}

# (output file, source package folder, DDS instance-low key, target size)
TEXTURES = {
    "gym_rubber.png": ("SYB_Crossfit_reborn/SYB_Crossfit_Reborn_Rubber_floor.package", "fe2c12e7", (512, 512)),
    "bath_floor_mosaic.png": ("SYB_Mozaic_Set/SYB_Mozaic_Platform_Tiles.package", "e0f74043", (512, 512)),
    "bath_wall_mosaic.png": ("SYB_Mozaic_Set/SYB_Mozaic_Wallpaper_Tiles.package", "bc803e1c", (512, 512)),
    "bath_shower_mosaic.png": ("SYB_Mozaic_Set/SYB_Mozaic_Tiles_Floor.package", "ffa69d6b", (512, 512)),
    "poster_1.png": ("SYB_Crossfit_reborn/SYB_Crossfit_Reborn_Poster.package", "508710ab", (256, 384)),
    "poster_2.png": ("SYB_Crossfit_reborn/SYB_Crossfit_Reborn_Poster.package", "2202a058", (256, 384)),
    "poster_3.png": ("SYB_Crossfit_reborn/SYB_Crossfit_Reborn_Poster.package", "157a8942", (256, 384)),
    "timer_face.png": ("SYB_Crossfit_reborn/SYB_Crossfit_Reborn_Timer.package", "d25b41f0", (256, 256)),
}

CLIPS = [
    ("workout", "rascgal_workout_01", 0),
    ("workout", "rascgal_workout_02", 1),
    ("workout", "rascgal_workout_03", 2),
    ("getready", "ds_getready_01", 0),
    ("getready", "ds_getready_02", 1),
    ("getready", "ds_getready_03", 2),
]


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dbpf_resources(path: Path) -> list[tuple[int, int, int, int, bytes]]:
    data = path.read_bytes()
    if len(data) < 96 or data[:4] != b"DBPF":
        raise ValueError(f"Kein DBPF-Paket: {path}")
    count = struct.unpack_from("<I", data, 36)[0]
    index = struct.unpack_from("<Q", data, 64)[0]
    out = []
    for j in range(count):
        typ, group, inst_hi, inst_lo, offset, size, _exp, codec, _ = struct.unpack_from(
            "<7I2H", data, index + 4 + j * 32)
        size &= 0x7FFFFFFF
        raw = data[offset:offset + size]
        if codec == 0x5A42:
            try:
                raw = zlib.decompress(raw)
            except Exception:
                continue
        elif codec != 0:
            continue
        out.append((typ, group, inst_hi, inst_lo, raw))
    return out


def decode_dst(raw: bytes) -> bytes | None:
    """Reorder TS4 DST5/DST1 block layout into DXT5/DXT1 for Pillow's DDS reader."""
    if raw[:4] != b"DDS ":
        return None
    codec = raw[84:88]
    if codec == b"DST5":
        src = raw[128:]
        n = len(src) // 16
        p0, p1, p2, p3 = src[:2 * n], src[2 * n:6 * n], src[6 * n:12 * n], src[12 * n:16 * n]
        out = bytearray(16 * n)
        for i in range(n):
            o = 16 * i
            out[o:o + 2] = p0[2 * i:2 * i + 2]
            out[o + 2:o + 8] = p2[6 * i:6 * i + 6]
            out[o + 8:o + 12] = p1[4 * i:4 * i + 4]
            out[o + 12:o + 16] = p3[4 * i:4 * i + 4]
        target = b"DXT5"
    elif codec == b"DST1":
        src = raw[128:]
        n = len(src) // 16
        out = bytearray(8 * n)
        for i in range(n):
            out[8 * i:8 * i + 4] = src[4 * i:4 * i + 4]
            out[8 * i + 4:8 * i + 8] = src[4 * n + 4 * i:4 * n + 4 * i + 4]
        target = b"DXT1"
    else:
        return None
    fixed = bytearray(raw)
    fixed[84:88] = target
    fixed[128:] = out
    return bytes(fixed)


def _package_texture(package: Path, instance_low: str) -> Image.Image | None:
    want = int(instance_low, 16)
    for typ, _group, _hi, inst_lo, raw in dbpf_resources(package):
        if typ != 0x00B2D882 or inst_lo != want:
            continue
        dds = decode_dst(raw)
        if not dds:
            continue
        try:
            image = Image.open(io.BytesIO(dds))
            image.load()
            return image.convert("RGB")
        except Exception:
            continue
    return None


def build_textures(manifest: dict) -> None:
    made = {}
    for name, (rel, key, size) in TEXTURES.items():
        package = SOURCE / rel
        image = _package_texture(package, key)
        if image is None:
            raise RuntimeError(f"Textur {name} ({rel}/{key}) nicht decodierbar")
        image = image.resize(size, Image.LANCZOS)
        path = OUT / name
        image.save(path, optimize=True)
        made[name] = {
            "bytes": path.stat().st_size,
            "source_package": package.name,
            "sha256_package": _sha256(package),
            "resource": key,
        }
    manifest["textures"] = made


def _glb_load(path: Path) -> tuple[dict, bytes]:
    data = path.read_bytes()
    offset = 12
    doc = binary = None
    while offset < len(data):
        length, kind = struct.unpack_from("<II", data, offset)
        offset += 8
        chunk = data[offset:offset + length]
        offset += length
        if kind == 0x4E4F534A:
            doc = json.loads(chunk.decode("utf-8"))
        elif kind == 0x004E4942:
            binary = chunk
    if doc is None or binary is None:
        raise ValueError(f"Ungültiges GLB: {path}")
    return doc, binary


def _glb_save(path: Path, doc: dict, binary: bytes) -> None:
    while len(binary) % 4:
        binary += b"\0"
    doc["buffers"] = [{"byteLength": len(binary)}]
    encoded = json.dumps(doc, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    while len(encoded) % 4:
        encoded += b" "
    total = 12 + 8 + len(encoded) + 8 + len(binary)
    path.write_bytes(
        struct.pack("<III", 0x46546C67, 2, total)
        + struct.pack("<II", len(encoded), 0x4E4F534A) + encoded
        + struct.pack("<II", len(binary), 0x004E4942) + binary
    )


def _clip_candidates(package: Path, reference: dict) -> list[dict]:
    names = tuple(reference["rest_local"]["jannik_schumann"].keys())
    out = []
    for key, raw in sorted(clip_resources(package).items(), key=lambda kv: kv[0][2]):
        try:
            out.append({"key": tuple(key), "clip": parse(str(key), raw, names)})
        except Exception as exc:  # incompatible non-humanoid clip resource
            out.append({"key": tuple(key), "error": str(exc)})
    return out


def build_animations(manifest: dict) -> None:
    reference = json.load(gzip.open(REF, "rt", encoding="utf-8"))
    extra_doc, _ = _glb_load(EXTRA)
    nodes = extra_doc["nodes"]
    bone_nodes = [(i, n["name"]) for i, n in enumerate(nodes) if n.get("name", "").startswith("b__")]
    doc = {
        "asset": {"version": "2.0", "generator": "avatar_scene_assets.py"},
        "scene": 0,
        "scenes": extra_doc.get("scenes", [{"nodes": [len(nodes) - 1]}]),
        "nodes": nodes,
        "animations": [],
        "accessors": [],
        "bufferViews": [],
        "buffers": [],
    }
    binary = bytearray()
    accessors, views = doc["accessors"], doc["bufferViews"]

    def add_accessor(values: list[float], component_type: str, gltf_type: str, comps: int,
                     with_bounds: bool = False) -> int:
        while len(binary) % 4:
            binary.append(0)
        start = len(binary)
        if component_type == "f":
            raw = struct.pack("<%df" % len(values), *values)
        else:
            raw = b"".join(struct.pack(component_type, v) for v in values)
        binary.extend(raw)
        views.append({"buffer": 0, "byteOffset": start, "byteLength": len(raw)})
        accessor = {
            "bufferView": len(views) - 1,
            "componentType": 5126 if component_type == "f" else 5123,
            "count": len(values) // comps,
            "type": gltf_type,
        }
        if with_bounds:
            accessor["min"] = [min(values)]
            accessor["max"] = [max(values)]
        accessors.append(accessor)
        return len(accessors) - 1

    rest = {
        name: {
            "translation": nodes[i].get("translation", [0, 0, 0]),
            "rotation": nodes[i].get("rotation", [0, 0, 0, 1]),
            "scale": nodes[i].get("scale", [1, 1, 1]),
        }
        for i, name in bone_nodes
    }
    cache: dict[str, list[dict]] = {}
    clip_durations: dict[str, float] = {}
    for group, out_name, ordinal in CLIPS:
        package = SOURCE / APPROVED[group]
        cache.setdefault(group, _clip_candidates(package, reference))
        parsed = [x for x in cache[group] if "clip" in x]
        if ordinal >= len(parsed):
            raise RuntimeError(f"Clip {ordinal} fehlt in {package.name}")
        clip = parsed[ordinal]["clip"]
        duration = clip.tick * clip.ticks
        anim = {"name": out_name, "channels": [], "samplers": []}
        for node_i, name in bone_nodes:
            channel = clip.channels.get(name, {})
            for path, form, width, default in (
                ("translation", "lf", 3, rest[name]["translation"]),
                ("rotation", "rf", 4, rest[name]["rotation"]),
                ("scale", None, 3, rest[name]["scale"]),
            ):
                frames = channel.get(form) if form else None
                vals = channel.get(form.replace("lf", "lv").replace("rf", "rv")) if form else None
                if frames and vals:
                    times = [f * clip.tick for f in frames]
                    rows = [tuple(vals[i * width:(i + 1) * width]) for i in range(len(frames))]
                    if times[0] > 1e-7:
                        times.insert(0, 0.0)
                        rows.insert(0, rows[0])
                    if times[-1] < duration - 1e-6:
                        times.append(duration)
                        rows.append(rows[-1])
                    flat_rows = [v for row in rows for v in row]
                else:
                    times = [0.0, duration]
                    flat_rows = list(default) * 2
                in_acc = add_accessor(times, "f", "SCALAR", 1, True)
                out_acc = add_accessor(flat_rows, "f", "VEC3" if width == 3 else "VEC4", width)
                anim["samplers"].append({"input": in_acc, "output": out_acc,
                                         "interpolation": "LINEAR" if (form and frames and vals) else "STEP"})
                anim["channels"].append({"sampler": len(anim["samplers"]) - 1,
                                         "target": {"node": node_i, "path": path}})
        doc["animations"].append(anim)
        clip_durations[out_name] = round(duration, 3)
    _glb_save(SCENE_GLB, doc, bytes(binary))
    manifest["animations"] = {
        "file": SCENE_GLB.name,
        "bytes": SCENE_GLB.stat().st_size,
        "clips": [{"name": n, "kind": g, "index": i, "duration": clip_durations[n]} for g, n, i in CLIPS],
        "channels_per_clip": len(doc["animations"][0]["channels"]),
        "source": {
            group: {"package": Path(APPROVED[group]).name, "sha256": _sha256(SOURCE / APPROVED[group])}
            for group in ("workout", "getready")
        },
    }


def main() -> None:
    manifest = {
        "version": 1,
        "generated": "local",
        "source_policies": {
            "approved_folders": ["SYB_Crossfit_reborn", "SYB_Mozaic_Set"],
            "approved_packages": [APPROVED["workout"], APPROVED["getready"], APPROVED["razor"]],
            "no_body_hair_or_avatar_master_changes": True,
            "no_private_or_production_data": True,
        },
    }
    build_textures(manifest)
    build_animations(manifest)
    reference = json.load(gzip.open(REF, "rt", encoding="utf-8"))
    ready = _clip_candidates(SOURCE / APPROVED["getready"], reference)
    manifest["diagnostics"] = {
        "getready_clip_resources": len(ready),
        "getready_compatible": sum(1 for item in ready if "clip" in item),
        "getready_rejected": [
            {"key": list(item["key"]), "reason": item.get("error", "")}
            for item in ready if "clip" not in item
        ],
        "missing_devices": {
            "crosstrainer": (
                "Kein Crosstrainer-Paket in SYB_Crossfit_reborn; vorhanden sind Treadmill, Rower, "
                "Bike_Erg, Benchpress_rack, Pullup_bar, Hanteln, Kettlebells, Medball, Box_jump u. a. "
                "Crosstrainer-Geometrie, -Mechanik und -Animation fehlen vollständig."
            ),
            "equipment_specific_animations": (
                "RASCGAL Workout enthält 3 Hantel-Bizeps-Curl-Clips (sitzend, stehend mit/ohne "
                "Sprechpausen), keine gerätespezifischen Laufband-/Ruder-/Crosstrainer-Loops. "
                "Die Animationsbibliothek ergänzt Deadlift und Squats aus dem Eliza-Paket; das "
                "Equipment wird im Client zeitlich an den aktiven Clip gekoppelt."
            ),
            "razor_geometry": (
                "iyaS-Paket enthält 4 GEOM/4 RLES-Texturen (kein DDS); der Rasierer wird als kompakte "
                "WebGL-Geometrie mit der rechten Hand gekoppelt, ohne Avatar-Master zu ändern."
            ),
            "water_steam_audio": (
                "In den Quellpaketen nicht enthalten; im Client prozedural (Partikel, Dampf, WebAudio)."
            ),
            "bath_shower_animation": (
                "Die früher abgelehnten DS-Get-Ready-Clips SHOWER und I NEED TO SHAVE (2x) fehlten "
                "nur im optionalen b__Head__-Kanal und sind jetzt in animations_library.glb importiert. "
                "bad_shower spielt SHOWER; bad_bath nutzt In the Bathtub, bad_hair Brushing Hair. "
                "Wasser, Dampf, Schaum und Sound bleiben prozedurale Client-Effekte."
            ),
            "razor_animation": (
                "Rasierclips sind jetzt vorhanden: (M)(IDLE) SHAVE, (M)(TALK) SHAVE, I NEED TO SHAVE (2x), "
                "Shaving (LS Preparing for a Date) und After Shave; der prozedurale Rasierer bleibt "
                "an die rechte Hand gekoppelt."
            ),
        },
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print("SCENE_ASSETS_OK", {
        k: (v.get("bytes") if isinstance(v, dict) and "bytes" in v else k)
        for k, v in manifest.items() if k != "diagnostics"
    })
    print("SCENE_ASSETS_DIAG", manifest["diagnostics"])


if __name__ == "__main__":
    main()

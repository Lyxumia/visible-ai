#!/usr/bin/env python3
"""Build the compact, independent Cylinder-Edition animation pack.

- Extracts only the catalogued standing/therapeutic/communication clips from the
  existing animation packs (no apartment, walking, sitting or prop clips).
- Copies the retarget rest-pose data from ``avatar3d.js`` into a standalone JSON
  so the cylinder engine does not depend on the apartment engine script.
- Writes a suitability catalogue (source, layer, tags, duration, root travel).

Usage: .venv/bin/python tools/build_cylinder_assets.py
"""
from __future__ import annotations

import json
import re
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT / "web/static/avatar3d"
OUT_DIR = ROOT / "web/static/cylinder"
OUT_DIR.mkdir(parents=True, exist_ok=True)

# Curated selection: every clip is a standing clip with no travelling/root
# movement (see activities.json motion metadata).  Still verified numerically
# and visually after building.
SELECTION: list[tuple[str, str, str, list[str], str]] = [
    # (source glb, clip, layer, tags, purpose)
    ("animations.glb", "stand", "base", ["posture"], "ruhiger Grundstand"),
    ("animations.glb", "breath", "base", ["breathing"], "Atmung"),
    ("animations.glb", "weight_shift", "base", ["posture", "weight_shift"], "Gewichtsverlagerung"),
    ("animations.glb", "relaxed", "base", ["posture", "relaxed"], "entspannte Haltung"),
    ("animations.glb", "blink", "micro", ["blink"], "Blinzeln"),
    ("animations.glb", "gaze", "micro", ["gaze"], "Augenbewegung"),
    ("animations.glb", "hands_hips", "gesture", ["hands_hips"], "Hände in die Hüften"),
    ("animations.glb", "stretch", "gesture", ["stretch"], "Strecken"),
    ("animations.glb", "greet", "gesture", ["wave"], "Winken"),
    ("animations.glb", "farewell", "gesture", ["wave"], "Verabschieden"),
    ("animations.glb", "talk", "speech", ["talk", "gesture"], "Sprechgestik"),
    ("animations.glb", "listen", "speech", ["listening"], "Zuhörhaltung"),
    ("animations.glb", "laugh", "emotion", ["laugh", "happy"], "Lachen"),
    ("animations.glb", "think", "emotion", ["thinking"], "Nachdenken"),
    ("animations_library.glb", "ds_smirk_01", "gesture", ["arms_crossed"], "Arme verschränken"),
    ("animations_library.glb", "ds_smirk_07", "gesture", ["arms_crossed"], "Arme verschränken Variante"),
    ("animations_library.glb", "ds_smirk_04", "gesture", ["hands_together"], "Hände zusammenführen"),
    ("animations_library.glb", "ds_smirk_08", "gesture", ["hands_together"], "Hände vor dem Körper"),
    ("animations_library.glb", "a2_begruessung_02", "gesture", ["greeting", "friendly"], "freundliche Begrüßung"),
    ("animations_library.glb", "a2_begruessung_03", "gesture", ["greeting"], "kurze Begrüßung"),
    ("animations_library.glb", "a2_begruessung_06", "gesture", ["greeting", "wave"], "winkende Begrüßung"),
    ("animations_library.glb", "a2_lachen_01", "emotion", ["laugh", "happy"], "Kichern"),
    ("animations_library.glb", "a2_lachen_02", "emotion", ["laugh", "happy"], "Lautes Lachen"),
    ("animations_library.glb", "a2_emotion_03", "emotion", ["annoyed"], "genervt"),
    ("animations_library.glb", "a2_emotion_04", "emotion", ["annoyed"], "kritisch"),
    ("animations_library.glb", "a2_emotion_05", "emotion", ["surprised", "confused"], "überrascht/verwirrt"),
    ("animations_library.glb", "a2_emotion_06", "emotion", ["sad"], "traurig/bedrückt"),
    ("animations_library.glb", "a2_ausdrucksgeste_04", "gesture", ["expressive"], "Ausdrucksgeste"),
    ("animations_library.glb", "a2_ausdrucksgeste_05", "gesture", ["expressive"], "Ausdrucksgeste"),
    ("animations_library.glb", "a2_ausdrucksgeste_06", "gesture", ["expressive"], "Ausdrucksgeste"),
    ("animations_library.glb", "a2_ausdrucksgeste_11", "gesture", ["expressive"], "Ausdrucksgeste"),
    ("animations_library.glb", "a2_stehgespraech_01", "speech", ["talk"], "Stehgespräch"),
    ("animations_library.glb", "a2_stehgespraech_02", "speech", ["listen"], "Stehgespräch zuhören"),
    ("animations_library.glb", "a2_stehgespraech_03", "speech", ["talk"], "Stehgespräch"),
    ("animations_library.glb", "a2_stehgespraech_04", "speech", ["listen"], "Stehgespräch zuhören"),
    ("animations_library.glb", "ls_talk2_02", "speech", ["talk"], "normales Sprechen"),
    ("animations_library.glb", "ls_talk2_03", "speech", ["talk", "happy"], "fröhliches Sprechen"),
    ("animations_library.glb", "ls_talk2_04", "speech", ["listen"], "normales Zuhören"),
    ("animations_library.glb", "ls_talk2_05", "emotion", ["angry", "talk"], "verärgertes Sprechen"),
    ("animations_library.glb", "ls_talk2_06", "speech", ["listen", "happy"], "fröhliches Zuhören"),
    ("animations_library.glb", "ls_talk2_07", "emotion", ["sad", "talk"], "trauriges Sprechen"),
    ("animations_library.glb", "ls_emotions_01", "gesture", ["nod", "shake"], "Nein-Sagen/Zuhören"),
    ("animations_library.glb", "ls_emotions_04", "gesture", ["nod", "shake"], "Nein-Sagen/Sprechen"),
    ("animations_library.glb", "ls_confessing_14", "gesture", ["affection", "wave"], "warmes Winken"),
]


def read_glb(path: Path):
    raw = path.read_bytes()
    magic, version, _length = struct.unpack_from("<III", raw, 0)
    if magic != 0x46546C67 or version != 2:
        raise ValueError(f"not GLB v2: {path}")
    off, doc, binary = 12, None, b""
    while off < len(raw):
        ln, kind = struct.unpack_from("<II", raw, off)
        off += 8
        chunk = raw[off:off + ln]
        off += ln
        if kind == 0x4E4F534A and doc is None:
            doc = json.loads(chunk.decode("utf-8"))
        elif kind == 0x004E4942 and not binary:
            binary = chunk
    if doc is None:
        raise ValueError(f"missing JSON chunk: {path}")
    return doc, binary


def write_glb(path: Path, doc: dict, binary: bytes) -> None:
    js = json.dumps(doc, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    js += b" " * ((4 - len(js) % 4) % 4)
    binary = binary + b"\0" * ((4 - len(binary) % 4) % 4)
    total = 12 + 8 + len(js) + 8 + len(binary)
    path.write_bytes(
        struct.pack("<III", 0x46546C67, 2, total)
        + struct.pack("<II", len(js), 0x4E4F534A) + js
        + struct.pack("<II", len(binary), 0x004E4942) + binary
    )


def build_pack() -> tuple[Path, dict]:
    sources = {}
    for src_name in sorted({s[0] for s in SELECTION}):
        sources[src_name] = read_glb(SRC_DIR / src_name)
    # Output node hierarchy from animations.glb (same skeleton nodes in every pack).
    base_doc, _ = sources["animations.glb"]
    out_nodes = []
    for node in base_doc.get("nodes", []):
        out_nodes.append({k: v for k, v in node.items() if k in ("name", "children", "translation", "rotation", "scale", "matrix")})
    name_to_out = {}
    for i, n in enumerate(out_nodes):
        if n.get("name"):
            name_to_out[n["name"]] = i

    new_accessors: list[dict] = []
    new_views: list[dict] = []
    new_bin = bytearray()
    new_anims: list[dict] = []
    meta_doc = json.loads((ROOT / "web/static/avatar3d/activities.json").read_text(encoding="utf-8"))
    act_by_id = {a.get("id"): a for a in meta_doc.get("activities", [])}
    catalog = []

    def append_view(src_bin: bytes, view: dict) -> int:
        start = view.get("byteOffset", 0)
        length = view["byteLength"]
        while len(new_bin) % 4:
            new_bin.append(0)
        off = len(new_bin)
        new_bin.extend(src_bin[start:start + length])
        nv = {"buffer": 0, "byteLength": length}
        if off:
            nv["byteOffset"] = off
        new_views.append(nv)
        return len(new_views) - 1

    for src_name, clip_name, layer, tags, purpose in SELECTION:
        doc, binary = sources[src_name]
        anim = next((a for a in doc.get("animations", []) if a.get("name") == clip_name), None)
        if anim is None:
            print(f"WARN missing clip {clip_name} in {src_name}")
            continue
        src_nodes = doc.get("nodes", [])
        src_accs = doc.get("accessors", [])
        src_views = doc.get("bufferViews", [])
        acc_map = {}
        view_map = {}

        def remap_acc(idx: int) -> int:
            if idx in acc_map:
                return acc_map[idx]
            acc = src_accs[idx]
            bv_idx = acc.get("bufferView")
            if bv_idx is None:
                raise ValueError("animation accessor without bufferView")
            if bv_idx not in view_map:
                view_map[bv_idx] = append_view(binary, src_views[bv_idx])
            na = {
                "bufferView": view_map[bv_idx],
                "componentType": acc["componentType"],
                "count": acc["count"],
                "type": acc["type"],
            }
            if acc.get("byteOffset", 0):
                na["byteOffset"] = acc["byteOffset"]
            if acc.get("normalized"):
                na["normalized"] = True
            acc_map[idx] = len(new_accessors)
            new_accessors.append(na)
            return acc_map[idx]

        samplers = []
        for s in anim.get("samplers", []):
            samplers.append({
                "input": remap_acc(s["input"]),
                "output": remap_acc(s["output"]),
                "interpolation": s.get("interpolation", "LINEAR"),
            })
        channels = []
        for ch in anim.get("channels", []):
            tgt = ch.get("target") or {}
            src_node_idx = tgt.get("node")
            if src_node_idx is None or src_node_idx >= len(src_nodes):
                continue
            node_name = src_nodes[src_node_idx].get("name")
            out_idx = name_to_out.get(node_name)
            if out_idx is None:
                continue
            channels.append({"sampler": ch["sampler"], "target": {"node": out_idx, "path": tgt.get("path")}})
        new_anims.append({"name": clip_name, "channels": channels, "samplers": samplers})
        # duration from input accessor max or timestamps
        try:
            inp = src_accs[anim["samplers"][0]["input"]]
            dur = float((inp.get("max") or [0])[0])
            if dur <= 0:
                # read last timestamp from binary
                view = src_views[inp["bufferView"]]
                start = view.get("byteOffset", 0) + inp.get("byteOffset", 0)
                count = inp["count"]
                if inp["componentType"] == 5126 and count:
                    dur = struct.unpack_from("<f", binary, start + (count - 1) * 4)[0]
        except Exception:
            dur = 0.0
        act = act_by_id.get(clip_name) or {}
        motion = act.get("motion") or {}
        catalog.append({
            "clip": clip_name,
            "source": src_name,
            "layer": layer,
            "tags": tags,
            "purpose": purpose,
            "name": act.get("name") or clip_name,
            "duration": round(dur, 3),
            "loop": layer in ("base", "micro") or clip_name in ("ds_smirk_01", "ds_smirk_04", "ds_smirk_07", "ds_smirk_08"),
            "root_travel_reported": motion.get("root_travel"),
            "mean_speed_reported": motion.get("mean_speed"),
            "posture_reported": motion.get("posture"),
            "traveling_reported": bool(motion.get("traveling")),
        })

    doc_out = {
        "asset": {"version": "2.0", "generator": "MATEO VIEW Cylinder Edition asset builder"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": out_nodes,
        "animations": new_anims,
        "accessors": new_accessors,
        "bufferViews": new_views,
        "buffers": [{"byteLength": len(new_bin)}],
    }
    out_path = OUT_DIR / "cylinder_animations.glb"
    write_glb(out_path, doc_out, bytes(new_bin))
    manifest = {
        "version": "cylinder-edition-1",
        "description": "Kuratierte, stehende Zylinder-Animationen ohne Wohnung, Möbel, Sitzen, Laufen oder Root-Motion-Reisen.",
        "layers": ["base", "micro", "emotion", "gesture", "speech"],
        "clips": catalog,
        "excluded": {
            "reason": "Nicht für dauerhaft stehenden Zylinder-Avatar geeignet",
            "categories": ["sitzen", "liegen", "gehen", "laufen", "tanzen", "Möbel/Props", "Küche/Bad/Arbeit", "Mehrbewohner/Paare"],
        },
    }
    (OUT_DIR / "cylinder_animations.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (ROOT / "docs/cylinder_animation_catalog.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return out_path, manifest


def extract_rig() -> None:
    text = (ROOT / "web/static/avatar3d.js").read_text(encoding="utf-8")
    m = re.search(r"var SRC_REST = (\{.*?\});\n", text)
    if not m:
        raise SystemExit("SRC_REST not found in avatar3d.js")
    data = json.loads(m.group(1))
    (OUT_DIR / "cylinder_rig.json").write_text(json.dumps(data, separators=(",", ":")) + "\n", encoding="utf-8")


if __name__ == "__main__":
    extract_rig()
    path, manifest = build_pack()
    print(f"wrote {path} ({path.stat().st_size} bytes), {len(manifest['clips'])} clips")
    print(json.dumps([(c['clip'], c['duration'], c['layer']) for c in manifest['clips']], ensure_ascii=False, indent=1))

"""Automatischer Import kompatibler Sims-4-Animationspakete aus dem zentralen Animationsordner.

Liest jedes *.package (DBPF/S3CLIP), übernimmt nur Clips mit vollständigem humanoidem Rig
(Pflichtknochen) und schreibt kompakte, gzip-komprimierte Knochenspuren nach Avatare/Animations.
Die Ruhematrizen der sieben Avatare stammen aus der zentralen Ballett-Referenz. Aufruf:
    python Avatare/Skripte/avatar_sims_import.py [--dir ORDNER]
"""
from __future__ import annotations
import argparse, gzip, hashlib, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from avatar_private_clips import resources, parse, ROTATION, TRANSLATION

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "Animations"
REF = OUT / "ballet01.json.gz"
DEFAULT_DIR = Path.home() / "Documents" / "Electronic Arts" / "Die Sims 4" / "Avatare" / "Animations"


def extract(package: Path, reference: dict) -> dict | None:
    names = tuple(reference["rest_local"]["jannik_schumann"].keys())
    raw = resources(package)
    if not raw:
        return None
    clips = []
    for idx, (key, data) in enumerate(sorted(raw.items(), key=lambda kv: kv[0][2])):
        try:
            clip = parse(str(key), data, names)
        except (ValueError, Exception):
            continue
        static = clip.ticks <= 2
        ch = {}
        for bone, tracks in clip.channels.items():
            out = {}
            if TRANSLATION in tracks:
                t = tracks[TRANSLATION]
                out["lf"] = list(t.frames); out["lv"] = [round(v, 5) for row in t.values for v in row]
            if ROTATION in tracks:
                t = tracks[ROTATION]
                out["rf"] = list(t.frames); out["rv"] = [round(v, 5) for row in t.values for v in row]
            ch[bone] = out
        clips.append({"id": f"sims_{idx+1:02d}", "tick": round(clip.tick, 6), "ticks": clip.ticks,
                      "static": static, "channels": ch})
    if not clips:
        return None
    digest = hashlib.sha256(package.read_bytes()).hexdigest()
    return {"version": 1, "source": package.name, "sha256": digest,
            "rest_local": reference["rest_local"], "rest_offset": reference["rest_offset"], "clips": clips}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dir", type=Path, default=DEFAULT_DIR)
    args = ap.parse_args()
    if not REF.is_file():
        raise SystemExit(f"Referenz fehlt: {REF}")
    reference = json.load(gzip.open(REF, "rt", encoding="utf-8"))
    OUT.mkdir(parents=True, exist_ok=True)
    imported = 0
    for package in sorted(args.dir.glob("*.package")):
        target = OUT / f"{package.stem}.json.gz"
        if package.name.startswith("Simsation_Ballet01"):
            target = REF
        if target.exists() and target != REF:
            continue
        doc = extract(package, reference)
        if doc is None:
            print(f"UEBERSPRUNGEN {package.name}: keine kompatiblen Clips")
            continue
        if target == REF:
            print(f"VORHANDEN {package.name}: {len(doc['clips'])} Clips in {REF.name}")
            continue
        with gzip.open(target, "wt", encoding="utf-8") as fh:
            json.dump(doc, fh, separators=(",", ":"))
        imported += 1
        print(f"IMPORTIERT {package.name}: {len(doc['clips'])} Clips -> {target.name} ({target.stat().st_size} Bytes)")
    return 0 if imported >= 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())

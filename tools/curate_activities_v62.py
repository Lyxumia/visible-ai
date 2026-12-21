"""Curate the public animation offering (Sanierung v62).

The full v53 catalogue (481 public + 41 private activities) is preserved in
``web/static/avatar3d/activities_archive_v62.json``.  The active catalogue
``activities.json`` contains only the reviewed, non-redundant public clips plus
all existing private clips (unchanged, private mode only).

Run:  .venv/bin/python tools/curate_activities_v62.py
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIR = ROOT / "web/static/avatar3d"
ACTIVE = DIR / "activities.json"
ARCHIVE = DIR / "activities_archive_v62.json"
MANIFEST = DIR / "curated_manifest.json"
PRIVATE_MANIFEST = DIR / "private_clips.json"

# Reviewed public clips: one coherent, visually verified set per purpose.
CURATED_PUBLIC = (
    # Grundhaltungen (6)
    "stand", "weight_shift", "relaxed", "breath", "blink", "gaze",
    # Sitzen / Ruhe / Bett (16)
    "seated", "crossleg", "reclined",
    "rascgal_sit_01", "rascgal_sit_03", "rascgal_sit_04", "rascgal_sit_05", "rascgal_sit_09",
    "stormi_sit_01",
    "a2sit_sofaruhe_01", "a2sit_sofaruhe_02",
    "a2sit_sitzgespraech_01", "a2sit_sitzdialog_01",
    # Gesten (15)
    "arms_behind_head", "hands_hips", "stretch", "greet", "farewell", "talk", "listen",
    "laugh", "think", "tinisims_gesture_01", "tinisims_gesture_02", "tinisims_gesture_03",
    "a2_begruessung_01", "a2_ausdrucksgeste_01", "a2_flirtgruss_01",
    # Gespräch (16)
    "ls_conversation_sit_01", "ls_conversation_sit_02", "ls_conversation_sit_05",
    "ls_conversation_sit_07", "ls_talk2_02", "ls_talk2_03", "ls_talk2_06",
    "a2_alltagsgespraech_04", "a2_stehgespraech_01", "a2_stehgespraech_02",
    "a2_gefuehlsgespraech_01", "a2sit_sitzgespraech_02", "a2sit_sofagespraech_01",
    "a2sit_sofagespraech_02", "a2sit_sofaplausch_01", "a2lie_bettgespraech_01",
    # Beziehung (4)
    "ls_confessing_14", "a2sit_trost_01", "a2sit_traurige_unterstuetzung_01",
    "a2sit_traurige_unterstuetzung_02",
    # Emotionen (6)
    "ls_emotions_01", "ls_emotions_04", "a2_emotion_06", "a2_emotion_07",
    "a2_lachen_01", "a2lie_bettgefuehl_01",
    # Telefon (5)
    "ls_phone_talk1_02", "a2_telefonat_01",
    # Unterwegs (4)
    "utopya_walktalk_01", "utopya_walktalk_02", "utopya_walktalk_07", "a2_spaziergang_01",
    # Alltag / Schlaf (6)
    "ls_waking_up_01", "ls_waking_up_03", "ls_waking_up_06",
    "a2lie_aufwachen_02", "a2lie_unruhiger_schlaf_01",
    # Fitness (8)
    "yoga_flow", "calisthenics_flow", "stretch_flow", "balance_flow",
    "fitness_deadlift", "fitness_squats", "a2_laufstil_01",
    # Tanz (8)
    "dance_groove", "dance_step_touch", "koya_dance_02", "koya_dance_03",
    "ks_dance_02", "ks_dance_04", "a2_tanzimprovisation_01", "a2_rapbewegung_01",
    # Ballett (1)
    "ballet_flow",
    # Bad (7)
    "bad_shower", "bad_hair", "bad_bath", "bad_choosing_clothes",
)


def main() -> None:
    if ARCHIVE.is_file():
        source = json.loads(ARCHIVE.read_text(encoding="utf-8"))
    else:
        source = json.loads(ACTIVE.read_text(encoding="utf-8"))
        ARCHIVE.write_text(json.dumps(source, ensure_ascii=False, indent=2), encoding="utf-8")
    activities = source.get("activities", [])
    public_by_id = {a["id"]: a for a in activities if isinstance(a, dict) and a.get("id") and not a.get("private")}
    missing = [aid for aid in CURATED_PUBLIC if aid not in public_by_id]
    if missing:
        raise SystemExit(f"Curated IDs not in archive: {missing}")
    curated = set(CURATED_PUBLIC)
    kept_public = []
    archived_public = []
    for a in activities:
        aid = a.get("id")
        if not aid or a.get("private"):
            continue
        if aid in curated:
            kept_public.append(a)
        else:
            archived_public.append(aid)
    # Private library (existing 41 + v64 additions from the local XXX folder).
    private_manifest = json.loads(PRIVATE_MANIFEST.read_text(encoding="utf-8"))
    private_entries = []
    for item in private_manifest.get("clips", []):
        pid = str(item.get("id") or "")
        if not pid.startswith("private_"):
            continue
        n = int(pid.split("_")[1])
        private_entries.append({
            "id": pid,
            "name": str(item.get("name") or f"Privatclip {n}"),
            "category": "privat",
            "duration": float(item.get("duration") or 6.0),
            "command": f"Privatclip {n}",
            "alternatives": [f"Privat {n}", f"Clip {n}", f"Privatvorführung {n}"],
            "private": True,
        })
    archive_out = {
        "version": "mateo-v62-archive",
        "scenes": source.get("scenes", []),
        "effects": source.get("effects", {}),
        "categories": source.get("categories", []),
        "activities": [a for a in activities if isinstance(a, dict) and a.get("id") and not a.get("private")]
                      + private_entries,
    }
    ARCHIVE.write_text(json.dumps(archive_out, ensure_ascii=False, indent=2), encoding="utf-8")
    kept = kept_public + private_entries
    used_cats = {a.get("category") for a in kept}
    categories = [c for c in source.get("categories", []) if c.get("id") in used_cats]
    out = {
        "version": "mateo-v63-curated",
        "scenes": source.get("scenes", []),
        "effects": source.get("effects", {}),
        "categories": categories,
        "activities": kept,
    }
    ACTIVE.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    manifest = {
        "version": "mateo-v64",
        "source_public": len([a for a in activities if not a.get("private")]),
        "source_private": len(private_entries),
        "active_public": len(kept_public),
        "active_private": len(private_entries),
        "archived_public": len(archived_public),
        "curated_public_ids": list(CURATED_PUBLIC),
        "archived_public_ids": archived_public,
    }
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: manifest[k] for k in ("source_public", "source_private", "active_public",
                                               "active_private", "archived_public")}, ensure_ascii=False))


if __name__ == "__main__":
    main()

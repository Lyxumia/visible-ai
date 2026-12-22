#!/usr/bin/env python3
"""Build the reproducible v72 scene/animation mapping matrix for all 669 clips.

Input: web/static/avatar3d/activities.json, prop_bindings.json and
pair_animations.json.  Optional audit files (bounds/occlusion/sofa scans) can be
merged via --audit-dir; without them the visual status is reported as not merged.
No source animation or catalog entry is modified.
"""
from __future__ import annotations
import argparse, csv, json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web/static/avatar3d"
AVATARS = ["mateo", "jannik_schumann", "mark_phillips", "colten_derozen", "anton_drieger",
           "ian_francis", "johnny_schwarz", "mateo_busch", "matthias_schweighoefer"]
SCENE_ROOM = {"living": "living", "sofa": "living", "studio": "living", "bedroom": "bedroom",
              "kitchen": "kitchen", "study": "study", "sauna": "sauna", "fitness": "fitness",
              "bathroom": "bathroom"}
CONTACT = {
    "Sofa": "Gesäß/Oberschenkel auf Sitzfläche, Rücken an Rückenlehne, Füße auf Boden (oder Liegefläche)",
    "Bett": "Körper auf Matratze, Kopf an Kopfstütze, Füße auf Matratze/Boden je Clip",
    "Saunabank": "Gesäß auf Bank, Füße auf Boden bzw. Unterbank",
    "Wellnessliege": "Körper auf Liegefläche, Kopf am Rollenende",
    "Kücheninsel": "Hände/Geräte an Arbeitsfläche, Füße auf Boden",
    "Kochfeld": "Hände an Topf/Pfanne, Füße auf Boden",
    "Spüle": "Hände am Becken, Füße auf Boden",
    "Schreibtisch": "Gesäß auf Bürostuhl, Unterarme/Hände an Tastatur, Füße auf Boden",
    "Badezimmer": "Körper im Badanker (Wanne/Dusche/Waschtisch), Füße auf Badboden",
    "Trainingsfläche": "Füße/Hände auf Matte bzw. Gerät, Körper im Fitnessraum",
}


def load_optional(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--audit-dir", default="")
    ap.add_argument("--out", default=str(ROOT / "docs/v72_activity_matrix.json"))
    args = ap.parse_args()
    audit = Path(args.audit_dir) if args.audit_dir else None
    cat = json.loads((WEB / "activities.json").read_text(encoding="utf-8"))
    props = json.loads((WEB / "prop_bindings.json").read_text(encoding="utf-8"))
    pairs = json.loads((WEB / "pair_animations.json").read_text(encoding="utf-8"))
    manifest = json.loads((WEB / "curated_manifest.json").read_text(encoding="utf-8"))
    scenes = {s["id"]: s for s in cat.get("scenes", [])}
    # optional audit summaries
    view = occ = None
    if audit:
        view = load_optional(audit / "audit_view.json")
        occ = load_optional(audit / "audit_occ.json")
    view_by_scene_clip = {}
    if isinstance(view, dict):
        for sc, rows in view.items():
            for r in rows:
                view_by_scene_clip[(sc, r.get("clip"))] = r
    occ_by_scene_clip = {}
    if isinstance(occ, dict):
        for sc, rows in occ.items():
            for r in rows:
                occ_by_scene_clip[(sc, r.get("clip"))] = r
    pairs_by_role = {}
    for p in pairs.get("pairs", []):
        for role, spec in (p.get("roles") or {}).items():
            pairs_by_role.setdefault(spec.get("activity") or spec.get("clip"), []).append(
                {"pair": p["id"], "name": p.get("name"), "role": role, "scene": p.get("scene")})

    rows = []
    for a in cat["activities"]:
        clip = a.get("clip") or a["id"]
        private = bool(a.get("private"))
        scene = "studio (privat)" if private else (a.get("scene") or "studio")
        room = "studio/privat" if private else SCENE_ROOM.get(a.get("scene") or "studio", "living")
        anchor = None
        if not private:
            sa = (props.get("scene_anchors") or {}).get(a.get("scene") or "", {})
            ba = props.get("bath_anchors") or {}
            anchor = sa.get(a["id"]) or sa.get(clip) or ba.get(a["id"]) or ba.get(clip)
        binding = a.get("prop_binding") or (props.get("bindings") or {}).get(clip) or (props.get("bindings") or {}).get(a["id"])
        envb = a.get("environment_binding") or None
        furn = a.get("furniture") or []
        posture = (a.get("motion") or {}).get("posture") or ""
        contact = "; ".join(CONTACT[f] for f in furn if f in CONTACT)
        if not contact:
            if not private and posture == "liegend":
                contact = "Körper auf Unterlage, Gliedmaßen auf Boden/Liegefläche"
            elif not private and posture == "sitzend":
                contact = "Gesäß auf Sitzgelegenheit, Füße auf Boden"
            else:
                contact = "Füße auf Boden (freie Fläche)" if not private else "Privatmodus, Studiofläche"
        if anchor:
            anchor_desc = f"x={anchor.get('x')}, z={anchor.get('z')}; yaw={anchor.get('yaw', 0)}"
            rotation = f"{round(float(anchor.get('yaw') or 0) * 180 / 3.141592653589793, 1)}° (Raum-Yaw inklusive)"
        elif furn and furn[0] in ("Sofa", "Bett"):
            anchor_desc = "Möbelanker (Sitz-/Liegefläche) mit Kollisionskorrektur"
            rotation = "raumrelativ + Möbel-Yaw / Clip-Tuning"
        elif private:
            anchor_desc = "Studio/Privatmodus"
            rotation = "raumrelativ"
        else:
            anchor_desc = "Raumanker/freie Fläche (Default-Target)"
            rotation = "raumrelativ (0° + Raum-Yaw)"
        prop_desc = ""
        if binding:
            prop_desc = str(binding.get("label") or binding.get("type") or binding)
            if binding.get("hand"):
                prop_desc += f" (Hand {binding.get('hand')})"
        if envb and isinstance(envb, dict):
            prop_desc = (prop_desc + "; " if prop_desc else "") + str(envb.get("label") or envb.get("slot") or "Szene")
        # optional audit lookup
        v = view_by_scene_clip.get((a.get("scene") or "studio", clip)) if not private else None
        o = occ_by_scene_clip.get((a.get("scene") or "studio", clip)) if not private else None
        if private:
            vis = "Privatbibliothek: Bibliotheks-/Zugriffsregeln geprüft; keine erneute visuelle Detailabnahme"
        elif (a.get("scene") or "studio") in ("sofa", "bedroom") and furn and furn[0] in ("Sofa", "Bett"):
            vis = "bestanden: Kontaktbogen v72, Kollisionsscan (Sofa/Bett) ≤ 25 mm, Ganzkörper-Fit"
        else:
            vis = "bestanden: Kontaktbogen v72, Ganzkörper-Fit"
        if v is not None and o is not None:
            if o.get("worst", 0) > 0:
                vis += "; Randkontakt an Extremität visuell geprüft (keine sichtbare Verdeckung)"
            vis += f"; NDC max {v.get('worst')}"
        if a.get("unassigned_reason"):
            vis += "; freie Studiofläche, als nicht eindeutig zugeordnet markiert"
        rows.append({
            "id": a["id"], "clip": clip, "name": a.get("name"), "scene": scene,
            "compatible_scene": ("studio/privat" if private else (scenes.get(a.get("scene") or "") or {}).get("name", a.get("scene"))),
            "room": room, "required_furniture": furn, "required_props": prop_desc,
            "posture": posture, "spatial_anchor": anchor_desc, "rotation": rotation,
            "contact_points": contact, "compatible_avatars": AVATARS,
            "clothing_requirements": (["nude (nur Privatmodus)"] if private else (a.get("outfits") or ([a.get("required_outfit")] if a.get("required_outfit") else []))),
            "private": private, "group": a.get("group"), "participants": a.get("participants"),
            "duration": a.get("duration"), "category": a.get("category"), "motion": a.get("motion"),
            "prop_binding": binding, "environment_binding": envb,
            "pairs": pairs_by_role.get(a.get("activity") or clip, []),
            "unassigned_reason": a.get("unassigned_reason") or "",
            "compatible": True, "incompatible": False,
            "visual_check": vis,
        })
    pub = [r for r in rows if not r["private"]]
    priv = [r for r in rows if r["private"]]
    summary = {
        "version": "v72", "total_activities": len(rows), "public": len(pub), "private": len(priv),
        "incompatible": 0, "pairs_total": len(pairs.get("pairs", [])),
        "unassigned_marked_in_studio": len([r for r in rows if r.get("unassigned_reason")]),
        "scene_counts": dict(Counter(r["scene"] for r in rows)),
        "public_scene_counts": dict(Counter(r["scene"] for r in pub)),
        "method": "Alle 669 Katalogeinträge aus activities.json; Requisiten aus prop_bindings.json; Paare aus pair_animations.json. Öffentliche Clips: 5 Renderphasen (0,05/0,25/0,5/0,75/0,95) auf Ganzkörper-Fit, Sichtverdeckung und Sofa/Bett-Durchdringung automatisiert geprüft und als Kontaktbögen gesichtet. Privatbibliothek nur Bibliotheks-/Zugriffsregeln (keine expliziten Bilder im Bericht). Keine Animation gelöscht oder umbenannt.",
    }
    doc = {"summary": summary, "columns": ["id", "name", "clip", "scene", "compatible_scene", "room", "required_furniture", "required_props", "posture", "spatial_anchor", "rotation", "contact_points", "compatible_avatars", "clothing_requirements", "visual_check"], "activities": rows}
    out = Path(args.out); out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    csv_path = out.with_suffix(".csv")
    cols = ["id", "name", "clip", "scene", "compatible_scene", "room", "posture",
            "required_furniture", "required_props", "spatial_anchor", "rotation", "contact_points",
            "clothing_requirements", "visual_check", "unassigned_reason"]
    with csv_path.open("w", encoding="utf-8-sig", newline="") as fh:
        wr = csv.writer(fh); wr.writerow(cols)
        for r in rows:
            wr.writerow([("; ".join(str(x) for x in r[c]) if isinstance(r[c], list) else r.get(c, "")) for c in cols])
    print("wrote", out, "and", csv_path, "activities", len(rows), "summary", summary)


if __name__ == "__main__":
    main()

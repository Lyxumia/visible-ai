"""Build the synchronized pair-animation catalog for Living Mode v55.

Analyses the complete public/private activity catalog plus library metadata and
writes ``web/static/avatar3d/pair_animations.json``.  Pairs are explicit,
curated halves from the same source sets (He/She, Talk/Listen, Hug/Kiss,
dance partners, sleep/wake loops) and compatible solo combinations (phone +
own activity, greeting + response, two exercises, two dances).  Private pairs
are only offered while private mode is active.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ACT_PATH = ROOT / "web/static/avatar3d/activities.json"
OUT_PATH = ROOT / "web/static/avatar3d/pair_animations.json"


def build():
    activities = json.loads(ACT_PATH.read_text(encoding="utf-8"))["activities"]
    by_id = {a["id"]: a for a in activities}
    pairs: list[dict] = []
    seen: set[str] = set()

    def clip_of(aid):
        a = by_id[aid]
        return a.get("clip") or aid

    def tuning_for(pid, scene, kind, placement, aid_a, aid_b, name):
        """Per-pair placement/contact/timing tuning (v56) consumed by the client duo offsets."""
        a = {"x": -0.55, "z": 0.0, "yaw": 0.24}
        b = {"x": 0.55, "z": 0.0, "yaw": -0.24}
        contact = "none"
        min_sep = 0.92
        b_delay = 0.0
        if placement == "sofa_pair":
            a = {"x": -0.55, "z": 0.0, "yaw": 0.24}; b = {"x": 0.55, "z": 0.0, "yaw": -0.24}
            if kind == "couple":
                a = {"x": -0.47, "z": 0.0, "yaw": 0.31}; b = {"x": 0.47, "z": 0.0, "yaw": -0.31}
                min_sep = 0.86
                if "forehead_kiss" in aid_a or "forehead_kiss" in aid_b:
                    a = {"x": -0.41, "z": 0.035, "yaw": 0.35}; b = {"x": 0.41, "z": 0.035, "yaw": -0.35}
                    contact = "embrace"; min_sep = 0.76; b_delay = 0.28
                elif "confessing" in aid_a or "confessing" in aid_b:
                    contact = "close"; min_sep = 0.82; b_delay = 0.18
                elif "rejection" in aid_a or "rejection" in aid_b:
                    a = {"x": -0.53, "z": 0.0, "yaw": 0.27}; b = {"x": 0.53, "z": 0.0, "yaw": -0.27}
                    min_sep = 0.98
                elif "unwanted_hug" in aid_a or "unwanted_hug" in aid_b:
                    a = {"x": -0.50, "z": 0.0, "yaw": 0.29}; b = {"x": 0.50, "z": 0.0, "yaw": -0.29}
                    min_sep = 0.92
        elif placement == "face_pair":
            a = {"x": -0.50, "z": 0.0, "yaw": 0.78}; b = {"x": 0.50, "z": 0.0, "yaw": -0.78}
            contact = "greeting"; min_sep = 0.88; b_delay = 0.22
            if "flirtgruss" in aid_a or "flirtgruss" in aid_b:
                a = {"x": -0.44, "z": 0.02, "yaw": 0.74}; b = {"x": 0.44, "z": 0.02, "yaw": -0.74}
                min_sep = 0.80; contact = "flirt"
        elif placement == "floor_pair":
            a = {"x": -0.58, "z": 0.0, "yaw": 0.30}; b = {"x": 0.58, "z": 0.0, "yaw": -0.30}
            min_sep = 1.00
        elif placement == "bed_pair":
            a = {"x": -0.48, "z": 0.0, "yaw": 0.0}; b = {"x": 0.48, "z": 0.0, "yaw": 0.0}
            contact = "bed"; min_sep = 0.86; b_delay = 0.0
        elif placement == "dance_pair":
            a = {"x": -0.62, "z": 0.0, "yaw": 0.06}; b = {"x": 0.62, "z": 0.0, "yaw": -0.06}
            min_sep = 1.08
        elif placement == "fitness_pair":
            a = {"x": -0.58, "z": 0.0, "yaw": 0.06}; b = {"x": 0.58, "z": 0.0, "yaw": -0.06}
            min_sep = 1.02
        elif placement == "studio_pair":
            a = {"x": -0.58, "z": 0.0, "yaw": 0.08}; b = {"x": 0.58, "z": 0.0, "yaw": -0.08}
            min_sep = 1.02
        elif placement == "standing_pair":
            a = {"x": -0.55, "z": 0.0, "yaw": 0.24}; b = {"x": 0.55, "z": 0.0, "yaw": -0.24}
            if "nahgespraech" in aid_a or "nahgespraech" in aid_b or "paargespraech" in aid_a or "paargespraech" in aid_b:
                a = {"x": -0.48, "z": 0.0, "yaw": 0.28}; b = {"x": 0.48, "z": 0.0, "yaw": -0.28}
                contact = "close"; min_sep = 0.86
            else:
                min_sep = 0.92
        else:  # parallel: independent activities, keep scene-appropriate spacing
            if scene == "bedroom":
                a = {"x": -0.48, "z": 0.0, "yaw": 0.0}; b = {"x": 0.48, "z": 0.0, "yaw": 0.0}
                min_sep = 0.86
            elif scene == "sofa":
                a = {"x": -0.55, "z": 0.0, "yaw": 0.24}; b = {"x": 0.55, "z": 0.0, "yaw": -0.24}
                min_sep = 0.92
            else:
                a = {"x": -0.55, "z": 0.0, "yaw": 0.24}; b = {"x": 0.55, "z": 0.0, "yaw": -0.24}
                min_sep = 0.92
        return {"a": a, "b": b, "contact": contact, "min_sep": min_sep, "lead": "a",
                "timing": {"a_delay_s": 0.0, "b_delay_s": round(b_delay, 2)}}

    def add(pid, name, scene, kind, placement, aid_a, aid_b, *, private=False, sync="start",
            gaze=True, outfits=None, extra=None):
        if pid in seen:
            return
        # Sanierung v62: pairs whose activities were archived are not offered.
        if aid_a not in by_id or aid_b not in by_id:
            return
        a, b = by_id[aid_a], by_id[aid_b]
        if bool(a.get("private")) != bool(private) or bool(b.get("private")) != bool(private):
            raise ValueError(f"private mismatch {pid}")
        seen.add(pid)

        def role(act):
            name_txt = str(act.get("name") or "")
            role_name = "talk" if re.search(r"talk|talking|speaking|confess|erklär|sagen", name_txt, re.I) else (
                "listen" if re.search(r"listen|listening|zuhör", name_txt, re.I) else "act")
            return {
                "activity": act["id"],
                "clip": act.get("clip") or act["id"],
                "name": act.get("name") or act["id"],
                "duration": float(act.get("duration") or 8.0),
                "role": role_name,
            }

        entry = {
            "id": pid, "name": name, "scene": scene, "kind": kind, "placement": placement,
            "sync": sync, "gaze": bool(gaze),
            "outfits": outfits or (["basis", "nude"] if private else ["alltag", "sport"]),
            "private": bool(private),
            "roles": {"a": role(a), "b": role(b)},
            "tuning": tuning_for(pid, scene, kind, placement, aid_a, aid_b, name),
        }
        if extra:
            entry.update(extra)
        pairs.append(entry)

    # --- Talk/listen dialog pairs -------------------------------------------------
    for i, (a, b) in enumerate([
        ("ls_conversation_sit_01", "ls_conversation_sit_04"), ("ls_conversation_sit_09", "ls_conversation_sit_04"),
        ("ls_conversation_sit_01", "ls_conversation_sit_08"), ("ls_conversation_sit_05", "ls_conversation_sit_07"),
        ("ls_conversation_sit_06", "ls_conversation_sit_02"), ("ls_conversation_sit_10", "ls_conversation_sit_11"),
        ("ls_conversation_sit_12", "ls_conversation_sit_13"), ("ls_conversation_sit_14", "ls_conversation_sit_15"),
        ("ls_conversation_sit_03", "ls_conversation_sit_04"),
    ], 1):
        add(f"pair_conversation_sit_{i:02d}", f"Sitzgespräch {i}", "sofa", "dialog", "sofa_pair", a, b)

    for i, (a, b) in enumerate([
        ("ls_talk2_02", "ls_talk2_04"), ("ls_talk2_03", "ls_talk2_06"), ("ls_talk2_05", "ls_talk2_08"),
        ("ls_talk2_07", "ls_talk2_10"), ("ls_talk2_09", "ls_talk2_01"),
    ], 1):
        add(f"pair_talk2_{i:02d}", f"Gesprächspack {i}", "living", "dialog", "standing_pair", a, b)

    for i, (a, b) in enumerate([
        ("ls_sit_chair_04", "ls_sit_chair_07"), ("ls_sit_chair_06", "ls_sit_chair_09"),
        ("ls_sit_chair_08", "ls_sit_chair_02"), ("ls_sit_chair_03", "ls_sit_chair_05"),
        ("ls_sit_chair_01", "ls_sit_chair_10"),
    ], 1):
        add(f"pair_sit_chair_{i:02d}", f"Stuhlsitz-Gespräch {i}", "sofa", "dialog", "sofa_pair", a, b)

    for i, (a, b) in enumerate([
        ("ls_sit_floor_01", "ls_sit_floor_02"), ("ls_sit_floor_03", "ls_sit_floor_04"),
        ("ls_sit_floor_05", "ls_sit_floor_06"), ("ls_sit_floor_07", "ls_sit_floor_08"),
    ], 1):
        add(f"pair_sit_floor_{i:02d}", f"Bodensitz-Gespräch {i}", "sofa", "dialog", "floor_pair", a, b)

    for i, (a, b) in enumerate([
        ("a2sit_sitzgespraech_01", "a2sit_sitzgespraech_02"), ("a2sit_sitzgespraech_03", "a2sit_sitzgespraech_04"),
        ("a2sit_sofagespraech_01", "a2sit_sofagespraech_02"), ("a2sit_sofagespraech_03", "a2sit_sofagespraech_04"),
        ("a2sit_sofaplausch_01", "a2sit_sofaplausch_02"), ("a2sit_sofaplausch_03", "a2sit_sofaplausch_04"),
        ("a2sit_sitzdialog_01", "a2sit_sitzdialog_02"), ("a2sit_sitzdialog_03", "a2sit_sitzdialog_04"),
        ("a2sit_bankgespraech_01", "a2sit_bankgespraech_02"),
        ("a2sit_trost_01", "a2sit_trost_02"), ("a2sit_trost_03", "a2sit_trost_02"),
        ("a2sit_traurige_unterstuetzung_01", "a2sit_traurige_unterstuetzung_02"),
    ], 1):
        add(f"pair_sofa_{i:02d}", f"Sofa-Gespräch {i}", "sofa", "dialog", "sofa_pair", a, b)

    living_dialog_groups = [
        [("a2_stehgespraech_01", "a2_stehgespraech_02"), ("a2_stehgespraech_03", "a2_stehgespraech_04")],
        [("a2_stehgespraech_zwei_01", "a2_stehgespraech_zwei_02"), ("a2_stehgespraech_zwei_02", "a2_stehgespraech_zwei_03")],
        [("a2_gefuehlsgespraech_01", "a2_gefuehlsgespraech_02"), ("a2_gefuehlsgespraech_02", "a2_gefuehlsgespraech_03")],
        [("a2_ausdrucksgespraech_01", "a2_ausdrucksgespraech_02"), ("a2_ausdrucksgespraech_02", "a2_ausdrucksgespraech_03")],
        [("a2_nahgespraech_01", "a2_nahgespraech_02"), ("a2_nahgespraech_02", "a2_nahgespraech_03")],
        [("a2_entschuldigung_01", "a2_entschuldigung_02"), ("a2_entschuldigung_01", "a2_entschuldigung_04"),
         ("a2_entschuldigung_05", "a2_entschuldigung_06")],
        [("a2_alltagsgespraech_04", "a2_alltagsgespraech_01"), ("a2_alltagsgespraech_05", "a2_alltagsgespraech_02"),
         ("a2_alltagsgespraech_06", "a2_alltagsgespraech_03"), ("a2_alltagsgespraech_07", "a2_alltagsgespraech_08")],
        [("a2_gespraech_winken_01", "a2_gespraech_winken_02"), ("a2_gespraech_winken_02", "a2_gespraech_winken_03")],
        [("a2_dialog_zwei_01", "a2_dialog_zwei_02"), ("a2_dialog_zwei_03", "a2_dialog_zwei_04")],
        [("a2_paargespraech_01", "a2_paargespraech_02"), ("a2_paargespraech_02", "a2_paargespraech_03")],
        [("a2_handy_gespraech_01", "a2_handy_gespraech_02"), ("a2_handygespraech_01", "a2_handygespraech_02")],
    ]
    n = 0
    for group in living_dialog_groups:
        for a, b in group:
            n += 1
            add(f"pair_living_dialog_{n:02d}", f"Gespräch {n}", "living", "dialog", "standing_pair", a, b)

    # --- Relationship / greeting / couple pairs ----------------------------------
    rel = [
        ("ls_confessing_01", "ls_confessing_02", "Umarmung"),
        ("ls_confessing_03", "ls_confessing_04", "Kuss"),
        ("ls_confessing_05", "ls_confessing_08", "Hand an der Wange"),
        ("ls_confessing_06", "ls_confessing_07", "Hand an der Wange 2"),
        ("ls_confessing_09", "ls_confessing_12", "Glückliches Gespräch"),
        ("ls_confessing_10", "ls_confessing_11", "Glückliches Gespräch 2"),
        ("ls_confessing_13", "ls_confessing_17", "Geständnis"),
        ("ls_confessing_16", "ls_confessing_17", "Geständnis 2"),
        ("ls_forehead_kiss_01", "ls_forehead_kiss_02", "Stirnkuss Umarmung"),
        ("ls_forehead_kiss_03", "ls_forehead_kiss_04", "Stirnkuss Zuhören"),
        ("ls_forehead_kiss_05", "ls_forehead_kiss_06", "Stirnkuss"),
        ("ls_forehead_kiss_07", "ls_forehead_kiss_08", "Stirnkuss zart"),
        ("ls_unwanted_hug_01", "ls_unwanted_hug_02", "Unerwartete Umarmung"),
        ("ls_unwanted_hug_03", "ls_unwanted_hug_05", "Unbehagen"),
        ("ls_unwanted_hug_04", "ls_unwanted_hug_06", "Unbehagen 2"),
        ("ls_rejection_01", "ls_rejection_03", "Ablehnung"),
        ("ls_rejection_01", "ls_rejection_04", "Ablehnung ruhig"),
        ("ls_rejection_02", "ls_rejection_03", "Ablehnung zuhören"),
        ("ls_rejection_06", "ls_rejection_12", "Trauriges Gespräch"),
        ("ls_rejection_07", "ls_rejection_11", "Trauriges Gespräch 2"),
        ("ls_rejection_08", "ls_rejection_11", "Trauriges Gespräch 3"),
        ("ls_rejection_13", "ls_rejection_14", "Abschied"),
        ("a2_begruessung_01", "a2_begruessung_02", "Begrüßung 1"),
        ("a2_begruessung_03", "a2_begruessung_04", "Begrüßung 2"),
        ("a2_begruessung_05", "a2_begruessung_06", "Begrüßung 3"),
        ("a2_flirtgruss_01", "a2_begruessung_03", "Flirtende Begrüßung"),
    ]
    for i, (a, b, label) in enumerate(rel, 1):
        scene = "sofa" if a.startswith("ls_") else "living"
        placement = "sofa_pair" if scene == "sofa" else "face_pair"
        add(f"pair_relation_{i:02d}", label, scene, "couple", placement, a, b)

    # --- Phone + own activity (independent parallel) ------------------------------
    phone_sets = {
        "living": ["ls_phone_talk1_02", "ls_phone_talk1_06", "ls_phone_talk1_09", "ls_phone2_05",
                   "a2_telefonat_01", "a2_handynutzung_01", "a2_anruf_annehmen_01"],
        "sofa": ["ls_phone2_05", "ls_phone2_08"],
        "bedroom": ["ls_phone2_06", "ls_phone2_10", "a2lie_handy_im_bett_01"],
    }
    own_sets = {
        "living": ["seated", "stormi_idle_01", "a2_alltagsgespraech_01", "stretch", "utopya_walktalk_02"],
        "sofa": ["seated", "rascgal_sit_04", "crossleg", "ls_sit_floor_03", "a2sit_sofaruhe_01"],
        "bedroom": ["reclined", "a2lie_bettgespraech_01", "a2lie_bettgefuehl_01", "a2lie_aufwachen_03"],
    }
    n = 0
    for scene, phones in phone_sets.items():
        for ph in phones:
            for own in own_sets[scene]:
                if ph == own:
                    continue
                n += 1
                add(f"pair_phone_{n:02d}", "Telefonat & eigene Beschäftigung", scene, "parallel",
                    "parallel", ph, own, extra={"primary_role": "phone"})

    # --- Dance pairs --------------------------------------------------------------
    dance_sets = [
        ("dance_groove", "dance_groove"), ("dance_step_touch", "dance_step_touch"),
        ("dance_groove", "dance_step_touch"), ("koya_dance_02", "ks_dance_02"),
        ("koya_dance_03", "ks_dance_03"), ("koya_dance_04", "ks_dance_04"),
        ("koya_dance_05", "ks_dance_05"), ("koya_dance_06", "ks_dance_06"),
        ("a2_tanzimprovisation_01", "a2_tanzimprovisation_02"),
        ("a2_rapbewegung_01", "a2_rapbewegung_02"), ("a2_rapbewegung_03", "a2_rapbewegung_04"),
    ]
    for i, (a, b) in enumerate(dance_sets, 1):
        add(f"pair_dance_{i:02d}", f"Gemeinsamer Tanz {i}", "living", "dance", "dance_pair", a, b,
            sync="start", gaze=False)

    # --- Fitness / sport pairs ----------------------------------------------------
    fit_sets = [
        ("yoga_flow", "yoga_flow"), ("yoga_flow", "stretch_flow"), ("calisthenics_flow", "yoga_flow"),
        ("balance_flow", "stretch_flow"), ("stretch_flow", "stretch_flow"),
        ("a2_sportstunde_01", "calisthenics_flow"), ("a2_laufstil_01", "a2_sportstunde_01"),
        ("a2_actionsprung_01", "a2_laufstil_01"),
    ]
    for i, (a, b) in enumerate(fit_sets, 1):
        add(f"pair_fitness_{i:02d}", f"Gemeinsames Training {i}", "fitness", "fitness", "fitness_pair", a, b,
            gaze=False)

    # --- Sleep / wake pairs (offset waking handled by Living scene logic) ---------
    sleep_sets = [
        ("a2lie_aufwachen_01", "a2lie_aufwachen_01"), ("a2lie_unruhiger_schlaf_01", "a2lie_aufwachen_01"),
        ("a2lie_aufwachen_01", "a2lie_aufwachen_03"), ("ls_waking_up_04", "ls_waking_up_05"),
        ("a2lie_aufwachen_04", "a2lie_aufwachen_06"), ("a2lie_handy_im_bett_01", "a2lie_handy_im_bett_02"),
        ("a2lie_aufwachen_03", "a2lie_aufwachen_04"), ("a2lie_bettgespraech_01", "a2lie_bettgespraech_02"),
        ("a2lie_bettgespraech_03", "a2lie_bettgespraech_04"), ("a2lie_bettgefuehl_01", "a2lie_bettgefuehl_02"),
    ]
    for i, (a, b) in enumerate(sleep_sets, 1):
        add(f"pair_bed_{i:02d}", f"Bett-Paar {i}", "bedroom", "bed", "bed_pair", a, b, sync="start", gaze=False)

    # --- Curated v62 pairs derived from the active catalog ------------------------
    def active(cat=None, scene=None, private=False):
        return [a["id"] for a in activities
                if bool(a.get("private")) == bool(private)
                and (cat is None or a.get("category") == cat)
                and (scene is None or a.get("scene") == scene)]

    def pair_cycle(prefix, label, scene, kind, placement, ids, *, sync="start", gaze=True):
        # Keep the pair offering compact: neighbouring curated clips, never a full cross product.
        n = 0
        for i in range(len(ids)):
            for step in ((1,) if len(ids) < 6 else (1, 2)):
                j = (i + step) % len(ids)
                if i == j:
                    continue
                n += 1
                add(f"{prefix}_{n:02d}", f"{label} {n}", scene, kind, placement, ids[i], ids[j],
                    sync=sync, gaze=gaze)

    pair_cycle("pair_cur_sofa_dialog", "Sofa-Gespräch", "sofa", "dialog", "sofa_pair",
               active("gespraech", "sofa"))
    pair_cycle("pair_cur_living_dialog", "Gespräch", "living", "dialog", "standing_pair",
               active("gespraech", "living"))
    pair_cycle("pair_cur_bed_dialog", "Bettgespräch", "bedroom", "bed", "bed_pair",
               active("gespraech", "bedroom") + active("alltag", "bedroom") + ["reclined"],
               sync="start", gaze=False)
    pair_cycle("pair_cur_sofa_sit", "Sofa-Paar", "sofa", "couple", "sofa_pair",
               active("sitzen", "sofa") + active("beziehung", "sofa"))
    pair_cycle("pair_cur_relation", "Nähe", "sofa", "couple", "sofa_pair",
               active("beziehung", "sofa"))
    pair_cycle("pair_cur_fitness", "Training", "fitness", "fitness", "fitness_pair",
               active("fitness"), gaze=False)
    pair_cycle("pair_cur_dance", "Tanz", "living", "dance", "dance_pair",
               active("tanz"), gaze=False)
    pair_cycle("pair_cur_phone", "Telefon & Beschäftigung", "living", "parallel", "parallel",
               active("telefon", "living")[:4] + ["seated", "stretch", "utopya_walktalk_01"])
    pair_cycle("pair_cur_bed", "Bett", "bedroom", "bed", "bed_pair",
               active("alltag", "bedroom") + ["reclined"], sync="start", gaze=False)
    for n, (a, b) in enumerate([("greet", "a2_begruessung_01"), ("greet", "farewell"),
                                ("a2_begruessung_01", "a2_flirtgruss_01")], 1):
        add(f"pair_cur_greeting_{n:02d}", f"Begrüßung {n}", "studio", "couple", "face_pair", a, b)

    # --- Private pairs (only with private mode + basis/nude) ---------------------
    priv = [a["id"] for a in activities if a.get("private")]
    for i in range(0, len(priv) - 1, 2):
        a, b = priv[i], priv[i + 1]
        add(f"pair_private_{i // 2 + 1:02d}", f"Privates Paar {i // 2 + 1}", "studio", "private",
            "studio_pair", a, b, private=True, sync="start", gaze=False)

    index: dict[str, list[str]] = {}
    for p in pairs:
        for role in ("a", "b"):
            aid = p["roles"][role]["activity"]
            index.setdefault(aid, [])
            if p["id"] not in index[aid]:
                index[aid].append(p["id"])
    out = {
        "version": "v56",
        "count": len(pairs),
        "pairs": pairs,
        "activity_index": index,
        "kinds": sorted({p["kind"] for p in pairs}),
        "placements": sorted({p["placement"] for p in pairs}),
    }
    OUT_PATH.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("PAIR_CATALOG", len(pairs), "pairs;", len(index), "activities linked; kinds", out["kinds"])
    from collections import Counter
    print(Counter(p["kind"] for p in pairs))
    print(Counter(p["scene"] for p in pairs))


if __name__ == "__main__":
    build()

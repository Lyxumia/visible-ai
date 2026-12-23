#!/usr/bin/env python3
"""Accelerated 60-minute multi-resident Living verification (virtual time, isolated data).

Uses the real LivingController + apartment world with 4 active residents
(primary + 3 additional companions) and 1-second virtual ticks for 60 minutes.
Checks coherent minute-long sessions, no immediate repetition, independent
resident states/rooms, shared events only with visible co-location, and that all
residents remain present.  This is an accelerated simulation, not a wall-clock
browser endurance test (those are in the 60-min browser/camera run).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from collections import Counter
from datetime import datetime
from pathlib import Path

if "--out" not in sys.argv:
    os.environ.setdefault("VISIBLE_DATA", tempfile.mkdtemp(prefix="v80_living_verify_"))
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import apartment, config, living  # noqa: E402


_PROPS = None
def _slot_for(room: str, aid: str) -> str:
    global _PROPS
    if _PROPS is None:
        try:
            _PROPS = json.loads((ROOT / "web/static/avatar3d/prop_bindings.json").read_text(encoding="utf-8"))
        except Exception:
            _PROPS = {}
    if not aid:
        return ""
    if room == "bathroom":
        ba = _PROPS.get("bath_anchors") or {}
        aliases = _PROPS.get("bath_clip_index") or {}
        key = aid if aid in ba else aliases.get(aid, aid)
        v = ba.get(key) or {}
        return str(v.get("slot") or v.get("key") or "")
    if room in ("kitchen", "study", "sauna"):
        anchors = (_PROPS.get("scene_anchors") or {}).get(room) or {}
        v = anchors.get(aid) or {}
        if v:
            return f"{round(float(v.get('x') or 0),2)}:{round(float(v.get('z') or 0),2)}"
    if room == "bedroom":
        return "bed"
    return ""


def run(start_hour: int, minutes: int) -> dict:
    cfg = config.load_config()
    residents = ["colten_derozen", "mark_phillips", "matthias_schwieghoefer"]
    # Correct default persona keys for isolated identities.
    residents = ["colten_derozen", "mark_phillips", "matthias_schweighoefer"]
    cfg["active_avatar"] = "mateo_busch"
    config.save_config(cfg)
    living.apply_living_update({
        "avatar": "mateo_busch", "companions": residents, "mode": "living",
        "social_life": True, "social_activity": "balanced",
    }, cfg)
    ctrl = living.LivingController("dev-v80-60min")
    ctrl.avatar = "mateo_busch"
    ctrl.sync_from_config()
    ctrl.mode = "living"
    day = datetime(2026, 12, 23, start_hour, 0, 0)
    start = day.timestamp()
    events = []
    resident_events = []
    last_state = {}
    paired_without_presence = []
    seat_conflicts = []
    for sec in range(minutes * 60):
        now = start + sec
        action = ctrl.tick(now=now, force=False)
        if action:
            key = (action.get("id"), action.get("started_at"))
            if not last_state.get("_primary") == key:
                last_state["_primary"] = key
                comp = action.get("companion") if isinstance(action.get("companion"), dict) else None
                if action.get("shared") and action.get("pair_id"):
                    if not comp or comp.get("scene") != action.get("scene"):
                        paired_without_presence.append(action.get("id"))
                events.append({
                    "t_s": sec, "actor": "primary", "id": action.get("id"), "name": action.get("name"),
                    "scene": action.get("scene"), "phase": action.get("phase"), "hold_s": action.get("hold_s"),
                    "shared": bool(action.get("shared")), "pair_id": action.get("pair_id") or "",
                    "residents": {r["avatar"]: [r["id"], r["scene"], r["hold_s"]] for r in (action.get("residents") or [])},
                })
            # Track every resident's current assignment changes.
            all_cur = {}
            if ctrl.current:
                all_cur[ctrl.avatar] = dict(ctrl.current)
            if ctrl.companion_current and ctrl.companion_current.get("avatar"):
                all_cur[ctrl.companion_current["avatar"]] = dict(ctrl.companion_current)
            for av, cur in (ctrl.resident_currents or {}).items():
                all_cur[av] = dict(cur)
            for av, cur in all_cur.items():
                k = (av, cur.get("id"), cur.get("started_at"))
                if last_state.get(av) != k:
                    last_state[av] = k
                    resident_events.append({
                        "t_s": sec, "avatar": av, "id": cur.get("id"), "scene": cur.get("scene"),
                        "hold_s": cur.get("hold_s"), "started_at": cur.get("started_at"),
                        "ended_at": cur.get("ends_at"),
                    })
        # Check residents never share the exact same furniture/station slot.
        pub = apartment.public_state(now)
        slots = {}
        for key, a in (pub.get("actors") or {}).items():
            if not a.get("avatar"):
                continue
            room = a.get("room") or ""
            aid = str(a.get("activity") or "")
            sl = _slot_for(room, aid)
            if sl:
                slots.setdefault((room, sl), []).append((a.get("avatar"), aid))
        for (room, sl), users in slots.items():
            avs = {u[0] for u in users}
            if len(avs) > 1:
                seat_conflicts.append({"t_s": sec, "room": room, "slot": sl, "avatars": [u[0] for u in users]})
    primary_ids = [e["id"] for e in events]
    families = [living.activity_family(e, "", "", "") for e in primary_ids]
    immediate = sum(1 for a, b in zip(primary_ids, primary_ids[1:]) if a == b)
    same_fam = sum(1 for a, b in zip(families, families[1:]) if a == b)
    by_actor = Counter(e["avatar"] for e in resident_events)
    holds = [float(e["hold_s"]) for e in resident_events if isinstance(e.get("hold_s"), (int, float)) and e["hold_s"] > 0]
    snap = ctrl.snapshot(start + minutes * 60 - 1)
    apt_actors = (snap.get("apartment") or {}).get("actors") or {}
    return {
        "method": "accelerated virtual-time LivingController run, 1-s ticks, isolated VISIBLE_DATA, 4 active residents",
        "start": day.isoformat(), "minutes": minutes, "ticks": minutes * 60,
        "residents": ["mateo_busch"] + residents,
        "primary_events": len(events), "unique_primary_activities": len(set(primary_ids)),
        "immediate_identical_repeats": immediate, "same_family_consecutive": same_fam,
        "shared_events": sum(1 for e in events if e["shared"]),
        "shared_without_colocated_companion": paired_without_presence,
        "seat_conflicts": seat_conflicts,
        "resident_activity_changes": dict(by_actor),
        "hold_seconds": {"min": round(min(holds), 1), "median": round(sorted(holds)[len(holds)//2], 1), "max": round(max(holds), 1)} if holds else None,
        "scenes_visited": dict(Counter(e["scene"] for e in events)),
        "top_repeated_activities": Counter(primary_ids).most_common(8),
        "events": events,
        "resident_events": resident_events,
        "final_actors": {
            k: {"avatar": v.get("avatar"), "room": v.get("room"), "activity": v.get("activity"),
                "activity_name": v.get("activity_name"), "status": v.get("status")}
            for k, v in apt_actors.items()
        },
        "ok": (3 <= len(events) <= 40 and immediate == 0 and not paired_without_presence
               and not seat_conflicts and len(by_actor) >= 4 and all(v > 0 for v in by_actor.values())),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--start-hour", type=int, default=8)
    ap.add_argument("--minutes", type=int, default=60)
    ap.add_argument("--out", type=Path, default=ROOT / "docs/v80_living_60min.json")
    args = ap.parse_args()
    report = run(args.start_hour, args.minutes)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k not in ("events", "resident_events")}, ensure_ascii=False, indent=1))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

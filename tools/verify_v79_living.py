#!/usr/bin/env python3
"""Accelerated 60-minute Living Mode verification (virtual time, isolated data).

Runs the real LivingController and apartment world state for 60 virtual
minutes with two residents (primary + companion), records every genuinely new
primary action, checks repetition/chain/presence rules and writes a compact
sanitized JSON report.  "Accelerated" means controller time advances 1 s per
tick without wall-clock sleeping; rendering/performance are verified separately
with the browser checks.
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

ROOT = Path(__file__).resolve().parents[1]
if "--out" in sys.argv:
    pass
else:
    os.environ.setdefault("VISIBLE_DATA", tempfile.mkdtemp(prefix="v79_living_verify_"))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import apartment, config, living  # noqa: E402


def run(start_hour: int, minutes: int) -> dict:
    cfg = config.load_config()
    living.apply_living_update({
        "avatar": "jannik_schumann", "companion": "johnny_schwarz", "mode": "living",
        "social_life": True, "social_activity": "balanced",
    }, cfg)
    ctrl = living.LivingController("dev-v79-60min")
    ctrl.sync_from_config()
    ctrl.mode = "living"
    day = datetime(2026, 12, 23, start_hour, 0, 0)
    start = day.timestamp()
    events = []
    seen = set()
    companion_seen = Counter()
    paired_without_presence = []
    for sec in range(minutes * 60):
        now = start + sec
        action = ctrl.tick(now=now, force=False)
        if not action:
            continue
        key = (action.get("id"), action.get("started_at"))
        if key in seen:
            continue
        seen.add(key)
        comp = action.get("companion") if isinstance(action.get("companion"), dict) else None
        if comp and comp.get("id"):
            companion_seen[str(comp.get("id"))] += 1
        if action.get("shared") and action.get("pair_id"):
            # A conversation/pair activity is only valid when both actors are
            # actually in the same scene/room.
            if not comp or comp.get("scene") != action.get("scene"):
                paired_without_presence.append(action.get("id"))
        events.append({
            "t_s": sec, "id": action.get("id"), "name": action.get("name"),
            "scene": action.get("scene"), "phase": action.get("phase"),
            "hold_s": action.get("hold_s"), "shared": bool(action.get("shared")),
            "pair_id": action.get("pair_id") or "",
            "companion_id": comp.get("id") if comp else None,
            "companion_scene": comp.get("scene") if comp else None,
        })
    ids = [e["id"] for e in events]
    families = [living.activity_family(e, "", "", "") for e in ids]
    immediate = sum(1 for a, b in zip(ids, ids[1:]) if a == b)
    same_fam = sum(1 for a, b in zip(families, families[1:]) if a == b)
    # Check the world state kept both actors distinct with independent actions.
    snap = ctrl.snapshot(start + minutes * 60 - 1)
    apt_actors = (snap.get("apartment") or {}).get("actors") or {}
    return {
        "method": "accelerated virtual-time LivingController run, 1-s ticks, isolated VISIBLE_DATA",
        "start": day.isoformat(), "minutes": minutes, "ticks": minutes * 60,
        "primary_events": len(events), "unique_primary_activities": len(set(ids)),
        "immediate_identical_repeats": immediate, "same_family_consecutive": same_fam,
        "shared_events": sum(1 for e in events if e["shared"]),
        "shared_without_colocated_companion": paired_without_presence,
        "scenes_visited": dict(Counter(e["scene"] for e in events)),
        "top_repeated_activities": Counter(ids).most_common(8),
        "companion_activity_assignments": dict(companion_seen.most_common(12)),
        "events": events,
        "final_actors": {
            k: {"avatar": v.get("avatar"), "room": v.get("room"), "activity": v.get("activity"),
                "activity_name": v.get("activity_name"), "status": v.get("status")}
            for k, v in apt_actors.items()
        },
        "ok": (len(events) >= 10 and immediate == 0 and not paired_without_presence),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--start-hour", type=int, default=8)
    ap.add_argument("--minutes", type=int, default=60)
    ap.add_argument("--out", type=Path, default=ROOT / "docs/v79_living_60min.json")
    args = ap.parse_args()
    report = run(args.start_hour, args.minutes)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k not in ("events", "top_repeated_activities", "companion_activity_assignments")}, ensure_ascii=False, indent=1))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Real-browser camera quality test for v80 (headless Edge/Chromium, WebGL).

Exercises walking follow, room/door transitions, direction changes, target
switching, sitting/lying activities and large body motion against a running
isolated Visible AI server.  Records camera position, look-at target,
orientation, FOV and derived speeds per animation frame, then writes a JSON
report with thresholds and honest limitations.
"""
from __future__ import annotations

import argparse
import json
import math
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
EDGE = "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"


def analyze(frames: list[dict]) -> dict:
    rows = []
    t0 = frames[0]["t"] if frames else 0.0
    max_step = 0.0
    for i in range(1, len(frames)):
        a, b = frames[i - 1], frames[i]
        dt = (b["t"] - a["t"]) / 1000.0
        if dt <= 0.002:
            continue
        dp = math.dist(a["p"], b["p"])
        dtg = math.dist(a["tg"], b["tg"]) if a.get("tg") and b.get("tg") else 0.0
        q1, q2 = a["q"], b["q"]
        dot = min(1.0, abs(sum(x * y for x, y in zip(q1, q2))))
        ang = math.degrees(2.0 * math.acos(dot))
        max_step = max(max_step, dp)
        rows.append({
            "t": round((b["t"] - t0) / 1000.0, 3), "dt": round(dt, 4), "dp": round(dp, 4),
            "pos_speed": round(dp / dt, 3), "target_step": round(dtg, 4), "target_speed": round(dtg / dt, 3),
            "angle_deg": round(ang, 3), "angular_speed": round(ang / dt, 2),
            "view_key": b.get("vk", ""), "walking": bool(b.get("walk")), "path": bool(b.get("path")),
            "branch": b.get("br", ""),
        })

    def worst(key: str, n: int = 5):
        return sorted(rows, key=lambda r: -r[key])[:n]

    # Speeds are capped per actual frame dt; use p95 for normal smoothness and max for spikes.
    pos_speeds = sorted(r["pos_speed"] for r in rows)
    ang_speeds = sorted(r["angular_speed"] for r in rows)
    p95 = lambda arr: arr[min(len(arr) - 1, int(0.95 * len(arr)))] if arr else 0.0
    return {
        "frames": len(frames),
        "duration_s": round((frames[-1]["t"] - frames[0]["t"]) / 1000.0, 2) if frames else 0.0,
        "median_frame_dt_ms": round(sorted(r["dt"] for r in rows)[len(rows)//2] * 1000.0, 2) if rows else 0,
        "max_camera_step_m": round(max_step, 4),
        "max_pos_speed_mps": round(max((r["pos_speed"] for r in rows), default=0.0), 3),
        "p95_pos_speed_mps": round(p95(pos_speeds), 3),
        "max_target_speed_mps": round(max((r["target_speed"] for r in rows), default=0.0), 3),
        "p95_target_speed_mps": round(p95(sorted(r["target_speed"] for r in rows)), 3),
        "max_angular_speed_dps": round(max(ang_speeds, default=0.0), 1),
        "p95_angular_speed_dps": round(p95(ang_speeds), 1),
        "max_angle_step_deg": round(max((r["angle_deg"] for r in rows), default=0.0), 2),
        "top_position_speed": worst("pos_speed", 5),
        "top_angular_speed": worst("angular_speed", 5),
        "top_target_speed": worst("target_speed", 5),
        "view_keys": sorted(set(r["view_key"] for r in rows if r.get("view_key"))),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:19451")
    ap.add_argument("--out", default="docs/v80_camera_test.json")
    args = ap.parse_args()
    out_path = ROOT / args.out
    out_path.parent.mkdir(parents=True, exist_ok=True)
    report = {
        "version": "v80",
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "method": "Headless Edge/WebGL; per-rAF sampling of camera.position, smoothed look-at target, camera.quaternion, FOV, view key and mode; real room travel and UI activity/camera switches.",
        "limits": [
            "Headless Chromium/Edge on Mac; not physical iPhone Safari/WebKit.",
            "Frame sampling via requestAnimationFrame at headless refresh rate; wall-clock pauses caused by test automation are visible in dt and are reported, not hidden.",
        ],
        "thresholds": {"max_pos_speed_mps": 3.6, "max_angular_speed_dps": 90.0, "max_camera_step_m": 0.13, "max_target_speed_mps": 3.5},
        "scenarios": {},
    }
    with sync_playwright() as pw:
        exe = EDGE if Path(EDGE).is_file() else None
        browser = pw.chromium.launch(executable_path=exe, headless=True,
                                     args=["--use-angle=metal", "--ignore-certificate-errors"])
        ctx = browser.new_context(viewport={"width": 1280, "height": 850}, service_workers="block")
        page = ctx.new_page()
        page.on("pageerror", lambda e: report.setdefault("page_errors", []).append(str(e)[:240]))
        page.goto(args.base + "/?v80_camera_test=1", wait_until="domcontentloaded")
        page.wait_for_timeout(3500)
        if page.locator("#unlockBtn").is_visible():
            page.locator("#unlockBtn").click()
        for _ in range(120):
            page.wait_for_timeout(250)
            if page.evaluate("(()=>{const c=window.__mateoDebugClient&&window.__mateoDebugClient();return !!(c&&c.loadedAvatar&&!c._loadingNow&&c._packsLoaded&&Object.keys(c._packsLoaded).length>=4&&!c._packsPending)})()"):
                break
        page.evaluate("""()=>{
          window.__v80CamFrames=[];
          window.__v80CamRec=true;
          function frame(ts){
            if(!window.__v80CamRec) return;
            const c=window.__mateoDebugClient();
            if(c && c.camera && c._aptCamPos){
              const tg=c._aptCamTarget||c.camera.position;
              window.__v80CamFrames.push({
                t:ts,
                p:[c.camera.position.x,c.camera.position.y,c.camera.position.z],
                tg:[tg.x,tg.y,tg.z],
                q:[c.camera.quaternion.x,c.camera.quaternion.y,c.camera.quaternion.z,c.camera.quaternion.w],
                fov:c.camera.fov,
                vk:c._aptCameraViewKey||'',
                walk:!!(c.walkState&&c.walkState.active),
                path:!!c._aptCamPath,
                br:c._aptLastCamBranch||''
              });
            }
            requestAnimationFrame(frame);
          }
          requestAnimationFrame(frame);
        }""")

        def snapshot():
            return page.evaluate("()=>{const a=window.__v80CamFrames.slice(); window.__v80CamFrames.length=0; return a;}")

        def wait_arrived(room, plan_travel):
            deadline = time.time() + max(4.0, plan_travel + 5.0)
            while time.time() < deadline:
                page.wait_for_timeout(250)
                st = page.evaluate("(()=>{const w=window.__mateoDebugWorld(); return {walk:!!(w.metrics&&w.metrics.walking), room:w.state.primary.room, status:w.state.primary.status};})()")
                if not st["walk"] and st["room"] == room and st["status"] == "activity":
                    page.wait_for_timeout(900)
                    return True
            return False

        # Scenario: full route through doors/corridor with direction changes + room switches.
        page.evaluate("()=>window.__v80CamFrames.length=0")
        route = ["kitchen", "bathroom", "living", "study", "bedroom", "living"]
        route_log = []
        for room in route:
            res = page.evaluate("(r)=>window.__mateoDebugWorldTravel('primary',r)", room)
            if not res or not res.get("ok"):
                route_log.append({"room": room, "ok": False, "result": res})
                continue
            travel = float((res.get("plan") or {}).get("travel_s") or 0.0)
            arrived = wait_arrived(room, travel)
            route_log.append({"room": room, "ok": bool(arrived), "plan_travel_s": round(travel, 2), "length_m": (res.get("plan") or {}).get("length_m")})
        route_frames = snapshot()
        route_analysis = analyze(route_frames)
        route_analysis["route"] = route_log
        route_analysis["route_failures"] = [r for r in route_log if not r.get("ok")]
        report["scenarios"]["route_doors_direction_changes"] = route_analysis

        # Scenario: camera mode / target switching.
        page.evaluate("()=>window.__v80CamFrames.length=0")
        modes = []
        for mode in ["follow_primary", "overview", "fixed_room", "auto"]:
            el = page.locator("#quickCamera")
            if el.count():
                try:
                    el.select_option(mode)
                    page.wait_for_timeout(1200)
                    modes.append(mode)
                except Exception:
                    pass
        mode_frames = snapshot()
        mode_analysis = analyze(mode_frames)
        mode_analysis["modes_tested"] = modes
        report["scenarios"]["camera_target_switches"] = mode_analysis

        # Scenario: real activities (standing -> sitting sofa -> desk -> lying bed -> kitchen) via UI.
        page.evaluate("()=>window.__v80CamFrames.length=0")
        acts = []
        for query, want in [("seated", "seated"), ("k70_laptop_desk", "k70_laptop_desk"),
                            ("a2lie_aufwachen_01", "a2lie_aufwachen_01"), ("k70_bowl_eat_01", "k70_bowl_eat_01")]:
            try:
                if not page.locator("#quickActivityBtn").is_visible():
                    page.evaluate("()=>document.getElementById('quickBar') && document.getElementById('quickBar').classList.remove('is-hidden')")
                page.locator("#quickActivityBtn").click(force=True)
                page.wait_for_timeout(250)
                page.locator("#quickActivitySearch").fill(query)
                page.wait_for_timeout(450)
                row = page.locator(f'[data-quick-activity="{want}"]')
                if row.count() == 0:
                    row = page.locator("[data-quick-activity]").first
                aid = row.get_attribute("data-quick-activity") if row.count() else ""
                if row.count():
                    row.click(force=True)
                page.wait_for_timeout(2600)
                acts.append({"query": query, "started": aid})
            except Exception as exc:
                acts.append({"query": query, "error": str(exc)[:160]})
                try:
                    page.keyboard.press("Escape")
                except Exception:
                    pass
        act_frames = snapshot()
        act_analysis = analyze(act_frames)
        act_analysis["activities"] = acts
        report["scenarios"]["activities_sit_lie_large_motion"] = act_analysis

        # Scenario: stationary camera 2.5 s after all walking/path transitions have
        # settled and the view has stayed calm for a full 2 s streak.
        calm_streak = 0
        prev_pos = None
        prev_view = None
        for _ in range(160):
            page.wait_for_timeout(250)
            st = page.evaluate("""()=>{const c=window.__mateoDebugClient(); const m=c.getApartmentMetrics();
              const p=c._aptCamPos||{}; return {walking:!!m.walking, path:!!c._aptCamPath,
                pos:[p.x||0,p.y||0,p.z||0], view:c._aptCameraViewKey||''};}""")
            moved = 0.0 if prev_pos is None else math.dist(prev_pos, st["pos"])
            if not st["walking"] and not st["path"] and st["view"] == prev_view and moved < 0.04:
                calm_streak += 1
            else:
                calm_streak = 0
            prev_pos = st["pos"]
            prev_view = st["view"]
            if calm_streak >= 8:
                break
        page.wait_for_timeout(400)
        page.evaluate("()=>window.__v80CamFrames.length=0")
        page.wait_for_timeout(2500)
        station_frames = snapshot()
        station_analysis = analyze(station_frames)
        station_analysis["path_frames"] = sum(1 for f in station_frames if f.get("path"))
        # For stationary check, include displacement of camera and target from first to last.
        if station_frames:
            station_analysis["start_to_end_camera_m"] = round(math.dist(station_frames[0]["p"], station_frames[-1]["p"]), 4)
            station_analysis["start_to_end_target_m"] = round(math.dist(station_frames[0]["tg"], station_frames[-1]["tg"]), 4)
        report["scenarios"]["stationary_living"] = station_analysis

        # Page FPS / renderer metrics and errors.
        report["client"] = page.evaluate("""()=>{const c=window.__mateoDebugClient(); const m=c&&c.getApartmentMetrics?c.getApartmentMetrics():{}; return {fps:c?c.fps:0, frames:c?c.frames:0, cameraMode:m.cameraMode||'', cameraModeEffective:m.cameraModeEffective||'', calls:m.calls, triangles:m.triangles, residentProxies:m.residentProxies||[]};}""")
        page.evaluate("()=>{window.__v80CamRec=false;}")
        browser.close()

    # Evaluate thresholds across scenarios.
    checks = report["thresholds"]
    failures = []
    for name, sc in report["scenarios"].items():
        if sc.get("max_pos_speed_mps", 0) > checks["max_pos_speed_mps"]:
            failures.append(f"{name}: max_pos_speed_mps {sc['max_pos_speed_mps']} > {checks['max_pos_speed_mps']}")
        if sc.get("max_angular_speed_dps", 0) > checks["max_angular_speed_dps"]:
            failures.append(f"{name}: max_angular_speed_dps {sc['max_angular_speed_dps']} > {checks['max_angular_speed_dps']}")
        if sc.get("max_target_speed_mps", 0) > checks["max_target_speed_mps"]:
            failures.append(f"{name}: max_target_speed_mps {sc['max_target_speed_mps']} > {checks['max_target_speed_mps']}")
        if sc.get("max_camera_step_m", 0) > checks["max_camera_step_m"]:
            failures.append(f"{name}: max_camera_step_m {sc['max_camera_step_m']} > {checks['max_camera_step_m']}")
        if name == "stationary_living" and sc.get("path_frames", 0) > 0:
            failures.append(f"{name}: {sc['path_frames']} frames still on camera path")
        if name == "route_doors_direction_changes" and sc.get("route_failures"):
            failures.append(f"{name}: route failures {sc['route_failures']}")
    report["failures"] = failures
    report["ok"] = not failures and not report.get("page_errors")
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"ok": report["ok"], "failures": failures,
                      "summary": {k: {"frames": v.get("frames"), "max_pos_speed_mps": v.get("max_pos_speed_mps"),
                                      "max_angular_speed_dps": v.get("max_angular_speed_dps"),
                                      "max_target_speed_mps": v.get("max_target_speed_mps")}
                                  for k, v in report["scenarios"].items()}}, ensure_ascii=False))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

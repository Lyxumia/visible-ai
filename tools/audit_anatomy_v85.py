#!/usr/bin/env python3
"""v85 automated anatomical plausibility/collision audit for all imported clips.

Samples each clip at multiple phases with anatomy correction OFF and ON (same engine,
real skinning/skeleton), records self-collision depth (hands/forearms vs torso/hip/thigh
capsules), elbow/knee/wrist angles, spine twist, bounds and ground contact. Writes
docs/cylinder_v85/anatomy_audit.json and a machine-readable list of clips that remain
unsafe for automatic selection.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
EDGE = "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"

AUDIT_JS = r"""
(arg) => {
  const e = window.__cylinder.engine;
  const clip = arg.clip, dur = Math.max(0.2, Number(arg.dur) || 2);
  const frames = arg.frames || 8;
  function sample(enabled, t) {
    e.debugSetAnatomy(enabled, enabled);
    e.debugPlayPose(clip, t);
    e._resetProceduralBones();
    e.mixer.update(0.0001);
    e._applyProcedural(e.now(), 0.016);
    if (enabled) e._applyAnatomy(e.now(), 0.016);
    e._groundPose();
    e.root.updateMatrixWorld(true);
    return e.debugPoseMetrics();
  }
  function run(enabled) {
    const out = { maxPen: 0, penSide: '', penPart: '', maxElbow: 0, minElbow: 999, maxKnee: 0, minKnee: 999,
      maxWrist: 0, maxWristDev: 0, maxSpineTwist: 0, maxX: 0, maxY: 0, maxZ: 0, minY: 0, ndcX: 0, ndcY: 0, ndcZ: 0, frames: [] };
    for (let i = 0; i < frames; i++) {
      const t = dur * ((i + 0.5) / frames);
      const m = sample(enabled, t);
      if (m.penetration > out.maxPen) { out.maxPen = m.penetration; out.penSide = m.penetrationSide; out.penPart = m.penetrationPart; }
      ['L', 'R'].forEach(s => {
        out.maxElbow = Math.max(out.maxElbow, m.elbow[s]); out.minElbow = Math.min(out.minElbow, m.elbow[s]);
        out.maxKnee = Math.max(out.maxKnee, m.knee[s]); out.minKnee = Math.min(out.minKnee, m.knee[s]);
        out.maxWrist = Math.max(out.maxWrist, m.wrist[s]); out.maxWristDev = Math.max(out.maxWristDev, m.wristDev ? m.wristDev[s] : 0);
      });
      out.maxSpineTwist = Math.max(out.maxSpineTwist, Math.abs(m.spineTwist));
      out.maxX = Math.max(out.maxX, Math.abs(m.bounds.minX), Math.abs(m.bounds.maxX));
      out.maxY = Math.max(out.maxY, m.bounds.maxY); out.minY = Math.min(out.minY, m.bounds.minY);
      out.maxZ = Math.max(out.maxZ, Math.abs(m.bounds.minZ), Math.abs(m.bounds.maxZ));
      if (m.ndc) { out.ndcX = Math.max(out.ndcX, m.ndc.maxX); out.ndcY = Math.max(out.ndcY, m.ndc.maxY); out.ndcZ = Math.max(out.ndcZ, m.ndc.maxZ); }
      out.frames.push(m.penetration);
    }
    return out;
  }
  const before = run(false);
  const after = run(true);
  return { before, after };
}
"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:19460")
    ap.add_argument("--out", default="docs/cylinder_v85/anatomy_audit.json")
    ap.add_argument("--frames", type=int, default=8)
    args = ap.parse_args()
    base = args.base.rstrip("/")
    cat = json.loads((ROOT / "web/static/cylinder/cylinder_animations.json").read_text(encoding="utf-8"))
    clips = cat["clips"]
    rows = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=EDGE if Path(EDGE).is_file() else None, headless=True,
                                     args=["--use-angle=metal", "--ignore-certificate-errors", "--autoplay-policy=no-user-gesture-required"])
        page = browser.new_context(viewport={"width": 480, "height": 768}, ignore_https_errors=True, service_workers="block").new_page()
        errs = []
        page.on("pageerror", lambda e: errs.append(str(e)[:200]))
        page.goto(base + "/cylinder", wait_until="domcontentloaded", timeout=90000)
        for _ in range(220):
            page.wait_for_timeout(250)
            if page.evaluate("()=>{const c=window.__cylinder; const e=c&&c.engine; return !!(e&&e.getMetrics().modelReady&&e.getMetrics().clips>=140&&c.state.wsReady);}"):
                break
        page.wait_for_timeout(500)
        page.evaluate("""()=>{const c=window.__cylinder,e=c.engine; e.stop(); e.setSpontaneous({enabled:false,gestures:false,speech:false,greeting:false}); e.setConversationState('IDLE',{force:true}); e.clearSpeech(); e.activity.active=false; e.activity.nextAt=1e15; e.manual.active=false; e.stage={x:0,z:0,yaw:0}; e.posture='standing'; e._playBase('breath',0);}""")
        for i, c in enumerate(clips):
            res = page.evaluate(AUDIT_JS, {"clip": c["clip"], "dur": c.get("duration") or 2.0, "frames": args.frames})
            b, a = res["before"], res["after"]
            flags = []
            if a["maxPen"] > 0.03: flags.append("persistent_self_penetration")
            if a.get("ndcX", 0) > 0.99 or a.get("ndcY", 0) > 0.99: flags.append("outside_view")
            if a["minY"] < -0.02: flags.append("ground_penetration")
            if a.get("maxWristDev", 0) > 95: flags.append("wrist_extreme")
            if a["maxSpineTwist"] > 70: flags.append("spine_twist_extreme")
            if a["minElbow"] < 6 or a["minKnee"] < 6: flags.append("joint_extreme_fold")
            if c.get("private"):
                flags.append("private_only")
            auto_allowed = len(flags) == 0
            rows.append({"clip": c["clip"], "group": c["group"], "manual_category": c.get("manual_category"),
                         "posture": c.get("posture"), "private": c.get("private"), "duration": c.get("duration"),
                         "before": {k: (round(v, 3) if isinstance(v, float) else v) for k, v in b.items() if k != "frames"},
                         "after": {k: (round(v, 3) if isinstance(v, float) else v) for k, v in a.items() if k != "frames"},
                         "penetration_reduction": round(max(0.0, b["maxPen"] - a["maxPen"]), 3),
                         "corrected": bool(b["maxPen"] > 0.015 and a["maxPen"] < b["maxPen"] - 0.005),
                         "auto_allowed": auto_allowed, "flags": flags})
            if (i + 1) % 20 == 0:
                print("audited", i + 1, "/", len(clips), flush=True)
        browser.close()
    summary = {
        "total": len(rows), "auto_allowed": sum(1 for r in rows if r["auto_allowed"]),
        "excluded_from_auto": [r["clip"] for r in rows if not r["auto_allowed"]],
        "clips_with_penetration_before": sum(1 for r in rows if r["before"]["maxPen"] > 0.015),
        "clips_with_penetration_after": sum(1 for r in rows if r["after"]["maxPen"] > 0.015),
        "clips_corrected": sum(1 for r in rows if r["corrected"]),
        "max_penetration_before": max(r["before"]["maxPen"] for r in rows),
        "max_penetration_after": max(r["after"]["maxPen"] for r in rows),
        "by_category": {},
    }
    for r in rows:
        k = r["manual_category"] or "?"
        s = summary["by_category"].setdefault(k, {"total": 0, "auto_allowed": 0, "corrected": 0, "pen_before": 0, "pen_after": 0})
        s["total"] += 1; s["auto_allowed"] += 1 if r["auto_allowed"] else 0; s["corrected"] += 1 if r["corrected"] else 0
        s["pen_before"] = max(s["pen_before"], r["before"]["maxPen"]); s["pen_after"] = max(s["pen_after"], r["after"]["maxPen"])
    out = {"version": "v85", "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
           "method": "Real engine skeleton/skinning in headless Edge; 8 phases per clip; anatomy correction OFF vs ON; self-collision capsules (torso/chest/pelvis/thighs vs hands/forearms/fingers), joint angles, bounds, ground contact.",
           "summary": summary, "clips": rows, "page_errors": errs[:10]}
    p = ROOT / args.out; p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("SUMMARY", json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

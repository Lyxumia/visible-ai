#!/usr/bin/env python3
"""v86 anatomical plausibility/collision audit for all curated cylinder clips.

Samples every catalog clip with the real v86 engine (constant-track fix active, no
legacy v85 local-quaternion clamps/auto-IK) at 12 phases: self-collision capsules,
elbow/knee/wrist angles, spine twist, world bounds, calibrated-camera NDC, ground
contact. This is a screening aid; visual review remains authoritative (see
docs/cylinder_v86/REPORT.md and audit contact sheets). Writes
docs/cylinder_v86/anatomy_audit.json.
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
  const frames = arg.frames || 12;
  e.debugSetAnatomy(false, false);
  const out = { maxPen: 0, penSide: '', penPart: '', maxElbow: 0, minElbow: 999, maxKnee: 0, minKnee: 999,
    maxWristDev: 0, maxSpineTwist: 0, maxAbsX: 0, maxY: 0, minY: 0, maxAbsZ: 0, ndcX: 0, ndcY: 0, ndcZ: 0 };
  for (let i = 0; i < frames; i++) {
    const t = dur * ((i + 0.5) / frames);
    e.debugPlayPose(clip, t);
    e._resetProceduralBones();
    e._forceMixerWrite();
    e.mixer.update(0.0001);
    e._applyProcedural(e.now(), 0.016);
    e._groundPose();
    e.root.updateMatrixWorld(true);
    const m = e.debugPoseMetrics();
    if (m.penetration > out.maxPen) { out.maxPen = m.penetration; out.penSide = m.penetrationSide; out.penPart = m.penetrationPart; }
    ['L', 'R'].forEach(s => {
      out.maxElbow = Math.max(out.maxElbow, m.elbow[s]); out.minElbow = Math.min(out.minElbow, m.elbow[s]);
      out.maxKnee = Math.max(out.maxKnee, m.knee[s]); out.minKnee = Math.min(out.minKnee, m.knee[s]);
      out.maxWristDev = Math.max(out.maxWristDev, m.wristDev ? m.wristDev[s] : 0);
    });
    out.maxSpineTwist = Math.max(out.maxSpineTwist, Math.abs(m.spineTwist));
    out.maxAbsX = Math.max(out.maxAbsX, Math.abs(m.bounds.minX), Math.abs(m.bounds.maxX));
    out.maxY = Math.max(out.maxY, m.bounds.maxY); out.minY = Math.min(out.minY, m.bounds.minY);
    out.maxAbsZ = Math.max(out.maxAbsZ, Math.abs(m.bounds.minZ), Math.abs(m.bounds.maxZ));
    if (m.ndc) { out.ndcX = Math.max(out.ndcX, m.ndc.maxX); out.ndcY = Math.max(out.ndcY, m.ndc.maxY); out.ndcZ = Math.max(out.ndcZ, m.ndc.maxZ); }
  }
  return out;
}
"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:19460")
    ap.add_argument("--out", default="docs/cylinder_v86/anatomy_audit.json")
    ap.add_argument("--frames", type=int, default=12)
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
            page.wait_for_timeout(200)
            if page.evaluate("()=>{const c=window.__cylinder; const e=c&&c.engine; return !!(e&&e.getMetrics().modelReady&&!e.getMetrics().modelLoading&&e.getMetrics().clips>=130&&c.state.wsReady);}"):
                break
        page.wait_for_timeout(400)
        page.evaluate("""()=>{const c=window.__cylinder,e=c.engine; e.stop(); e.setSpontaneous({enabled:false,gestures:false,speech:false,greeting:false}); e.setConversationState('IDLE',{force:true}); e.clearSpeech(); e.activity.active=false; e.activity.nextAt=1e15; e.manual.active=false; e.stage={x:0,z:0,yaw:0}; e.posture='standing'; if(e._applyCamera) e._applyCamera();}""")
        for i, c in enumerate(clips):
            dur = float(c.get("duration") or 2.0)
            if c.get("static_pose"):
                dur = 0.2
            m = page.evaluate(AUDIT_JS, {"clip": c["clip"], "dur": dur, "frames": args.frames})
            flags = []
            if m["maxPen"] > 0.04: flags.append("persistent_self_penetration")
            if m.get("ndcX", 0) > 1.02 or m.get("ndcY", 0) > 1.02: flags.append("outside_view")
            if m["minY"] < -0.025: flags.append("ground_penetration")
            if m.get("maxWristDev", 0) > 135: flags.append("wrist_extreme")
            if m["maxSpineTwist"] > 120: flags.append("spine_twist_extreme")
            if m["minElbow"] < 8 or m["minKnee"] < 8: flags.append("joint_extreme_fold")
            if m["maxY"] > 2.16: flags.append("tall_out_of_frame")
            if m["maxAbsX"] > 0.86: flags.append("wide_out_of_frame")
            if m["maxAbsZ"] > 1.10: flags.append("deep_out_of_frame")
            if c.get("private"):
                flags.append("private_only")
            auto_allowed = len(flags) == 0
            rows.append({"clip": c["clip"], "group": c["group"], "manual_category": c.get("manual_category"),
                         "posture": c.get("posture"), "private": c.get("private"), "duration": c.get("duration"),
                         "static_pose": bool(c.get("static_pose")),
                         "metrics": {k: (round(v, 3) if isinstance(v, float) else v) for k, v in m.items()},
                         "auto_allowed": auto_allowed, "flags": flags})
            if (i + 1) % 20 == 0:
                print("audited", i + 1, "/", len(clips), flush=True)
        browser.close()
    summary = {
        "total": len(rows), "auto_allowed": sum(1 for r in rows if r["auto_allowed"]),
        "excluded_from_auto": [r["clip"] for r in rows if not r["auto_allowed"]],
        "clips_with_penetration_over_3cm": sum(1 for r in rows if r["metrics"]["maxPen"] > 0.03),
        "max_penetration": max(r["metrics"]["maxPen"] for r in rows),
        "max_wrist_dev": max(r["metrics"]["maxWristDev"] for r in rows),
        "max_spine_twist": max(r["metrics"]["maxSpineTwist"] for r in rows),
        "by_category": {},
    }
    for r in rows:
        k = r["manual_category"] or "?"
        s = summary["by_category"].setdefault(k, {"total": 0, "auto_allowed": 0})
        s["total"] += 1; s["auto_allowed"] += 1 if r["auto_allowed"] else 0
    out = {"version": "v86", "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
           "method": "v86 engine (constant-track fix, anatomy clamps/auto-IK disabled), 12 phases per clip; visual review authoritative",
           "summary": summary, "clips": rows}
    p = ROOT / args.out
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("SUMMARY", json.dumps(summary, ensure_ascii=False)[:1500])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

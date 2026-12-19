"""Sample unchanged Blender masters to a shared 30 fps cylinder motion rehearsal.

Run Blender headless with --python-exit-code 1 --python this-file -- --out frames.json.
Only compact numerical poses are exported; no avatar mesh, texture or blend is written.
"""

import argparse
import hashlib
import json
from pathlib import Path
import sys

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from avatar_cylinder import CYLINDER
from avatar_motion import CLIPS
from avatar_rig import AVATARS, SimsRig, b, rest_pair


JOINTS = (
    "Pelvis", "Spine0", "Spine1", "Spine2", "Neck", "Head", "Jaw",
    *(f"{s}_{j}" for s in "LR" for j in ("Clavicle", "UpperArm", "Forearm", "Hand", "Index2",
                                       "Thigh", "Calf", "Foot", "Toe", "Eye", "LoLid", "UpLid")),
)
REELS = {
    "jannik_schumann": ("stand", "greet", "dance_step_touch"),
    "mark_phillips": ("weight_shift", "hands_hips", "stretch"),
    "colten_derozen": ("seated", "listen", "think"),
    "anton_drieger": ("crossleg", "reclined"),
    "ian_francis": ("arms_behind_head", "dance_groove"),
    "johnny_schwarz": ("talk", "laugh"),
    "mateo_busch": ("gaze", "blink", "breath", "farewell", "relaxed"),
    "matthias_schweighoefer": ("stand", "greet", "relaxed"),
}


def duration(clip, bpm):
    setting = CLIPS[clip]
    return setting["duration"] or 60 * setting["duration_beats"] / bpm


def sample_reels(output, *, bpm, audit_all):
    if output.exists():
        raise FileExistsError(output)
    sequences = []
    max_bone_residual = 0.0
    all_masters = {key: hashlib.sha256(path.read_bytes()).digest() for key, (_, path) in AVATARS.items()}
    for key, (label, path) in AVATARS.items():
        bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False)
        solver = SimsRig(*rest_pair(bpy.context.scene))
        assert len(solver.bones) == 185
        for clip in CLIPS if audit_all else REELS[key]:
            keep = clip in REELS[key]
            horizon = duration(clip, bpm)
            if keep and CLIPS[clip]["category"] in {"pose", "ambient"}:
                horizon = min(horizon, 3.0)
            count = max(2, round(horizon * (CYLINDER.fps if keep else 4)))
            frames = []
            for f in range(count):
                time = horizon * f / max(1, count - 1)
                state = solver.pose_clip(clip, time, bpm=bpm)
                bpy.context.view_layer.update()
                if f in (0, count // 2, count - 1):
                    for joint in JOINTS:
                        n = b(joint)
                        got = solver.bones[n].matrix.translation
                        expected = solver._solved(n).translation
                        max_bone_residual = max(max_bone_residual, (got - expected).length)
                    for side in "LR":
                        for stem_a, stem_b in (("UpperArm", "Forearm"), ("Forearm", "Hand"),
                                                ("Thigh", "Calf"), ("Calf", "Foot")):
                            a, c = b(side + "_" + stem_a), b(side + "_" + stem_b)
                            actual = (solver.bones[a].head - solver.bones[c].head).length
                            rest = (solver.rest[a].translation - solver.rest[c].translation).length
                            assert abs(actual - rest) < 1e-4, (key, clip, a, actual, rest)
                if keep:
                    joints = {joint: tuple(round(x, 5) for x in solver.bones[b(joint)].head) for joint in JOINTS}
                    frames.append([joints, {k: round(state[k], 4) for k in (
                        "blink_l", "blink_r", "gaze_x", "gaze_y", "jaw_open", "smile", "brow_raise", "breath")}])
            if keep:
                sequences.append(dict(avatar=key, label=label, clip=clip, posture=CLIPS[clip]["posture"],
                                      category=CLIPS[clip]["category"], frames=frames))
        solver.clear()
        print("RIG OK", label, len(CLIPS) if audit_all else len(REELS[key]), flush=True)
    assert max_bone_residual < 1e-4, max_bone_residual
    assert all(hashlib.sha256(path.read_bytes()).digest() == all_masters[key]
               for key, (_, path) in AVATARS.items())
    with output.open("x", encoding="utf-8") as file:
        json.dump({"fps": CYLINDER.fps, "bpm": bpm, "sequences": sequences}, file, ensure_ascii=False,
                  separators=(",", ":"), allow_nan=False)
    print(f"{len(sequences)} sequences; analytic→Blender max head deviation: {max_bone_residual:.7f} m")


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--bpm", type=float, default=110)
    parser.add_argument("--audit-all", action="store_true")
    args = parser.parse_args(argv)
    sample_reels(args.out, bpm=args.bpm, audit_all=args.audit_all)

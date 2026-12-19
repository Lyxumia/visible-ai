"""Verify encoded rehearsal framing and report visible pixel footprint."""

import argparse
import json
from pathlib import Path
import subprocess

import numpy as np

from avatar_cylinder import CYLINDER


def audit(path, max_blank=0):
    probes = subprocess.check_output(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
         "stream=width,height,r_frame_rate,nb_frames,codec_name", "-of", "json", str(path)])
    meta = json.loads(probes)["streams"][0]
    h, w = CYLINDER.height, CYLINDER.width
    assert (meta["width"], meta["height"], meta["r_frame_rate"]) == (w, h, "30/1")
    frame_bytes = w*h
    bounds = [w, h, 0, 0]
    outside_frames = 0
    n_frames = 0
    blank_frames = 0
    min_area, max_area = 1., 0.
    command = ["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:v:0",
               "-f", "rawvideo", "-pix_fmt", "gray", "pipe:1"]
    with subprocess.Popen(command, stdout=subprocess.PIPE) as pipe:
        while raw := pipe.stdout.read(frame_bytes):
            assert len(raw) == frame_bytes, "incomplete frame"
            n_frames += 1
            frame = np.frombuffer(raw, np.uint8).reshape(h, w)
            # Threshold excludes pixel-level H.264 halos and is not an alpha mask.
            mask = frame > 18
            ys, xs = np.nonzero(mask)
            if not len(xs):
                blank_frames += 1
                continue
            b = [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())]
            bounds = [min(bounds[0], b[0]), min(bounds[1], b[1]), max(bounds[2], b[2]), max(bounds[3], b[3])]
            outside_frames += not (CYLINDER.inside(b[:2]) and CYLINDER.inside(b[2:]))
            min_area = min(min_area, len(xs)/frame_bytes)
            max_area = max(max_area, len(xs)/frame_bytes)
        assert pipe.wait() == 0
    assert n_frames == int(meta["nb_frames"])
    assert blank_frames <= max_blank and blank_frames < n_frames, (path, blank_frames)
    print(path.name, n_frames, "frames;", "bbox", bounds, "margin frames", outside_frames,
          "blank frames", blank_frames, "visible area", f"{min_area:.2%}–{max_area:.2%}",
          "(dark props included)")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("videos", nargs="+", type=Path)
    cli.add_argument("--max-blank", type=int, default=0,
                     help="permit this many dark frames for an intentional fade")
    args = cli.parse_args()
    for video in args.videos:
        audit(video, max_blank=args.max_blank)

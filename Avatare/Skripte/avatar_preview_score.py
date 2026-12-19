"""Lay a locally synthesized 110 BPM rehearsal track under the dance preview."""

import argparse
from array import array
from math import exp, pi, sin
import os
from pathlib import Path
import subprocess
import tempfile
import wave


def score(path, bpm, seconds=11.3, start=1.45, stop=9.10):
    rate = 24000
    sound = array("f", [0.0]) * round(seconds*rate)

    def tone(at, duration, level, signal):
        begin = round(at * rate)
        for i in range(min(round(rate * duration), len(sound)-begin)):
            t = i/rate
            envelope = min(1., t/.006) * min(1., max(0., (stop-at-t)/.11))
            sound[begin+i] += level * envelope * signal(t)

    beat = 60/bpm
    n = 0
    while (at := start + n * beat) < stop:
        tone(at, .19, .40 if n % 4 in (0, 2) else .19,
             lambda t: exp(-23*t) * sin(2*pi*(82*t - 69*t*t)))
        if n % 4 in (1, 3):
            tone(at, .13, .13, lambda t: exp(-28*t) * (sin(2*pi*173*t) + .43*sin(2*pi*307*t)))
        hz = (146.83, 146.83, 174.61, 130.81)[n % 4]
        tone(at + beat*.09, .30, .11, lambda t, h=hz: exp(-9*t)*(sin(2*pi*h*t) + .31*sin(4*pi*h*t)))
        for k in (0, .5):
            tone(at+k*beat, .055, .065,
                 lambda t: exp(-80*t)*(sin(2*pi*1721*t)+.64*sin(2*pi*2933*t)))
        n += 1
    pcm = array("h", (round(32760*max(-1., min(1., x))) for x in sound))
    with wave.open(str(path), "wb") as w:
        w.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        w.writeframes(pcm.tobytes())


def main(source, destination, bpm):
    if destination.exists():
        raise FileExistsError(destination)
    if not 45 <= bpm <= 200:
        raise ValueError("Das Vorschautempo muss zwischen 45 und 200 BPM liegen.")
    with (tempfile.NamedTemporaryFile(suffix=".wav", dir=destination.parent) as pcm,
          tempfile.NamedTemporaryFile(suffix=".mp4", dir=destination.parent) as output):
        score(pcm.name, bpm)
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(source), "-i", pcm.name,
                        "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac",
                        "-b:a", "96k", "-shortest", "-movflags", "+faststart", output.name], check=True)
        os.link(output.name, destination)
    print("VORSCHAU MIT TAKT", destination.name)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source", type=Path)
    cli.add_argument("destination", type=Path)
    cli.add_argument("--bpm", default=110., type=float)
    args = cli.parse_args()
    main(args.source, args.destination, args.bpm)

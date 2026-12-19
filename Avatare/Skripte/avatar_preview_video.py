"""Turn measured Blender-joint tracks into local, neutral 800×1280 MP4 previews."""

import argparse
from array import array
import json
from math import exp, pi, sin
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import wave

from PIL import Image, ImageDraw, ImageFont

from avatar_cylinder import CYLINDER


COLORS = ((119, 213, 227), (235, 169, 112), (162, 208, 153), (168, 179, 242),
          (227, 155, 188), (223, 208, 122), (125, 193, 244))
GERMAN = dict(stand="Stehen", weight_shift="Gewichtsverlagerung", relaxed="Entspannt stehen",
              seated="Stuhlsitz", crossleg="Schneidersitz", reclined="Zurückgelehnt",
              arms_behind_head="Hände hinter dem Kopf", hands_hips="Hände an der Hüfte",
              stretch="Strecken", yoga_flow="Yoga-Flow", calisthenics_flow="Gymnastik-Flow",
              stretch_flow="Dehnungs-Flow", balance_flow="Gleichgewichts-Flow",
              dance_groove="Tanz · Groove", dance_step_touch="Tanz · Step Touch",
              greet="Begrüßen", farewell="Verabschieden", talk="Sprechen", listen="Zuhören",
              laugh="Lachen", think="Nachdenken", breath="Atmen", blink="Blinzeln", gaze="Blickwechsel")


def font(size):
    try:
        return ImageFont.truetype("DejaVuSans.ttf", size)
    except OSError:
        return ImageFont.load_default(size=size)


TITLE, SMALL = font(41), font(24)
COMMUNICATIVE = {"social", "ambient"}


def ink(color, level):
    return tuple(round(c * level) for c in color)


def render(sequence, joints, face, color, angle, beat, safe):
    img = Image.new("RGB", (CYLINDER.width, CYLINDER.height), CYLINDER.background)
    draw = ImageDraw.Draw(img)
    p = lambda n: CYLINDER.project(joints[n], angle)

    def capsule(a, b, radius, value):
        ax, ay = p(a)
        bx, by = p(b)
        draw.line((ax, ay, bx, by), fill=value, width=radius*2)
        for x, y in ((ax, ay), (bx, by)):
            draw.ellipse((x-radius, y-radius, x+radius, y+radius), fill=value)

    ground = CYLINDER.project((0, 0, -.02))[1]
    draw.line((105, ground, 695, ground), fill=(42, 51, 60), width=2)
    # A schematic seat is for contact inspection only, never part of a master.
    if sequence["posture"] in ("chair", "reclined"):
        y = CYLINDER.project((0, 0, .43))[1]
        draw.rounded_rectangle((280, y, 520, y+14), radius=6, fill=(56, 61, 70))
        draw.line((307, y+12, 309, ground), fill=(56, 61, 70), width=10)
        draw.line((493, y+12, 491, ground), fill=(56, 61, 70), width=10)
    for side, value in (("R", ink(color, .50)), ("L", ink(color, .76))):
        for a, b, radius in (("Thigh", "Calf", 27), ("Calf", "Foot", 17), ("Foot", "Toe", 13)):
            capsule(f"{side}_{a}", f"{side}_{b}", radius, value)
    shoulders = (p("R_UpperArm"), p("L_UpperArm"))
    hips = (p("R_Thigh"), p("L_Thigh"))
    draw.polygon([shoulders[0], shoulders[1], hips[1], hips[0]], fill=ink(color, .66))
    capsule("Pelvis", "Spine0", 34, ink(color, .72))
    capsule("Spine0", "Spine2", 33, ink(color, .76 + .08 * face["breath"]))
    capsule("Spine2", "Neck", 28, ink(color, .88))
    capsule("Neck", "Head", 17, ink(color, .87))
    for side, value in (("R", ink(color, .70)), ("L", color)):
        capsule(f"{side}_UpperArm", f"{side}_Forearm", 16, value)
        capsule(f"{side}_Forearm", f"{side}_Hand", 12, value)
        capsule(f"{side}_Hand", f"{side}_Index2", 9, value)
    x, y = p("Head")
    # Simplified head and face activity from solved eye positions and semantic controls.
    ex_l, ey_l = p("L_Eye")
    ex_r, ey_r = p("R_Eye")
    cx = (ex_l + ex_r) * .5
    cy = (ey_l + ey_r) * .5
    cy = max(y-85, min(y-29, cy))
    draw.ellipse((cx-38, cy-40, cx+38, cy+57), fill=ink(color, .96))
    for side, blink in (("L", face["blink_l"]), ("R", face["blink_r"])):
        ex, _ = p(side + "_Eye")
        ex = max(cx-24, min(cx+24, ex))
        ey = cy-2
        h = max(1.0, 4.5*(1-blink))
        draw.ellipse((ex-6, ey-h, ex+6, ey+h), fill=(18, 30, 43))
    aperture = face["jaw_open"] * .36
    draw.ellipse((cx-11, cy+23-aperture, cx+11, cy+24+aperture), fill=(18, 30, 43))
    draw.text((CYLINDER.safe_x, 53), sequence["label"], fill=(240, 244, 250), font=TITLE)
    draw.text((CYLINDER.safe_x, 111), GERMAN[sequence["clip"]], fill=color, font=SMALL)
    draw.text((CYLINDER.safe_x, 1172), "FYD-09 · 800 × 1280 · Rig-Studie", fill=(167, 177, 188), font=SMALL)
    if sequence["category"] == "dance":
        shift = round(beat * 25)
        draw.ellipse((709-shift//3, 100-shift//3, 722+shift//3, 113+shift//3), fill=color)
    if not safe:
        draw.text((CYLINDER.safe_x, 1133), "Randreserve unterschritten", fill=(255, 164, 111), font=SMALL)
    return img


def sound(path, sequences, fps, bpm):
    rate = 24000
    with wave.open(str(path), "wb") as w:
        w.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        for seq in sequences:
            length = round(len(seq["frames"]) * rate / fps)
            samples = array("h", [0]) * length
            if seq["category"] == "dance":
                period = 60 / bpm
                for n in range(round(len(seq["frames"]) / fps / period) + 1):
                    start = round(n * period * rate)
                    for j in range(min(round(rate * .12), max(0, length-start))):
                        t = j / rate
                        hz = 105 if n % 4 == 0 else (196, 146, 220)[n % 3]
                        samples[start+j] = round(6600 * exp(-42*t) * sin(2*pi*hz*t))
            w.writeframes(samples.tobytes())


def make(payload, out, *, communication):
    sequences = [s for s in payload["sequences"] if (s["category"] in COMMUNICATIVE) == communication]
    codec = shutil.which("ffmpeg")
    if not codec:
        raise RuntimeError("Lokales ffmpeg fehlt.")
    if out.exists():
        raise FileExistsError(out)
    fps, bpm = payload["fps"], payload["bpm"]
    colors = {key: COLORS[i] for i, key in enumerate(dict.fromkeys(s["avatar"] for s in payload["sequences"]))}
    outside, nframes = 0, 0
    with (tempfile.NamedTemporaryFile(suffix=".wav", dir=out.parent) as pcm,
          tempfile.NamedTemporaryFile(suffix=".mp4", dir=out.parent) as staging):
        sound(Path(pcm.name), sequences, fps, bpm)
        cmd = [codec, "-nostdin", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
               "-s", f"{CYLINDER.width}x{CYLINDER.height}", "-r", str(fps), "-i", "pipe:0", "-i", pcm.name,
               "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
               "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", staging.name]
        with subprocess.Popen(cmd, stdin=subprocess.PIPE) as video:
            for seq in sequences:
                angle = 20 if seq["posture"] in ("chair", "floor", "reclined") else (8 if communication else 0)
                for i, (joints, face) in enumerate(seq["frames"]):
                    safe = all(CYLINDER.inside(CYLINDER.project(point, angle), 25)
                               for k, point in joints.items() if not k.endswith(("Eye", "LoLid", "UpLid")))
                    outside += not safe
                    nframes += 1
                    beat = 1 - ((i * bpm / (60*fps)) % 1)
                    image = render(seq, joints, face, colors[seq["avatar"]], angle, beat, safe)
                    video.stdin.write(image.tobytes())
            video.stdin.close()
            if video.wait():
                raise RuntimeError("ffmpeg konnte die Vorschau nicht abschließen.")
        os.link(staging.name, out)
    print(f"{out.name}: {nframes} Frames bei {fps} fps; Randreserve unterschritten: {outside}")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("poses", type=Path)
    cli.add_argument("mp4", type=Path)
    cli.add_argument("--communication", action="store_true")
    args = cli.parse_args()
    with args.poses.open(encoding="utf-8") as file:
        make(json.load(file), args.mp4, communication=args.communication)

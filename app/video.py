"""Server-side avatar rendering with hardware-accelerated H.264 encoding (VideoToolbox) for low-power clients.

Every perspective (face / upper / seated / standing) has its own full-frame rig atlas:
  - face:      square portrait base + neural viseme/blink/gaze sprites
  - scenes:    separate environment layer + RGBA character cutout + sprites in full-frame coordinates
The renderer animates breathing, gentle sway, speaking nods, blinks, gaze and visemes directly inside the
selected main view (no picture-in-picture window).
"""
from __future__ import annotations

import asyncio
import json
import logging
import math
import os
import shutil
import subprocess
import time
from pathlib import Path

import numpy as np

try:  # optional acceleration for per-frame affine warping (10-20x faster than PIL)
    import cv2  # type: ignore
except Exception:  # pragma: no cover - fallback to PIL on lean installs
    cv2 = None

from . import config
from .rig import viseme_track

log = logging.getLogger("visible.video")


HW_ENCODERS = ["h264_videotoolbox", "h264_nvenc", "h264_qsv", "h264_amf"]
PERSPECTIVES = ("face", "upper", "seated", "standing", "leaning", "side", "shirtless", "relaxed", "boxers", "swim", "sleep", "artistic")


def _ffmpeg() -> str:
    cands = [shutil.which("ffmpeg"), str(config.ROOT / "bin" / ("ffmpeg.exe" if os.name == "nt" else "ffmpeg")), "/opt/homebrew/bin/ffmpeg"]
    for c in cands:
        if c and Path(c).exists():
            return c
    return "ffmpeg"


def probe_encoders() -> dict:
    """Detect available H.264 encoders (Apple VideoToolbox, NVIDIA NVENC, Intel QSV, AMD AMF, software libx264)."""
    ff = _ffmpeg()
    out = ""
    try:
        r = subprocess.run([ff, "-hide_banner", "-encoders"], capture_output=True, text=True, timeout=10)
        out = r.stdout or ""
    except Exception:
        out = ""
    res: dict = {"ffmpeg": ff, "software_h264": True}
    for enc in HW_ENCODERS:
        res[enc] = enc in out
    return res


def _static_to_local(url: str | None) -> Path | None:
    if not url:
        return None
    u = str(url).split("?")[0]
    if u.startswith("/static/"):
        w = config.WEB_DIR / u.lstrip("/")
        if w.exists():
            return w
        a = config.ASSETS_DIR / u[len("/static/"):]
        if a.exists():
            return a
    p = Path(u)
    return p if p.exists() else None


class RigRenderer:
    """Renders the full-frame rig atlas of a perspective into H.264/AAC chunks."""

    def __init__(self) -> None:
        self.atlases: dict[str, dict] = {}
        self.loaded_at = 0.0
        self._encoders: dict | None = None
        self._last_probe = 0.0
        self.last_encoder_used: str | None = None
        self._prepared: dict[tuple, dict] = {}

    # ------------------------------------------------------------------ encoders
    def encoders(self) -> dict:
        if self._encoders is None or time.time() - self._last_probe > 60:
            self._encoders = probe_encoders()
            self._last_probe = time.time()
        return self._encoders

    # ------------------------------------------------------------------ atlas loading
    @staticmethod
    def _atlas_path(persp: str) -> Path:
        if persp in (None, "", "face"):
            return config.ATLAS_DIR / "atlas.json"
        return config.RIG_DIR / persp / "atlas.json"

    def load(self, persp: str = "face") -> None:
        persp = persp if persp in PERSPECTIVES else "face"
        path = self._atlas_path(persp)
        if not path.exists():
            if persp != "face":
                path = self._atlas_path("face")
                persp = "face"
            else:
                raise RuntimeError("Rig atlas missing – run tools/build_mateo_atlas.py")
        atlas = json.loads(path.read_text(encoding="utf-8"))
        atlas_dir = path.parent
        from PIL import Image

        # base image
        base_path = _static_to_local(atlas.get("base")) or (config.ASSETS_DIR / "avatar" / "mateo.jpg")
        base_img = Image.open(base_path).convert("RGB")
        if (atlas.get("width"), atlas.get("height")) != base_img.size:
            atlas["width"], atlas["height"] = base_img.size
        entry: dict = {"persp": persp, "atlas": atlas, "dir": atlas_dir, "sprites": {}, "env": None, "char": None}

        # optional separate layers
        for key in ("env", "char"):
            lp = _static_to_local(atlas.get(key))
            if lp is not None:
                im = Image.open(lp)
                im = im.convert("RGBA" if key == "char" else "RGB")
                entry[key] = np.asarray(im, dtype=np.uint8)

        # sprites (visemes + blink + gaze)
        defs = {**atlas.get("sprites", {})}
        for k in ("blink", "blink_30", "blink_55", "blink_80", "gaze_left", "gaze_right", "brow_up"):
            if atlas.get(k):
                defs[k] = atlas[k]
        for name, info in defs.items():
            if not info or not info.get("file"):
                continue
            sp = atlas_dir / Path(info["file"]).name
            if not sp.exists():
                sp = _static_to_local(info["file"]) or sp
            if not sp.exists():
                continue
            rgba = np.asarray(Image.open(sp).convert("RGBA"), dtype=np.uint8)
            entry["sprites"][name] = {
                "rgba": rgba,
                "rgb": rgba[..., :3].astype(np.float32),
                "a": rgba[..., 3].astype(np.float32) / 255.0,
                "x": int(info["x"]), "y": int(info["y"]),
            }
        entry["base"] = np.asarray(base_img, dtype=np.uint8)
        entry["W"], entry["H"] = int(atlas["width"]), int(atlas["height"])
        entry["profile"] = atlas.get("motion") if isinstance(atlas.get("motion"), dict) else {}
        self.atlases[persp] = entry
        self.loaded_at = time.time()
        log.info("rig atlas loaded: %s %dx%d layered=%s sprites=%d", persp, entry["W"], entry["H"], bool(entry["env"] is not None and entry["char"] is not None), len(entry["sprites"]))

    def _ensure(self, persp: str = "face") -> dict:
        persp = persp if persp in PERSPECTIVES else "face"
        if persp not in self.atlases:
            try:
                self.load(persp)
            except Exception:
                if persp != "face":
                    persp = "face"
                    if "face" not in self.atlases:
                        self.load("face")
                else:
                    raise
        return self.atlases[persp]

    def output_dims(self, persp: str, max_size: int) -> tuple[int, int]:
        entry = self._ensure(persp)
        W, H = entry["W"], entry["H"]
        scale = min(1.0, float(max_size) / max(W, H))
        tw = max(2, int(round(W * scale)) // 2 * 2)
        th = max(2, int(round(H * scale)) // 2 * 2)
        return tw, th

    # ------------------------------------------------------------------ sprite blending
    @staticmethod
    def _blend(img: np.ndarray, sprite: dict, weight: float) -> None:
        if weight <= 0.003:
            return
        x, y = sprite["x"], sprite["y"]
        h, w = sprite["a"].shape[0], sprite["a"].shape[1]
        H, W = img.shape[:2]
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(W, x + w), min(H, y + h)
        if x1 <= x0 or y1 <= y0:
            return
        sx0, sy0 = x0 - x, y0 - y
        sx1, sy1 = sx0 + (x1 - x0), sy0 + (y1 - y0)
        roi = img[y0:y1, x0:x1]
        a = (sprite["a"][sy0:sy1, sx0:sx1] * min(1.0, weight))[..., None]
        out = roi * (1.0 - a) + sprite["rgb"][sy0:sy1, sx0:sx1] * a
        img[y0:y1, x0:x1] = out

    @staticmethod
    def _blend_u8(img: np.ndarray, sprite: dict, weight: float) -> None:
        """Fast sprite blend on a uint8 canvas (only the small sprite ROI is converted to float)."""
        if weight <= 0.003:
            return
        x, y = sprite["x"], sprite["y"]
        h, w = sprite["a"].shape[0], sprite["a"].shape[1]
        H, W = img.shape[:2]
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(W, x + w), min(H, y + h)
        if x1 <= x0 or y1 <= y0:
            return
        sx0, sy0 = x0 - x, y0 - y
        sx1, sy1 = sx0 + (x1 - x0), sy0 + (y1 - y0)
        roi = img[y0:y1, x0:x1].astype(np.float32)
        a = (sprite["a"][sy0:sy1, sx0:sx1] * min(1.0, weight))[..., None]
        out = roi * (1.0 - a) + sprite["rgb"][sy0:sy1, sx0:sx1] * a
        img[y0:y1, x0:x1] = np.clip(out + 0.5, 0, 255).astype(np.uint8)

    # Deterministic gaze glances for server-rendered clips; each entry switches on the first fully closed blink
    # frame at/after its timestamp (matches the client's "gaze changes only behind closed lids" contract).
    # Ruhigere Blickführung: längere Fixationen (~5–11 s), seltene kleine Sakkaden nur hinter geschlossenen Lidern.
    _GAZE_PLAN = [
        (5.8, "l"), (11.2, "none"), (21.5, "r"), (27.0, "none"), (38.5, "l"), (44.0, "none"),
    ]

    @staticmethod
    def _blink_alpha_key(t: float):
        """Return (blink_alpha, event_key). Longer closed plateau (30-62 %) hides gaze switches behind the lids."""
        # Ruhigerer Blinkrhythmus (~3,5 s Abstand), selten lange und doppelte Blinzel.
        centers = [
            (1.80, 0.18, False), (5.40, 0.17, False), (8.80, 0.19, False), (12.60, 0.25, False),
            (16.10, 0.17, False), (20.00, 0.18, True), (23.80, 0.18, False), (27.80, 0.24, False),
            (31.50, 0.18, False), (35.40, 0.17, False), (39.20, 0.26, False), (43.10, 0.18, True),
            (46.80, 0.19, False),
        ]

        def pulse(x: float, dur: float) -> float:
            if x < 0 or x > dur:
                return 0.0
            p = x / dur
            if p < 0.30:
                q = p / 0.30
                return q * q * (3 - 2 * q)
            if p < 0.62:
                return 1.0
            q = (p - 0.62) / 0.38
            return 1.0 - q * q * (3 - 2 * q)

        best = 0.0
        key = None
        for idx, (c, dur, dbl) in enumerate(centers):
            a = pulse(t - c, dur)
            if a > best:
                best = a
                key = (idx, 0)
            if dbl:
                a2 = pulse(t - (c + dur + 0.11), 0.15)
                if a2 > best:
                    best = a2
                    key = (idx, 1)
        return max(0.0, min(1.0, best)), key

    @classmethod
    def _blink_alpha(cls, t: float) -> float:
        return cls._blink_alpha_key(t)[0]

    @classmethod
    def _blink_stage(cls, t: float) -> tuple[str | None, float]:
        a = cls._blink_alpha(t)
        if a < 0.08:
            return None, a
        if a < 0.42:
            return "blink_30", a
        if a < 0.68:
            return "blink_55", a
        if a < 0.92:
            return "blink_80", a
        return "blink", a

    @staticmethod
    def _brow_weight(t: float, amp: float, speaking: bool, amp_arr=None) -> float:
        # occasional subtle idle micro-raise + restrained speaking accent (no permanent brow ghost)
        cyc = (t + 1.9) % 9.2
        pulse = 0.0
        if abs(cyc - 1.0) < 0.28:
            pulse = max(0.0, 1.0 - abs(cyc - 1.0) / 0.28)
            pulse = pulse * pulse * (3 - 2 * pulse)
        brow = pulse * 0.36
        if speaking:
            env = amp
            if amp_arr:
                vals = []
                for k in range(-7, 1):
                    idx = int((t + k * 0.02) * 50.0)
                    if 0 <= idx < len(amp_arr):
                        vals.append(float(amp_arr[idx]))
                if vals:
                    env = sum(vals) / len(vals)
            brow = max(brow, min(0.34, 0.28 * max(0.0, min(1.0, env))))
        return brow

    # ------------------------------------------------------------------ motion (same model as web/rig.js)
    def _transform(self, entry: dict, t: float, amp: float, tl: float, speaking: bool) -> tuple[float, float, float, float]:
        prof = entry.get("profile") or {}
        layered = bool(entry.get("env") is not None and entry.get("char") is not None)
        gain = float(prof.get("gain", 1.0))
        gain = max(0.2, min(1.4, gain))
        body_breath = float(prof.get("breath", 0.0))
        W, H = entry["W"], entry["H"]
        tilt_amt, sway_amt, nod_amt, energy, lean_amt = 0.35, 0.30, 0.25, 0.35, 0.15
        breathing = math.sin(t * (2 * math.pi / 4.3)) * (0.9 + 0.1 * math.sin(t * 0.19))
        drift = math.sin(t * 0.21 + 0.7) * 0.62 + math.sin(t * 0.13 + 2.1) * 0.38
        drift2 = math.sin(t * 0.17 + 1.3) * 0.6 + math.sin(t * 0.09 + 0.4) * 0.4
        rot = drift * 0.42 * (0.35 + 0.65 * tilt_amt)
        tx = drift2 * 1.9 * (0.30 + 0.70 * sway_amt)
        ty = breathing * 1.15 + drift * 0.45 * sway_amt
        sc = 1 + 0.0034 * breathing + drift2 * 0.0008 * (0.4 + 0.6 * energy)
        amp = max(0.0, min(1.0, amp))
        if speaking and amp > 0:
            ty += amp * (1.3 + 2.0 * nod_amt) * 0.85
            rot += amp * (0.22 + 0.40 * tilt_amt) * 0.55
            sc += amp * 0.0020 * energy
        sc += 0.0025 * lean_amt * (0.5 + 0.5 * math.sin(t * 0.23 + 0.9))
        if layered:
            sc += body_breath * breathing * 0.5
            ty += body_breath * breathing * H * 0.20
        if gain != 1.0:
            rot *= gain
            tx *= gain
            ty *= gain
            sc = 1 + (sc - 1) * gain
        if layered:
            rot = max(-1.6, min(1.6, rot))
            tx = max(-8.0, min(8.0, tx))
            ty = max(-10.0, min(8.0, ty))
            sc = max(0.985, min(1.02, sc))
        else:
            rot = max(-3.0, min(3.0, rot))
            tx = max(-14.0, min(14.0, tx))
            ty = max(-16.0, min(12.0, ty))
            sc = max(0.965, min(1.045, sc))
        pivot_x = W * float(prof.get("pivot_x", 0.5))
        pivot_y = H * float(prof.get("pivot_y", 0.585))
        return rot, tx, ty, sc, pivot_x, pivot_y

    # ------------------------------------------------------------------ frames
    def _prepare(self, entry: dict, max_size: int) -> dict:
        """Scale atlas layers once for the requested output size (even dimensions for H.264)."""
        from PIL import Image

        key = (entry["persp"], int(max_size))
        if key in self._prepared:
            return self._prepared[key]
        W, H = entry["W"], entry["H"]
        tw, th = self.output_dims(entry["persp"], max_size)
        sx, sy = tw / float(W), th / float(H)
        s = (sx + sy) / 2.0

        def resize_u8(arr, size, mode="RGB"):
            im = Image.fromarray(arr)
            if im.mode != mode:
                im = im.convert(mode)
            if (tw, th) != (arr.shape[1], arr.shape[0]):
                im = im.resize(size, Image.LANCZOS)
            return np.asarray(im, dtype=np.uint8)

        prep = {
            "W": tw, "H": th, "srcW": W, "srcH": H, "persp": entry["persp"], "profile": entry.get("profile") or {},
            "base_u8": resize_u8(entry["base"], (tw, th), "RGB"),
            "env_u8": resize_u8(entry["env"], (tw, th), "RGB") if entry.get("env") is not None else None,
            "char_rgb_u8": resize_u8(entry["char"][..., :3], (tw, th), "RGB") if entry.get("char") is not None else None,
            "char_a_u8": resize_u8(entry["char"][..., 3], (tw, th), "L") if entry.get("char") is not None else None,
            "sprites": {},
        }
        for name, sp in entry["sprites"].items():
            sw = max(1, int(round(sp["a"].shape[1] * s)))
            sh = max(1, int(round(sp["a"].shape[0] * s)))
            rgba_img = Image.fromarray(sp["rgba"]).resize((sw, sh), Image.LANCZOS)
            rgba = np.asarray(rgba_img, dtype=np.float32)
            prep["sprites"][name] = {
                "rgb": rgba[..., :3], "a": rgba[..., 3] / 255.0,
                "x": int(round(sp["x"] * sx)), "y": int(round(sp["y"] * sy)),
            }
        prep["layered"] = bool(prep["env_u8"] is not None and prep["char_rgb_u8"] is not None)
        self._prepared[key] = prep
        return prep

    def render_frames(self, timeline: dict, fps: int = 25, perspective: str = "face", size: int = 1024):
        entry = self._ensure(perspective)
        prep = self._prepare(entry, size)
        dur = float(timeline.get("duration", 0.0) or 0.0)
        n_frames = max(1, int(math.ceil(dur * fps)))
        track = viseme_track(timeline, fps=fps)
        amp_arr = timeline.get("amp") if isinstance(timeline, dict) else None
        # Eye sprites are photos, not blendshapes: switch gaze direction (opaque sprite) only on a fully closed
        # blink frame, exactly like web/rig.js. This prevents two iris/pupil positions showing at once.
        gaze_dir = 0
        last_closed_blink = None
        plan_idx = 0

        def _speaking_at(t: float) -> bool:
            if amp_arr:
                idx = int(t * 50.0)
                if 0 <= idx < len(amp_arr) and float(amp_arr[idx]) > 0.01:
                    return True
            return False

        for i in range(n_frames):
            t = i / fps
            ba, bkey = self._blink_alpha_key(t)
            # Opake Lidstufen: bei geschlossenem Lid (a >= 0.92) darf der Blick wechseln;
            # beim Sprechen bleibt der Blick für direkten Kontakt zentriert.
            if ba >= 0.92 and bkey is not None and bkey != last_closed_blink:
                last_closed_blink = bkey
                if plan_idx < len(self._GAZE_PLAN) and t >= self._GAZE_PLAN[plan_idx][0]:
                    _, side = self._GAZE_PLAN[plan_idx]
                    plan_idx += 1
                    if _speaking_at(t):
                        side = "none"
                    gaze_dir = -1 if side == "l" else (1 if side == "r" else 0)
                    if gaze_dir and ("gaze_left" if gaze_dir < 0 else "gaze_right") not in prep["sprites"]:
                        gaze_dir = 0
            plan = track[i] if i < len(track) else {"under": None, "top": None, "top_a": 0.0}
            img = self._render_one(prep, t, amp_arr, fps, plan, gaze_dir)
            yield i, img

    def _render_one(self, prep: dict, t: float, amp_arr, fps: int, plan: dict, gaze_dir: int = 0) -> np.ndarray:
        from PIL import Image

        W, H = prep["W"], prep["H"]
        srcW, srcH = prep["srcW"], prep["srcH"]
        sprites = prep["sprites"]
        # amplitude envelope from audio
        amp = 0.0
        if amp_arr:
            idx = int(t * 50.0)
            if 0 <= idx < len(amp_arr):
                amp = max(0.0, min(1.0, float(amp_arr[idx])))
        if amp <= 0.0:
            amp = 0.55 * max((plan or {}).get("top_a", 0.0), 1.0 if (plan or {}).get("top") else 0.0)
        speaking = amp > 0.01
        # Slow emphasis envelope (attack ~90 ms / release ~450 ms) for natural nods & brow lift
        amp_slow = amp
        if amp_arr:
            acc = 0.0; cnt = 0
            for k in range(-10, 1):
                idx = int((t + k * 0.025) * 50.0)
                if 0 <= idx < len(amp_arr):
                    wt = 1.0 if k >= -3 else 0.55
                    acc += float(amp_arr[idx]) * wt; cnt += wt
            if cnt > 0:
                amp_slow = acc / cnt
        amp_slow = max(0.0, min(1.0, amp_slow))
        blend_fn = self._blend_u8 if cv2 is not None else self._blend

        def draw_sprites(canvas):
            # Opaque gaze sprite only (switched behind closed lids in render_frames); never fade two eye positions.
            if gaze_dir < 0 and "gaze_left" in sprites:
                blend_fn(canvas, sprites["gaze_left"], 1.0)
            elif gaze_dir > 0 and "gaze_right" in sprites:
                blend_fn(canvas, sprites["gaze_right"], 1.0)
            if plan:
                under = plan.get("under")
                top = plan.get("top")
                top_a = float(plan.get("top_a") or 0.0)
                if under and under in sprites:
                    blend_fn(canvas, sprites[under], 1.0)
                if top and top in sprites and top_a > 0.004:
                    blend_fn(canvas, sprites[top], max(0.0, min(1.0, top_a)))
            if "brow_up" in sprites:
                bw = self._brow_weight(t, amp_slow, speaking, amp_arr)
                if bw > 0.012:
                    blend_fn(canvas, sprites["brow_up"], bw)
            # Opaque lid stages prevent ghosted double pupils/lashes; fallback only for legacy atlases.
            stage_name, ba = self._blink_stage(t)
            if stage_name and stage_name in sprites:
                blend_fn(canvas, sprites[stage_name], 1.0)
            elif ba > 0.01 and "blink" in sprites:
                blend_fn(canvas, sprites["blink"], ba)

        # transform (same curves as web/rig.js)
        prof_src = prep.get("profile") or {}
        fake = {"W": srcW, "H": srcH, "profile": prof_src, "env": 1 if prep["layered"] else None, "char": 1 if prep["layered"] else None}
        rot, tx, ty, sc, px_src, py_src = self._transform(fake, t, amp_slow, t, speaking)
        s = W / float(srcW)
        tx_o, ty_o = tx * s, ty * s
        px, py = px_src * s, py_src * s
        th = math.radians(rot)
        cos_a, sin_a = math.cos(th) * sc, math.sin(th) * sc
        A = np.array([[cos_a, -sin_a], [sin_a, cos_a]], dtype=np.float64)
        tvec = np.array([px + tx_o, py + ty_o], dtype=np.float64) - A @ np.array([px, py], dtype=np.float64)
        M_fwd = np.array([[A[0, 0], A[0, 1], tvec[0]], [A[1, 0], A[1, 1], tvec[1]]], dtype=np.float32)

        if cv2 is not None:
            if not prep["layered"]:
                canvas = prep["base_u8"].copy()
                draw_sprites(canvas)
                return cv2.warpAffine(canvas, M_fwd, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
            char_canvas = prep["char_rgb_u8"].copy()
            draw_sprites(char_canvas)
            rgba = np.dstack([char_canvas, prep["char_a_u8"]])
            warped = cv2.warpAffine(rgba, M_fwd, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
            a = warped[..., 3]
            inv = 255 - a
            a3 = cv2.merge([a, a, a])
            inv3 = cv2.merge([inv, inv, inv])
            env_w = cv2.multiply(prep["env_u8"], inv3, scale=1.0 / 255.0)
            ch_w = cv2.multiply(warped[..., :3], a3, scale=1.0 / 255.0)
            return cv2.add(env_w, ch_w)

        # PIL fallback (lean installs without OpenCV)
        Ainv = np.linalg.inv(A)
        tinv = -Ainv @ tvec
        data = (float(Ainv[0, 0]), float(Ainv[0, 1]), float(tinv[0]), float(Ainv[1, 0]), float(Ainv[1, 1]), float(tinv[1]))
        if not prep["layered"]:
            canvas = prep["base_u8"].astype(np.float32)
            draw_sprites(canvas)
            arr = np.clip(canvas, 0, 255).astype(np.uint8)
            return np.asarray(Image.fromarray(arr).transform((W, H), Image.AFFINE, data, resample=Image.BILINEAR), dtype=np.uint8)
        canvas = prep["char_rgb_u8"].astype(np.float32)
        draw_sprites(canvas)
        rgba = np.dstack([np.clip(canvas, 0, 255), prep["char_a_u8"].astype(np.float32)]).astype(np.uint8)
        warped = np.asarray(Image.fromarray(rgba, "RGBA").transform((W, H), Image.AFFINE, data, resample=Image.BILINEAR, fillcolor=(0, 0, 0, 0)), dtype=np.float32)
        a = warped[..., 3:4] / 255.0
        out = prep["env_u8"].astype(np.float32) * (1.0 - a) + warped[..., :3] * a
        return np.clip(out, 0, 255).astype(np.uint8)

    # ------------------------------------------------------------------ mp4
    async def render_mp4(self, audio_wav: Path, timeline: dict, out_mp4: Path, size: int = 1024, fps: int = 25, bitrate: str = "2400k", perspective: str = "face") -> dict:
        """Render all frames of the requested perspective and encode an H.264/AAC MP4."""
        loop = asyncio.get_running_loop()
        res = await loop.run_in_executor(None, self._render_sync, Path(audio_wav), timeline, Path(out_mp4), int(size), int(fps), bitrate, perspective)
        return res

    def _render_sync(self, audio_wav: Path, timeline: dict, out_mp4: Path, size: int, fps: int, bitrate: str, perspective: str) -> dict:
        t0 = time.perf_counter()
        enc = self.encoders()
        prefer_hw = bool(config.load_config()["server_video"].get("prefer_hardware", True))
        out_mp4.parent.mkdir(parents=True, exist_ok=True)
        log_path = out_mp4.with_suffix(".ffmpeg.log")
        hw_avail = [e for e in HW_ENCODERS if enc.get(e)] if prefer_hw else []
        attempts = hw_avail + ["sw"]
        last_exc = None
        for attempt in attempts:
            try:
                res = self._encode_once(audio_wav, timeline, out_mp4, size, fps, bitrate, attempt, log_path, perspective)
                self.last_encoder_used = attempt
                return {**res, "elapsed": round(time.perf_counter() - t0, 2), "encoder": attempt, "perspective": perspective}
            except Exception as exc:
                last_exc = exc
                log.warning("server video encode (%s) failed: %s", attempt, exc)
        raise RuntimeError(f"video encode failed: {last_exc}")

    def _encode_once(self, audio_wav: Path, timeline: dict, out_mp4: Path, size: int, fps: int, bitrate: str, mode: str, log_path: Path, perspective: str = "face") -> dict:
        entry = self._ensure(perspective)
        prep = self._prepare(entry, size)
        w, h = prep["W"], prep["H"]
        if mode == "h264_videotoolbox":
            vcodec = ["-c:v", "h264_videotoolbox", "-allow_sw", "1", "-b:v", bitrate, "-maxrate", "3600k", "-bufsize", "5400k", "-profile:v", "main", "-level", "4.0"]
        elif mode == "h264_nvenc":
            vcodec = ["-c:v", "h264_nvenc", "-preset", "p4", "-tune", "ll", "-b:v", bitrate, "-maxrate", "3600k", "-bufsize", "5400k", "-profile:v", "main", "-level", "4.0"]
        elif mode == "h264_qsv":
            vcodec = ["-c:v", "h264_qsv", "-preset", "veryfast", "-b:v", bitrate, "-maxrate", "3600k", "-bufsize", "5400k", "-profile:v", "main", "-level", "4.0"]
        elif mode == "h264_amf":
            vcodec = ["-c:v", "h264_amf", "-quality", "speed", "-b:v", bitrate, "-maxrate", "3600k", "-bufsize", "5400k", "-profile:v", "main", "-level", "4.0"]
        else:
            vcodec = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-profile:v", "main", "-level", "4.0"]
        cmd = [
            _ffmpeg(), "-y", "-hide_banner", "-loglevel", "error",
            "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(fps), "-i", "-",
            "-i", str(audio_wav),
            "-map", "0:v:0", "-map", "1:a:0", *vcodec,
            "-pix_fmt", "yuv420p", "-r", str(fps),
            "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "1",
            "-movflags", "+faststart", "-shortest", str(out_mp4),
        ]
        with open(log_path, "wb") as lf:
            proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=lf)
            frames = 0
            try:
                for i, img in self.render_frames(timeline, fps=fps, perspective=perspective, size=size):
                    proc.stdin.write(img.tobytes())
                    frames += 1
                proc.stdin.close()
                rc = proc.wait(timeout=120)
            except BrokenPipeError:
                rc = proc.wait(timeout=30)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
                raise
        if rc != 0 or frames == 0 or not out_mp4.exists() or out_mp4.stat().st_size < 1000:
            detail = ""
            try:
                detail = log_path.read_text(errors="ignore")[-400:]
            except Exception:
                pass
            raise RuntimeError(f"ffmpeg rc={rc} frames={frames}: {detail}")
        return {"frames": frames, "bytes": out_mp4.stat().st_size, "encoder": mode, "width": w, "height": h}


rig_renderer = RigRenderer()

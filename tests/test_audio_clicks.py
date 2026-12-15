"""Regression tests for the speech click fix (V5 audio): limiter, edge fades only at phrase edges, zero-crossing cuts."""
import unittest

import numpy as np

from app import tts

SR = 24000


def _phrase(seconds=3.0, seed=3):
    """Synthetic 'speech': voiced bursts (harmonics + vibrato) separated by short low-level gaps."""
    rng = np.random.default_rng(seed)
    t = np.arange(int(SR * seconds)) / SR
    f0 = 120 + 10 * np.sin(2 * np.pi * 3 * t)
    ph = 2 * np.pi * np.cumsum(f0) / SR
    sig = sum(np.sin(k * ph) / k for k in range(1, 12)) * 0.25
    env = np.clip(np.sin(2 * np.pi * 2.3 * t), 0, 1) ** 0.5
    return (sig * env + 0.002 * rng.standard_normal(len(t))).astype(np.float32)


def _split(x, first_min=0.46, first_max=1.0, nxt=0.62):
    parts, rest, first = [], x, True
    while len(rest):
        cut = tts._find_quiet_cut(rest, SR, first_min if first else nxt, first_max if first else 1.4)
        if cut is None or cut >= len(rest) - int(SR * 0.02):
            parts.append(rest)
            break
        parts.append(rest[:cut])
        rest = rest[cut:]
        first = False
    return parts


class ClickFixTests(unittest.TestCase):
    def test_soft_limit_never_wraps_and_is_transparent_below_knee(self):
        x = np.linspace(-1.4, 1.4, 5001, dtype=np.float32)
        y = tts._soft_limit(x)
        self.assertLessEqual(float(np.abs(y).max()), 0.999 + 1e-6)
        self.assertTrue(np.all(np.diff(y) >= 0), "limiter must be monotonic (no polarity flip)")
        quiet = np.linspace(-0.85, 0.85, 1001, dtype=np.float32)
        np.testing.assert_array_equal(tts._soft_limit(quiet), quiet)

    def test_pcm16_roundtrip_has_no_wraparound(self):
        """Emulates libsndfile's float->int16 conversion, which WRAPS on overflow instead of clipping."""
        x = (1.25 * np.sin(2 * np.pi * 140 * np.arange(SR // 2) / SR)).astype(np.float32)

        def to_pcm16_wrapping(v):
            return (np.round(v.astype(np.float64) * 32767).astype(np.int64) & 0xFFFF).astype(np.uint16).view(np.int16)

        before = to_pcm16_wrapping(x).astype(np.float32) / 32767
        after = to_pcm16_wrapping(tts._soft_limit(x)).astype(np.float32) / 32767
        self.assertLess(float(np.corrcoef(x, before)[0, 1]), 0.9)   # old behaviour: heavily corrupted (wrap clicks)
        self.assertGreater(float(np.corrcoef(x, after)[0, 1]), 0.97)

    def test_parts_concatenate_without_a_notch(self):
        x = _phrase()
        parts = _split(x)
        self.assertGreaterEqual(len(parts), 2)
        out = []
        for i, pt in enumerate(parts):
            out.append(tts._finish_part_pcm(pt, SR, first=(i == 0), final=(i == len(parts) - 1)))
        y = np.concatenate(out)
        self.assertEqual(len(y), len(x))
        mid = slice(int(SR * 0.004), len(x) - int(SR * 0.009))
        self.assertLess(float(np.abs(y[mid] - x[mid]).max()), 1e-6)  # internal joins are bit-identical to the source

    def test_cuts_land_on_zero_crossings_in_quiet_regions(self):
        x = _phrase()
        rest, pos = x, 0
        cut = tts._find_quiet_cut(rest, SR, 0.46, 1.0)
        self.assertIsNotNone(cut)
        step = np.percentile(np.abs(np.diff(x)), 99)
        self.assertLessEqual(abs(float(x[cut] - x[cut - 1])), 3 * step)
        self.assertLessEqual(abs(float(x[cut])), 0.02)

    def test_forced_cut_prefers_the_quietest_frame(self):
        t = np.arange(int(SR * 1.6)) / SR
        x = (0.3 * np.sin(2 * np.pi * 150 * t)).astype(np.float32)
        x[int(SR * 0.93): int(SR * 0.95)] *= 0.05  # shallow dip, never below the quiet threshold
        cut = tts._find_quiet_cut(x, SR, 0.46, 1.0)
        self.assertIsNotNone(cut)
        self.assertGreaterEqual(cut, int(SR * 0.74))
        self.assertLessEqual(cut, int(SR * 1.0) + 100)


if __name__ == "__main__":
    unittest.main()

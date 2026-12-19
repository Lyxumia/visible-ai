"""FYD-09 presentation contract; no physical warp is assumed in desktop previews."""

from dataclasses import dataclass
from math import cos, radians, sin


@dataclass(frozen=True)
class CylinderFrame:
    width: int = 800
    height: int = 1280
    fps: int = 30
    safe_x: int = 52
    safe_top: int = 48
    safe_bottom: int = 76
    portrait_span_m: float = 2.85
    centre_z: float = 1.17
    background: tuple[int, int, int] = (0, 0, 0)

    def project(self, point, angle=0):
        x, y, z = point
        scale = self.height / self.portrait_span_m
        theta = radians(angle)
        return (self.width / 2 + scale * (x * cos(theta) + y * sin(theta)),
                self.height / 2 - scale * (z - self.centre_z))

    def inside(self, point, margin=0):
        x, y = point
        return (self.safe_x + margin <= x <= self.width - self.safe_x - margin and
                self.safe_top + margin <= y <= self.height - self.safe_bottom - margin)


CYLINDER = CylinderFrame()

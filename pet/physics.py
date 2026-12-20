"""Work-area taskbar detection, drag inertia, and gravity physics."""
from __future__ import annotations

from dataclasses import dataclass
import win32api
import win32con


@dataclass
class WorkArea:
    """Usable desktop work area excluding the Windows taskbar."""

    left: int
    top: int
    right: int
    bottom: int


def get_work_area(x: int = 0, y: int = 0) -> WorkArea:
    """Return the work area of the monitor containing (x, y)."""
    try:
        monitor = win32api.MonitorFromPoint((int(x), int(y)), win32con.MONITOR_DEFAULTTONEAREST)
        info = win32api.GetMonitorInfo(monitor)
        l, t, r, b = info["Work"]
        return WorkArea(l, t, r, b)
    except Exception:
        w = win32api.GetSystemMetrics(win32con.SM_CXSCREEN)
        h = win32api.GetSystemMetrics(win32con.SM_CYSCREEN)
        return WorkArea(0, 0, w, h)


class PetPhysics:
    """2D screen-space position, velocity, gravity, and boundary collision."""

    GRAVITY = 1900.0  # px / s^2
    HARD_LAND_VY = 620.0

    def __init__(self, frame_w: int, frame_h: int, baseline_offset: int = 12) -> None:
        self.frame_w = frame_w
        self.frame_h = frame_h
        self.baseline_offset = baseline_offset
        wa = get_work_area()
        self.x = float(wa.right - frame_w - 110)
        self.y = float(self.floor_y(wa))
        self.vx = 0.0
        self.vy = 0.0
        self.falling = False

    def update_dimensions(self, frame_w: int, frame_h: int, baseline_offset: int) -> None:
        old_bottom = self.y + self.frame_h
        self.frame_w = frame_w
        self.frame_h = frame_h
        self.baseline_offset = baseline_offset
        self.y = old_bottom - frame_h
        self.clamp_to_work_area()

    def floor_y(self, wa: WorkArea | None = None) -> int:
        if wa is None:
            wa = get_work_area(int(self.x + self.frame_w / 2), int(self.y + self.frame_h / 2))
        return wa.bottom - self.frame_h + self.baseline_offset

    def clamp_to_work_area(self) -> None:
        wa = get_work_area(int(self.x + self.frame_w / 2), int(self.y + self.frame_h / 2))
        self.x = max(float(wa.left), min(self.x, float(wa.right - self.frame_w)))
        self.y = max(float(wa.top), min(self.y, float(self.floor_y(wa))))

    def start_fall(self, vx: float = 0.0, vy: float = 0.0) -> None:
        self.vx = max(-900.0, min(900.0, vx))
        self.vy = max(-900.0, min(900.0, vy))
        self.falling = True

    def drop_to_floor(self) -> None:
        wa = get_work_area(int(self.x + self.frame_w / 2), int(self.y + self.frame_h / 2))
        self.y = float(self.floor_y(wa))
        self.vx = 0.0
        self.vy = 0.0
        self.falling = False

    def step_fall(self, dt: float) -> tuple[bool, bool]:
        """Advance falling physics. Returns (landed, hard_impact)."""
        if not self.falling:
            return False, False
        wa = get_work_area(int(self.x + self.frame_w / 2), int(self.y + self.frame_h / 2))
        floor = float(self.floor_y(wa))

        self.vy += self.GRAVITY * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vx *= 0.985

        if self.x <= wa.left:
            self.x = float(wa.left)
            self.vx = abs(self.vx) * 0.55
        elif self.x >= wa.right - self.frame_w:
            self.x = float(wa.right - self.frame_w)
            self.vx = -abs(self.vx) * 0.55

        if self.y < wa.top:
            self.y = float(wa.top)
            self.vy = abs(self.vy) * 0.35

        if self.y >= floor:
            impact_vy = self.vy
            self.y = floor
            self.vx = 0.0
            self.vy = 0.0
            self.falling = False
            return True, impact_vy >= self.HARD_LAND_VY

        return False, False

    def step_walk(self, speed_x: float, dt: float) -> str | None:
        """Advance horizontal patrol. Returns 'hit_left' or 'hit_right' on boundary hit."""
        if speed_x == 0:
            return None
        wa = get_work_area(int(self.x + self.frame_w / 2), int(self.y + self.frame_h / 2))
        self.x += speed_x * dt
        if self.x <= wa.left:
            self.x = float(wa.left)
            return "hit_left"
        if self.x >= wa.right - self.frame_w:
            self.x = float(wa.right - self.frame_w)
            return "hit_right"
        return None

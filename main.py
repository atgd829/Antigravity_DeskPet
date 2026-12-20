"""Entry point and coordinator for the Antigravity Chick Desktop Pet."""
from __future__ import annotations

import ctypes
import random
import time
from collections import deque
from pathlib import Path
import win32con
import win32gui

from pet.assets import SpriteAssetBank, ensure_tray_icon
from pet.config import UserSettings, load_animations_config
from pet.physics import PetPhysics
from pet.state_machine import PetStateMachine
from pet.tray import (
    ACTION_ITEMS,
    CMD_ACTION_BASE,
    CMD_DROP_TO_FLOOR,
    CMD_MODE_AUTO,
    CMD_MODE_REST,
    CMD_MODE_WORK,
    CMD_QUIT,
    CMD_SCALE_BASE,
    CMD_TOGGLE_BUBBLES,
    CMD_TOGGLE_CLICK_THROUGH,
    CMD_TOGGLE_GRAVITY,
    CMD_TOGGLE_TOPMOST,
    CMD_TOGGLE_VISIBLE,
    SCALE_ITEMS,
    TrayAndMenuController,
)
from pet.win32_window import LayeredPetWindow, SpeechBubbleWindow

APP_DIR = Path(__file__).resolve().parent
ANIM_CFG_PATH = APP_DIR / "config" / "animations.json"
SETTINGS_PATH = APP_DIR / "config" / "user_settings.json"
MUTEX_NAME = "Local\\AntigravityChickDeskPetMutex_v1"


def enable_dpi_awareness() -> None:
    """Ensure crisp per-pixel rendering on Windows high-DPI displays."""
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)  # Per-monitor DPI aware
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def acquire_single_instance_mutex() -> int | None:
    """Prevent duplicate desktop pet instances from spawning."""
    handle = ctypes.windll.kernel32.CreateMutexW(None, False, MUTEX_NAME)
    if not handle:
        return None
    if ctypes.windll.kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
        ctypes.windll.kernel32.CloseHandle(handle)
        return None
    return handle


class DeskPetApp:
    """Coordinates rendering, physics, state machine, input, and tray."""

    def __init__(self) -> None:
        self.anim_cfg = load_animations_config(ANIM_CFG_PATH)
        self.settings = UserSettings.load(SETTINGS_PATH)
        self.assets = SpriteAssetBank(APP_DIR, self.anim_cfg, scale=self.settings.scale)
        self.ico_path = ensure_tray_icon(APP_DIR)

        fw, fh = self.assets.frame_size
        baseline = int(round(self.anim_cfg.get("baseline_offset", 12) * self.settings.scale))
        self.physics = PetPhysics(fw, fh, baseline_offset=baseline)
        if self.settings.last_x is not None and self.settings.last_y is not None:
            self.physics.x = float(self.settings.last_x)
            self.physics.y = float(self.settings.last_y)
            self.physics.clamp_to_work_area()

        self.fsm = PetStateMachine(self.anim_cfg)
        self.fsm.set_behavior_mode(self.settings.behavior_mode, self.settings.manual_state)

        self.window = LayeredPetWindow(
            title="蓝帽小鸡桌宠",
            topmost=self.settings.topmost,
            click_through=self.settings.click_through,
        )
        self.bubble = SpeechBubbleWindow()
        self.tray = TrayAndMenuController(self.window.hwnd, self.ico_path)

        self._dragging = False
        self._drag_grab_offset = (0, 0)
        self._drag_samples: deque[tuple[float, int, int]] = deque(maxlen=6)
        self._bubble_hide_at = 0.0
        self._running = True

        self._bind_callbacks()
        self.tray.install()
        if self.settings.visible:
            self.window.show()
            self._render_current()
            self.say(self.fsm.pick_bubble("greet"), duration=2.8)
        else:
            self.window.hide()

    def _bind_callbacks(self) -> None:
        self.window.on_drag_start = self._on_drag_start
        self.window.on_drag_move = self._on_drag_move
        self.window.on_drag_end = self._on_drag_end
        self.window.on_double_click = self._on_double_click
        self.window.on_right_click = self._on_right_click
        self.window.on_tray_event = self._on_tray_event
        self.window.on_menu_command = self._on_menu_command
        self.window.on_taskbar_created = self._on_taskbar_created

    def _on_taskbar_created(self) -> None:
        self.tray._installed = False
        self.tray.install()

    def say(self, text: str | None, duration: float = 2.6) -> None:
        if not text or not self.settings.bubbles_enabled or not self.settings.visible:
            return
        self.bubble.set_text(text)
        fw, _ = self.assets.frame_size
        self.bubble.show(int(self.physics.x), int(self.physics.y), fw)
        self._bubble_hide_at = time.monotonic() + duration

    def _on_drag_start(self, cx: int, cy: int) -> None:
        self._dragging = True
        self.physics.falling = False
        self.physics.vx = 0.0
        self.physics.vy = 0.0
        self._drag_grab_offset = (cx - int(self.physics.x), cy - int(self.physics.y))
        self._drag_samples.clear()
        self._drag_samples.append((time.monotonic(), cx, cy))
        self.fsm.enter_state("waiting", loops=99)

    def _on_drag_move(self, cx: int, cy: int) -> None:
        if not self._dragging:
            return
        self.physics.x = float(cx - self._drag_grab_offset[0])
        self.physics.y = float(cy - self._drag_grab_offset[1])
        self._drag_samples.append((time.monotonic(), cx, cy))

    def _on_drag_end(self, cx: int, cy: int) -> None:
        if not self._dragging:
            return
        self._dragging = False
        vx, vy = 0.0, 0.0
        if len(self._drag_samples) >= 2:
            t0, x0, y0 = self._drag_samples[0]
            t1, x1, y1 = self._drag_samples[-1]
            dt = max(0.016, t1 - t0)
            vx = (x1 - x0) / dt * 0.45
            vy = (y1 - y0) / dt * 0.45

        floor = self.physics.floor_y()
        if self.settings.gravity_enabled and self.physics.y < floor - 4:
            self.physics.start_fall(vx=vx, vy=vy)
        else:
            self.physics.clamp_to_work_area()
            self.fsm.set_behavior_mode(self.settings.behavior_mode, self.settings.manual_state)
        self._save_settings()

    def _on_double_click(self) -> None:
        pick = random.choice(["waiting", "idle_random_2", "working", "idle_random_1"])
        self.fsm.enter_state(pick, loops=1, lock_until_finish=True)
        self.say(self.fsm.pick_bubble(pick), duration=2.5)

    def _on_right_click(self, cx: int, cy: int) -> None:
        self.tray.show_context_menu(cx, cy, self.settings)

    def _on_tray_event(self, lparam: int) -> None:
        if lparam == win32con.WM_LBUTTONUP:
            self._toggle_visible()
        elif lparam == win32con.WM_RBUTTONUP:
            cx, cy = win32gui.GetCursorPos()
            self.tray.show_context_menu(cx, cy, self.settings)

    def _toggle_visible(self) -> None:
        self.settings.visible = not self.settings.visible
        if self.settings.visible:
            self.window.show()
            self._render_current()
            self.say(self.fsm.pick_bubble("greet"), duration=2.2)
        else:
            self.bubble.hide()
            self.window.hide()
        self._save_settings()

    def _on_menu_command(self, cmd_id: int) -> None:
        if cmd_id == CMD_TOGGLE_VISIBLE:
            self._toggle_visible()
        elif cmd_id == CMD_MODE_AUTO:
            self.settings.behavior_mode = "auto"
            self.fsm.set_behavior_mode("auto")
            self.say(self.fsm.pick_bubble("auto"), duration=2.2)
        elif cmd_id == CMD_MODE_WORK:
            self.settings.behavior_mode = "companion_work"
            self.fsm.set_behavior_mode("companion_work")
            self.say(self.fsm.pick_bubble("companion_work"), duration=2.4)
        elif cmd_id == CMD_MODE_REST:
            self.settings.behavior_mode = "rest"
            self.fsm.set_behavior_mode("rest")
            self.say(self.fsm.pick_bubble("rest"), duration=2.2)
        elif cmd_id == CMD_DROP_TO_FLOOR:
            self.physics.drop_to_floor()
            self.fsm.enter_state("idle", loops=2)
        elif cmd_id == CMD_TOGGLE_TOPMOST:
            self.settings.topmost = not self.settings.topmost
            self.window.set_topmost(self.settings.topmost)
        elif cmd_id == CMD_TOGGLE_CLICK_THROUGH:
            self.settings.click_through = not self.settings.click_through
            self.window.set_click_through(self.settings.click_through)
            if self.settings.click_through:
                self.say("已开启鼠标穿透（可在托盘关闭）", duration=2.5)
        elif cmd_id == CMD_TOGGLE_GRAVITY:
            self.settings.gravity_enabled = not self.settings.gravity_enabled
            if self.settings.gravity_enabled and self.physics.y < self.physics.floor_y() - 4:
                self.physics.start_fall()
        elif cmd_id == CMD_TOGGLE_BUBBLES:
            self.settings.bubbles_enabled = not self.settings.bubbles_enabled
            if not self.settings.bubbles_enabled:
                self.bubble.hide()
        elif cmd_id == CMD_QUIT:
            self.shutdown()
            return
        elif CMD_ACTION_BASE <= cmd_id < CMD_ACTION_BASE + len(ACTION_ITEMS):
            state_key, _ = ACTION_ITEMS[cmd_id - CMD_ACTION_BASE]
            self.settings.behavior_mode = "manual"
            self.settings.manual_state = state_key
            self.fsm.set_behavior_mode("manual", state_key)
            self.say(self.fsm.pick_bubble(state_key), duration=2.2)
        elif CMD_SCALE_BASE <= cmd_id < CMD_SCALE_BASE + len(SCALE_ITEMS):
            new_scale, _ = SCALE_ITEMS[cmd_id - CMD_SCALE_BASE]
            self._apply_scale(new_scale)

        self._save_settings()

    def _apply_scale(self, scale: float) -> None:
        self.settings.scale = scale
        self.assets.rebuild_scale(scale)
        fw, fh = self.assets.frame_size
        baseline = int(round(self.anim_cfg.get("baseline_offset", 12) * scale))
        self.physics.update_dimensions(fw, fh, baseline)
        self._render_current()

    def _save_settings(self) -> None:
        self.settings.last_x = int(self.physics.x)
        self.settings.last_y = int(self.physics.y)
        self.settings.save(SETTINGS_PATH)

    def _render_current(self) -> None:
        if not self.settings.visible:
            return
        frames = self.assets.get_frames(self.fsm.current_state)
        idx = min(self.fsm.frame_idx, len(frames) - 1)
        self.window.render(frames[idx], int(self.physics.x), int(self.physics.y))
        fw, _ = self.assets.frame_size
        self.bubble.update_position(int(self.physics.x), int(self.physics.y), fw)

    def step(self, dt: float) -> None:
        """Advance simulation and render one tick."""
        now = time.monotonic()
        if self._bubble_hide_at and now >= self._bubble_hide_at:
            self._bubble_hide_at = 0.0
            self.bubble.hide()

        if not self._dragging:
            if self.physics.falling:
                landed, hard = self.physics.step_fall(dt)
                if landed:
                    if hard:
                        self.fsm.enter_state("failed", loops=1, lock_until_finish=True)
                        self.say(self.fsm.pick_bubble("failed"), duration=2.6)
                    else:
                        self.fsm.set_behavior_mode(
                            self.settings.behavior_mode, self.settings.manual_state
                        )
                    self._save_settings()
            else:
                hit = self.physics.step_walk(self.fsm.speed_x, dt)
                if hit == "hit_left":
                    self.fsm.enter_state("running_right", loops=self.fsm.loops_remaining)
                elif hit == "hit_right":
                    self.fsm.enter_state("running_left", loops=self.fsm.loops_remaining)

        frames = self.assets.get_frames(self.fsm.current_state)
        self.fsm.update(dt, len(frames))
        self._render_current()

    def run(self) -> None:
        last_t = time.monotonic()
        while self._running:
            has_msg, msg = win32gui.PeekMessage(0, 0, 0, win32con.PM_REMOVE)
            while has_msg:
                if msg[1] == win32con.WM_QUIT:
                    self._running = False
                    break
                win32gui.TranslateMessage(msg)
                win32gui.DispatchMessage(msg)
                has_msg, msg = win32gui.PeekMessage(0, 0, 0, win32con.PM_REMOVE)

            if not self._running:
                break

            now = time.monotonic()
            dt = min(0.05, max(0.001, now - last_t))
            last_t = now
            self.step(dt)
            time.sleep(0.016)

    def shutdown(self) -> None:
        self._running = False
        self._save_settings()
        self.tray.remove()
        self.bubble.destroy()
        self.window.destroy()


def main() -> None:
    enable_dpi_awareness()
    mutex = acquire_single_instance_mutex()
    if mutex is None:
        return
    try:
        app = DeskPetApp()
        app.run()
    finally:
        ctypes.windll.kernel32.CloseHandle(mutex)


if __name__ == "__main__":
    main()

"""Finite state machine and behavior scheduler for the desktop pet."""
from __future__ import annotations

import random
from typing import Any


BUBBLE_TEXTS = {
    "greet": ["啾~ 我来陪你啦！", "今天也要元气满满哦~", "啾啾！随时喊我！"],
    "working": ["认真搬砖中...", "加油加油！啾~", "我在帮你盯着屏幕~"],
    "waiting": ["看我看我！(拍屏幕)", "啾~ 在忙吗？", "摸摸头嘛~"],
    "failed": ["哎呀！摔了个跟头...", "呜哇好晕~ 爬起来！", "没事没事，我滚回来了~"],
    "idle_random_1": ["呼...呼... 哎呀惊醒了！", "差点睡着了啾..."],
    "idle_random_2": ["哈啊—— 伸个大懒腰~", "舒展一下翅膀！"],
    "companion_work": ["开启陪你工作模式！"],
    "rest": ["进入安静休息模式~"],
    "auto": ["恢复自由漫步模式~"],
}


class PetStateMachine:
    """Drives animation frame progression and mode-aware state transitions."""

    def __init__(self, anim_cfg: dict[str, Any]) -> None:
        self.states_cfg: dict[str, dict[str, Any]] = anim_cfg["states"]
        self.current_state = "idle"
        self.frame_idx = 0
        self.frame_elapsed = 0.0
        self.loops_remaining = 2
        self.behavior_mode = "auto"  # "auto" | "companion_work" | "rest" | "manual"
        self.manual_state = "idle"
        self._locked_until_finish = False

    def set_behavior_mode(self, mode: str, manual_state: str | None = None) -> None:
        self.behavior_mode = mode
        self._locked_until_finish = False
        if mode == "manual" and manual_state:
            self.manual_state = manual_state
            self.enter_state(manual_state, loops=999999)
        elif mode == "companion_work":
            self.enter_state("working", loops=3)
        elif mode == "rest":
            self.enter_state("idle", loops=3)
        else:
            self.enter_state("idle", loops=2)

    def enter_state(
        self,
        state: str,
        loops: int | None = None,
        lock_until_finish: bool = False,
    ) -> None:
        if state not in self.states_cfg:
            state = "idle"
        meta = self.states_cfg[state]
        self.current_state = state
        self.frame_idx = 0
        self.frame_elapsed = 0.0
        self._locked_until_finish = lock_until_finish
        if loops is not None:
            self.loops_remaining = loops
        else:
            self.loops_remaining = random.randint(meta["min_loops"], meta["max_loops"])

    @property
    def speed_x(self) -> float:
        return float(self.states_cfg[self.current_state]["speed_x"])

    @property
    def fps(self) -> float:
        return float(self.states_cfg[self.current_state]["fps"])

    def update(self, dt: float, num_frames: int) -> None:
        """Advance animation timer and perform transitions when loops complete."""
        frame_duration = 1.0 / max(1.0, self.fps)
        self.frame_elapsed += dt
        while self.frame_elapsed >= frame_duration:
            self.frame_elapsed -= frame_duration
            self.frame_idx += 1
            if self.frame_idx >= num_frames:
                self.frame_idx = 0
                self.loops_remaining -= 1
                if self.loops_remaining <= 0:
                    self._on_loops_finished()
                    # Re-evaluate frame count safety on caller's next render
                    break

    def _on_loops_finished(self) -> None:
        if self._locked_until_finish:
            self._locked_until_finish = False
            if self.behavior_mode == "manual":
                self.enter_state(self.manual_state, loops=999999)
                return

        if self.behavior_mode == "manual":
            self.enter_state(self.manual_state, loops=999999)
            return

        if self.behavior_mode == "companion_work":
            nxt = random.choices(
                ["working", "idle", "idle_random_2", "waiting"],
                weights=[65, 20, 10, 5],
                k=1,
            )[0]
            self.enter_state(nxt)
            return

        if self.behavior_mode == "rest":
            nxt = random.choices(
                ["idle", "idle_random_1", "idle_random_2"],
                weights=[55, 28, 17],
                k=1,
            )[0]
            self.enter_state(nxt)
            return

        # Auto mode: avoid repeating special walks back-to-back indefinitely
        if self.current_state in ("running_left", "running_right"):
            self.enter_state("idle")
            return

        candidates = [
            name for name, meta in self.states_cfg.items() if meta.get("weight", 0) > 0
        ]
        weights = [self.states_cfg[name]["weight"] for name in candidates]
        nxt = random.choices(candidates, weights=weights, k=1)[0]
        self.enter_state(nxt)

    @staticmethod
    def pick_bubble(key: str) -> str | None:
        lines = BUBBLE_TEXTS.get(key)
        return random.choice(lines) if lines else None

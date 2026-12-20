"""Configuration and persistent user settings."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


@dataclass
class UserSettings:
    """Persisted user preferences for the desktop pet."""

    scale: float = 0.85
    behavior_mode: str = "auto"  # "auto" | "companion_work" | "rest" | "manual"
    manual_state: str = "idle"
    topmost: bool = True
    click_through: bool = False
    gravity_enabled: bool = True
    bubbles_enabled: bool = True
    visible: bool = True
    last_x: int | None = None
    last_y: int | None = None

    @classmethod
    def load(cls, path: Path) -> "UserSettings":
        """Load settings from JSON, falling back to defaults on missing/invalid file."""
        if not path.exists():
            return cls()
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            valid_fields = {f for f in cls.__dataclass_fields__}
            filtered = {k: v for k, v in data.items() if k in valid_fields}
            return cls(**filtered)
        except Exception:
            return cls()

    def save(self, path: Path) -> None:
        """Persist current settings to JSON."""
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(asdict(self), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )


def load_animations_config(path: Path) -> dict[str, Any]:
    """Load data-driven animation & state definitions."""
    return json.loads(path.read_text(encoding="utf-8"))

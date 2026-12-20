"""Sprite frame loading, scaling, and premultiplied BGRA bitmap caching."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any
import numpy as np
from PIL import Image


@dataclass(frozen=True)
class PremultipliedFrame:
    """Top-down 32-bit premultiplied BGRA pixel buffer ready for Win32 DIB."""

    width: int
    height: int
    bgra: bytes


def rgba_image_to_premultiplied_bgra(im: Image.Image) -> PremultipliedFrame:
    """Convert an RGBA PIL Image to top-down premultiplied BGRA bytes."""
    rgba = np.array(im.convert("RGBA"), dtype=np.uint16)
    alpha = rgba[:, :, 3:4]
    # Premultiply RGB by alpha (integer division by 255 with rounding)
    rgb_pre = (rgba[:, :, :3] * alpha + 127) // 255
    bgra = np.empty((rgba.shape[0], rgba.shape[1], 4), dtype=np.uint8)
    bgra[:, :, 0] = rgb_pre[:, :, 2]  # B
    bgra[:, :, 1] = rgb_pre[:, :, 1]  # G
    bgra[:, :, 2] = rgb_pre[:, :, 0]  # R
    bgra[:, :, 3] = rgba[:, :, 3].astype(np.uint8)  # A
    return PremultipliedFrame(
        width=im.width,
        height=im.height,
        bgra=bgra.tobytes(),
    )


class SpriteAssetBank:
    """Manages loaded animation sequences and scale-specific BGRA caches."""

    def __init__(self, app_dir: Path, anim_cfg: dict[str, Any], scale: float = 0.85) -> None:
        self.app_dir = app_dir
        self.anim_cfg = anim_cfg
        self._raw_frames: dict[str, list[Image.Image]] = {}
        self._scaled_cache: dict[str, list[PremultipliedFrame]] = {}
        self.scale = scale
        self._load_raw_frames()
        self.rebuild_scale(scale)

    def _load_raw_frames(self) -> None:
        for state_name, meta in self.anim_cfg["states"].items():
            frame_dir = self.app_dir / meta["frame_dir"]
            files = sorted(frame_dir.glob("*.png"))
            if not files:
                raise FileNotFoundError(f"No PNG frames found in {frame_dir}")
            self._raw_frames[state_name] = [Image.open(p).convert("RGBA") for p in files]

    def rebuild_scale(self, scale: float) -> None:
        """Rebuild premultiplied BGRA buffers for the given display scale."""
        self.scale = scale
        self._scaled_cache.clear()
        for state_name, imgs in self._raw_frames.items():
            scaled_list: list[PremultipliedFrame] = []
            for im in imgs:
                if abs(scale - 1.0) > 1e-3:
                    w = max(1, int(round(im.width * scale)))
                    h = max(1, int(round(im.height * scale)))
                    resized = im.resize((w, h), Image.Resampling.LANCZOS)
                else:
                    resized = im
                scaled_list.append(rgba_image_to_premultiplied_bgra(resized))
            self._scaled_cache[state_name] = scaled_list

    def get_frames(self, state_name: str) -> list[PremultipliedFrame]:
        """Return premultiplied frames for a state."""
        return self._scaled_cache[state_name]

    @property
    def frame_size(self) -> tuple[int, int]:
        """Current pixel dimensions of one normalized sprite frame."""
        sample = self._scaled_cache["idle"][0]
        return sample.width, sample.height


def ensure_tray_icon(app_dir: Path) -> Path:
    """Create a multi-size .ico file from the chick idle frame if missing."""
    ico_path = app_dir / "config" / "chick.ico"
    if ico_path.exists():
        return ico_path
    src = app_dir / "frames" / "idle" / "frame_01.png"
    im = Image.open(src).convert("RGBA")
    bbox = im.getbbox()
    if bbox:
        im = im.crop(bbox)
    side = max(im.width, im.height)
    square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    square.paste(im, ((side - im.width) // 2, (side - im.height) // 2), im)
    ico_path.parent.mkdir(parents=True, exist_ok=True)
    square.save(ico_path, format="ICO", sizes=[(16, 16), (32, 32), (48, 48), (64, 64)])
    return ico_path

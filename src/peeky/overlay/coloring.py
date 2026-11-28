"""Attach good/warn/bad levels to overlay text (M8.4 painting). No Qt.

``overlay_text`` leaves every level as ``None``. The window calls ``apply_levels``
from ``_current_text`` and keeps the returned dict so hysteresis survives the
next tick. ``Level.NEUTRAL`` and a shown "—" are stored as ``None`` (drawn later
in the label colour). The dict itself holds only real levels.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace

from peeky.overlay.text import MISSING, OverlayRow, OverlayText
from peeky.overlay.thresholds import (
    Level,
    cpu_temperature_level,
    fps_level,
    gpu_temperature_level,
    low_level,
    stutter_level,
)
from peeky.settings import OverlayStyle


def apply_levels(
    text: OverlayText,
    *,
    fps: float | None,
    low: float | None,
    stutters_per_minute: float | None,
    gpu_temp_c: float | None,
    cpu_temp_c: float | None,
    style: OverlayStyle,
    gpu_bad_c: float,
    cpu_bad_c: float,
    previous: Mapping[str, Level],
    refresh_hz: float = 60,
) -> tuple[OverlayText, dict[str, Level]]:
    """Colour fps, 1%-low, stutter, GPU temperature and CPU temperature.

    ``refresh_hz`` is the monitor rate for the FPS threshold. It defaults to 60
    and this function does not read the monitor. 0,1%-low, limit, latency, VRAM,
    RAM and the GPU name stay uncoloured. ``previous`` is the last dict this
    function returned.
    """
    kept: dict[str, Level] = {}

    def store(key: str, level: Level, shown: str) -> Level | None:
        if shown == MISSING or level is Level.NEUTRAL:
            return None
        kept[key] = level
        return level

    def raw(key: str) -> Level | None:
        prior = previous.get(key)
        if key == "low_1":
            return low_level(low, fps, style, prior)
        if key == "stutter":
            return stutter_level(stutters_per_minute, style, prior)
        if key in {"gpu", "gpu_temp"}:
            return gpu_temperature_level(gpu_temp_c, style, gpu_bad_c, prior)
        if key == "cpu":
            return cpu_temperature_level(cpu_temp_c, style, cpu_bad_c, prior)
        return None

    def color_row(row: OverlayRow) -> OverlayRow:
        if row.value == MISSING:
            return row if row.level is None else replace(row, level=None)
        level = raw(row.key)
        if level is None:
            return row
        stored = store(row.key, level, row.value)
        if stored == row.level:
            return row
        return replace(row, level=stored)

    if text.fps == MISSING:
        fps_stored = None
    else:
        fps_stored = store(
            "fps", fps_level(fps, style, previous.get("fps"), refresh_hz=refresh_hz), text.fps
        )
    colored = replace(
        text,
        fps_level=fps_stored,
        frame_rows=tuple(color_row(row) for row in text.frame_rows),
        rows=tuple(color_row(row) for row in text.rows),
        gpu_temp=color_row(text.gpu_temp),
    )
    return colored, kept

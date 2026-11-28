"""Colour levels for overlay numbers (M8.4). No Qt.

Each function maps one measured value to :class:`Level`. ``None``, NaN and
±infinity are :attr:`Level.NEUTRAL`; a measured 0 stays 0. ``color_target`` is
stored on the style and is not read here — painting decides what to colour.

The worse level includes its boundary. A better level than ``previous`` is
accepted one band at a time, and only once the value is strictly past that
boundary by the margin: 3 % (``boundary * 1.03`` or ``* 0.97``), or 2 °C for
temperature. A value within 1e-9 of that cut has not crossed it. FPS uses a
fixed 60 Hz until M9.1; pass ``refresh_hz`` in, this module does not read the
monitor. Red GPU and CPU limits are arguments, the same fields as the M7.1 hint.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import StrEnum

from peeky.settings.style import OverlayStyle

# 3 % of the boundary. Higher-is-better clears above boundary * 1.03.
_RELATIVE_MARGIN = 0.03
_CELSIUS_MARGIN = 2.0
# Equal to the cut, within this absolute tolerance, does not count as cleared.
_CLEAR_EPS = 1e-9


class Level(StrEnum):
    """How a measured value should be coloured. Painting reads this later."""

    NEUTRAL = "neutral"  # "—" and disabled coloring; drawn later in the label color
    GOOD = "good"
    WARN = "warn"
    BAD = "bad"


_SEVERITY = {Level.GOOD: 0, Level.WARN: 1, Level.BAD: 2}


@dataclass(frozen=True, slots=True)
class _Limits:
    """Enabled boundaries. ``None`` means that band is off."""

    bad: float | None
    warn: float | None
    higher_is_better: bool
    celsius_margin: bool = False


def _missing(value: float | None) -> bool:
    return value is None or not math.isfinite(value)


def _raw(value: float, limits: _Limits) -> Level:
    """Worst enabled band first. The boundary itself belongs to the worse level."""
    if limits.higher_is_better:
        if limits.bad is not None and value <= limits.bad:
            return Level.BAD
        if limits.warn is not None and value <= limits.warn:
            return Level.WARN
    else:
        if limits.bad is not None and value >= limits.bad:
            return Level.BAD
        if limits.warn is not None and value >= limits.warn:
            return Level.WARN
    if limits.bad is None and limits.warn is None:
        return Level.NEUTRAL
    return Level.GOOD


def _cleared(value: float, boundary: float, limits: _Limits) -> bool:
    """True when ``value`` is strictly on the better side of ``boundary``."""
    if limits.celsius_margin:
        cut = boundary - _CELSIUS_MARGIN
        return cut - value > _CLEAR_EPS
    if limits.higher_is_better:
        cut = boundary * (1.0 + _RELATIVE_MARGIN)
        return value - cut > _CLEAR_EPS
    cut = boundary * (1.0 - _RELATIVE_MARGIN)
    return cut - value > _CLEAR_EPS


def _bands(limits: _Limits) -> tuple[Level, ...]:
    """Worst first. Good exists only while at least one limit is enabled."""
    bands: list[Level] = []
    if limits.bad is not None:
        bands.append(Level.BAD)
    if limits.warn is not None:
        bands.append(Level.WARN)
    if bands:
        bands.append(Level.GOOD)
    return tuple(bands)


def _boundary(level: Level, limits: _Limits) -> float | None:
    if level is Level.BAD:
        return limits.bad
    if level is Level.WARN:
        return limits.warn
    return None


def _apply(value: float, raw: Level, previous: Level | None, limits: _Limits) -> Level:
    """Replace ``previous`` at once when the raw level is worse or equal.

    A better raw level steps one band at a time. The jump stops on the first
    band whose own boundary is not strictly cleared, so a value cannot skip a
    band it has not passed.
    """
    if previous is None or previous is Level.NEUTRAL or raw is Level.NEUTRAL:
        return raw
    if _SEVERITY[raw] >= _SEVERITY[previous]:
        return raw
    bands = _bands(limits)
    if previous not in bands:
        return raw
    current = previous
    while _SEVERITY[raw] < _SEVERITY[current]:
        boundary = _boundary(current, limits)
        if boundary is None or not _cleared(value, boundary, limits):
            return current
        index = bands.index(current)
        if index + 1 >= len(bands):
            return current
        current = bands[index + 1]
    return current


def _classify(value: float, limits: _Limits, previous: Level | None) -> Level:
    return _apply(value, _raw(value, limits), previous, limits)


def fps_level(
    fps: float | None,
    style: OverlayStyle,
    previous: Level | None = None,
    *,
    refresh_hz: float = 60,
) -> Level:
    """FPS colour. Higher is better. Relative mode moves only the warn boundary."""
    if _missing(fps):
        return Level.NEUTRAL
    warn: float | None = None
    if style.fps_warn_enabled:
        warn = 0.95 * refresh_hz if style.fps_relative_to_hz else float(style.fps_warn)
    limits = _Limits(
        bad=float(style.fps_bad) if style.fps_bad_enabled else None,
        warn=warn,
        higher_is_better=True,
    )
    return _classify(float(fps), limits, previous)


def low_level(
    low: float | None,
    fps: float | None,
    style: OverlayStyle,
    previous: Level | None = None,
) -> Level:
    """1%-low colour from the ratio ``low / fps``. Higher is better."""
    if _missing(low) or _missing(fps) or fps <= 0:
        return Level.NEUTRAL
    ratio = float(low) / float(fps)
    if not math.isfinite(ratio):
        return Level.NEUTRAL
    limits = _Limits(
        bad=float(style.low_bad_ratio) if style.low_bad_enabled else None,
        warn=float(style.low_warn_ratio) if style.low_warn_enabled else None,
        higher_is_better=True,
    )
    return _classify(ratio, limits, previous)


def temperature_level(
    celsius: float | None,
    *,
    warn_c: float,
    bad_c: float,
    warn_enabled: bool,
    bad_enabled: bool,
    previous: Level | None = None,
) -> Level:
    """Temperature colour in °C. Higher is worse. The margin is 2 °C."""
    if _missing(celsius):
        return Level.NEUTRAL
    limits = _Limits(
        bad=float(bad_c) if bad_enabled else None,
        warn=float(warn_c) if warn_enabled else None,
        higher_is_better=False,
        celsius_margin=True,
    )
    return _classify(float(celsius), limits, previous)


def gpu_temperature_level(
    celsius: float | None,
    style: OverlayStyle,
    bad_c: float,
    previous: Level | None = None,
) -> Level:
    """GPU temperature. The yellow limit comes from ``style``, red from ``bad_c``."""
    return temperature_level(
        celsius,
        warn_c=style.gpu_temp_warn_c,
        bad_c=bad_c,
        warn_enabled=style.temp_warn_enabled,
        bad_enabled=style.temp_bad_enabled,
        previous=previous,
    )


def cpu_temperature_level(
    celsius: float | None,
    style: OverlayStyle,
    bad_c: float,
    previous: Level | None = None,
) -> Level:
    """CPU temperature. The yellow limit comes from ``style``, red from ``bad_c``."""
    return temperature_level(
        celsius,
        warn_c=style.cpu_temp_warn_c,
        bad_c=bad_c,
        warn_enabled=style.temp_warn_enabled,
        bad_enabled=style.temp_bad_enabled,
        previous=previous,
    )


def stutter_level(
    per_minute: float | None,
    style: OverlayStyle,
    previous: Level | None = None,
) -> Level:
    """Stutters per minute. Higher is worse. A measured 0 is good."""
    if _missing(per_minute):
        return Level.NEUTRAL
    limits = _Limits(
        bad=float(style.stutter_bad) if style.stutter_bad_enabled else None,
        warn=float(style.stutter_warn) if style.stutter_warn_enabled else None,
        higher_is_better=False,
    )
    return _classify(float(per_minute), limits, previous)


__all__ = [
    "Level",
    "cpu_temperature_level",
    "fps_level",
    "gpu_temperature_level",
    "low_level",
    "stutter_level",
    "temperature_level",
]

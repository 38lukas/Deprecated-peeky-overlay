"""Colour levels for overlay numbers (M8.4). No Qt.

Each function maps one measured value to :class:`Level`. ``None``, NaN and
±infinity are :attr:`Level.NEUTRAL`; a measured 0 stays 0.

The worse level includes its boundary. A better level than ``previous`` is
accepted one band at a time, and only once the value is strictly past that
boundary by the margin: 3 % (``boundary * 1.03`` or ``* 0.97``), or 2 °C for
temperature. A value within 1e-9 of that cut has not crossed it. Red GPU and CPU
limits are arguments.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import StrEnum

# 3 % of the boundary. Higher-is-better clears above boundary * 1.03.
_RELATIVE_MARGIN = 0.03
_CELSIUS_MARGIN = 2.0
# Equal to the cut, within this absolute tolerance, does not count as cleared.
_CLEAR_EPS = 1e-9


class Level(StrEnum):
    """How a measured value should be coloured. Painting reads this later."""

    NEUTRAL = "neutral"  # "—"; drawn later in the label color
    GOOD = "good"
    WARN = "warn"
    BAD = "bad"


@dataclass(frozen=True, slots=True)
class Thresholds:
    """The fixed colour boundaries. The window sets the red GPU and CPU limits."""

    fps_bad: int = 30
    fps_warn: int = 60
    low_bad_ratio: float = 0.50
    low_warn_ratio: float = 0.75
    gpu_temp_warn_c: int = 80
    cpu_temp_warn_c: int = 85
    stutter_warn: int = 3
    stutter_bad: int = 10


_SEVERITY = {Level.GOOD: 0, Level.WARN: 1, Level.BAD: 2}
# Worst first.
_BANDS = (Level.BAD, Level.WARN, Level.GOOD)


@dataclass(frozen=True, slots=True)
class _Limits:
    bad: float
    warn: float
    higher_is_better: bool
    celsius_margin: bool = False


def _missing(value: float | None) -> bool:
    return value is None or not math.isfinite(value)


def _raw(value: float, limits: _Limits) -> Level:
    """Worst band first. The boundary itself belongs to the worse level."""
    if limits.higher_is_better:
        if value <= limits.bad:
            return Level.BAD
        if value <= limits.warn:
            return Level.WARN
    else:
        if value >= limits.bad:
            return Level.BAD
        if value >= limits.warn:
            return Level.WARN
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


def _apply(value: float, raw: Level, previous: Level | None, limits: _Limits) -> Level:
    """Replace ``previous`` at once when the raw level is worse or equal.

    A better raw level steps one band at a time. The jump stops on the first
    band whose own boundary is not strictly cleared, so a value cannot skip a
    band it has not passed.
    """
    if previous is None or previous is Level.NEUTRAL:
        return raw
    if _SEVERITY[raw] >= _SEVERITY[previous]:
        return raw
    current = previous
    while _SEVERITY[raw] < _SEVERITY[current]:
        boundary = limits.bad if current is Level.BAD else limits.warn
        if not _cleared(value, boundary, limits):
            return current
        current = _BANDS[_BANDS.index(current) + 1]
    return current


def _classify(value: float, limits: _Limits, previous: Level | None) -> Level:
    return _apply(value, _raw(value, limits), previous, limits)


def fps_level(
    fps: float | None,
    thresholds: Thresholds,
    previous: Level | None = None,
) -> Level:
    """FPS colour. Higher is better."""
    if _missing(fps):
        return Level.NEUTRAL
    limits = _Limits(
        bad=float(thresholds.fps_bad), warn=float(thresholds.fps_warn), higher_is_better=True
    )
    return _classify(float(fps), limits, previous)


def low_level(
    low: float | None,
    fps: float | None,
    thresholds: Thresholds,
    previous: Level | None = None,
) -> Level:
    """1%-low colour from the ratio ``low / fps``. Higher is better."""
    if _missing(low) or _missing(fps) or fps <= 0:
        return Level.NEUTRAL
    ratio = float(low) / float(fps)
    if not math.isfinite(ratio):
        return Level.NEUTRAL
    limits = _Limits(
        bad=float(thresholds.low_bad_ratio),
        warn=float(thresholds.low_warn_ratio),
        higher_is_better=True,
    )
    return _classify(ratio, limits, previous)


def temperature_level(
    celsius: float | None,
    *,
    warn_c: float,
    bad_c: float,
    previous: Level | None = None,
) -> Level:
    """Temperature colour in °C. Higher is worse. The margin is 2 °C."""
    if _missing(celsius):
        return Level.NEUTRAL
    limits = _Limits(
        bad=float(bad_c),
        warn=float(warn_c),
        higher_is_better=False,
        celsius_margin=True,
    )
    return _classify(float(celsius), limits, previous)


def gpu_temperature_level(
    celsius: float | None,
    thresholds: Thresholds,
    bad_c: float,
    previous: Level | None = None,
) -> Level:
    """GPU temperature. The yellow limit comes from ``thresholds``, red from ``bad_c``."""
    return temperature_level(
        celsius, warn_c=thresholds.gpu_temp_warn_c, bad_c=bad_c, previous=previous
    )


def cpu_temperature_level(
    celsius: float | None,
    thresholds: Thresholds,
    bad_c: float,
    previous: Level | None = None,
) -> Level:
    """CPU temperature. The yellow limit comes from ``thresholds``, red from ``bad_c``."""
    return temperature_level(
        celsius, warn_c=thresholds.cpu_temp_warn_c, bad_c=bad_c, previous=previous
    )


def stutter_level(
    per_minute: float | None,
    thresholds: Thresholds,
    previous: Level | None = None,
) -> Level:
    """Stutters per minute. Higher is worse. A measured 0 is good."""
    if _missing(per_minute):
        return Level.NEUTRAL
    limits = _Limits(
        bad=float(thresholds.stutter_bad),
        warn=float(thresholds.stutter_warn),
        higher_is_better=False,
    )
    return _classify(float(per_minute), limits, previous)


__all__ = [
    "Level",
    "Thresholds",
    "cpu_temperature_level",
    "fps_level",
    "gpu_temperature_level",
    "low_level",
    "stutter_level",
    "temperature_level",
]

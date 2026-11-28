"""When a hint is true (M7.1). Pure: no Qt, no processes, no Windows.

VSync (``metrics.detect_vsync``), "overlay probably invisible" (exclusive fullscreen,
``metrics.likely_exclusive_fullscreen``) and a lost PresentMon stream
(``CaptureStatus.presentmon_lost``) are decided elsewhere; ``HintSample`` carries them
as plain flags (M9.3, M9.4).
"""

from __future__ import annotations

import math

# 1%-low strictly under half the minute average. Exactly half does not fire.
LOW_RATIO_NUMERATOR = 2

# GPU load must be over this. 90 itself does not count.
THROTTLE_LOAD_PERCENT = 90.0
# GPU clock strictly under 90 % of the session maximum. Exactly 90 % does not count.
# Compared as ``clock * 10 < maximum * 9`` so the boundary is exact in integers.


def low_triggered(
    one_percent_low: float | None,
    minute_fps: float | None,
    live_fps: float | None,
) -> bool:
    """``True`` when the 1%-low is under half the last-minute FPS.

    Both numbers have to be present. ``live_fps is None`` (no frame for over a second)
    does not fire, even when the other two numbers are still sitting there.
    """
    if live_fps is None or one_percent_low is None or minute_fps is None:
        return False
    if not _finite(live_fps) or not _finite(one_percent_low) or not _finite(minute_fps):
        return False
    return one_percent_low * LOW_RATIO_NUMERATOR < minute_fps


def temperature_hit(
    gpu_c: float | None,
    cpu_c: float | None,
    gpu_limit_c: float,
    cpu_limit_c: float,
) -> tuple[str, float] | None:
    """``("gpu"|"cpu", degrees)`` when a temperature is at or over its limit.

    A missing value does not count. When both are hot, the GPU wins: the text names it.
    The caller passes ``None`` for a snapshot older than 3 s.
    """
    if _at_limit(gpu_c, gpu_limit_c):
        assert gpu_c is not None
        return ("gpu", gpu_c)
    if _at_limit(cpu_c, cpu_limit_c):
        assert cpu_c is not None
        return ("cpu", cpu_c)
    return None


class ThrottleTracker:
    """Highest finite GPU clock since the current target, and whether it is throttling.

    Throttling needs all three at once: GPU load over 90 %, GPU temperature at or over
    the limit, and the clock under 90 % of the maximum. The reading that sets a new
    maximum does not trigger. The maximum resets when the target name changes,
    including to ``None``.
    """

    def __init__(self) -> None:
        self._target: str | None = None
        self._max: float | None = None

    @property
    def max_mhz(self) -> float | None:
        return self._max

    def set_target(self, name: str | None) -> None:
        if name != self._target:
            self._target = name
            self._max = None

    def triggered(
        self,
        load_percent: float | None,
        temp_c: float | None,
        clock_mhz: float | None,
        temp_limit_c: float,
    ) -> bool:
        if self._target is None:
            return False
        clock = clock_mhz if _finite(clock_mhz) else None
        if clock is None:
            return False
        if self._max is None or clock > self._max:
            self._max = clock
            return False
        if load_percent is None or not math.isfinite(load_percent):
            return False
        if load_percent <= THROTTLE_LOAD_PERCENT:
            return False
        if temp_c is None or not math.isfinite(temp_c) or temp_c < temp_limit_c:
            return False
        return clock * 10 < self._max * 9


def _finite(value: float | None) -> bool:
    return value is not None and math.isfinite(value)


def _at_limit(value: float | None, limit: float) -> bool:
    return value is not None and math.isfinite(value) and value >= limit

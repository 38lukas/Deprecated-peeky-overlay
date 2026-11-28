"""Deterministic preview data for the appearance tab (M8.7). No Qt.

``sample_frame`` is a pure function of time: the same ``t_s`` always returns the
same frame. FPS is a sine around 100 and stays between 40 and 160. About every
four seconds the frame that contains that mark is a stutter (over 50 ms); the
other points stay at ``1000 / fps``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

_HISTORY = 60
_STUTTER_PERIOD_S = 4.0
_STUTTER_MS = 80.0


@dataclass(frozen=True, slots=True)
class SampleFrame:
    process: str
    fps: float
    one_percent_low: float
    stutters_per_minute: int
    gpu_temp_c: float
    cpu_load_percent: float
    frametimes_ms: tuple[float, ...]
    stutters: tuple[bool, ...]


def sample_frame(t_s: float) -> SampleFrame:
    """One preview frame at ``t_s`` seconds. No clock and no ``random``."""
    fps = 100.0 + 50.0 * math.sin(t_s)
    frame_s = 1.0 / fps
    nominal_ms = 1000.0 / fps
    frametimes: list[float] = []
    flags: list[bool] = []
    # Newest frame ends at t_s. A stutter is the frame whose interval contains a
    # multiple of four seconds, so the spike is in the 60-frame window only then.
    for index in range(_HISTORY):
        end = t_s - (_HISTORY - 1 - index) * frame_s
        if _interval_has_mark(end - frame_s, end, _STUTTER_PERIOD_S):
            frametimes.append(_STUTTER_MS)
            flags.append(True)
        else:
            frametimes.append(nominal_ms)
            flags.append(False)
    return SampleFrame(
        process="Vorschau.exe",
        fps=fps,
        one_percent_low=fps * 0.8,
        stutters_per_minute=15,
        gpu_temp_c=70.0 + 2.0 * math.sin(t_s / 3),
        cpu_load_percent=40.0 + 6.0 * math.sin(t_s / 5),
        frametimes_ms=tuple(frametimes),
        stutters=tuple(flags),
    )


def _interval_has_mark(start: float, end: float, period: float) -> bool:
    """True when ``(start, end]`` contains a multiple of ``period``."""
    mark = (math.floor(start / period) + 1) * period
    return mark <= end

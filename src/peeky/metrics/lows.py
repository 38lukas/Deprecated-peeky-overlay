"""1%- and 0.1%-low FPS from frametimes (M3.1).

A low is the FPS of the slowest frames: take the slowest ``ceil(n × fraction)`` frames
(at least one), average their frametimes and convert to FPS. With too few frames the
value is ``None`` (shown as "—"), never a made-up number.
"""

from __future__ import annotations

import heapq
import math
from collections.abc import Sequence

ONE_PERCENT_WINDOW = 1000
ONE_PERCENT_MIN_FRAMES = 100
POINT_ONE_PERCENT_WINDOW = 10_000
POINT_ONE_PERCENT_MIN_FRAMES = 1000

# n × fraction is not exact in binary floating point (e.g. 1000 × 0.001 may land a hair
# above 1), so ceil() gets a small tolerance; otherwise 1 frame could become 2.
_CEIL_TOLERANCE = 1e-9


def _valid(frametimes_ms: Sequence[float]) -> list[float]:
    return [ft for ft in frametimes_ms if ft > 0 and math.isfinite(ft)]


def low_fps(frametimes_ms: Sequence[float], fraction: float, min_frames: int = 100) -> float | None:
    """FPS of the slowest ``fraction`` of the frames.

    Frametimes ≤ 0, NaN or infinite are ignored. With fewer than ``min_frames`` valid
    frametimes the result is ``None``. Otherwise the slowest ``max(1, ceil(n × fraction))``
    frames are averaged and the result is ``1000 / mean``.
    """
    valid = _valid(frametimes_ms)
    n = len(valid)
    if n == 0 or n < min_frames:
        return None
    k = max(1, math.ceil(n * fraction - _CEIL_TOLERANCE))
    slowest = heapq.nlargest(k, valid)
    return 1000.0 * k / sum(slowest)


def one_percent_low(frametimes_ms: Sequence[float]) -> float | None:
    """1%-low over the newest 1000 frames; ``None`` below 100 valid frames."""
    return low_fps(frametimes_ms[-ONE_PERCENT_WINDOW:], 0.01, ONE_PERCENT_MIN_FRAMES)


def point_one_percent_low(frametimes_ms: Sequence[float]) -> float | None:
    """0.1%-low over the newest 10 000 frames; ``None`` below 1000 valid frames."""
    return low_fps(frametimes_ms[-POINT_ONE_PERCENT_WINDOW:], 0.001, POINT_ONE_PERCENT_MIN_FRAMES)


def cap_to_fps(low: float | None, fps: float | None) -> float | None:
    """A low as shown: at most the current FPS.

    Below ~10 FPS the last second holds fewer frames than the slowest 1 % of the last
    1000, so the 1%-low can come out above the FPS. The overlay never shows that.
    ``None`` stays ``None``; without FPS the low is returned unchanged.
    """
    if low is None or fps is None:
        return low
    return min(low, fps)

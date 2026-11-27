"""PC latency for the overlay (M3.5).

The newest single value jumps from frame to frame; the median over the frames of the
last second is calm and still follows real changes quickly.
"""

from __future__ import annotations

import math
import statistics
from collections.abc import Sequence


def _is_valid(value: float | None) -> bool:
    return value is not None and value > 0 and math.isfinite(value)


def pc_latency_ms(
    latencies_ms: Sequence[float | None],
    frametimes_ms: Sequence[float],
    window_ms: float = 1000.0,
) -> float | None:
    """Median PC latency of the frames of the last second.

    ``latencies_ms`` and ``frametimes_ms`` belong together index by index (oldest
    first). The window is chosen like ``fps_last_second``: walk back from the newest
    frame and add frametimes until ``window_ms`` is reached (the crossing frame counts).
    Frames with an unusable frametime are skipped. Missing (``None``), ≤ 0, NaN or
    infinite latencies are ignored; none left → ``None``.
    """
    if len(latencies_ms) != len(frametimes_ms):
        raise ValueError("latencies and frametimes must have the same length")
    total = 0.0
    valid: list[float] = []
    for latency, frametime in zip(reversed(latencies_ms), reversed(frametimes_ms), strict=True):
        if not (frametime > 0 and math.isfinite(frametime)):
            continue
        if _is_valid(latency):
            assert latency is not None
            valid.append(latency)
        total += frametime
        if total >= window_ms:
            break
    if not valid:
        return None
    return statistics.median(valid)

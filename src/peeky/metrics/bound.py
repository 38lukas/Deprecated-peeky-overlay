"""CPU or GPU limit from GPU-Busy (M3.3).

If the GPU is busy for almost the whole frametime, the GPU is the limit; if it idles
for a good part of it, the CPU (or the game's own pacing) is. The German texts for the
overlay live in ``overlay/text.py``.
"""

from __future__ import annotations

import math
import statistics
from collections.abc import Sequence
from enum import Enum

GPU_BOUND_RATIO = 0.90
CPU_BOUND_RATIO = 0.75
WINDOW_MS = 1000.0


class BoundState(Enum):
    GPU = "gpu"
    CPU = "cpu"
    BALANCED = "balanced"


def bound_state(
    frametimes_ms: Sequence[float],
    gpu_busy_ms: Sequence[float | None],
    window_ms: float = WINDOW_MS,
) -> BoundState | None:
    """Limit state over the newest second.

    ``frametimes_ms`` and ``gpu_busy_ms`` are parallel (same length, oldest first);
    GPU-Busy entries may be ``None``. The window is the newest valid frames whose
    frametimes together reach ``window_ms``, as in ``fps_last_second``. The median of
    GPU-Busy ÷ frametime over the frames with a valid GPU-Busy (finite, > 0) decides:
    ≥ 0.90 → GPU, ≤ 0.75 → CPU, else BALANCED. No valid GPU-Busy in the window →
    ``None``. A GPU-Busy of 0 counts as missing, so it never fakes a CPU limit.
    """
    if len(frametimes_ms) != len(gpu_busy_ms):
        raise ValueError("frametimes_ms and gpu_busy_ms must have the same length")
    ratios: list[float] = []
    total = 0.0
    for frametime, busy in zip(reversed(frametimes_ms), reversed(gpu_busy_ms), strict=True):
        if not (frametime > 0 and math.isfinite(frametime)):
            continue
        if busy is not None and busy > 0 and math.isfinite(busy):
            ratios.append(busy / frametime)
        total += frametime
        if total >= window_ms:
            break
    if not ratios:
        return None
    ratio = statistics.median(ratios)
    if ratio >= GPU_BOUND_RATIO:
        return BoundState.GPU
    if ratio <= CPU_BOUND_RATIO:
        return BoundState.CPU
    return BoundState.BALANCED

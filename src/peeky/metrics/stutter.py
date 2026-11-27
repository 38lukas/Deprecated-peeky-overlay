"""Stutter detection (M3.2).

Rule: a frame is a stutter if its frametime is longer than 2 × the median of the
**preceding** 120 valid frametimes **and** longer than 25 ms. The frame itself is not
part of its own median.

Start-up: with fewer than 120 preceding frames the median of the ones available is
used, but only from ``MIN_HISTORY`` (10) frames on; before that no frame is judged a
stutter. Invalid frametimes (≤ 0, NaN, infinite) are never stutters and do not enter
the history.

``stutter_flags``/``stutter_count`` work on a sequence of frametimes. The overlay shows
"stutters of the last minute", which can be longer than the ring holds (10 000 frames
≈ 41 s at 240 FPS), so ``StutterTracker`` counts incrementally from the newest frames
of each UI tick.
"""

from __future__ import annotations

import bisect
import math
from collections import deque
from collections.abc import Sequence

from peeky.metrics.frames import FrameSample

HISTORY_FRAMES = 120
MIN_HISTORY = 10
STUTTER_FACTOR = 2.0
STUTTER_MIN_MS = 25.0
WINDOW_S = 60.0


def _is_valid(frametime: float) -> bool:
    return frametime > 0 and math.isfinite(frametime)


class _RollingMedian:
    """Median of the last ``size`` values without re-sorting on every value.

    A sorted list (``bisect.insort``) plus a deque in arrival order for removal.
    """

    def __init__(self, size: int = HISTORY_FRAMES) -> None:
        self._size = size
        self._order: deque[float] = deque()
        self._sorted: list[float] = []

    def __len__(self) -> int:
        return len(self._order)

    def add(self, value: float) -> None:
        if len(self._order) == self._size:
            oldest = self._order.popleft()
            del self._sorted[bisect.bisect_left(self._sorted, oldest)]
        self._order.append(value)
        bisect.insort(self._sorted, value)

    def median(self) -> float:
        values = self._sorted
        mid = len(values) // 2
        if len(values) % 2:
            return values[mid]
        return (values[mid - 1] + values[mid]) / 2

    def clear(self) -> None:
        self._order.clear()
        self._sorted.clear()


def _judge(history: _RollingMedian, frametime: float) -> bool:
    """Stutter verdict for ``frametime`` against ``history``, then add it to history."""
    if not _is_valid(frametime):
        return False
    stutter = (
        len(history) >= MIN_HISTORY
        and frametime > STUTTER_MIN_MS
        and frametime > STUTTER_FACTOR * history.median()
    )
    history.add(frametime)
    return stutter


def stutter_flags(frametimes_ms: Sequence[float]) -> list[bool]:
    """One flag per frametime (oldest first): ``True`` where the frame is a stutter."""
    history = _RollingMedian()
    return [_judge(history, ft) for ft in frametimes_ms]


def stutter_count(frametimes_ms: Sequence[float]) -> int:
    """Number of stutters in ``frametimes_ms`` (oldest first)."""
    return sum(stutter_flags(frametimes_ms))


class StutterTracker:
    """Counts stutters over the last minute of PresentMon time, incrementally.

    Pure and single-threaded: only the 20-Hz UI timer calls it. Each ``update`` gets
    the newest frames from the ring (oldest first, overlapping with earlier calls is
    fine); only frames newer than the last seen timestamp are processed. If the
    newest timestamp jumps back (PresentMon restarted, new target), the tracker resets
    itself and continues from the frames after the last backwards jump.
    """

    def __init__(self) -> None:
        self._history = _RollingMedian()
        self._stutters: deque[float] = deque()
        self._last_ts: float | None = None

    def reset(self) -> None:
        self._history.clear()
        self._stutters.clear()
        self._last_ts = None

    def update(self, frames: Sequence[FrameSample]) -> None:
        if not frames:
            return
        start = 0
        if self._last_ts is not None and frames[-1].timestamp_s < self._last_ts:
            self.reset()
            # Frames before the last backwards jump belong to the old session.
            for i in range(len(frames) - 1, 0, -1):
                if frames[i].timestamp_s < frames[i - 1].timestamp_s:
                    start = i
                    break
        for frame in frames[start:]:
            ts = frame.timestamp_s
            if not math.isfinite(ts):
                continue
            if self._last_ts is not None and ts <= self._last_ts:
                continue
            self._last_ts = ts
            if _judge(self._history, frame.frametime_ms):
                self._stutters.append(ts)
        self._prune()

    def _prune(self) -> None:
        if self._last_ts is None:
            return
        cutoff = self._last_ts - WINDOW_S
        while self._stutters and self._stutters[0] < cutoff:
            self._stutters.popleft()

    def per_minute(self) -> int:
        """Stutters with timestamp ≥ newest seen timestamp − 60 s (0 before any frame)."""
        self._prune()
        return len(self._stutters)

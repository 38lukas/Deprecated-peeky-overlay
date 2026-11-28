"""VSync detection (M9.3).

Two signs, the first wins:

1. Sync interval: PresentMon's ``SyncInterval`` column. Most of the recent frames that
   report it (``SYNC_FRAMES``) have a value > 0 → the game asks to wait for vertical
   blank.
2. FPS at the refresh rate: over the last ``window_s`` seconds (default 5 s, frames
   must cover at least that long) the average FPS lie within ±``tolerance`` (2 %) of the
   monitor's Hz, and the frametimes scatter little (coefficient of variation ≤
   ``max_variation``, 0.15). This catches drivers forcing VSync while the game presents
   with interval 0. A frame limiter set exactly to the Hz looks the same; Peeky cannot
   tell them apart.

Pure: frames in, ``VsyncState`` out.
"""

from __future__ import annotations

import math
import statistics
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum

from peeky.metrics.fps import is_gap_frame
from peeky.metrics.frames import FrameSample

VSYNC_HINT = "VSync ist an – FPS sind auf die Hz begrenzt"

SYNC_FRAMES = 120
WINDOW_S = 5.0
TOLERANCE = 0.02
MAX_VARIATION = 0.15


class VsyncReason(StrEnum):
    """Why ``detect_vsync`` decided as it did."""

    SYNC_INTERVAL = "sync_interval"  # PresentMon reports a sync interval > 0
    FPS_AT_REFRESH = "fps_at_refresh"  # FPS steadily at the Hz
    NOT_DETECTED = "not_detected"  # enough data, neither sign
    NO_DATA = "no_data"  # too few frames and no sync interval


@dataclass(frozen=True, slots=True)
class VsyncState:
    """Result of ``detect_vsync``. ``on`` is ``True`` for the first two reasons."""

    on: bool
    reason: VsyncReason


def _sync_interval_on(frames: Sequence[FrameSample]) -> bool | None:
    """Majority of the newest ``SYNC_FRAMES`` frames with a sync interval have one > 0.
    ``None`` if no frame reports it."""
    known = [f.sync_interval for f in frames[-SYNC_FRAMES:] if f.sync_interval is not None]
    if not known:
        return None
    return sum(1 for value in known if value > 0) * 2 > len(known)


def _steady_frametimes(frames: Sequence[FrameSample], window_s: float) -> list[float] | None:
    """Valid frametimes of the newest frames until they cover ``window_s``; ``None`` if
    the history is shorter or a pause (gap frame) lies inside the window."""
    wanted_ms = window_s * 1000.0
    picked: list[float] = []
    total = 0.0
    for frame in reversed(frames):
        ms = frame.frametime_ms
        if not math.isfinite(ms) or ms <= 0:
            continue
        if is_gap_frame(ms):
            return None
        picked.append(ms)
        total += ms
        if total >= wanted_ms:
            return picked
    return None


def fps_at_refresh(
    frames: Sequence[FrameSample],
    refresh_hz: float | None,
    window_s: float = WINDOW_S,
    tolerance: float = TOLERANCE,
    max_variation: float = MAX_VARIATION,
) -> bool | None:
    """``True`` if the FPS sat at ``refresh_hz`` for the last ``window_s`` seconds.

    ``None`` if the Hz are unknown or the frames cover less than ``window_s``.
    """
    if refresh_hz is None or not math.isfinite(refresh_hz) or refresh_hz <= 0:
        return None
    frametimes = _steady_frametimes(frames, window_s)
    if frametimes is None or len(frametimes) < 2:
        return None
    mean_ms = statistics.fmean(frametimes)
    fps = 1000.0 / mean_ms
    if abs(fps - refresh_hz) > tolerance * refresh_hz:
        return False
    return statistics.pstdev(frametimes) / mean_ms <= max_variation


def detect_vsync(frames: Sequence[FrameSample], refresh_hz: float | None) -> VsyncState:
    """VSync state from recent frames (oldest first) and the monitor's Hz (may be ``None``)."""
    sync = _sync_interval_on(frames)
    if sync:
        return VsyncState(True, VsyncReason.SYNC_INTERVAL)
    steady = fps_at_refresh(frames, refresh_hz)
    if steady:
        return VsyncState(True, VsyncReason.FPS_AT_REFRESH)
    if sync is None and steady is None:
        return VsyncState(False, VsyncReason.NO_DATA)
    return VsyncState(False, VsyncReason.NOT_DETECTED)

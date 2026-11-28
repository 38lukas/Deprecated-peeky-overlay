"""Frames per second from frametimes (M2.2, minute average M7.1).

FPS come from the frametimes themselves, not from when lines arrive: the PresentMon
pipe delivers lines in bursts, so counting arrivals per second would jump around.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Protocol

NO_FRAMES_AFTER_S = 1.0
# A frame this long is a pause (game minimised, pause menu, target back in front), not a
# slow frame: PresentMon reports the whole pause as its frametime. Same threshold as the
# overlay's "no frames" rule, so anything longer was shown as "—" anyway.
GAP_FRAME_MS = NO_FRAMES_AFTER_S * 1000.0


def is_gap_frame(frametime_ms: float) -> bool:
    """``True`` if the frame ends a pause (frametime > ``GAP_FRAME_MS``).

    Such frames must not enter the frame history: one 30-s "frame" would ruin the lows
    for minutes, count as a stutter and flatten the graph.
    """
    return frametime_ms > GAP_FRAME_MS


def live_fps(
    frametimes_ms: Sequence[float],
    last_frame_at: float | None,
    now: float,
    no_frames_after_s: float = NO_FRAMES_AFTER_S,
) -> float | None:
    """FPS for the overlay: ``None`` (shown as "—", never 0) if no frame arrived for
    ``no_frames_after_s``, e.g. game paused in the background, closed, or no target.

    ``last_frame_at`` and ``now`` come from the same clock (``time.monotonic``).
    """
    if last_frame_at is None or now - last_frame_at > no_frames_after_s:
        return None
    return fps_last_second(frametimes_ms)


class _TimedFrame(Protocol):
    """What ``fps_last_minute`` reads off a frame. ``FrameSample`` satisfies this."""

    timestamp_s: float
    frametime_ms: float


def fps_last_minute(frames: Sequence[_TimedFrame], window_s: float = 60.0) -> float | None:
    """Average FPS over frames whose PresentMon time is within ``window_s`` of the newest.

    A frame counts when ``newest - timestamp_s`` is at most ``window_s`` (the frame exactly
    ``window_s`` ago counts). FPS = count × 1000 / sum of frametimes. Invalid frametimes
    are skipped, the same rule as ``fps_last_second``. A history shorter than the window
    uses the frames that are there. No usable frame → ``None``.
    """
    if not frames:
        return None
    newest = max(frame.timestamp_s for frame in frames)
    cutoff = newest - window_s
    total = 0.0
    count = 0
    for frame in frames:
        if frame.timestamp_s < cutoff:
            continue
        frametime = frame.frametime_ms
        if not (frametime > 0 and math.isfinite(frametime)):
            continue
        total += frametime
        count += 1
    if count == 0:
        return None
    return count * 1000.0 / total


def fps_last_second(frametimes_ms: Sequence[float], window_ms: float = 1000.0) -> float | None:
    """FPS over the newest frames that together cover ``window_ms``.

    Walks backwards from the newest frametime and adds them up until the sum reaches
    ``window_ms`` (the frame that crosses the line counts). FPS = count × 1000 / sum.
    With less than a window of data, the frames available are used. ``frametimes_ms`` is
    oldest first, as ``RingBuffer.latest()`` returns it. No usable frametime → ``None``.
    """
    total = 0.0
    count = 0
    for frametime in reversed(frametimes_ms):
        if not (frametime > 0 and math.isfinite(frametime)):
            continue  # the parser already drops these; never let one poison the result
        total += frametime
        count += 1
        if total >= window_ms:
            break
    if count == 0:
        return None
    return count * 1000.0 / total

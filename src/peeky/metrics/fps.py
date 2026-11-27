"""Frames per second from frametimes (M2.2).

FPS come from the frametimes themselves, not from when lines arrive: the PresentMon
pipe delivers lines in bursts, so counting arrivals per second would jump around.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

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

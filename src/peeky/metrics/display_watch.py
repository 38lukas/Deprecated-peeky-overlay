"""VSync and exclusive fullscreen from the ring, at most once per second (M9.3, M9.4). Pure.

The overlay asks ``DisplayWatch.update`` on every refresh tick, but the ring is only read
and evaluated when ``interval_s`` (1 s) has passed since the last evaluation or the
target changed. ``frames`` is a callable so a skipped tick does not even copy the ring.

``update`` returns the new exclusive-fullscreen guess when it flipped for the current
target, so the caller writes one log line with the present mode (M9.4: heuristic, noted
in the log). "No present mode" keeps the last guess.

``DisplayStatus`` is what the display check (M9.5) and the borderless action read.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from peeky.metrics.frames import FrameSample
from peeky.metrics.present_mode import current_present_mode, is_exclusive_fullscreen_mode
from peeky.metrics.vsync import VsyncState, detect_vsync

DISPLAY_CHECK_S = 1.0


@dataclass(frozen=True, slots=True)
class DisplayStatus:
    """What the overlay knows about the target's display. Missing values are ``None``."""

    target: str | None = None
    hwnd: int | None = None
    monitor: str | None = None  # device name, e.g. ``\\\\.\\DISPLAY1``
    refresh_hz: float | None = None
    fps: float | None = None
    vsync: VsyncState | None = None
    present_mode: str | None = None
    exclusive: bool | None = None  # likely exclusive fullscreen; ``None`` = unknown
    presentmon_lost: bool = False


class DisplayWatch:
    """Latest VSync state, present mode and fullscreen guess of the current target."""

    def __init__(self, interval_s: float = DISPLAY_CHECK_S) -> None:
        self.interval_s = interval_s
        self._target: str | None = None
        self._next_at: float | None = None
        self.vsync: VsyncState | None = None
        self.present_mode: str | None = None
        self.exclusive: bool | None = None
        self.evaluations = 0  # how often the ring was read, for tests

    def update(
        self,
        now: float,
        target: str | None,
        frames: Callable[[], Sequence[FrameSample]],
        refresh_hz: float | None,
    ) -> bool | None:
        """Evaluate when due. Returns the new fullscreen guess if it just changed, else
        ``None``. A new target forgets everything and evaluates on this call."""
        if target != self._target:
            self._target = target
            self._next_at = None
            self.vsync = None
            self.present_mode = None
            self.exclusive = None
        if target is None:
            return None
        if self._next_at is not None and now < self._next_at:
            return None
        self._next_at = now + self.interval_s
        self.evaluations += 1
        data = frames()
        self.vsync = detect_vsync(data, refresh_hz)
        mode = current_present_mode(data)
        if mode is None:
            return None
        before = self.exclusive
        self.present_mode = mode
        self.exclusive = is_exclusive_fullscreen_mode(mode)
        return self.exclusive if self.exclusive != before else None

"""Routes PresentMon rows into the frame ring buffer (M2.6).

``on_row`` runs on the PresentMon reader thread, ``on_foreground`` on the foreground
watcher thread, ``status`` on the UI thread; one lock serialises them. Only frames of
the target process's chosen swap chain reach the ring. A new target or a new swap chain
clears the ring, so FPS never mix two sources; ``CaptureStatus.generation`` counts these
clears so the overlay can reset its own state. Frames that end a pause
(``metrics.is_gap_frame``) still count as "the game presents again" but stay out of the
ring. An optional ``FrameSink`` is offered exactly those frames, and a sink error is
logged and swallowed so the reader thread keeps going.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

from loguru import logger

from peeky.capture.parser import PresentRow
from peeky.capture.target import SwapChainPicker, TargetSelector
from peeky.metrics import FrameSample, RingBuffer, is_gap_frame

# First sink failures get a traceback; after that only the count grows (the pipe must move).
_MAX_LOGGED_SINK_ERRORS = 3


class FrameSink(Protocol):
    """Accepts one frame that was just appended to the ring. Must not block the reader."""

    def offer(self, frame: FrameSample) -> None: ...


if TYPE_CHECKING:  # only the type; importing sensors.system would pull in pywin32
    from peeky.sensors.system import ForegroundProcess


@dataclass(frozen=True, slots=True)
class CaptureStatus:
    """What the overlay needs besides the frames themselves."""

    target_name: str | None  # process name of the target, ``None`` = no target yet
    last_frame_at: float | None  # router clock (monotonic) of the newest accepted frame
    generation: int = 0  # +1 on every ring clear (new target, new swap chain, restart)
    # Window handle of the target, once one of its windows was in the foreground (M4.5).
    target_hwnd: int | None = None
    # PresentMon is missing or gave up after its restart: no frames will come (M7.1).
    presentmon_lost: bool = False


class FrameRouter:
    def __init__(
        self,
        ring: RingBuffer[FrameSample],
        selector: TargetSelector,
        clock: Callable[[], float] = time.monotonic,
        sink: FrameSink | None = None,
    ) -> None:
        self._ring = ring
        self._selector = selector
        self._picker = SwapChainPicker()
        self._clock = clock
        self._sink = sink
        self._sink_errors = 0
        self._lock = threading.Lock()
        self._target_name: str | None = None
        self._last_frame_at: float | None = None
        self._generation = 0
        self._target_hwnd: int | None = None

    def on_foreground(self, process: ForegroundProcess | None) -> None:
        with self._lock:
            if self._selector.on_foreground(process):
                target = self._selector.target
                assert target is not None
                self._switch_target(target.name)
                logger.info("Target process: {} (pid {})", target.name, target.pid)
            # Remember the target's window whenever it is in front; this also works for a
            # pinned target, which ignores the foreground for choosing.
            target = self._selector.target
            if process is not None and process.hwnd and target and target.pid == process.pid:
                self._target_hwnd = process.hwnd

    def on_row(self, row: PresentRow) -> None:
        offered: FrameSample | None = None
        with self._lock:
            accepted, changed = self._selector.accept_row(
                row.application, row.process_id, row.frame.timestamp_s
            )
            if changed:
                self._switch_target(row.application)
                logger.info("Pinned target process: {} (pid {})", row.application, row.process_id)
            if not accepted:
                return
            if self._target_name is None:
                self._target_name = row.application  # foreground name was unreadable
            if self._picker.add(row.swap_chain, row.frame.timestamp_s):
                self._clear_ring()
                logger.info("Swap chain {} (switch or PresentMon restart)", row.swap_chain)
            if row.swap_chain == self._picker.current:
                if not is_gap_frame(row.frame.frametime_ms):
                    self._ring.append(row.frame)
                    offered = row.frame
                self._last_frame_at = self._clock()
        # Outside the lock: a sink must not stall routing or re-enter it.
        if offered is not None:
            self._offer(offered)

    def _offer(self, frame: FrameSample) -> None:
        sink = self._sink
        if sink is None:
            return
        try:
            sink.offer(frame)
        except Exception:  # noqa: BLE001 - a sink bug must not kill the reader thread
            self._sink_errors += 1
            if self._sink_errors <= _MAX_LOGGED_SINK_ERRORS:
                logger.exception("Frame sink failed (#{})", self._sink_errors)

    def set_selector(self, selector: TargetSelector) -> None:
        """Use a new target selector (pinned name changed, M4); clears target and ring."""
        with self._lock:
            self._selector = selector
            self._switch_target(None)

    def status(self) -> CaptureStatus:
        with self._lock:
            return CaptureStatus(
                self._target_name, self._last_frame_at, self._generation, self._target_hwnd
            )

    def _clear_ring(self) -> None:
        self._ring.clear()
        self._generation += 1

    def _switch_target(self, name: str | None) -> None:
        self._clear_ring()
        self._picker.reset()
        self._target_name = name
        self._last_frame_at = None
        self._target_hwnd = None

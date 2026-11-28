"""Frame capture as one unit (M2.6): PresentMon, foreground watcher, router, ring.

``app/main.py`` starts and stops a ``FrameCapture``; the overlay reads ``ring`` and
``status()`` in its 20 Hz timer.
"""

from __future__ import annotations

import os
import threading
from collections.abc import Callable, Sequence
from dataclasses import replace

from loguru import logger

from peeky.capture.presentmon import PresentMonProcess
from peeky.capture.router import CaptureStatus, FrameRouter, FrameSink
from peeky.capture.target import TargetSelector
from peeky.metrics import FrameSample, RingBuffer
from peeky.sensors.system import ForegroundProcess, foreground_process

# Enough for the 0.1 % low over the last 10 000 frames (M3.1).
FRAME_HISTORY = 10_000
FOREGROUND_INTERVAL_S = 0.25


class FrameCapture:
    def __init__(
        self,
        pinned_name: str | None = None,
        command: Sequence[str] | None = None,
        foreground: Callable[[], ForegroundProcess | None] = foreground_process,
        foreground_interval_s: float = FOREGROUND_INTERVAL_S,
        frame_sink: FrameSink | None = None,
    ) -> None:
        """``command`` and ``foreground`` replace PresentMon and Windows in tests.

        ``frame_sink`` receives each frame that is appended to the ring (recording, M5.2).
        """
        self.ring: RingBuffer[FrameSample] = RingBuffer(FRAME_HISTORY)
        pinned_name = _clean_name(pinned_name)
        self._pinned_name = pinned_name
        self._router = FrameRouter(
            self.ring, TargetSelector(os.getpid(), pinned_name), sink=frame_sink
        )
        self._presentmon = PresentMonProcess(self._router.on_row, command=command)
        self._foreground = foreground
        self._interval_s = foreground_interval_s
        self._stop = threading.Event()
        self._watcher: threading.Thread | None = None
        if pinned_name:
            logger.info("Target pinned to process name {}", pinned_name)

    def status(self) -> CaptureStatus:
        """Router status plus ``presentmon_lost`` from the PresentMon supervisor."""
        status = self._router.status()
        if self._presentmon.gave_up:
            return replace(status, presentmon_lost=True)
        return status

    @property
    def pinned_name(self) -> str | None:
        return self._pinned_name

    def set_pinned_name(self, name: str | None) -> None:
        """Pin another process name (``None`` or blank = follow the foreground window).

        Safe while running: the target is dropped and the ring cleared, then the next
        foreground check or PresentMon row picks the new target. Same name (any case) = no-op.
        """
        name = _clean_name(name)
        old = self._pinned_name
        if (name or "").lower() == (old or "").lower():
            return
        self._pinned_name = name
        self._router.set_selector(TargetSelector(os.getpid(), name))
        if name:
            logger.info("Target pinned to process name {}", name)
        else:
            logger.info("Target pin removed; following the foreground window")

    def start(self) -> None:
        """Start the foreground watcher and PresentMon. A missing PresentMon is logged and
        leaves the FPS empty; everything else keeps running."""
        self._stop.clear()
        self._watcher = threading.Thread(target=self._watch, name="peeky-foreground", daemon=True)
        self._watcher.start()
        self._presentmon.start()

    def stop(self) -> None:
        self._stop.set()
        self._presentmon.stop()
        if self._watcher is not None:
            self._watcher.join(2.0)
            self._watcher = None

    def _watch(self) -> None:
        while not self._stop.is_set():
            try:
                self._router.on_foreground(self._foreground())
            except Exception:  # noqa: BLE001 - keep watching; log like other threads
                logger.exception("Foreground check failed")
            self._stop.wait(self._interval_s)


def _clean_name(name: str | None) -> str | None:
    if name is None:
        return None
    return name.strip() or None

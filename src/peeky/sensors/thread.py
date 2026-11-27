"""Sensor thread (M1.4): the only thread that touches .NET objects.

Once per interval it reads psutil and LibreHardwareMonitor and stores one immutable
``SensorSnapshot`` under a lock. The UI only calls ``snapshot()``; it never waits for a
reading. If LibreHardwareMonitor cannot be loaded, its fields stay ``None`` and the
thread keeps delivering the psutil values.
"""

from __future__ import annotations

import dataclasses
import threading
import time
from collections.abc import Callable
from typing import Protocol

from loguru import logger

from peeky.metrics import SensorSnapshot
from peeky.sensors.lhm import LhmSensors, LhmUnavailable, LhmValues
from peeky.sensors.system import PsutilSensors

# Log the first few read errors with a traceback, then only count them.
_MAX_LOGGED_ERRORS = 3


class _Lhm(Protocol):
    def open(self) -> None: ...
    def read(self) -> LhmValues: ...
    def close(self) -> None: ...


class _System(Protocol):
    def cpu_load_percent(self) -> float | None: ...
    def ram_gb(self) -> tuple[float | None, float | None]: ...


def combine(
    cpu_load_percent: float | None,
    ram_gb: tuple[float | None, float | None],
    lhm: LhmValues,
    timestamp: float,
) -> SensorSnapshot:
    """Merge psutil and LHM values into one snapshot."""
    ram_used, ram_total = ram_gb
    return SensorSnapshot(
        cpu_load_percent=cpu_load_percent,
        ram_used_gb=ram_used,
        ram_total_gb=ram_total,
        timestamp=timestamp,
        **dataclasses.asdict(lhm),
    )


class SensorThread:
    """Background thread that keeps the newest ``SensorSnapshot`` ready."""

    def __init__(
        self,
        interval_s: float = 1.0,
        lhm_factory: Callable[[], _Lhm] = LhmSensors,
        system_factory: Callable[[], _System] = PsutilSensors,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._interval_s = interval_s
        self._lhm_factory = lhm_factory
        self._system_factory = system_factory
        self._clock = clock
        self._lock = threading.Lock()
        self._snapshot = SensorSnapshot()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._errors = 0

    @property
    def interval_s(self) -> float:
        return self._interval_s

    def set_interval_s(self, interval_s: float) -> None:
        """Change the reading interval; takes effect after the current wait (M4)."""
        if interval_s <= 0:
            raise ValueError(f"interval must be positive, got {interval_s}")
        self._interval_s = interval_s  # a float assignment is atomic; the thread rereads it

    def snapshot(self) -> SensorSnapshot:
        """Newest snapshot; empty (all ``None``) until the first reading is done."""
        with self._lock:
            return self._snapshot

    def start(self) -> None:
        """Start the thread. Refuses while an old thread is still alive (one LHM thread only)."""
        if self._thread is not None:
            if self._thread.is_alive():
                logger.warning("Sensor thread already running, not starting a second one")
                return
            self._thread = None
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="peeky-sensors", daemon=True)
        self._thread.start()

    def stop(self, timeout_s: float = 5.0) -> None:
        """Ask the thread to finish, close LHM on its own thread, and wait for it."""
        thread = self._thread
        if thread is None:
            return
        self._stop.set()
        thread.join(timeout_s)
        if thread.is_alive():
            # Keep the reference so start() refuses to run a second LHM thread.
            logger.warning("Sensor thread did not stop within {} s", timeout_s)
            return
        logger.info("Sensor thread stopped")
        self._thread = None

    def _run(self) -> None:
        # Anything uncaught here would only reach stderr, which a windowed exe does not have.
        try:
            self._loop()
        except Exception:  # noqa: BLE001
            logger.exception("Sensor thread crashed; sensor values stay empty")

    def _open_lhm(self) -> _Lhm | None:
        try:
            lhm = self._lhm_factory()
            lhm.open()
        except LhmUnavailable as exc:
            logger.warning(
                "LibreHardwareMonitor unavailable, GPU/CPU temperature stay empty: {}", exc
            )
            return None
        except Exception:  # noqa: BLE001
            logger.exception("LibreHardwareMonitor could not be opened")
            return None
        return lhm

    def _loop(self) -> None:
        system = self._system_factory()
        lhm = self._open_lhm()
        try:
            while not self._stop.is_set():
                snapshot = self._read_once(system, lhm)
                with self._lock:
                    self._snapshot = snapshot
                self._stop.wait(self._interval_s)
        finally:
            if lhm is not None:
                lhm.close()

    def _read_once(self, system: _System, lhm: _Lhm | None) -> SensorSnapshot:
        lhm_values = LhmValues()
        if lhm is not None:
            try:
                lhm_values = lhm.read()
            except Exception:  # noqa: BLE001 - .NET errors must not kill the thread
                self._errors += 1
                if self._errors <= _MAX_LOGGED_ERRORS:
                    logger.exception("LibreHardwareMonitor read failed (#{})", self._errors)
        return combine(system.cpu_load_percent(), system.ram_gb(), lhm_values, self._clock())

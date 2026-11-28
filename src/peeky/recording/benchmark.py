"""Benchmark run: countdown, timed recording, summary hold (M5.4).

``benchmark_phase`` is pure. ``BenchmarkDriver`` is the only part that starts and stops
a session. The overlay's refresh timer calls ``tick`` with its own clock; nothing here
creates a timer or imports Qt.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol

from loguru import logger

from peeky.metrics import FrameSample, SensorSnapshot, Summary, summarize
from peeky.recording.database import FrameRow, SensorRow, SessionKind, SessionRecord
from peeky.recording.samples import duration_s, frame_sample, sensor_snapshot

COUNTDOWN_S = 3.0
SUMMARY_HOLD_S = 10.0


class Phase(StrEnum):
    IDLE = "idle"
    COUNTDOWN = "countdown"
    RECORDING = "recording"
    SUMMARY = "summary"


@dataclass(frozen=True, slots=True)
class BenchmarkBanner:
    phase: Phase
    countdown: int | None = None  # 3, 2 or 1
    remaining_s: float | None = None  # recording only
    summary: Summary | None = None


def benchmark_phase(elapsed_s: float, duration_s: float) -> BenchmarkBanner:
    """Return the banner for ``elapsed_s`` seconds after the hotkey. No side effects.

    ``duration_s`` is only the recording length; the 3 s countdown and the 10 s summary
    hold are added here. A negative elapsed counts as 0. ``duration_s`` is used as
    given: limiting it to the settings range is the caller's job.

    Boundaries, with ``end = 3 + duration_s``:

    * ``[0, 1)`` digit 3, ``[1, 2)`` digit 2, ``[2, 3)`` digit 1
    * ``[3, end)`` recording, ``remaining_s = end - elapsed``
    * ``[end, end + 10)`` summary
    * at and after ``end + 10``: idle
    """
    elapsed = max(0.0, elapsed_s)
    record_end = COUNTDOWN_S + duration_s
    summary_end = record_end + SUMMARY_HOLD_S
    if elapsed >= summary_end:
        return BenchmarkBanner(Phase.IDLE)
    if elapsed >= record_end:
        return BenchmarkBanner(Phase.SUMMARY)
    if elapsed >= COUNTDOWN_S:
        return BenchmarkBanner(Phase.RECORDING, remaining_s=record_end - elapsed)
    return BenchmarkBanner(Phase.COUNTDOWN, countdown=int(COUNTDOWN_S) - int(elapsed))


class _Recorder(Protocol):
    @property
    def active(self) -> bool: ...
    def start_recording(self, process_name: str, kind: SessionKind) -> int: ...
    def stop_recording(self) -> SessionRecord | None: ...


class _Sessions(Protocol):
    def frames(self, session_id: int) -> Sequence[FrameRow]: ...
    def sensors(self, session_id: int) -> Sequence[SensorRow]: ...


class BenchmarkDriver:
    """One benchmark at a time. ``press`` starts or clears it; ``tick`` advances it.

    Recording begins on the first tick inside the recording phase and stops on the
    first tick inside the summary phase: one overlay tick after the mathematical
    instant. There is no writer-side timer.
    """

    def __init__(self, recorder: _Recorder, sessions: _Sessions | None = None) -> None:
        self._recorder = recorder
        self._sessions = sessions
        self._origin: float | None = None
        self._duration_s = 0.0
        self._process_name = ""
        self._started_session = False
        self._stopped_session = False
        self._summary: Summary | None = None

    @property
    def running(self) -> bool:
        """True from ``press`` until the run is idle or cancelled."""
        return self._origin is not None

    def press(self, now: float, duration_s: float, process_name: str) -> str:
        """``"started"``, ``"cancelled"`` or ``"ignored"``.

        ``ignored``: a manual recording is active, so nothing changes.
        ``cancelled``: the current run was cleared; its session is stopped if it had started.
        ``started``: a new run begins at ``now``.
        """
        if self._origin is None:
            if self._recorder.active:
                logger.info("Benchmark ignored: a recording is already running")
                return "ignored"
            self._origin = now
            self._duration_s = duration_s
            self._process_name = process_name
            self._started_session = False
            self._stopped_session = False
            self._summary = None
            logger.info("Benchmark started for {} ({:g} s)", process_name, duration_s)
            return "started"
        phase = benchmark_phase(now - self._origin, self._duration_s).phase
        self._stop_if_started()
        self._clear()
        if phase is Phase.SUMMARY:
            logger.info("Benchmark summary dismissed")
        else:
            logger.info("Benchmark cancelled")
        return "cancelled"

    def tick(self, now: float) -> BenchmarkBanner | None:
        """Advance the run to ``now``. ``None`` when idle.

        The transition into recording calls ``start_recording`` once, with the process
        name and ``SessionKind.BENCHMARK``. The transition into the summary calls
        ``stop_recording`` once, loads that session's frames and sensors, and sets
        ``banner.summary`` from ``summarize``. Idle clears the run. A second tick in
        the same phase does not start or stop again.
        """
        origin = self._origin
        if origin is None:
            return None
        banner = benchmark_phase(now - origin, self._duration_s)
        phase = banner.phase
        if phase is Phase.IDLE:
            # A tick that skips the summary must not leave the session open.
            self._stop_if_started()
            self._clear()
            return None
        if phase is Phase.RECORDING and not self._started_session:
            self._recorder.start_recording(self._process_name, SessionKind.BENCHMARK)
            self._started_session = True
        elif phase is Phase.SUMMARY and not self._stopped_session:
            record = self._recorder.stop_recording()
            self._stopped_session = True
            self._summary = self._summarize(record)
        if phase is Phase.SUMMARY:
            return BenchmarkBanner(Phase.SUMMARY, summary=self._summary)
        return banner

    def _stop_if_started(self) -> None:
        """Stop the benchmark session once, and only if this run opened it."""
        if self._started_session and not self._stopped_session:
            self._recorder.stop_recording()
            self._stopped_session = True

    def _summarize(self, record: SessionRecord | None) -> Summary:
        """Summary of ``record``. ``None`` (nothing was recording) is an empty session."""
        if record is None:
            return summarize(())
        sessions = self._sessions
        if sessions is None:
            frames: list[FrameSample] = []
            sensors: list[SensorSnapshot] = []
        else:
            frames = [frame_sample(row) for row in sessions.frames(record.id)]
            sensors = [sensor_snapshot(row) for row in sessions.sensors(record.id)]
        return summarize(frames, sensors, duration_s=duration_s(record))

    def _clear(self) -> None:
        self._origin = None
        self._duration_s = 0.0
        self._process_name = ""
        self._started_session = False
        self._stopped_session = False
        self._summary = None

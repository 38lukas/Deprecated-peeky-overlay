"""Writes one session without blocking the PresentMon reader (M5.2).

``offer`` runs on the reader thread. It enqueues a frame with ``put_nowait`` and returns;
a full queue drops that frame and counts it. Nothing here is logged per frame: that would
stall the pipe. Gap frames are not offered; the router keeps them out of the ring.

The writer thread wakes every ``interval_s``, drains the queue and stores that batch
together with exactly one sensor row. ``stop_recording`` publishes ``queue = None`` first,
so later offers are ignored, then writes whatever remains and finishes the session.
``offer`` never takes the write lock and never calls into SQLite.
"""

from __future__ import annotations

import queue
import threading
import time
from collections.abc import Callable
from datetime import datetime

from loguru import logger

from peeky.metrics import FrameSample, SensorSnapshot
from peeky.recording.database import (
    FrameRow,
    SensorRow,
    SessionDatabase,
    SessionKind,
    SessionRecord,
)

QUEUE_SIZE = 8192
FLUSH_INTERVAL_S = 1.0

_JOIN_TIMEOUT_S = 5.0


def _aware_now() -> datetime:
    return datetime.now().astimezone()


def _offset_ms(delta_s: float) -> int:
    """Whole milliseconds since a session origin, never negative."""
    return max(0, round(delta_s * 1000))


def _drain(pending: queue.Queue[FrameSample]) -> list[FrameSample]:
    frames: list[FrameSample] = []
    while True:
        try:
            frames.append(pending.get_nowait())
        except queue.Empty:
            return frames


class SessionRecorder:
    """One recording at a time: a bounded queue in, batches of rows out.

    Frame ``offset_ms`` is measured from the ``timestamp_s`` of the first frame actually
    written for this session. Sensor ``offset_ms`` is measured from the monotonic clock
    at ``start_recording``. A sensor row is written on every flush, even when every
    sensor value is missing and even when no new frame arrived.
    """

    def __init__(
        self,
        database: SessionDatabase,
        snapshots: Callable[[], SensorSnapshot],
        *,
        interval_s: float = FLUSH_INTERVAL_S,
        clock: Callable[[], float] = time.monotonic,
        now: Callable[[], datetime] = _aware_now,
    ) -> None:
        self._database = database
        self._snapshots = snapshots
        self._interval_s = interval_s
        self._clock = clock
        self._now = now
        self._write_lock = threading.Lock()
        self._drop_lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        # Published by assignment. ``offer`` reads only this and ``put_nowait``.
        self._queue: queue.Queue[FrameSample] | None = None
        self._session_id: int | None = None
        self._origin_s: float | None = None
        self._monotonic_start: float | None = None
        self._dropped = 0
        self._reported_drops = 0

    def offer(self, frame: FrameSample) -> None:
        """Reader thread. Never blocks, never takes the database lock, never raises."""
        try:
            pending = self._queue
            if pending is None:
                return
            pending.put_nowait(frame)
        except queue.Full:
            with self._drop_lock:
                self._dropped += 1
        except Exception:  # noqa: BLE001 - a bug here must not kill the reader thread
            logger.exception("Frame sample was not queued")

    @property
    def active(self) -> bool:
        """True from ``start_recording`` until ``stop_recording`` has finished the session."""
        return self._session_id is not None

    @property
    def dropped(self) -> int:
        """Frames dropped because the queue was full; 0 while no session is open."""
        with self._drop_lock:
            if self._session_id is None:
                return 0
            return self._dropped

    def start_recording(self, process_name: str, kind: SessionKind = SessionKind.RECORDING) -> int:
        """Create a session and begin accepting frames. Returns the session id.

        A second call while one is open logs and returns the current id. A blank
        ``process_name`` is stored as ``"Peeky"``. ``started_at`` is ``now()`` and aware.
        """
        with self._write_lock:
            session_id = self._session_id
            if session_id is not None:
                logger.info(
                    "Recording already running (session {}), not starting another", session_id
                )
                return session_id
            name = process_name.strip() or "Peeky"
            session_id = self._database.create_session(name, kind, self._now())
            self._session_id = session_id
            self._origin_s = None
            self._monotonic_start = self._clock()
            with self._drop_lock:
                self._dropped = 0
                self._reported_drops = 0
            # Publish last, so offer never sees a queue before the session exists.
            self._queue = queue.Queue(maxsize=QUEUE_SIZE)
            logger.info("Recording started: {} ({}, session {})", name, kind.value, session_id)
            return session_id

    def stop_recording(self) -> SessionRecord | None:
        """Stop accepting frames, flush the remainder, finish the session and return it.

        ``None`` when nothing was recording. Returns only after the rows are committed.
        """
        with self._write_lock:
            session_id = self._session_id
            if session_id is None:
                return None
            pending = self._queue
            self._queue = None  # later offers read None and return
            if pending is not None:
                self._write_batch(session_id, pending)
            self._database.finish_session(session_id, self._now())
            record = self._database.get_session(session_id)
            self._session_id = None
            self._origin_s = None
            self._monotonic_start = None
            with self._drop_lock:
                self._dropped = 0
                self._reported_drops = 0
            if record is None:
                raise RuntimeError(f"session {session_id} missing after finish")
            logger.info("Recording stopped (session {}, {} frames)", record.id, record.frame_count)
            return record

    def flush(self) -> None:
        """Drain and write one batch if a session is accepting frames.

        Tests call this directly; the writer thread does too. Safe together with
        ``stop_recording``: both hold the write lock, and stop detaches the queue
        before it drains, so a frame is inserted once.
        """
        with self._write_lock:
            pending = self._queue
            session_id = self._session_id
            if pending is None or session_id is None:
                return
            self._write_batch(session_id, pending)

    def start(self) -> None:
        """Start the writer thread (name ``peeky-recording``, daemon)."""
        if self._thread is not None and self._thread.is_alive():
            logger.warning("Recording thread already running, not starting a second one")
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="peeky-recording", daemon=True)
        self._thread.start()

    def shutdown(self) -> None:
        """Finish a running session, stop the writer thread and close the database.

        Safe to call twice. The database is not closed anywhere else.
        """
        try:
            self.stop_recording()
        finally:
            self._stop.set()
            self._join_writer()
            self._database.close()

    def _join_writer(self) -> None:
        thread = self._thread
        if thread is None:
            return
        thread.join(_JOIN_TIMEOUT_S)
        if thread.is_alive():
            logger.warning("Recording thread did not stop within {} s", _JOIN_TIMEOUT_S)
            return
        self._thread = None

    def _run(self) -> None:
        while not self._stop.wait(self._interval_s):
            try:
                self.flush()
            except Exception:  # noqa: BLE001 - keep writing on the next wake
                logger.exception("Recording flush failed")

    def _write_batch(self, session_id: int, pending: queue.Queue[FrameSample]) -> None:
        """One ``add_samples`` call: every queued frame, plus exactly one sensor row."""
        sensor = self._sensor_row()
        frames = self._frame_rows(_drain(pending))
        self._database.add_samples(session_id, frames, sensor)
        self._warn_new_drops()

    def _frame_rows(self, frames: list[FrameSample]) -> list[FrameRow]:
        origin = self._origin_s
        rows: list[FrameRow] = []
        for frame in frames:
            if origin is None:
                origin = frame.timestamp_s
            rows.append(
                FrameRow(
                    _offset_ms(frame.timestamp_s - origin),
                    frame.frametime_ms,
                    frame.gpu_busy_ms,
                )
            )
        self._origin_s = origin
        return rows

    def _sensor_row(self) -> SensorRow:
        started = self._monotonic_start
        offset_ms = 0 if started is None else _offset_ms(self._clock() - started)
        snapshot = self._snapshots()
        return SensorRow(
            offset_ms=offset_ms,
            cpu_load_percent=snapshot.cpu_load_percent,
            cpu_temp_c=snapshot.cpu_temp_c,
            gpu_name=snapshot.gpu_name,
            gpu_load_percent=snapshot.gpu_load_percent,
            gpu_temp_c=snapshot.gpu_temp_c,
            gpu_clock_mhz=snapshot.gpu_clock_mhz,
            vram_used_gb=snapshot.vram_used_gb,
            vram_total_gb=snapshot.vram_total_gb,
            ram_used_gb=snapshot.ram_used_gb,
            ram_total_gb=snapshot.ram_total_gb,
        )

    def _warn_new_drops(self) -> None:
        """One warning per flush, and only when the drop count grew since the last one."""
        with self._drop_lock:
            fresh = self._dropped - self._reported_drops
            if fresh <= 0:
                return
            self._reported_drops = self._dropped
        logger.warning("Dropped {} frame sample(s) since the previous flush", fresh)

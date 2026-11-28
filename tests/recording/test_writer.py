"""SessionRecorder against a database in tmp_path. No real APPDATA."""

import threading
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from loguru import logger

from peeky.metrics import FrameSample, SensorSnapshot
from peeky.recording import FrameRow, SensorRow, SessionDatabase, SessionKind, SessionRecorder
from peeky.recording.writer import QUEUE_SIZE

STARTED = datetime(2026, 11, 28, 18, 0, tzinfo=UTC)

SNAPSHOT = SensorSnapshot(
    cpu_load_percent=11.0,
    cpu_temp_c=61.5,
    gpu_name="Test GPU",
    gpu_load_percent=77.0,
    gpu_temp_c=72.5,
    gpu_clock_mhz=1900.0,
    vram_used_gb=3.5,
    vram_total_gb=8.0,
    ram_used_gb=12.0,
    ram_total_gb=32.0,
    timestamp=99.0,  # not a SensorRow field; must not be stored
)


class Clock:
    """Mutable stand-in for ``time.monotonic``."""

    def __init__(self, value: float) -> None:
        self.value = value

    def __call__(self) -> float:
        return self.value


def sensor_at(offset_ms: int, snapshot: SensorSnapshot = SNAPSHOT) -> SensorRow:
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


def make(
    tmp_path: Path,
    *,
    snapshots: Callable[[], SensorSnapshot] | None = None,
    clock: Callable[[], float] | None = None,
    interval_s: float = 1.0,
) -> tuple[SessionDatabase, SessionRecorder]:
    database = SessionDatabase(tmp_path / "sessions.db")
    recorder = SessionRecorder(
        database,
        (lambda: SNAPSHOT) if snapshots is None else snapshots,
        clock=clock or (lambda: 0.0),
        now=lambda: STARTED,
        interval_s=interval_s,
    )
    return database, recorder


def test_offer_while_idle_is_ignored_and_flush_writes_nothing(tmp_path: Path) -> None:
    database, recorder = make(tmp_path)
    try:
        assert recorder.active is False
        assert recorder.dropped == 0
        recorder.offer(FrameSample(timestamp_s=1.0, frametime_ms=16.0))
        recorder.flush()
        assert database.list_sessions() == []
        session_id = recorder.start_recording("Game.exe")
        recorder.flush()
        assert database.frames(session_id) == []
    finally:
        recorder.shutdown()


def test_flush_writes_frames_then_a_sensor_only_batch(tmp_path: Path) -> None:
    clock = Clock(10.0)
    database, recorder = make(tmp_path, clock=clock)
    try:
        session_id = recorder.start_recording("Game.exe")
        assert recorder.active is True
        clock.value = 10.5
        recorder.offer(FrameSample(timestamp_s=10.0, frametime_ms=16.0, gpu_busy_ms=15.5))
        recorder.offer(FrameSample(timestamp_s=10.016, frametime_ms=16.0, gpu_busy_ms=None))
        recorder.offer(FrameSample(timestamp_s=10.033, frametime_ms=17.0, gpu_busy_ms=14.0))
        recorder.flush()

        assert len(database.list_sessions()) == 1
        record = database.get_session(session_id)
        assert record is not None
        assert record.process_name == "Game.exe"
        assert record.kind is SessionKind.RECORDING
        assert record.ended_at is None
        assert record.frame_count == 3
        assert database.frames(session_id) == [
            FrameRow(0, 16.0, 15.5),
            FrameRow(16, 16.0, None),
            FrameRow(33, 17.0, 14.0),
        ]
        assert database.sensors(session_id) == [sensor_at(500)]

        clock.value = 12.0
        recorder.flush()
        assert database.frames(session_id) == [
            FrameRow(0, 16.0, 15.5),
            FrameRow(16, 16.0, None),
            FrameRow(33, 17.0, 14.0),
        ]
        assert database.sensors(session_id) == [sensor_at(500), sensor_at(2000)]
        record = database.get_session(session_id)
        assert record is not None
        assert record.frame_count == 3
    finally:
        recorder.shutdown()


def test_flush_writes_a_sensor_row_when_every_value_is_missing(tmp_path: Path) -> None:
    database, recorder = make(tmp_path, snapshots=lambda: SensorSnapshot())
    try:
        session_id = recorder.start_recording("Game.exe")
        recorder.flush()
        assert database.frames(session_id) == []
        assert database.sensors(session_id) == [SensorRow(0)]
    finally:
        recorder.shutdown()


def test_full_queue_drops_the_extra_frame_without_blocking(tmp_path: Path) -> None:
    assert QUEUE_SIZE == 8192
    database, recorder = make(tmp_path)
    messages: list[str] = []
    handler = logger.add(lambda message: messages.append(str(message)), level="WARNING")
    try:
        session_id = recorder.start_recording("Game.exe")
        for index in range(QUEUE_SIZE):
            recorder.offer(FrameSample(timestamp_s=float(index), frametime_ms=16.0))
        done = threading.Event()
        errors: list[BaseException] = []

        def extra() -> None:
            try:
                recorder.offer(FrameSample(timestamp_s=1_000_000.0, frametime_ms=99.0))
            except BaseException as exc:  # noqa: BLE001 - the assertion below reports it
                errors.append(exc)
            finally:
                done.set()

        thread = threading.Thread(target=extra, daemon=True)
        thread.start()
        thread.join(1.0)
        assert not thread.is_alive()
        assert done.is_set()
        assert errors == []
        assert recorder.dropped == 1
        assert not any("Dropped" in message for message in messages)

        recorder.flush()
        assert sum("Dropped" in message for message in messages) == 1
        rows = database.frames(session_id)
        assert len(rows) == QUEUE_SIZE
        assert all(row.frametime_ms == 16.0 for row in rows)

        recorder.flush()
        assert sum("Dropped" in message for message in messages) == 1
        assert len(database.frames(session_id)) == QUEUE_SIZE
        assert recorder.dropped == 1
    finally:
        logger.remove(handler)
        recorder.shutdown()
        assert recorder.dropped == 0
        assert recorder.active is False


def test_stop_flushes_the_remainder_and_a_second_stop_returns_none(tmp_path: Path) -> None:
    database, recorder = make(tmp_path)
    try:
        session_id = recorder.start_recording("Game.exe")
        recorder.offer(FrameSample(timestamp_s=10.0, frametime_ms=16.0, gpu_busy_ms=1.0))
        recorder.flush()
        recorder.offer(FrameSample(timestamp_s=10.016, frametime_ms=17.0, gpu_busy_ms=2.0))
        record = recorder.stop_recording()
        assert record is not None
        assert record.id == session_id
        assert record.ended_at == STARTED
        assert record.frame_count == 2
        assert database.frames(session_id) == [
            FrameRow(0, 16.0, 1.0),
            FrameRow(16, 17.0, 2.0),
        ]
        recorder.offer(FrameSample(timestamp_s=10.033, frametime_ms=18.0))
        recorder.flush()
        assert database.frames(session_id) == [
            FrameRow(0, 16.0, 1.0),
            FrameRow(16, 17.0, 2.0),
        ]
        assert recorder.stop_recording() is None
        assert recorder.active is False
    finally:
        recorder.shutdown()


def test_start_while_active_does_not_open_a_second_session(tmp_path: Path) -> None:
    database, recorder = make(tmp_path)
    messages: list[str] = []
    handler = logger.add(lambda message: messages.append(str(message)), level="INFO")
    try:
        first = recorder.start_recording("Game.exe")
        second = recorder.start_recording("Other.exe")
        assert second == first
        sessions = database.list_sessions()
        assert len(sessions) == 1
        assert sessions[0].process_name == "Game.exe"
        assert any("already" in message.lower() for message in messages)
    finally:
        logger.remove(handler)
        recorder.shutdown()


def test_blank_process_name_is_stored_as_peeky(tmp_path: Path) -> None:
    database, recorder = make(tmp_path)
    try:
        for blank in ("", "   ", "\t"):
            session_id = recorder.start_recording(blank)
            record = database.get_session(session_id)
            assert record is not None
            assert record.process_name == "Peeky"
            assert record.kind is SessionKind.RECORDING
            recorder.stop_recording()
        assert len(database.list_sessions()) == 3
    finally:
        recorder.shutdown()


def test_writer_thread_flushes_a_frame(tmp_path: Path) -> None:
    database, recorder = make(tmp_path, interval_s=0.05)
    try:
        recorder.start()
        assert any(
            thread.name == "peeky-recording" and thread.daemon for thread in threading.enumerate()
        )
        session_id = recorder.start_recording("Game.exe")
        recorder.offer(FrameSample(timestamp_s=5.0, frametime_ms=16.0, gpu_busy_ms=8.0))
        deadline = time.monotonic() + 2.0
        stored: list[FrameRow] = []
        while time.monotonic() < deadline:
            stored = database.frames(session_id)
            if stored:
                break
            time.sleep(0.01)
        assert stored == [FrameRow(0, 16.0, 8.0)]
    finally:
        recorder.shutdown()
        recorder.shutdown()

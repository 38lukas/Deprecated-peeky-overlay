from datetime import UTC, datetime, timedelta

import pytest

from peeky.metrics import FrameSample, SensorSnapshot, summarize
from peeky.recording import (
    COUNTDOWN_S,
    SUMMARY_HOLD_S,
    BenchmarkBanner,
    BenchmarkDriver,
    FrameRow,
    Phase,
    SensorRow,
    SessionKind,
    SessionRecord,
    benchmark_phase,
)

STARTED = datetime(2026, 11, 28, 12, 0, tzinfo=UTC)
RECORD = SessionRecord(
    id=9,
    process_name="Game.exe",
    kind=SessionKind.BENCHMARK,
    started_at=STARTED,
    ended_at=STARTED + timedelta(seconds=60),
    frame_count=2,
    note="",
)
FRAMES = (FrameRow(0, 10.0), FrameRow(10, 10.0))
SENSORS = (SensorRow(offset_ms=0, gpu_temp_c=70.0),)


class FakeRecorder:
    def __init__(self, record: SessionRecord | None = None) -> None:
        self.active = False
        self.starts: list[tuple[str, SessionKind]] = []
        self.stops = 0
        self.record = record

    def start_recording(self, process_name: str, kind: SessionKind) -> int:
        self.starts.append((process_name, kind))
        self.active = True
        return 1

    def stop_recording(self) -> SessionRecord | None:
        self.stops += 1
        was_active = self.active
        self.active = False
        return self.record if was_active else None


class FakeSessions:
    def __init__(
        self,
        frames: tuple[FrameRow, ...] = (),
        sensors: tuple[SensorRow, ...] = (),
    ) -> None:
        self._frames = frames
        self._sensors = sensors
        self.frame_ids: list[int] = []

    def frames(self, session_id: int) -> tuple[FrameRow, ...]:
        self.frame_ids.append(session_id)
        return self._frames

    def sensors(self, session_id: int) -> tuple[SensorRow, ...]:
        return self._sensors


def test_phase_lengths() -> None:
    assert COUNTDOWN_S == 3.0
    assert SUMMARY_HOLD_S == 10.0


@pytest.mark.parametrize("duration", [60.0, 15.0])
def test_phase_boundaries(duration: float) -> None:
    end = 3.0 + duration
    expect = [
        (0.0, Phase.COUNTDOWN, 3, None),
        (0.999, Phase.COUNTDOWN, 3, None),
        (1.0, Phase.COUNTDOWN, 2, None),
        (2.5, Phase.COUNTDOWN, 1, None),
        (3.0, Phase.RECORDING, None, duration),
        (end - 0.01, Phase.RECORDING, None, 0.01),
        (end, Phase.SUMMARY, None, None),
        (end + 9.999, Phase.SUMMARY, None, None),
        (end + 10.0, Phase.IDLE, None, None),
    ]
    for elapsed, phase, countdown, remaining in expect:
        banner = benchmark_phase(elapsed, duration)
        assert banner.phase is phase
        assert banner.countdown == countdown
        assert banner.summary is None
        if remaining is None:
            assert banner.remaining_s is None
        else:
            assert banner.remaining_s == pytest.approx(remaining)


def test_negative_elapsed_counts_as_zero() -> None:
    assert benchmark_phase(-2.0, 60.0) == benchmark_phase(0.0, 60.0)
    assert benchmark_phase(-2.0, 60.0) == BenchmarkBanner(Phase.COUNTDOWN, countdown=3)


def _expected_summary() -> object:
    samples = [
        FrameSample(row.offset_ms / 1000, row.frametime_ms, row.gpu_busy_ms) for row in FRAMES
    ]
    sensors = [
        SensorSnapshot(
            cpu_load_percent=row.cpu_load_percent,
            cpu_temp_c=row.cpu_temp_c,
            gpu_name=row.gpu_name,
            gpu_load_percent=row.gpu_load_percent,
            gpu_temp_c=row.gpu_temp_c,
            gpu_clock_mhz=row.gpu_clock_mhz,
            vram_used_gb=row.vram_used_gb,
            vram_total_gb=row.vram_total_gb,
            ram_used_gb=row.ram_used_gb,
            ram_total_gb=row.ram_total_gb,
            timestamp=row.offset_ms / 1000,
        )
        for row in SENSORS
    ]
    assert RECORD.ended_at is not None
    duration = (RECORD.ended_at - RECORD.started_at).total_seconds()
    return summarize(samples, sensors, duration_s=duration)


def test_driver_records_once_and_summarizes() -> None:
    duration = 60.0
    recorder = FakeRecorder(RECORD)
    sessions = FakeSessions(FRAMES, SENSORS)
    driver = BenchmarkDriver(recorder, sessions)

    assert driver.press(0.0, duration, "Game.exe") == "started"
    assert driver.running is True

    countdown = driver.tick(0.0)
    assert countdown is not None and countdown.phase is Phase.COUNTDOWN
    assert recorder.starts == []

    recording = driver.tick(3.0)
    assert recording is not None and recording.phase is Phase.RECORDING
    assert recorder.starts == [("Game.exe", SessionKind.BENCHMARK)]
    assert recording.remaining_s == pytest.approx(duration)

    again = driver.tick(3.5)
    assert again is not None and again.phase is Phase.RECORDING
    assert recorder.starts == [("Game.exe", SessionKind.BENCHMARK)]

    summary = driver.tick(3.0 + duration)
    assert summary is not None and summary.phase is Phase.SUMMARY
    assert recorder.stops == 1
    assert sessions.frame_ids == [RECORD.id]
    assert summary.summary == _expected_summary()
    assert summary.summary is not None
    assert summary.summary.avg_fps == pytest.approx(2 / 60)

    held = driver.tick(3.0 + duration + 5.0)
    assert held is not None and held.phase is Phase.SUMMARY
    assert recorder.stops == 1

    assert driver.tick(3.0 + duration + 10.0) is None
    assert driver.running is False
    assert recorder.stops == 1


def test_press_ignored_while_a_recording_is_active() -> None:
    recorder = FakeRecorder()
    recorder.active = True
    driver = BenchmarkDriver(recorder, FakeSessions())
    assert driver.press(0.0, 60.0, "Game.exe") == "ignored"
    assert driver.running is False
    assert driver.tick(0.0) is None
    assert recorder.starts == []
    assert recorder.stops == 0


def test_press_during_countdown_cancels_without_a_session() -> None:
    recorder = FakeRecorder()
    driver = BenchmarkDriver(recorder, FakeSessions())
    assert driver.press(0.0, 60.0, "Peeky") == "started"
    assert driver.tick(0.5) is not None
    assert driver.press(1.0, 60.0, "Peeky") == "cancelled"
    assert recorder.starts == []
    assert recorder.stops == 0
    assert driver.tick(1.0) is None
    assert driver.running is False


def test_press_during_recording_stops_the_session() -> None:
    recorder = FakeRecorder(RECORD)
    driver = BenchmarkDriver(recorder, FakeSessions())
    driver.press(0.0, 60.0, "Peeky")
    driver.tick(3.0)
    assert recorder.starts == [("Peeky", SessionKind.BENCHMARK)]
    assert driver.press(10.0, 60.0, "Peeky") == "cancelled"
    assert recorder.stops == 1
    assert driver.tick(10.0) is None
    assert driver.tick(20.0) is None
    assert recorder.stops == 1
    assert driver.running is False


def test_press_during_summary_dismisses_without_stopping_again() -> None:
    recorder = FakeRecorder(RECORD)
    driver = BenchmarkDriver(recorder, FakeSessions(FRAMES, SENSORS))
    driver.press(0.0, 60.0, "Peeky")
    driver.tick(3.0)
    banner = driver.tick(63.0)
    assert banner is not None and banner.phase is Phase.SUMMARY
    assert recorder.stops == 1
    assert driver.press(64.0, 60.0, "Peeky") == "cancelled"
    assert recorder.stops == 1
    assert driver.tick(64.0) is None
    assert driver.running is False

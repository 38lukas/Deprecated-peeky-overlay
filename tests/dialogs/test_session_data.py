"""Pure session-list and frametime condensing (M5.5). No Qt widgets."""

from datetime import UTC, datetime, timedelta

import pytest

from peeky.dialogs.session_data import (
    SeriesPoint,
    condense_frames,
    csv_file_name,
    session_line,
)
from peeky.metrics import Summary
from peeky.recording import SessionKind, SessionRecord
from peeky.recording.database import FrameRow


def _summary(
    *,
    duration_s: float | None = None,
    avg_fps: float | None = None,
    one_percent_low: float | None = None,
) -> Summary:
    return Summary(
        duration_s=duration_s,
        avg_fps=avg_fps,
        one_percent_low=one_percent_low,
        point_one_percent_low=None,
        stutters_per_minute=None,
        bounds=None,
        max_gpu_temp_c=None,
        max_cpu_temp_c=None,
    )


def _record(
    started: datetime,
    *,
    ended_at: datetime | None,
    kind: SessionKind = SessionKind.BENCHMARK,
    process_name: str = "cs2.exe",
) -> SessionRecord:
    return SessionRecord(
        id=3,
        process_name=process_name,
        kind=kind,
        started_at=started,
        ended_at=ended_at,
        frame_count=100,
        note="",
    )


def test_session_line_for_a_finished_benchmark() -> None:
    started = datetime(2026, 11, 28, 18, 5, tzinfo=UTC)
    record = _record(started, ended_at=started + timedelta(seconds=60))
    # Wall clock is 60 s; a different summary duration must not win.
    line = session_line(record, _summary(duration_s=12.5, avg_fps=100, one_percent_low=90))
    assert line.session_id == 3
    assert line.game == "cs2.exe"
    assert line.kind == "Benchmark"
    assert line.when == started.astimezone().strftime("%d.%m.%Y %H:%M")
    assert line.duration == "01:00"
    assert line.fps == "100"
    assert line.low == "90"


def test_session_line_open_session_uses_summary_duration() -> None:
    started = datetime(2026, 11, 28, 18, 5, tzinfo=UTC)
    record = _record(started, ended_at=None, kind=SessionKind.RECORDING)
    line = session_line(record, _summary(duration_s=12.5))
    assert line.kind == "Aufnahme"
    assert line.duration == "00:12"
    assert line.fps == "—"
    assert line.low == "—"


def test_csv_file_name_uses_the_local_start() -> None:
    started = datetime(2026, 1, 2, 3, 4, tzinfo=UTC)
    record = _record(started, ended_at=None, process_name="cs2.exe")
    stamp = started.astimezone().strftime("%Y%m%d-%H%M")
    assert csv_file_name(record) == f"Peeky-cs2.exe-{stamp}.csv"


def test_condense_empty_is_empty() -> None:
    assert condense_frames([]) == []
    assert condense_frames([], max_points=800) == []


def test_condense_rejects_too_few_points() -> None:
    with pytest.raises(ValueError):
        condense_frames([FrameRow(0, 10.0)], max_points=1)


def test_short_series_is_kept_whole() -> None:
    frames = [FrameRow(index * 10, float(index + 1)) for index in range(10)]
    points = condense_frames(frames, max_points=800)
    assert len(points) == 10
    assert [point.peak for point in points] == [False] * 10
    assert [point.index for point in points] == list(range(10))
    assert points[4] == SeriesPoint(4, 40, 5.0, False)


def test_condense_keeps_a_spike_between_samples() -> None:
    frames = [FrameRow(index, 10.0) for index in range(1000)]
    frames[5] = FrameRow(5, 80.0)
    points = condense_frames(frames, max_points=100)
    indexes = [point.index for point in points]
    assert indexes == sorted(set(indexes))
    assert all(indexes[i] < indexes[i + 1] for i in range(len(indexes) - 1))
    assert len(points) <= 100
    assert len(points) < len(frames)
    assert {point.index: point for point in points}[5] == SeriesPoint(5, 5, 80.0, True)


def test_spike_on_a_section_boundary_is_stored_once() -> None:
    frames = [FrameRow(0, 80.0), *[FrameRow(index, 10.0) for index in range(1, 1000)]]
    points = condense_frames(frames, max_points=100)
    matches = [point for point in points if point.index == 0]
    assert matches == [SeriesPoint(0, 0, 80.0, True)]

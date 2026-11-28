import sqlite3
from datetime import UTC, datetime

import pytest

from peeky.metrics import FrameSample, SensorSnapshot, summarize
from peeky.recording import (
    KIND_LABELS,
    FrameRow,
    SensorRow,
    SessionDatabase,
    SessionKind,
    SessionRecord,
    sessions_db_path,
)

STARTED = datetime(2026, 11, 28, 18, 0, tzinfo=UTC)
ENDED = datetime(2026, 11, 28, 18, 30, tzinfo=UTC)


def test_pragmas_wal_and_foreign_keys(tmp_path) -> None:
    path = tmp_path / "sessions.db"
    with SessionDatabase(path) as db:
        assert db._conn is not None
        assert db._conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
        assert db._conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        assert db._conn.execute("PRAGMA busy_timeout").fetchone()[0] == 5000
    with sqlite3.connect(path) as other:
        assert other.execute("PRAGMA journal_mode").fetchone()[0] == "wal"


def test_creates_parent_directory(tmp_path) -> None:
    path = tmp_path / "nested" / "sessions.db"
    with SessionDatabase(path):
        assert path.is_file()


def test_kind_labels_are_german() -> None:
    assert KIND_LABELS[SessionKind.RECORDING] == "Aufnahme"
    assert KIND_LABELS[SessionKind.BENCHMARK] == "Benchmark"


def test_default_path_uses_app_data_dir(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr("peeky.recording.database.app_data_dir", lambda: tmp_path)
    assert sessions_db_path() == tmp_path / "sessions.db"
    assert not (tmp_path / "sessions.db").exists()


def test_create_session_round_trip_truncates_to_seconds(tmp_path) -> None:
    started = datetime(2026, 11, 28, 10, 0, 1, 250000, tzinfo=UTC)
    with SessionDatabase(tmp_path / "sessions.db") as db:
        session_id = db.create_session("game.exe", SessionKind.RECORDING, started)
        assert db.get_session(session_id) == SessionRecord(
            id=session_id,
            process_name="game.exe",
            kind=SessionKind.RECORDING,
            started_at=datetime(2026, 11, 28, 10, 0, 1, tzinfo=UTC),
            ended_at=None,
            frame_count=0,
            note="",
        )
        assert db.get_session(999) is None


def test_add_samples_reads_back_frames_sensor_and_frame_count(tmp_path) -> None:
    frames = [FrameRow(0, 16.7, 15.9), FrameRow(17, 16.7, None)]
    sensor = SensorRow(0, cpu_load_percent=20.0, gpu_name="GPU", gpu_temp_c=70.0)
    with SessionDatabase(tmp_path / "sessions.db") as db:
        session_id = db.create_session("game.exe", SessionKind.RECORDING, STARTED)
        db.add_samples(session_id, [], None)
        record = db.get_session(session_id)
        assert record is not None
        assert record.frame_count == 0
        assert db.frames(session_id) == []

        db.add_samples(session_id, frames, sensor)
        db.add_samples(session_id, [FrameRow(40, 20.0)], None)
        assert db.frames(session_id) == [*frames, FrameRow(40, 20.0)]
        assert db.sensors(session_id) == [sensor]
        record = db.get_session(session_id)
        assert record is not None
        assert record.frame_count == 3
        assert record.ended_at is None

        db.add_samples(session_id, [], SensorRow(1000, cpu_temp_c=40.0))
        record = db.get_session(session_id)
        assert record is not None
        assert record.frame_count == 3
        assert db.sensors(session_id)[-1] == SensorRow(1000, cpu_temp_c=40.0)


def test_add_samples_is_one_transaction(tmp_path) -> None:
    path = tmp_path / "sessions.db"
    with SessionDatabase(path) as db:
        session_id = db.create_session("game.exe", SessionKind.RECORDING, STARTED)
        other = sqlite3.connect(path)
        try:
            other.execute("PRAGMA busy_timeout=5000")
            other.execute(
                """
                CREATE TRIGGER fail_sensor BEFORE INSERT ON sensor_samples
                BEGIN SELECT RAISE(ABORT, 'sensor insert failed'); END
                """
            )
            other.commit()
        finally:
            other.close()
        with pytest.raises(sqlite3.IntegrityError):
            db.add_samples(
                session_id,
                [FrameRow(0, 16.7, 15.0), FrameRow(17, 16.7, 15.0)],
                SensorRow(0, gpu_temp_c=80.0),
            )
        assert db.frames(session_id) == []
        assert db.sensors(session_id) == []
        record = db.get_session(session_id)
        assert record is not None
        assert record.frame_count == 0


def test_frames_come_back_by_offset_then_insertion(tmp_path) -> None:
    with SessionDatabase(tmp_path / "sessions.db") as db:
        session_id = db.create_session("game.exe", SessionKind.RECORDING, STARTED)
        db.add_samples(
            session_id,
            [FrameRow(20, 10.0), FrameRow(5, 11.0), FrameRow(5, 12.0)],
        )
        assert db.frames(session_id) == [
            FrameRow(5, 11.0),
            FrameRow(5, 12.0),
            FrameRow(20, 10.0),
        ]


def test_finish_sets_ended_at_and_frame_count(tmp_path) -> None:
    with SessionDatabase(tmp_path / "sessions.db") as db:
        session_id = db.create_session("game.exe", SessionKind.BENCHMARK, STARTED)
        db.add_samples(session_id, [FrameRow(0, 10.0), FrameRow(10, 12.0)])
        db.finish_session(session_id, ENDED)
        record = db.get_session(session_id)
        assert record is not None
        assert record.ended_at == ENDED
        assert record.frame_count == 2
        assert record.kind is SessionKind.BENCHMARK


def test_list_sessions_newest_first(tmp_path) -> None:
    earlier = datetime(2026, 11, 28, 10, 0, tzinfo=UTC)
    later = datetime(2026, 11, 28, 12, 0, tzinfo=UTC)
    with SessionDatabase(tmp_path / "sessions.db") as db:
        first = db.create_session("a.exe", SessionKind.RECORDING, earlier)
        second = db.create_session("b.exe", SessionKind.BENCHMARK, later)
        third = db.create_session("c.exe", SessionKind.RECORDING, later)
        assert [session.id for session in db.list_sessions()] == [third, second, first]


def test_set_note_and_delete_cascades(tmp_path) -> None:
    path = tmp_path / "sessions.db"
    with SessionDatabase(path) as db:
        drop_id = db.create_session("drop.exe", SessionKind.RECORDING, STARTED)
        keep_id = db.create_session("keep.exe", SessionKind.RECORDING, ENDED)
        db.add_samples(drop_id, [FrameRow(0, 10.0, 8.0)], SensorRow(0, gpu_temp_c=80.0))
        db.add_samples(keep_id, [FrameRow(0, 11.0)], SensorRow(0, cpu_temp_c=50.0))
        db.set_note(keep_id, "gute Runde")
        kept = db.get_session(keep_id)
        assert kept is not None
        assert kept.note == "gute Runde"

        db.delete_session(drop_id)
        assert db.get_session(drop_id) is None
        assert db.frames(drop_id) == []
        assert db.sensors(drop_id) == []
        assert db.frames(keep_id) == [FrameRow(0, 11.0)]
        assert db.sensors(keep_id) == [SensorRow(0, cpu_temp_c=50.0)]

    with sqlite3.connect(path) as other:
        other.execute("PRAGMA foreign_keys=ON")
        assert other.execute("SELECT COUNT(*) FROM frame_samples").fetchone()[0] == 1
        assert other.execute("SELECT COUNT(*) FROM sensor_samples").fetchone()[0] == 1


def test_naive_datetime_raises(tmp_path) -> None:
    naive = datetime(2026, 11, 28, 18, 0)
    with SessionDatabase(tmp_path / "sessions.db") as db:
        with pytest.raises(ValueError):
            db.create_session("game.exe", SessionKind.RECORDING, naive)
        session_id = db.create_session("game.exe", SessionKind.RECORDING, STARTED)
        with pytest.raises(ValueError):
            db.finish_session(session_id, naive)
        record = db.get_session(session_id)
        assert record is not None
        assert record.ended_at is None


def test_unknown_session_raises(tmp_path) -> None:
    with SessionDatabase(tmp_path / "sessions.db") as db:
        with pytest.raises(LookupError):
            db.add_samples(404, [FrameRow(0, 10.0)])
        with pytest.raises(LookupError):
            db.add_samples(404, [], SensorRow(0, cpu_temp_c=40.0))
        with pytest.raises(LookupError):
            db.finish_session(404, ENDED)
        with pytest.raises(LookupError):
            db.set_note(404, "fehlt")


def test_context_manager_closes(tmp_path) -> None:
    with SessionDatabase(tmp_path / "sessions.db") as db:
        db.create_session("game.exe", SessionKind.RECORDING, STARTED)
    with pytest.raises(RuntimeError):
        db.list_sessions()


def test_reloaded_samples_summarize_like_the_originals(tmp_path) -> None:
    samples = [
        FrameSample(0.0, 16.7, gpu_busy_ms=15.9),
        FrameSample(0.017, 16.7, gpu_busy_ms=15.9),
        FrameSample(0.034, 33.0, gpu_busy_ms=None),
    ]
    sensors = [
        SensorSnapshot(
            cpu_load_percent=12.5,
            cpu_temp_c=61.0,
            gpu_name="Radeon",
            gpu_load_percent=88.0,
            gpu_temp_c=76.5,
            gpu_clock_mhz=2400.0,
            vram_used_gb=4.25,
            vram_total_gb=8.0,
            ram_used_gb=14.5,
            ram_total_gb=32.0,
            timestamp=0.0,
        ),
        SensorSnapshot(cpu_temp_c=None, gpu_temp_c=81.5, timestamp=1.5),
    ]
    duration_s = 60.0
    with SessionDatabase(tmp_path / "sessions.db") as db:
        session_id = db.create_session("game.exe", SessionKind.RECORDING, STARTED)
        db.add_samples(
            session_id,
            [_frame_row(sample) for sample in samples],
            _sensor_row(sensors[0]),
        )
        db.add_samples(session_id, [], _sensor_row(sensors[1]))
        reloaded_frames = [
            FrameSample(
                timestamp_s=row.offset_ms / 1000,
                frametime_ms=row.frametime_ms,
                gpu_busy_ms=row.gpu_busy_ms,
            )
            for row in db.frames(session_id)
        ]
        reloaded_sensors = [_snapshot(row) for row in db.sensors(session_id)]
        assert [row.offset_ms for row in db.frames(session_id)] == [
            round(sample.timestamp_s * 1000) for sample in samples
        ]
        assert [(row.frametime_ms, row.gpu_busy_ms) for row in db.frames(session_id)] == [
            (sample.frametime_ms, sample.gpu_busy_ms) for sample in samples
        ]
        assert reloaded_sensors[0] == sensors[0]
        assert reloaded_sensors[1].gpu_temp_c == 81.5
        assert reloaded_sensors[1].cpu_temp_c is None
        assert summarize(reloaded_frames, reloaded_sensors, duration_s=duration_s) == summarize(
            samples, sensors, duration_s=duration_s
        )


def _frame_row(sample: FrameSample) -> FrameRow:
    return FrameRow(
        offset_ms=round(sample.timestamp_s * 1000),
        frametime_ms=sample.frametime_ms,
        gpu_busy_ms=sample.gpu_busy_ms,
    )


def _sensor_row(snapshot: SensorSnapshot) -> SensorRow:
    timestamp = 0.0 if snapshot.timestamp is None else snapshot.timestamp
    return SensorRow(
        offset_ms=round(timestamp * 1000),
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


def _snapshot(row: SensorRow) -> SensorSnapshot:
    return SensorSnapshot(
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

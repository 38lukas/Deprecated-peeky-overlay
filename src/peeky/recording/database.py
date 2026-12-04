"""SQLite session store (M5.1).

Tables are ``sessions``, ``frame_samples`` and ``sensor_samples`` (English identifiers;
the plan lists German names). Datetimes are timezone-aware and stored as ISO 8601
text with second precision. Frame rows and the optional sensor row of one call commit
in a single transaction. One lock lets a writer thread and the UI share an instance.
"""

from __future__ import annotations

import sqlite3
import threading
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from pathlib import Path
from typing import Any, Self

from peeky.app.paths import app_data_dir

_SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY,
    process_name TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('recording', 'benchmark')),
    started_at TEXT NOT NULL,
    ended_at TEXT,
    frame_count INTEGER NOT NULL DEFAULT 0,
    note TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS frame_samples (
    session_id INTEGER NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    offset_ms INTEGER NOT NULL,
    frametime_ms REAL NOT NULL,
    gpu_busy_ms REAL
);
CREATE INDEX IF NOT EXISTS ix_frame_samples_session ON frame_samples(session_id);
CREATE TABLE IF NOT EXISTS sensor_samples (
    session_id INTEGER NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    offset_ms INTEGER NOT NULL,
    cpu_load_percent REAL,
    cpu_temp_c REAL,
    gpu_name TEXT,
    gpu_load_percent REAL,
    gpu_temp_c REAL,
    gpu_clock_mhz REAL,
    vram_used_gb REAL,
    vram_total_gb REAL,
    ram_used_gb REAL,
    ram_total_gb REAL
);
CREATE INDEX IF NOT EXISTS ix_sensor_samples_session ON sensor_samples(session_id);
"""


class SessionKind(StrEnum):
    RECORDING = "recording"
    # No longer created. Kept so sessions stored by older versions still load.
    BENCHMARK = "benchmark"


KIND_LABELS: dict[SessionKind, str] = {
    SessionKind.RECORDING: "Aufnahme",
    SessionKind.BENCHMARK: "Benchmark",
}


@dataclass(frozen=True, slots=True)
class SessionRecord:
    id: int
    process_name: str
    kind: SessionKind
    started_at: datetime
    ended_at: datetime | None
    frame_count: int
    note: str


@dataclass(frozen=True, slots=True)
class FrameRow:
    offset_ms: int
    frametime_ms: float
    gpu_busy_ms: float | None = None


@dataclass(frozen=True, slots=True)
class SensorRow:
    offset_ms: int
    cpu_load_percent: float | None = None
    cpu_temp_c: float | None = None
    gpu_name: str | None = None
    gpu_load_percent: float | None = None
    gpu_temp_c: float | None = None
    gpu_clock_mhz: float | None = None
    vram_used_gb: float | None = None
    vram_total_gb: float | None = None
    ram_used_gb: float | None = None
    ram_total_gb: float | None = None


def sessions_db_path() -> Path:
    r"""``%APPDATA%\Peeky\sessions.db``."""
    return app_data_dir() / "sessions.db"


def _format_dt(value: datetime) -> str:
    if value.tzinfo is None or value.tzinfo.utcoffset(value) is None:
        raise ValueError("datetime must be timezone-aware")
    return value.isoformat(timespec="seconds")


def _parse_dt(text: str) -> datetime:
    value = datetime.fromisoformat(text)
    if value.tzinfo is None or value.tzinfo.utcoffset(value) is None:
        raise ValueError(f"stored datetime is timezone-naive: {text}")
    return value


def _optional_float(value: Any) -> float | None:
    if value is None:
        return None
    return float(value)


class SessionDatabase:
    """Sessions, frame samples and sensor samples in one SQLite file.

    ``check_same_thread`` is off; every public method holds ``_lock``, so one instance
    can be shared later by the writer thread and the UI.
    """

    def __init__(self, path: Path) -> None:
        self._path = Path(path)
        self._lock = threading.Lock()
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._conn: sqlite3.Connection | None = sqlite3.connect(self._path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA foreign_keys=ON")
        self._conn.execute("PRAGMA busy_timeout=5000")
        self._conn.executescript(_SCHEMA)

    def close(self) -> None:
        with self._lock:
            if self._conn is None:
                return
            self._conn.close()
            self._conn = None

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def create_session(self, process_name: str, kind: SessionKind, started_at: datetime) -> int:
        started = _format_dt(started_at)
        kind_value = SessionKind(kind).value
        with self._lock:
            conn = self._connection()
            with conn:
                cursor = conn.execute(
                    """
                    INSERT INTO sessions (process_name, kind, started_at)
                    VALUES (?, ?, ?)
                    """,
                    (process_name, kind_value, started),
                )
                session_id = cursor.lastrowid
            if session_id is None:
                raise RuntimeError("SQLite did not return a session id")
            return int(session_id)

    def add_samples(
        self,
        session_id: int,
        frames: Sequence[FrameRow],
        sensor: SensorRow | None = None,
    ) -> None:
        """Insert frames and at most one sensor row in one transaction.

        An empty frame list and ``sensor=None`` does nothing, even if the session id
        is unknown. Otherwise the session must exist. ``sessions.frame_count`` grows
        by ``len(frames)`` (zero when only a sensor row is written).
        """
        if not frames and sensor is None:
            return
        frame_rows = [
            (session_id, frame.offset_ms, frame.frametime_ms, frame.gpu_busy_ms) for frame in frames
        ]
        with self._lock:
            conn = self._connection()
            with conn:
                self._require_session(conn, session_id)
                if frame_rows:
                    conn.executemany(
                        """
                        INSERT INTO frame_samples (
                            session_id, offset_ms, frametime_ms, gpu_busy_ms
                        )
                        VALUES (?, ?, ?, ?)
                        """,
                        frame_rows,
                    )
                if sensor is not None:
                    conn.execute(
                        """
                        INSERT INTO sensor_samples (
                            session_id, offset_ms, cpu_load_percent, cpu_temp_c, gpu_name,
                            gpu_load_percent, gpu_temp_c, gpu_clock_mhz, vram_used_gb,
                            vram_total_gb, ram_used_gb, ram_total_gb
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        _sensor_values(session_id, sensor),
                    )
                if frame_rows:
                    conn.execute(
                        """
                        UPDATE sessions
                        SET frame_count = frame_count + ?
                        WHERE id = ?
                        """,
                        (len(frame_rows), session_id),
                    )

    def finish_session(self, session_id: int, ended_at: datetime) -> None:
        """Set ``ended_at`` and ``frame_count`` to the number of stored frames."""
        ended = _format_dt(ended_at)
        with self._lock:
            conn = self._connection()
            with conn:
                cursor = conn.execute(
                    """
                    UPDATE sessions
                    SET ended_at = ?,
                        frame_count = (
                            SELECT COUNT(*) FROM frame_samples WHERE session_id = ?
                        )
                    WHERE id = ?
                    """,
                    (ended, session_id, session_id),
                )
                if cursor.rowcount != 1:
                    raise LookupError(f"no session with id {session_id}")

    def get_session(self, session_id: int) -> SessionRecord | None:
        with self._lock:
            conn = self._connection()
            row = conn.execute(
                f"SELECT {_SESSION_COLUMNS} FROM sessions WHERE id = ?",
                (session_id,),
            ).fetchone()
        if row is None:
            return None
        return _session_from_row(row)

    def list_sessions(self) -> list[SessionRecord]:
        """Newest first: ``started_at`` descending, then ``id`` descending."""
        with self._lock:
            conn = self._connection()
            rows = conn.execute(
                f"""
                SELECT {_SESSION_COLUMNS}
                FROM sessions
                ORDER BY started_at DESC, id DESC
                """
            ).fetchall()
        return [_session_from_row(row) for row in rows]

    def frames(self, session_id: int) -> list[FrameRow]:
        """Frame rows in ascending ``offset_ms``, then insertion order."""
        with self._lock:
            conn = self._connection()
            rows = conn.execute(
                """
                SELECT offset_ms, frametime_ms, gpu_busy_ms
                FROM frame_samples
                WHERE session_id = ?
                ORDER BY offset_ms ASC, rowid ASC
                """,
                (session_id,),
            ).fetchall()
        return [
            FrameRow(
                offset_ms=int(row["offset_ms"]),
                frametime_ms=float(row["frametime_ms"]),
                gpu_busy_ms=_optional_float(row["gpu_busy_ms"]),
            )
            for row in rows
        ]

    def sensors(self, session_id: int) -> list[SensorRow]:
        """Sensor rows in ascending ``offset_ms``, then insertion order."""
        with self._lock:
            conn = self._connection()
            rows = conn.execute(
                f"""
                SELECT {_SENSOR_COLUMNS}
                FROM sensor_samples
                WHERE session_id = ?
                ORDER BY offset_ms ASC, rowid ASC
                """,
                (session_id,),
            ).fetchall()
        return [_sensor_from_row(row) for row in rows]

    def set_note(self, session_id: int, note: str) -> None:
        with self._lock:
            conn = self._connection()
            with conn:
                cursor = conn.execute(
                    "UPDATE sessions SET note = ? WHERE id = ?",
                    (note, session_id),
                )
                if cursor.rowcount != 1:
                    raise LookupError(f"no session with id {session_id}")

    def delete_session(self, session_id: int) -> None:
        """Delete the session. Frame and sensor rows go with it."""
        with self._lock:
            conn = self._connection()
            with conn:
                conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))

    def _connection(self) -> sqlite3.Connection:
        if self._conn is None:
            raise RuntimeError("session database is closed")
        return self._conn

    @staticmethod
    def _require_session(conn: sqlite3.Connection, session_id: int) -> None:
        row = conn.execute("SELECT 1 FROM sessions WHERE id = ?", (session_id,)).fetchone()
        if row is None:
            raise LookupError(f"no session with id {session_id}")


_SESSION_COLUMNS = "id, process_name, kind, started_at, ended_at, frame_count, note"

_SENSOR_COLUMNS = """
    offset_ms, cpu_load_percent, cpu_temp_c, gpu_name, gpu_load_percent, gpu_temp_c,
    gpu_clock_mhz, vram_used_gb, vram_total_gb, ram_used_gb, ram_total_gb
"""


def _sensor_values(session_id: int, sensor: SensorRow) -> tuple[object, ...]:
    return (
        session_id,
        sensor.offset_ms,
        sensor.cpu_load_percent,
        sensor.cpu_temp_c,
        sensor.gpu_name,
        sensor.gpu_load_percent,
        sensor.gpu_temp_c,
        sensor.gpu_clock_mhz,
        sensor.vram_used_gb,
        sensor.vram_total_gb,
        sensor.ram_used_gb,
        sensor.ram_total_gb,
    )


def _session_from_row(row: sqlite3.Row) -> SessionRecord:
    ended = row["ended_at"]
    return SessionRecord(
        id=int(row["id"]),
        process_name=str(row["process_name"]),
        kind=SessionKind(row["kind"]),
        started_at=_parse_dt(str(row["started_at"])),
        ended_at=None if ended is None else _parse_dt(str(ended)),
        frame_count=int(row["frame_count"]),
        note=str(row["note"]),
    )


def _sensor_from_row(row: sqlite3.Row) -> SensorRow:
    gpu_name = row["gpu_name"]
    return SensorRow(
        offset_ms=int(row["offset_ms"]),
        cpu_load_percent=_optional_float(row["cpu_load_percent"]),
        cpu_temp_c=_optional_float(row["cpu_temp_c"]),
        gpu_name=None if gpu_name is None else str(gpu_name),
        gpu_load_percent=_optional_float(row["gpu_load_percent"]),
        gpu_temp_c=_optional_float(row["gpu_temp_c"]),
        gpu_clock_mhz=_optional_float(row["gpu_clock_mhz"]),
        vram_used_gb=_optional_float(row["vram_used_gb"]),
        vram_total_gb=_optional_float(row["vram_total_gb"]),
        ram_used_gb=_optional_float(row["ram_used_gb"]),
        ram_total_gb=_optional_float(row["ram_total_gb"]),
    )

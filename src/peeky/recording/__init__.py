"""SQLite session store, the recording writer, CSV export and the benchmark run (M5).

``SessionDatabase`` keeps sessions, frame samples and sensor samples.
``SessionRecorder`` takes frames from the reader thread and writes them in batches.
``export_session_csv`` writes one session (frames and sensors) as CSV.
``benchmark_phase`` is the pure countdown / recording / summary split.
``BenchmarkDriver`` starts and stops the timed benchmark session.
``duration_s``, ``frame_sample`` and ``sensor_snapshot`` turn stored rows into the
values ``summarize`` expects. The benchmark and the sessions dialog share them.
"""

from peeky.recording.benchmark import (
    COUNTDOWN_S,
    SUMMARY_HOLD_S,
    BenchmarkBanner,
    BenchmarkDriver,
    Phase,
    benchmark_phase,
)
from peeky.recording.database import (
    KIND_LABELS,
    FrameRow,
    SensorRow,
    SessionDatabase,
    SessionKind,
    SessionRecord,
    sessions_db_path,
)
from peeky.recording.export import CSV_HEADER, export_session_csv
from peeky.recording.samples import duration_s, frame_sample, sensor_snapshot
from peeky.recording.writer import SessionRecorder

__all__ = [
    "COUNTDOWN_S",
    "CSV_HEADER",
    "KIND_LABELS",
    "SUMMARY_HOLD_S",
    "BenchmarkBanner",
    "BenchmarkDriver",
    "FrameRow",
    "Phase",
    "SensorRow",
    "SessionDatabase",
    "SessionKind",
    "SessionRecord",
    "SessionRecorder",
    "benchmark_phase",
    "duration_s",
    "export_session_csv",
    "frame_sample",
    "sensor_snapshot",
    "sessions_db_path",
]

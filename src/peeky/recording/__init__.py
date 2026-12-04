"""SQLite session store and the recording writer (M5).

``SessionDatabase`` keeps sessions, frame samples and sensor samples.
``SessionRecorder`` takes frames from the reader thread and writes them in batches.
``duration_s``, ``frame_sample`` and ``sensor_snapshot`` turn stored rows into the
values ``summarize`` expects. The sessions dialog uses them.
"""

from peeky.recording.database import (
    KIND_LABELS,
    FrameRow,
    SensorRow,
    SessionDatabase,
    SessionKind,
    SessionRecord,
    sessions_db_path,
)
from peeky.recording.samples import duration_s, frame_sample, sensor_snapshot
from peeky.recording.writer import SessionRecorder

__all__ = [
    "KIND_LABELS",
    "FrameRow",
    "SensorRow",
    "SessionDatabase",
    "SessionKind",
    "SessionRecord",
    "SessionRecorder",
    "duration_s",
    "frame_sample",
    "sensor_snapshot",
    "sessions_db_path",
]

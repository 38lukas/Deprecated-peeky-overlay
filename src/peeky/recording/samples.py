"""Turn stored session rows into the metric types (M5.4, M5.5).

The benchmark summary and the sessions dialog both use these conversions, so a
stored frame or sensor row becomes the same sample in both places. No Qt.
"""

from __future__ import annotations

from peeky.metrics import FrameSample, SensorSnapshot
from peeky.recording.database import FrameRow, SensorRow, SessionRecord


def duration_s(record: SessionRecord) -> float | None:
    """Wall-clock length in seconds; ``None`` when the session has no end."""
    if record.ended_at is None:
        return None
    return (record.ended_at - record.started_at).total_seconds()


def frame_sample(row: FrameRow) -> FrameSample:
    """One stored frame. ``offset_ms`` becomes seconds from the session start."""
    return FrameSample(row.offset_ms / 1000, row.frametime_ms, row.gpu_busy_ms)


def sensor_snapshot(row: SensorRow) -> SensorSnapshot:
    """One stored sensor row. ``offset_ms`` becomes ``timestamp`` in seconds."""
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

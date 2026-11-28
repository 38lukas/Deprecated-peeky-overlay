"""Session findings: stutter clusters and thermal clock drops (M5.6).

Pure: no Qt, no sqlite, no Windows. The caller turns stored rows into
``FrameSample`` and ``SensorSnapshot``; this module does not import
``peeky.recording``. ``timestamp_s`` and ``SensorSnapshot.timestamp`` are seconds
from the start of the session.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

from peeky.metrics.frames import FrameSample
from peeky.metrics.snapshot import SensorSnapshot
from peeky.metrics.stutter import stutter_flags

# A cluster is a run of stutter frames, each at most this long after the previous one.
CLUSTER_GAP_S = 2.0
CLUSTER_MIN = 3

# A clock drop is a run of samples at least this hot and at or under this share of the peak.
HOT_TEMP_C = 80.0
DROP_RATIO = 0.85
DROP_MIN_SAMPLES = 2


@dataclass(frozen=True, slots=True)
class Finding:
    """One noteworthy moment. ``text`` is German and shown to the user as-is."""

    offset_s: float
    text: str


def format_session_time(offset_s: float) -> str:
    """Session offset truncated to whole seconds (not rounded).

    Negative or non-finite values become ``"00:00"``. Under one hour the form is
    ``MM:SS`` with both parts zero-padded to 2 (``"23:14"``, ``"00:05"``). From one
    hour on the form is ``H:MM:SS`` (``"1:02:03"``); the hour is not padded.
    """
    if not math.isfinite(offset_s) or offset_s < 0:
        return "00:00"
    whole = int(offset_s)
    minutes, seconds = divmod(whole, 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{seconds:02d}"
    return f"{minutes:02d}:{seconds:02d}"


def findings(
    frames: Sequence[FrameSample],
    sensors: Sequence[SensorSnapshot] = (),
) -> list[Finding]:
    """Stutter clusters first, then thermal clock drops.

    Each group is in time order. The groups are not interleaved: a clock drop that
    happened earlier still follows every stutter finding. Empty input returns ``[]``.
    """
    return _stutter_findings(frames) + _clock_findings(sensors)


def _stutter_findings(frames: Sequence[FrameSample]) -> list[Finding]:
    """Clusters of at least ``CLUSTER_MIN`` stutters, walked oldest first."""
    flags = stutter_flags([frame.frametime_ms for frame in frames])
    times = [
        frame.timestamp_s
        for frame, flagged in zip(frames, flags, strict=True)
        if flagged and math.isfinite(frame.timestamp_s)
    ]
    times.sort()
    found: list[Finding] = []
    start = 0
    for index in range(1, len(times) + 1):
        # A gap of exactly CLUSTER_GAP_S still belongs to the same run.
        ends = index == len(times) or times[index] - times[index - 1] > CLUSTER_GAP_S
        if not ends:
            continue
        count = index - start
        if count >= CLUSTER_MIN:
            offset_s = times[start]
            text = f"Stotter-Häufung bei {format_session_time(offset_s)} ({count} Stotterer)"
            found.append(Finding(offset_s=offset_s, text=text))
        start = index
    return found


def _clock_findings(sensors: Sequence[SensorSnapshot]) -> list[Finding]:
    """Runs of at least ``DROP_MIN_SAMPLES`` hot samples at or under 85 % of peak clock."""
    ordered = _sensors_in_time_order(sensors)
    peak = _peak_clock(ordered)
    if peak is None:
        return []
    found: list[Finding] = []
    run: list[tuple[float, float, float]] = []
    limit = peak * DROP_RATIO
    for sensor in ordered:
        sample = _hot_and_slow(sensor, limit)
        if sample is None:
            _take_clock_run(found, run, peak)
            run.clear()
        else:
            run.append(sample)
    _take_clock_run(found, run, peak)
    return found


def _sensors_in_time_order(sensors: Sequence[SensorSnapshot]) -> list[SensorSnapshot]:
    """Drop missing or non-finite timestamps, then sort oldest first (stable)."""
    usable = [
        sensor
        for sensor in sensors
        if sensor.timestamp is not None and math.isfinite(sensor.timestamp)
    ]
    usable.sort(key=_timestamp_s)
    return usable


def _timestamp_s(sensor: SensorSnapshot) -> float:
    timestamp = sensor.timestamp
    assert timestamp is not None
    return timestamp


def _peak_clock(sensors: Sequence[SensorSnapshot]) -> float | None:
    """Highest finite GPU clock above 0, or ``None`` when no sample has one."""
    peak: float | None = None
    for sensor in sensors:
        clock = sensor.gpu_clock_mhz
        if clock is None or not math.isfinite(clock) or clock <= 0:
            continue
        if peak is None or clock > peak:
            peak = clock
    return peak


def _hot_and_slow(sensor: SensorSnapshot, limit: float) -> tuple[float, float, float] | None:
    """``(timestamp, clock, temp)`` if the sample is hot and its clock is at or under ``limit``."""
    timestamp = sensor.timestamp
    clock = sensor.gpu_clock_mhz
    temp = sensor.gpu_temp_c
    if timestamp is None or clock is None or temp is None:
        return None
    if not (math.isfinite(timestamp) and math.isfinite(clock) and math.isfinite(temp)):
        return None
    if temp < HOT_TEMP_C or clock <= 0 or clock > limit:
        return None
    return (timestamp, clock, temp)


def _take_clock_run(
    found: list[Finding],
    run: Sequence[tuple[float, float, float]],
    peak: float,
) -> None:
    """Report ``run`` from its first sample when it is long enough."""
    if len(run) < DROP_MIN_SAMPLES:
        return
    timestamp, clock, temp = run[0]
    percent = round((1 - clock / peak) * 100)
    degrees = round(temp)
    text = (
        f"bei {format_session_time(timestamp)} fiel der GPU-Takt um {percent} % "
        f"bei {degrees} \u00b0C"
    )
    found.append(Finding(offset_s=timestamp, text=text))

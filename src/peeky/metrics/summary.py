"""Session summary: one recording is one measurement (M5.3).

The live overlay's 1% and 0.1% lows look at the newest 1000 and 10 000 frames.
A recorded session is a single measurement, so the lows here cover every valid
frametime. Invalid frametimes (≤ 0, NaN, infinite) are ignored and never become 0.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from peeky.metrics.bound import BoundState, bound_state
from peeky.metrics.frames import FrameSample
from peeky.metrics.lows import low_fps
from peeky.metrics.snapshot import SensorSnapshot
from peeky.metrics.stutter import stutter_count

_BOUND_BUCKET_MS = 1000.0
_ONE_PERCENT = 0.01
_ONE_PERCENT_MIN_FRAMES = 100
_POINT_ONE_PERCENT = 0.001
_POINT_ONE_PERCENT_MIN_FRAMES = 1000


@dataclass(frozen=True, slots=True)
class BoundShares:
    """Share of one-second buckets in each limit state. The three values sum to 1."""

    gpu: float
    cpu: float
    balanced: float


@dataclass(frozen=True, slots=True)
class Summary:
    duration_s: float | None
    avg_fps: float | None
    one_percent_low: float | None
    point_one_percent_low: float | None
    stutters_per_minute: float | None
    bounds: BoundShares | None
    max_gpu_temp_c: float | None
    max_cpu_temp_c: float | None


def summarize(
    samples: Sequence[FrameSample],
    sensors: Sequence[SensorSnapshot] = (),
    *,
    duration_s: float | None = None,
) -> Summary:
    """Summarise one session.

    ``samples`` is oldest first. ``duration_s``, when passed, is the duration even if
    there are no frames; otherwise the duration is the sum of the valid frametimes.
    Average FPS is ``n / duration`` for ``n`` valid frames. Lows use ``low_fps`` on
    the whole sequence (1% from 100 frames, 0.1% from 1000) and are not capped to the
    average. Stutters per minute are ``stutter_count / (duration / 60)``; 0 means no
    stutters. Limit shares come from buckets of at least 1000 ms (a short tail is
    kept); a bucket with no GPU-Busy is skipped.
    """
    frametimes, gpu_busy = _valid_frames(samples)
    total_ms = sum(frametimes)
    n = len(frametimes)
    duration = duration_s if duration_s is not None else (total_ms / 1000.0 if n else None)
    return Summary(
        duration_s=duration,
        avg_fps=_avg_fps(n, duration),
        one_percent_low=low_fps(frametimes, _ONE_PERCENT, min_frames=_ONE_PERCENT_MIN_FRAMES),
        point_one_percent_low=low_fps(
            frametimes, _POINT_ONE_PERCENT, min_frames=_POINT_ONE_PERCENT_MIN_FRAMES
        ),
        stutters_per_minute=_stutters_per_minute(frametimes, duration),
        bounds=_bound_shares(frametimes, gpu_busy),
        max_gpu_temp_c=_max_finite(sensor.gpu_temp_c for sensor in sensors),
        max_cpu_temp_c=_max_finite(sensor.cpu_temp_c for sensor in sensors),
    )


def _valid_frames(samples: Sequence[FrameSample]) -> tuple[list[float], list[float | None]]:
    frametimes: list[float] = []
    gpu_busy: list[float | None] = []
    for sample in samples:
        frametime = sample.frametime_ms
        if frametime > 0 and math.isfinite(frametime):
            frametimes.append(frametime)
            gpu_busy.append(sample.gpu_busy_ms)
    return frametimes, gpu_busy


def _avg_fps(n: int, duration: float | None) -> float | None:
    if n > 0 and duration is not None and duration > 0:
        return n / duration
    return None


def _stutters_per_minute(frametimes: Sequence[float], duration: float | None) -> float | None:
    if duration is None or not duration > 0:
        return None
    return stutter_count(frametimes) / (duration / 60.0)


def _bound_shares(
    frametimes: Sequence[float], gpu_busy: Sequence[float | None]
) -> BoundShares | None:
    """Buckets whose frametimes sum to ≥ 1000 ms; the crossing frame ends the bucket."""
    counts = {BoundState.GPU: 0, BoundState.CPU: 0, BoundState.BALANCED: 0}
    bucket_ft: list[float] = []
    bucket_busy: list[float | None] = []
    total = 0.0
    for frametime, busy in zip(frametimes, gpu_busy, strict=True):
        bucket_ft.append(frametime)
        bucket_busy.append(busy)
        total += frametime
        if total >= _BOUND_BUCKET_MS:
            _count_bucket(counts, bucket_ft, bucket_busy)
            bucket_ft = []
            bucket_busy = []
            total = 0.0
    if bucket_ft:
        _count_bucket(counts, bucket_ft, bucket_busy)
    counted = sum(counts.values())
    if counted == 0:
        return None
    return BoundShares(
        gpu=counts[BoundState.GPU] / counted,
        cpu=counts[BoundState.CPU] / counted,
        balanced=counts[BoundState.BALANCED] / counted,
    )


def _count_bucket(
    counts: dict[BoundState, int],
    frametimes: Sequence[float],
    gpu_busy: Sequence[float | None],
) -> None:
    # window_ms covers the whole bucket, so it is one window rather than the last second.
    state = bound_state(frametimes, gpu_busy, window_ms=10**9)
    if state is not None:
        counts[state] += 1


def _max_finite(values: Iterable[float | None]) -> float | None:
    best: float | None = None
    for value in values:
        if value is None or not math.isfinite(value):
            continue
        if best is None or value > best:
            best = value
    return best

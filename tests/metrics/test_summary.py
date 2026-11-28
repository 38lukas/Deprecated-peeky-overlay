import math

import pytest

from peeky.metrics import (
    BoundShares,
    FrameSample,
    SensorSnapshot,
    Summary,
    stutter_count,
    summarize,
)


def test_hundred_even_frames() -> None:
    samples = [FrameSample(i * 0.01, 10.0) for i in range(100)]
    summary = summarize(samples)
    # 100 × 10 ms = 1 s, 100 FPS. Slowest 1% is one 10 ms frame → 100 FPS.
    assert summary.duration_s == pytest.approx(1.0)
    assert summary.avg_fps == pytest.approx(100.0)
    assert summary.one_percent_low == pytest.approx(100.0)
    assert summary.point_one_percent_low is None
    assert summary.stutters_per_minute == 0.0
    assert summary.bounds is None
    assert summary.max_gpu_temp_c is None
    assert summary.max_cpu_temp_c is None


def test_one_slow_frame_sets_one_percent_low() -> None:
    samples = [FrameSample(0.0, 10.0) for _ in range(99)]
    samples.append(FrameSample(0.0, 100.0))
    summary = summarize(samples)
    # 990 + 100 = 1090 ms. Slowest 1% is the single 100 ms frame → 10 FPS.
    assert summary.duration_s == pytest.approx(1.09)
    assert summary.avg_fps == pytest.approx(1000 * 100 / 1090)
    assert summary.one_percent_low == pytest.approx(10.0)


def test_under_100_frames_one_percent_low_is_none() -> None:
    summary = summarize([FrameSample(0.0, 10.0) for _ in range(50)])
    assert summary.one_percent_low is None
    assert summary.point_one_percent_low is None


def test_thousand_even_frames_point_one_percent_low() -> None:
    summary = summarize([FrameSample(0.0, 10.0) for _ in range(1000)])
    # Slowest 0.1% is one 10 ms frame → 100 FPS.
    assert summary.point_one_percent_low == pytest.approx(100.0)


def test_even_frames_have_zero_stutters_per_minute() -> None:
    summary = summarize([FrameSample(0.0, 16.7) for _ in range(120)])
    assert summary.stutters_per_minute == 0.0


def test_one_stutter_per_minute_uses_duration() -> None:
    # 10 valid predecessors (median 10 ms). 30 ms is > 2 × 10 ms and > 25 ms → one stutter.
    frametimes = [10.0] * 10 + [30.0]
    assert stutter_count(frametimes) == 1
    summary = summarize([FrameSample(0.0, frametime) for frametime in frametimes])
    duration_s = 130 / 1000
    assert summary.duration_s == pytest.approx(duration_s)
    assert summary.stutters_per_minute == pytest.approx(1 / (duration_s / 60))


def test_bound_shares_follow_one_second_buckets() -> None:
    frame_ms = 16.7
    per_bucket = 60
    # 59 × 16.7 ms = 985.3 ms stays under 1000; the 60th frame closes the bucket.
    assert (per_bucket - 1) * frame_ms < 1000.0
    assert per_bucket * frame_ms >= 1000.0
    gpu_buckets = 2
    cpu_buckets = 1
    samples = [
        FrameSample(i * frame_ms / 1000, frame_ms, gpu_busy_ms=15.9)
        for i in range(per_bucket * gpu_buckets)
    ] + [
        FrameSample(i * frame_ms / 1000, frame_ms, gpu_busy_ms=8.0)
        for i in range(per_bucket * cpu_buckets)
    ]
    summary = summarize(samples)
    assert summary.bounds is not None
    assert summary.bounds.gpu == pytest.approx(2 / 3)
    assert summary.bounds.cpu == pytest.approx(1 / 3)
    assert summary.bounds.balanced == 0


def test_short_trailing_bucket_is_kept() -> None:
    samples = [FrameSample(i * 0.0167, 16.7, gpu_busy_ms=15.9) for i in range(10)]
    assert summarize(samples).bounds == BoundShares(gpu=1.0, cpu=0.0, balanced=0.0)


def test_max_temperatures_ignore_missing_not_zero() -> None:
    summary = summarize(
        [],
        [
            SensorSnapshot(gpu_temp_c=None, cpu_temp_c=None),
            SensorSnapshot(gpu_temp_c=0.0, cpu_temp_c=math.nan),
            SensorSnapshot(gpu_temp_c=83.0, cpu_temp_c=0.0),
            SensorSnapshot(gpu_temp_c=math.inf, cpu_temp_c=70.0),
        ],
    )
    assert summary.max_gpu_temp_c == 83.0
    assert summary.max_cpu_temp_c == 70.0
    only_zero = summarize([], [SensorSnapshot(gpu_temp_c=0.0, cpu_temp_c=0.0)])
    assert only_zero.max_gpu_temp_c == 0.0
    assert only_zero.max_cpu_temp_c == 0.0


def test_duration_override_is_used_for_fps() -> None:
    samples = [FrameSample(i * 0.01, 10.0) for i in range(100)]
    summary = summarize(samples, duration_s=4.0)
    # Frametimes sum to 1 s, but the passed duration wins: 100 frames / 4 s = 25 FPS.
    assert summary.duration_s == 4.0
    assert summary.avg_fps == pytest.approx(25.0)
    # Lows stay on the frames and are not pulled down to the average.
    assert summary.one_percent_low == pytest.approx(100.0)


def test_duration_override_without_frames() -> None:
    summary = summarize([], duration_s=12.0)
    assert summary.duration_s == 12.0
    assert summary.avg_fps is None
    assert summary.one_percent_low is None
    assert summary.stutters_per_minute == 0.0


def test_invalid_frametimes_are_ignored() -> None:
    samples = [
        FrameSample(0.0, 0.0),
        FrameSample(0.0, -1.0),
        FrameSample(0.0, math.nan),
        FrameSample(0.0, math.inf),
        FrameSample(0.0, 10.0),
    ]
    summary = summarize(samples)
    assert summary.duration_s == pytest.approx(0.01)
    assert summary.avg_fps == pytest.approx(100.0)
    assert summary.one_percent_low is None


def test_empty_is_all_none() -> None:
    assert summarize([]) == Summary(
        duration_s=None,
        avg_fps=None,
        one_percent_low=None,
        point_one_percent_low=None,
        stutters_per_minute=None,
        bounds=None,
        max_gpu_temp_c=None,
        max_cpu_temp_c=None,
    )

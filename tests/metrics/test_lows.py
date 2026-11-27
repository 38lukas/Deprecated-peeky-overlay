import math

import pytest

from peeky.metrics import (
    cap_to_fps,
    fps_last_second,
    low_fps,
    one_percent_low,
    point_one_percent_low,
)


def test_one_slow_frame_in_a_hundred() -> None:
    frametimes = [10.0] * 99 + [100.0]
    # Average over all 100 frames (1090 ms) ≈ 91.7 FPS. The default 1-s window would stop
    # at 1000 ms (91 frames → 91 FPS), so the window is widened to cover every frame.
    assert fps_last_second(frametimes, window_ms=2000.0) == pytest.approx(91.7, abs=0.05)
    assert one_percent_low(frametimes) == pytest.approx(10.0)


def test_ceil_of_exact_fraction_takes_one_frame() -> None:
    # ceil(100 × 0.01) and ceil(1000 × 0.001) must be 1, not 2 by float noise.
    assert low_fps([10.0] * 98 + [50.0, 100.0], 0.01) == pytest.approx(10.0)
    frametimes = [10.0] * 998 + [50.0, 100.0]
    assert point_one_percent_low(frametimes) == pytest.approx(10.0)


def test_slowest_frames_are_averaged() -> None:
    # 200 frames → ceil(2) = 2 slowest: 40 and 60 → mean 50 ms → 20 FPS.
    frametimes = [10.0] * 198 + [40.0, 60.0]
    assert one_percent_low(frametimes) == pytest.approx(20.0)


def test_partial_fraction_rounds_up() -> None:
    # 150 frames → ceil(1.5) = 2.
    frametimes = [10.0] * 148 + [40.0, 60.0]
    assert one_percent_low(frametimes) == pytest.approx(20.0)


def test_under_100_frames_one_percent_is_none() -> None:
    assert one_percent_low([10.0] * 99) is None
    assert one_percent_low([]) is None


def test_under_1000_frames_point_one_percent_is_none() -> None:
    assert point_one_percent_low([10.0] * 999) is None
    assert point_one_percent_low([10.0] * 1000) == pytest.approx(100.0)


def test_invalid_values_are_ignored() -> None:
    bad = [0.0, -5.0, math.nan, math.inf]
    frametimes = [10.0] * 99 + bad + [100.0]
    assert one_percent_low(frametimes) == pytest.approx(10.0)
    # Invalid values do not count towards the minimum.
    assert one_percent_low([10.0] * 99 + bad) is None


def test_one_percent_uses_only_newest_1000() -> None:
    # A very slow old frame outside the 1000-frame window does not count.
    frametimes = [500.0] + [10.0] * 1000
    assert one_percent_low(frametimes) == pytest.approx(100.0)


def test_point_one_percent_uses_newest_10000() -> None:
    frametimes = [500.0] + [10.0] * 10_000
    assert point_one_percent_low(frametimes) == pytest.approx(100.0)
    frametimes = [500.0] + [10.0] * 9_999
    # 10 000 frames → 10 slowest: 500 + 9 × 10 = 590 / 10 = 59 ms
    assert point_one_percent_low(frametimes) == pytest.approx(1000 / 59)


def test_low_is_never_above_average_fps() -> None:
    frametimes = [8.0, 12.0, 9.0, 30.0, 7.0] * 40
    low = one_percent_low(frametimes)
    avg = fps_last_second(frametimes)
    assert low is not None and avg is not None
    assert low <= avg


def test_cap_to_fps() -> None:
    assert cap_to_fps(45.0, 60.0) == 45.0
    assert cap_to_fps(12.0, 8.0) == 8.0  # 1%-low above the FPS is shown as the FPS
    assert cap_to_fps(None, 60.0) is None
    assert cap_to_fps(45.0, None) == 45.0
    assert cap_to_fps(None, None) is None


def test_one_percent_low_above_fps_at_low_frame_rates_is_capped() -> None:
    # 1000 frames at 100 FPS, then 5 frames at 5 FPS: the last second holds 5 frames,
    # the slowest 10 of the last 1000 include 5 fast ones, so the raw 1%-low > FPS.
    frametimes = [10.0] * 1000 + [200.0] * 5
    fps = fps_last_second(frametimes)
    low = one_percent_low(frametimes)
    assert fps is not None and low is not None
    assert low > fps
    assert cap_to_fps(low, fps) == fps

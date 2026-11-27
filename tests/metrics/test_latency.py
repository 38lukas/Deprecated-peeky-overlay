import math

import pytest

from peeky.metrics import pc_latency_ms


def test_median_of_last_second() -> None:
    # 200 old frames with 50 ms latency, then exactly one second (100 × 10 ms) with
    # latencies 20/22/30 cycling: only the last second counts.
    latencies = [50.0] * 200 + [20.0, 22.0, 30.0, 22.0] * 25
    frametimes = [10.0] * 300
    assert pc_latency_ms(latencies, frametimes) == pytest.approx(22.0)


def test_single_outlier_does_not_move_the_value() -> None:
    latencies = [21.0] * 59 + [90.0]
    assert pc_latency_ms(latencies, [16.7] * 60) == pytest.approx(21.0)


def test_missing_and_invalid_latencies_are_ignored() -> None:
    latencies = [None, 18.0, math.nan, 0.0, -3.0, math.inf, 24.0]
    assert pc_latency_ms(latencies, [10.0] * 7) == pytest.approx(21.0)


def test_no_valid_latency_is_none() -> None:
    assert pc_latency_ms([None] * 10, [10.0] * 10) is None
    assert pc_latency_ms([], []) is None


def test_window_uses_frametimes_and_skips_bad_ones() -> None:
    # Newest frame is 1000 ms long: the window ends there, older latencies do not count.
    assert pc_latency_ms([10.0, 10.0, 40.0], [10.0, 10.0, 1000.0]) == pytest.approx(40.0)
    # An unusable frametime does not end or fill the window.
    assert pc_latency_ms([10.0, 30.0], [10.0, math.nan]) == pytest.approx(10.0)


def test_length_mismatch_raises() -> None:
    with pytest.raises(ValueError):
        pc_latency_ms([10.0], [10.0, 10.0])

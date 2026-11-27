import math

import pytest

from peeky.metrics import BoundState, bound_state


def test_gpu_busy_almost_full_is_gpu_bound() -> None:
    assert bound_state([16.7] * 60, [15.9] * 60) is BoundState.GPU


def test_gpu_busy_half_is_cpu_bound() -> None:
    assert bound_state([16.7] * 60, [8.0] * 60) is BoundState.CPU


def test_gpu_busy_in_between_is_balanced() -> None:
    assert bound_state([16.7] * 60, [13.0] * 60) is BoundState.BALANCED


def test_all_gpu_busy_missing_is_none() -> None:
    assert bound_state([16.7] * 60, [None] * 60) is None
    assert bound_state([], []) is None


def test_thresholds_are_inclusive() -> None:
    assert bound_state([10.0] * 100, [9.0] * 100) is BoundState.GPU
    assert bound_state([10.0] * 100, [7.5] * 100) is BoundState.CPU


def test_only_the_newest_second_counts() -> None:
    # 2 s of CPU-bound frames, then 1 s of GPU-bound frames.
    frametimes = [10.0] * 300
    gpu_busy: list[float | None] = [5.0] * 200 + [9.5] * 100
    assert bound_state(frametimes, gpu_busy) is BoundState.GPU


def test_missing_and_invalid_entries_are_skipped() -> None:
    frametimes = [16.7] * 60 + [0.0, math.nan]
    gpu_busy: list[float | None] = [15.9, None, 0.0, math.nan] * 15 + [15.0, 15.0]
    assert bound_state(frametimes, gpu_busy) is BoundState.GPU


def test_median_ignores_outliers() -> None:
    gpu_busy: list[float | None] = [15.9] * 50 + [1.0] * 10
    assert bound_state([16.7] * 60, gpu_busy) is BoundState.GPU


def test_lengths_must_match() -> None:
    with pytest.raises(ValueError):
        bound_state([16.7] * 3, [15.0] * 2)

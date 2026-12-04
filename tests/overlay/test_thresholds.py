"""Colour levels (M8.4). No Qt. "—" is a missing value: None, NaN or ±infinity."""

import math

import pytest

from peeky.overlay.thresholds import (
    Level,
    Thresholds,
    cpu_temperature_level,
    fps_level,
    gpu_temperature_level,
    low_level,
    stutter_level,
)

LIMITS = Thresholds()
GPU_BAD = 83
CPU_BAD = 90


@pytest.mark.parametrize(
    ("fps", "previous", "level"),
    [
        (59, None, Level.WARN),
        (60, None, Level.WARN),
        (30, None, Level.BAD),
        (29, None, Level.BAD),
        (62, None, Level.GOOD),
        (0, None, Level.BAD),
        (None, None, Level.NEUTRAL),
        (61, Level.WARN, Level.WARN),
        (61.8, Level.WARN, Level.WARN),
        (60 * 1.03, Level.WARN, Level.WARN),
        (61.9, Level.WARN, Level.GOOD),
        (59.5, Level.GOOD, Level.WARN),
        (60, Level.GOOD, Level.WARN),
        (60.5, Level.GOOD, Level.GOOD),
        (30.5, Level.BAD, Level.BAD),
        (31, Level.BAD, Level.WARN),
        (62, Level.BAD, Level.GOOD),
        (45, Level.BAD, Level.WARN),
        (62, Level.NEUTRAL, Level.GOOD),
    ],
)
def test_fps_absolute(fps: float | None, previous: Level | None, level: Level) -> None:
    assert fps_level(fps, LIMITS, previous) is level


@pytest.mark.parametrize(
    ("low", "fps", "previous", "level"),
    [
        (50, 100, None, Level.BAD),
        (75, 100, None, Level.WARN),
        (90, 100, None, Level.GOOD),
        (76, 100, Level.WARN, Level.WARN),
        (78, 100, Level.WARN, Level.GOOD),
        (75, 100, Level.GOOD, Level.WARN),
        (None, 100, None, Level.NEUTRAL),
        (50, None, None, Level.NEUTRAL),
        (50, 0, None, Level.NEUTRAL),
        (50, -5, Level.BAD, Level.NEUTRAL),
    ],
)
def test_low_ratio(
    low: float | None, fps: float | None, previous: Level | None, level: Level
) -> None:
    assert low_level(low, fps, LIMITS, previous) is level


def test_gpu_temperature() -> None:
    assert gpu_temperature_level(80, LIMITS, GPU_BAD) is Level.WARN
    assert gpu_temperature_level(83, LIMITS, GPU_BAD) is Level.BAD
    assert gpu_temperature_level(79, LIMITS, GPU_BAD) is Level.GOOD
    assert gpu_temperature_level(None, LIMITS, GPU_BAD) is Level.NEUTRAL
    assert gpu_temperature_level(82, LIMITS, GPU_BAD, Level.BAD) is Level.BAD
    assert gpu_temperature_level(80, LIMITS, GPU_BAD, Level.BAD) is Level.WARN
    assert gpu_temperature_level(77, LIMITS, GPU_BAD, Level.BAD) is Level.GOOD
    assert gpu_temperature_level(80, LIMITS, GPU_BAD, Level.GOOD) is Level.WARN
    assert gpu_temperature_level(83, LIMITS, GPU_BAD, Level.GOOD) is Level.BAD


def test_cpu_temperature() -> None:
    assert cpu_temperature_level(85, LIMITS, CPU_BAD) is Level.WARN
    assert cpu_temperature_level(84, LIMITS, CPU_BAD) is Level.GOOD
    assert cpu_temperature_level(90, LIMITS, CPU_BAD) is Level.BAD
    assert cpu_temperature_level(88, LIMITS, CPU_BAD, Level.BAD) is Level.BAD
    assert cpu_temperature_level(87, LIMITS, CPU_BAD, Level.BAD) is Level.WARN


def test_stutter() -> None:
    assert stutter_level(3, LIMITS) is Level.WARN
    assert stutter_level(10, LIMITS) is Level.BAD
    assert stutter_level(2, LIMITS) is Level.GOOD
    assert stutter_level(None, LIMITS) is Level.NEUTRAL
    assert stutter_level(0, LIMITS) is Level.GOOD
    assert stutter_level(2, LIMITS, Level.WARN) is Level.GOOD
    assert stutter_level(3 * 0.97, LIMITS, Level.WARN) is Level.WARN
    assert stutter_level(9, LIMITS, Level.BAD) is Level.WARN
    assert stutter_level(3, LIMITS, Level.GOOD) is Level.WARN
    assert stutter_level(10, LIMITS, Level.GOOD) is Level.BAD


@pytest.mark.parametrize("value", [None, math.nan, math.inf, -math.inf])
def test_missing_is_neutral_even_with_previous(value: float | None) -> None:
    assert fps_level(value, LIMITS, Level.GOOD) is Level.NEUTRAL
    assert low_level(value, 100, LIMITS, Level.WARN) is Level.NEUTRAL
    assert low_level(80, value, LIMITS, Level.BAD) is Level.NEUTRAL
    assert gpu_temperature_level(value, LIMITS, GPU_BAD, Level.BAD) is Level.NEUTRAL
    assert cpu_temperature_level(value, LIMITS, CPU_BAD, Level.WARN) is Level.NEUTRAL
    assert stutter_level(value, LIMITS, Level.GOOD) is Level.NEUTRAL

"""Colour levels (M8.4). No Qt. "—" is a missing value: None, NaN or ±infinity."""

import math

import pytest

from peeky.overlay.thresholds import (
    Level,
    cpu_temperature_level,
    fps_level,
    gpu_temperature_level,
    low_level,
    stutter_level,
)
from peeky.settings.style import OverlayStyle

STYLE = OverlayStyle()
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
    assert fps_level(fps, STYLE, previous) is level


def test_fps_relative_to_hz() -> None:
    style = OverlayStyle(fps_relative_to_hz=True)
    assert fps_level(57, style, refresh_hz=60) is Level.WARN
    assert fps_level(40, style, refresh_hz=60) is Level.WARN  # red boundary stays 30
    assert fps_level(30, style, refresh_hz=60) is Level.BAD
    assert fps_level(59, style, Level.WARN, refresh_hz=60) is Level.GOOD
    assert fps_level(57, style, Level.GOOD, refresh_hz=60) is Level.WARN
    # 95 % of 144 is 136.8, which is still warn. Green needs past 136.8 * 1.03.
    assert fps_level(136, style, refresh_hz=144) is Level.WARN
    assert fps_level(140, style, Level.WARN, refresh_hz=144) is Level.WARN
    assert fps_level(141, style, Level.WARN, refresh_hz=144) is Level.GOOD


def test_fps_disabled_limits() -> None:
    assert fps_level(20, OverlayStyle(fps_bad_enabled=False)) is Level.WARN
    warn_off = OverlayStyle(fps_warn_enabled=False)
    assert fps_level(50, warn_off) is Level.GOOD
    assert fps_level(20, warn_off) is Level.BAD
    both_off = OverlayStyle(fps_bad_enabled=False, fps_warn_enabled=False)
    assert fps_level(10, both_off) is Level.NEUTRAL
    assert fps_level(10, both_off, Level.BAD) is Level.NEUTRAL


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
    assert low_level(low, fps, STYLE, previous) is level


def test_gpu_temperature() -> None:
    assert gpu_temperature_level(80, STYLE, GPU_BAD) is Level.WARN
    assert gpu_temperature_level(83, STYLE, GPU_BAD) is Level.BAD
    assert gpu_temperature_level(79, STYLE, GPU_BAD) is Level.GOOD
    assert gpu_temperature_level(None, STYLE, GPU_BAD) is Level.NEUTRAL
    assert gpu_temperature_level(82, STYLE, GPU_BAD, Level.BAD) is Level.BAD
    assert gpu_temperature_level(80, STYLE, GPU_BAD, Level.BAD) is Level.WARN
    assert gpu_temperature_level(77, STYLE, GPU_BAD, Level.BAD) is Level.GOOD
    assert gpu_temperature_level(80, STYLE, GPU_BAD, Level.GOOD) is Level.WARN
    assert gpu_temperature_level(83, STYLE, GPU_BAD, Level.GOOD) is Level.BAD
    bad_off = OverlayStyle(temp_bad_enabled=False)
    assert gpu_temperature_level(100, bad_off, GPU_BAD) is Level.WARN
    warn_off = OverlayStyle(temp_warn_enabled=False)
    assert gpu_temperature_level(81, warn_off, GPU_BAD) is Level.GOOD
    assert gpu_temperature_level(83, warn_off, GPU_BAD) is Level.BAD


def test_cpu_temperature() -> None:
    assert cpu_temperature_level(85, STYLE, CPU_BAD) is Level.WARN
    assert cpu_temperature_level(84, STYLE, CPU_BAD) is Level.GOOD
    assert cpu_temperature_level(90, STYLE, CPU_BAD) is Level.BAD
    assert cpu_temperature_level(88, STYLE, CPU_BAD, Level.BAD) is Level.BAD
    assert cpu_temperature_level(87, STYLE, CPU_BAD, Level.BAD) is Level.WARN


def test_stutter() -> None:
    assert stutter_level(3, STYLE) is Level.WARN
    assert stutter_level(10, STYLE) is Level.BAD
    assert stutter_level(2, STYLE) is Level.GOOD
    assert stutter_level(None, STYLE) is Level.NEUTRAL
    assert stutter_level(0, STYLE) is Level.GOOD
    assert stutter_level(2, STYLE, Level.WARN) is Level.GOOD
    assert stutter_level(3 * 0.97, STYLE, Level.WARN) is Level.WARN
    assert stutter_level(9, STYLE, Level.BAD) is Level.WARN
    assert stutter_level(3, STYLE, Level.GOOD) is Level.WARN
    assert stutter_level(10, STYLE, Level.GOOD) is Level.BAD


@pytest.mark.parametrize("value", [None, math.nan, math.inf, -math.inf])
def test_missing_is_neutral_even_with_previous(value: float | None) -> None:
    assert fps_level(value, STYLE, Level.GOOD) is Level.NEUTRAL
    assert low_level(value, 100, STYLE, Level.WARN) is Level.NEUTRAL
    assert low_level(80, value, STYLE, Level.BAD) is Level.NEUTRAL
    assert gpu_temperature_level(value, STYLE, GPU_BAD, Level.BAD) is Level.NEUTRAL
    assert cpu_temperature_level(value, STYLE, CPU_BAD, Level.WARN) is Level.NEUTRAL
    assert stutter_level(value, STYLE, Level.GOOD) is Level.NEUTRAL


def test_all_limits_disabled_is_neutral() -> None:
    style = OverlayStyle(
        fps_bad_enabled=False,
        fps_warn_enabled=False,
        low_bad_enabled=False,
        low_warn_enabled=False,
        temp_bad_enabled=False,
        temp_warn_enabled=False,
        stutter_bad_enabled=False,
        stutter_warn_enabled=False,
    )
    assert fps_level(10, style, Level.BAD) is Level.NEUTRAL
    assert low_level(10, 100, style, Level.WARN) is Level.NEUTRAL
    assert gpu_temperature_level(100, style, GPU_BAD, Level.BAD) is Level.NEUTRAL
    assert cpu_temperature_level(100, style, CPU_BAD, Level.GOOD) is Level.NEUTRAL
    assert stutter_level(100, style, Level.BAD) is Level.NEUTRAL

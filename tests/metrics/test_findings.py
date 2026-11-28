import math

import pytest

from peeky.metrics import FrameSample, SensorSnapshot, findings, format_session_time


def _steady(count: int) -> list[FrameSample]:
    return [FrameSample(timestamp_s=i * 0.01, frametime_ms=10.0) for i in range(count)]


def _stutter(timestamp_s: float) -> FrameSample:
    return FrameSample(timestamp_s=timestamp_s, frametime_ms=60.0)


def _sensor(timestamp: float, clock: float, temp: float) -> SensorSnapshot:
    return SensorSnapshot(timestamp=timestamp, gpu_clock_mhz=clock, gpu_temp_c=temp)


def test_even_frames_have_no_findings() -> None:
    assert findings(_steady(40)) == []


def test_three_close_stutters_are_one_cluster() -> None:
    # 30 predecessors of 10 ms: median 10 ms, so 60 ms is a stutter (> 2× and > 25 ms).
    frames = _steady(30) + [_stutter(12.0), _stutter(12.5), _stutter(13.0)]
    result = findings(frames)
    assert len(result) == 1
    assert result[0].offset_s == 12.0
    assert result[0].text == "Stotter-Häufung bei 00:12 (3 Stotterer)"


def test_two_stutters_are_not_a_cluster() -> None:
    frames = _steady(30) + [_stutter(12.0), _stutter(12.5)]
    assert findings(frames) == []


def test_separated_stutter_groups_are_two_findings() -> None:
    frames = _steady(30) + [
        _stutter(12.0),
        _stutter(12.5),
        _stutter(13.0),
        _stutter(20.0),
        _stutter(20.5),
        _stutter(21.0),
    ]
    result = findings(frames)
    assert len(result) == 2
    assert "00:12" in result[0].text
    assert "00:20" in result[1].text
    assert result[0].text == "Stotter-Häufung bei 00:12 (3 Stotterer)"
    assert result[1].text == "Stotter-Häufung bei 00:20 (3 Stotterer)"


def test_clock_drop_at_high_temperature() -> None:
    moment = 23 * 60 + 14
    sensors = [
        _sensor(0, 2000, 60),
        _sensor(10, 2000, 70),
        _sensor(moment, 1640, 84),
        _sensor(moment + 2, 1600, 86),
    ]
    result = findings([], sensors)
    assert len(result) == 1
    assert result[0].offset_s == moment
    assert result[0].text == "bei 23:14 fiel der GPU-Takt um 18 % bei 84 \u00b0C"


def test_single_hot_slow_sample_is_not_a_finding() -> None:
    moment = 23 * 60 + 14
    sensors = [
        _sensor(0, 2000, 60),
        _sensor(10, 2000, 70),
        _sensor(moment, 1640, 84),
    ]
    assert findings([], sensors) == []


def test_clock_drop_below_80_c_is_not_a_finding() -> None:
    sensors = [_sensor(0, 2000, 50), _sensor(10, 1600, 60)]
    assert findings([], sensors) == []


def test_small_clock_drop_while_hot_is_not_a_finding() -> None:
    # 1900 is 5 % under the 2000 MHz peak, still above 85 %.
    sensors = [
        _sensor(0, 2000, 84),
        _sensor(1, 2000, 85),
        _sensor(2, 1900, 86),
        _sensor(3, 1900, 87),
    ]
    assert findings([], sensors) == []


def test_stutter_finding_comes_before_an_earlier_clock_drop() -> None:
    frames = _steady(30) + [_stutter(12.0), _stutter(12.5), _stutter(13.0)]
    sensors = [
        _sensor(0, 2000, 60),
        _sensor(1, 2000, 70),
        _sensor(2, 1640, 84),
        _sensor(3, 1600, 86),
    ]
    result = findings(frames, sensors)
    assert [item.text for item in result] == [
        "Stotter-Häufung bei 00:12 (3 Stotterer)",
        "bei 00:02 fiel der GPU-Takt um 18 % bei 84 \u00b0C",
    ]
    assert result[1].offset_s < result[0].offset_s


@pytest.mark.parametrize(
    ("offset_s", "text"),
    [
        (0, "00:00"),
        (5.9, "00:05"),
        (23 * 60 + 14, "23:14"),
        (3661, "1:01:01"),
        (-1, "00:00"),
        (float("nan"), "00:00"),
    ],
)
def test_format_session_time(offset_s: float, text: str) -> None:
    assert format_session_time(offset_s) == text


def test_format_session_time_rejects_non_finite() -> None:
    assert format_session_time(math.inf) == "00:00"
    assert format_session_time(-math.inf) == "00:00"


def test_empty_input_has_no_findings() -> None:
    assert findings([]) == []
    assert findings([], []) == []

import math

import pytest

from peeky.metrics import format_session_time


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

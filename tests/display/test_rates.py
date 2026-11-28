import math

import pytest

from peeky.display.rates import DEFAULT_REFRESH_HZ, reference_frametime_ms


@pytest.mark.parametrize(
    ("hz", "expected"),
    [(60, 1000 / 60), (144, 1000 / 144), (59.94, 1000 / 59.94), (240.0, 1000 / 240)],
)
def test_reference_frametime(hz: float, expected: float) -> None:
    assert reference_frametime_ms(hz) == pytest.approx(expected)


@pytest.mark.parametrize("hz", [None, 0, -60, math.nan, math.inf])
def test_unknown_hz_falls_back_to_60(hz: float | None) -> None:
    assert reference_frametime_ms(hz) == pytest.approx(1000 / DEFAULT_REFRESH_HZ)

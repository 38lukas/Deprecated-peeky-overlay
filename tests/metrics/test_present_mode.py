import pytest

from peeky.metrics.frames import FrameSample
from peeky.metrics.present_mode import (
    current_present_mode,
    is_exclusive_fullscreen_mode,
    likely_exclusive_fullscreen,
)


@pytest.mark.parametrize(
    "mode",
    [
        "Hardware: Legacy Flip",
        "Hardware: Legacy Copy to front buffer",
        "hardware: legacy flip",
        "Hardware_Legacy_Flip",
        "Hardware_Legacy_Copy_To_FrontBuffer",
        "  Hardware:  Legacy  Flip ",
    ],
)
def test_legacy_modes_are_exclusive(mode: str) -> None:
    assert is_exclusive_fullscreen_mode(mode)


@pytest.mark.parametrize(
    "mode",
    [
        "Hardware: Independent Flip",
        "Hardware Composed: Independent Flip",
        "Composed: Flip",
        "Composed: Copy with GPU GDI",
        "Composed: Copy with CPU GDI",
        "Composed: Composition Atlas",
        "Other",
        "Unknown",
        "",
        None,
    ],
)
def test_other_modes_are_not(mode: str | None) -> None:
    assert not is_exclusive_fullscreen_mode(mode)


def frames(*modes: str | None) -> list[FrameSample]:
    return [FrameSample(float(i), 16.7, present_mode=m) for i, m in enumerate(modes)]


def test_current_mode_is_most_common() -> None:
    sample = frames("Composed: Flip", "Hardware: Legacy Flip", "Hardware: Legacy Flip", None)
    assert current_present_mode(sample) == "Hardware: Legacy Flip"
    assert likely_exclusive_fullscreen(sample) is True


def test_flip_model_is_not_exclusive() -> None:
    assert likely_exclusive_fullscreen(frames(*["Hardware: Independent Flip"] * 5)) is False


def test_no_mode_is_unknown() -> None:
    assert current_present_mode(frames(None, None)) is None
    assert likely_exclusive_fullscreen(frames(None)) is None
    assert likely_exclusive_fullscreen([]) is None

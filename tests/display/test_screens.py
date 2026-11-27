from peeky.display.screens import (
    MonitorArea,
    PixelRect,
    ScreenInfo,
    match_screen,
    placement_rect,
)

# Primary 4K at 150 % (logical 2560×1440), second 1080p at 100 % to its right.
PRIMARY = ScreenInfo(r"\\.\DISPLAY1", PixelRect(0, 0, 2560, 1440), PixelRect(0, 0, 2560, 1392), 1.5)
SECOND = ScreenInfo(
    r"\\.\DISPLAY2", PixelRect(3840, 0, 1920, 1080), PixelRect(3840, 0, 1920, 1040), 1.0
)
SCREENS = [PRIMARY, SECOND]


def area(device: str, monitor: PixelRect, covers: bool = False) -> MonitorArea:
    return MonitorArea(device, monitor, monitor, covers)


def test_match_by_device_name_case_insensitive() -> None:
    assert match_screen(area(r"\\.\display2", PixelRect(0, 0, 1, 1)), SCREENS) == 1


def test_match_by_physical_geometry_with_unscaled_origin() -> None:
    assert match_screen(area("", PixelRect(0, 0, 3840, 2160)), SCREENS) == 0
    assert match_screen(area("", PixelRect(3840, 0, 1920, 1080)), SCREENS) == 1


def test_match_by_geometry_with_scaled_origin() -> None:
    scaled = ScreenInfo("X", PixelRect(1000, 0, 1000, 500), PixelRect(1000, 0, 1000, 500), 2.0)
    assert match_screen(area("", PixelRect(2000, 0, 2000, 1000)), [scaled]) == 0


def test_unknown_device_name_falls_back_to_geometry() -> None:
    assert match_screen(area(r"\\.\DISPLAY9", PixelRect(3840, 0, 1920, 1080)), SCREENS) == 1


def test_geometry_tolerates_rounding() -> None:
    assert match_screen(area("", PixelRect(1, 0, 3841, 2159)), SCREENS) == 0


def test_no_match() -> None:
    assert match_screen(area("", PixelRect(0, 0, 1280, 720)), SCREENS) is None
    assert match_screen(area("", PixelRect(0, 0, 3840, 2160)), []) is None


def test_placement_rect_fullscreen_uses_whole_screen() -> None:
    assert placement_rect(PRIMARY, covers_monitor=True) == PixelRect(0, 0, 2560, 1440)
    assert placement_rect(PRIMARY, covers_monitor=False) == PixelRect(0, 0, 2560, 1392)


def test_screen_named_after_display_falls_back_to_geometry() -> None:
    # Seen with PySide6 6.12: one screen is called by its monitor name, not \.\DISPLAYn.
    named = ScreenInfo("27G2G8", PixelRect(0, 0, 1920, 1080), PixelRect(0, 0, 1920, 1040), 1.0)
    assert match_screen(area(r"\.\DISPLAY5", PixelRect(0, 0, 1920, 1080)), [named]) == 0

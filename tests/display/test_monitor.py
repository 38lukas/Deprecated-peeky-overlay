import pytest

from peeky.display import monitor
from peeky.display.monitor import covers, monitor_area
from peeky.display.screens import MonitorArea, PixelRect

MON = PixelRect(0, 0, 1920, 1080)


def test_covers() -> None:
    assert covers(PixelRect(0, 0, 1920, 1080), MON)
    assert covers(PixelRect(-8, -8, 1936, 1096), MON)
    assert not covers(PixelRect(-8, -8, 1936, 1048), MON)  # maximized above the taskbar
    assert not covers(PixelRect(100, 100, 800, 600), MON)


def fake_win32(monkeypatch: pytest.MonkeyPatch, window: tuple[int, int, int, int]) -> None:
    info = {
        "Monitor": (1920, 0, 4480, 1440),
        "Work": (1920, 0, 4480, 1392),
        "Device": r"\\.\DISPLAY2",
        "Flags": 0,
    }
    monkeypatch.setattr(monitor.win32gui, "IsWindow", lambda h: True)
    monkeypatch.setattr(monitor.win32gui, "GetWindowRect", lambda h: window)
    monkeypatch.setattr(monitor.win32api, "MonitorFromWindow", lambda h, flags: 77)
    monkeypatch.setattr(monitor.win32api, "GetMonitorInfo", lambda h: info)


def test_monitor_area_fullscreen_game(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_win32(monkeypatch, (1920, 0, 4480, 1440))
    assert monitor_area(5) == MonitorArea(
        r"\\.\DISPLAY2", PixelRect(1920, 0, 2560, 1440), PixelRect(1920, 0, 2560, 1392), True
    )


def test_monitor_area_windowed_game(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_win32(monkeypatch, (2000, 100, 3000, 900))
    result = monitor_area(5)
    assert result is not None and not result.covers_monitor


def test_gone_window_gives_none(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(monitor.win32gui, "IsWindow", lambda h: False)
    assert monitor_area(5) is None


def test_win32_error_gives_none(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_win32(monkeypatch, (0, 0, 1, 1))

    def fail(h: int) -> None:
        raise OSError("boom")

    monkeypatch.setattr(monitor.win32gui, "GetWindowRect", fail)
    assert monitor_area(5) is None


def test_real_desktop_window_has_a_monitor() -> None:
    import win32gui

    result = monitor_area(win32gui.GetDesktopWindow())
    assert result is not None and result.monitor.w > 0 and result.monitor.h > 0

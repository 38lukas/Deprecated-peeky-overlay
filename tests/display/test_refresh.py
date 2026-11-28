from types import SimpleNamespace

import pytest

from peeky.display import refresh
from peeky.display.refresh import device_refresh_rate_hz, refresh_rate_hz


def fake_win32(
    monkeypatch: pytest.MonkeyPatch, frequency: int, device: str = r"\\.\DISPLAY2"
) -> dict[str, object]:
    seen: dict[str, object] = {}

    def enum(dev: str, mode: int) -> SimpleNamespace:
        seen["device"], seen["mode"] = dev, mode
        return SimpleNamespace(DisplayFrequency=frequency)

    monkeypatch.setattr(refresh.win32gui, "IsWindow", lambda h: True)
    monkeypatch.setattr(refresh.win32api, "MonitorFromWindow", lambda h, flags: 77)
    monkeypatch.setattr(refresh.win32api, "GetMonitorInfo", lambda h: {"Device": device})
    monkeypatch.setattr(refresh.win32api, "EnumDisplaySettings", enum)
    return seen


def test_refresh_rate_of_window_monitor(monkeypatch: pytest.MonkeyPatch) -> None:
    seen = fake_win32(monkeypatch, 144)
    assert refresh_rate_hz(5) == 144
    assert seen == {"device": r"\\.\DISPLAY2", "mode": refresh.win32con.ENUM_CURRENT_SETTINGS}


@pytest.mark.parametrize("frequency", [0, 1])
def test_hardware_default_is_unknown(monkeypatch: pytest.MonkeyPatch, frequency: int) -> None:
    fake_win32(monkeypatch, frequency)
    assert refresh_rate_hz(5) is None


def test_gone_window_gives_none(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(refresh.win32gui, "IsWindow", lambda h: False)
    assert refresh_rate_hz(5) is None


def test_missing_device_gives_none(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_win32(monkeypatch, 144, device="")
    assert refresh_rate_hz(5) is None


def test_win32_error_gives_none(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_win32(monkeypatch, 144)

    def fail(dev: str, mode: int) -> None:
        raise OSError("boom")

    monkeypatch.setattr(refresh.win32api, "EnumDisplaySettings", fail)
    assert device_refresh_rate_hz(r"\\.\DISPLAY1") is None
    assert refresh_rate_hz(5) is None


def test_real_desktop_window_has_a_rate() -> None:
    import win32gui

    hz = refresh_rate_hz(win32gui.GetDesktopWindow())
    assert hz is None or hz >= 2

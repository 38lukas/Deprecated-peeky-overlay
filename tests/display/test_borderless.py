import pytest
import win32con

from peeky.display import borderless
from peeky.display.borderless import BorderlessWindow
from peeky.display.screens import MonitorArea, PixelRect
from peeky.display.styles import to_signed32

MONITOR = PixelRect(1920, 0, 2560, 1440)
STYLE = win32con.WS_OVERLAPPEDWINDOW | win32con.WS_VISIBLE
EX_STYLE = win32con.WS_EX_WINDOWEDGE | win32con.WS_EX_APPWINDOW


class FakeWindow:
    def __init__(self) -> None:
        self.alive = True
        self.longs = {win32con.GWL_STYLE: to_signed32(STYLE), win32con.GWL_EXSTYLE: EX_STYLE}
        self.rect = (2000, 100, 3000, 900)
        self.pos_calls: list[tuple[int, int, int, int, int]] = []

    def set_pos(self, hwnd: int, after: int, x: int, y: int, w: int, h: int, flags: int) -> None:
        self.pos_calls.append((x, y, w, h, flags))
        self.rect = (x, y, x + w, y + h)

    def set_long(self, hwnd: int, index: int, value: int) -> int:
        assert -0x80000000 <= value <= 0x7FFFFFFF  # pywin32 wants signed 32-bit
        self.longs[index] = value
        return 0


@pytest.fixture
def window(monkeypatch: pytest.MonkeyPatch) -> FakeWindow:
    fake = FakeWindow()
    monkeypatch.setattr(borderless.win32gui, "IsWindow", lambda h: fake.alive)
    monkeypatch.setattr(borderless.win32gui, "GetWindowLong", lambda h, i: fake.longs[i])
    monkeypatch.setattr(borderless.win32gui, "SetWindowLong", fake.set_long)
    monkeypatch.setattr(borderless.win32gui, "GetWindowRect", lambda h: fake.rect)
    monkeypatch.setattr(borderless.win32gui, "SetWindowPos", fake.set_pos)
    monkeypatch.setattr(
        borderless,
        "monitor_area",
        lambda h: MonitorArea(r"\\.\DISPLAY2", MONITOR, MONITOR, False),
    )
    return fake


def test_apply_and_restore(window: FakeWindow) -> None:
    target = BorderlessWindow(5)
    assert target.can_apply()
    assert target.apply()
    assert target.applied
    assert window.longs[win32con.GWL_STYLE] == win32con.WS_VISIBLE
    assert window.longs[win32con.GWL_EXSTYLE] == win32con.WS_EX_APPWINDOW
    x, y, w, h, flags = window.pos_calls[-1]
    assert (x, y, w, h) == (1920, 0, 2560, 1440)
    assert flags & win32con.SWP_FRAMECHANGED
    assert flags & win32con.SWP_NOACTIVATE

    assert not target.apply()  # already applied: the original stays remembered
    assert target.restore()
    assert not target.applied
    assert window.longs[win32con.GWL_STYLE] == STYLE
    assert window.longs[win32con.GWL_EXSTYLE] == EX_STYLE
    assert window.rect == (2000, 100, 3000, 900)
    assert window.pos_calls[-1][4] & win32con.SWP_FRAMECHANGED
    assert not target.restore()


def test_not_windowed_is_left_alone(window: FakeWindow) -> None:
    window.longs[win32con.GWL_STYLE] = to_signed32(0x80000000 | win32con.WS_VISIBLE)
    target = BorderlessWindow(5)
    assert not target.can_apply()
    assert not target.apply()
    assert window.pos_calls == []


def test_gone_window(window: FakeWindow) -> None:
    target = BorderlessWindow(5)
    assert target.apply()
    window.alive = False
    assert not target.restore()
    assert not target.applied
    assert not target.apply()


def test_set_failure_reports_false(window: FakeWindow, monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*args: object) -> None:
        raise OSError("access denied")

    monkeypatch.setattr(borderless.win32gui, "SetWindowPos", fail)
    target = BorderlessWindow(5)
    assert not target.apply()
    assert not target.applied

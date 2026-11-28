import win32con

from peeky.display.styles import (
    FRAME_EX_STYLES,
    FRAME_STYLES,
    borderless_style,
    is_windowed,
    to_signed32,
    to_unsigned32,
)

WS_POPUP = 0x80000000
WS_VISIBLE = 0x10000000
WS_CLIPSIBLINGS = 0x04000000


def test_constants_match_win32con() -> None:
    assert FRAME_STYLES == (
        win32con.WS_CAPTION
        | win32con.WS_THICKFRAME
        | win32con.WS_SYSMENU
        | win32con.WS_MINIMIZEBOX
        | win32con.WS_MAXIMIZEBOX
    )
    assert FRAME_EX_STYLES == (
        win32con.WS_EX_DLGMODALFRAME
        | win32con.WS_EX_CLIENTEDGE
        | win32con.WS_EX_STATICEDGE
        | win32con.WS_EX_WINDOWEDGE
    )


def test_overlapped_window_loses_frame_keeps_rest() -> None:
    style = win32con.WS_OVERLAPPEDWINDOW | WS_VISIBLE | WS_CLIPSIBLINGS
    ex_style = win32con.WS_EX_WINDOWEDGE | win32con.WS_EX_CLIENTEDGE | win32con.WS_EX_APPWINDOW
    new_style, new_ex = borderless_style(style, ex_style)
    assert new_style == WS_VISIBLE | WS_CLIPSIBLINGS
    assert new_ex == win32con.WS_EX_APPWINDOW


def test_signed_input_keeps_popup_bit() -> None:
    style = to_signed32(WS_POPUP | WS_VISIBLE | win32con.WS_CAPTION)
    assert style < 0
    new_style, _ = borderless_style(style, 0)
    assert new_style == WS_POPUP | WS_VISIBLE


def test_already_borderless_unchanged() -> None:
    assert borderless_style(WS_POPUP | WS_VISIBLE, 0) == (WS_POPUP | WS_VISIBLE, 0)


def test_is_windowed() -> None:
    assert is_windowed(win32con.WS_OVERLAPPEDWINDOW | WS_VISIBLE)
    assert is_windowed(win32con.WS_CAPTION)
    assert is_windowed(win32con.WS_THICKFRAME)
    assert not is_windowed(WS_POPUP | WS_VISIBLE)
    assert not is_windowed(to_signed32(WS_POPUP | WS_VISIBLE))


def test_signed_unsigned_round_trip() -> None:
    assert to_signed32(0x80000000) == -0x80000000
    assert to_signed32(0x7FFFFFFF) == 0x7FFFFFFF
    assert to_unsigned32(-1) == 0xFFFFFFFF
    assert to_unsigned32(to_signed32(0x90CF0000)) == 0x90CF0000

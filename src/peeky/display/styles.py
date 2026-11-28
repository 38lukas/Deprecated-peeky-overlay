"""Window style bit masks for forcing borderless (M9.2). Pure: no Windows calls.

``display.borderless`` reads and writes the styles; this module only decides the bits.
Values from ``WinUser.h``. ``GetWindowLong`` returns a signed 32-bit value (``WS_POPUP``
makes it negative), so the functions work on the unsigned form and ``to_signed32``
converts back for ``SetWindowLong``.
"""

from __future__ import annotations

WS_CAPTION = 0x00C00000  # WS_BORDER | WS_DLGFRAME
WS_THICKFRAME = 0x00040000
WS_SYSMENU = 0x00080000
WS_MINIMIZEBOX = 0x00020000
WS_MAXIMIZEBOX = 0x00010000

WS_EX_DLGMODALFRAME = 0x00000001
WS_EX_WINDOWEDGE = 0x00000100
WS_EX_CLIENTEDGE = 0x00000200
WS_EX_STATICEDGE = 0x00020000

FRAME_STYLES = WS_CAPTION | WS_THICKFRAME | WS_SYSMENU | WS_MINIMIZEBOX | WS_MAXIMIZEBOX
FRAME_EX_STYLES = WS_EX_DLGMODALFRAME | WS_EX_CLIENTEDGE | WS_EX_STATICEDGE | WS_EX_WINDOWEDGE

_U32 = 0xFFFFFFFF


def to_unsigned32(value: int) -> int:
    """``value`` as an unsigned 32-bit number (as ``GetWindowLong`` means it)."""
    return value & _U32


def to_signed32(value: int) -> int:
    """``value`` as a signed 32-bit number (as ``SetWindowLong`` expects it)."""
    value &= _U32
    return value - 0x1_0000_0000 if value & 0x8000_0000 else value


def borderless_style(style: int, ex_style: int) -> tuple[int, int]:
    """Style and extended style without title bar, frame, system menu and edge styles.

    All other bits stay, e.g. ``WS_VISIBLE`` and ``WS_POPUP``. Results are unsigned.
    """
    return to_unsigned32(style) & ~FRAME_STYLES, to_unsigned32(ex_style) & ~FRAME_EX_STYLES


def is_windowed(style: int) -> bool:
    """``True`` if the window has a title bar or sizing frame, i.e. runs in window mode.

    A borderless or exclusive-fullscreen window has neither; forcing borderless only
    makes sense for a windowed one.
    """
    return bool(to_unsigned32(style) & (WS_CAPTION | WS_THICKFRAME))

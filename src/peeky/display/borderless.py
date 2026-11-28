"""Win32: force a windowed game borderless and put it back (M9.2).

Only reads and writes the target window's styles and rectangle: ``GetWindowLong``,
``SetWindowLong``, ``SetWindowPos`` with ``SWP_FRAMECHANGED``. No input, no messages to
the game. Works only for a window in window mode; exclusive fullscreen cannot be changed
from outside. Changing another process's window needs at least its integrity level,
which Peeky has as administrator.
"""

from __future__ import annotations

from dataclasses import dataclass

import win32con
import win32gui
from loguru import logger

from peeky.display.monitor import monitor_area
from peeky.display.screens import PixelRect
from peeky.display.styles import borderless_style, is_windowed, to_signed32

_POS_FLAGS = (
    win32con.SWP_FRAMECHANGED
    | win32con.SWP_NOZORDER
    | win32con.SWP_NOOWNERZORDER
    | win32con.SWP_NOACTIVATE
)


@dataclass(frozen=True, slots=True)
class WindowFrame:
    """A window's styles and rectangle (physical pixels), as remembered before a change."""

    style: int
    ex_style: int
    rect: PixelRect


def _read(hwnd: int) -> WindowFrame:
    left, top, right, bottom = win32gui.GetWindowRect(hwnd)
    return WindowFrame(
        style=win32gui.GetWindowLong(hwnd, win32con.GWL_STYLE),
        ex_style=win32gui.GetWindowLong(hwnd, win32con.GWL_EXSTYLE),
        rect=PixelRect(left, top, right - left, bottom - top),
    )


def _write(hwnd: int, style: int, ex_style: int, rect: PixelRect) -> None:
    win32gui.SetWindowLong(hwnd, win32con.GWL_STYLE, to_signed32(style))
    win32gui.SetWindowLong(hwnd, win32con.GWL_EXSTYLE, to_signed32(ex_style))
    win32gui.SetWindowPos(hwnd, 0, rect.x, rect.y, rect.w, rect.h, _POS_FLAGS)


class BorderlessWindow:
    """Forces one window borderless on its monitor and restores the original on request."""

    def __init__(self, hwnd: int) -> None:
        self.hwnd = hwnd
        self._original: WindowFrame | None = None

    @property
    def applied(self) -> bool:
        """``True`` while the window is borderless through ``apply`` and not restored."""
        return self._original is not None

    def can_apply(self) -> bool:
        """``True`` if the window exists and runs in window mode (title bar or frame)."""
        try:
            if not win32gui.IsWindow(self.hwnd):
                return False
            return is_windowed(win32gui.GetWindowLong(self.hwnd, win32con.GWL_STYLE))
        except Exception:  # noqa: BLE001 - pywin32 raises pywintypes.error
            return False

    def apply(self) -> bool:
        """Remove frame and title bar and fill the monitor. ``False`` if not windowed,
        already applied, gone, or Windows refused."""
        if self.applied or not self.can_apply():
            return False
        area = monitor_area(self.hwnd)
        if area is None:
            return False
        try:
            original = _read(self.hwnd)
            style, ex_style = borderless_style(original.style, original.ex_style)
            _write(self.hwnd, style, ex_style, area.monitor)
        except Exception:  # noqa: BLE001
            logger.warning("Could not make window {} borderless", self.hwnd)
            return False
        self._original = original
        logger.info("Window {} borderless on {}", self.hwnd, area.device)
        return True

    def restore(self) -> bool:
        """Put the remembered styles and rectangle back. ``False`` if nothing to restore
        or the window is gone (then there is nothing left to restore either)."""
        original = self._original
        if original is None:
            return False
        self._original = None
        try:
            if not win32gui.IsWindow(self.hwnd):
                return False
            _write(self.hwnd, original.style, original.ex_style, original.rect)
        except Exception:  # noqa: BLE001
            logger.warning("Could not restore window {}", self.hwnd)
            return False
        logger.info("Window {} restored", self.hwnd)
        return True

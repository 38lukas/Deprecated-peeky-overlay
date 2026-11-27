"""Win32: the monitor a window is on (M4.5). Thin; matching and areas live in ``screens``.

``MonitorFromWindow`` with ``MONITOR_DEFAULTTONEAREST`` picks the monitor that shows most
of the window. Peeky runs per-monitor DPI aware (Qt 6 default), so all rectangles are
physical pixels.
"""

from __future__ import annotations

import win32api
import win32con
import win32gui
from loguru import logger

from peeky.display.screens import MonitorArea, PixelRect


def _rect(left_top_right_bottom: tuple[int, int, int, int]) -> PixelRect:
    left, top, right, bottom = left_top_right_bottom
    return PixelRect(left, top, right - left, bottom - top)


def covers(window: PixelRect, monitor: PixelRect) -> bool:
    """True if ``window`` covers all of ``monitor`` (borderless or exclusive fullscreen)."""
    return (
        window.x <= monitor.x
        and window.y <= monitor.y
        and window.x + window.w >= monitor.x + monitor.w
        and window.y + window.h >= monitor.y + monitor.h
    )


def monitor_area(hwnd: int) -> MonitorArea | None:
    """Monitor showing most of window ``hwnd``; ``None`` if the window is gone."""
    try:
        if not win32gui.IsWindow(hwnd):
            return None
        handle = win32api.MonitorFromWindow(hwnd, win32con.MONITOR_DEFAULTTONEAREST)
        info = win32api.GetMonitorInfo(handle)
        window = _rect(win32gui.GetWindowRect(hwnd))
    except Exception:  # noqa: BLE001 - pywin32 raises pywintypes.error
        logger.debug("Could not read the monitor of window {}", hwnd)
        return None
    monitor = _rect(info["Monitor"])
    return MonitorArea(
        device=str(info.get("Device", "")),
        monitor=monitor,
        work=_rect(info["Work"]),
        covers_monitor=covers(window, monitor),
    )

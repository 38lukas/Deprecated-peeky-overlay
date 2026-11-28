"""Win32: the current refresh rate of the monitor a window is on (M9.1).

``MonitorFromWindow`` → ``GetMonitorInfo`` (GDI device name, e.g. ``\\\\.\\DISPLAY2``) →
``EnumDisplaySettings(device, ENUM_CURRENT_SETTINGS).DisplayFrequency``. Windows reports
0 or 1 for "hardware default"; Peeky treats that, and any error, as unknown (``None``).
"""

from __future__ import annotations

import win32api
import win32con
import win32gui
from loguru import logger

# DisplayFrequency 0 and 1 mean "the hardware's default rate", not a real value.
_HARDWARE_DEFAULT = frozenset({0, 1})


def device_refresh_rate_hz(device: str) -> int | None:
    """Current refresh rate of the GDI display ``device``; ``None`` if unknown."""
    try:
        mode = win32api.EnumDisplaySettings(device, win32con.ENUM_CURRENT_SETTINGS)
        hz = int(mode.DisplayFrequency)
    except Exception:  # noqa: BLE001 - pywin32 raises pywintypes.error
        logger.debug("Could not read the display settings of {}", device)
        return None
    return None if hz in _HARDWARE_DEFAULT or hz < 0 else hz


def refresh_rate_hz(hwnd: int) -> int | None:
    """Current refresh rate of the monitor showing most of window ``hwnd``.

    ``None`` if the window is gone, the monitor has no device name, or Windows reports
    only the hardware default.
    """
    try:
        if not win32gui.IsWindow(hwnd):
            return None
        handle = win32api.MonitorFromWindow(hwnd, win32con.MONITOR_DEFAULTTONEAREST)
        device = str(win32api.GetMonitorInfo(handle).get("Device", ""))
    except Exception:  # noqa: BLE001 - pywin32 raises pywintypes.error
        logger.debug("Could not read the monitor of window {}", hwnd)
        return None
    if not device:
        return None
    return device_refresh_rate_hz(device)

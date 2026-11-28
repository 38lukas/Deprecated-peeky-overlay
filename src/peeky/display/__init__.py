"""Monitor, refresh rate, forcing borderless windows (M4.5, M8).

- ``screens``: pure; matches a Win32 monitor to a Qt screen, chooses the placement area
- ``monitor``: Win32 ``MonitorFromWindow``: the monitor a window is on (M4.5)
- ``rates``: pure; reference frametime from the refresh rate (M9.1)
- ``refresh``: Win32 ``EnumDisplaySettings``: refresh rate of a window's monitor (M9.1)
- ``styles``: pure; window style bit masks for borderless (M9.2)
- ``borderless``: Win32; BorderlessWindow forces a windowed game borderless (M9.2)
"""

from peeky.display.borderless import BorderlessWindow, WindowFrame
from peeky.display.monitor import covers, monitor_area
from peeky.display.rates import DEFAULT_REFRESH_HZ, reference_frametime_ms
from peeky.display.refresh import device_refresh_rate_hz, refresh_rate_hz
from peeky.display.screens import (
    MonitorArea,
    PixelRect,
    ScreenInfo,
    match_screen,
    placement_rect,
)
from peeky.display.styles import borderless_style, is_windowed

__all__ = [
    "DEFAULT_REFRESH_HZ",
    "BorderlessWindow",
    "MonitorArea",
    "PixelRect",
    "ScreenInfo",
    "WindowFrame",
    "borderless_style",
    "covers",
    "device_refresh_rate_hz",
    "is_windowed",
    "match_screen",
    "monitor_area",
    "placement_rect",
    "reference_frametime_ms",
    "refresh_rate_hz",
]

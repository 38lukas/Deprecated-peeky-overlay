"""Monitor and refresh rate (M4.5, M9.1).

- ``screens``: pure; matches a Win32 monitor to a Qt screen, chooses the placement area
- ``monitor``: Win32 ``MonitorFromWindow``: the monitor a window is on (M4.5)
- ``rates``: pure; reference frametime from the refresh rate (M9.1)
- ``refresh``: Win32 ``EnumDisplaySettings``: refresh rate of a window's monitor (M9.1)
"""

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

__all__ = [
    "DEFAULT_REFRESH_HZ",
    "MonitorArea",
    "PixelRect",
    "ScreenInfo",
    "covers",
    "device_refresh_rate_hz",
    "match_screen",
    "monitor_area",
    "placement_rect",
    "reference_frametime_ms",
    "refresh_rate_hz",
]

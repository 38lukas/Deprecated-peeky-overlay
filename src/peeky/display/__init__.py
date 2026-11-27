"""Monitor, refresh rate, forcing borderless windows (M4.5, M8).

- ``screens``: pure; matches a Win32 monitor to a Qt screen, chooses the placement area
- ``monitor``: Win32 ``MonitorFromWindow``: the monitor a window is on (M4.5)
"""

from peeky.display.monitor import covers, monitor_area
from peeky.display.screens import (
    MonitorArea,
    PixelRect,
    ScreenInfo,
    match_screen,
    placement_rect,
)

__all__ = [
    "MonitorArea",
    "PixelRect",
    "ScreenInfo",
    "covers",
    "match_screen",
    "monitor_area",
    "placement_rect",
]

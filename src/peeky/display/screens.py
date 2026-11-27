"""Which Qt screen shows a Win32 monitor, and which area of it the overlay uses (M4.5).

Pure: no Qt, no Windows calls. Win32 (``display.monitor``) reports monitors in physical
pixels; Qt works in logical (device-independent) pixels per screen. The overlay window
describes its screens as ``ScreenInfo`` and lets ``match_screen`` find the one that shows
the game's monitor, then places the tile in that screen's logical coordinates.

Matching, most robust first:

1. Device name: Qt on Windows names a screen either after its GDI device
   (``\\\\.\\DISPLAY1``, the same string as ``MONITORINFOEX.szDevice``) or after the
   monitor's display name (e.g. ``27G2G8``); both seen on one machine with PySide6 6.12.
   Only the first case matches by name, the geometry check covers the second.
2. Geometry: the screen's logical size × ``devicePixelRatio`` equals the monitor's physical
   size, and its origin equals the physical origin (Qt 6 keeps screen origins unscaled on
   Windows) or the physical origin divided by the ratio. ±2 px for rounding.

Area: a target window that covers its whole monitor (borderless or exclusive fullscreen)
hides the taskbar, so the tile sits relative to the full monitor rectangle. Otherwise
(windowed game, no game) it uses the work area, so the taskbar never hides the tile.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import NamedTuple

_TOLERANCE_PX = 2


class PixelRect(NamedTuple):
    x: int
    y: int
    w: int
    h: int


@dataclass(frozen=True, slots=True)
class MonitorArea:
    """A monitor as Win32 reports it, in physical pixels."""

    device: str  # e.g. "\\\\.\\DISPLAY1"; "" if unknown
    monitor: PixelRect  # whole monitor
    work: PixelRect  # monitor without taskbar
    covers_monitor: bool  # the target window fills the whole monitor (fullscreen)


@dataclass(frozen=True, slots=True)
class ScreenInfo:
    """A Qt screen, in Qt's logical pixels."""

    name: str
    geometry: PixelRect  # QScreen.geometry()
    available: PixelRect  # QScreen.availableGeometry()
    dpr: float  # QScreen.devicePixelRatio()


def _near(a: float, b: float) -> bool:
    return abs(a - b) <= _TOLERANCE_PX


def _same_geometry(screen: ScreenInfo, monitor: PixelRect) -> bool:
    g, dpr = screen.geometry, screen.dpr or 1.0
    if not (_near(g.w * dpr, monitor.w) and _near(g.h * dpr, monitor.h)):
        return False
    unscaled = _near(g.x, monitor.x) and _near(g.y, monitor.y)
    scaled = _near(g.x * dpr, monitor.x) and _near(g.y * dpr, monitor.y)
    return unscaled or scaled


def match_screen(area: MonitorArea, screens: Sequence[ScreenInfo]) -> int | None:
    """Index of the screen showing ``area``'s monitor, or ``None`` if none fits."""
    if area.device:
        wanted = area.device.lower()
        for index, screen in enumerate(screens):
            if screen.name.lower() == wanted:
                return index
    for index, screen in enumerate(screens):
        if _same_geometry(screen, area.monitor):
            return index
    return None


def placement_rect(screen: ScreenInfo, covers_monitor: bool) -> PixelRect:
    """Logical rectangle the tile is placed in: whole screen for fullscreen games, else
    the work area."""
    return screen.geometry if covers_monitor else screen.available

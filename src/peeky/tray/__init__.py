"""Tray icon and its menu (M4.3).

- ``icon``: the symbol drawn with QPainter (two eyes peeking over an edge)
- ``tray``: ``PeekyTray`` with the German menu, synced to the settings
"""

from peeky.tray.icon import draw_icon, peeky_icon
from peeky.tray.tray import PeekyTray, TrayActions

__all__ = ["PeekyTray", "TrayActions", "draw_icon", "peeky_icon"]

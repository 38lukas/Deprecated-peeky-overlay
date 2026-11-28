"""Tray icon and its menu (M4.3, about box in M6.3).

- ``icon``: the symbol drawn with QPainter (two eyes peeking over an edge)
- ``about``: German text of "Über Peeky", no Qt
- ``tray``: ``PeekyTray`` with the German menu, synced to the settings
"""

from peeky.tray.about import about_text
from peeky.tray.icon import draw_icon, peeky_icon
from peeky.tray.tray import PeekyTray, TrayActions

__all__ = ["PeekyTray", "TrayActions", "about_text", "draw_icon", "peeky_icon"]

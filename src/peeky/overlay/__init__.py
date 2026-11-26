"""The overlay tile.

- ``text``: pure, turns values into the tile's text ("—", units, decimal comma)
- ``window``: Qt window, 20 Hz timer, painting

Coming: frametime graph (M3), layouts (M4).
"""

from peeky.overlay.text import MISSING, OverlayRow, OverlayText, overlay_text
from peeky.overlay.window import OverlayWindow

__all__ = ["MISSING", "OverlayRow", "OverlayText", "OverlayWindow", "overlay_text"]

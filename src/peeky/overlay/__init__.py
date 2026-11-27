"""The overlay tile.

- ``text``: pure, turns values into the tile's text ("—", units, decimal comma)
- ``frame_state``: pure per-tick frame values (lows, stutters, graph data, latency)
- ``graph``: frametime graph, pure geometry plus the painting call (M3.4)
- ``window``: Qt window, 20 Hz timer, painting

Coming: layouts (M4).
"""

from peeky.overlay.text import MISSING, FrameStats, OverlayRow, OverlayText, overlay_text
from peeky.overlay.window import OverlayWindow

__all__ = ["MISSING", "FrameStats", "OverlayRow", "OverlayText", "OverlayWindow", "overlay_text"]

"""The overlay tile.

- ``text``: pure, turns values into the tile's text ("—", units, decimal comma)
- ``frame_state``: pure per-tick frame values (lows, stutters, graph data, latency)
- ``graph``: frametime graph, pure geometry plus the painting call (M3.4)
- ``layouts``: pure; what each layout shows and the scaled tile measures (M4.4)
- ``placement``: pure; corner/offset or free position → tile position, clamped (M4.4)
- ``tile``: measures and paints the tile for one layout (M4.4)
- ``window``: Qt window, refresh timer, settings, monitor of the game, dragging
"""

from peeky.overlay.layouts import LayoutPlan, TileContent, layout_plan, tile_content
from peeky.overlay.placement import free_position_from, tile_position
from peeky.overlay.text import MISSING, FrameStats, OverlayRow, OverlayText, overlay_text
from peeky.overlay.window import OverlayWindow

__all__ = [
    "MISSING",
    "FrameStats",
    "LayoutPlan",
    "OverlayRow",
    "OverlayText",
    "OverlayWindow",
    "TileContent",
    "free_position_from",
    "layout_plan",
    "overlay_text",
    "tile_content",
    "tile_position",
]

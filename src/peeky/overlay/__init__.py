"""The overlay tile.

- ``text``: pure, turns values into the tile's text ("—", units, decimal comma)
- ``frame_state``: pure per-tick frame values (lows, stutters, graph data, latency)
- ``thresholds``: pure; value → good / warn / bad with hysteresis, no Qt (M8.4)
- ``style``: pure; row captions, no Qt
- ``graph``: frametime graph, pure geometry plus the painting call (M3.4)
- ``layouts``: pure; what each layout shows and the scaled tile measures (M4.4)
- ``placement``: pure; corner/offset or free position → tile position, clamped (M4.4)
- ``tile``: measures and paints the tile for one layout (M4.4)
- ``window``: Qt window, refresh timer, settings, monitor of the game, dragging
- ``render_cache``: cached static layer and paint timing (M8.9)
"""

from peeky.overlay.layouts import LayoutPlan, TileContent, layout_plan, tile_content
from peeky.overlay.placement import free_position_from, tile_position
from peeky.overlay.render_cache import LruCache, PaintTimer, RenderCache
from peeky.overlay.text import MISSING, FrameStats, OverlayRow, OverlayText, overlay_text
from peeky.overlay.thresholds import (
    Level,
    Thresholds,
    cpu_temperature_level,
    fps_level,
    gpu_temperature_level,
    low_level,
    stutter_level,
    temperature_level,
)
from peeky.overlay.window import OverlayWindow

__all__ = [
    "MISSING",
    "FrameStats",
    "LayoutPlan",
    "Level",
    "LruCache",
    "OverlayRow",
    "OverlayText",
    "OverlayWindow",
    "PaintTimer",
    "RenderCache",
    "Thresholds",
    "TileContent",
    "cpu_temperature_level",
    "fps_level",
    "free_position_from",
    "gpu_temperature_level",
    "layout_plan",
    "low_level",
    "overlay_text",
    "stutter_level",
    "temperature_level",
    "tile_content",
    "tile_position",
]

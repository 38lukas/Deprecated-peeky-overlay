"""The overlay tile.

- ``text``: pure, turns values into the tile's text ("—", units, decimal comma)
- ``frame_state``: pure per-tick frame values (lows, stutters, graph data, latency)
- ``thresholds``: pure; value → good / warn / bad with hysteresis, no Qt (M8.4)
- ``style``: pure; style and scale → measures and RGBA colours, no Qt (M8.2, M8.5)
- ``graph``: frametime graph, pure geometry plus the painting call (M3.4, M8.4)
- ``layouts``: pure; what each layout shows and the scaled tile measures (M4.4)
- ``placement``: pure; corner/offset or free position → tile position, clamped (M4.4)
- ``tile``: measures and paints the tile for one layout (M4.4)
- ``window``: Qt window, refresh timer, settings, monitor of the game, dragging
- ``contrast``, ``sample``: WCAG contrast and deterministic preview data, no Qt (M8.7)
- ``render_cache``: cached static layer, outline LRU and paint timing (M8.9)
- ``outline``: the text effect "Kontur" from cached glyph and text images (M8.9)
"""

from peeky.overlay.contrast import (
    contrast_on_alpha,
    contrast_ratio,
    readability_warning,
    with_outline,
)
from peeky.overlay.layouts import LayoutPlan, TileContent, layout_plan, tile_content
from peeky.overlay.placement import free_position_from, tile_position
from peeky.overlay.render_cache import LruCache, PaintTimer, RenderCache
from peeky.overlay.sample import SampleFrame, sample_frame
from peeky.overlay.style import (
    ResolvedStyle,
    WidthSample,
    auto_width_samples,
    resolve_style,
    standard_keys,
)
from peeky.overlay.text import MISSING, FrameStats, OverlayRow, OverlayText, overlay_text
from peeky.overlay.thresholds import (
    Level,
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
    "ResolvedStyle",
    "SampleFrame",
    "TileContent",
    "WidthSample",
    "auto_width_samples",
    "contrast_on_alpha",
    "contrast_ratio",
    "cpu_temperature_level",
    "fps_level",
    "free_position_from",
    "gpu_temperature_level",
    "layout_plan",
    "low_level",
    "overlay_text",
    "readability_warning",
    "resolve_style",
    "sample_frame",
    "standard_keys",
    "stutter_level",
    "temperature_level",
    "tile_content",
    "tile_position",
    "with_outline",
]

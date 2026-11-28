"""Where the tile goes on its screen (M4.4). Pure: no Qt.

All values are Qt logical pixels of one screen (see ``display.screens``). A corner plus
offset places the tile; a ``FreePosition`` from dragging overrides the corner. The result
is always clamped so the whole tile stays on the screen rectangle.

``FreePosition`` holds the tile's top-left corner as a fraction of the room it can move
in: ``x = 0`` is flush left, ``x = 1`` flush right (``screen width − tile width``). So a
tile dragged to the right edge stays at the right edge after a layout, scale or
resolution change.
"""

from __future__ import annotations

from peeky.display.screens import PixelRect
from peeky.settings import Corner, FreePosition


def _clamp(value: float, low: int, high: int) -> int:
    return round(max(low, min(value, high)))


def _room(rect: PixelRect, tile_size: tuple[int, int]) -> tuple[int, int]:
    """How far the tile's top-left can move inside ``rect`` (0 if the tile is larger)."""
    return max(rect.w - tile_size[0], 0), max(rect.h - tile_size[1], 0)


def fit_tile_size(screen_rect: PixelRect, tile_size: tuple[int, int]) -> tuple[int, int]:
    """``tile_size`` capped to ``screen_rect``, so a wide bar never runs off the monitor.

    The tile is then painted at the capped width; "Leiste" cuts its text with "…"
    (``TileStyle.width_for(content, max_width=screen_rect.w)`` gives the same width).
    """
    return min(tile_size[0], max(screen_rect.w, 1)), min(tile_size[1], max(screen_rect.h, 1))


def tile_position(
    screen_rect: PixelRect,
    tile_size: tuple[int, int],
    corner: Corner,
    offset_px: int,
    free_position: FreePosition | None = None,
) -> tuple[int, int]:
    """Top-left of the tile, clamped to ``screen_rect``."""
    room_x, room_y = _room(screen_rect, tile_size)
    if free_position is not None:
        x = free_position.x * room_x
        y = free_position.y * room_y
    else:
        right = corner in (Corner.TOP_RIGHT, Corner.BOTTOM_RIGHT)
        bottom = corner in (Corner.BOTTOM_LEFT, Corner.BOTTOM_RIGHT)
        x = room_x - offset_px if right else offset_px
        y = room_y - offset_px if bottom else offset_px
    return (
        screen_rect.x + _clamp(x, 0, room_x),
        screen_rect.y + _clamp(y, 0, room_y),
    )


def free_position_from(
    screen_rect: PixelRect, tile_size: tuple[int, int], x: int, y: int
) -> FreePosition:
    """Turn a dragged top-left ``(x, y)`` into a ``FreePosition`` on ``screen_rect``.

    Positions outside the screen are clamped. ``tile_position`` with the result gives
    ``(x, y)`` back (±1 px rounding).
    """
    room_x, room_y = _room(screen_rect, tile_size)
    fx = (x - screen_rect.x) / room_x if room_x else 0.0
    fy = (y - screen_rect.y) / room_y if room_y else 0.0
    return FreePosition(x=min(max(fx, 0.0), 1.0), y=min(max(fy, 0.0), 1.0))

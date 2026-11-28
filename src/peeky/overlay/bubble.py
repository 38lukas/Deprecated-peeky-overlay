"""Hint bubble painted under the tile, in the same paintEvent (M7).

The tile keeps the size ``TileStyle`` measured. This only adds height below it.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QFontMetrics, QPainter, QPainterPath

from peeky.overlay.fonts import draw_text
from peeky.overlay.layouts import TileMetrics
from peeky.overlay.tile import TileStyle


def extra_height(style: TileStyle, text: str | None) -> int:
    """Pixels the window grows by while ``text`` is showing. ``0`` without a bubble."""
    if not text:
        return 0
    pad = _pad(style.m)
    return style.m.section_gap + pad * 2 + QFontMetrics(style.row_font).height()


def paint_bubble(painter: QPainter, style: TileStyle, text: str, top: int, width: int) -> None:
    """Draw one rounded line under the tile. ``top`` is the tile's bottom edge."""
    metrics = style.m
    pad = _pad(metrics)
    font_metrics = QFontMetrics(style.row_font)
    rect_y = top + metrics.section_gap
    rect_h = pad * 2 + font_metrics.height()
    path = QPainterPath()
    radius = float(metrics.radius)
    path.addRoundedRect(0.0, float(rect_y), float(width), float(rect_h), radius, radius)
    # Alpha 0 (the Minimal theme) keeps the outline and skips the fill.
    if style.background.alpha() != 0:
        painter.fillPath(path, style.background)
    painter.setFont(style.row_font)
    inner = width - 2 * metrics.padding_x
    shown = font_metrics.elidedText(text, Qt.TextElideMode.ElideRight, max(inner, 0))
    draw_text(
        painter,
        metrics.padding_x,
        rect_y + pad + font_metrics.ascent(),
        shown,
        style.text_color,
        style.text_effect,
        style.effect_color,
        style.outline_px,
        style.shadow_px,
    )


def _pad(metrics: TileMetrics) -> int:
    return max(4, metrics.padding_y // 2)

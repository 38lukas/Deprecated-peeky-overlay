"""Peeky's tray symbol, drawn with QPainter (M4.3): two eyes peeking over an edge.

No image file: the symbol is drawn at every size the tray may ask for.
"""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPixmap

ICON_SIZES = (16, 20, 24, 32, 48, 64)

_EDGE = QColor(52, 120, 246)  # the wall the eyes look over
_EDGE_TOP = QColor(120, 170, 255)
_EYE = QColor(255, 255, 255)
_OUTLINE = QColor(20, 24, 32)
_PUPIL = QColor(20, 24, 32)


def draw_icon(size: int) -> QPixmap:
    """Draw the symbol on a transparent ``size`` x ``size`` pixmap."""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    try:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.scale(size / 64, size / 64)  # draw in a 64-unit box
        _paint(painter)
    finally:
        painter.end()
    return pixmap


def _paint(painter: QPainter) -> None:
    edge_top = 40.0
    # Eyes: two upright ellipses whose lower part hides behind the edge.
    for cx in (21.0, 43.0):
        eye = QRectF(cx - 11, 12, 22, 34)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(_OUTLINE)
        painter.drawEllipse(eye.adjusted(-2.5, -2.5, 2.5, 2.5))
        painter.setBrush(_EYE)
        painter.drawEllipse(eye)
        # Pupils look a little to the right and down, over the edge.
        painter.setBrush(_PUPIL)
        painter.drawEllipse(QPointF(cx + 3, 32), 5.5, 6.5)
    # The edge in front of the eyes.
    wall = QPainterPath()
    wall.addRoundedRect(QRectF(2, edge_top, 60, 22), 5, 5)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(_EDGE)
    painter.drawPath(wall)
    painter.setBrush(_EDGE_TOP)
    painter.drawRoundedRect(QRectF(2, edge_top, 60, 5), 2.5, 2.5)


def peeky_icon() -> QIcon:
    """The symbol as a QIcon with one pixmap per common tray size."""
    icon = QIcon()
    for size in ICON_SIZES:
        icon.addPixmap(draw_icon(size))
    return icon

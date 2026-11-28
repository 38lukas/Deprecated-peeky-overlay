"""Peeky's tray symbol, drawn with QPainter (M4.3): two eyes peeking over an edge.

No image file in the source tree: the tray draws the symbol, and ``write_ico`` writes
that same drawing for the exe.
"""

from __future__ import annotations

import os
import struct
from collections.abc import Sequence
from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import QApplication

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


# Kept alive: dropping the only Python wrapper can destroy the QApplication.
_qt_app: QApplication | None = None

# Exe icon. 256 is stored as 0 in the ICO directory, which means 256.
ICO_SIZES = (16, 32, 48, 256)


def _png_bytes(pixmap: QPixmap) -> bytes:
    buffer = QBuffer()
    if not buffer.open(QIODevice.OpenModeFlag.WriteOnly):
        raise OSError("Could not open a buffer for the tray icon")
    if not pixmap.save(buffer, "PNG"):
        raise OSError("Could not encode the tray symbol as PNG")
    return bytes(buffer.data())


def _ico_bytes(images: Sequence[tuple[int, bytes]]) -> bytes:
    """ICO container around PNG images. A stored width of 0 means 256."""
    count = len(images)
    parts = [struct.pack("<HHH", 0, 1, count)]
    offset = 6 + 16 * count
    payloads: list[bytes] = []
    for size, png in images:
        if not 1 <= size <= 256:
            raise ValueError(f"ICO size must be 1..256, got {size}")
        stored = 0 if size == 256 else size
        parts.append(struct.pack("<BBBBHHII", stored, stored, 0, 0, 1, 32, len(png), offset))
        payloads.append(png)
        offset += len(png)
    parts.extend(payloads)
    return b"".join(parts)


def write_ico(path: Path, sizes: tuple[int, ...] = ICO_SIZES) -> None:
    """Write the tray symbol as a multi-size ``.ico``. Each size is ``draw_icon``."""
    global _qt_app
    if QApplication.instance() is None:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        _qt_app = QApplication([])
    images = [(size, _png_bytes(draw_icon(size))) for size in sizes]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(_ico_bytes(images))

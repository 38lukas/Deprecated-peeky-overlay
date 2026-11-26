"""Overlay window and painting."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPaintEvent
from PySide6.QtWidgets import QWidget

# Dark tile fill; alpha ~220 keeps text readable over bright games.
_TILE_BG = QColor(20, 22, 28, 220)
_TILE_TEXT = QColor(240, 242, 245)
_TILE_RADIUS = 10
_TILE_PADDING_X = 20
_TILE_PADDING_Y = 14
_TILE_WIDTH = 280
_TILE_HEIGHT = 56


class OverlayWindow(QWidget):
    """Frameless, click-through, always-on-top overlay with a dark tile."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Peeky")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowTransparentForInput
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setFixedSize(_TILE_WIDTH, _TILE_HEIGHT)
        self.move(24, 24)

    def paintEvent(self, _event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        path = QPainterPath()
        path.addRoundedRect(
            0.0,
            0.0,
            float(self.width()),
            float(self.height()),
            float(_TILE_RADIUS),
            float(_TILE_RADIUS),
        )
        painter.fillPath(path, _TILE_BG)

        font = QFont("Segoe UI", 16)
        font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(font)
        painter.setPen(_TILE_TEXT)
        text_rect = self.rect().adjusted(
            _TILE_PADDING_X,
            _TILE_PADDING_Y,
            -_TILE_PADDING_X,
            -_TILE_PADDING_Y,
        )
        painter.drawText(
            text_rect,
            int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
            "Peeky",
        )

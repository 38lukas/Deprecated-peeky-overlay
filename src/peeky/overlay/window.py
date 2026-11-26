"""Overlay window and painting.

A 20 Hz QTimer pulls the newest snapshot and repaints only when the text changed.
No Qt signal per frame or per sensor reading.
"""

from __future__ import annotations

import time
from collections.abc import Callable

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPaintEvent
from PySide6.QtWidgets import QWidget

from peeky.metrics import SensorSnapshot
from peeky.overlay.text import OverlayText, overlay_text

# Dark tile fill; alpha ~220 keeps text readable over bright games.
_TILE_BG = QColor(20, 22, 28, 220)
_TILE_TEXT = QColor(240, 242, 245)
_TILE_LABEL = QColor(150, 156, 168)
_TILE_RADIUS = 10
_TILE_PADDING_X = 16
_TILE_PADDING_Y = 12
_TILE_WIDTH = 280
_LABEL_WIDTH = 52
_ROW_GAP = 2
_TITLE_GAP = 6
_REFRESH_HZ = 20


def _font(size: int, bold: bool = False) -> QFont:
    font = QFont("Segoe UI", size)
    if bold:
        font.setWeight(QFont.Weight.DemiBold)
    return font


class OverlayWindow(QWidget):
    """Frameless, click-through, always-on-top overlay with a dark tile."""

    def __init__(
        self,
        snapshot_source: Callable[[], SensorSnapshot] = SensorSnapshot,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        """``clock`` must be the same clock the sensor thread stamps snapshots with."""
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

        self._snapshot_source = snapshot_source
        self._title_font = _font(11, bold=True)
        self._row_font = _font(11)
        self._value_font = _font(11, bold=True)
        self._clock = clock
        self._text = overlay_text(snapshot_source(), now=clock())
        self._resize_to_text()
        self.move(24, 24)

        self._timer = QTimer(self)
        self._timer.setInterval(1000 // _REFRESH_HZ)
        self._timer.timeout.connect(self.refresh)
        self._timer.start()

    @property
    def text(self) -> OverlayText:
        return self._text

    def refresh(self) -> None:
        """Pull the newest snapshot; repaint only if the shown text changed."""
        text = overlay_text(self._snapshot_source(), now=self._clock())
        if text == self._text:
            return
        rows_changed = len(text.rows) != len(self._text.rows)
        self._text = text
        if rows_changed:
            self._resize_to_text()
        self.update()

    def _line_height(self) -> int:
        return QFontMetrics(self._row_font).height() + _ROW_GAP

    def _resize_to_text(self) -> None:
        title_height = QFontMetrics(self._title_font).height()
        height = (
            2 * _TILE_PADDING_Y
            + title_height
            + _TITLE_GAP
            + len(self._text.rows) * self._line_height()
            - _ROW_GAP
        )
        self.setFixedSize(_TILE_WIDTH, height)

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

        inner_width = self.width() - 2 * _TILE_PADDING_X
        x = _TILE_PADDING_X
        y = _TILE_PADDING_Y

        # Title: GPU name (elided if too long) or "Peeky".
        painter.setFont(self._title_font)
        painter.setPen(_TILE_TEXT)
        title_metrics = QFontMetrics(self._title_font)
        title = title_metrics.elidedText(self._text.title, Qt.TextElideMode.ElideRight, inner_width)
        painter.drawText(x, y + title_metrics.ascent(), title)
        y += title_metrics.height() + _TITLE_GAP

        # Rows: muted label, value right next to it.
        row_metrics = QFontMetrics(self._row_font)
        value_width = inner_width - _LABEL_WIDTH
        for row in self._text.rows:
            baseline = y + row_metrics.ascent()
            painter.setFont(self._row_font)
            painter.setPen(_TILE_LABEL)
            painter.drawText(x, baseline, row.label)
            painter.setFont(self._value_font)
            painter.setPen(_TILE_TEXT)
            value = QFontMetrics(self._value_font).elidedText(
                row.value, Qt.TextElideMode.ElideRight, value_width
            )
            painter.drawText(x + _LABEL_WIDTH, baseline, value)
            y += self._line_height()

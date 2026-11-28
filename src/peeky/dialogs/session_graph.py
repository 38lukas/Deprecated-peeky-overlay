"""One condensed frametime series, painted with QPainter (M5.5).

X is the frame index across the widget. Y is frametime, 0 at the bottom.
The scale is the largest frametime in the series, but at least 16.67 ms, so a
flat line does not fill the widget. Peak points are filled circles.
"""

from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPainter, QPaintEvent, QPen, QPolygonF
from PySide6.QtWidgets import QSizePolicy, QWidget

from peeky.dialogs.session_data import SeriesPoint

MIN_SCALE_MS = 16.67
_TITLE_PX = 22
_PAD = 8.0
_PEAK_RADIUS = 3.5
_LINE = QColor(20, 120, 90)
_PEAK = QColor(196, 48, 40)
_TITLE = QColor(30, 30, 30)
_BACK = QColor(255, 255, 255)


class SessionGraph(QWidget):
    """Frametime polyline for one session. An empty series draws no line."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._title = ""
        self._points: tuple[SeriesPoint, ...] = ()
        self.setMinimumHeight(160)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    @property
    def series_title(self) -> str:
        return self._title

    def set_series(self, title: str, points: Sequence[SeriesPoint]) -> None:
        self._title = title
        self._points = tuple(points)
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        self._paint(painter)
        painter.end()

    def _paint(self, painter: QPainter) -> None:
        bounds = self.rect()
        painter.fillRect(bounds, _BACK)
        painter.setPen(_TITLE)
        title_rect = bounds.adjusted(int(_PAD), 2, -int(_PAD), 0)
        title_rect.setHeight(_TITLE_PX)
        painter.drawText(
            title_rect,
            int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
            self._title,
        )
        points = self._points
        if not points:
            return

        plot_top = _TITLE_PX + 4.0
        left = _PAD + _PEAK_RADIUS
        right = bounds.width() - _PAD - _PEAK_RADIUS
        bottom = bounds.height() - _PAD
        width = right - left
        height = bottom - plot_top
        if width <= 1 or height <= 1:
            return

        scale = max(MIN_SCALE_MS, max(point.frametime_ms for point in points))
        low = min(point.index for point in points)
        span = max(point.index for point in points) - low

        def x_at(index: int) -> float:
            if span <= 0:
                return left
            return left + (index - low) / span * width

        def y_at(frametime_ms: float) -> float:
            # 0 sits on the bottom edge; ``scale`` is the top edge.
            return bottom - (frametime_ms / scale) * height

        polygon = QPolygonF(
            [QPointF(x_at(point.index), y_at(point.frametime_ms)) for point in points]
        )
        painter.setPen(QPen(_LINE, 1.6))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        if len(points) >= 2:
            painter.drawPolyline(polygon)
        else:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(_LINE)
            painter.drawEllipse(polygon[0], 2.0, 2.0)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(_PEAK)
        for point, pos in zip(points, polygon, strict=True):
            if point.peak:
                painter.drawEllipse(pos, _PEAK_RADIUS, _PEAK_RADIUS)

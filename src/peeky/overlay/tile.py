"""Measuring and painting the tile for one ``TileContent`` (M4.4).

``TileStyle`` holds the fonts for one scale; ``height`` and ``paint`` walk the same
sections in the same order, so the measured height always fits what is painted:

1. header: process name, optional status line, FPS number (big in "Benchmark")
2. big rows (Benchmark: 1%-Low, 0,1%-Low as big numbers)
3. frametime graph
4. frame rows (lows, stutters, limit, latency; "Kompakt": 1%-Low, GPU-Temp)
5. GPU name and sensor rows

Empty sections are skipped together with their gap.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPainterPath

from peeky.overlay.graph import Rect, draw_frame_graph, graph_geometry
from peeky.overlay.layouts import TileContent, TileMetrics
from peeky.overlay.text import OverlayRow

# Dark tile fill; alpha ~220 keeps text readable over bright games.
TILE_BG = QColor(20, 22, 28, 220)
TILE_TEXT = QColor(240, 242, 245)
TILE_LABEL = QColor(150, 156, 168)


def _font(points: float, bold: bool = False) -> QFont:
    font = QFont("Segoe UI")
    font.setPointSizeF(points)
    if bold:
        font.setWeight(QFont.Weight.DemiBold)
    return font


class TileStyle:
    """Fonts and measures for one scale."""

    def __init__(self, metrics: TileMetrics) -> None:
        self.m = metrics
        self.process_font = _font(metrics.process_pt)
        self.fps_font = _font(metrics.fps_pt, bold=True)
        self.big_fps_font = _font(metrics.big_fps_pt, bold=True)
        self.big_row_font = _font(metrics.big_row_pt, bold=True)
        self.unit_font = _font(metrics.unit_pt)
        self.title_font = _font(metrics.title_pt, bold=True)
        self.row_font = _font(metrics.row_pt)
        self.value_font = _font(metrics.row_pt, bold=True)

    def line_height(self) -> int:
        return QFontMetrics(self.row_font).height() + self.m.row_gap

    def _rows_height(self, count: int) -> int:
        return count * self.line_height() - self.m.row_gap if count else 0

    def _sections(self, c: TileContent) -> list[int]:
        """Height of every non-empty section, in paint order."""
        m = self.m
        header = 0
        if c.process is not None:
            header += QFontMetrics(self.process_font).height()
        if c.status is not None:
            header += QFontMetrics(self.row_font).height()
        if c.fps is not None:
            header += QFontMetrics(self.big_fps_font if c.big else self.fps_font).height()
        big = len(c.big_rows) * QFontMetrics(self.big_row_font).height()
        sensors = self._rows_height(len(c.sensor_rows))
        if c.gpu_name is not None:
            sensors += QFontMetrics(self.title_font).height() + (m.row_gap if sensors else 0)
        return [
            h
            for h in (
                header,
                big,
                m.graph_height if c.graph else 0,
                self._rows_height(len(c.frame_rows)),
                sensors,
            )
            if h
        ]

    def height(self, c: TileContent) -> int:
        sections = self._sections(c)
        gaps = max(len(sections) - 1, 0) * self.m.section_gap
        return 2 * self.m.padding_y + sum(sections) + gaps

    def paint(
        self,
        painter: QPainter,
        c: TileContent,
        size: tuple[int, int],
        graph: tuple[Sequence[float], Sequence[bool], int],
    ) -> int:
        """Paint the tile. ``graph`` = (frametimes, stutter flags, graph length).

        Returns the y below the last painted section plus the bottom padding, which
        equals ``height(c)`` (tested).
        """
        m = self.m
        width, height = size
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(0.0, 0.0, float(width), float(height), m.radius, m.radius)
        painter.fillPath(path, TILE_BG)

        x, inner = m.padding_x, width - 2 * m.padding_x
        y = m.padding_y

        def header(y: int) -> int:
            if c.process is not None:
                y = self._draw_line(painter, x, y, inner, c.process, self.process_font)
            if c.status is not None:
                y = self._draw_line(painter, x, y, inner, c.status, self.row_font)
            if c.fps is not None:
                font = self.big_fps_font if c.big else self.fps_font
                y = self._draw_big(painter, x, y, c.fps, c.fps_unit, font)
            return y

        def big_rows(y: int) -> int:
            for row in c.big_rows:
                y = self._draw_big(painter, x, y, row.value, row.label, self.big_row_font)
            return y

        def graph_part(y: int) -> int:
            frametimes, stutters, frames = graph
            rect = Rect(float(x), float(y), float(inner), float(m.graph_height))
            draw_frame_graph(painter, graph_geometry(frametimes, stutters, rect, frames=frames))
            return y + m.graph_height

        def frame_rows(y: int) -> int:
            return self._draw_rows(painter, x, y, inner, c.frame_rows, m.frame_label_width)

        def sensors(y: int) -> int:
            if c.gpu_name is not None:
                y = self._draw_line(painter, x, y, inner, c.gpu_name, self.title_font, TILE_TEXT)
                if c.sensor_rows:
                    y += m.row_gap
            return self._draw_rows(painter, x, y, inner, c.sensor_rows, m.label_width)

        parts: list[tuple[bool, Callable[[int], int]]] = [
            (c.process is not None or c.status is not None or c.fps is not None, header),
            (bool(c.big_rows), big_rows),
            (c.graph, graph_part),
            (bool(c.frame_rows), frame_rows),
            (c.gpu_name is not None or bool(c.sensor_rows), sensors),
        ]
        first = True
        for visible, draw in parts:
            if not visible:
                continue
            if not first:
                y += m.section_gap
            first = False
            y = draw(y)
        return y + m.padding_y

    def _draw_big(
        self, painter: QPainter, x: int, y: int, value: str, unit: str, font: QFont
    ) -> int:
        """Big number with a small unit or label on the same baseline; return the y below."""
        metrics = QFontMetrics(font)
        baseline = y + metrics.ascent()
        painter.setFont(font)
        painter.setPen(TILE_TEXT)
        painter.drawText(x, baseline, value)
        if unit:
            painter.setFont(self.unit_font)
            painter.setPen(TILE_LABEL)
            painter.drawText(x + metrics.horizontalAdvance(value) + self.m.unit_gap, baseline, unit)
        return y + metrics.height()

    def _draw_rows(
        self,
        painter: QPainter,
        x: int,
        y: int,
        width: int,
        rows: tuple[OverlayRow, ...],
        label_width: int,
    ) -> int:
        """Draw label/value rows; return the y below the last one."""
        row_metrics = QFontMetrics(self.row_font)
        value_metrics = QFontMetrics(self.value_font)
        value_width = width - label_width
        for i, row in enumerate(rows):
            if i:
                y += self.m.row_gap
            baseline = y + row_metrics.ascent()
            painter.setFont(self.row_font)
            painter.setPen(TILE_LABEL)
            painter.drawText(x, baseline, row.label)
            painter.setFont(self.value_font)
            painter.setPen(TILE_TEXT)
            value = value_metrics.elidedText(row.value, Qt.TextElideMode.ElideRight, value_width)
            painter.drawText(x + label_width, baseline, value)
            y += row_metrics.height()
        return y

    @staticmethod
    def _draw_line(
        painter: QPainter,
        x: int,
        y: int,
        width: int,
        text: str,
        font: QFont,
        color: QColor = TILE_LABEL,
    ) -> int:
        """Draw one elided line of text; return the y below it."""
        metrics = QFontMetrics(font)
        painter.setFont(font)
        painter.setPen(color)
        painter.drawText(
            x, y + metrics.ascent(), metrics.elidedText(text, Qt.TextElideMode.ElideRight, width)
        )
        return y + metrics.height()

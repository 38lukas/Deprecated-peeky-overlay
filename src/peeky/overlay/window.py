"""Overlay window and painting.

A 20 Hz QTimer pulls the newest sensor snapshot and frames and repaints only when the
text changed or new frames arrived (graph). No Qt signal per frame or per sensor reading.
The frame values (lows, stutters, graph data, latency) come from ``FrameState``, which
reads the ring once per tick; this module only asks it and paints.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Protocol

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPaintEvent
from PySide6.QtWidgets import QWidget

from peeky.capture.router import CaptureStatus
from peeky.metrics import FrameSample, RingBuffer, SensorSnapshot
from peeky.overlay.frame_state import FrameState
from peeky.overlay.graph import Rect, draw_frame_graph, graph_geometry
from peeky.overlay.text import FrameStats, OverlayRow, OverlayText, overlay_text

# Dark tile fill; alpha ~220 keeps text readable over bright games.
_TILE_BG = QColor(20, 22, 28, 220)
_TILE_TEXT = QColor(240, 242, 245)
_TILE_LABEL = QColor(150, 156, 168)
_TILE_RADIUS = 10
_TILE_PADDING_X = 16
_TILE_PADDING_Y = 12
_TILE_WIDTH = 280
_LABEL_WIDTH = 52
_FRAME_LABEL_WIDTH = 76  # "0,1%-Low", "Stotterer", "PC-Latenz" are wider
_GRAPH_HEIGHT = 52
_ROW_GAP = 2
_SECTION_GAP = 8
_REFRESH_HZ = 20


class FrameSource(Protocol):
    """What the overlay needs from the frame capture (``capture.FrameCapture``)."""

    ring: RingBuffer[FrameSample]

    def status(self) -> CaptureStatus: ...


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
        frame_source: FrameSource | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        """``clock`` must be the clock that stamps snapshots and frames (``time.monotonic``)."""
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
        self._frame_source = frame_source
        self._clock = clock
        # Frame state, touched only by the UI timer.
        self._frame_state = FrameState()
        self._graph_frametimes: tuple[float, ...] = ()
        self._graph_stutters: tuple[bool, ...] = ()
        self._new_frames = False

        self._process_font = _font(10)
        self._fps_font = _font(26, bold=True)
        self._unit_font = _font(11)
        self._title_font = _font(11, bold=True)
        self._row_font = _font(11)
        self._value_font = _font(11, bold=True)
        self._text = self._current_text()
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
        """Pull the newest data; repaint if the text changed or new frames arrived."""
        text = self._current_text()
        if text == self._text and not self._new_frames:
            return
        rows_changed = len(text.rows) != len(self._text.rows) or len(text.frame_rows) != len(
            self._text.frame_rows
        )
        self._text = text
        if rows_changed:
            self._resize_to_text()
        self.update()

    def _current_text(self) -> OverlayText:
        now = self._clock()
        process: str | None = None
        fps: float | None = None
        stats: FrameStats | None = None
        if self._frame_source is not None:
            status = self._frame_source.status()
            process = status.target_name
            update = self._frame_state.update(status, self._frame_source.ring, now)
            fps, stats = update.fps, update.stats
            self._new_frames = update.new_frames
            self._graph_frametimes = update.graph_frametimes
            self._graph_stutters = update.graph_stutters
        return overlay_text(
            self._snapshot_source(), now=now, process=process, fps=fps, frames=stats
        )

    def _line_height(self) -> int:
        return QFontMetrics(self._row_font).height() + _ROW_GAP

    def _resize_to_text(self) -> None:
        height = (
            2 * _TILE_PADDING_Y
            + QFontMetrics(self._process_font).height()
            + QFontMetrics(self._fps_font).height()
            + _SECTION_GAP
            + _GRAPH_HEIGHT
            + _SECTION_GAP
            + len(self._text.frame_rows) * self._line_height()
            + _SECTION_GAP
            + QFontMetrics(self._title_font).height()
            + _ROW_GAP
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

        # Process name above the FPS number.
        y = self._draw_line(painter, x, y, inner_width, self._text.process, self._process_font)

        # FPS: big number, small unit on the same baseline.
        fps_metrics = QFontMetrics(self._fps_font)
        baseline = y + fps_metrics.ascent()
        painter.setFont(self._fps_font)
        painter.setPen(_TILE_TEXT)
        painter.drawText(x, baseline, self._text.fps)
        painter.setFont(self._unit_font)
        painter.setPen(_TILE_LABEL)
        painter.drawText(x + fps_metrics.horizontalAdvance(self._text.fps) + 6, baseline, "FPS")
        y += fps_metrics.height() + _SECTION_GAP

        # Frametime graph, then lows, stutters, limit, latency.
        geometry = graph_geometry(
            self._graph_frametimes,
            self._graph_stutters,
            Rect(float(x), float(y), float(inner_width), float(_GRAPH_HEIGHT)),
        )
        draw_frame_graph(painter, geometry)
        y += _GRAPH_HEIGHT + _SECTION_GAP
        y = self._draw_rows(painter, x, y, inner_width, self._text.frame_rows, _FRAME_LABEL_WIDTH)
        y += _SECTION_GAP

        # GPU name, then the sensor rows.
        y = self._draw_line(
            painter, x, y, inner_width, self._text.gpu_name, self._title_font, _TILE_TEXT
        )
        y += _ROW_GAP
        self._draw_rows(painter, x, y, inner_width, self._text.rows, _LABEL_WIDTH)

    def _draw_rows(
        self,
        painter: QPainter,
        x: int,
        y: int,
        width: int,
        rows: tuple[OverlayRow, ...],
        label_width: int,
    ) -> int:
        """Draw label/value rows; return the y below them."""
        row_metrics = QFontMetrics(self._row_font)
        value_metrics = QFontMetrics(self._value_font)
        value_width = width - label_width
        for row in rows:
            baseline = y + row_metrics.ascent()
            painter.setFont(self._row_font)
            painter.setPen(_TILE_LABEL)
            painter.drawText(x, baseline, row.label)
            painter.setFont(self._value_font)
            painter.setPen(_TILE_TEXT)
            value = value_metrics.elidedText(row.value, Qt.TextElideMode.ElideRight, value_width)
            painter.drawText(x + label_width, baseline, value)
            y += self._line_height()
        return y

    @staticmethod
    def _draw_line(
        painter: QPainter,
        x: int,
        y: int,
        width: int,
        text: str,
        font: QFont,
        color: QColor = _TILE_LABEL,
    ) -> int:
        """Draw one elided line of text; return the y below it."""
        metrics = QFontMetrics(font)
        painter.setFont(font)
        painter.setPen(color)
        painter.drawText(
            x, y + metrics.ascent(), metrics.elidedText(text, Qt.TextElideMode.ElideRight, width)
        )
        return y + metrics.height()

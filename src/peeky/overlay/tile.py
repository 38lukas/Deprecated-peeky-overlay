"""Measuring and painting the tile for one ``TileContent`` (M4.4, M8).

``TileStyle`` holds the fonts for one scale; the measures come from ``TileMetrics``.
Colours and font are fixed: Segoe UI, values demibold, tabular figures.
``height`` and ``paint`` walk
the same sections, so the measured height always fits what is painted:

1. header: process name, FPS number
2. frametime graph
3. frame rows (lows, stutters, limit, latency; "Kompakt": 1%-Low, GPU-Temp)
4. GPU name and sensor rows

Label columns come from the measured captions, never narrower than the M4
columns. A row is as tall as its tallest font.

Painting runs in two passes (M8.9). ``static_ops`` lists what does not follow a live
value: background, row captions and the graph background with a reference line
that does not move. ``paint_static`` paints that list, ``paint_dynamic`` paints
values, units and the graph series on top. ``paint`` runs both on one
painter; ``render_cache.RenderCache`` keeps the static pass as a pixmap. Because
both paths use the same split and order, they give the same pixels.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, replace

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPainterPath

from peeky.overlay.fonts import FONT_FAMILY, enable_tabular, make_font
from peeky.overlay.graph import (
    DEFAULT_GRAPH_COLORS,
    REFERENCE_MS,
    Rect,
    draw_graph_background,
    draw_graph_series,
    fixed_reference_y,
    graph_geometry,
    reference_is_fixed,
)
from peeky.overlay.layouts import TileContent, TileMetrics
from peeky.overlay.style import FRAME_LABEL_KEYS, LONG_LABELS, SENSOR_LABEL_KEYS
from peeky.overlay.text import MISSING, OverlayRow
from peeky.overlay.thresholds import Level

# Dark tile fill; alpha ~220 keeps text readable over bright games.
TILE_BG = QColor(20, 22, 28, 220)
TILE_TEXT = QColor(240, 242, 245)
TILE_LABEL = QColor(150, 156, 168)
TILE_GOOD = QColor(120, 200, 160)
TILE_WARN = QColor(235, 200, 90)
TILE_BAD = QColor(240, 80, 80)

_Graph = tuple[Sequence[float], Sequence[bool], int]


@dataclass(frozen=True, slots=True)
class _ChromeOp:
    width: int
    height: int


@dataclass(frozen=True, slots=True)
class _TextOp:
    """A caption in the label colour. ``font`` names a ``TileStyle`` attribute."""

    x: int
    baseline: int
    text: str
    font: str


@dataclass(frozen=True, slots=True)
class _GraphOp:
    """Graph background; ``reference_y`` only while the line does not move."""

    x: float
    y: float
    w: float
    h: float
    reference_y: float | None


StaticOp = _ChromeOp | _TextOp | _GraphOp


@dataclass(slots=True)
class _Sink:
    """One pass: ``ops`` collects the static parts, ``painter`` paints the dynamic ones.

    Both ``None`` only measures.
    """

    painter: QPainter | None = None
    ops: list[StaticOp] | None = None

    @property
    def active(self) -> bool:
        return self.painter is not None or self.ops is not None


_Paint = Callable[[_Sink, int, int, int, _Graph], None]


@dataclass(frozen=True, slots=True)
class _Item:
    group: str
    height: int
    paint: _Paint


def _line_metrics(fonts: Iterable[QFont]) -> tuple[int, int]:
    """(ascent, height) of one line that mixes ``fonts`` on a shared baseline."""
    metrics = [QFontMetrics(font) for font in fonts]
    ascent = max(m.ascent() for m in metrics)
    descent = max(m.descent() for m in metrics)
    return ascent, max(max(m.height() for m in metrics), ascent + descent)


def _advance(font: QFont, text: str) -> int:
    return QFontMetrics(font).horizontalAdvance(text)


class TileStyle:
    """Fonts and measures for one scale."""

    def __init__(self, metrics: TileMetrics) -> None:
        # Frametime of one refresh of the game's monitor (M9.1). The window sets it; the
        # static ops carry the line's y, so another value gives another cache key.
        self.reference_ms = REFERENCE_MS
        self._make_fonts(metrics)
        self.m = metrics  # ``_column`` reads ``label_gap``
        self.m = replace(
            metrics,
            label_width=self._column(SENSOR_LABEL_KEYS, metrics.label_width),
            frame_label_width=self._column(FRAME_LABEL_KEYS, metrics.frame_label_width),
        )
        self._row_ascent, self._row_height = _line_metrics((self.row_font, self.value_font))

    def width_for(self, max_width: int | None = None) -> int:
        """Tile width in px, never from a live value.

        ``max_width`` (the free width of the screen) caps the result.
        """
        if max_width is None:
            return self.m.width
        return min(self.m.width, max(max_width, 1))

    def _make_fonts(self, metrics: TileMetrics) -> None:
        strong = QFont.Weight.DemiBold
        normal = QFont.Weight.Normal
        self.process_font = make_font(FONT_FAMILY, metrics.process_pt, normal)
        self.fps_font = make_font(FONT_FAMILY, metrics.fps_pt, strong)
        self.unit_font = make_font(FONT_FAMILY, metrics.unit_pt, normal)
        self.title_font = make_font(FONT_FAMILY, metrics.title_pt, strong)
        self.row_font = make_font(FONT_FAMILY, metrics.row_pt, normal)
        self.value_font = make_font(FONT_FAMILY, metrics.row_pt, strong)
        enable_tabular(
            (
                self.process_font,
                self.fps_font,
                self.unit_font,
                self.title_font,
                self.row_font,
                self.value_font,
            )
        )

    # --- measures -----------------------------------------------------------------

    def _column(self, keys: Sequence[str], minimum: int) -> int:
        """Label column: widest measured caption plus ``label_gap``, at least ``minimum``."""
        widest = max(_advance(self.row_font, LONG_LABELS[key]) for key in keys)
        return max(minimum, widest + self.m.label_gap)

    def height(self, c: TileContent) -> int:
        return self._walk(c, _Sink(), None, self.width_for())

    def paint(self, painter: QPainter, c: TileContent, size: tuple[int, int], graph: _Graph) -> int:
        """Paint the tile. ``graph`` = (frametimes, stutter flags, graph length).

        Static pass first, then the dynamic pass. Returns the y below the last
        painted section plus the bottom padding, which equals ``height(c)`` (tested).
        """
        self.paint_static(painter, self.static_ops(c, size, graph))
        return self.paint_dynamic(painter, c, size, graph)

    def static_ops(
        self, c: TileContent, size: tuple[int, int], graph: _Graph
    ) -> tuple[StaticOp, ...]:
        """What the static pass paints, as hashable data (the cache key)."""
        width, height = size
        ops: list[StaticOp] = [_ChromeOp(width, height)]
        self._walk(c, _Sink(ops=ops), graph, width)
        return tuple(ops)

    def paint_static(self, painter: QPainter, ops: Iterable[StaticOp]) -> None:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        for op in ops:
            if isinstance(op, _ChromeOp):
                self._paint_chrome(painter, op.width, op.height)
            elif isinstance(op, _TextOp):
                painter.setFont(getattr(self, op.font))
                self._text(painter, op.x, op.baseline, op.text, TILE_LABEL)
            else:
                rect = Rect(op.x, op.y, op.w, op.h)
                draw_graph_background(painter, rect, DEFAULT_GRAPH_COLORS, op.reference_y)

    def paint_dynamic(
        self, painter: QPainter, c: TileContent, size: tuple[int, int], graph: _Graph
    ) -> int:
        """Values, units and the graph series. Returns ``height(c)``."""
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        return self._walk(c, _Sink(painter=painter), graph, size[0])

    def _walk(
        self,
        c: TileContent,
        sink: _Sink,
        graph: _Graph | None,
        width: int,
    ) -> int:
        m = self.m
        x = m.padding_x
        inner = max(width - 2 * m.padding_x, 0)
        y = m.padding_y
        previous: str | None = None
        for item in self._items(c):
            if previous is not None:
                y += self._gap(previous, item.group)
            if sink.active and graph is not None:
                item.paint(sink, x, y, inner, graph)
            y += item.height
            previous = item.group
        return y + m.padding_y

    def _gap(self, previous: str, group: str) -> int:
        if previous != group:
            return self.m.section_gap
        if group in {"frame", "sensor"}:
            return self.m.row_gap
        return 0

    # --- items --------------------------------------------------------------------

    def _items(self, c: TileContent) -> list[_Item]:
        items = [
            self._line_item("header", c.process, self.process_font, TILE_LABEL),
            self._fps_item(c),
        ]
        if c.graph:
            items.append(self._graph_item())
        for row in c.frame_rows:
            items.append(self._row_item("frame", row, self.m.frame_label_width))
        if c.gpu_name is not None:
            items.append(self._title_item(c.gpu_name))
        for row in c.sensor_rows:
            items.append(self._row_item("sensor", row, self.m.label_width))
        return items

    def _line_item(self, group: str, text: str, font: QFont, color: QColor) -> _Item:
        height = QFontMetrics(font).height()

        def paint(
            sink: _Sink,
            x: int,
            y: int,
            inner: int,
            _graph: _Graph,
            text: str = text,
            font: QFont = font,
            color: QColor = color,
        ) -> None:
            self._paint_line(sink, x, y, inner, text, font, color)

        return _Item(group, height, paint)

    def _title_item(self, name: str) -> _Item:
        color = TILE_LABEL if name == MISSING else TILE_TEXT
        return self._line_item("sensor", name, self.title_font, color)

    def _fps_item(self, c: TileContent) -> _Item:
        _ascent, height = _line_metrics((self.fps_font, self.unit_font))

        def paint(
            sink: _Sink,
            x: int,
            y: int,
            inner: int,
            _graph: _Graph,
            value: str = c.fps,
            level: Level | None = c.fps_level,
        ) -> None:
            self._paint_fps(sink, x, y, inner, value, level)

        return _Item("header", height, paint)

    def _row_item(self, group: str, row: OverlayRow, label_width: int) -> _Item:
        def paint(
            sink: _Sink,
            x: int,
            y: int,
            inner: int,
            _graph: _Graph,
            row: OverlayRow = row,
            label_width: int = label_width,
        ) -> None:
            self._paint_row(sink, x, y, inner, row, label_width)

        return _Item(group, self._row_height, paint)

    def _graph_item(self) -> _Item:
        height = self.m.graph_height

        def paint(sink: _Sink, x: int, y: int, inner: int, graph: _Graph) -> None:
            self._paint_graph(sink, x, y, inner, graph)

        return _Item("graph", height, paint)

    # --- painting -----------------------------------------------------------------

    def _paint_chrome(self, painter: QPainter, width: int, height: int) -> None:
        path = QPainterPath()
        path.addRoundedRect(0.0, 0.0, float(width), float(height), self.m.radius, self.m.radius)
        painter.fillPath(path, TILE_BG)

    def _level_color(self, level: Level | None) -> QColor | None:
        if level == Level.GOOD:
            return TILE_GOOD
        if level == Level.WARN:
            return TILE_WARN
        if level == Level.BAD:
            return TILE_BAD
        return None

    def _value_color(self, level: Level | None, value: str) -> QColor:
        if value == MISSING:
            return TILE_LABEL
        tint = self._level_color(level)
        if tint is not None:
            return tint
        return TILE_TEXT

    @staticmethod
    def _text(painter: QPainter, x: float, baseline: float, text: str, color: QColor) -> None:
        if not text:
            return
        painter.setPen(color)
        painter.drawText(int(x), int(baseline), text)

    def _paint_line(
        self, sink: _Sink, x: int, y: int, inner: int, text: str, font: QFont, color: QColor
    ) -> None:
        painter = sink.painter
        if painter is None:
            return
        metrics = QFontMetrics(font)
        painter.setFont(font)
        shown = metrics.elidedText(text, Qt.TextElideMode.ElideRight, max(inner, 0))
        self._text(painter, x, y + metrics.ascent(), shown, color)

    def _paint_fps(
        self, sink: _Sink, x: int, y: int, inner: int, value: str, level: Level | None
    ) -> None:
        painter = sink.painter
        if painter is None:
            return
        font = self.fps_font
        ascent, _height = _line_metrics((font, self.unit_font))
        baseline = y + ascent
        # A width too narrow for the number cuts the unit first, then the number.
        room = max(inner, 0)
        shown = QFontMetrics(font).elidedText(value, Qt.TextElideMode.ElideRight, room)
        painter.setFont(font)
        self._text(painter, x, baseline, shown, self._value_color(level, value))
        unit_x = _advance(font, shown) + self.m.unit_gap
        if shown == value and unit_x < room:
            unit_metrics = QFontMetrics(self.unit_font)
            unit = unit_metrics.elidedText("FPS", Qt.TextElideMode.ElideRight, room - unit_x)
            painter.setFont(self.unit_font)
            self._text(painter, x + unit_x, baseline, unit, TILE_LABEL)

    def _paint_row(
        self, sink: _Sink, x: int, y: int, inner: int, row: OverlayRow, label_width: int
    ) -> None:
        baseline = y + self._row_ascent
        # A caption outside the samples (never the built-in ones) still keeps clear.
        column = max(label_width, _advance(self.row_font, row.label) + self.m.label_gap)
        if sink.ops is not None:
            sink.ops.append(_TextOp(x, baseline, row.label, "row_font"))
        painter = sink.painter
        if painter is None:
            return
        value_width = max(inner - column, 0)
        value_metrics = QFontMetrics(self.value_font)
        shown = value_metrics.elidedText(row.value, Qt.TextElideMode.ElideRight, value_width)
        painter.setFont(self.value_font)
        color = self._value_color(row.level, row.value)
        self._text(painter, x + column, baseline, shown, color)

    def _draw_graph(self, sink: _Sink, rect: Rect, graph: _Graph) -> None:
        """Background (static) and series (dynamic).

        The reference line is static only while no frametime lifts the scale;
        otherwise it moves with the data and is painted in the dynamic pass.
        """
        frametimes, stutters, frames = graph
        if sink.ops is not None:
            # Cheap check, no points: this runs every tick to build the cache key.
            fixed_y = fixed_reference_y(frametimes, rect, self.reference_ms, frames=frames)
            sink.ops.append(_GraphOp(rect.x, rect.y, rect.w, rect.h, fixed_y))
        if sink.painter is not None:
            geometry = graph_geometry(frametimes, stutters, rect, self.reference_ms, frames=frames)
            fixed = reference_is_fixed(geometry, self.reference_ms)
            draw_graph_series(
                sink.painter,
                geometry,
                DEFAULT_GRAPH_COLORS,
                reference_y=None if fixed else geometry.reference_y,
            )

    def _paint_graph(self, sink: _Sink, x: int, y: int, inner: int, graph: _Graph) -> None:
        rect = Rect(float(x), float(y), float(inner), float(self.m.graph_height))
        self._draw_graph(sink, rect, graph)

"""Measuring and painting the tile for one ``TileContent`` (M4.4, M8).

``TileStyle`` holds the fonts for one scale. Pass a ``ResolvedStyle`` and its
padding, radius, gaps, graph height, font sizes and colours win. Without one,
the measures and the Peeky colours from M4 stay. ``height`` and ``paint`` walk
the same sections, so the measured height always fits what is painted.

Empty ``TileContent.order`` keeps the old section order (countdown, summary,
fixed presets):

1. header: process name, optional status line, FPS number (big in "Benchmark")
2. big rows (Benchmark: 1%-Low, 0,1%-Low as big numbers)
3. frametime graph
4. frame rows (lows, stutters, limit, latency; "Kompakt": 1%-Low, GPU-Temp)
5. GPU name and sensor rows

A non-empty order (Standard) paints those ids in that order. The process name
stays first. Bar draws the same ids in one line, with a sparkline on the right.

Label columns come from the measured captions (``auto_width_samples``), never
narrower than the M4 columns with long labels, and 0 when labels are off. A row
is as tall as its tallest font. Automatic width measures fixed samples with the
same column split the rows use, so it never follows a live value.

Painting runs in two passes (M8.9). ``static_ops`` lists what does not follow a live
value: background, border, per-row pills, captions whose colour never changes
(colouring "nur der Wert") and the graph background with a reference line that
does not move. ``paint_static`` paints that list, ``paint_dynamic`` paints values,
row tints, units, bar text and the graph series on top. ``paint`` runs both on one
painter; ``render_cache.RenderCache`` keeps the static pass as a pixmap. Because
both paths use the same split and order, they give the same pixels.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, replace

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QFontMetrics, QPainter, QPainterPath, QPen

from peeky.overlay.fonts import (
    FONT_WEIGHTS,
    draw_text,
    effect_padding,
    enable_tabular,
    make_font,
    resolved_family,
)
from peeky.overlay.graph import (
    DEFAULT_GRAPH_COLORS,
    REFERENCE_MS,
    GraphColors,
    Rect,
    draw_graph_background,
    draw_graph_series,
    fixed_reference_y,
    graph_geometry,
    reference_is_fixed,
)
from peeky.overlay.layouts import SENSOR_ROW_KEYS, TileContent, TileMetrics
from peeky.overlay.style import (
    GPU_NAME_SAMPLE,
    ResolvedStyle,
    auto_width_samples,
    label_for,
    value_samples,
)
from peeky.overlay.text import MISSING, OverlayRow, caption
from peeky.overlay.thresholds import Level
from peeky.settings import (
    BackgroundShape,
    ColorTarget,
    FpsPlacement,
    GraphStyle,
    LabelStyle,
    OverlayStyle,
    TextEffect,
    ValueAlign,
    WidthMode,
)

# Dark tile fill; alpha ~220 keeps text readable over bright games.
TILE_BG = QColor(20, 22, 28, 220)
TILE_TEXT = QColor(240, 242, 245)
TILE_LABEL = QColor(150, 156, 168)

_BAR_SEPARATOR = " · "
_SPARK_LINES_WIDE = 4  # sparkline width in text-line heights
_SPARK_LINES_HIGH = 1.5  # sparkline height at most this many text-line heights

_Graph = tuple[Sequence[float], Sequence[bool], int]


@dataclass(frozen=True, slots=True)
class _ChromeOp:
    width: int
    height: int


@dataclass(frozen=True, slots=True)
class _PillOp:
    """A per-row pill in the background colour."""

    x: float
    y: float
    w: float
    h: float


@dataclass(frozen=True, slots=True)
class _TextOp:
    """A caption. ``font`` and ``color`` name ``TileStyle`` attributes."""

    x: int
    baseline: int
    text: str
    font: str
    color: str


@dataclass(frozen=True, slots=True)
class _GraphOp:
    """Graph background; ``reference_y`` only while the line does not move."""

    x: float
    y: float
    w: float
    h: float
    reference_y: float | None


StaticOp = _ChromeOp | _PillOp | _TextOp | _GraphOp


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


@dataclass(frozen=True, slots=True)
class _Piece:
    text: str
    color: QColor
    font: QFont


@dataclass(frozen=True, slots=True)
class _Chunk:
    """One bar piece. ``level`` colours a value; separators keep ``None``."""

    pieces: tuple[_Piece, ...]
    level: Level | None
    value: str = ""


@dataclass(frozen=True, slots=True)
class _BarBox:
    ascent: int
    text_height: int
    spark_height: int
    height: int


def _qcolor(rgba: tuple[int, int, int, int]) -> QColor:
    return QColor(*rgba)


def _line_metrics(fonts: Iterable[QFont]) -> tuple[int, int]:
    """(ascent, height) of one line that mixes ``fonts`` on a shared baseline."""
    metrics = [QFontMetrics(font) for font in fonts]
    ascent = max(m.ascent() for m in metrics)
    descent = max(m.descent() for m in metrics)
    return ascent, max(max(m.height() for m in metrics), ascent + descent)


def _advance(font: QFont, text: str) -> int:
    return QFontMetrics(font).horizontalAdvance(text)


class TileStyle:
    """Fonts and measures for one scale, optionally from a resolved style."""

    def __init__(self, metrics: TileMetrics, resolved: ResolvedStyle | None = None) -> None:
        self.tabular_ok = False
        # Frametime of one refresh of the game's monitor (M9.1). The window sets it; the
        # static ops carry the line's y, so another value gives another cache key.
        self.reference_ms = REFERENCE_MS
        self._apply_look(resolved)
        if resolved is None:
            self.m = metrics
            self.width_mode = WidthMode.FIXED
            self.show_units = True
            self._legacy_fonts(metrics)
        else:
            extra = effect_padding(self.text_effect, self.outline_px, self.shadow_px)
            width = resolved.width if resolved.width_mode == WidthMode.FIXED else metrics.width
            self.m = replace(
                metrics,
                width=width,
                padding_x=resolved.padding_x + extra,
                padding_y=resolved.padding_y + extra,
                radius=resolved.radius,
                graph_height=resolved.graph_height,
                row_gap=resolved.row_gap,
                section_gap=resolved.section_gap,
                process_pt=resolved.process_pt,
                fps_pt=resolved.fps_pt,
                big_fps_pt=resolved.big_fps_pt,
                big_row_pt=resolved.big_row_pt,
                unit_pt=resolved.unit_pt,
                title_pt=resolved.value_pt,
                row_pt=resolved.label_pt,
            )
            self.width_mode = resolved.width_mode
            self.show_units = resolved.show_units
            self._resolved_fonts(resolved)
        self._samples = auto_width_samples(
            OverlayStyle(show_units=self.show_units, label_style=self.label_style)
        )
        self.m = replace(
            self.m,
            label_width=self._column("sensor_label", self.m.label_width),
            frame_label_width=self._column("frame_label", self.m.frame_label_width),
        )
        self._row_ascent, self._row_height = _line_metrics((self.row_font, self.value_font))
        if self.width_mode == WidthMode.AUTO:
            self.m = replace(self.m, width=self._auto_width())

    def width_for(self, content: TileContent, max_width: int | None = None) -> int:
        """Tile width in px. Automatic width uses samples, never live values.

        "Leiste" always measures its own width from the widest possible values of its
        checked ids; ``width_mode`` and ``width_px`` do not apply to it. ``max_width``
        (the free width of the screen) caps the result; a capped bar ends in "…".
        """
        width = self._bar_width(content) if content.bar else self.m.width
        if max_width is not None:
            width = min(width, max(max_width, 1))
        return width

    def _apply_look(self, resolved: ResolvedStyle | None) -> None:
        if resolved is None:
            self.background = TILE_BG
            self.border_color = QColor(0, 0, 0, 0)
            self.text_color = TILE_TEXT
            self.label_color = TILE_LABEL
            self.accent_color = TILE_TEXT
            self.good_color = QColor(120, 200, 160)
            self.warn_color = QColor(235, 200, 90)
            self.bad_color = QColor(240, 80, 80)
            self.effect_color = QColor(0, 0, 0)
            self.graph_colors = DEFAULT_GRAPH_COLORS
            self.background_shape = BackgroundShape.TILE
            self.text_effect = TextEffect.NONE
            self.outline_px = 0
            self.shadow_px = 0
            self.border_px = 0
            self.color_target = ColorTarget.VALUE
            self.value_align = ValueAlign.LEFT
            self.graph_style = GraphStyle.LINE
            self.show_graph_reference = True
            self.show_stutter_marks = True
            self.fps_placement = FpsPlacement.LARGE
            self.label_style = LabelStyle.LONG
            return
        self.background = _qcolor(resolved.background)
        self.border_color = _qcolor(resolved.border)
        self.text_color = _qcolor(resolved.text)
        self.label_color = _qcolor(resolved.label)
        self.accent_color = _qcolor(resolved.accent)
        self.good_color = _qcolor(resolved.good)
        self.warn_color = _qcolor(resolved.warn)
        self.bad_color = _qcolor(resolved.bad)
        self.effect_color = _qcolor(resolved.effect)
        self.graph_colors = GraphColors(
            good=self.good_color,
            warn=self.warn_color,
            bad=self.bad_color,
            reference=_qcolor(resolved.graph_reference),
            fill=_qcolor(resolved.graph_fill),
            stutter=self.bad_color,
        )
        self.background_shape = resolved.background_shape
        self.text_effect = resolved.text_effect
        self.outline_px = resolved.outline_px
        self.shadow_px = resolved.shadow_px
        self.border_px = resolved.border_px
        self.color_target = resolved.color_target
        self.value_align = resolved.value_align
        self.graph_style = resolved.graph_style
        self.show_graph_reference = resolved.show_graph_reference
        self.show_stutter_marks = resolved.show_stutter_marks
        self.fps_placement = resolved.fps_placement
        self.label_style = resolved.label_style

    def _legacy_fonts(self, metrics: TileMetrics) -> None:
        def font(points: float, bold: bool = False) -> QFont:
            face = QFont("Segoe UI")
            face.setPointSizeF(points)
            if bold:
                face.setWeight(QFont.Weight.DemiBold)
            return face

        self.process_font = font(metrics.process_pt)
        self.fps_font = font(metrics.fps_pt, True)
        self.big_fps_font = font(metrics.big_fps_pt, True)
        self.big_row_font = font(metrics.big_row_pt, True)
        self.unit_font = font(metrics.unit_pt)
        self.title_font = font(metrics.title_pt, True)
        self.row_font = font(metrics.row_pt)
        self.value_font = font(metrics.row_pt, True)

    def _resolved_fonts(self, resolved: ResolvedStyle) -> None:
        family = resolved_family(resolved.font_family, QFontDatabase.families())
        strong = FONT_WEIGHTS[resolved.font_weight]
        normal = QFont.Weight.Normal
        self.process_font = make_font(family, resolved.process_pt, normal)
        self.fps_font = make_font(family, resolved.fps_pt, strong)
        self.big_fps_font = make_font(family, resolved.big_fps_pt, strong)
        self.big_row_font = make_font(family, resolved.big_row_pt, strong)
        self.unit_font = make_font(family, resolved.unit_pt, normal)
        self.title_font = make_font(family, resolved.value_pt, strong)
        self.row_font = make_font(family, resolved.label_pt, normal)
        self.value_font = make_font(family, resolved.value_pt, strong)
        if resolved.tabular_figures:
            self.tabular_ok = enable_tabular(
                (
                    self.process_font,
                    self.fps_font,
                    self.big_fps_font,
                    self.big_row_font,
                    self.unit_font,
                    self.title_font,
                    self.row_font,
                    self.value_font,
                )
            )

    # --- measures -----------------------------------------------------------------

    def _widest(self, role: str, font: QFont) -> int:
        texts = [sample.text for sample in self._samples if sample.role == role]
        return max((_advance(font, text) for text in texts), default=0)

    def _column(self, role: str, minimum: int) -> int:
        """Label column: widest measured caption plus ``label_gap``; 0 without labels.

        Long labels never go below the M4 column, so the default tile keeps its look.
        """
        widest = self._widest(role, self.row_font)
        if widest == 0:
            return 0
        need = widest + self.m.label_gap
        return max(minimum, need) if self.label_style == LabelStyle.LONG else need

    def _auto_width(self) -> int:
        """Widest fixed sample per section, plus padding and border. Never a live value.

        Rows use the same split as ``_paint_row``: label column plus value.
        """
        m = self.m
        units = self._widest("unit", self.unit_font)
        unit_part = units + m.unit_gap if units else 0
        numbers = max(
            self._widest("fps", font)
            for font in (self.fps_font, self.big_fps_font, self.big_row_font)
        )
        content = max(
            self._widest("process", self.process_font),
            self._widest("title", self.title_font),
            numbers + unit_part,
            m.frame_label_width + self._widest("frame_value", self.value_font),
            m.label_width + self._widest("sensor_value", self.value_font),
        )
        return max(1, content + 2 * m.padding_x + 2 * self.border_px)

    def height(self, c: TileContent) -> int:
        return self._walk(c, _Sink(), None, self.width_for(c))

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
            elif isinstance(op, _PillOp):
                self._pill(painter, op.x, op.y, op.w, op.h, self.background)
            elif isinstance(op, _TextOp):
                painter.setFont(getattr(self, op.font))
                self._text(painter, op.x, op.baseline, op.text, getattr(self, op.color))
            else:
                rect = Rect(op.x, op.y, op.w, op.h)
                draw_graph_background(painter, rect, self.graph_colors, op.reference_y)

    def paint_dynamic(
        self, painter: QPainter, c: TileContent, size: tuple[int, int], graph: _Graph
    ) -> int:
        """Values, tints, units, bar text and the graph series. Returns ``height(c)``."""
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        return self._walk(c, _Sink(painter=painter), graph, size[0])

    @property
    def _static_captions(self) -> bool:
        """Captions go into the static pass only while their colour never changes.

        "Wert und Beschriftung" tints them, "Zeilenhintergrund" paints a tint that
        must lie under them; both keep captions in the dynamic pass.
        """
        return self.color_target == ColorTarget.VALUE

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
        if c.bar:
            y = self._bar(sink, c, x, y, inner, graph)
            return y + m.padding_y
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
        if c.order:
            return self._ordered_items(c)
        return self._legacy_items(c)

    def _legacy_fps_as_row(self, c: TileContent) -> bool:
        """FPS "als normale Zeile" in the fixed presets.

        "Kompakt" puts it first among the frame rows, "Benchmark" first among the
        big rows. A tile with nothing else ("Nur FPS", the countdown) keeps it big.
        """
        if self.fps_placement != FpsPlacement.ROW or c.fps is None:
            return False
        return bool(c.big_rows) if c.big else bool(c.frame_rows)

    def _legacy_items(self, c: TileContent) -> list[_Item]:
        items: list[_Item] = []
        fps_row = self._legacy_fps_as_row(c)
        if c.process is not None:
            items.append(self._line_item("header", c.process, self.process_font, self.label_color))
        if c.status is not None:
            items.append(self._line_item("header", c.status, self.row_font, self.label_color))
        if c.fps is not None and not fps_row:
            font = self.big_fps_font if c.big else self.fps_font
            items.append(
                self._big_item("header", c.fps, c.fps_unit, font, c.fps_level, accent=True)
            )
        if fps_row and c.big:
            unit = c.fps_unit or caption("fps", "FPS", self.label_style)
            items.append(
                self._big_item(
                    "big", c.fps or "", unit, self.big_row_font, c.fps_level, accent=True
                )
            )
        for row in c.big_rows:
            items.append(
                self._big_item(
                    "big", row.value, row.label, self.big_row_font, row.level, accent=False
                )
            )
        if c.graph:
            items.append(self._graph_item())
        if fps_row and not c.big:
            items.append(self._fps_item(c, True))
        for row in c.frame_rows:
            items.append(self._row_item("frame", row, self.m.frame_label_width))
        if c.gpu_name is not None:
            items.append(self._title_item(c.gpu_name))
        for row in c.sensor_rows:
            items.append(self._row_item("sensor", row, self.m.label_width))
        return items

    def _ordered_items(self, c: TileContent) -> list[_Item]:
        items: list[_Item] = []
        if c.process is not None:
            items.append(self._line_item("header", c.process, self.process_font, self.label_color))
        if c.status is not None:
            items.append(self._line_item("header", c.status, self.row_font, self.label_color))
        rows = {row.key: row for row in (*c.frame_rows, *c.sensor_rows, *c.big_rows)}
        fps_as_row = self.fps_placement == FpsPlacement.ROW and not c.big
        for key in c.order:
            if key == "fps" and c.fps is not None:
                items.append(self._fps_item(c, fps_as_row))
            elif key == "graph" and c.graph:
                items.append(self._graph_item())
            elif key == "gpu_name" and c.gpu_name is not None:
                items.append(self._title_item(c.gpu_name))
            elif key in rows:
                group = "sensor" if key in SENSOR_ROW_KEYS else "frame"
                column = self.m.label_width if group == "sensor" else self.m.frame_label_width
                items.append(self._row_item(group, rows[key], column))
        return items

    def _fps_item(self, c: TileContent, as_row: bool) -> _Item:
        if not as_row:
            font = self.big_fps_font if c.big else self.fps_font
            return self._big_item("header", c.fps or "", c.fps_unit, font, c.fps_level, accent=True)
        label = caption("fps", "FPS", self.label_style)
        value = c.fps or ""
        if c.fps_unit and not label and value != MISSING:
            value = f"{value} {c.fps_unit}".strip()
        row = OverlayRow(label, value, "fps", c.fps_level)
        return self._row_item("frame", row, self.m.frame_label_width, accent=True)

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
        color = self.label_color if name == MISSING else self.text_color
        return self._line_item("sensor", name, self.title_font, color)

    def _big_fonts(self, font: QFont, unit: str) -> tuple[QFont, ...]:
        return (font, self.unit_font) if unit else (font,)

    def _big_item(
        self,
        group: str,
        value: str,
        unit: str,
        font: QFont,
        level: Level | None,
        *,
        accent: bool,
    ) -> _Item:
        _ascent, height = _line_metrics(self._big_fonts(font, unit))

        def paint(
            sink: _Sink,
            x: int,
            y: int,
            inner: int,
            _graph: _Graph,
            value: str = value,
            unit: str = unit,
            font: QFont = font,
            level: Level | None = level,
            accent: bool = accent,
        ) -> None:
            self._paint_big(sink, x, y, inner, value, unit, font, level, accent=accent)

        return _Item(group, height, paint)

    def _row_item(
        self, group: str, row: OverlayRow, label_width: int, *, accent: bool = False
    ) -> _Item:
        def paint(
            sink: _Sink,
            x: int,
            y: int,
            inner: int,
            _graph: _Graph,
            row: OverlayRow = row,
            label_width: int = label_width,
            accent: bool = accent,
        ) -> None:
            self._paint_row(sink, x, y, inner, row, label_width, accent=accent)

        return _Item(group, self._row_height, paint)

    def _graph_item(self) -> _Item:
        height = self.m.graph_height

        def paint(sink: _Sink, x: int, y: int, inner: int, graph: _Graph) -> None:
            self._paint_graph(sink, x, y, inner, graph)

        return _Item("graph", height, paint)

    # --- painting -----------------------------------------------------------------

    def _paint_chrome(self, painter: QPainter, width: int, height: int) -> None:
        if self.background_shape == BackgroundShape.NONE:
            return
        if self.background_shape == BackgroundShape.TILE:
            path = QPainterPath()
            path.addRoundedRect(0.0, 0.0, float(width), float(height), self.m.radius, self.m.radius)
            painter.fillPath(path, self.background)
        if self.border_px <= 0:
            return
        inset = self.border_px / 2
        radius = max(float(self.m.radius) - inset, 0.0)
        stroke = QPainterPath()
        stroke.addRoundedRect(
            inset,
            inset,
            float(width) - self.border_px,
            float(height) - self.border_px,
            radius,
            radius,
        )
        pen = QPen(self.border_color, float(self.border_px))
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.strokePath(stroke, pen)

    def _pill(
        self, painter: QPainter, x: float, y: float, w: float, h: float, color: QColor
    ) -> None:
        if w <= 0 or h <= 0 or color.alpha() == 0:
            return
        path = QPainterPath()
        radius = min(float(self.m.radius), h / 2)
        path.addRoundedRect(x, y, w, h, radius, radius)
        painter.fillPath(path, color)

    def _paint_row_chrome(
        self,
        sink: _Sink,
        x: int,
        y: int,
        w: int,
        h: int,
        level: Level | None,
        value: str,
        *,
        background: bool = True,
    ) -> None:
        """Static per-row pill, then (dynamic) the level tint for "Zeilenhintergrund"."""
        per_row = background and self.background_shape == BackgroundShape.PER_ROW
        if per_row and sink.ops is not None:
            sink.ops.append(_PillOp(x, y, w, h))
        painter = sink.painter
        if painter is None:
            return
        if self.color_target != ColorTarget.ROW_BACKGROUND or level is None or value == MISSING:
            return
        tint = self._level_color(level)
        if tint is None:
            return
        color = QColor(tint)
        color.setAlpha(96)
        inset = 1 if self.background_shape == BackgroundShape.PER_ROW else 0
        self._pill(painter, x + inset, y + inset, w - 2 * inset, h - 2 * inset, color)

    def _level_color(self, level: Level | None) -> QColor | None:
        if level == Level.GOOD:
            return self.good_color
        if level == Level.WARN:
            return self.warn_color
        if level == Level.BAD:
            return self.bad_color
        return None

    def _value_color(self, level: Level | None, value: str, *, accent: bool) -> QColor:
        if value == MISSING:
            return self.label_color
        if self.color_target == ColorTarget.ROW_BACKGROUND:
            return self.accent_color if accent and level is None else self.text_color
        tint = self._level_color(level)
        if tint is not None:
            return tint
        return self.accent_color if accent else self.text_color

    def _caption_color(self, level: Level | None) -> QColor:
        if self.color_target == ColorTarget.VALUE_AND_LABEL:
            tint = self._level_color(level)
            if tint is not None:
                return tint
        return self.label_color

    def _text(self, painter: QPainter, x: float, baseline: float, text: str, color: QColor) -> None:
        draw_text(
            painter,
            x,
            baseline,
            text,
            color,
            self.text_effect,
            self.effect_color,
            self.outline_px,
            self.shadow_px,
        )

    def _paint_line(
        self, sink: _Sink, x: int, y: int, inner: int, text: str, font: QFont, color: QColor
    ) -> None:
        metrics = QFontMetrics(font)
        self._paint_row_chrome(sink, x, y, inner, metrics.height(), None, text)
        painter = sink.painter
        if painter is None:
            return
        painter.setFont(font)
        shown = metrics.elidedText(text, Qt.TextElideMode.ElideRight, max(inner, 0))
        self._text(painter, x, y + metrics.ascent(), shown, color)

    def _paint_big(
        self,
        sink: _Sink,
        x: int,
        y: int,
        inner: int,
        value: str,
        unit: str,
        font: QFont,
        level: Level | None,
        *,
        accent: bool,
    ) -> None:
        ascent, height = _line_metrics(self._big_fonts(font, unit))
        self._paint_row_chrome(sink, x, y, inner, height, level, value)
        painter = sink.painter
        if painter is None:
            return
        baseline = y + ascent
        # A fixed width too narrow for the number cuts the unit first, then the number.
        room = max(inner, 0)
        shown = QFontMetrics(font).elidedText(value, Qt.TextElideMode.ElideRight, room)
        painter.setFont(font)
        self._text(painter, x, baseline, shown, self._value_color(level, value, accent=accent))
        unit_x = _advance(font, shown) + self.m.unit_gap
        if unit and shown == value and unit_x < room:
            unit_metrics = QFontMetrics(self.unit_font)
            unit_shown = unit_metrics.elidedText(unit, Qt.TextElideMode.ElideRight, room - unit_x)
            painter.setFont(self.unit_font)
            self._text(painter, x + unit_x, baseline, unit_shown, self._caption_color(level))

    def _paint_row(
        self,
        sink: _Sink,
        x: int,
        y: int,
        inner: int,
        row: OverlayRow,
        label_width: int,
        *,
        accent: bool = False,
    ) -> None:
        self._paint_row_chrome(sink, x, y, inner, self._row_height, row.level, row.value)
        baseline = y + self._row_ascent
        column = label_width
        painter = sink.painter
        if row.label:
            # A caption outside the samples (never the built-in ones) still keeps clear.
            column = max(column, _advance(self.row_font, row.label) + self.m.label_gap)
            if self._static_captions:
                if sink.ops is not None:
                    sink.ops.append(_TextOp(x, baseline, row.label, "row_font", "label_color"))
            elif painter is not None:
                painter.setFont(self.row_font)
                self._text(painter, x, baseline, row.label, self._caption_color(row.level))
        if painter is None:
            return
        value_width = max(inner - column, 0)
        value_metrics = QFontMetrics(self.value_font)
        shown = value_metrics.elidedText(row.value, Qt.TextElideMode.ElideRight, value_width)
        if self.value_align == ValueAlign.RIGHT:
            advance = value_metrics.horizontalAdvance(shown)
            vx = x + column + max(value_width - advance, 0)
        else:
            vx = x + column
        painter.setFont(self.value_font)
        self._text(
            painter, vx, baseline, shown, self._value_color(row.level, row.value, accent=accent)
        )

    def _draw_graph(self, sink: _Sink, rect: Rect, graph: _Graph) -> None:
        """Background (static) and series (dynamic).

        The reference line is static only while no frametime lifts the scale;
        otherwise it moves with the data and is painted in the dynamic pass.
        """
        frametimes, stutters, frames = graph
        if sink.ops is not None:
            # Cheap check, no points: this runs every tick to build the cache key.
            fixed_y = fixed_reference_y(frametimes, rect, self.reference_ms, frames=frames)
            static_y = fixed_y if self.show_graph_reference else None
            sink.ops.append(_GraphOp(rect.x, rect.y, rect.w, rect.h, static_y))
        if sink.painter is not None:
            geometry = graph_geometry(frametimes, stutters, rect, self.reference_ms, frames=frames)
            fixed = reference_is_fixed(geometry, self.reference_ms)
            reference = geometry.reference_y if self.show_graph_reference else None
            draw_graph_series(
                sink.painter,
                geometry,
                self.graph_colors,
                style=self.graph_style,
                reference_y=None if fixed else reference,
                show_stutter_marks=self.show_stutter_marks,
            )

    def _paint_graph(self, sink: _Sink, x: int, y: int, inner: int, graph: _Graph) -> None:
        rect = Rect(float(x), float(y), float(inner), float(self.m.graph_height))
        self._draw_graph(sink, rect, graph)

    # --- bar ("Leiste") -----------------------------------------------------------

    def _bar_fonts(self, c: TileContent) -> tuple[QFont, ...]:
        fonts = [self.row_font, self.value_font]
        if "fps" in c.order and c.fps is not None:
            fonts.extend((self.fps_font, self.unit_font))
        return tuple(fonts)

    def _bar_box(self, c: TileContent) -> _BarBox:
        """Line measures: tallest font, sparkline at most 1,5 lines and the graph height."""
        ascent, text_h = _line_metrics(self._bar_fonts(c))
        spark_h = 0
        if c.graph:
            spark_h = max(1, min(self.m.graph_height, round(text_h * _SPARK_LINES_HIGH)))
        return _BarBox(ascent, text_h, spark_h, max(text_h, spark_h))

    def _spark_width(self, c: TileContent, inner: int, text_h: int) -> tuple[int, int]:
        """(sparkline width, gap before it). Both 0 without a graph or room."""
        if not c.graph:
            return 0, 0
        spark = min(text_h * _SPARK_LINES_WIDE, inner // 3)
        gap = self.m.section_gap
        if spark <= 0 or spark + gap >= inner:
            return 0, 0
        return spark, gap

    def _bar_width(self, c: TileContent) -> int:
        """The widest possible values of the checked ids, whatever ``width_mode`` says."""
        values = value_samples(self.show_units)
        rows = tuple(
            OverlayRow(label_for(key, self.label_style), values[key], key)
            for key in c.order
            if key in values and key not in {"fps", "gpu_name"}
        )
        sample = replace(
            c,
            fps=values["fps"] if c.fps is not None else None,
            fps_unit="FPS" if self.show_units else "",
            fps_level=None,
            gpu_name=GPU_NAME_SAMPLE if c.gpu_name is not None else None,
            frame_rows=rows,
            sensor_rows=(),
            big_rows=(),
        )
        text_w = sum(self._chunk_width(chunk) for chunk in self._bar_chunks(sample))
        if c.graph:
            text_h = self._bar_box(c).text_height
            text_w += self.m.section_gap + text_h * _SPARK_LINES_WIDE
        return max(1, text_w + 2 * self.m.padding_x + 2 * self.border_px)

    def _bar(
        self,
        sink: _Sink,
        c: TileContent,
        x: int,
        y: int,
        inner: int,
        graph: _Graph | None,
    ) -> int:
        if c.status is not None:
            if sink.active:
                self._paint_line(sink, x, y, inner, c.status, self.row_font, self.label_color)
            y += QFontMetrics(self.row_font).height()
        box = self._bar_box(c)
        if sink.active:
            self._paint_bar_line(sink, c, x, y, inner, box, graph)
        return y + box.height

    def bar_line(self, c: TileContent, width: int) -> str:
        """The bar's text as painted at tile ``width`` (cut with "…" when too narrow)."""
        inner = max(width - 2 * self.m.padding_x, 0)
        box = self._bar_box(c)
        spark, gap = self._spark_width(c, inner, box.text_height)
        chunks = self._fit_chunks(self._bar_chunks(c), max(inner - spark - gap, 0))
        return "".join(piece.text for chunk in chunks for piece in chunk.pieces)

    def _paint_bar_line(
        self,
        sink: _Sink,
        c: TileContent,
        x: int,
        y: int,
        inner: int,
        box: _BarBox,
        graph: _Graph | None,
    ) -> None:
        """Line pill and sparkline background are static; the chunks follow the values."""
        spark, gap = self._spark_width(c, inner, box.text_height)
        text_w = max(inner - spark - gap, 0)
        if self.background_shape == BackgroundShape.PER_ROW and sink.ops is not None:
            sink.ops.append(_PillOp(x, y, inner, box.height))
        spark_rect: Rect | None = None
        if spark and graph is not None:
            spark_y = y + (box.height - box.spark_height) // 2
            spark_rect = Rect(
                float(x + inner - spark), float(spark_y), float(spark), float(box.spark_height)
            )
        painter = sink.painter
        if painter is None:
            if spark_rect is not None and graph is not None:
                self._draw_graph(sink, spark_rect, graph)
            return
        text_y = y + (box.height - box.text_height) // 2
        chunks = self._fit_chunks(self._bar_chunks(c), text_w)
        placed: list[tuple[int, int, _Chunk]] = []
        cursor = x
        for chunk in chunks:
            width = self._chunk_width(chunk)
            placed.append((cursor, width, chunk))
            cursor += width
        for start, width, chunk in placed:
            # The line already has its per-row pill. A second fill would darken it.
            self._paint_row_chrome(
                sink,
                start,
                text_y,
                width,
                box.text_height,
                chunk.level,
                chunk.value,
                background=False,
            )
        baseline = text_y + box.ascent
        for start, _width, chunk in placed:
            piece_x = start
            for piece in chunk.pieces:
                painter.setFont(piece.font)
                self._text(painter, piece_x, baseline, piece.text, piece.color)
                piece_x += _advance(piece.font, piece.text)
        if spark_rect is not None and graph is not None:
            self._draw_graph(sink, spark_rect, graph)

    def _bar_chunks(self, c: TileContent) -> list[_Chunk]:
        chunks: list[_Chunk] = []
        rows = {row.key: row for row in (*c.frame_rows, *c.sensor_rows, *c.big_rows)}
        for key in c.order:
            chunk = self._metric_chunk(c, key, rows)
            if chunk is None:
                continue
            if chunks:
                separator = _Piece(_BAR_SEPARATOR, self.label_color, self.row_font)
                chunks.append(_Chunk((separator,), None))
            chunks.append(chunk)
        return chunks

    def _metric_chunk(self, c: TileContent, key: str, rows: dict[str, OverlayRow]) -> _Chunk | None:
        if key == "graph":
            return None
        if key == "fps" and c.fps is not None:
            color = self._value_color(c.fps_level, c.fps, accent=True)
            pieces = [_Piece(c.fps, color, self.fps_font)]
            unit = c.fps_unit or caption("fps", "FPS", self.label_style)
            if unit:
                caption_color = self._caption_color(c.fps_level)
                pieces.append(_Piece(f" {unit}", caption_color, self.unit_font))
            return _Chunk(tuple(pieces), c.fps_level, c.fps)
        if key == "gpu_name" and c.gpu_name is not None:
            pieces = []
            label = caption("gpu_name", "", self.label_style)
            if label:
                pieces.append(_Piece(f"{label} ", self.label_color, self.row_font))
            name_color = self.label_color if c.gpu_name == MISSING else self.text_color
            pieces.append(_Piece(c.gpu_name, name_color, self.value_font))
            return _Chunk(tuple(pieces), None, c.gpu_name)
        row = rows.get(key)
        if row is None:
            return None
        pieces = []
        if row.label:
            pieces.append(_Piece(f"{row.label} ", self._caption_color(row.level), self.row_font))
        value_color = self._value_color(row.level, row.value, accent=False)
        pieces.append(_Piece(row.value, value_color, self.value_font))
        return _Chunk(tuple(pieces), row.level, row.value)

    @staticmethod
    def _chunk_width(chunk: _Chunk) -> int:
        return sum(_advance(piece.font, piece.text) for piece in chunk.pieces)

    def _fit_chunks(self, chunks: list[_Chunk], width: int) -> list[_Chunk]:
        """Chunks that fit ``width``; the line ends in "…" where it is cut.

        The piece at the cut is elided. When not even "…" fits there, earlier pieces
        make room for it, so a cut line always shows that something is missing.
        """
        if sum(self._chunk_width(chunk) for chunk in chunks) <= width:
            return chunks
        placed: list[tuple[int, _Piece]] = []  # (chunk index, piece) in paint order
        remain = max(width, 0)
        for index, chunk in enumerate(chunks):
            for piece in chunk.pieces:
                advance = _advance(piece.font, piece.text)
                if advance <= remain:
                    placed.append((index, piece))
                    remain -= advance
                    continue
                metrics = QFontMetrics(piece.font)
                elided = metrics.elidedText(piece.text, Qt.TextElideMode.ElideRight, remain)
                if elided.endswith("…"):
                    placed.append((index, _Piece(elided, piece.color, piece.font)))
                    return self._regroup(chunks, placed)
                ellipsis = _Piece("…", self.label_color, self.row_font)
                needed = _advance(ellipsis.font, ellipsis.text)
                while placed and remain < needed:
                    _index, dropped = placed.pop()
                    remain += _advance(dropped.font, dropped.text)
                if remain >= needed:
                    placed.append((index, ellipsis))
                return self._regroup(chunks, placed)
        return self._regroup(chunks, placed)

    @staticmethod
    def _regroup(chunks: list[_Chunk], placed: list[tuple[int, _Piece]]) -> list[_Chunk]:
        grouped: dict[int, list[_Piece]] = {}
        for index, piece in placed:
            grouped.setdefault(index, []).append(piece)
        return [
            _Chunk(tuple(pieces), chunks[index].level, chunks[index].value)
            for index, pieces in grouped.items()
        ]

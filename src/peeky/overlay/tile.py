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
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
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
    GraphColors,
    Rect,
    draw_frame_graph,
    graph_geometry,
)
from peeky.overlay.layouts import SENSOR_ROW_KEYS, TileContent, TileMetrics
from peeky.overlay.style import ResolvedStyle, auto_width_samples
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

_Graph = tuple[Sequence[float], Sequence[bool], int]
_Paint = Callable[[QPainter, int, int, int, _Graph], None]


@dataclass(frozen=True, slots=True)
class _Item:
    group: str
    height: int
    paint: _Paint


@dataclass(frozen=True, slots=True)
class _Chunk:
    """One bar piece. ``level`` colours a value; separators keep ``None``."""

    pieces: tuple[tuple[str, QColor], ...]
    level: Level | None


def _qcolor(rgba: tuple[int, int, int, int]) -> QColor:
    return QColor(*rgba)


class TileStyle:
    """Fonts and measures for one scale, optionally from a resolved style."""

    def __init__(self, metrics: TileMetrics, resolved: ResolvedStyle | None = None) -> None:
        self.tabular_ok = False
        self._apply_look(resolved)
        if resolved is None:
            self.m = metrics
            self._legacy_fonts(metrics)
            return
        extra = effect_padding(self.text_effect, self.outline_px, self.shadow_px)
        width = resolved.width if resolved.width_mode is WidthMode.FIXED else metrics.width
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
        self._resolved_fonts(resolved)
        if resolved.width_mode is WidthMode.AUTO:
            self.m = replace(self.m, width=self._auto_width(resolved))

    def width_for(self, content: TileContent) -> int:
        """Tile width in px. Automatic width uses samples, never ``content``."""
        del content
        return self.m.width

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

    def _auto_width(self, resolved: ResolvedStyle) -> int:
        """Widest fixed sample, plus padding and border. Never a live value."""
        samples = auto_width_samples(
            OverlayStyle(show_units=resolved.show_units, label_style=resolved.label_style)
        )
        fonts = {
            "process": self.process_font,
            "fps": self.fps_font,
            "value": self.value_font,
            "label": self.row_font,
        }
        widest = label_w = value_w = 0
        for sample in samples:
            advance = QFontMetrics(fonts[sample.role]).horizontalAdvance(sample.text)
            widest = max(widest, advance)
            if sample.role == "label":
                label_w = max(label_w, advance)
            elif sample.role == "value":
                value_w = max(value_w, advance)
        if label_w and value_w:
            widest = max(widest, label_w + value_w)
        return max(1, widest + 2 * self.m.padding_x + 2 * resolved.border_px)

    def height(self, c: TileContent) -> int:
        return self._walk(c, None, None, self.m.width)

    def paint(self, painter: QPainter, c: TileContent, size: tuple[int, int], graph: _Graph) -> int:
        """Paint the tile. ``graph`` = (frametimes, stutter flags, graph length).

        Returns the y below the last painted section plus the bottom padding, which
        equals ``height(c)`` (tested).
        """
        width, height = size
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        self._paint_chrome(painter, width, height)
        return self._walk(c, painter, graph, width)

    def _walk(
        self,
        c: TileContent,
        painter: QPainter | None,
        graph: _Graph | None,
        width: int,
    ) -> int:
        m = self.m
        x = m.padding_x
        inner = max(width - 2 * m.padding_x, 0)
        y = m.padding_y
        if c.bar:
            y = self._paint_bar(painter, c, x, y, inner, graph)
            return y + m.padding_y
        previous: str | None = None
        for item in self._items(c):
            if previous is not None:
                y += self._gap(previous, item.group)
            if painter is not None and graph is not None:
                item.paint(painter, x, y, inner, graph)
            y += item.height
            previous = item.group
        return y + m.padding_y

    def _gap(self, previous: str, group: str) -> int:
        if previous != group:
            return self.m.section_gap
        if group in {"frame", "sensor"}:
            return self.m.row_gap
        return 0

    def _items(self, c: TileContent) -> list[_Item]:
        if c.order:
            return self._ordered_items(c)
        return self._legacy_items(c)

    def _legacy_items(self, c: TileContent) -> list[_Item]:
        items: list[_Item] = []
        if c.process is not None:
            items.append(self._line_item("header", c.process, self.process_font, self.label_color))
        if c.status is not None:
            items.append(self._line_item("header", c.status, self.row_font, self.label_color))
        if c.fps is not None:
            font = self.big_fps_font if c.big else self.fps_font
            items.append(
                self._big_item("header", c.fps, c.fps_unit, font, c.fps_level, accent=True)
            )
        for row in c.big_rows:
            items.append(
                self._big_item(
                    "big", row.value, row.label, self.big_row_font, row.level, accent=False
                )
            )
        if c.graph:
            items.append(self._graph_item())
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
        fps_as_row = self.fps_placement is FpsPlacement.ROW and not c.big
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
        if c.fps_unit and not label:
            value = f"{value} {c.fps_unit}".strip()
        row = OverlayRow(label, value, "fps", c.fps_level)
        return self._row_item("frame", row, self.m.frame_label_width)

    def _line_item(self, group: str, text: str, font: QFont, color: QColor) -> _Item:
        height = QFontMetrics(font).height()

        def paint(
            painter: QPainter,
            x: int,
            y: int,
            inner: int,
            _graph: _Graph,
            text: str = text,
            font: QFont = font,
            color: QColor = color,
        ) -> None:
            self._paint_line(painter, x, y, inner, text, font, color)

        return _Item(group, height, paint)

    def _title_item(self, name: str) -> _Item:
        color = self.label_color if name == MISSING else self.text_color
        return self._line_item("sensor", name, self.title_font, color)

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
        height = QFontMetrics(font).height()

        def paint(
            painter: QPainter,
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
            self._paint_big(painter, x, y, inner, value, unit, font, level, accent=accent)

        return _Item(group, height, paint)

    def _row_item(self, group: str, row: OverlayRow, label_width: int) -> _Item:
        height = QFontMetrics(self.row_font).height()

        def paint(
            painter: QPainter,
            x: int,
            y: int,
            inner: int,
            _graph: _Graph,
            row: OverlayRow = row,
            label_width: int = label_width,
        ) -> None:
            self._paint_row(painter, x, y, inner, row, label_width)

        return _Item(group, height, paint)

    def _graph_item(self) -> _Item:
        height = self.m.graph_height

        def paint(painter: QPainter, x: int, y: int, inner: int, graph: _Graph) -> None:
            self._paint_graph(painter, x, y, inner, graph)

        return _Item("graph", height, paint)

    def _paint_chrome(self, painter: QPainter, width: int, height: int) -> None:
        if self.background_shape is BackgroundShape.NONE:
            return
        if self.background_shape is BackgroundShape.TILE:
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
        painter: QPainter,
        x: int,
        y: int,
        w: int,
        h: int,
        level: Level | None,
        value: str,
        *,
        background: bool = True,
    ) -> None:
        if background and self.background_shape is BackgroundShape.PER_ROW:
            self._pill(painter, x, y, w, h, self.background)
        if self.color_target is not ColorTarget.ROW_BACKGROUND or level is None or value == MISSING:
            return
        tint = self._level_color(level)
        if tint is None:
            return
        color = QColor(tint)
        color.setAlpha(96)
        inset = 1 if self.background_shape is BackgroundShape.PER_ROW else 0
        self._pill(painter, x + inset, y + inset, w - 2 * inset, h - 2 * inset, color)

    def _level_color(self, level: Level | None) -> QColor | None:
        if level is Level.GOOD:
            return self.good_color
        if level is Level.WARN:
            return self.warn_color
        if level is Level.BAD:
            return self.bad_color
        return None

    def _value_color(self, level: Level | None, value: str, *, accent: bool) -> QColor:
        if value == MISSING:
            return self.label_color
        if self.color_target is ColorTarget.ROW_BACKGROUND:
            return self.accent_color if accent and level is None else self.text_color
        tint = self._level_color(level)
        if tint is not None:
            return tint
        return self.accent_color if accent else self.text_color

    def _caption_color(self, level: Level | None) -> QColor:
        if self.color_target is ColorTarget.VALUE_AND_LABEL:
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
        self, painter: QPainter, x: int, y: int, inner: int, text: str, font: QFont, color: QColor
    ) -> None:
        metrics = QFontMetrics(font)
        self._paint_row_chrome(painter, x, y, inner, metrics.height(), None, text)
        painter.setFont(font)
        shown = metrics.elidedText(text, Qt.TextElideMode.ElideRight, max(inner, 0))
        self._text(painter, x, y + metrics.ascent(), shown, color)

    def _paint_big(
        self,
        painter: QPainter,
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
        metrics = QFontMetrics(font)
        self._paint_row_chrome(painter, x, y, inner, metrics.height(), level, value)
        baseline = y + metrics.ascent()
        painter.setFont(font)
        self._text(painter, x, baseline, value, self._value_color(level, value, accent=accent))
        if unit:
            painter.setFont(self.unit_font)
            self._text(
                painter,
                x + metrics.horizontalAdvance(value) + self.m.unit_gap,
                baseline,
                unit,
                self._caption_color(level),
            )

    def _paint_row(
        self, painter: QPainter, x: int, y: int, inner: int, row: OverlayRow, label_width: int
    ) -> None:
        metrics = QFontMetrics(self.row_font)
        self._paint_row_chrome(painter, x, y, inner, metrics.height(), row.level, row.value)
        baseline = y + metrics.ascent()
        painter.setFont(self.row_font)
        self._text(painter, x, baseline, row.label, self._caption_color(row.level))
        value_width = max(inner - label_width, 0)
        value_metrics = QFontMetrics(self.value_font)
        shown = value_metrics.elidedText(row.value, Qt.TextElideMode.ElideRight, value_width)
        if self.value_align is ValueAlign.RIGHT:
            advance = value_metrics.horizontalAdvance(shown)
            vx = x + label_width + max(value_width - advance, 0)
        else:
            vx = x + label_width
        painter.setFont(self.value_font)
        self._text(
            painter, vx, baseline, shown, self._value_color(row.level, row.value, accent=False)
        )

    def _paint_graph(self, painter: QPainter, x: int, y: int, inner: int, graph: _Graph) -> None:
        frametimes, stutters, frames = graph
        rect = Rect(float(x), float(y), float(inner), float(self.m.graph_height))
        draw_frame_graph(
            painter,
            graph_geometry(frametimes, stutters, rect, frames=frames),
            self.graph_colors,
            style=self.graph_style,
            show_reference=self.show_graph_reference,
            show_stutter_marks=self.show_stutter_marks,
        )

    def _paint_bar(
        self,
        painter: QPainter | None,
        c: TileContent,
        x: int,
        y: int,
        inner: int,
        graph: _Graph | None,
    ) -> int:
        line_h = QFontMetrics(self.value_font).height()
        if c.status is not None:
            if painter is not None:
                self._paint_line(painter, x, y, inner, c.status, self.row_font, self.label_color)
            y += QFontMetrics(self.row_font).height()
        if painter is not None:
            self._paint_bar_line(painter, c, x, y, inner, line_h, graph)
        return y + line_h

    def _paint_bar_line(
        self,
        painter: QPainter,
        c: TileContent,
        x: int,
        y: int,
        inner: int,
        line_h: int,
        graph: _Graph | None,
    ) -> None:
        spark = 0
        gap = 0
        if c.graph and inner > self.m.section_gap:
            spark = min(line_h * 4, max(inner // 3, 0))
            gap = self.m.section_gap if spark else 0
            if spark + gap >= inner:
                spark = 0
                gap = 0
        text_w = max(inner - spark - gap, 0)
        if self.background_shape is BackgroundShape.PER_ROW:
            self._pill(painter, x, y, text_w, line_h, self.background)
        chunks = self._fit_chunks(self._bar_chunks(c), text_w)
        metrics = QFontMetrics(self.value_font)
        placed: list[tuple[int, int, _Chunk]] = []
        cursor = x
        for chunk in chunks:
            start = cursor
            for text, _color in chunk.pieces:
                cursor += metrics.horizontalAdvance(text)
            placed.append((start, cursor - start, chunk))
        for start, width, chunk in placed:
            shown = chunk.pieces[-1][0] if chunk.pieces else ""
            # The line already has its per-row pill. A second fill would darken it.
            self._paint_row_chrome(
                painter, start, y, width, line_h, chunk.level, shown, background=False
            )
        painter.setFont(self.value_font)
        baseline = y + metrics.ascent()
        for start, _width, chunk in placed:
            piece_x = start
            for text, color in chunk.pieces:
                self._text(painter, piece_x, baseline, text, color)
                piece_x += metrics.horizontalAdvance(text)
        if spark and graph is not None:
            frametimes, stutters, frames = graph
            rect = Rect(float(x + inner - spark), float(y), float(spark), float(line_h))
            draw_frame_graph(
                painter,
                graph_geometry(frametimes, stutters, rect, frames=frames),
                self.graph_colors,
                style=self.graph_style,
                show_reference=self.show_graph_reference,
                show_stutter_marks=self.show_stutter_marks,
            )

    def _bar_chunks(self, c: TileContent) -> list[_Chunk]:
        chunks: list[_Chunk] = []
        if c.process:
            chunks.append(_Chunk(((c.process, self.label_color),), None))
        rows = {row.key: row for row in (*c.frame_rows, *c.sensor_rows, *c.big_rows)}
        for key in c.order:
            chunk = self._metric_chunk(c, key, rows)
            if chunk is None:
                continue
            if chunks:
                chunks.append(_Chunk(((" · ", self.label_color),), None))
            chunks.append(chunk)
        return chunks

    def _metric_chunk(self, c: TileContent, key: str, rows: dict[str, OverlayRow]) -> _Chunk | None:
        if key == "graph":
            return None
        if key == "fps" and c.fps is not None:
            pieces: list[tuple[str, QColor]] = [
                (c.fps, self._value_color(c.fps_level, c.fps, accent=False))
            ]
            if c.fps_unit:
                pieces.append((f" {c.fps_unit}", self._caption_color(c.fps_level)))
            return _Chunk(tuple(pieces), c.fps_level)
        if key == "gpu_name" and c.gpu_name is not None:
            pieces = []
            label = caption("gpu_name", "", self.label_style)
            if label:
                pieces.append((f"{label} ", self.label_color))
            name_color = self.label_color if c.gpu_name == MISSING else self.text_color
            pieces.append((c.gpu_name, name_color))
            return _Chunk(tuple(pieces), None)
        row = rows.get(key)
        if row is None:
            return None
        pieces = []
        if row.label:
            pieces.append((f"{row.label} ", self._caption_color(row.level)))
        pieces.append((row.value, self._value_color(row.level, row.value, accent=False)))
        return _Chunk(tuple(pieces), row.level)

    def _fit_chunks(self, chunks: list[_Chunk], width: int) -> list[_Chunk]:
        metrics = QFontMetrics(self.value_font)

        def chunk_width(chunk: _Chunk) -> int:
            return sum(metrics.horizontalAdvance(text) for text, _color in chunk.pieces)

        if sum(chunk_width(chunk) for chunk in chunks) <= width:
            return chunks
        kept: list[_Chunk] = []
        used = 0
        for chunk in chunks:
            needed = chunk_width(chunk)
            if used + needed <= width:
                kept.append(chunk)
                used += needed
                continue
            remain = max(width - used, 0)
            pieces: list[tuple[str, QColor]] = []
            for text, color in chunk.pieces:
                advance = metrics.horizontalAdvance(text)
                if advance <= remain:
                    pieces.append((text, color))
                    remain -= advance
                    continue
                elided = metrics.elidedText(text, Qt.TextElideMode.ElideRight, remain)
                if elided:
                    pieces.append((elided, color))
                break
            if pieces:
                kept.append(_Chunk(tuple(pieces), chunk.level))
            break
        return kept

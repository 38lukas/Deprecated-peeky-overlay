"""Frametime graph (M3.4, palette M8.4).

``graph_geometry`` is pure: it turns the newest frametimes and their stutter flags into
points, colour classes and marks inside a target rectangle, testable without a window.
``draw_frame_graph`` paints that geometry with a QPainter and a ``GraphColors`` palette.
The default palette is the theme "Peeky". ``OverlayWindow.paintEvent`` calls it, there
is no widget of its own. Tone boundaries stay in ``tone_for``.

Y axis: frametime in ms, 0 at the bottom. The scale is the largest shown frametime, but
at least ``REFERENCE_HEADROOM`` × the reference line, so the reference line always stays
visible (at most at 80 % of the height) and smooth play does not get blown up into noise.
X axis: a fixed slot per frame, the newest frame at the right edge; a short history
fills only the right part.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from enum import Enum

from PySide6.QtCore import QLineF, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF

from peeky.overlay.frame_state import GRAPH_FRAMES
from peeky.settings import GraphStyle

# Fine line at 1000 / Hz of the monitor; fixed to 60 Hz until M8 knows the real rate.
REFERENCE_MS = 1000.0 / 60.0
# Up to here a frame is "yellow"; above it red (below 30 FPS).
WARN_MAX_MS = 1000.0 / 30.0
REFERENCE_HEADROOM = 1.25


class Tone(Enum):
    CALM = "calm"  # at or below the reference line
    WARN = "warn"  # up to 33.3 ms
    BAD = "bad"  # slower than 33.3 ms


@dataclass(frozen=True, slots=True)
class Rect:
    x: float
    y: float
    w: float
    h: float


@dataclass(frozen=True, slots=True)
class GraphGeometry:
    rect: Rect
    scale_ms: float  # frametime at the top edge
    reference_y: float
    points: tuple[tuple[float, float], ...]  # oldest first
    tones: tuple[Tone, ...]  # one per point; segment i-1 → i uses tones[i]
    stutter_indices: tuple[int, ...]  # indices into points
    stutter_xs: tuple[float, ...]


def tone_for(frametime_ms: float, reference_ms: float = REFERENCE_MS) -> Tone:
    if frametime_ms <= reference_ms:
        return Tone.CALM
    if frametime_ms <= WARN_MAX_MS:
        return Tone.WARN
    return Tone.BAD


def graph_geometry(
    frametimes_ms: Sequence[float],
    stutters: Sequence[bool],
    rect: Rect,
    reference_ms: float = REFERENCE_MS,
    frames: int = GRAPH_FRAMES,
) -> GraphGeometry:
    """Geometry for the newest ``frames`` frametimes (oldest first).

    ``stutters`` runs parallel to ``frametimes_ms``. Invalid frametimes (≤ 0, NaN,
    infinite) are left out. An empty input gives no points, only the reference line.
    """
    if frames < 2:
        raise ValueError("frames must be at least 2")
    if len(frametimes_ms) != len(stutters):
        raise ValueError("frametimes_ms and stutters must have the same length")
    shown = [
        (ft, flag)
        for ft, flag in zip(frametimes_ms[-frames:], stutters[-frames:], strict=True)
        if ft > 0 and math.isfinite(ft)
    ]
    scale = max([reference_ms * REFERENCE_HEADROOM, *(ft for ft, _ in shown)])
    bottom = rect.y + rect.h
    step = rect.w / (frames - 1)
    first_slot = frames - len(shown)

    def y_of(ms: float) -> float:
        return bottom - ms / scale * rect.h

    points = tuple((rect.x + (first_slot + i) * step, y_of(ft)) for i, (ft, _) in enumerate(shown))
    stutter_indices = tuple(i for i, (_, flag) in enumerate(shown) if flag)
    return GraphGeometry(
        rect=rect,
        scale_ms=scale,
        reference_y=y_of(reference_ms),
        points=points,
        tones=tuple(tone_for(ft, reference_ms) for ft, _ in shown),
        stutter_indices=stutter_indices,
        stutter_xs=tuple(points[i][0] for i in stutter_indices),
    )


@dataclass(frozen=True, slots=True)
class GraphColors:
    """Pens for the frametime graph. Defaults match the theme "Peeky"."""

    good: QColor
    warn: QColor
    bad: QColor
    reference: QColor
    fill: QColor
    stutter: QColor


# Same channels as OverlayStyle good / warn / bad / graph_reference / graph_fill.
DEFAULT_GRAPH_COLORS = GraphColors(
    good=QColor(120, 200, 160),
    warn=QColor(235, 200, 90),
    bad=QColor(240, 80, 80),
    reference=QColor(200, 205, 215, 90),
    fill=QColor(255, 255, 255, 14),
    stutter=QColor(240, 80, 80),
)
_STUTTER_MARK_PX = 4.0
_BAR_WIDTH = 2.0
_FILL_ALPHA = 90


def _tone_color(colors: GraphColors, tone: Tone) -> QColor:
    if tone is Tone.WARN:
        return colors.warn
    if tone is Tone.BAD:
        return colors.bad
    return colors.good


def _draw_polyline(painter: QPainter, geometry: GraphGeometry, colors: GraphColors) -> None:
    """The line style: one point, or a segment coloured by the newer sample."""
    points = geometry.points
    pens = {
        Tone.CALM: QPen(colors.good, 1.5),
        Tone.WARN: QPen(colors.warn, 1.5),
        Tone.BAD: QPen(colors.bad, 1.5),
    }
    if len(points) == 1:
        painter.setPen(pens[geometry.tones[0]])
        painter.drawPoint(QPointF(*points[0]))
    for i in range(1, len(points)):
        painter.setPen(pens[geometry.tones[i]])
        painter.drawLine(QLineF(QPointF(*points[i - 1]), QPointF(*points[i])))


def _draw_bars(painter: QPainter, geometry: GraphGeometry, colors: GraphColors) -> None:
    """A vertical bar per point, about 2 px wide, from the bottom up to the point."""
    bottom = geometry.rect.y + geometry.rect.h
    for (x, y), tone in zip(geometry.points, geometry.tones, strict=True):
        painter.fillRect(
            QRectF(x - _BAR_WIDTH / 2, y, _BAR_WIDTH, max(bottom - y, 0.0)),
            _tone_color(colors, tone),
        )


def _draw_fill(painter: QPainter, geometry: GraphGeometry, colors: GraphColors) -> None:
    """Fill under each segment in that segment's tone at alpha 90."""
    bottom = geometry.rect.y + geometry.rect.h
    points = geometry.points
    painter.setPen(Qt.PenStyle.NoPen)
    for i in range(1, len(points)):
        color = QColor(_tone_color(colors, geometry.tones[i]))
        color.setAlpha(_FILL_ALPHA)
        x0, y0 = points[i - 1]
        x1, y1 = points[i]
        painter.setBrush(color)
        painter.drawPolygon(
            QPolygonF([QPointF(x0, y0), QPointF(x1, y1), QPointF(x1, bottom), QPointF(x0, bottom)])
        )


def draw_frame_graph(
    painter: QPainter,
    geometry: GraphGeometry,
    colors: GraphColors = DEFAULT_GRAPH_COLORS,
    *,
    style: GraphStyle = GraphStyle.LINE,
    show_reference: bool = True,
    show_stutter_marks: bool = True,
) -> None:
    """Paint background, optional reference, the series and optional stutter marks.

    Defaults are the M3 line: dashed reference and red stutter ticks. ``colors``
    chooses the pens. The calm / warn / bad split stays in ``tone_for``. Bars are
    vertical. Filled draws the line plus a tint under each segment.
    """
    r = geometry.rect
    painter.save()
    painter.fillRect(QRectF(r.x, r.y, r.w, r.h), colors.fill)

    if show_reference:
        painter.setPen(QPen(colors.reference, 1.0, Qt.PenStyle.DashLine))
        painter.drawLine(QLineF(r.x, geometry.reference_y, r.x + r.w, geometry.reference_y))

    if style is GraphStyle.BARS:
        _draw_bars(painter, geometry, colors)
    elif style is GraphStyle.FILLED:
        _draw_fill(painter, geometry, colors)
        _draw_polyline(painter, geometry, colors)
    else:
        _draw_polyline(painter, geometry, colors)

    if show_stutter_marks:
        painter.setPen(QPen(colors.stutter, 2.0))
        for x in geometry.stutter_xs:
            painter.drawLine(QLineF(x, r.y, x, r.y + _STUTTER_MARK_PX))
    painter.restore()

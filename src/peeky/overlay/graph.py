"""Frametime graph (M3.4).

``graph_geometry`` is pure: it turns the newest frametimes and their stutter flags into
points, colour classes and marks inside a target rectangle, testable without a window.
The tile paints that geometry with a QPainter and a ``GraphColors`` palette; there is no
widget of its own. Tone boundaries stay in ``tone_for``.

Y axis: frametime in ms, 0 at the bottom. The scale is the largest shown frametime, but
at least ``REFERENCE_HEADROOM`` × the reference line, so the reference line always stays
visible (at most at 80 % of the height) and smooth play does not get blown up into noise.
X axis: a fixed slot per frame, the newest frame at the right edge; a short history
fills only the right part.

M8.9 splits the painting: ``draw_graph_background`` (fill and a reference line that
does not move) goes into the cached static layer, ``draw_graph_series`` paints the
rest on top.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from enum import Enum

from PySide6.QtCore import QLineF, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF

from peeky.overlay.frame_state import GRAPH_FRAMES

# Fine line at 1000 / Hz of the monitor (M9.1). 60 Hz when the rate is unknown.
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


def minimum_scale(reference_ms: float = REFERENCE_MS) -> float:
    """The lowest top-edge frametime; with it the reference line sits at a fixed y."""
    return reference_ms * REFERENCE_HEADROOM


def y_for(ms: float, rect: Rect, scale_ms: float) -> float:
    """Y of ``ms`` in ``rect`` with ``scale_ms`` at the top edge."""
    return rect.y + rect.h - ms / scale_ms * rect.h


def reference_is_fixed(geometry: GraphGeometry, reference_ms: float = REFERENCE_MS) -> bool:
    """True while no shown frametime lifts the scale, so the reference line stays put."""
    return geometry.scale_ms == minimum_scale(reference_ms)


def fixed_reference_y(
    frametimes_ms: Sequence[float],
    rect: Rect,
    reference_ms: float = REFERENCE_MS,
    frames: int = GRAPH_FRAMES,
) -> float | None:
    """Y of the reference line while no shown frametime lifts the scale, else ``None``.

    The same value ``graph_geometry`` gives, without building the points (M8.9: the
    static layer asks this every tick).
    """
    limit = minimum_scale(reference_ms)
    for ft in frametimes_ms[-frames:]:
        if ft > limit and math.isfinite(ft):
            return None
    return y_for(reference_ms, rect, limit)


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
    scale = max([minimum_scale(reference_ms), *(ft for ft, _ in shown)])
    step = rect.w / (frames - 1)
    first_slot = frames - len(shown)
    # Inlined ``y_for`` (same arithmetic): this runs for 240 points every tick.
    bottom = rect.y + rect.h
    h = rect.h
    x0 = rect.x
    points = tuple(
        (x0 + (first_slot + i) * step, bottom - ft / scale * h) for i, (ft, _) in enumerate(shown)
    )
    stutter_indices = tuple(i for i, (_, flag) in enumerate(shown) if flag)
    tones = tuple(tone_for(ft, reference_ms) for ft, _ in shown)
    return GraphGeometry(
        rect=rect,
        scale_ms=scale,
        reference_y=y_for(reference_ms, rect, scale),
        points=points,
        tones=tones,
        stutter_indices=stutter_indices,
        stutter_xs=tuple(points[i][0] for i in stutter_indices),
    )


@dataclass(frozen=True, slots=True)
class GraphColors:
    """Pens for the frametime graph."""

    good: QColor
    warn: QColor
    bad: QColor
    reference: QColor
    fill: QColor
    stutter: QColor


DEFAULT_GRAPH_COLORS = GraphColors(
    good=QColor(120, 200, 160),
    warn=QColor(235, 200, 90),
    bad=QColor(240, 80, 80),
    reference=QColor(200, 205, 215, 90),
    fill=QColor(255, 255, 255, 14),
    stutter=QColor(240, 80, 80),
)
_STUTTER_MARK_PX = 4.0


def tone_runs(tones: Sequence[Tone]) -> list[tuple[Tone, int, int]]:
    """Runs of segments with one tone: ``(tone, first, last)``, segment ``i`` = point
    ``i - 1`` → ``i`` in ``tones[i]``. Pure; one paint call per run instead of per frame."""
    runs: list[tuple[Tone, int, int]] = []
    for i in range(1, len(tones)):
        tone = tones[i]
        if runs and runs[-1][0] is tone and runs[-1][2] == i - 1:
            runs[-1] = (tone, runs[-1][1], i)
        else:
            runs.append((tone, i, i))
    return runs


def _draw_polyline(painter: QPainter, geometry: GraphGeometry, colors: GraphColors) -> None:
    """One point, or segments coloured by the newer sample.

    Segments of one tone go out as one polyline (M8.9).
    """
    points = geometry.points
    pens = {
        Tone.CALM: QPen(colors.good, 1.5),
        Tone.WARN: QPen(colors.warn, 1.5),
        Tone.BAD: QPen(colors.bad, 1.5),
    }
    if len(points) == 1:
        painter.setPen(pens[geometry.tones[0]])
        painter.drawPoint(QPointF(*points[0]))
        return
    qpoints = [QPointF(x, y) for x, y in points]
    for tone, first, last in tone_runs(geometry.tones):
        painter.setPen(pens[tone])
        painter.drawPolyline(QPolygonF(qpoints[first - 1 : last + 1]))


def draw_graph_background(
    painter: QPainter, rect: Rect, colors: GraphColors, reference_y: float | None
) -> None:
    """The fill and, when ``reference_y`` is given, the dashed reference line."""
    painter.save()
    painter.fillRect(QRectF(rect.x, rect.y, rect.w, rect.h), colors.fill)
    if reference_y is not None:
        _draw_reference(painter, rect, colors, reference_y)
    painter.restore()


def _draw_reference(painter: QPainter, rect: Rect, colors: GraphColors, y: float) -> None:
    painter.setPen(QPen(colors.reference, 1.0, Qt.PenStyle.DashLine))
    painter.drawLine(QLineF(rect.x, y, rect.x + rect.w, y))


def draw_graph_series(
    painter: QPainter,
    geometry: GraphGeometry,
    colors: GraphColors = DEFAULT_GRAPH_COLORS,
    *,
    reference_y: float | None = None,
) -> None:
    """Everything above the background: a moving reference line, series, marks."""
    r = geometry.rect
    painter.save()
    if reference_y is not None:
        _draw_reference(painter, r, colors, reference_y)
    _draw_polyline(painter, geometry, colors)
    painter.setPen(QPen(colors.stutter, 2.0))
    for x in geometry.stutter_xs:
        painter.drawLine(QLineF(x, r.y, x, r.y + _STUTTER_MARK_PX))
    painter.restore()

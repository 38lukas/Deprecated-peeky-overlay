"""Frametime graph (M3.4).

``graph_geometry`` is pure: it turns the newest frametimes and their stutter flags into
points, colour classes and marks inside a target rectangle, testable without a window.
``draw_frame_graph`` paints that geometry with a QPainter; ``OverlayWindow.paintEvent``
calls it, there is no widget of its own.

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
from PySide6.QtGui import QColor, QPainter, QPen

from peeky.overlay.frame_state import GRAPH_FRAMES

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


_BG = QColor(255, 255, 255, 14)
_REFERENCE = QColor(200, 205, 215, 90)
_STUTTER = QColor(240, 80, 80)
_TONE_COLORS = {
    Tone.CALM: QColor(120, 200, 160),
    Tone.WARN: QColor(235, 200, 90),
    Tone.BAD: QColor(240, 80, 80),
}
_STUTTER_MARK_PX = 4.0


def draw_frame_graph(painter: QPainter, geometry: GraphGeometry) -> None:
    """Paint background, reference line, frametime line and stutter marks."""
    r = geometry.rect
    painter.save()
    painter.fillRect(QRectF(r.x, r.y, r.w, r.h), _BG)

    reference_pen = QPen(_REFERENCE, 1.0, Qt.PenStyle.DashLine)
    painter.setPen(reference_pen)
    painter.drawLine(QLineF(r.x, geometry.reference_y, r.x + r.w, geometry.reference_y))

    points = geometry.points
    pens = {tone: QPen(color, 1.5) for tone, color in _TONE_COLORS.items()}
    if len(points) == 1:
        painter.setPen(pens[geometry.tones[0]])
        painter.drawPoint(QPointF(*points[0]))
    for i in range(1, len(points)):
        painter.setPen(pens[geometry.tones[i]])
        painter.drawLine(QLineF(QPointF(*points[i - 1]), QPointF(*points[i])))

    painter.setPen(QPen(_STUTTER, 2.0))
    for x in geometry.stutter_xs:
        painter.drawLine(QLineF(x, r.y, x, r.y + _STUTTER_MARK_PX))
    painter.restore()

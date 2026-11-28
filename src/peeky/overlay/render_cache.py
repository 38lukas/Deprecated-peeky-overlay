"""Cached static layer of the tile and paint timing (M8.9). Qt is allowed here.

``RenderCache`` paints the static part of the tile (background, border, per-row
pills, captions that never change colour, graph background and a fixed reference
line) once into a ``QPixmap`` at the device's ``devicePixelRatio``. Each tick only
blits that pixmap and paints the values and the graph series on top.

The key is the ``TileStyle`` object (style, layout measures, scale), the tile size,
the devicePixelRatio and the list of static draw operations ``TileStyle.static_ops``
returns. That list *is* what the pixmap shows, so every change of a caption, a
column, a pill or the reference line gives a new key. Anything that depends on a
live value (row tints for "Zeilenhintergrund", tinted captions, units placed after
a number, bar chunks) stays out of the static part. ``TileStyle.paint`` uses the
same split, static first, so cached and uncached painting give the same pixels.

``LruCache`` is a small least-recently-used map. ``fonts.py`` keeps the outline
paths of the text effect "Kontur" in one with 256 entries, and the stroked
outlines as small images in a second one of the same size.

``PaintTimer`` measures ``paintEvent`` with an injectable clock and logs mean and
maximum every 10 s at debug level.
"""

from __future__ import annotations

import math
import time
from collections import OrderedDict
from collections.abc import Callable, Hashable, Sequence
from typing import TYPE_CHECKING, Any

from loguru import logger
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QPainter, QPixmap

if TYPE_CHECKING:
    from peeky.overlay.layouts import TileContent
    from peeky.overlay.tile import TileStyle

OUTLINE_CACHE_SIZE = 256
PIXMAP_CACHE_SIZE = 2  # reference line fixed and moving
PERF_LOG_INTERVAL_S = 10.0


class LruCache[K: Hashable, V]:
    """At most ``maxsize`` entries; ``get`` marks an entry as recently used."""

    def __init__(self, maxsize: int) -> None:
        if maxsize < 1:
            raise ValueError("maxsize must be at least 1")
        self.maxsize = maxsize
        self._items: OrderedDict[K, V] = OrderedDict()

    def __len__(self) -> int:
        return len(self._items)

    def __contains__(self, key: object) -> bool:
        return key in self._items

    def get(self, key: K) -> V | None:
        value = self._items.get(key)
        if value is not None:
            self._items.move_to_end(key)
        return value

    def put(self, key: K, value: V) -> None:
        self._items[key] = value
        self._items.move_to_end(key)
        while len(self._items) > self.maxsize:
            self._items.popitem(last=False)

    def clear(self) -> None:
        self._items.clear()


_Graph = tuple[Sequence[float], Sequence[bool], int]


class RenderCache:
    """The static layer of one ``TileStyle`` as pixmaps, keyed as described above."""

    def __init__(self) -> None:
        self._tile: TileStyle | None = None
        self._pixmaps: LruCache[tuple[Any, ...], QPixmap] = LruCache(PIXMAP_CACHE_SIZE)
        self.builds = 0  # pixmaps painted so far, for tests and the benchmark

    def __len__(self) -> int:
        return len(self._pixmaps)

    def clear(self) -> None:
        """Drop every pixmap, for example after a monitor change."""
        self._pixmaps.clear()
        self._tile = None

    def paint(
        self,
        painter: QPainter,
        tile: TileStyle,
        content: TileContent,
        size: tuple[int, int],
        graph: _Graph,
    ) -> int:
        """Same pixels and return value as ``tile.paint``, with the static part cached."""
        if tile is not self._tile:
            self._pixmaps.clear()
            self._tile = tile
        ops = tile.static_ops(content, size, graph)
        dpr = painter.device().devicePixelRatioF()
        key = (size, dpr, ops)
        pixmap = self._pixmaps.get(key)
        if pixmap is None:
            pixmap = self._build(tile, ops, size, dpr)
            self._pixmaps.put(key, pixmap)
        painter.drawPixmap(QPointF(0.0, 0.0), pixmap)
        return tile.paint_dynamic(painter, content, size, graph)

    def _build(
        self, tile: TileStyle, ops: tuple[Any, ...], size: tuple[int, int], dpr: float
    ) -> QPixmap:
        width, height = size
        pixmap = QPixmap(max(1, math.ceil(width * dpr)), max(1, math.ceil(height * dpr)))
        pixmap.setDevicePixelRatio(dpr)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        try:
            tile.paint_static(painter, ops)
        finally:
            painter.end()
        self.builds += 1
        return pixmap


class PaintTimer:
    """Collects paint durations; every ``interval_s`` logs mean and maximum once.

    ``clock`` is ``time.perf_counter`` in the app and a fake in tests. ``log``
    receives the finished message (``logger.debug`` by default).
    """

    def __init__(
        self,
        clock: Callable[[], float] = time.perf_counter,
        interval_s: float = PERF_LOG_INTERVAL_S,
        log: Callable[[str], None] | None = None,
    ) -> None:
        self.clock = clock
        self.interval_s = interval_s
        self._log = log if log is not None else logger.debug
        self._window_start: float | None = None
        self._count = 0
        self._total = 0.0
        self._max = 0.0

    def start(self) -> float:
        return self.clock()

    def stop(self, started: float) -> None:
        """Add ``clock() - started``; log and reset when the window is full."""
        now = self.clock()
        self.add(now - started, now)

    def add(self, seconds: float, now: float) -> None:
        if self._window_start is None:
            self._window_start = now
        self._count += 1
        self._total += seconds
        self._max = max(self._max, seconds)
        if now - self._window_start < self.interval_s:
            return
        mean_ms = self._total / self._count * 1000.0
        self._log(
            f"paintEvent: Mittel {mean_ms:.3f} ms, Maximum {self._max * 1000.0:.3f} ms "
            f"({self._count} Bilder)"
        )
        self._window_start = now
        self._count = 0
        self._total = 0.0
        self._max = 0.0

"""Paint benchmark for the overlay tile (M8.9). Not a pytest.

Paints 1000 frames into a QImage (no window is shown), the way
``OverlayWindow.paintEvent`` does (``RenderCache`` plus the values on top), and
prints mean, median, p99 and maximum in milliseconds. It uses the normal Windows
platform, because the "offscreen" platform has only box glyphs and would
measure the wrong text cost. Scenarios:

- worst case: devicePixelRatio 2 (200 % on 4K), outline 2 px, per-row background,
  filled graph with 240 frames, layout "Standard", at scale 100 % and 200 %
- default theme "Peeky" at devicePixelRatio 1 and 2

Each scenario runs cached and uncached (``TileStyle.paint``). Data comes from
``overlay.sample`` and changes every frame (more than the live overlay, where
sensors change once a second). Frames run back to back. On a laptop the CPU
may lower its clock during the run (heat, power plan); the numbers then jump by
a factor of 3–5 within one run. Run it with the power supply connected and
compare the first hundred frames with the rest when the numbers look odd.

Run: ``uv run python scripts/bench_paint.py``
Target: typical (median) ≤ 1 ms, at most 3 ms in the worst case.
"""

from __future__ import annotations

import math
import statistics
import time

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QApplication

from peeky.overlay.coloring import apply_levels
from peeky.overlay.layouts import TileContent, layout_plan, tile_content, tile_metrics
from peeky.overlay.render_cache import RenderCache
from peeky.overlay.sample import sample_frame, sample_snapshot, sample_stats
from peeky.overlay.style import resolve_style
from peeky.overlay.text import overlay_text
from peeky.overlay.tile import TileStyle
from peeky.settings import (
    BackgroundShape,
    GraphStyle,
    Layout,
    MetricToggles,
    OverlayStyle,
    TextEffect,
)

FRAMES = 1000
GRAPH_FRAMES = 240
TICK_S = 0.05  # 20 Hz
WARMUP_FRAMES = 100

WORST = OverlayStyle(
    text_effect=TextEffect.OUTLINE,
    outline_px=2,
    background_shape=BackgroundShape.PER_ROW,
    graph_style=GraphStyle.FILLED,
)

Graph = tuple[tuple[float, ...], tuple[bool, ...], int]


def _frame(style: OverlayStyle, index: int) -> tuple[TileContent, Graph]:
    frame = sample_frame(index * TICK_S)
    stats = sample_stats(frame)
    text = overlay_text(
        sample_snapshot(frame),
        process=frame.process,
        fps=frame.fps,
        frames=stats,
        label_style=style.label_style,
        show_units=style.show_units,
    )
    text, _levels = apply_levels(
        text,
        fps=frame.fps,
        low=frame.one_percent_low,
        stutters_per_minute=float(frame.stutters_per_minute),
        gpu_temp_c=frame.gpu_temp_c,
        cpu_temp_c=frame.cpu_temp_c,
        style=style,
        gpu_bad_c=83.0,
        cpu_bad_c=90.0,
        previous={},
    )
    plan = layout_plan(Layout.STANDARD, MetricToggles(), style.metric_order)
    repeat = GRAPH_FRAMES // len(frame.frametimes_ms)
    graph = (frame.frametimes_ms * repeat, frame.stutters * repeat, GRAPH_FRAMES)
    return tile_content(text, plan), graph


def _run(
    style: OverlayStyle, scale: int, dpr: float, cached: bool, count: int = FRAMES
) -> list[float]:
    tile = TileStyle(tile_metrics(scale), resolve_style(style, scale))
    cache = RenderCache()
    frames = [_frame(style, index) for index in range(count)]
    width = max(tile.width_for(content) for content, _graph in frames)
    height = max(tile.height(content) for content, _graph in frames)
    image = QImage(
        math.ceil(width * dpr), math.ceil(height * dpr), QImage.Format.Format_ARGB32_Premultiplied
    )
    image.setDevicePixelRatio(dpr)
    times: list[float] = []
    for content, graph in frames:
        image.fill(Qt.GlobalColor.transparent)  # the backing store clears before paintEvent
        size = (tile.width_for(content), tile.height(content))
        started = time.perf_counter()
        painter = QPainter(image)
        if cached:
            cache.paint(painter, tile, content, size, graph)
        else:
            tile.paint(painter, content, size, graph)
        painter.end()
        times.append((time.perf_counter() - started) * 1000.0)
    return times


def _report(name: str, times: list[float]) -> None:
    ordered = sorted(times)
    p99 = ordered[min(len(ordered) - 1, math.ceil(0.99 * len(ordered)) - 1)]
    print(
        f"{name:<44} Mittel {statistics.fmean(times):6.3f}  Median {statistics.median(times):6.3f}"
        f"  p99 {p99:6.3f}  Max {max(times):6.3f}  (ms)"
    )


def main() -> None:
    _app = QApplication.instance() or QApplication([])
    scenarios = (
        ("Peeky, DPR 1, Skalierung 100 %", OverlayStyle(), 100, 1.0),
        ("Peeky, DPR 2, Skalierung 100 %", OverlayStyle(), 100, 2.0),
        ("Worst Case, DPR 2, Skalierung 100 %", WORST, 100, 2.0),
        ("Worst Case, DPR 2, Skalierung 200 %", WORST, 200, 2.0),
    )
    print(f"{FRAMES} Bilder je Lauf, in ein QImage\n")
    for name, style, scale, dpr in scenarios:
        _run(style, scale, dpr, cached=True, count=WARMUP_FRAMES)  # fonts, glyph caches
        _report(f"{name}, gecacht", _run(style, scale, dpr, cached=True))
        _report(f"{name}, ungecacht", _run(style, scale, dpr, cached=False))


if __name__ == "__main__":
    main()

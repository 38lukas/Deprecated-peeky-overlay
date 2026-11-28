import pytest

from peeky.metrics import BoundState, SensorSnapshot
from peeky.overlay.layouts import (
    LayoutPlan,
    layout_plan,
    pick_rows,
    scaled,
    stepped_scale,
    tile_content,
    tile_metrics,
)
from peeky.overlay.text import FrameStats, OverlayRow, overlay_text
from peeky.settings import Layout, MetricToggles

ALL = MetricToggles()
TEXT = overlay_text(
    SensorSnapshot(gpu_name="RTX 4070", gpu_temp_c=64.0, cpu_load_percent=20.0),
    process="Game.exe",
    fps=144.0,
    frames=FrameStats(90.0, 70.0, 2, BoundState.GPU, 25.0),
)


def keys(rows: tuple[OverlayRow, ...]) -> list[str]:
    return [row.key for row in rows]


def test_fps_only_shows_process_and_fps() -> None:
    content = tile_content(TEXT, layout_plan(Layout.FPS_ONLY, ALL))
    assert (content.process, content.fps) == ("Game.exe", "144")
    assert not content.graph and content.gpu_name is None
    assert content.big_rows == content.frame_rows == content.sensor_rows == ()


def test_compact_shows_fps_low_and_gpu_temp() -> None:
    content = tile_content(TEXT, layout_plan(Layout.COMPACT, ALL))
    assert content.fps == "144"
    assert [(r.label, r.value) for r in content.frame_rows] == [
        ("1%-Low", "90"),
        ("GPU-Temp", "64 °C"),
    ]
    assert not content.graph and content.sensor_rows == () and content.gpu_name is None


def test_standard_shows_everything() -> None:
    content = tile_content(TEXT, layout_plan(Layout.STANDARD, ALL))
    assert content.graph and not content.big
    assert keys(content.frame_rows) == ["low_1", "low_01", "stutter", "bound", "pc_latency"]
    assert content.gpu_name == "RTX 4070"
    assert keys(content.sensor_rows) == ["cpu", "gpu", "vram", "ram"]


def test_standard_follows_toggles() -> None:
    toggles = MetricToggles(fps=False, graph=False, low_01=False, gpu_name=False, vram=False)
    content = tile_content(TEXT, layout_plan(Layout.STANDARD, toggles))
    assert content.fps is None and not content.graph and content.gpu_name is None
    assert content.process == "Game.exe"
    assert keys(content.frame_rows) == ["low_1", "stutter", "bound", "pc_latency"]
    assert keys(content.sensor_rows) == ["cpu", "gpu", "ram"]


def test_standard_hidden_rows_stay_hidden() -> None:
    text = overlay_text(SensorSnapshot(), fps=None)  # no limit, no latency
    content = tile_content(text, layout_plan(Layout.STANDARD, ALL))
    assert keys(content.frame_rows) == ["low_1", "low_01", "stutter"]


def test_benchmark_big_numbers_without_graph_and_sensors() -> None:
    content = tile_content(TEXT, layout_plan(Layout.BENCHMARK, ALL))
    assert content.big and content.fps == "144"
    assert [(r.label, r.value) for r in content.big_rows] == [
        ("1%-Low", "90"),
        ("0,1%-Low", "70"),
    ]
    assert not content.graph and content.frame_rows == () and content.sensor_rows == ()


@pytest.mark.parametrize("layout", [Layout.FPS_ONLY, Layout.COMPACT, Layout.BENCHMARK])
def test_toggles_only_filter_standard(layout: Layout) -> None:
    none = MetricToggles(**dict.fromkeys(MetricToggles.model_fields, False))
    assert layout_plan(layout, none) == layout_plan(layout, ALL)


def test_pick_rows_keeps_key_order_and_skips_missing() -> None:
    rows = (OverlayRow("A", "1", "a"), OverlayRow("B", "2", "b"))
    assert keys(pick_rows(rows, ("b", "x", "a"))) == ["b", "a"]


def test_fps_only_is_the_default_plan() -> None:
    assert layout_plan(Layout.FPS_ONLY, ALL) == LayoutPlan()
    assert layout_plan(Layout.FPS_ONLY, ALL, ("ram", "nope")) == LayoutPlan()


def test_standard_order_drops_unknown_ids_and_keeps_the_rest() -> None:
    content = tile_content(TEXT, layout_plan(Layout.STANDARD, ALL, ("ram", "nope", "cpu")))
    assert "nope" not in content.order
    sensors = keys(content.sensor_rows)
    assert sensors.index("ram") < sensors.index("cpu")
    assert "gpu" in sensors and "vram" in sensors
    assert "fps" in content.order and "low_1" in keys(content.frame_rows)
    assert content.graph and content.gpu_name == "RTX 4070"


def test_compact_ignores_metric_order() -> None:
    content = tile_content(TEXT, layout_plan(Layout.COMPACT, ALL, ("ram", "nope", "cpu")))
    assert content.order == ()
    assert [(row.label, row.value) for row in content.frame_rows] == [
        ("1%-Low", "90"),
        ("GPU-Temp", "64 °C"),
    ]


def test_bar_is_one_line_and_the_graph_is_a_sparkline() -> None:
    content = tile_content(TEXT, layout_plan(Layout.BAR, ALL))
    assert content.bar and content.process == "Game.exe"
    assert content.graph
    assert content.order[0] == "fps"
    assert "graph" in content.order
    assert all(row.key != "graph" for row in (*content.frame_rows, *content.sensor_rows))
    assert content.big_rows == ()


def test_bar_omits_an_unchecked_fps() -> None:
    content = tile_content(TEXT, layout_plan(Layout.BAR, MetricToggles(fps=False)))
    assert content.bar and content.fps is None
    assert "fps" not in content.order
    assert content.process == "Game.exe"


def test_metrics_scale() -> None:
    base, double, small = tile_metrics(100), tile_metrics(200), tile_metrics(75)
    assert (base.width, base.graph_height, base.padding_x) == (280, 52, 16)
    assert (double.width, double.graph_height, double.padding_x) == (560, 104, 32)
    assert double.fps_pt == 2 * base.fps_pt
    assert (small.width, small.graph_height, small.row_gap) == (210, 39, 2)
    assert small.row_pt == pytest.approx(8.25)


def test_scaled_never_rounds_a_size_to_zero() -> None:
    assert scaled(1, 50) == 1
    assert scaled(0, 200) == 0
    assert scaled(10, 150) == 15


def test_stepped_scale_moves_in_5_percent_steps_within_limits() -> None:
    assert stepped_scale(100, 1) == 105
    assert stepped_scale(100, -2) == 90
    assert stepped_scale(100, 0) == 100
    assert stepped_scale(198, 1) == 200
    assert stepped_scale(200, 3) == 200
    assert stepped_scale(77, -1) == 75
    assert stepped_scale(103, 1) == 105
    assert stepped_scale(103, -1) == 100

"""Colour levels attached to overlay text (M8.4)."""

from peeky.metrics import SensorSnapshot
from peeky.overlay.coloring import apply_levels
from peeky.overlay.text import FrameStats, overlay_text
from peeky.overlay.thresholds import Level
from peeky.settings import OverlayStyle


def _color(text, **values):
    defaults = {
        "fps": None,
        "low": None,
        "stutters_per_minute": None,
        "gpu_temp_c": None,
        "cpu_temp_c": None,
        "style": OverlayStyle(),
        "gpu_bad_c": 83,
        "cpu_bad_c": 90,
        "previous": {},
    }
    defaults.update(values)
    return apply_levels(text, **defaults)


def test_known_rows_get_levels_and_dashes_stay_clear() -> None:
    text = overlay_text(
        SensorSnapshot(gpu_temp_c=82, cpu_temp_c=70, gpu_load_percent=10),
        fps=144,
        frames=FrameStats(one_percent_low=50, point_one_percent_low=40, stutters_per_minute=3),
    )
    colored, previous = _color(
        text, fps=144, low=50, stutters_per_minute=3, gpu_temp_c=82, cpu_temp_c=70
    )
    assert colored.fps_level is Level.GOOD
    levels = {row.key: row.level for row in (*colored.frame_rows, *colored.rows, colored.gpu_temp)}
    assert levels["low_1"] is Level.BAD
    assert levels["low_01"] is None
    assert levels["stutter"] is Level.WARN
    assert levels["gpu"] is Level.WARN
    assert levels["gpu_temp"] is Level.WARN
    assert levels["cpu"] is Level.GOOD
    assert levels["vram"] is None
    assert "low_01" not in previous
    assert previous["fps"] is Level.GOOD

    blank, kept = _color(overlay_text(SensorSnapshot()), previous=previous)
    assert blank.fps_level is None
    assert all(row.level is None for row in (*blank.rows, *blank.frame_rows, blank.gpu_temp))
    assert kept == {}


def test_hysteresis_keeps_a_warn_fps_until_the_margin_is_cleared() -> None:
    text = overlay_text(SensorSnapshot(), fps=61)
    colored, previous = _color(text, fps=61, previous={"fps": Level.WARN})
    assert text.fps == "61"
    assert colored.fps_level is Level.WARN
    assert previous == {"fps": Level.WARN}

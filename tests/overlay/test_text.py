import pytest

from peeky.metrics import BoundShares, BoundState, SensorSnapshot, Summary
from peeky.overlay.text import (
    MISSING,
    FrameStats,
    OverlayRow,
    countdown_text,
    fmt_bound,
    fmt_fps,
    fmt_gb,
    fmt_mhz,
    fmt_ms,
    fmt_per_minute,
    fmt_percent,
    fmt_temp,
    fmt_used_total_gb,
    frame_rows,
    is_stale,
    overlay_text,
    recording_status,
    summary_text,
)
from peeky.settings import LabelStyle


@pytest.mark.parametrize("fmt", [fmt_percent, fmt_temp, fmt_mhz, fmt_gb])
def test_none_is_dash_never_zero(fmt) -> None:
    assert fmt(None) == "—"


def test_units_and_german_notation() -> None:
    assert fmt_percent(42.4) == "42 %"
    assert fmt_temp(65.6) == "66 °C"
    assert fmt_mhz(1850.0) == "1850 MHz"
    assert fmt_gb(2.1796875) == "2,2 GB"


def test_real_zero_stays_zero() -> None:
    # A measured 0 (idle GPU) is a value, not a missing one.
    assert fmt_percent(0.0) == "0 %"


def test_used_total() -> None:
    assert fmt_used_total_gb(2.18, 4.0) == "2,2 / 4,0 GB"
    assert fmt_used_total_gb(None, 4.0) == "— / 4,0 GB"
    assert fmt_used_total_gb(None, None) == MISSING


def test_empty_snapshot_shows_only_dashes() -> None:
    text = overlay_text(SensorSnapshot())
    assert text.process == "Peeky"
    assert text.fps == MISSING
    assert text.gpu_name == MISSING
    assert all(row.value == MISSING for row in text.rows)


def test_full_snapshot_rows() -> None:
    snapshot = SensorSnapshot(
        cpu_load_percent=14.2,
        cpu_temp_c=None,
        gpu_name="AMD Radeon 780M Graphics",
        gpu_load_percent=5.0,
        gpu_temp_c=56.0,
        gpu_clock_mhz=800.0,
        vram_used_gb=2.155,
        vram_total_gb=4.0,
        ram_used_gb=22.496,
        ram_total_gb=27.667,
    )
    text = overlay_text(snapshot)
    assert text.gpu_name == "AMD Radeon 780M Graphics"
    assert text.rows == (
        OverlayRow("CPU", "14 %  —", "cpu"),
        OverlayRow("GPU", "5 %  56 °C  800 MHz", "gpu"),
        OverlayRow("VRAM", "2,2 / 4,0 GB", "vram"),
        OverlayRow("RAM", "22,5 / 27,7 GB", "ram"),
    )
    assert text.gpu_temp == OverlayRow("GPU-Temp", "56 °C", "gpu_temp")


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), float("-inf")])
def test_non_finite_is_dash(bad: float) -> None:
    assert fmt_percent(bad) == MISSING
    assert fmt_used_total_gb(bad, 4.0) == "— / 4,0 GB"


def test_negative_zero_is_plain_zero() -> None:
    assert fmt_percent(-0.3) == "0 %"
    assert fmt_gb(-0.01) == "0,0 GB"


def test_rounding() -> None:
    assert fmt_percent(99.6) == "100 %"


def test_stale_snapshot_shows_dashes() -> None:
    snapshot = SensorSnapshot(gpu_name="RTX 4070", cpu_load_percent=50.0, timestamp=100.0)
    assert overlay_text(snapshot, now=102.9).rows[0].value == "50 %  —"
    stale = overlay_text(snapshot, now=103.1)
    assert stale.gpu_name == MISSING
    assert all(row.value == MISSING for row in stale.rows)


def test_is_stale_without_timestamp_is_false() -> None:
    assert not is_stale(SensorSnapshot(), now=1e9)


@pytest.mark.parametrize(
    ("fps", "text"),
    [(None, "—"), (144.4, "144"), (59.6, "60"), (9.94, "9,9"), (0.5, "0,5"), (float("nan"), "—")],
)
def test_fmt_fps(fps: float | None, text: str) -> None:
    assert fmt_fps(fps) == text


def test_process_and_fps_on_tile() -> None:
    text = overlay_text(SensorSnapshot(), process="Game.exe", fps=143.7)
    assert text.process == "Game.exe"
    assert text.fps == "144"


def test_frame_rows_with_values() -> None:
    stats = FrameStats(
        one_percent_low=87.4,
        point_one_percent_low=8.26,
        stutters_per_minute=3,
        bound=BoundState.GPU,
        pc_latency_ms=23.6,
    )
    text = overlay_text(SensorSnapshot(), fps=143.7, frames=stats)
    assert text.frame_rows == (
        OverlayRow("1%-Low", "87", "low_1"),
        OverlayRow("0,1%-Low", "8,3", "low_01"),
        OverlayRow("Stotterer", "3/min", "stutter"),
        OverlayRow("Limit", "GPU-Limit", "bound"),
        OverlayRow("PC-Latenz", "24 ms", "pc_latency"),
    )
    assert len(text.rows) == 4  # sensor rows unchanged


def test_frame_rows_missing_values_are_dashes_and_hidden() -> None:
    rows = frame_rows(FrameStats(), live=True)
    assert rows == (
        OverlayRow("1%-Low", MISSING, "low_1"),
        OverlayRow("0,1%-Low", MISSING, "low_01"),
        OverlayRow("Stotterer", MISSING, "stutter"),
    )


def test_zero_stutters_is_a_value() -> None:
    assert frame_rows(FrameStats(stutters_per_minute=0), live=True)[2].value == "0/min"


def test_not_live_hides_limit_and_latency_and_dashes_the_rest() -> None:
    stats = FrameStats(87.0, 50.0, 2, BoundState.CPU, 30.0)
    rows = frame_rows(stats, live=False)
    assert [r.label for r in rows] == ["1%-Low", "0,1%-Low", "Stotterer"]
    assert all(r.value == MISSING for r in rows)
    assert overlay_text(SensorSnapshot(), fps=None, frames=stats).frame_rows == rows


def test_no_frame_stats_gives_dash_rows() -> None:
    text = overlay_text(SensorSnapshot(), fps=60.0)
    assert [r.value for r in text.frame_rows] == [MISSING] * 3


@pytest.mark.parametrize(
    ("state", "label"),
    [
        (BoundState.GPU, "GPU-Limit"),
        (BoundState.CPU, "CPU-Limit"),
        (BoundState.BALANCED, "ausgeglichen"),
        (None, MISSING),
    ],
)
def test_fmt_bound(state: BoundState | None, label: str) -> None:
    assert fmt_bound(state) == label


def test_fmt_ms_and_per_minute() -> None:
    assert fmt_ms(None) == MISSING
    assert fmt_ms(12.4) == "12 ms"
    assert fmt_per_minute(None) == MISSING
    assert fmt_per_minute(12) == "12/min"


def test_limit_shown_only_with_state() -> None:
    rows = frame_rows(FrameStats(bound=BoundState.BALANCED), live=True)
    assert rows[-1] == OverlayRow("Limit", "ausgeglichen", "bound")
    assert all(r.label != "PC-Latenz" for r in rows)


def test_gpu_temp_missing_is_dash() -> None:
    assert overlay_text(SensorSnapshot()).gpu_temp.value == MISSING


def _summary(**changes: object) -> Summary:
    values: dict[str, object] = {
        "duration_s": 60.0,
        "avg_fps": 100.0,
        "one_percent_low": 90.0,
        "point_one_percent_low": None,
        "stutters_per_minute": 0.0,
        "bounds": None,
        "max_gpu_temp_c": 70.0,
        "max_cpu_temp_c": None,
    }
    values.update(changes)
    return Summary(**values)  # type: ignore[arg-type]


def test_countdown_text_shows_the_digit() -> None:
    text = countdown_text(3)
    assert text.process == "Benchmark"
    assert text.fps == "3"
    assert text.fps_unit == ""
    assert text.rows == ()
    assert text.frame_rows == (OverlayRow("Start", "in 3 s", "benchmark"),)


def test_summary_text_shows_the_session_numbers() -> None:
    text = summary_text(_summary())
    assert text.process == "Benchmark"
    assert text.fps == "100"
    assert text.fps_unit == "FPS"
    assert text.gpu_name == MISSING
    assert text.rows == ()
    by_key = {row.key: row.value for row in text.frame_rows}
    assert by_key["low_1"] == "90"
    assert by_key["duration"] == "01:00"
    assert by_key["stutter"] == "0/min"
    assert by_key["gpu_max"] == "70 °C"


def test_summary_text_formats_stutters_bounds_and_a_missing_duration() -> None:
    rate = summary_text(_summary(stutters_per_minute=1.5))
    assert {row.key: row.value for row in rate.frame_rows}["stutter"] == "1,5/min"
    missing = summary_text(_summary(stutters_per_minute=None, duration_s=None))
    values = {row.key: row.value for row in missing.frame_rows}
    assert values["stutter"] == MISSING
    assert values["duration"] == MISSING
    bounded = summary_text(_summary(bounds=BoundShares(gpu=0.8, cpu=0.2, balanced=0.0)))
    limit = {row.key: row.value for row in bounded.frame_rows}["bounds"]
    assert limit == "GPU 80 %  CPU 20 %"


def test_short_labels_empty_labels_and_units_off() -> None:
    snapshot = SensorSnapshot(
        gpu_temp_c=64,
        vram_used_gb=2.18,
        vram_total_gb=4.0,
        cpu_load_percent=20,
    )
    short = overlay_text(
        snapshot,
        fps=100,
        frames=FrameStats(one_percent_low=98, stutters_per_minute=3, pc_latency_ms=25),
        label_style=LabelStyle.SHORT,
    )
    assert short.frame_rows[0].label == "1%"
    assert short.fps_level is None and short.frame_rows[0].level is None
    blank = overlay_text(snapshot, label_style=LabelStyle.NONE)
    assert blank.rows[0].label == ""
    assert blank.gpu_temp.label == ""
    bare = overlay_text(
        snapshot,
        fps=60,
        frames=FrameStats(stutters_per_minute=3, pc_latency_ms=25),
        show_units=False,
    )
    assert bare.gpu_temp.value == "64"
    assert bare.rows[2].value == "2,2 / 4,0"
    by_key = {row.key: row.value for row in bare.frame_rows}
    assert by_key["stutter"] == "3"
    assert by_key["pc_latency"] == "25"
    assert bare.rows[0].value == "20  —"
    assert overlay_text(SensorSnapshot(), show_units=False).fps == MISSING
    assert overlay_text(SensorSnapshot(), show_units=False).gpu_temp.value == MISSING


def test_recording_status_rounds_the_remaining_seconds_up() -> None:
    assert recording_status(60) == "Benchmark · noch 60 s"
    assert recording_status(0.2) == "Benchmark · noch 1 s"

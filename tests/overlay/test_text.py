import pytest

from peeky.metrics import SensorSnapshot
from peeky.overlay.text import (
    MISSING,
    OverlayRow,
    fmt_fps,
    fmt_gb,
    fmt_mhz,
    fmt_percent,
    fmt_temp,
    fmt_used_total_gb,
    is_stale,
    overlay_text,
)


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
        OverlayRow("CPU", "14 %  —"),
        OverlayRow("GPU", "5 %  56 °C  800 MHz"),
        OverlayRow("VRAM", "2,2 / 4,0 GB"),
        OverlayRow("RAM", "22,5 / 27,7 GB"),
    )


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

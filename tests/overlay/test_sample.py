"""Deterministic preview frames (M8.7). No Qt."""

import pytest

from peeky.overlay import SampleFrame, sample_frame


def test_fps_stays_inside_40_to_160() -> None:
    for t_s in (0.0, 12.5):
        frame = sample_frame(t_s)
        assert 40 <= frame.fps <= 160
    frame = sample_frame(0)
    assert isinstance(frame, SampleFrame)
    assert frame.process == "Vorschau.exe"
    assert len(frame.frametimes_ms) == 60
    assert len(frame.stutters) == 60
    assert 65 <= frame.gpu_temp_c <= 75
    assert 30 <= frame.cpu_load_percent <= 50


def test_same_time_returns_the_same_frame() -> None:
    assert sample_frame(1.25) == sample_frame(1.25)


def test_some_moment_marks_a_stutter() -> None:
    frames = [sample_frame(step * 0.5) for step in range(17)]
    marked = [frame for frame in frames if any(frame.stutters)]
    assert marked
    frame = marked[0]
    nominal = 1000 / frame.fps
    saw_stutter = False
    for ms, stutter in zip(frame.frametimes_ms, frame.stutters, strict=True):
        if stutter:
            assert ms > 50
            saw_stutter = True
        else:
            assert ms == pytest.approx(nominal)
    assert saw_stutter


def test_frame_fills_every_tile_value() -> None:
    from peeky.metrics import BoundState
    from peeky.overlay.sample import sample_snapshot, sample_stats

    frame = sample_frame(3.0)
    snapshot = sample_snapshot(frame)
    for name in (
        "cpu_load_percent",
        "cpu_temp_c",
        "gpu_name",
        "gpu_load_percent",
        "gpu_temp_c",
        "gpu_clock_mhz",
        "vram_used_gb",
        "vram_total_gb",
        "ram_used_gb",
        "ram_total_gb",
    ):
        assert getattr(snapshot, name) is not None, name
    assert snapshot.timestamp is None
    stats = sample_stats(frame)
    assert stats.one_percent_low is not None
    assert stats.point_one_percent_low is not None
    assert stats.stutters_per_minute is not None
    assert isinstance(stats.bound, BoundState)
    assert stats.pc_latency_ms is not None and stats.pc_latency_ms > 0
    assert frame.vram_used_gb < frame.vram_total_gb
    assert frame.ram_used_gb < frame.ram_total_gb


def test_values_cross_the_default_thresholds_over_time() -> None:
    frames = [sample_frame(step * 0.25) for step in range(400)]
    fps = [frame.fps for frame in frames]
    assert min(fps) < 60 < max(fps)
    assert all(40 <= value <= 160 for value in fps)
    stutters = [frame.stutters_per_minute for frame in frames]
    assert min(stutters) < 3 and max(stutters) >= 10
    ratios = [frame.one_percent_low / frame.fps for frame in frames]
    assert min(ratios) < 0.5 and max(ratios) > 0.75
    gpu = [frame.gpu_temp_c for frame in frames]
    assert min(gpu) < 80 and max(gpu) >= 83
    cpu = [frame.cpu_temp_c for frame in frames]
    assert min(cpu) < 85 < max(cpu)
    assert len({frame.bound for frame in frames}) == 3

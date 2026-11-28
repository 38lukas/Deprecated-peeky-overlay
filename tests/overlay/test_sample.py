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

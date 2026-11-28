import pytest

from peeky.metrics import FrameSample, fps_last_minute, fps_last_second, is_gap_frame, live_fps
from peeky.metrics.fps import GAP_FRAME_MS, NO_FRAMES_AFTER_S


def test_sixty_frames_of_16_667_ms_is_60_fps() -> None:
    assert fps_last_second([16.667] * 60) == pytest.approx(60.0, abs=0.01)


def test_empty_is_none() -> None:
    assert fps_last_second([]) is None


def test_only_the_newest_second_counts() -> None:
    # 2 s at 20 FPS, then exactly 1 s at 100 FPS: only the newest second matters.
    frametimes = [50.0] * 40 + [10.0] * 100
    assert fps_last_second(frametimes) == pytest.approx(100.0)


def test_window_just_short_pulls_in_one_older_frame() -> None:
    # 120 × 8,333 ms = 999,96 ms < 1000, so one older 33,333-ms frame is included:
    # 121 frames over 1033,29 ms. This is the rule from the plan, not rounding noise.
    frametimes = [33.333] * 60 + [8.333] * 120
    assert fps_last_second(frametimes) == pytest.approx(121 * 1000 / (120 * 8.333 + 33.333))


def test_frame_crossing_the_window_counts() -> None:
    # Newest first: 400 + 400 = 800 < 1000, + 400 = 1200 → 3 frames over 1200 ms = 2,5 FPS.
    assert fps_last_second([400.0, 400.0, 400.0, 400.0]) == pytest.approx(2.5)


def test_less_than_a_second_of_data_uses_what_is_there() -> None:
    assert fps_last_second([10.0] * 5) == pytest.approx(100.0)


def test_single_long_frame() -> None:
    assert fps_last_second([2000.0]) == pytest.approx(0.5)


def test_burst_arrival_does_not_matter() -> None:
    # Same frametimes, regardless of how they were grouped when arriving: same FPS.
    steady = [6.944] * 300  # 144 FPS
    assert fps_last_second(steady) == pytest.approx(144.0, abs=0.1)


@pytest.mark.parametrize("bad", [0.0, -5.0, float("nan"), float("inf")])
def test_invalid_frametimes_are_skipped(bad: float) -> None:
    assert fps_last_second([10.0] * 50 + [bad]) == pytest.approx(100.0)
    assert fps_last_second([bad]) is None


def test_custom_window() -> None:
    frametimes = [20.0] * 50 + [10.0] * 50  # newest 500 ms at 100 FPS
    assert fps_last_second(frametimes, window_ms=500.0) == pytest.approx(100.0)


def test_live_fps_needs_a_recent_frame() -> None:
    frametimes = [10.0] * 100
    assert live_fps(frametimes, last_frame_at=50.0, now=50.5) == pytest.approx(100.0)
    assert live_fps(frametimes, last_frame_at=50.0, now=51.01) is None  # 1 s without frames
    assert live_fps(frametimes, last_frame_at=None, now=50.0) is None  # no target / no frame


def test_live_fps_without_frames_is_none_never_zero() -> None:
    assert live_fps([], last_frame_at=1.0, now=1.0) is None


def test_last_minute_uses_presentmon_timestamps_and_skips_invalid_frames() -> None:
    # Newest at t=100. t=40 is exactly 60 s back and counts; t=39.9 does not.
    frames = [
        FrameSample(39.9, 10.0),
        FrameSample(40.0, 10.0),
        FrameSample(70.0, float("nan")),
        FrameSample(100.0, 10.0),
    ]
    assert fps_last_minute(frames) == pytest.approx(100.0)  # 2 × 1000 / 20
    short = [FrameSample(1.0, 20.0), FrameSample(1.2, 20.0)]
    assert fps_last_minute(short) == pytest.approx(50.0)  # shorter than a minute still counts
    assert fps_last_minute([]) is None
    assert fps_last_minute([FrameSample(1.0, float("nan"))]) is None


def test_gap_frame_threshold_matches_no_frames_rule() -> None:
    assert GAP_FRAME_MS == NO_FRAMES_AFTER_S * 1000.0
    assert is_gap_frame(30_000.0)  # first frame after a 30-s pause
    assert is_gap_frame(1000.1)
    assert not is_gap_frame(1000.0)
    assert not is_gap_frame(16.7)
    assert not is_gap_frame(250.0)  # a very slow frame, but still a frame

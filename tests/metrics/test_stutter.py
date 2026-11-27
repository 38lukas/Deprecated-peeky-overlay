import math

from peeky.metrics import FrameSample, StutterTracker, stutter_count, stutter_flags


def _frames(frametimes: list[float], start_s: float = 0.0) -> list[FrameSample]:
    frames = []
    ts = start_s
    for ft in frametimes:
        ts += ft / 1000.0
        frames.append(FrameSample(timestamp_s=ts, frametime_ms=ft))
    return frames


def test_even_frames_have_no_stutter() -> None:
    assert stutter_count([16.7] * 500) == 0


def test_one_spike_is_one_stutter() -> None:
    frametimes = [16.7] * 200 + [60.0] + [16.7] * 200
    flags = stutter_flags(frametimes)
    assert stutter_count(frametimes) == 1
    assert flags[200] is True
    assert len(flags) == len(frametimes)


def test_spike_at_most_25_ms_is_not_a_stutter() -> None:
    # 25 ms is > 2 × 5 ms, but not > 25 ms.
    assert stutter_count([5.0] * 200 + [25.0] + [5.0] * 10) == 0
    assert stutter_count([5.0] * 200 + [25.1]) == 1


def test_spike_not_above_twice_median_is_not_a_stutter() -> None:
    # 30-ms frames: a 55-ms frame is > 25 ms but < 60 ms.
    assert stutter_count([30.0] * 200 + [55.0]) == 0


def test_median_uses_preceding_frames_only() -> None:
    # The first 60-ms frame after 16.7s is a stutter; the median of the last 120 frames
    # only adapts gradually, so a long run of 60s eventually stops counting.
    frametimes = [16.7] * 120 + [60.0] * 200
    flags = stutter_flags(frametimes)
    assert flags[120] is True
    assert flags[-1] is False


def test_no_verdict_with_too_little_history() -> None:
    assert stutter_count([16.7] * 5 + [100.0]) == 0
    assert stutter_count([16.7] * 10 + [100.0]) == 1


def test_invalid_frametimes_are_skipped() -> None:
    frametimes = [16.7] * 50 + [0.0, -1.0, math.nan, math.inf] + [60.0]
    flags = stutter_flags(frametimes)
    assert flags == [False] * 54 + [True]


def test_tracker_counts_like_stutter_count() -> None:
    frametimes = [16.7] * 200 + [60.0] + [16.7] * 200 + [80.0] + [16.7] * 50
    tracker = StutterTracker()
    tracker.update(_frames(frametimes))
    assert tracker.per_minute() == 2


def test_tracker_overlapping_updates_do_not_double_count() -> None:
    frames = _frames([16.7] * 200 + [60.0] + [16.7] * 300)
    tracker = StutterTracker()
    # Sliding windows of 150 frames, advancing by 25 each tick: heavy overlap.
    for end in range(25, len(frames) + 1, 25):
        tracker.update(frames[max(0, end - 150) : end])
    tracker.update(frames)
    tracker.update(frames[-100:])
    assert tracker.per_minute() == 1


def test_tracker_drops_stutters_older_than_60_s() -> None:
    tracker = StutterTracker()
    first = _frames([16.7] * 200 + [60.0] + [16.7] * 100)
    tracker.update(first)
    assert tracker.per_minute() == 1
    # 70 s of even frames later the old stutter is out of the window.
    later = _frames([16.7] * 4200, start_s=first[-1].timestamp_s)
    for i in range(0, len(later), 500):
        tracker.update(later[i : i + 500])
    assert tracker.per_minute() == 0


def test_tracker_window_is_inclusive_at_60_s() -> None:
    # Timestamps in exact binary steps, so "newest − 60 s" hits the stutter exactly.
    tracker = StutterTracker()
    frames = [FrameSample(timestamp_s=i * 0.5, frametime_ms=16.7) for i in range(1, 21)]
    frames.append(FrameSample(timestamp_s=10.5, frametime_ms=60.0))
    tracker.update(frames)
    tracker.update([FrameSample(timestamp_s=70.5, frametime_ms=16.7)])
    assert tracker.per_minute() == 1
    tracker.update([FrameSample(timestamp_s=71.0, frametime_ms=16.7)])
    assert tracker.per_minute() == 0


def test_tracker_resets_when_time_jumps_back() -> None:
    tracker = StutterTracker()
    tracker.update(_frames([16.7] * 200 + [60.0] + [16.7] * 100, start_s=1000.0))
    assert tracker.per_minute() == 1
    # PresentMon restarted: timestamps start again near 0.
    tracker.update(_frames([16.7] * 100))
    assert tracker.per_minute() == 0
    # The new session counts normally afterwards.
    tracker.update(_frames([16.7] * 100 + [60.0], start_s=2.0))
    assert tracker.per_minute() == 1


def test_tracker_ignores_old_session_frames_in_the_same_batch() -> None:
    tracker = StutterTracker()
    old = _frames([16.7] * 200 + [60.0] + [16.7] * 50, start_s=1000.0)
    tracker.update(old)
    assert tracker.per_minute() == 1
    # The ring still holds the old session's tail, followed by the new session.
    new = _frames([16.7] * 100)
    tracker.update(old[-50:] + new)
    assert tracker.per_minute() == 0


def test_tracker_reset_and_empty_update() -> None:
    tracker = StutterTracker()
    tracker.update([])
    assert tracker.per_minute() == 0
    tracker.update(_frames([16.7] * 50 + [60.0]))
    assert tracker.per_minute() == 1
    tracker.reset()
    assert tracker.per_minute() == 0

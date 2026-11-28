import math

from peeky.metrics.frames import FrameSample
from peeky.metrics.vsync import (
    VSYNC_HINT,
    VsyncReason,
    VsyncState,
    detect_vsync,
    fps_at_refresh,
)


def run(frametimes: list[float], sync: int | None = None) -> list[FrameSample]:
    out, t = [], 0.0
    for ms in frametimes:
        t += ms / 1000
        out.append(FrameSample(t, ms, sync_interval=sync))
    return out


def steady(
    ms: float, seconds: float, jitter: float = 0.0, sync: int | None = None
) -> list[FrameSample]:
    count = int(seconds * 1000 / ms) + 1
    return run([ms + (jitter if i % 2 else -jitter) for i in range(count)], sync)


def test_hint_text() -> None:
    assert VSYNC_HINT == "VSync ist an – FPS sind auf die Hz begrenzt"


def test_sync_interval_wins() -> None:
    frames = steady(7.0, 1.0, sync=1)
    assert detect_vsync(frames, 144) == VsyncState(True, VsyncReason.SYNC_INTERVAL)
    assert detect_vsync(frames, None).on


def test_sync_interval_majority_of_recent_frames() -> None:
    frames = steady(7.0, 1.0, sync=1) + steady(7.0, 0.2, sync=0)  # 29 of 120 are 0
    assert detect_vsync(frames, None) == VsyncState(True, VsyncReason.SYNC_INTERVAL)
    frames = steady(7.0, 1.0, sync=1) + steady(7.0, 1.0, sync=0)
    assert detect_vsync(frames, None) == VsyncState(False, VsyncReason.NOT_DETECTED)


def test_fps_steadily_at_refresh() -> None:
    frames = steady(1000 / 144, 6.0, jitter=0.3, sync=0)
    assert detect_vsync(frames, 144) == VsyncState(True, VsyncReason.FPS_AT_REFRESH)


def test_fps_at_refresh_needs_five_seconds() -> None:
    assert fps_at_refresh(steady(1000 / 60, 3.0), 60) is None
    assert detect_vsync(steady(1000 / 60, 3.0), 60) == VsyncState(False, VsyncReason.NO_DATA)
    assert fps_at_refresh(steady(1000 / 60, 5.1), 60) is True


def test_fps_below_refresh_is_not_vsync() -> None:
    frames = steady(1000 / 120, 6.0, sync=0)
    assert detect_vsync(frames, 144) == VsyncState(False, VsyncReason.NOT_DETECTED)


def test_tolerance_two_percent() -> None:
    assert fps_at_refresh(steady(1000 / 59.0, 6.0), 60) is True  # 1.7 % off
    assert fps_at_refresh(steady(1000 / 58.0, 6.0), 60) is False  # 3.3 % off


def test_scattered_frametimes_at_refresh_average_are_not_vsync() -> None:
    frames = steady(1000 / 60, 6.0, jitter=6.0)  # mean at 60 FPS, swinging ±6 ms
    assert fps_at_refresh(frames, 60) is False


def test_unknown_hz_cannot_use_fps() -> None:
    frames = steady(1000 / 60, 6.0)
    assert fps_at_refresh(frames, None) is None
    assert fps_at_refresh(frames, 0) is None
    assert fps_at_refresh(frames, math.nan) is None
    assert detect_vsync(frames, None) == VsyncState(False, VsyncReason.NO_DATA)


def test_pause_inside_window_is_not_steady() -> None:
    frames = steady(1000 / 60, 3.0) + run([5000.0]) + steady(1000 / 60, 3.0)
    assert fps_at_refresh(frames, 60) is None


def test_invalid_frametimes_skipped() -> None:
    frames = steady(1000 / 60, 6.0)
    frames.insert(-5, FrameSample(0.0, math.nan))
    assert fps_at_refresh(frames, 60) is True


def test_no_frames() -> None:
    assert detect_vsync([], 60) == VsyncState(False, VsyncReason.NO_DATA)

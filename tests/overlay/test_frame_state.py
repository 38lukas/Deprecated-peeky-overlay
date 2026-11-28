import pytest

import peeky.overlay.frame_state as frame_state_module
from peeky.capture.router import CaptureStatus
from peeky.metrics import FrameSample, RingBuffer
from peeky.overlay.frame_state import GRAPH_FRAMES, FrameState

LIVE = CaptureStatus("Game.exe", last_frame_at=100.0)


def ring_of(samples: list[FrameSample], capacity: int = 10_000) -> RingBuffer[FrameSample]:
    ring: RingBuffer[FrameSample] = RingBuffer(capacity)
    ring.extend(samples)
    return ring


def even(n: int, frametime: float = 10.0, start: float = 0.0) -> list[FrameSample]:
    return [FrameSample(start + i * frametime / 1000, frametime) for i in range(n)]


def test_minute_fps_reads_the_ring_once() -> None:
    samples = even(150, frametime=20.0)  # 50 FPS over 3 s, all inside one minute

    class Reader:
        def __init__(self) -> None:
            self.calls = 0

        def latest(self, n: int | None = None) -> list[FrameSample]:
            self.calls += 1
            return samples

    reader = Reader()
    update = FrameState().update(LIVE, reader, now=100.0)
    assert reader.calls == 1
    assert update.minute_fps == pytest.approx(50.0)


def test_minute_fps_on_a_normal_tick_keeps_the_slower_minute() -> None:
    # 39 s at 50 FPS, then a fast stretch whose 1%-low is 40. The whole run is under
    # 60 s, so the minute average is the whole ring. The last 2000 frames are only the
    # fast stretch; half of that average is above 40, half of the minute is below 40.
    slow = even(1950, frametime=20.0)
    fast = even(1980, frametime=10.0, start=39.0)
    dips = [FrameSample(58.8 + i * 0.025, 25.0) for i in range(20)]
    ring = ring_of(slow + fast + dips)
    state = FrameState()
    state.update(LIVE, ring, now=100.0)  # tick 0 reads the ring for the 0,1%-low
    update = state.update(LIVE, ring, now=100.0)  # tick 1 used to read only 2000
    assert update.minute_fps == pytest.approx(3950 * 1000 / (1950 * 20 + 1980 * 10 + 20 * 25))
    assert update.stats.one_percent_low == pytest.approx(40.0)
    assert update.stats.one_percent_low * 2 > update.minute_fps


def test_values_from_frames() -> None:
    samples = even(200)
    samples[150] = FrameSample(1.5, 60.0)  # one stutter
    update = FrameState().update(LIVE, ring_of(samples), now=100.0)
    assert update.fps is not None
    assert update.stats.one_percent_low == pytest.approx(2000 / 70)
    assert update.stats.point_one_percent_low is None  # fewer than 1000 frames
    assert update.stats.stutters_per_minute == 1
    assert len(update.graph_frametimes) == 200
    assert sum(update.graph_stutters) == 1
    assert update.new_frames


def test_one_percent_every_tick_point_one_every_ten(monkeypatch) -> None:
    calls = {"one": 0, "point_one": 0}
    real_one = frame_state_module.one_percent_low
    real_point_one = frame_state_module.point_one_percent_low

    def one(ft):
        calls["one"] += 1
        return real_one(ft)

    def point_one(ft):
        calls["point_one"] += 1
        return real_point_one(ft)

    monkeypatch.setattr(frame_state_module, "one_percent_low", one)
    monkeypatch.setattr(frame_state_module, "point_one_percent_low", point_one)
    state = FrameState()
    ring = ring_of(even(100))
    for _ in range(20):
        state.update(LIVE, ring, now=100.0)
    assert calls == {"one": 20, "point_one": 2}


def test_lows_never_above_fps_at_low_frame_rate() -> None:
    # 1000 frames at 100 FPS, then 5 FPS: raw 1%-low would be above the FPS.
    samples = even(1000) + even(5, frametime=200.0, start=10.0)
    update = FrameState().update(LIVE, ring_of(samples), now=100.0)
    assert update.fps == pytest.approx(5.0)
    assert update.stats.one_percent_low == pytest.approx(5.0)
    assert update.stats.point_one_percent_low == pytest.approx(5.0)


def test_one_percent_follows_new_frames_between_point_one_updates() -> None:
    state = FrameState()
    ring = ring_of(even(500))
    assert state.update(LIVE, ring, now=100.0).stats.one_percent_low == pytest.approx(100.0)
    ring.extend(FrameSample(5.0 + i * 0.05, 50.0) for i in range(10))  # 10 slow frames
    # Next tick is not a 0,1%-low tick, but the 1%-low already sees the slow frames.
    low = state.update(LIVE, ring, now=100.0).stats.one_percent_low
    assert low is not None and low < 100.0


def test_generation_change_resets_stutters_and_recomputes_lows() -> None:
    state = FrameState()
    samples = even(1200)
    samples[600] = FrameSample(6.0, 60.0)
    ring = ring_of(samples)
    first = state.update(LIVE, ring, now=100.0)
    assert first.stats.stutters_per_minute == 1
    assert first.stats.point_one_percent_low is not None
    state.update(LIVE, ring, now=100.0)

    # Same target name, but the ring was cleared (e.g. PresentMon restart, new PID).
    ring.clear()
    ring.extend(even(200, start=0.0))
    update = state.update(CaptureStatus("Game.exe", 100.0, generation=1), ring, now=100.0)
    assert update.stats.stutters_per_minute == 0
    assert update.stats.point_one_percent_low is None  # recomputed at once, < 1000 frames


def test_not_live_gives_no_fps_and_empty_graph() -> None:
    state = FrameState()
    ring = ring_of(even(300))
    assert len(state.update(LIVE, ring, now=100.0).graph_frametimes) == GRAPH_FRAMES
    update = state.update(LIVE, ring, now=101.5)  # no frame for over 1 s
    assert update.fps is None
    assert update.graph_frametimes == ()
    assert update.new_frames
    assert not state.update(LIVE, ring, now=101.6).new_frames


def test_new_frames_only_when_ring_grew() -> None:
    state = FrameState()
    ring = ring_of(even(100))
    assert state.update(LIVE, ring, now=100.0).new_frames
    assert not state.update(LIVE, ring, now=100.0).new_frames
    ring.append(FrameSample(1.0, 10.0))
    assert state.update(LIVE, ring, now=100.0).new_frames


def test_pc_latency_is_median_of_last_second() -> None:
    samples = [FrameSample(i * 0.01, 10.0, pc_latency_ms=20.0) for i in range(99)]
    samples.append(FrameSample(0.99, 10.0, pc_latency_ms=80.0))  # one outlier
    update = FrameState().update(LIVE, ring_of(samples), now=100.0)
    assert update.stats.pc_latency_ms == pytest.approx(20.0)


def test_no_frame_source_data() -> None:
    update = FrameState().update(CaptureStatus(None, None), ring_of([]), now=100.0)
    assert update.fps is None
    assert update.stats.one_percent_low is None
    assert update.graph_frametimes == ()


def test_graph_frames_configurable_and_rebuilt_on_change() -> None:
    ring = ring_of(even(1500))
    state = FrameState(graph_frames=600)
    assert len(state.update(LIVE, ring, now=100.0).graph_frametimes) == 600
    state.configure(graph_frames=60, refresh_hz=20)
    update = state.update(LIVE, ring, now=100.0)  # same frames, but new length
    assert update.new_frames
    assert len(update.graph_frametimes) == len(update.graph_stutters) == 60


@pytest.mark.parametrize(("hz", "ticks"), [(20, 10), (5, 2), (60, 30), (1, 1)])
def test_lows_interval_follows_refresh_rate(hz: int, ticks: int) -> None:
    assert frame_state_module.lows_every_ticks(hz) == ticks


def test_point_one_low_recomputed_per_refresh_rate() -> None:
    ring = ring_of(even(1000))
    state = FrameState(refresh_hz=4)  # every 2 ticks
    assert state.update(LIVE, ring, now=100.0).stats.point_one_percent_low == pytest.approx(100)
    ring.extend(even(5, frametime=50.0, start=10.0))  # slow, but outside the last second
    ring.extend(even(200, start=10.25))
    assert state.update(LIVE, ring, now=100.0).stats.point_one_percent_low == pytest.approx(100)
    assert state.update(LIVE, ring, now=100.0).stats.point_one_percent_low == pytest.approx(20)

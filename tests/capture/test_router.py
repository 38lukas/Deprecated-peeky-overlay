import threading

from peeky.capture.parser import PresentRow
from peeky.capture.router import CaptureStatus, FrameRouter
from peeky.capture.target import TargetSelector
from peeky.metrics import FrameSample, RingBuffer
from peeky.sensors.system import ForegroundProcess

GAME = ForegroundProcess(4242, "Game.exe")


def row(pid: int = 4242, app: str = "Game.exe", chain: str = "0x1", t: float = 0.0) -> PresentRow:
    return PresentRow(app, pid, chain, FrameSample(timestamp_s=t, frametime_ms=10.0))


def make(pinned: str | None = None) -> tuple[FrameRouter, RingBuffer[FrameSample]]:
    ring: RingBuffer[FrameSample] = RingBuffer(100)
    clock = iter(range(1, 1_000_000))
    router = FrameRouter(ring, TargetSelector(1000, pinned), clock=lambda: float(next(clock)))
    return router, ring


def test_no_target_no_frames() -> None:
    router, ring = make()
    router.on_row(row())
    assert len(ring) == 0
    assert router.status() == CaptureStatus(None, None)


def test_target_frames_reach_ring_others_do_not() -> None:
    router, ring = make()
    router.on_foreground(GAME)
    router.on_row(row(t=0.00))
    router.on_row(row(pid=5555, app="Other.exe", t=0.01))
    router.on_row(row(t=0.02))
    assert len(ring) == 2
    status = router.status()
    assert status.target_name == "Game.exe"
    assert status.last_frame_at is not None


def test_process_change_clears_fps_window() -> None:
    router, ring = make()
    router.on_foreground(GAME)
    for i in range(5):
        router.on_row(row(t=i * 0.01))
    router.on_foreground(ForegroundProcess(5555, "Other.exe"))
    assert len(ring) == 0
    assert router.status() == CaptureStatus("Other.exe", None, generation=2)


def test_desktop_in_between_keeps_frames() -> None:
    router, ring = make()
    router.on_foreground(GAME)
    router.on_row(row())
    router.on_foreground(ForegroundProcess(1, "explorer.exe"))
    router.on_row(row(t=0.01))
    assert len(ring) == 2


def test_only_busiest_swap_chain_counts_and_switch_clears() -> None:
    router, ring = make()
    router.on_foreground(GAME)
    router.on_row(row(chain="launcher", t=0.00))
    assert len(ring) == 1
    router.on_row(row(chain="game", t=0.01))  # 1 vs 1: stay on launcher, frame dropped
    assert len(ring) == 1
    router.on_row(row(chain="game", t=0.02))  # 2 vs 1: switch, ring cleared, frame kept
    assert [f.timestamp_s for f in ring.latest()] == [0.02]


def test_unreadable_foreground_name_is_filled_from_rows() -> None:
    router, _ = make()
    router.on_foreground(ForegroundProcess(4242, None))
    router.on_row(row())
    assert router.status().target_name == "Game.exe"


def test_pinned_name() -> None:
    router, ring = make(pinned="Game.exe")
    router.on_foreground(ForegroundProcess(5555, "Other.exe"))
    router.on_row(row(pid=5555, app="Other.exe"))
    router.on_row(row())
    assert len(ring) == 1
    assert router.status().target_name == "Game.exe"


def test_concurrent_rows_and_foreground_changes() -> None:
    router, ring = make()
    router.on_foreground(GAME)
    done = threading.Event()

    def reader() -> None:
        for i in range(20_000):
            router.on_row(row(t=i * 0.001))
        done.set()

    thread = threading.Thread(target=reader)
    thread.start()
    other = ForegroundProcess(5555, "Other.exe")
    while not done.is_set():
        router.on_foreground(other)
        router.on_foreground(GAME)
        router.status()
    thread.join()
    assert len(ring) <= ring.capacity


def test_frames_from_chromium_gpu_process_reach_ring() -> None:
    router, ring = make()
    router.on_foreground(ForegroundProcess(16496, "Code.exe"))
    router.on_row(row(pid=18620, app="Code.exe", chain="0xGPU"))
    assert len(ring) == 1
    assert router.status().target_name == "Code.exe"


def test_swap_chain_recreated_after_loading_screen_clears_old_frames() -> None:
    router, ring = make()
    router.on_foreground(GAME)
    for i in range(10):
        router.on_row(row(chain="old", t=i * 0.01))
    router.on_row(row(chain="new", t=3.0))
    assert [f.timestamp_s for f in ring.latest()] == [3.0]


def gap_row(t: float, frametime: float, chain: str = "0x1") -> PresentRow:
    return PresentRow("Game.exe", 4242, chain, FrameSample(timestamp_s=t, frametime_ms=frametime))


def test_frame_after_pause_updates_last_frame_but_stays_out_of_ring() -> None:
    router, ring = make()
    router.on_foreground(GAME)
    router.on_row(row(t=0.0))
    before = router.status().last_frame_at
    router.on_row(gap_row(t=30.0, frametime=30_000.0))  # game was minimised for 30 s
    assert [f.timestamp_s for f in ring.latest()] == [0.0]
    after = router.status().last_frame_at
    assert before is not None and after is not None and after > before
    router.on_row(row(t=30.01))
    assert [f.timestamp_s for f in ring.latest()] == [0.0, 30.01]


def test_gap_frame_still_counts_for_swap_chain_picker() -> None:
    router, ring = make()
    router.on_foreground(GAME)
    for i in range(10):
        router.on_row(row(chain="old", t=i * 0.01))
    # New swap chain after a loading screen; its first frame carries the whole pause.
    router.on_row(gap_row(t=3.0, frametime=2900.0, chain="new"))
    assert len(ring) == 0  # switch cleared the ring, gap frame not added
    router.on_row(row(chain="new", t=3.01))
    assert [f.timestamp_s for f in ring.latest()] == [3.01]


def test_generation_counts_every_ring_clear() -> None:
    router, _ = make()
    assert router.status().generation == 0
    router.on_foreground(GAME)  # new target
    assert router.status().generation == 1
    router.on_row(row(chain="a", t=0.0))
    router.on_row(row(chain="b", t=0.01))
    router.on_row(row(chain="b", t=0.02))  # swap chain switch
    assert router.status().generation == 2
    router.on_row(row(chain="b", t=0.03))  # nothing cleared
    assert router.status().generation == 2


def test_pinned_same_name_new_pid_bumps_generation() -> None:
    router, _ = make(pinned="Game.exe")
    router.on_row(row(pid=1, t=0.0))
    first = router.status().generation
    router.on_row(row(pid=2, t=5.0))  # game restarted: same name, new PID
    assert router.status().generation == first + 1
    assert router.status().target_name == "Game.exe"


def test_presentmon_restart_clears_ring() -> None:
    router, ring = make()
    router.on_foreground(GAME)
    for i in range(20):
        router.on_row(row(t=100.0 + i * 0.01))
    generation = router.status().generation
    router.on_row(row(t=0.5))  # PresentMon restarted, clock starts near 0 again
    assert [f.timestamp_s for f in ring.latest()] == [0.5]
    assert router.status().generation == generation + 1


def test_target_hwnd_follows_foreground_window_of_target() -> None:
    router, _ring = make()
    assert router.status().target_hwnd is None
    router.on_foreground(ForegroundProcess(4242, "Game.exe", hwnd=0x10))
    assert router.status().target_hwnd == 0x10
    router.on_foreground(ForegroundProcess(1, "explorer.exe", hwnd=0x20))  # desktop: kept
    assert router.status().target_hwnd == 0x10
    router.on_foreground(ForegroundProcess(4242, "Game.exe", hwnd=0x11))  # new game window
    assert router.status().target_hwnd == 0x11
    router.on_foreground(ForegroundProcess(5555, "Other.exe", hwnd=0x30))
    assert router.status().target_hwnd == 0x30


def test_pinned_target_hwnd_known_once_its_window_is_in_front() -> None:
    router, _ring = make(pinned="Game.exe")
    router.on_row(row())  # pinned target chosen from rows
    router.on_foreground(ForegroundProcess(5555, "Other.exe", hwnd=0x30))
    assert router.status().target_hwnd is None
    router.on_foreground(ForegroundProcess(4242, "Game.exe", hwnd=0x10))
    assert router.status().target_hwnd == 0x10
    router.on_row(row(pid=7777, t=10.0))  # game restarted: new pid, window unknown again
    assert router.status().target_hwnd is None


class RecordingSink:
    def __init__(self) -> None:
        self.frames: list[FrameSample] = []

    def offer(self, frame: FrameSample) -> None:
        self.frames.append(frame)


def test_sink_receives_only_frames_that_enter_the_ring() -> None:
    ring: RingBuffer[FrameSample] = RingBuffer(100)
    sink = RecordingSink()
    router = FrameRouter(ring, TargetSelector(1000), sink=sink)
    router.on_foreground(GAME)
    router.on_row(row(t=0.0))
    router.on_row(row(chain="other", t=0.01))  # not the current swap chain
    router.on_row(row(pid=5555, app="Other.exe", t=0.02))
    router.on_row(gap_row(t=30.0, frametime=30_000.0))
    router.on_row(row(t=30.01))
    assert [frame.timestamp_s for frame in sink.frames] == [0.0, 30.01]
    assert [frame.timestamp_s for frame in ring.latest()] == [0.0, 30.01]


def test_sink_exception_does_not_escape_on_row() -> None:
    class Boom:
        def __init__(self) -> None:
            self.calls = 0

        def offer(self, frame: FrameSample) -> None:
            self.calls += 1
            raise RuntimeError(frame.timestamp_s)

    ring: RingBuffer[FrameSample] = RingBuffer(100)
    sink = Boom()
    router = FrameRouter(ring, TargetSelector(1000), sink=sink)
    router.on_foreground(GAME)
    router.on_row(row(t=0.0))
    router.on_row(row(t=0.01))
    assert sink.calls == 2
    assert [frame.timestamp_s for frame in ring.latest()] == [0.0, 0.01]


def test_new_selector_clears_target_and_ring() -> None:
    router, ring = make()
    router.on_foreground(GAME)
    router.on_row(row(t=0.0))
    generation = router.status().generation
    router.set_selector(TargetSelector(1000, "Other.exe"))
    assert len(ring) == 0
    status = router.status()
    assert status.target_name is None
    assert status.generation == generation + 1
    router.on_row(row(t=0.01))  # Game.exe no longer counts
    assert len(ring) == 0
    router.on_row(row(pid=5555, app="Other.exe", t=0.02))
    assert len(ring) == 1
    assert router.status().target_name == "Other.exe"

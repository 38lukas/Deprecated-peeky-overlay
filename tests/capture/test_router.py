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
    assert router.status() == CaptureStatus("Other.exe", None)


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

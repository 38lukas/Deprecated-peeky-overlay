"""FrameCapture end to end with the fake PresentMon and a fake foreground window."""

import sys
import time
from collections.abc import Callable
from pathlib import Path

from peeky.capture import FrameCapture
from peeky.capture.parser import PresentRow
from peeky.capture.session import FRAME_HISTORY
from peeky.metrics import FrameSample
from peeky.sensors.system import ForegroundProcess

FAKE = str(Path(__file__).with_name("fake_presentmon.py"))


def wait_until(condition: Callable[[], bool], timeout_s: float = 5.0) -> None:
    deadline = time.monotonic() + timeout_s
    while not condition():
        assert time.monotonic() < deadline, "condition not met in time"
        time.sleep(0.02)


def test_frames_of_foreground_game_reach_ring() -> None:
    capture = FrameCapture(
        command=[sys.executable, FAKE, "hang"],
        foreground=lambda: ForegroundProcess(4242, "Game.exe"),  # pid used by the fake
        foreground_interval_s=0.01,
    )
    capture.start()
    try:
        wait_until(lambda: len(capture.ring) == 1)
    finally:
        capture.stop()
    assert capture.status().target_name == "Game.exe"
    assert capture.ring.capacity == FRAME_HISTORY


def test_desktop_only_gives_no_frames() -> None:
    capture = FrameCapture(
        command=[sys.executable, FAKE, "hang"],
        foreground=lambda: ForegroundProcess(1, "explorer.exe"),
        foreground_interval_s=0.01,
    )
    capture.start()
    time.sleep(0.5)
    capture.stop()
    assert len(capture.ring) == 0
    assert capture.status().target_name is None


def test_broken_foreground_check_keeps_running() -> None:
    calls: list[int] = []

    def flaky() -> ForegroundProcess:
        calls.append(1)
        if len(calls) == 1:
            raise OSError("window vanished")
        return ForegroundProcess(4242, "Game.exe")

    capture = FrameCapture(
        command=[sys.executable, FAKE, "hang"], foreground=flaky, foreground_interval_s=0.01
    )
    capture.start()
    try:
        wait_until(lambda: len(capture.ring) == 1)
    finally:
        capture.stop()


def test_missing_presentmon_keeps_watcher_running(tmp_path: Path) -> None:
    from loguru import logger

    messages: list[str] = []
    handler = logger.add(messages.append, level="ERROR")
    capture = FrameCapture(
        command=[str(tmp_path / "PresentMon.exe")],
        foreground=lambda: ForegroundProcess(4242, "Game.exe"),
        foreground_interval_s=0.01,
    )
    assert capture.status().presentmon_lost is False  # not started yet
    try:
        capture.start()
        wait_until(lambda: capture.status().target_name == "Game.exe")
        assert capture.status().presentmon_lost is True
    finally:
        capture.stop()
        logger.remove(handler)
    assert any("PresentMon not found" in m for m in messages)
    assert len(capture.ring) == 0


def test_set_pinned_name_switches_target_and_clears_ring() -> None:
    capture = FrameCapture(foreground=lambda: None)  # not started: no PresentMon
    game = PresentRow("Game.exe", 4242, "0x1", FrameSample(timestamp_s=1.0, frametime_ms=10.0))
    capture._router.on_foreground(ForegroundProcess(4242, "Game.exe"))
    capture._router.on_row(game)
    assert len(capture.ring) == 1

    capture.set_pinned_name("  Other.exe ")
    assert capture.pinned_name == "Other.exe"
    assert len(capture.ring) == 0
    assert capture.status().target_name is None
    capture._router.on_row(game)
    assert len(capture.ring) == 0  # Game.exe is no longer the target
    other = PresentRow("Other.exe", 7, "0x2", FrameSample(timestamp_s=1.1, frametime_ms=10.0))
    capture._router.on_row(other)
    assert capture.status().target_name == "Other.exe"


def test_set_pinned_name_same_name_keeps_frames_and_blank_unpins() -> None:
    capture = FrameCapture(pinned_name="Game.exe", foreground=lambda: None)
    capture._router.on_row(
        PresentRow("Game.exe", 4242, "0x1", FrameSample(timestamp_s=1.0, frametime_ms=10.0))
    )
    capture.set_pinned_name("game.EXE")
    assert len(capture.ring) == 1
    capture.set_pinned_name("   ")
    assert capture.pinned_name is None
    assert len(capture.ring) == 0

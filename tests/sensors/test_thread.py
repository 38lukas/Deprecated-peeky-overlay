import threading
import time
from collections.abc import Callable

import pytest
from loguru import logger

from peeky.metrics import SensorSnapshot
from peeky.sensors.lhm import LhmUnavailable, LhmValues
from peeky.sensors.thread import SensorThread, combine

GPU = LhmValues(gpu_name="RTX 4070", gpu_load_percent=97.0, cpu_temp_c=65.0)


class FakeSystem:
    def cpu_load_percent(self) -> float | None:
        return 30.0

    def ram_gb(self) -> tuple[float | None, float | None]:
        return 12.0, 32.0


class FakeLhm:
    """Records which thread calls it, like the real .NET wrapper would care about."""

    def __init__(self, fail_open: bool = False, fail_read: bool = False) -> None:
        self.fail_open = fail_open
        self.fail_read = fail_read
        self.threads: set[str] = set()
        self.closed = 0

    def open(self) -> None:
        self.threads.add(threading.current_thread().name)
        if self.fail_open:
            raise LhmUnavailable("DLL missing")

    def read(self) -> LhmValues:
        self.threads.add(threading.current_thread().name)
        if self.fail_read:
            raise RuntimeError("System.IO.IOException")
        return GPU

    def close(self) -> None:
        self.threads.add(threading.current_thread().name)
        self.closed += 1


def wait_until(condition: Callable[[], bool], timeout_s: float = 2.0) -> None:
    deadline = time.monotonic() + timeout_s
    while not condition():
        assert time.monotonic() < deadline, "condition not met in time"
        time.sleep(0.01)


def make_thread(lhm: FakeLhm) -> SensorThread:
    return SensorThread(
        interval_s=0.02, lhm_factory=lambda: lhm, system_factory=FakeSystem, clock=lambda: 5.0
    )


def test_combine_merges_all_fields() -> None:
    snapshot = combine(30.0, (12.0, 32.0), GPU, timestamp=5.0)
    assert snapshot == SensorSnapshot(
        cpu_load_percent=30.0,
        cpu_temp_c=65.0,
        gpu_name="RTX 4070",
        gpu_load_percent=97.0,
        ram_used_gb=12.0,
        ram_total_gb=32.0,
        timestamp=5.0,
    )


def test_snapshot_is_empty_before_start() -> None:
    assert make_thread(FakeLhm()).snapshot() == SensorSnapshot()


def test_thread_delivers_combined_snapshot_and_closes_on_its_own_thread() -> None:
    lhm = FakeLhm()
    sensors = make_thread(lhm)
    sensors.start()
    wait_until(lambda: sensors.snapshot().timestamp is not None)
    sensors.stop()

    snapshot = sensors.snapshot()
    assert snapshot.gpu_name == "RTX 4070"
    assert snapshot.cpu_load_percent == 30.0
    assert snapshot.ram_total_gb == 32.0
    assert lhm.closed == 1
    assert lhm.threads == {"peeky-sensors"}  # open, read and close never ran elsewhere


def test_missing_lhm_keeps_psutil_values() -> None:
    lhm = FakeLhm(fail_open=True)
    sensors = make_thread(lhm)
    sensors.start()
    wait_until(lambda: sensors.snapshot().timestamp is not None)
    sensors.stop()

    snapshot = sensors.snapshot()
    assert snapshot.cpu_load_percent == 30.0
    assert snapshot.gpu_name is None
    assert snapshot.cpu_temp_c is None
    assert lhm.closed == 0  # never opened, nothing to close


def test_read_error_gives_none_and_thread_keeps_running() -> None:
    lhm = FakeLhm(fail_read=True)
    sensors = make_thread(lhm)
    sensors.start()
    wait_until(lambda: sensors.snapshot().timestamp is not None)
    lhm.fail_read = False
    wait_until(lambda: sensors.snapshot().gpu_name == "RTX 4070")
    sensors.stop()
    assert lhm.closed == 1


def test_stop_is_safe_twice_and_without_start() -> None:
    sensors = make_thread(FakeLhm())
    sensors.stop()
    sensors.start()
    sensors.stop()
    sensors.stop()


def test_stop_is_quick_despite_long_interval() -> None:
    lhm = FakeLhm()
    sensors = SensorThread(interval_s=60.0, lhm_factory=lambda: lhm, system_factory=FakeSystem)
    sensors.start()
    wait_until(lambda: sensors.snapshot().timestamp is not None)
    started = time.monotonic()
    sensors.stop()
    assert time.monotonic() - started < 1.0
    assert lhm.closed == 1


def test_restart_after_stop_reads_again() -> None:
    lhm = FakeLhm()
    ticks = iter(range(1, 1_000_000))
    sensors = SensorThread(
        interval_s=0.02,
        lhm_factory=lambda: lhm,
        system_factory=FakeSystem,
        clock=lambda: float(next(ticks)),
    )
    sensors.start()
    wait_until(lambda: sensors.snapshot().timestamp is not None)
    sensors.stop()
    first_run_last = sensors.snapshot().timestamp
    assert first_run_last is not None

    sensors.start()  # without clearing the stop event this thread would exit at once
    wait_until(lambda: (sensors.snapshot().timestamp or 0) > first_run_last + 2)
    sensors.stop()
    assert lhm.closed == 2


def test_setup_error_is_logged_not_silent() -> None:
    def broken_system() -> FakeSystem:
        raise RuntimeError("psutil broken")

    messages: list[str] = []
    handler = logger.add(messages.append, level="ERROR")
    try:
        sensors = SensorThread(interval_s=0.02, lhm_factory=FakeLhm, system_factory=broken_system)
        sensors.start()
        wait_until(lambda: any("crashed" in m for m in messages))
        sensors.stop()
    finally:
        logger.remove(handler)
    assert sensors.snapshot() == SensorSnapshot()


def test_unexpected_open_error_keeps_psutil_values() -> None:
    class Exploding(FakeLhm):
        def open(self) -> None:
            raise OSError("access denied")

    sensors = SensorThread(interval_s=0.02, lhm_factory=Exploding, system_factory=FakeSystem)
    sensors.start()
    wait_until(lambda: sensors.snapshot().timestamp is not None)
    sensors.stop()
    assert sensors.snapshot().cpu_load_percent == 30.0
    assert sensors.snapshot().gpu_name is None


def test_set_interval_takes_effect_while_running() -> None:
    reads: list[float] = []

    def clock() -> float:
        reads.append(time.monotonic())
        return float(len(reads))

    sensors = SensorThread(
        interval_s=0.01, lhm_factory=FakeLhm, system_factory=FakeSystem, clock=clock
    )
    sensors.start()
    try:
        wait_until(lambda: len(reads) >= 3)
        sensors.set_interval_s(60.0)
        assert sensors.interval_s == 60.0
        time.sleep(0.1)  # at most one more reading after the current short wait
        count = len(reads)
        time.sleep(0.2)
        assert len(reads) == count
    finally:
        sensors.stop()


def test_set_interval_rejects_non_positive() -> None:
    sensors = SensorThread()
    with pytest.raises(ValueError):
        sensors.set_interval_s(0)

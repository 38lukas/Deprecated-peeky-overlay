import os
from types import SimpleNamespace

import psutil
import pytest

from peeky.sensors import system
from peeky.sensors.system import (
    ForegroundProcess,
    PsutilSensors,
    bytes_to_gb,
    foreground_process,
)

GB = 1024**3


def test_bytes_to_gb() -> None:
    assert bytes_to_gb(16 * GB) == 16.0
    assert bytes_to_gb(None) is None


def test_ram_used_is_total_minus_available(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = SimpleNamespace(total=32 * GB, available=20 * GB, used=999)
    monkeypatch.setattr(system.psutil, "virtual_memory", lambda: fake)
    assert PsutilSensors().ram_gb() == (12.0, 32.0)


def test_ram_failure_gives_none(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom() -> None:
        raise OSError("no access")

    monkeypatch.setattr(system.psutil, "virtual_memory", boom)
    assert PsutilSensors().ram_gb() == (None, None)


def test_cpu_load_primes_once_then_measures(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[None] = []

    def fake_cpu_percent(interval: float | None = None) -> float:
        calls.append(None)
        return 0.0 if len(calls) == 1 else 42.5

    monkeypatch.setattr(system.psutil, "cpu_percent", fake_cpu_percent)
    reader = PsutilSensors()
    assert len(calls) == 1  # throwaway priming call in the constructor
    assert reader.cpu_load_percent() == 42.5


def test_cpu_failure_gives_none(monkeypatch: pytest.MonkeyPatch) -> None:
    reader = PsutilSensors()

    def boom(interval: float | None = None) -> float:
        raise RuntimeError("broken")

    monkeypatch.setattr(system.psutil, "cpu_percent", boom)
    assert reader.cpu_load_percent() is None


def test_real_readers_return_plausible_values() -> None:
    reader = PsutilSensors()
    load = reader.cpu_load_percent()
    used, total = reader.ram_gb()
    assert load is not None and 0.0 <= load <= 100.0
    assert total is not None and total > 0
    assert used is not None and 0 < used <= total


def test_no_foreground_window(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(system.win32gui, "GetForegroundWindow", lambda: 0)
    assert foreground_process() is None


def test_foreground_resolves_name(monkeypatch: pytest.MonkeyPatch) -> None:
    own_pid = os.getpid()
    monkeypatch.setattr(system.win32gui, "GetForegroundWindow", lambda: 1234)
    monkeypatch.setattr(system.win32process, "GetWindowThreadProcessId", lambda h: (1, own_pid))
    result = foreground_process()
    assert result == ForegroundProcess(pid=own_pid, name=psutil.Process(own_pid).name(), hwnd=1234)


def test_foreground_vanished_process_keeps_pid(monkeypatch: pytest.MonkeyPatch) -> None:
    def gone(pid: int) -> None:
        raise psutil.NoSuchProcess(pid)

    monkeypatch.setattr(system.win32gui, "GetForegroundWindow", lambda: 1234)
    monkeypatch.setattr(system.win32process, "GetWindowThreadProcessId", lambda h: (1, 4242))
    monkeypatch.setattr(system.psutil, "Process", gone)
    assert foreground_process() == ForegroundProcess(pid=4242, name=None, hwnd=1234)

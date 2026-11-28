"""PresentMon process handling with a fake PresentMon (a small Python script)."""

import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path

import psutil
import pytest
from loguru import logger

from peeky.capture import PresentRow
from peeky.capture.presentmon import PRESENTMON_ARGS, PresentMonProcess, default_exe

FAKE = str(Path(__file__).with_name("fake_presentmon.py"))


def wait_until(condition: Callable[[], bool], timeout_s: float = 5.0) -> None:
    deadline = time.monotonic() + timeout_s
    while not condition():
        assert time.monotonic() < deadline, "condition not met in time"
        time.sleep(0.02)


class Collector:
    def __init__(self) -> None:
        self.rows: list[PresentRow] = []
        self.threads: set[str] = set()

    def __call__(self, row: PresentRow) -> None:
        self.threads.add(threading.current_thread().name)
        self.rows.append(row)


@pytest.fixture
def logs() -> list[str]:
    messages: list[str] = []
    handler = logger.add(messages.append, level="INFO", format="{level} {message}")
    yield messages
    logger.remove(handler)


def fake(
    mode: str, on_row: Callable[[PresentRow], None], *extra: str, **kwargs
) -> PresentMonProcess:
    return PresentMonProcess(
        on_row, command=[sys.executable, FAKE, mode, *extra], restart_delay_s=0.1, **kwargs
    )


def test_default_command_matches_plan() -> None:
    assert PRESENTMON_ARGS == (
        "--output_stdout",
        "--no_console_stats",
        "--session_name",
        "Peeky",
        "--stop_existing_session",
    )
    assert default_exe().name == "PresentMon.exe"


def test_rows_reach_callback_on_reader_thread(logs: list[str]) -> None:
    rows = Collector()
    pm = fake("hang", rows)
    assert pm.start()
    wait_until(lambda: len(rows.rows) == 1)
    pm.stop()
    assert rows.rows[0].application == "Game.exe"
    assert rows.rows[0].frame.gpu_busy_ms == 15.0
    assert rows.threads == {"peeky-presentmon"}
    assert any("PresentMon header:" in m for m in logs)


def test_na_lines_are_skipped() -> None:
    rows = Collector()
    pm = fake("rows", rows, stable_run_s=3600)
    pm.start()
    wait_until(lambda: pm.starts == 2 and len(rows.rows) == 4)  # 2 good rows per run
    pm.stop()
    assert all(r.frame.frametime_ms == 16.6667 for r in rows.rows)


def test_stop_terminates_hanging_process_quickly() -> None:
    pm = fake("hang", Collector())
    pm.start()
    wait_until(lambda: pm._process is not None)
    pid = pm._process.pid
    started = time.monotonic()
    pm.stop()
    assert time.monotonic() - started < 3.0
    assert not psutil.pid_exists(pid) or psutil.Process(pid).status() == psutil.STATUS_ZOMBIE


def test_unexpected_exit_restarts_once_then_gives_up(tmp_path: Path, logs: list[str]) -> None:
    counter = tmp_path / "starts.txt"
    pm = fake("denied", Collector(), str(counter))
    pm.start()
    assert pm.gave_up is False
    wait_until(lambda: any("giving up" in m for m in logs))
    assert pm.gave_up is True  # M7.1: hint "PresentMon läuft nicht mehr"
    pm.stop()
    assert counter.read_text().count("start") == 2
    assert any("access denied" in m for m in logs)  # stderr goes to the log
    assert any("restarting in" in m for m in logs)


def test_stable_run_allows_another_restart(tmp_path: Path, logs: list[str]) -> None:
    counter = tmp_path / "starts.txt"
    pm = fake("denied", Collector(), str(counter), stable_run_s=0.0)  # every run counts as stable
    pm.start()
    wait_until(lambda: counter.exists() and counter.read_text().count("start") >= 4)
    assert pm.gave_up is False
    pm.stop()
    assert not any("giving up" in m for m in logs)


def test_missing_exe_logs_error_and_does_not_start(tmp_path: Path, logs: list[str]) -> None:
    pm = PresentMonProcess(Collector(), exe=tmp_path / "PresentMon.exe")
    assert pm.start() is False
    assert pm.gave_up is True
    assert any("PresentMon not found" in m for m in logs)
    pm.stop()  # safe without a running thread


def test_garbage_before_header_is_logged_and_skipped(logs: list[str]) -> None:
    rows = Collector()
    pm = fake("noise", rows, stable_run_s=3600)
    pm.start()
    wait_until(lambda: len(rows.rows) >= 1)
    pm.stop()
    assert rows.rows[0].process_id == 4242


def test_failing_callback_does_not_stop_reading() -> None:
    seen: list[PresentRow] = []

    def flaky(row: PresentRow) -> None:
        seen.append(row)
        raise RuntimeError("consumer broken")

    pm = fake("rows", flaky, stable_run_s=3600)
    pm.start()
    wait_until(lambda: len(seen) >= 2)
    pm.stop()


def test_child_is_in_kill_on_close_job() -> None:
    import win32api
    import win32con
    import win32job

    pm = fake("hang", Collector())
    pm.start()
    wait_until(lambda: pm._job is not None)
    handle = win32api.OpenProcess(win32con.PROCESS_QUERY_INFORMATION, False, pm._process.pid)
    try:
        assert win32job.IsProcessInJob(handle, pm._job)
    finally:
        win32api.CloseHandle(handle)
        pm.stop()


def test_etw_session_cleanup_runs_once_after_stop(tmp_path: Path) -> None:
    counter = tmp_path / "cleanup.txt"
    pm = PresentMonProcess(
        Collector(),
        command=[sys.executable, FAKE, "hang"],
        cleanup_command=[sys.executable, FAKE, "cleanup", str(counter)],
    )
    pm.start()
    wait_until(lambda: pm.starts == 1)
    assert not counter.exists()
    pm.stop()
    assert counter.read_text().count("start") == 1


def test_no_cleanup_if_presentmon_never_ran(tmp_path: Path) -> None:
    counter = tmp_path / "cleanup.txt"
    pm = PresentMonProcess(
        Collector(),
        exe=tmp_path / "PresentMon.exe",
        cleanup_command=[sys.executable, FAKE, "cleanup", str(counter)],
    )
    pm.start()
    pm.stop()
    assert not counter.exists()


def test_default_cleanup_uses_terminate_existing_session() -> None:
    pm = PresentMonProcess(Collector())
    assert pm._cleanup_command == [
        str(default_exe()),
        "--session_name",
        "Peeky",
        "--terminate_existing_session",
    ]
    assert PresentMonProcess(Collector(), command=["x"])._cleanup_command is None

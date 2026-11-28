"""PresentMon as a child process with a reader thread (M2.5).

PresentMon writes one CSV line per frame to stdout. A reader thread parses each line
and hands the row to a callback; nothing here touches Qt. PresentMon needs admin
rights (ETW); without them it prints "access denied" to stderr and exits, which is
logged like any other unexpected exit.
"""

from __future__ import annotations

import subprocess
import threading
import time
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path

from loguru import logger

from peeky.app.paths import vendor_dir
from peeky.capture.parser import CsvLayout, HeaderError, PresentRow

PRESENTMON_ARGS = (
    "--output_stdout",
    "--no_console_stats",
    "--session_name",
    "Peeky",
    "--stop_existing_session",
)
SESSION_CLEANUP_ARGS = ("--session_name", "Peeky", "--terminate_existing_session")
SESSION_CLEANUP_TIMEOUT_S = 3.0
TERMINATE_TIMEOUT_S = 2.0
RESTART_DELAY_S = 5.0
# A run at least this long counts as stable; the next unexpected exit may restart again.
STABLE_RUN_S = 60.0
_MAX_LOGGED_CALLBACK_ERRORS = 3


def default_exe() -> Path:
    return vendor_dir() / "PresentMon.exe"


def _kill_with_parent(process: subprocess.Popen[str]) -> object | None:
    """Put the child in a job that Windows kills when Peeky's handle closes (also on crash).

    Returns the job handle, which must stay referenced; ``None`` if that failed.
    """
    try:
        import win32api
        import win32con
        import win32job

        job = win32job.CreateJobObject(None, "")
        info = win32job.QueryInformationJobObject(job, win32job.JobObjectExtendedLimitInformation)
        info["BasicLimitInformation"]["LimitFlags"] |= win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        win32job.SetInformationJobObject(job, win32job.JobObjectExtendedLimitInformation, info)
        handle = win32api.OpenProcess(
            win32con.PROCESS_SET_QUOTA | win32con.PROCESS_TERMINATE, False, process.pid
        )
        try:
            win32job.AssignProcessToJobObject(job, handle)
        finally:
            win32api.CloseHandle(handle)
    except Exception:  # noqa: BLE001 - without the job, stop() still cleans up normally
        logger.opt(exception=True).warning("Could not tie PresentMon to Peeky's lifetime")
        return None
    return job


class PresentMonProcess:
    """Runs PresentMon, parses its output on a reader thread, restarts it once if it dies.

    ``on_row`` is called on the reader thread for every usable line. It must be quick
    (e.g. append to a ring buffer) and must not touch Qt.
    """

    def __init__(
        self,
        on_row: Callable[[PresentRow], None],
        exe: Path | None = None,
        command: Sequence[str] | None = None,
        restart_delay_s: float = RESTART_DELAY_S,
        stable_run_s: float = STABLE_RUN_S,
        cleanup_command: Sequence[str] | None = None,
    ) -> None:
        """``command`` replaces the whole command line (tests use a fake PresentMon).

        ``cleanup_command`` runs once after ``stop()`` to end the ETW session, because
        terminating PresentMon leaves its session running. Defaults to PresentMon's
        ``--terminate_existing_session``; with a custom ``command`` there is no default.
        """
        self._on_row = on_row
        self._exe = exe or default_exe()
        self._command = list(command) if command else [str(self._exe), *PRESENTMON_ARGS]
        if cleanup_command is not None:
            self._cleanup_command: list[str] | None = list(cleanup_command)
        elif command is None:
            self._cleanup_command = [str(self._exe), *SESSION_CLEANUP_ARGS]
        else:
            self._cleanup_command = None
        self._restart_delay_s = restart_delay_s
        self._stable_run_s = stable_run_s
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._process: subprocess.Popen[str] | None = None
        self._job: object | None = None
        self._thread: threading.Thread | None = None
        self._callback_errors = 0
        self.starts = 0  # how often a PresentMon process was launched
        # True once PresentMon is missing, gave up after its restart or the reader crashed:
        # no more frames until the next ``start`` (M7.1 hint "PresentMon läuft nicht mehr").
        self.gave_up = False

    def start(self) -> bool:
        """Start the reader thread. ``False`` (and a log error) if PresentMon.exe is missing."""
        if self._thread is not None and self._thread.is_alive():
            return True
        if not Path(self._command[0]).is_file():
            self.gave_up = True
            logger.error(
                "PresentMon not found at {}; FPS stay empty. Run scripts/fetch_vendor.ps1",
                self._command[0],
            )
            return False
        self._stop.clear()
        self.gave_up = False
        self._thread = threading.Thread(target=self._run, name="peeky-presentmon", daemon=True)
        self._thread.start()
        return True

    def stop(self) -> None:
        """Terminate PresentMon (kill after 2 s) and wait for the reader thread."""
        self._stop.set()
        with self._lock:
            process = self._process
        if process is not None:
            self._terminate(process)
        thread = self._thread
        if thread is not None:
            thread.join(TERMINATE_TIMEOUT_S + 3.0)
            if thread.is_alive():
                logger.warning("PresentMon reader thread did not stop")
            else:
                self._thread = None
                logger.info("PresentMon stopped")
        if self.starts > 0:
            self._end_etw_session()

    def _end_etw_session(self) -> None:
        """Terminating PresentMon skips its own cleanup, so the ETW session "Peeky" would
        keep running until the next start or a reboot. End it explicitly."""
        if self._cleanup_command is None:
            return
        try:
            result = subprocess.run(
                self._cleanup_command,
                check=False,  # a failing cleanup is only logged
                capture_output=True,
                stdin=subprocess.DEVNULL,
                timeout=SESSION_CLEANUP_TIMEOUT_S,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
        except (OSError, subprocess.TimeoutExpired):
            logger.opt(exception=True).warning("Could not end the PresentMon ETW session")
            return
        logger.info("PresentMon ETW session cleanup finished (code {})", result.returncode)

    def _terminate(self, process: subprocess.Popen[str]) -> None:
        if process.poll() is not None:
            return
        process.terminate()
        try:
            process.wait(TERMINATE_TIMEOUT_S)
        except subprocess.TimeoutExpired:
            logger.warning("PresentMon did not exit within {} s, killing it", TERMINATE_TIMEOUT_S)
            process.kill()
            try:
                process.wait(TERMINATE_TIMEOUT_S)
            except subprocess.TimeoutExpired:
                logger.error("PresentMon (pid {}) could not be killed", process.pid)

    def _run(self) -> None:
        try:
            self._supervise()
        except Exception:  # noqa: BLE001 - would otherwise vanish without a log entry
            self.gave_up = True
            logger.exception("PresentMon reader thread crashed; FPS stay empty")

    def _supervise(self) -> None:
        failures = 0
        while not self._stop.is_set():
            started = time.monotonic()
            exit_code = self._run_once()
            if self._stop.is_set():
                return
            if time.monotonic() - started >= self._stable_run_s:
                failures = 0
            failures += 1
            if failures > 1:
                self.gave_up = True
                logger.error(
                    "PresentMon exited again (code {}); giving up, FPS stay empty", exit_code
                )
                return
            logger.warning(
                "PresentMon exited unexpectedly (code {}); restarting in {} s",
                exit_code,
                self._restart_delay_s,
            )
            if self._stop.wait(self._restart_delay_s):
                return

    def _run_once(self) -> int | None:
        """Launch PresentMon, read until its stdout closes, return its exit code."""
        try:
            process = subprocess.Popen(
                self._command,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                stdin=subprocess.DEVNULL,
                text=True,
                bufsize=1,
                errors="replace",
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
        except OSError:
            logger.exception("Could not start PresentMon")
            return None
        self.starts += 1
        with self._lock:
            self._process = process
            self._job = _kill_with_parent(process)
        logger.info("PresentMon started (pid {})", process.pid)
        if self._stop.is_set():  # stop() ran while we were launching
            self._terminate(process)

        stderr_thread = threading.Thread(
            target=self._log_stderr, args=(process,), name="peeky-presentmon-err", daemon=True
        )
        stderr_thread.start()
        assert process.stdout is not None
        self._read(process.stdout)
        process.wait()
        stderr_thread.join(1.0)
        with self._lock:
            self._process = None
            self._job = None
        return process.returncode

    def _read(self, stdout: Iterable[str]) -> None:
        layout: CsvLayout | None = None
        for line in stdout:
            if not line.strip():
                continue
            if layout is None:
                try:
                    layout = CsvLayout.from_header(line)
                except HeaderError as exc:
                    logger.error("{}", exc)
                continue
            row = layout.parse(line)
            if row is None:
                continue
            try:
                self._on_row(row)
            except Exception:  # noqa: BLE001 - one bad row must not stop the capture
                self._callback_errors += 1
                if self._callback_errors <= _MAX_LOGGED_CALLBACK_ERRORS:
                    logger.exception("Frame callback failed (#{})", self._callback_errors)

    @staticmethod
    def _log_stderr(process: subprocess.Popen[str]) -> None:
        assert process.stderr is not None
        for line in process.stderr:
            if line.strip():
                logger.warning("PresentMon: {}", line.rstrip())

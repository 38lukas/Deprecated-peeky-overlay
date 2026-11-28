"""Windows logon task for Peeky (M7.5).

The argument lists are pure. ``subprocess_runner`` executes one of them without a
shell; tests pass their own runner and never call ``schtasks``. Nothing here runs
at startup — only the switch in the settings dialog asks for it.

``/F`` on create is not in the plan text. It is required so turning autostart on
a second time replaces the existing task instead of failing.
"""

from __future__ import annotations

import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

TASK_NAME = "Peeky"

NEEDS_BUILT_EXE = "Autostart braucht die gebaute Peeky.exe."
CREATE_FAILED = "Autostart konnte nicht eingerichtet werden."
DELETE_FAILED = "Autostart konnte nicht entfernt werden."

Runner = Callable[[list[str]], "CommandResult"]


class AutostartResult(StrEnum):
    OK = "ok"
    NEEDS_EXE = "needs_exe"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class CommandResult:
    code: int
    output: str = ""


def is_peeky_executable(path: str) -> bool:
    """``True`` only for a file whose name is ``Peeky.exe`` (the PyInstaller build)."""
    return Path(path).name.casefold() == "peeky.exe"


def create_arguments(executable: str) -> list[str]:
    """``schtasks /Create ... /F /TR <path>``. ``executable`` stays one argument."""
    return [
        "schtasks",
        "/Create",
        "/TN",
        TASK_NAME,
        "/SC",
        "ONLOGON",
        "/RL",
        "HIGHEST",
        "/F",
        "/TR",
        executable,
    ]


def delete_arguments() -> list[str]:
    return ["schtasks", "/Delete", "/TN", TASK_NAME, "/F"]


def enable_autostart(executable: str, runner: Runner) -> AutostartResult:
    """Create the logon task. A path that is not ``Peeky.exe`` does not call ``runner``."""
    if not is_peeky_executable(executable):
        return AutostartResult.NEEDS_EXE
    result = runner(create_arguments(executable))
    if result.code == 0:
        return AutostartResult.OK
    return AutostartResult.FAILED


def disable_autostart(runner: Runner) -> AutostartResult:
    """Delete the task. Exit 0, and deleting a task that is not there, both succeed."""
    result = runner(delete_arguments())
    if result.code == 0 or task_is_missing(result.output):
        return AutostartResult.OK
    return AutostartResult.FAILED


def task_is_missing(output: str) -> bool:
    """``schtasks /Delete`` when the Peeky task does not exist (English or German)."""
    text = output.casefold()
    return "cannot find the file specified" in text or "datei nicht finden" in text


def subprocess_runner(args: list[str]) -> CommandResult:
    """Run ``args`` as a process, never through a shell. ``schtasks`` uses the OEM code page."""
    encoding = "oem" if sys.platform == "win32" else "utf-8"
    kwargs: dict[str, object] = {}
    if sys.platform == "win32":
        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
    completed = subprocess.run(
        args,
        check=False,
        capture_output=True,
        text=True,
        encoding=encoding,
        errors="replace",
        shell=False,
        **kwargs,
    )
    output = f"{completed.stdout or ''}{completed.stderr or ''}"
    return CommandResult(completed.returncode, output)

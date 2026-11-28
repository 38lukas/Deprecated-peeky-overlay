from peeky.app.autostart import (
    NEEDS_BUILT_EXE,
    AutostartResult,
    CommandResult,
    create_arguments,
    delete_arguments,
    disable_autostart,
    enable_autostart,
    is_peeky_executable,
    task_is_missing,
)

PEEKY = r"C:\Program Files\Peeky.exe"
PYTHON = r"C:\Users\lukas\AppData\Local\Programs\Python\python.exe"


def test_create_and_delete_arguments_are_exact() -> None:
    assert create_arguments(PEEKY) == [
        "schtasks",
        "/Create",
        "/TN",
        "Peeky",
        "/SC",
        "ONLOGON",
        "/RL",
        "HIGHEST",
        "/F",
        "/TR",
        PEEKY,
    ]
    assert create_arguments(PEEKY)[-1] == PEEKY
    assert " " in create_arguments(PEEKY)[-1]
    assert '"' not in create_arguments(PEEKY)[-1]
    assert delete_arguments() == ["schtasks", "/Delete", "/TN", "Peeky", "/F"]


def test_only_peeky_exe_is_accepted() -> None:
    assert is_peeky_executable(PEEKY) is True
    assert is_peeky_executable(r"D:\Peeky\Peeky.exe") is True
    assert is_peeky_executable(PYTHON) is False
    assert is_peeky_executable(r"C:\Peeky\peeky.bat") is False


def test_enable_does_not_run_for_python_and_delete_of_a_missing_task_succeeds() -> None:
    calls: list[list[str]] = []

    def runner(args: list[str]) -> CommandResult:
        calls.append(args)
        return CommandResult(0)

    assert enable_autostart(PYTHON, runner) is AutostartResult.NEEDS_EXE
    assert calls == []
    assert enable_autostart(PEEKY, runner) is AutostartResult.OK
    assert calls == [create_arguments(PEEKY)]

    missing = "ERROR: The system cannot find the file specified."
    german = "FEHLER: Das System kann die angegebene Datei nicht finden."
    assert task_is_missing(missing) is True
    assert task_is_missing(german) is True
    assert disable_autostart(lambda _args: CommandResult(1, missing)) is AutostartResult.OK
    assert disable_autostart(lambda _args: CommandResult(1, german)) is AutostartResult.OK
    assert disable_autostart(lambda _args: CommandResult(0)) is AutostartResult.OK
    assert disable_autostart(lambda _args: CommandResult(1, "access denied")) is (
        AutostartResult.FAILED
    )
    assert NEEDS_BUILT_EXE == "Autostart braucht die gebaute Peeky.exe."

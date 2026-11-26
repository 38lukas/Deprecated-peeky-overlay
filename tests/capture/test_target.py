import pytest

from peeky.capture.target import (
    EXCLUDED_PROCESSES,
    SwapChainPicker,
    Target,
    TargetSelector,
    is_playable,
)
from peeky.sensors.system import ForegroundProcess

OWN_PID = 1000
GAME = ForegroundProcess(4242, "Game.exe")
OTHER_GAME = ForegroundProcess(5555, "Other.exe")


@pytest.mark.parametrize(
    "name",
    [
        "dwm.exe",
        "csrss.exe",
        "explorer.exe",
        "ApplicationFrameHost.exe",
        "TextInputHost.exe",
        "ShellExperienceHost.exe",
        "Peeky.exe",
        "EXPLORER.EXE",
    ],
)
def test_excluded_processes_are_not_playable(name: str) -> None:
    assert not is_playable(ForegroundProcess(1, name), OWN_PID)


def test_plan_exclusion_list_is_complete() -> None:
    assert len(EXCLUDED_PROCESSES) == 7


def test_own_process_and_none_are_not_playable() -> None:
    assert not is_playable(ForegroundProcess(OWN_PID, "python.exe"), OWN_PID)
    assert not is_playable(None, OWN_PID)


def test_games_and_unreadable_names_are_playable() -> None:
    assert is_playable(GAME, OWN_PID)
    assert is_playable(ForegroundProcess(7, None), OWN_PID)


def test_foreground_game_becomes_target() -> None:
    selector = TargetSelector(OWN_PID)
    assert selector.on_foreground(GAME) is True
    assert selector.target == Target(4242, "Game.exe")
    assert selector.on_foreground(GAME) is False  # same process, no change


def test_desktop_keeps_last_game() -> None:
    selector = TargetSelector(OWN_PID)
    selector.on_foreground(GAME)
    for process in (ForegroundProcess(1, "explorer.exe"), None, ForegroundProcess(OWN_PID, "x")):
        assert selector.on_foreground(process) is False
    assert selector.target == Target(4242, "Game.exe")


def test_switching_games_changes_target() -> None:
    selector = TargetSelector(OWN_PID)
    selector.on_foreground(GAME)
    assert selector.on_foreground(OTHER_GAME) is True
    assert selector.target == Target(5555, "Other.exe")


def test_rows_only_from_target() -> None:
    selector = TargetSelector(OWN_PID)
    assert selector.accept_row("Game.exe", 4242) == (False, False)  # no target yet
    selector.on_foreground(GAME)
    assert selector.accept_row("Game.exe", 4242) == (True, False)
    assert selector.accept_row("Other.exe", 5555) == (False, False)


def test_pinned_name_ignores_foreground_and_follows_rows() -> None:
    selector = TargetSelector(OWN_PID, pinned_name="game.EXE")
    assert selector.on_foreground(OTHER_GAME) is False
    assert selector.target is None
    assert selector.accept_row("Other.exe", 5555) == (False, False)
    assert selector.accept_row("Game.exe", 4242) == (True, True)
    assert selector.accept_row("Game.exe", 4242) == (True, False)
    assert selector.accept_row("Game.exe", 9999) == (True, True)  # game restarted
    assert selector.target == Target(9999, "Game.exe")


def test_picker_single_swap_chain() -> None:
    picker = SwapChainPicker()
    assert picker.add("A", 0.0) is False
    assert picker.current == "A"


def test_picker_switches_to_busier_swap_chain() -> None:
    picker = SwapChainPicker()
    picker.add("launcher", 0.0)
    switched = [picker.add("game", 0.01 * i) for i in range(1, 4)]
    assert switched == [False, True, False]  # game overtakes after 2 vs 1 frames
    assert picker.current == "game"


def test_picker_equal_counts_keep_current() -> None:
    picker = SwapChainPicker()
    picker.add("A", 0.0)
    assert picker.add("B", 0.1) is False
    assert picker.current == "A"


def test_picker_counts_only_last_second() -> None:
    picker = SwapChainPicker()
    for i in range(100):
        picker.add("A", i * 0.001)  # 100 frames around t=0
    picker.add("B", 2.0)
    assert picker.count("A") == 0  # older than one second → dropped
    assert picker.current == "B"


def test_picker_resets_when_presentmon_clock_restarts() -> None:
    picker = SwapChainPicker()
    for i in range(50):
        picker.add("A", 100.0 + i * 0.01)
    picker.add("B", 0.5)  # new PresentMon run, time starts again near 0
    assert picker.current == "B"
    assert picker.count("A") == 0

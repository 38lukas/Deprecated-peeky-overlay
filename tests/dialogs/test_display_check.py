import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from peeky.dialogs import DisplayCheckDialog, DisplayCheckHost
from peeky.dialogs.display_check import NOTHING_TO_FIX, REFRESH_MS, TITLE
from peeky.dialogs.display_check_data import VSYNC_ADVICE
from peeky.metrics import DisplayStatus, VsyncReason, VsyncState


@pytest.fixture(scope="module")
def app() -> QApplication:
    return QApplication.instance() or QApplication([])


class FakeActions:
    """The controller's display methods without Win32."""

    def __init__(self) -> None:
        self.status = DisplayStatus(target="Game.exe", refresh_hz=144, fps=120.0)
        self.windowed: bool | None = True
        self.applied = False
        self.auto = False
        self.calls: list[str] = []

    def display_status(self) -> DisplayStatus:
        self.calls.append("status")
        return self.status

    def target_windowed(self) -> bool | None:
        return self.windowed and not self.applied

    def borderless_applied(self) -> bool:
        return self.applied

    def auto_borderless(self) -> bool:
        return self.auto

    def set_auto_borderless(self, enabled: bool) -> bool:
        self.calls.append(f"auto {enabled}")
        self.auto = enabled
        return True

    def make_borderless(self) -> str:
        self.calls.append("make")
        self.applied = True
        return "Fenster ist jetzt randlos."

    def restore_window(self) -> str:
        self.calls.append("restore")
        self.applied = False
        return "Fenster zurückgesetzt."


def test_rows_buttons_and_the_one_second_timer(app: QApplication) -> None:
    actions = FakeActions()
    dialog = DisplayCheckDialog(actions)
    assert dialog.windowTitle() == TITLE
    assert not dialog.isModal()
    assert dialog.rows[0].label == "Spiel"
    assert dialog.borderless_button.isEnabled()
    assert not dialog.restore_button.isEnabled()
    assert dialog.timer.interval() == REFRESH_MS
    assert not dialog.timer.isActive()  # hidden: no refresh
    dialog.show()
    assert dialog.timer.isActive()
    dialog.hide()
    assert not dialog.timer.isActive()


def test_borderless_and_restore_buttons(app: QApplication) -> None:
    actions = FakeActions()
    dialog = DisplayCheckDialog(actions)
    dialog.borderless_button.click()
    assert actions.calls[-2:] == ["make", "status"]  # reloads after the action
    assert dialog.result_label.text() == "Fenster ist jetzt randlos."
    assert dialog.restore_button.isEnabled()
    assert not dialog.borderless_button.isEnabled()
    dialog.restore_button.click()
    assert "restore" in actions.calls
    assert dialog.result_label.text() == "Fenster zurückgesetzt."


def test_fix_all_makes_borderless_and_explains_vsync(app: QApplication) -> None:
    actions = FakeActions()
    actions.status = DisplayStatus(
        target="Game.exe", refresh_hz=60, vsync=VsyncState(True, VsyncReason.SYNC_INTERVAL)
    )
    dialog = DisplayCheckDialog(actions)
    message = dialog.fix_all()
    assert message == f"Fenster ist jetzt randlos.\n{VSYNC_ADVICE}"
    assert "make" in actions.calls
    # Nothing left: no second change, just the note.
    actions.status = DisplayStatus(target="Game.exe")
    assert dialog.fix_all() == NOTHING_TO_FIX
    assert actions.calls.count("make") == 1


def test_fix_all_never_touches_exclusive_fullscreen(app: QApplication) -> None:
    actions = FakeActions()
    actions.status = DisplayStatus(target="Game.exe", exclusive=True)
    dialog = DisplayCheckDialog(actions)
    assert "Randloses Fenster" in dialog.fix_all()
    assert "make" not in actions.calls


def test_auto_checkbox_sets_the_profile_switch(app: QApplication) -> None:
    actions = FakeActions()
    dialog = DisplayCheckDialog(actions)
    assert dialog.auto_check.isEnabled()
    dialog.auto_check.click()
    assert "auto True" in actions.calls
    assert dialog.auto_check.isChecked()
    actions.status = DisplayStatus()
    dialog.reload()
    assert not dialog.auto_check.isEnabled()  # no game, nothing to save


def test_host_open_twice_returns_the_same_dialog(app: QApplication) -> None:
    host = DisplayCheckHost(FakeActions())
    first = host.open()
    assert host.open() is first
    assert first.isVisible()
    first.close()
    assert not first.timer.isActive()

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication

import peeky
from peeky.settings import Settings
from peeky.tray import PeekyTray, about_text, draw_icon, peeky_icon

ABOUT_TEXT = (
    "Peeky {version}\n"
    "\n"
    "FPS- und Hardware-Overlay für Windows.\n"
    "PresentMon liest die Bildereignisse. Peeky injiziert nichts ins Spiel."
)


@pytest.fixture(scope="module")
def app() -> QApplication:
    return QApplication.instance() or QApplication([])


class FakeActions:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def toggle_overlay(self) -> None:
        self.calls.append("toggle_overlay")

    def toggle_click_through(self) -> None:
        self.calls.append("toggle_click_through")

    def open_settings(self) -> None:
        self.calls.append("open_settings")

    def open_sessions(self) -> None:
        self.calls.append("open_sessions")

    def open_display_check(self) -> None:
        self.calls.append("open_display_check")

    def save_profile(self) -> None:
        self.calls.append("save_profile")

    def quit(self) -> None:
        self.calls.append("quit")


@pytest.mark.parametrize("size", [16, 32, 64])
def test_icon_draws_eyes_on_transparent_background(app: QApplication, size: int) -> None:
    image = draw_icon(size).toImage()
    assert image.width() == size
    assert image.pixelColor(0, 0).alpha() == 0  # corner stays transparent
    # The eye white is drawn somewhere in the upper half.
    colors = {image.pixelColor(x, y).name() for x in range(size) for y in range(size // 2)}
    assert QColor(255, 255, 255).name() in colors


def test_icon_has_several_sizes(app: QApplication) -> None:
    assert not peeky_icon().isNull()
    assert len(peeky_icon().availableSizes()) >= 3


def test_menu_texts_are_german_and_call_the_controller(app: QApplication) -> None:
    actions = FakeActions()
    tray = PeekyTray(actions)
    labels = ["sep" if action.isSeparator() else action.text() for action in tray.menu.actions()]
    assert labels == [
        "Overlay anzeigen",
        "Klicks durchlassen",
        "sep",
        "Einstellungen…",
        "Profil für dieses Spiel speichern",
        "Sessions…",
        "Anzeige-Check…",
        "sep",
        "Über Peeky",
        "sep",
        "Beenden",
    ]
    assert tray.icon.toolTip() == "Peeky"
    # The about item only shows text. Do not trigger it: that would open a modal box.
    assert about_text() == ABOUT_TEXT.format(version=peeky.__version__)
    assert peeky.__version__ == "0.1.0"

    tray.overlay_action.trigger()
    tray.click_through_action.trigger()
    tray.settings_action.trigger()
    tray.profile_action.trigger()
    tray.sessions_action.trigger()
    tray.display_check_action.trigger()
    tray.quit_action.trigger()
    assert actions.calls == [
        "toggle_overlay",
        "toggle_click_through",
        "open_settings",
        "save_profile",
        "open_sessions",
        "open_display_check",
        "quit",
    ]


def test_about_text_reads_package_version(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(peeky, "__version__", "9.9.9")
    assert about_text() == ABOUT_TEXT.format(version="9.9.9")


def test_sync_sets_check_marks_from_settings(app: QApplication) -> None:
    tray = PeekyTray(FakeActions())
    tray.sync(Settings(overlay_visible=False, click_through=True))
    assert not tray.overlay_action.isChecked()
    assert tray.click_through_action.isChecked()
    tray.sync(Settings(overlay_visible=True, click_through=False))
    assert tray.overlay_action.isChecked()
    assert not tray.click_through_action.isChecked()


def test_double_click_opens_settings(app: QApplication) -> None:
    from PySide6.QtWidgets import QSystemTrayIcon

    actions = FakeActions()
    tray = PeekyTray(actions)
    tray.icon.activated.emit(QSystemTrayIcon.ActivationReason.Trigger)
    assert actions.calls == []
    tray.icon.activated.emit(QSystemTrayIcon.ActivationReason.DoubleClick)
    assert actions.calls == ["open_settings"]


class ProfileActions(FakeActions):
    def __init__(self, name: str | None) -> None:
        super().__init__()
        self.name = name

    def save_profile(self) -> str | None:
        super().save_profile()
        return self.name


def test_profile_message_is_german() -> None:
    from peeky.tray.tray import NO_GAME_MESSAGE, profile_message

    assert profile_message(None) == NO_GAME_MESSAGE
    assert NO_GAME_MESSAGE == "Kein Spiel erkannt – Profil nicht gespeichert"
    assert profile_message("cs2.exe") == "Profil für cs2.exe gespeichert"


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        (None, "Kein Spiel erkannt – Profil nicht gespeichert"),
        ("cs2.exe", "Profil für cs2.exe gespeichert"),
    ],
)
def test_saving_a_profile_tells_the_user(
    app: QApplication, monkeypatch: pytest.MonkeyPatch, name: str | None, expected: str
) -> None:
    actions = ProfileActions(name)
    tray = PeekyTray(actions)
    shown: list[str] = []
    monkeypatch.setattr(tray.icon, "showMessage", lambda _title, text, *_args: shown.append(text))
    tray.profile_action.trigger()
    assert actions.calls == ["save_profile"]
    assert shown == [expected]

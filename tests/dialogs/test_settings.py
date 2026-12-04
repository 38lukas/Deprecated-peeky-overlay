import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QDialogButtonBox, QLabel

from peeky.app.controller import AppController
from peeky.dialogs import SettingsDialog, SettingsDialogHost
from peeky.dialogs.settings import TITLE
from peeky.settings import (
    Corner,
    FreePosition,
    Layout,
    Settings,
    SettingsStore,
)

Button = QDialogButtonBox.StandardButton


@pytest.fixture(scope="module")
def app() -> QApplication:
    return QApplication.instance() or QApplication([])


class FakeController:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or Settings()
        self.applied: list[Settings] = []

    def apply(self, settings: Settings) -> None:
        self.applied.append(settings)
        self.settings = settings


class FakeOverlay:
    def apply_settings(self, settings: Settings) -> None:
        pass

    def set_click_through(self, enabled: bool) -> None:
        pass

    def setVisible(self, visible: bool) -> None:
        pass


LOADED = Settings(
    layout=Layout.COMPACT,
    corner=Corner.TOP_RIGHT,
    opacity=0.7,
    scale_percent=125,
    free_position=FreePosition(x=0.2, y=0.8),
)


def test_dialog_shows_loaded_values(app: QApplication) -> None:
    dialog = SettingsDialog(FakeController(LOADED))
    assert dialog.windowTitle() == TITLE == "Peeky – Einstellungen"
    assert dialog.layout_combo.currentData() == Layout.COMPACT
    assert dialog.layout_combo.currentText() == "Kompakt"
    assert dialog.corner_combo.currentText() == "Oben rechts"
    assert dialog.opacity_spin.value() == 70
    assert dialog.scale_spin.value() == 125
    assert dialog.buttons.button(Button.Cancel).text() == "Abbrechen"
    assert dialog.buttons.button(Button.Apply).text() == "Übernehmen"


def test_widget_limits_follow_the_model(app: QApplication) -> None:
    dialog = SettingsDialog(FakeController())
    assert (dialog.opacity_spin.minimum(), dialog.opacity_spin.maximum()) == (20, 100)
    assert (dialog.scale_spin.minimum(), dialog.scale_spin.maximum()) == (75, 200)
    dialog.opacity_spin.setValue(5)
    assert dialog.opacity_spin.value() == 20


def test_ok_applies_the_edited_settings(app: QApplication) -> None:
    controller = FakeController(LOADED)
    dialog = SettingsDialog(controller)
    dialog.show()
    dialog.layout_combo.setCurrentIndex(dialog.layout_combo.findData(Layout.STANDARD))
    dialog.scale_spin.setValue(150)
    dialog.opacity_spin.setValue(90)
    dialog.buttons.button(Button.Ok).click()
    assert controller.applied == [
        LOADED.model_copy(
            update={
                "layout": Layout.STANDARD,
                "scale_percent": 150,
                "opacity": 0.9,
            }
        )
    ]
    assert not dialog.isVisible()


def test_apply_button_keeps_the_dialog_open(app: QApplication) -> None:
    controller = FakeController()
    dialog = SettingsDialog(controller)
    dialog.show()
    dialog.opacity_spin.setValue(77)
    dialog.buttons.button(Button.Apply).click()
    assert controller.applied[-1].opacity == 0.77
    assert dialog.isVisible()
    dialog.close()


def test_cancel_changes_nothing(app: QApplication) -> None:
    controller = FakeController(LOADED)
    dialog = SettingsDialog(controller)
    dialog.show()
    dialog.scale_spin.setValue(200)
    dialog.buttons.button(Button.Cancel).click()
    assert controller.applied == []
    assert not dialog.isVisible()


def test_other_corner_drops_free_position(app: QApplication) -> None:
    controller = FakeController(LOADED)
    dialog = SettingsDialog(controller)
    dialog.corner_combo.setCurrentIndex(dialog.corner_combo.findData(Corner.BOTTOM_LEFT))
    dialog.apply_changes()
    assert controller.applied[-1].corner is Corner.BOTTOM_LEFT
    assert controller.applied[-1].free_position is None


def test_reset_position_button(app: QApplication) -> None:
    controller = FakeController(LOADED)
    dialog = SettingsDialog(controller)
    assert dialog.reset_position_button.isEnabled()
    dialog.reset_position_button.click()
    dialog.apply_changes()
    assert controller.applied[-1].free_position is None
    assert controller.applied[-1].corner is Corner.TOP_RIGHT
    assert not dialog.reset_position_button.isEnabled()  # nothing left to reset


def test_ok_does_not_undo_a_hotkey_pressed_meanwhile(app: QApplication) -> None:
    controller = FakeController()
    dialog = SettingsDialog(controller)
    controller.settings = controller.settings.model_copy(update={"overlay_visible": False})
    dialog.apply_changes()
    assert controller.applied[-1].overlay_visible is False


def test_hotkey_list_is_shown(app: QApplication) -> None:
    dialog = SettingsDialog(FakeController())
    texts = {label.text() for label in dialog.findChildren(QLabel)}
    assert {"Strg+Umschalt+F8", "Einstellungen", "Aufnahme starten/stoppen"} <= texts


def test_dialog_is_non_modal_and_does_not_quit_on_close(app: QApplication) -> None:
    dialog = SettingsDialog(FakeController())
    assert not dialog.isModal()
    assert not dialog.testAttribute(Qt.WidgetAttribute.WA_QuitOnClose)


def test_host_keeps_one_dialog_and_reloads_after_close(app: QApplication) -> None:
    controller = FakeController()
    host = SettingsDialogHost(controller)
    first = host.open()
    assert first.isVisible()
    first.scale_spin.setValue(180)  # unsaved edit
    assert host.open() is first
    assert first.scale_spin.value() == 180  # still open: edits stay
    first.reject()
    controller.settings = controller.settings.model_copy(update={"scale_percent": 90})
    assert host.open() is first
    assert first.scale_spin.value() == 90  # reopened: shows the current state
    first.close()


def test_controller_open_settings_uses_the_host(app: QApplication, tmp_path: Path) -> None:
    controller = AppController(SettingsStore(tmp_path / "settings.json"), FakeOverlay())
    host = SettingsDialogHost(controller)
    controller.set_settings_opener(host.open)
    controller.open_settings()
    dialog = host.dialog
    controller.open_settings()
    assert host.dialog is dialog
    assert dialog.isVisible()
    dialog.close()


class PreviewController(FakeController):
    def __init__(self, settings: Settings | None = None) -> None:
        super().__init__(settings)
        self.previews: list[Settings] = []

    def preview(self, settings: Settings) -> None:
        self.previews.append(settings)


class EffectiveController(PreviewController):
    """The overlay shows something else (layout "Standard", stored is "Kompakt") than the store."""

    def __init__(self, settings: Settings) -> None:
        super().__init__(settings)
        self.effective = settings.model_copy(update={"layout": Layout.STANDARD})

    def preview(self, settings: Settings) -> None:
        super().preview(settings)
        self.effective = settings


def test_close_without_preview_leaves_the_overlay_alone(app: QApplication) -> None:
    controller = EffectiveController(LOADED)
    dialog = SettingsDialog(controller)
    dialog.show()
    dialog.buttons.button(Button.Cancel).click()
    assert controller.previews == []


def test_ok_keeps_a_wheel_scale_from_while_the_dialog_was_open(app: QApplication) -> None:
    controller = FakeController(LOADED)
    dialog = SettingsDialog(controller)
    dialog.show()
    controller.settings = controller.settings.model_copy(update={"scale_percent": 150})
    dialog.buttons.button(Button.Ok).click()
    assert controller.applied[-1].scale_percent == 150


def test_tests_use_a_temporary_appdata(isolated_appdata) -> None:
    import os

    assert os.environ["APPDATA"] == str(isolated_appdata)


def test_general_fields_preview_at_once_and_cancel_restores(app: QApplication) -> None:
    controller = EffectiveController(LOADED)
    dialog = SettingsDialog(controller)
    dialog.show()
    dialog.opacity_spin.setValue(40)
    assert controller.previews[-1].opacity == 0.4
    assert controller.previews[-1].layout is Layout.STANDARD  # the shown layout stays
    dialog.layout_combo.setCurrentIndex(dialog.layout_combo.findData(Layout.STANDARD))
    dialog.corner_combo.setCurrentIndex(dialog.corner_combo.findData(Corner.BOTTOM_LEFT))
    shown = controller.previews[-1]
    assert shown.layout is Layout.STANDARD
    assert shown.corner is Corner.BOTTOM_LEFT
    assert shown.free_position is None
    assert shown.opacity == 0.4
    assert controller.applied == []
    dialog.buttons.button(Button.Cancel).click()
    restored = controller.previews[-1]
    assert restored.layout is Layout.STANDARD
    assert restored.corner is LOADED.corner
    assert restored.free_position == LOADED.free_position
    assert restored.opacity == LOADED.opacity
    assert controller.applied == []


def test_cancel_after_general_preview_keeps_a_wheel_scale(app: QApplication) -> None:
    controller = EffectiveController(LOADED)
    dialog = SettingsDialog(controller)
    dialog.show()
    dialog.opacity_spin.setValue(50)
    # Ctrl+wheel on the overlay while the dialog is open.
    controller.effective = controller.effective.model_copy(update={"scale_percent": 160})
    dialog.buttons.button(Button.Cancel).click()
    assert controller.previews[-1].scale_percent == 160
    assert controller.previews[-1].opacity == LOADED.opacity


def test_general_preview_then_ok_saves(app: QApplication) -> None:
    controller = PreviewController(LOADED)
    dialog = SettingsDialog(controller)
    dialog.show()
    dialog.scale_spin.setValue(150)
    assert controller.previews[-1].scale_percent == 150
    dialog.buttons.button(Button.Ok).click()
    assert controller.applied[-1].scale_percent == 150

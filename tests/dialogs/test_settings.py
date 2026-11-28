import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QDialogButtonBox, QLabel

from peeky.app.controller import AppController
from peeky.dialogs import SettingsDialog, SettingsDialogHost, open_first_run
from peeky.dialogs.settings import TITLE
from peeky.settings import (
    Corner,
    FreePosition,
    Layout,
    MetricToggles,
    Settings,
    SettingsStore,
    load_settings,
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
    offset_px=33,
    opacity=0.7,
    scale_percent=125,
    pinned_process="cs2.exe",
    metrics=MetricToggles(stutter=False),
    free_position=FreePosition(x=0.2, y=0.8),
)


def test_dialog_shows_loaded_values(app: QApplication) -> None:
    dialog = SettingsDialog(FakeController(LOADED))
    assert dialog.windowTitle() == TITLE == "Peeky – Einstellungen"
    assert dialog.layout_combo.currentData() == Layout.COMPACT
    assert dialog.layout_combo.currentText() == "Kompakt"
    assert dialog.corner_combo.currentText() == "Oben rechts"
    assert dialog.offset_spin.value() == 33
    assert dialog.opacity_spin.value() == 70
    assert dialog.scale_spin.value() == 125
    assert dialog.process_edit.text() == "cs2.exe"
    assert dialog.metric_boxes["stutter"].isChecked() is False
    assert dialog.metric_boxes["fps"].isChecked() is True
    assert dialog.metric_boxes["low_1"].text() == "1%-Low"
    assert dialog.buttons.button(Button.Cancel).text() == "Abbrechen"
    assert dialog.buttons.button(Button.Apply).text() == "Übernehmen"


def test_widget_limits_follow_the_model(app: QApplication) -> None:
    dialog = SettingsDialog(FakeController())
    assert (dialog.opacity_spin.minimum(), dialog.opacity_spin.maximum()) == (20, 100)
    assert (dialog.scale_spin.minimum(), dialog.scale_spin.maximum()) == (75, 200)
    assert (dialog.offset_spin.minimum(), dialog.offset_spin.maximum()) == (0, 500)
    dialog.opacity_spin.setValue(5)
    assert dialog.opacity_spin.value() == 20


def test_ok_applies_the_edited_settings(app: QApplication) -> None:
    controller = FakeController(LOADED)
    dialog = SettingsDialog(controller)
    dialog.show()
    dialog.layout_combo.setCurrentIndex(dialog.layout_combo.findData(Layout.BENCHMARK))
    dialog.scale_spin.setValue(150)
    dialog.opacity_spin.setValue(90)
    dialog.metric_boxes["ram"].setChecked(False)
    dialog.metric_boxes["stutter"].setChecked(True)
    dialog.buttons.button(Button.Ok).click()
    assert controller.applied == [
        LOADED.model_copy(
            update={
                "layout": Layout.BENCHMARK,
                "scale_percent": 150,
                "opacity": 0.9,
                "metrics": MetricToggles(ram=False),
            }
        )
    ]
    assert not dialog.isVisible()


def test_apply_button_keeps_the_dialog_open(app: QApplication) -> None:
    controller = FakeController()
    dialog = SettingsDialog(controller)
    dialog.show()
    dialog.offset_spin.setValue(77)
    dialog.buttons.button(Button.Apply).click()
    assert controller.applied[-1].offset_px == 77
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


def test_empty_process_field_unpins(app: QApplication) -> None:
    controller = FakeController(LOADED)
    dialog = SettingsDialog(controller)
    assert "automatisch" in dialog.process_edit.placeholderText()
    dialog.process_edit.setText("")
    dialog.apply_changes()
    assert controller.applied[-1].pinned_process is None


def test_ok_does_not_undo_a_hotkey_pressed_meanwhile(app: QApplication) -> None:
    controller = FakeController()
    dialog = SettingsDialog(controller)
    controller.settings = controller.settings.model_copy(update={"overlay_visible": False})
    dialog.apply_changes()
    assert controller.applied[-1].overlay_visible is False


def test_benchmark_duration_is_saved(app: QApplication) -> None:
    controller = FakeController(Settings(benchmark_seconds=120))
    dialog = SettingsDialog(controller)
    dialog.show()
    assert dialog.benchmark_spin.value() == 120
    assert dialog.benchmark_spin.suffix() == " s"
    assert (dialog.benchmark_spin.minimum(), dialog.benchmark_spin.maximum()) == (10, 600)
    labels = {label.text() for label in dialog.findChildren(QLabel)}
    assert "Benchmark-Dauer:" in labels
    dialog.benchmark_spin.setValue(90)
    dialog.buttons.button(Button.Ok).click()
    assert controller.applied[-1].benchmark_seconds == 90


def test_hotkey_list_and_layout_hint_are_shown(app: QApplication) -> None:
    dialog = SettingsDialog(FakeController())
    texts = {label.text() for label in dialog.findChildren(QLabel)}
    assert {"Strg+Umschalt+F8", "Einstellungen", "Benchmark starten"} <= texts
    assert any("„Standard“" in text for text in texts)  # checkboxes only act there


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


def test_first_run_opens_once_and_remembers(app: QApplication, tmp_path: Path) -> None:
    store = SettingsStore(tmp_path / "settings.json")
    controller = AppController(store, FakeOverlay())
    host = SettingsDialogHost(controller)
    assert open_first_run(controller, host) is True
    assert host.dialog is not None
    assert host.dialog.isVisible()
    assert load_settings(store.path).first_run_done is True
    host.dialog.reject()  # cancel keeps first_run_done
    assert load_settings(store.path).first_run_done is True

    later = SettingsDialogHost(controller)
    assert open_first_run(controller, later) is False
    assert later.dialog is None


def test_hint_widgets_follow_the_model_and_round_trip(app: QApplication) -> None:
    settings = Settings(
        hints_enabled=False,
        hint_low=False,
        hint_playtime=True,
        gpu_temp_limit_c=70,
        cpu_temp_limit_c=95,
        playtime_minutes=45,
        meme_mode=True,
    )
    controller = FakeController(settings)
    dialog = SettingsDialog(controller)
    assert dialog.hints.master.isChecked() is False
    assert dialog.hints.low.isChecked() is False
    assert dialog.hints.playtime.isChecked() is True
    assert dialog.hints.meme.isChecked() is True
    assert dialog.hints.gpu_temp.value() == 70
    assert dialog.hints.cpu_temp.value() == 95
    assert dialog.hints.minutes.value() == 45
    assert (dialog.hints.gpu_temp.minimum(), dialog.hints.gpu_temp.maximum()) == (50, 110)
    assert (dialog.hints.cpu_temp.minimum(), dialog.hints.cpu_temp.maximum()) == (50, 110)
    assert (dialog.hints.minutes.minimum(), dialog.hints.minutes.maximum()) == (15, 720)
    labels = {label.text() for label in dialog.findChildren(QLabel)}
    assert {"GPU-Grenze:", "CPU-Grenze:", "Spielzeit:"} <= labels

    assert dialog.hints.vsync.isChecked() is True  # M9.3/M9.4 switches default on
    assert dialog.hints.fullscreen.isChecked() is True
    assert dialog.hints.presentmon.isChecked() is True

    dialog.hints.low.setChecked(True)
    dialog.hints.minutes.setValue(30)
    dialog.hints.vsync.setChecked(False)
    dialog.apply_changes()
    saved = controller.applied[-1]
    assert saved.hint_low is True
    assert saved.hint_vsync is False
    assert saved.hint_fullscreen is True
    assert saved.hints_enabled is False
    assert saved.playtime_minutes == 30
    assert saved.meme_mode is True
    assert saved.gpu_temp_limit_c == 70


def test_autostart_failure_is_shown_in_german(
    app: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    shown: list[tuple[str, str]] = []
    monkeypatch.setattr(
        "peeky.dialogs.settings.QMessageBox.information",
        lambda _parent, title, text: shown.append((title, text)),
    )
    controller = FakeController()
    dialog = SettingsDialog(controller)
    dialog.hints.autostart.setChecked(True)

    def apply(settings: Settings) -> str:
        controller.applied.append(settings)
        controller.settings = settings.model_copy(update={"autostart": False})
        return "Autostart braucht die gebaute Peeky.exe."

    controller.apply = apply  # type: ignore[method-assign]
    dialog.apply_changes()
    assert shown == [("Autostart", "Autostart braucht die gebaute Peeky.exe.")]
    assert dialog.hints.autostart.isChecked() is False
    assert controller.settings.autostart is False


def test_first_run_then_ok_keeps_first_run_done(app: QApplication, tmp_path: Path) -> None:
    store = SettingsStore(tmp_path / "settings.json")
    controller = AppController(store, FakeOverlay())
    host = SettingsDialogHost(controller)
    open_first_run(controller, host)
    host.dialog.scale_spin.setValue(110)
    host.dialog.accept()
    saved = load_settings(store.path)
    assert saved.first_run_done is True
    assert saved.scale_percent == 110


class PreviewController(FakeController):
    def __init__(self, settings: Settings | None = None) -> None:
        super().__init__(settings)
        self.previews: list[Settings] = []

    def preview(self, settings: Settings) -> None:
        self.previews.append(settings)


def test_appearance_edit_previews_and_cancel_restores(app: QApplication) -> None:
    controller = PreviewController(LOADED)
    dialog = SettingsDialog(controller)
    dialog.show()
    assert dialog.tabs.tabText(1) == "Aussehen"
    dialog.appearance.radius_spin.setValue(3)
    shown = controller.previews[-1]
    assert shown.style.corner_radius_px == 3
    assert shown.theme_name == "Peeky (geändert)"
    assert shown.layout is LOADED.layout
    assert controller.applied == []
    dialog.buttons.button(Button.Cancel).click()
    assert controller.previews[-1] == LOADED
    assert controller.applied == []


def test_appearance_ok_saves_the_style(app: QApplication) -> None:
    controller = PreviewController(LOADED)
    dialog = SettingsDialog(controller)
    dialog.show()
    dialog.appearance.radius_spin.setValue(3)
    dialog.buttons.button(Button.Ok).click()
    saved = controller.applied[-1]
    assert saved.style.corner_radius_px == 3
    assert saved.pinned_process == LOADED.pinned_process


class ProfileController(PreviewController):
    """The overlay shows a game profile (layout "Benchmark") on top of the store."""

    def __init__(self, settings: Settings) -> None:
        super().__init__(settings)
        self.effective = settings.model_copy(update={"layout": Layout.BENCHMARK})

    def preview(self, settings: Settings) -> None:
        super().preview(settings)
        self.effective = settings


def test_close_without_preview_leaves_the_overlay_alone(app: QApplication) -> None:
    controller = ProfileController(LOADED)
    dialog = SettingsDialog(controller)
    dialog.show()
    dialog.buttons.button(Button.Cancel).click()
    assert controller.previews == []


def test_cancel_keeps_the_profile_and_restores_only_the_look(app: QApplication) -> None:
    controller = ProfileController(LOADED)
    dialog = SettingsDialog(controller)
    dialog.show()
    dialog.appearance.radius_spin.setValue(3)
    assert controller.previews[-1].layout is Layout.BENCHMARK
    dialog.buttons.button(Button.Cancel).click()
    restored = controller.previews[-1]
    assert restored.layout is Layout.BENCHMARK
    assert restored.style == LOADED.style
    assert restored.theme_name == LOADED.theme_name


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
    controller = ProfileController(LOADED)
    dialog = SettingsDialog(controller)
    dialog.show()
    dialog.opacity_spin.setValue(40)
    assert controller.previews[-1].opacity == 0.4
    assert controller.previews[-1].layout is Layout.BENCHMARK  # the profile stays
    dialog.layout_combo.setCurrentIndex(dialog.layout_combo.findData(Layout.FPS_ONLY))
    dialog.corner_combo.setCurrentIndex(dialog.corner_combo.findData(Corner.BOTTOM_LEFT))
    dialog.offset_spin.setValue(10)
    dialog.metric_boxes["vram"].setChecked(False)
    shown = controller.previews[-1]
    assert shown.layout is Layout.FPS_ONLY
    assert shown.corner is Corner.BOTTOM_LEFT
    assert shown.free_position is None
    assert shown.offset_px == 10
    assert shown.metrics.vram is False
    assert shown.opacity == 0.4
    assert controller.applied == []
    dialog.buttons.button(Button.Cancel).click()
    restored = controller.previews[-1]
    assert restored.layout is Layout.BENCHMARK
    assert restored.corner is LOADED.corner
    assert restored.free_position == LOADED.free_position
    assert restored.offset_px == LOADED.offset_px
    assert restored.opacity == LOADED.opacity
    assert restored.metrics == LOADED.metrics
    assert controller.applied == []


def test_cancel_after_general_preview_keeps_a_wheel_scale(app: QApplication) -> None:
    controller = ProfileController(LOADED)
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


def test_general_fields_reach_the_appearance_preview(app: QApplication) -> None:
    dialog = SettingsDialog(FakeController(LOADED))
    view = dialog.appearance.preview
    assert view.settings.layout is Layout.COMPACT
    assert view.settings.scale_percent == 125
    assert view.settings.opacity == 0.7
    dialog.layout_combo.setCurrentIndex(dialog.layout_combo.findData(Layout.STANDARD))
    dialog.scale_spin.setValue(175)
    dialog.opacity_spin.setValue(55)
    dialog.hints.gpu_temp.setValue(70)
    assert view.settings.layout is Layout.STANDARD
    assert view.settings.scale_percent == 175
    assert view.settings.opacity == 0.55
    assert view.settings.gpu_temp_limit_c == 70
    assert view.tile.m.width > 0


def test_cancel_keeps_a_profile_theme_on_the_overlay(app: QApplication) -> None:
    from peeky.settings import builtin_theme

    controller = ProfileController(LOADED)
    controller.effective = controller.effective.model_copy(
        update={"style": builtin_theme("Neon"), "theme_name": "Neon"}
    )
    dialog = SettingsDialog(controller)
    dialog.show()
    dialog.appearance.radius_spin.setValue(3)
    dialog.buttons.button(Button.Cancel).click()
    restored = controller.previews[-1]
    assert restored.style == builtin_theme("Neon")
    assert restored.theme_name == "Neon"


def test_dialog_hands_the_monitor_hz_to_the_threshold_hint(app: QApplication) -> None:
    from peeky.metrics import DisplayStatus
    from peeky.settings import OverlayStyle

    class HzController(FakeController):
        def display_status(self) -> DisplayStatus:
            return DisplayStatus(refresh_hz=144.0)

    style = OverlayStyle(fps_relative_to_hz=True, fps_bad=100)
    with_hz = SettingsDialog(HzController(Settings(style=style)))
    assert with_hz.appearance.fields.threshold_warning.isHidden()
    without = SettingsDialog(FakeController(Settings(style=style)))
    assert not without.appearance.fields.threshold_warning.isHidden()

"""The settings dialog (M4.6): a normal, non-modal Qt window in German.

``SettingsDialog`` shows the form; OK and "Übernehmen" pass the new settings to the
controller, "Abbrechen" changes nothing. ``SettingsDialogHost`` keeps a single dialog:
opening it again brings the existing one to the front, and a closed dialog shows the
current settings when it opens again. ``open_first_run`` opens it once on the first start.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Protocol

from loguru import logger
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractButton,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from peeky.dialogs.appearance import AppearancePage
from peeky.dialogs.appearance_form import (
    AppearanceForm,
    appearance_from_settings,
    settings_with_appearance,
)
from peeky.dialogs.hints import HintGroup
from peeky.dialogs.settings_form import (
    METRIC_LABELS,
    FormValues,
    form_from_settings,
    hotkey_hints,
    int_bounds,
    percent_bounds,
    settings_from_form,
)
from peeky.settings import CORNER_LABELS, LAYOUT_LABELS, Corner, Layout, Settings

TITLE = "Peeky – Einstellungen"


class SettingsController(Protocol):
    @property
    def settings(self) -> Settings: ...
    def apply(self, settings: Settings) -> str | None: ...

    def preview(self, settings: Settings) -> None:
        """Provisional overlay update. The dialog calls this only when it exists."""
        ...

    @property
    def effective(self) -> Settings:
        """What the overlay shows now (profile or preview). Optional, else ``settings``."""
        ...


class SettingsDialog(QDialog):
    def __init__(self, controller: SettingsController, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._controller = controller
        self._reset_position = False
        self.setWindowTitle(TITLE)
        # Closing the dialog only hides it; Peeky keeps running (quitOnLastWindowClosed off).
        self.setAttribute(Qt.WidgetAttribute.WA_QuitOnClose, False)

        layout = QVBoxLayout(self)
        self.tabs = QTabWidget()
        general = QWidget()
        general_layout = QVBoxLayout(general)
        general_layout.addWidget(self._build_metrics())
        general_layout.addWidget(self._build_overlay())
        general_layout.addWidget(self._build_process())
        self.hints = HintGroup()
        general_layout.addWidget(self.hints)
        general_layout.addWidget(self._build_hotkeys())
        self.tabs.addTab(general, "Allgemein")
        self.appearance = AppearancePage(on_change=self._preview_appearance)
        self.tabs.addTab(self.appearance, "Aussehen")
        layout.addWidget(self.tabs)

        self.buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
            | QDialogButtonBox.StandardButton.Apply
        )
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setText("OK")
        self.buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Abbrechen")
        self.buttons.button(QDialogButtonBox.StandardButton.Apply).setText("Übernehmen")
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        self.buttons.clicked.connect(self._on_button)
        layout.addWidget(self.buttons)

        self.load(controller.settings)

    # --- building ---------------------------------------------------------------------

    def _build_metrics(self) -> QGroupBox:
        box = QGroupBox("Kennzahlen")
        grid = QGridLayout(box)
        self.metric_boxes: dict[str, QCheckBox] = {}
        for index, (name, label) in enumerate(METRIC_LABELS.items()):
            check = QCheckBox(label)
            self.metric_boxes[name] = check
            grid.addWidget(check, index // 3, index % 3)
        hint = QLabel(
            "Die Häkchen wirken in den Layouts "
            f"„{LAYOUT_LABELS[Layout.STANDARD]}“ und „{LAYOUT_LABELS[Layout.BAR]}“."
        )
        hint.setWordWrap(True)
        grid.addWidget(hint, (len(METRIC_LABELS) + 2) // 3, 0, 1, 3)
        return box

    def _build_overlay(self) -> QGroupBox:
        box = QGroupBox("Overlay")
        form = QFormLayout(box)

        self.layout_combo = QComboBox()
        for value, label in LAYOUT_LABELS.items():
            self.layout_combo.addItem(label, value)
        form.addRow("Layout:", self.layout_combo)

        self.corner_combo = QComboBox()
        for value, label in CORNER_LABELS.items():
            self.corner_combo.addItem(label, value)
        self.reset_position_button = QPushButton("Position zurücksetzen")
        self.reset_position_button.setToolTip(
            "Verwirft die mit der Maus gezogene Position; das Overlay sitzt wieder in der Ecke."
        )
        self.reset_position_button.clicked.connect(self._on_reset_position)
        corner_row = QHBoxLayout()
        corner_row.addWidget(self.corner_combo, 1)
        corner_row.addWidget(self.reset_position_button)
        form.addRow("Ecke:", corner_row)
        self.position_label = QLabel()
        form.addRow("", self.position_label)

        self.offset_spin = _spin(*int_bounds("offset_px"), " px")
        form.addRow("Abstand zum Rand:", self.offset_spin)
        self.opacity_spin = _spin(*percent_bounds("opacity"), " %")
        form.addRow("Deckkraft:", self.opacity_spin)
        self.scale_spin = _spin(*int_bounds("scale_percent"), " %")
        form.addRow("Skalierung:", self.scale_spin)
        self.benchmark_spin = _spin(*int_bounds("benchmark_seconds"), " s")
        form.addRow("Benchmark-Dauer:", self.benchmark_spin)
        return box

    def _build_process(self) -> QGroupBox:
        box = QGroupBox("Spiel")
        form = QFormLayout(box)
        self.process_edit = QLineEdit()
        self.process_edit.setPlaceholderText("leer = automatisch (Vordergrund-Spiel)")
        self.process_edit.setToolTip(
            "Prozessname festnageln, z. B. „cs2.exe“. Leer lassen, dann folgt Peeky dem Spiel "
            "im Vordergrund."
        )
        self.process_edit.setClearButtonEnabled(True)
        form.addRow("Prozessname:", self.process_edit)
        return box

    def _build_hotkeys(self) -> QGroupBox:
        box = QGroupBox("Tastenkürzel")
        grid = QGridLayout(box)
        for row, (keys, description) in enumerate(hotkey_hints()):
            grid.addWidget(QLabel(keys), row, 0)
            grid.addWidget(QLabel(description), row, 1)
        grid.setColumnStretch(1, 1)
        return box

    # --- form <-> settings ------------------------------------------------------------

    def load(self, settings: Settings) -> None:
        """Show ``settings`` in the widgets and forget unsaved edits."""
        form = form_from_settings(settings)
        for name, check in self.metric_boxes.items():
            check.setChecked(form.metrics.get(name, True))
        self.layout_combo.setCurrentIndex(self.layout_combo.findData(form.layout))
        self.corner_combo.setCurrentIndex(self.corner_combo.findData(form.corner))
        self.offset_spin.setValue(form.offset_px)
        self.opacity_spin.setValue(form.opacity_percent)
        self.scale_spin.setValue(form.scale_percent)
        self.benchmark_spin.setValue(form.benchmark_seconds)
        self.process_edit.setText(form.pinned_process)
        self.hints.load(form)
        self.appearance.set_form(appearance_from_settings(settings))
        self._saved = settings
        self._previewed = False
        self._reset_position = False
        self._show_position(settings)

    def form_values(self) -> FormValues:
        return FormValues(
            metrics={name: check.isChecked() for name, check in self.metric_boxes.items()},
            layout=Layout(self.layout_combo.currentData()),
            corner=Corner(self.corner_combo.currentData()),
            offset_px=self.offset_spin.value(),
            opacity_percent=self.opacity_spin.value(),
            scale_percent=self.scale_spin.value(),
            pinned_process=self.process_edit.text(),
            benchmark_seconds=self.benchmark_spin.value(),
            reset_position=self._reset_position,
            **self.hints.values(),
        )

    def apply_changes(self) -> None:
        """Hand the form to the controller, merged into the settings current right now.

        Autostart can fail (the build is not ``Peeky.exe``, or ``schtasks`` refused).
        The controller leaves ``autostart`` unchanged then and returns the German text;
        the box is shown here so the controller stays free of Qt.
        """
        values = self.form_values()
        current = self._controller.settings
        if values.scale_percent == self._saved.scale_percent:
            # Untouched field: keep a scale set by Ctrl+wheel while the dialog was open.
            values = replace(values, scale_percent=current.scale_percent)
        settings = settings_from_form(values, current)
        settings = settings_with_appearance(settings, self.appearance.form())
        message = self._controller.apply(settings)
        self.load(self._controller.settings)
        if message:
            QMessageBox.information(self, "Autostart", message)

    # --- events -----------------------------------------------------------------------

    def accept(self) -> None:
        self.apply_changes()
        super().accept()

    def reject(self) -> None:
        """Cancel and the window close undo an appearance preview on the overlay.

        Only the look goes back to the last loaded settings. A game profile and a
        Ctrl+wheel scale on the overlay stay. Without a preview nothing is touched.
        """
        preview = getattr(self._controller, "preview", None)
        if preview is not None and self._previewed:
            saved = appearance_from_settings(self._saved)
            preview(settings_with_appearance(self._shown(), saved))
            self._previewed = False
        super().reject()

    def _shown(self) -> Settings:
        return getattr(self._controller, "effective", self._controller.settings)

    def _preview_appearance(self, form: AppearanceForm) -> None:
        preview = getattr(self._controller, "preview", None)
        if preview is None:
            return
        self._previewed = True
        preview(settings_with_appearance(self._shown(), form))

    def _on_button(self, button: QAbstractButton) -> None:
        if self.buttons.buttonRole(button) == QDialogButtonBox.ButtonRole.ApplyRole:
            self.apply_changes()

    def _on_reset_position(self) -> None:
        self._reset_position = True
        self.position_label.setText("Freie Position wird beim Übernehmen verworfen.")
        self.reset_position_button.setEnabled(False)

    def _show_position(self, settings: Settings) -> None:
        dragged = settings.free_position is not None
        self.position_label.setText(
            "Mit der Maus verschoben; eine andere Ecke setzt die Position zurück."
            if dragged
            else "Das Overlay sitzt in der gewählten Ecke."
        )
        self.reset_position_button.setEnabled(dragged)


class SettingsDialogHost:
    """Owns the one settings dialog; ``open`` is the controller's settings opener."""

    def __init__(self, controller: SettingsController) -> None:
        self._controller = controller
        self.dialog: SettingsDialog | None = None

    def open(self) -> SettingsDialog:
        if self.dialog is None:
            self.dialog = SettingsDialog(self._controller)
        elif not self.dialog.isVisible():
            self.dialog.load(self._controller.settings)  # show what changed meanwhile
        self.dialog.show()  # non-modal: the overlay keeps refreshing
        self.dialog.raise_()
        self.dialog.activateWindow()
        return self.dialog


def open_first_run(controller: SettingsController, host: SettingsDialogHost) -> bool:
    """On the first start open the dialog once and remember that, whatever the user clicks.

    Returns whether the dialog was opened.
    """
    if controller.settings.first_run_done:
        return False
    logger.info("First start: opening the settings dialog")
    controller.apply(controller.settings.model_copy(update={"first_run_done": True}))
    host.open()
    return True


def _spin(low: int, high: int, suffix: str) -> QSpinBox:
    spin = QSpinBox()
    spin.setRange(low, high)
    spin.setSuffix(suffix)
    return spin

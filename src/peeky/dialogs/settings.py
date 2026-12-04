"""The settings dialog (M4.6): a normal, non-modal Qt window in German.

``SettingsDialog`` shows the form; OK and "Übernehmen" pass the new settings to the
controller, "Abbrechen" changes nothing. ``SettingsDialogHost`` keeps a single dialog:
opening it again brings the existing one to the front, and a closed dialog shows the
current settings when it opens again.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Protocol

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractButton,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from peeky.dialogs.settings_form import (
    FormValues,
    form_from_settings,
    general_preview,
    hotkey_hints,
    int_bounds,
    percent_bounds,
    restore_general,
    settings_from_form,
)
from peeky.settings import CORNER_LABELS, LAYOUT_LABELS, Corner, Layout, Settings

TITLE = "Peeky – Einstellungen"


class SettingsController(Protocol):
    @property
    def settings(self) -> Settings: ...
    def apply(self, settings: Settings) -> None: ...

    def preview(self, settings: Settings) -> None:
        """Provisional overlay update. The dialog calls this only when it exists."""
        ...

    @property
    def effective(self) -> Settings:
        """What the overlay shows now (may be a preview). Optional, else ``settings``."""
        ...


class SettingsDialog(QDialog):
    def __init__(self, controller: SettingsController, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._controller = controller
        self._reset_position = False
        self._loading = True
        self._general_before: dict[str, object] = {}
        self._previewed = False
        self.setWindowTitle(TITLE)
        # Closing the dialog only hides it; Peeky keeps running (quitOnLastWindowClosed off).
        self.setAttribute(Qt.WidgetAttribute.WA_QuitOnClose, False)

        layout = QVBoxLayout(self)
        layout.addWidget(self._build_overlay())
        layout.addWidget(self._build_hotkeys())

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

        self._connect_live_fields()
        self.load(controller.settings)

    # --- building ---------------------------------------------------------------------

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

        self.opacity_spin = _spin(*percent_bounds("opacity"), " %")
        form.addRow("Deckkraft:", self.opacity_spin)
        self.scale_spin = _spin(*int_bounds("scale_percent"), " %")
        form.addRow("Skalierung:", self.scale_spin)
        return box

    def _build_hotkeys(self) -> QGroupBox:
        box = QGroupBox("Tastenkürzel")
        grid = QGridLayout(box)
        for row, (keys, description) in enumerate(hotkey_hints()):
            grid.addWidget(QLabel(keys), row, 0)
            grid.addWidget(QLabel(description), row, 1)
        grid.setColumnStretch(1, 1)
        return box

    def _connect_live_fields(self) -> None:
        """Overlay fields are shown on the overlay at once, before OK."""
        self.layout_combo.currentIndexChanged.connect(self._on_general_changed)
        self.corner_combo.currentIndexChanged.connect(self._on_general_changed)
        for spin in (self.opacity_spin, self.scale_spin):
            spin.valueChanged.connect(self._on_general_changed)

    # --- form <-> settings ------------------------------------------------------------

    def load(self, settings: Settings) -> None:
        """Show ``settings`` in the widgets and forget unsaved edits."""
        self._loading = True
        form = form_from_settings(settings)
        self.layout_combo.setCurrentIndex(self.layout_combo.findData(form.layout))
        self.corner_combo.setCurrentIndex(self.corner_combo.findData(form.corner))
        self.opacity_spin.setValue(form.opacity_percent)
        self.scale_spin.setValue(form.scale_percent)
        self._saved = settings
        self._previewed = False
        self._general_before = {}
        self._reset_position = False
        self._show_position(settings)
        self._loading = False

    def form_values(self) -> FormValues:
        return FormValues(
            layout=Layout(self.layout_combo.currentData()),
            corner=Corner(self.corner_combo.currentData()),
            opacity_percent=self.opacity_spin.value(),
            scale_percent=self.scale_spin.value(),
            reset_position=self._reset_position,
        )

    def apply_changes(self) -> None:
        """Hand the form to the controller, merged into the settings current right now."""
        values = self.form_values()
        current = self._controller.settings
        if values.scale_percent == self._saved.scale_percent:
            # Untouched field: keep a scale set by Ctrl+wheel while the dialog was open.
            values = replace(values, scale_percent=current.scale_percent)
        self._controller.apply(settings_from_form(values, current))
        self.load(self._controller.settings)

    # --- events -----------------------------------------------------------------------

    def accept(self) -> None:
        self.apply_changes()
        super().accept()

    def reject(self) -> None:
        """Cancel and the window close undo a preview on the overlay.

        Previewed fields get the value the overlay had before they were edited, so a
        Ctrl+wheel scale stays. Without a preview nothing is touched.
        """
        preview = getattr(self._controller, "preview", None)
        if preview is not None and self._previewed:
            preview(restore_general(self._shown(), self._general_before))
            self._previewed = False
            self._general_before = {}
        super().reject()

    def _shown(self) -> Settings:
        return getattr(self._controller, "effective", self._controller.settings)

    def _provisional(self) -> tuple[Settings, dict[str, object]]:
        """What the overlay should show now, and the general values to restore."""
        return general_preview(self._shown(), self._saved, self.form_values(), self._general_before)

    def _send_preview(self) -> None:
        preview = getattr(self._controller, "preview", None)
        if preview is None:
            return
        settings, self._general_before = self._provisional()
        self._previewed = True
        preview(settings)

    def _on_general_changed(self, *_args: object) -> None:
        if self._loading:
            return
        self._send_preview()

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


def _spin(low: int, high: int, suffix: str) -> QSpinBox:
    spin = QSpinBox()
    spin.setRange(low, high)
    spin.setSuffix(suffix)
    return spin

"""Hint switches in the settings dialog (M7). Qt widgets only; values live in the form."""

from __future__ import annotations

from PySide6.QtWidgets import QCheckBox, QFormLayout, QGroupBox, QSpinBox

from peeky.dialogs.settings_form import FormValues, int_bounds


class HintGroup(QGroupBox):
    """Master switch, the four kinds, both temperature limits, meme mode, playtime, autostart."""

    def __init__(self) -> None:
        super().__init__("Hinweise")
        form = QFormLayout(self)

        self.master = QCheckBox("Hinweise anzeigen")
        self.low = QCheckBox("1%-Low")
        self.temp = QCheckBox("Temperatur")
        self.throttle = QCheckBox("Throttling")
        self.playtime = QCheckBox("Spielzeit-Erinnerung")
        self.meme = QCheckBox("Meme-Modus")
        self.autostart = QCheckBox("Mit Windows starten")
        self.autostart.setToolTip(
            "Legt eine Aufgabe an, die die gebaute Peeky.exe bei der Anmeldung startet."
        )

        self.gpu_temp = _spin(*int_bounds("gpu_temp_limit_c"), " °C")
        self.cpu_temp = _spin(*int_bounds("cpu_temp_limit_c"), " °C")
        self.minutes = _spin(*int_bounds("playtime_minutes"), " min")

        form.addRow(self.master)
        form.addRow(self.low)
        form.addRow(self.temp)
        form.addRow("GPU-Grenze:", self.gpu_temp)
        form.addRow("CPU-Grenze:", self.cpu_temp)
        form.addRow(self.throttle)
        form.addRow(self.playtime)
        form.addRow("Spielzeit:", self.minutes)
        form.addRow(self.meme)
        form.addRow(self.autostart)

    def load(self, form: FormValues) -> None:
        self.master.setChecked(form.hints_enabled)
        self.low.setChecked(form.hint_low)
        self.temp.setChecked(form.hint_temp)
        self.throttle.setChecked(form.hint_throttle)
        self.playtime.setChecked(form.hint_playtime)
        self.meme.setChecked(form.meme_mode)
        self.autostart.setChecked(form.autostart)
        self.gpu_temp.setValue(form.gpu_temp_limit_c)
        self.cpu_temp.setValue(form.cpu_temp_limit_c)
        self.minutes.setValue(form.playtime_minutes)

    def values(self) -> dict[str, object]:
        return {
            "hints_enabled": self.master.isChecked(),
            "hint_low": self.low.isChecked(),
            "hint_temp": self.temp.isChecked(),
            "hint_throttle": self.throttle.isChecked(),
            "hint_playtime": self.playtime.isChecked(),
            "meme_mode": self.meme.isChecked(),
            "autostart": self.autostart.isChecked(),
            "gpu_temp_limit_c": self.gpu_temp.value(),
            "cpu_temp_limit_c": self.cpu_temp.value(),
            "playtime_minutes": self.minutes.value(),
        }


def _spin(low: int, high: int, suffix: str) -> QSpinBox:
    spin = QSpinBox()
    spin.setRange(low, high)
    spin.setSuffix(suffix)
    return spin

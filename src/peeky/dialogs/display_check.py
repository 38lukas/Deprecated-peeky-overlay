"""Dialog "Anzeige-Check" (M9.5): is the overlay visible, does the measurement fit.

Non-modal, one instance (``DisplayCheckHost``). While visible a ``QTimer`` refreshes the
rows once per second from the ``DisplayActions`` (the ``AppController``); hidden, the
timer stops. The rows come from ``display_check_data.check_rows`` (pure).

Buttons: "Randlos machen" and "Zurücksetzen" change only the target window's style
(M9.2). "Alles Fixbare fixen" makes the window borderless when that is possible and
lists what only the user can change (VSync, exclusive fullscreen). The checkbox
"Randlos automatisch für dieses Spiel" sets the profile switch (M7.3).
"""

from __future__ import annotations

from typing import Protocol

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QHideEvent, QShowEvent
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from peeky.dialogs.display_check_data import (
    CheckLevel,
    CheckRow,
    DisplayFacts,
    can_fix_borderless,
    check_rows,
    fix_advice,
)
from peeky.metrics import DisplayStatus

TITLE = "Anzeige-Check"
REFRESH_MS = 1000
NOTHING_TO_FIX = "Nichts zu fixen."

_LEVEL_COLORS = {
    CheckLevel.OK: "#3ba776",
    CheckLevel.WARN: "#d9a400",
    CheckLevel.UNKNOWN: "#8a8f98",
}


class DisplayActions(Protocol):
    def display_status(self) -> DisplayStatus: ...
    def target_windowed(self) -> bool | None: ...
    def borderless_applied(self) -> bool: ...
    def auto_borderless(self) -> bool: ...
    def set_auto_borderless(self, enabled: bool) -> bool: ...
    def make_borderless(self) -> str: ...
    def restore_window(self) -> str: ...


def facts_from(actions: DisplayActions) -> DisplayFacts:
    return DisplayFacts(
        status=actions.display_status(),
        windowed=actions.target_windowed(),
        borderless_by_peeky=actions.borderless_applied(),
        auto_borderless=actions.auto_borderless(),
    )


class DisplayCheckDialog(QDialog):
    def __init__(self, actions: DisplayActions, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._actions = actions
        self.setWindowTitle(TITLE)
        self.setModal(False)

        self._grid = QGridLayout()
        self._dots: list[QLabel] = []
        self._labels: list[QLabel] = []
        self._texts: list[QLabel] = []

        self.borderless_button = QPushButton("Randlos machen")
        self.borderless_button.clicked.connect(self.make_borderless)
        self.restore_button = QPushButton("Zurücksetzen")
        self.restore_button.clicked.connect(self.restore_window)
        self.fix_button = QPushButton("Alles Fixbare fixen")
        self.fix_button.clicked.connect(self.fix_all)
        self.auto_check = QCheckBox("Randlos automatisch für dieses Spiel")
        self.auto_check.setToolTip(
            "Speichert im Spielprofil: das Fenster wird beim Spielwechsel randlos, "
            "wenn es im Fenstermodus läuft."
        )
        self.auto_check.clicked.connect(self._auto_clicked)
        self.result_label = QLabel()
        self.result_label.setWordWrap(True)
        self.result_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)

        buttons = QHBoxLayout()
        buttons.addWidget(self.borderless_button)
        buttons.addWidget(self.restore_button)
        buttons.addWidget(self.fix_button)
        close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        close.rejected.connect(self.close)

        layout = QVBoxLayout(self)
        layout.addLayout(self._grid)
        layout.addWidget(self.auto_check)
        layout.addLayout(buttons)
        layout.addWidget(self.result_label)
        layout.addWidget(close)

        self._timer = QTimer(self)
        self._timer.setInterval(REFRESH_MS)
        self._timer.timeout.connect(self.reload)
        self.rows: list[CheckRow] = []
        self.reload()

    @property
    def timer(self) -> QTimer:
        return self._timer

    def reload(self) -> None:
        """Read the current facts and show them."""
        facts = facts_from(self._actions)
        self.rows = check_rows(facts)
        self._show_rows(self.rows)
        has_target = facts.status.target is not None
        self.borderless_button.setEnabled(can_fix_borderless(facts))
        self.restore_button.setEnabled(facts.borderless_by_peeky)
        self.auto_check.setEnabled(has_target)
        self.auto_check.setChecked(facts.auto_borderless)

    def _show_rows(self, rows: list[CheckRow]) -> None:
        while len(self._texts) < len(rows):
            index = len(self._texts)
            dot, label, text = QLabel("●"), QLabel(), QLabel()
            text.setWordWrap(True)
            text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            self._grid.addWidget(dot, index, 0)
            self._grid.addWidget(label, index, 1)
            self._grid.addWidget(text, index, 2)
            self._dots.append(dot)
            self._labels.append(label)
            self._texts.append(text)
        for row, dot, label, text in zip(rows, self._dots, self._labels, self._texts, strict=False):
            dot.setStyleSheet(f"color: {_LEVEL_COLORS[row.level]};")
            dot.setToolTip(row.level.value)
            label.setText(f"{row.label}:")
            text.setText(row.text)
        self._grid.setColumnStretch(2, 1)

    def make_borderless(self) -> str:
        message = self._actions.make_borderless()
        self._finish(message)
        return message

    def restore_window(self) -> str:
        message = self._actions.restore_window()
        self._finish(message)
        return message

    def fix_all(self) -> str:
        """Borderless when possible, then what only the user can change."""
        facts = facts_from(self._actions)
        lines: list[str] = []
        if can_fix_borderless(facts):
            lines.append(self._actions.make_borderless())
        lines.extend(fix_advice(facts))
        message = "\n".join(lines) if lines else NOTHING_TO_FIX
        self._finish(message)
        return message

    def _auto_clicked(self, checked: bool) -> None:
        self._actions.set_auto_borderless(checked)
        self.reload()

    def _finish(self, message: str) -> None:
        self.result_label.setText(message)
        self.reload()

    def showEvent(self, event: QShowEvent) -> None:
        self.reload()
        self._timer.start()
        super().showEvent(event)

    def hideEvent(self, event: QHideEvent) -> None:
        self._timer.stop()
        super().hideEvent(event)


class DisplayCheckHost:
    """Owns the one display check dialog; ``open`` is the controller's opener."""

    def __init__(self, actions: DisplayActions) -> None:
        self._actions = actions
        self.dialog: DisplayCheckDialog | None = None

    def open(self) -> DisplayCheckDialog:
        if self.dialog is None:
            self.dialog = DisplayCheckDialog(self._actions)
        self.dialog.show()
        self.dialog.raise_()
        self.dialog.activateWindow()
        return self.dialog

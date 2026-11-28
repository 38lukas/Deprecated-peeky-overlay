"""Sessions dialog (M5.5): list, frametime graph, note, delete, findings, CSV.

A normal non-modal window. ``SessionsDialogHost`` keeps a single instance;
opening it again raises that window and reloads the list. The table texts come
only from ``session_line``. One selected session shows its graph, findings and
note; two show a side-by-side comparison.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from loguru import logger
from PySide6.QtCore import QItemSelectionModel, Qt
from PySide6.QtGui import QShowEvent
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from peeky.dialogs.session_data import (
    SessionLine,
    condense_frames,
    csv_file_name,
    findings_text,
    series_title,
    session_line,
)
from peeky.dialogs.session_graph import SessionGraph
from peeky.metrics import FrameSample, SensorSnapshot, Summary, findings, summarize
from peeky.recording.database import FrameRow, SessionDatabase, SessionRecord
from peeky.recording.export import export_session_csv
from peeky.recording.samples import duration_s, frame_sample, sensor_snapshot

TITLE = "Peeky – Sessions"
EMPTY_TEXT = "Noch keine Sessions."
SELECT_TEXT = "Session auswählen."
TOO_MANY_TEXT = "Bitte höchstens zwei Sessions auswählen."
COLUMNS = ("Spiel", "Art", "Datum", "Dauer", "FPS", "1%-Low")

_SELECT_ROW = QItemSelectionModel.SelectionFlag.Select | QItemSelectionModel.SelectionFlag.Rows


@dataclass(frozen=True, slots=True)
class _SessionView:
    record: SessionRecord
    summary: Summary
    frames: tuple[FrameRow, ...]
    samples: tuple[FrameSample, ...]
    sensors: tuple[SensorSnapshot, ...]


class SessionsDialog(QDialog):
    def __init__(self, database: SessionDatabase, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._database = database
        self._views: dict[int, _SessionView] = {}
        self.setWindowTitle(TITLE)
        # Closing the dialog only hides it; Peeky keeps running (quitOnLastWindowClosed off).
        self.setAttribute(Qt.WidgetAttribute.WA_QuitOnClose, False)
        self.resize(780, 640)
        self.setMinimumSize(640, 480)

        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels(list(COLUMNS))
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSortingEnabled(False)  # list_sessions is already newest first
        self.table.verticalHeader().setVisible(False)
        self.table.setMinimumHeight(140)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for column in range(1, len(COLUMNS)):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)
        header.setHighlightSections(False)
        self.table.itemSelectionChanged.connect(self._apply_selection)

        self.empty_hint = QLabel(EMPTY_TEXT)
        self.empty_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.hint_label = QLabel(SELECT_TEXT)
        self.hint_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.hint_label.setWordWrap(True)
        self.single_page, self.single_graph, self.single_findings = _graph_column()
        self.compare_page = QWidget()
        compare_row = QHBoxLayout(self.compare_page)
        compare_row.setContentsMargins(0, 0, 0, 0)
        left, graph_a, findings_a = _graph_column()
        right, graph_b, findings_b = _graph_column()
        compare_row.addWidget(left)
        compare_row.addWidget(right)
        self.compare_graphs = (graph_a, graph_b)
        self.compare_findings = (findings_a, findings_b)

        self.stack = QStackedWidget()
        self.stack.addWidget(self.hint_label)
        self.stack.addWidget(self.single_page)
        self.stack.addWidget(self.compare_page)
        self.stack.setMinimumHeight(200)

        self.note_edit = QLineEdit()
        self.note_edit.setPlaceholderText("Notiz")
        self.note_button = QPushButton("Notiz speichern")
        self.note_button.clicked.connect(self.save_note)
        self.delete_button = QPushButton("Löschen")
        self.delete_button.clicked.connect(self.delete_selected)
        self.csv_button = QPushButton("CSV exportieren…")
        self.csv_button.clicked.connect(self._export_csv)
        self.refresh_button = QPushButton("Aktualisieren")
        self.refresh_button.clicked.connect(self.reload)
        self.close_button = QPushButton("Schließen")
        self.close_button.clicked.connect(self.close)
        for button in (
            self.note_button,
            self.delete_button,
            self.csv_button,
            self.refresh_button,
            self.close_button,
        ):
            button.setAutoDefault(False)

        note_row = QHBoxLayout()
        note_row.addWidget(self.note_edit, 1)
        note_row.addWidget(self.note_button)
        buttons = QHBoxLayout()
        buttons.addWidget(self.delete_button)
        buttons.addWidget(self.csv_button)
        buttons.addStretch(1)
        buttons.addWidget(self.refresh_button)
        buttons.addWidget(self.close_button)

        layout = QVBoxLayout(self)
        layout.addWidget(self.table, 2)
        layout.addWidget(self.empty_hint)
        layout.addWidget(self.stack, 3)
        layout.addLayout(note_row)
        layout.addLayout(buttons)

        self.reload()

    def reload(self) -> None:
        """Read the database again. A session that is still selected stays selected."""
        keep = set(self._selected_ids())
        records = self._database.list_sessions()
        self._views = {record.id: self._load_view(record) for record in records}
        self._fill_table(records, keep)
        self.empty_hint.setVisible(not records)
        self._apply_selection()

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        self.reload()

    def save_note(self) -> None:
        """Store the note of the one selected session and keep that selection."""
        ids = self._selected_ids()
        if len(ids) != 1:
            return
        self._database.set_note(ids[0], self.note_edit.text())
        self.reload()

    def delete_selected(self) -> None:
        ids = self._selected_ids()
        if not ids or not self.confirm_delete(len(ids)):
            return
        for session_id in ids:
            self._database.delete_session(session_id)
        logger.info("Deleted {} session(s)", len(ids))
        self.reload()

    def confirm_delete(self, count: int) -> bool:
        """Ask before deleting. Tests replace this so no message box opens."""
        question = "Diese Session löschen?" if count == 1 else f"{count} Sessions löschen?"
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Question)
        box.setWindowTitle(TITLE)
        box.setText(question)
        yes = box.addButton("Ja", QMessageBox.ButtonRole.YesRole)
        no = box.addButton("Nein", QMessageBox.ButtonRole.NoRole)
        if isinstance(no, QPushButton):
            box.setDefaultButton(no)
        box.exec()
        return box.clickedButton() is yes

    def export_session(self, session_id: int, path: Path) -> int:
        """Write one session's frames and sensors as CSV. Return the data-row count."""
        frames = self._database.frames(session_id)
        sensors = self._database.sensors(session_id)
        count = export_session_csv(Path(path), frames, sensors)
        logger.info("Exported session {} ({} rows) to {}", session_id, count, path)
        return count

    def _export_csv(self) -> None:
        ids = self._selected_ids()
        if len(ids) != 1:
            return
        view = self._views.get(ids[0])
        if view is None:
            return
        chosen, _chosen_filter = QFileDialog.getSaveFileName(
            self,
            "CSV exportieren",
            csv_file_name(view.record),
            "CSV (*.csv)",
        )
        if not chosen:
            return
        self.export_session(ids[0], Path(chosen))

    def _load_view(self, record: SessionRecord) -> _SessionView:
        frames = tuple(self._database.frames(record.id))
        sensor_rows = self._database.sensors(record.id)
        samples = tuple(frame_sample(row) for row in frames)
        sensors = tuple(sensor_snapshot(row) for row in sensor_rows)
        summary = summarize(samples, sensors, duration_s=duration_s(record))
        return _SessionView(record, summary, frames, samples, sensors)

    def _fill_table(self, records: list[SessionRecord], keep: set[int]) -> None:
        table = self.table
        selection = table.selectionModel()
        table.setUpdatesEnabled(False)
        table.blockSignals(True)
        selection.blockSignals(True)
        try:
            table.setRowCount(len(records))
            for row, record in enumerate(records):
                line = session_line(record, self._views[record.id].summary)
                for column, text in enumerate(_cells(line)):
                    item = QTableWidgetItem(text)
                    item.setData(Qt.ItemDataRole.UserRole, line.session_id)
                    item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
                    table.setItem(row, column, item)
            table.clearSelection()
            first: int | None = None
            for row, record in enumerate(records):
                if record.id not in keep:
                    continue
                selection.select(table.model().index(row, 0), _SELECT_ROW)
                if first is None:
                    first = row
            if first is not None:
                table.setCurrentCell(first, 0)
        finally:
            selection.blockSignals(False)
            table.blockSignals(False)
            table.setUpdatesEnabled(True)

    def _apply_selection(self) -> None:
        views = self._selected_views()
        count = len(views)
        self.note_edit.setEnabled(count == 1)
        self.note_button.setEnabled(count == 1)
        self.csv_button.setEnabled(count == 1)
        self.delete_button.setEnabled(count >= 1)
        if count == 0:
            self.note_edit.clear()
            self.hint_label.setText(SELECT_TEXT)
            self.stack.setCurrentWidget(self.hint_label)
            return
        if count > 2:
            self.note_edit.clear()
            self.hint_label.setText(TOO_MANY_TEXT)
            self.stack.setCurrentWidget(self.hint_label)
            return
        if count == 1:
            view = views[0]
            self.note_edit.setText(view.record.note)
            self._show_graph(self.single_graph, self.single_findings, view, prefix_game=False)
            self.stack.setCurrentWidget(self.single_page)
            return
        self.note_edit.clear()
        for graph, label, view in zip(
            self.compare_graphs, self.compare_findings, views, strict=True
        ):
            self._show_graph(graph, label, view, prefix_game=True)
        self.stack.setCurrentWidget(self.compare_page)

    def _show_graph(
        self,
        graph: SessionGraph,
        label: QLabel,
        view: _SessionView,
        *,
        prefix_game: bool,
    ) -> None:
        line = session_line(view.record, view.summary)
        graph.set_series(series_title(line), condense_frames(view.frames))
        label.setText(
            findings_text(
                view.record.process_name,
                findings(view.samples, view.sensors),
                prefix_game=prefix_game,
            )
        )

    def _selected_ids(self) -> list[int]:
        rows = sorted({index.row() for index in self.table.selectedIndexes()})
        ids: list[int] = []
        for row in rows:
            item = self.table.item(row, 0)
            if item is None:
                continue
            ids.append(int(item.data(Qt.ItemDataRole.UserRole)))
        return ids

    def _selected_views(self) -> list[_SessionView]:
        views: list[_SessionView] = []
        for session_id in self._selected_ids():
            view = self._views.get(session_id)
            if view is not None:
                views.append(view)
        return views


class SessionsDialogHost:
    """Owns the one sessions dialog; ``open`` is the controller's sessions opener."""

    def __init__(self, database: SessionDatabase) -> None:
        self._database = database
        self.dialog: SessionsDialog | None = None

    def open(self) -> SessionsDialog:
        if self.dialog is None:
            self.dialog = SessionsDialog(self._database)
        elif self.dialog.isVisible():
            self.dialog.reload()
        self.dialog.show()  # non-modal; showEvent reloads when it was hidden
        self.dialog.raise_()
        self.dialog.activateWindow()
        return self.dialog


def _graph_column() -> tuple[QWidget, SessionGraph, QLabel]:
    column = QWidget()
    layout = QVBoxLayout(column)
    layout.setContentsMargins(0, 0, 0, 0)
    graph = SessionGraph()
    label = QLabel()
    label.setWordWrap(True)
    label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
    label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    layout.addWidget(graph, 1)
    layout.addWidget(label)
    return column, graph, label


def _cells(line: SessionLine) -> tuple[str, str, str, str, str, str]:
    return (line.game, line.kind, line.when, line.duration, line.fps, line.low)

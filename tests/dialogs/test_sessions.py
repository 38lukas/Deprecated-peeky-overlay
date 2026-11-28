"""Sessions dialog (M5.5) against a temporary database. Offscreen Qt, no pixels."""

import csv
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QItemSelectionModel, Qt
from PySide6.QtWidgets import QApplication

from peeky.dialogs import SessionsDialog, SessionsDialogHost
from peeky.dialogs.sessions import TITLE
from peeky.metrics import summarize
from peeky.overlay.text import fmt_fps
from peeky.recording import CSV_HEADER, FrameRow, SensorRow, SessionDatabase, SessionKind
from peeky.recording.samples import duration_s, frame_sample, sensor_snapshot

EARLY = datetime(2026, 11, 27, 8, 0, tzinfo=UTC)
LATE = datetime(2026, 11, 28, 18, 0, tzinfo=UTC)


@pytest.fixture(scope="module")
def app() -> QApplication:
    return QApplication.instance() or QApplication([])


def _seed(database: SessionDatabase) -> tuple[int, int]:
    old_id = database.create_session("old.exe", SessionKind.RECORDING, EARLY)
    database.finish_session(old_id, EARLY + timedelta(minutes=5))
    new_id = database.create_session("new.exe", SessionKind.BENCHMARK, LATE)
    database.add_samples(
        new_id,
        [FrameRow(index * 10, 10.0) for index in range(100)],
        SensorRow(0, gpu_temp_c=60.0),
    )
    database.finish_session(new_id, LATE + timedelta(seconds=1))
    database.set_note(new_id, "erste")
    return new_id, old_id


def _select_rows(dialog: SessionsDialog, *rows: int) -> None:
    dialog.table.clearSelection()
    flags = QItemSelectionModel.SelectionFlag.Select | QItemSelectionModel.SelectionFlag.Rows
    model = dialog.table.model()
    for row in rows:
        dialog.table.selectionModel().select(model.index(row, 0), flags)


def _selected_ids(dialog: SessionsDialog) -> set[int]:
    rows = {index.row() for index in dialog.table.selectedIndexes()}
    return {
        int(dialog.table.item(row, 0).data(Qt.ItemDataRole.UserRole))
        for row in rows
        if dialog.table.item(row, 0) is not None
    }


def test_table_lists_newest_first_with_summarized_fps(app: QApplication, tmp_path: Path) -> None:
    with SessionDatabase(tmp_path / "sessions.db") as database:
        new_id, _old_id = _seed(database)
        dialog = SessionsDialog(database)
        assert dialog.windowTitle() == TITLE == "Peeky – Sessions"
        assert dialog.testAttribute(Qt.WidgetAttribute.WA_QuitOnClose) is False
        assert [dialog.table.horizontalHeaderItem(i).text() for i in range(6)] == [
            "Spiel",
            "Art",
            "Datum",
            "Dauer",
            "FPS",
            "1%-Low",
        ]
        assert dialog.table.rowCount() == 2
        assert dialog.table.item(0, 0).text() == "new.exe"
        assert dialog.table.item(0, 1).text() == "Benchmark"
        assert dialog.table.item(1, 0).text() == "old.exe"
        assert dialog.table.item(1, 1).text() == "Aufnahme"
        record = database.get_session(new_id)
        assert record is not None
        summary = summarize(
            [frame_sample(row) for row in database.frames(new_id)],
            [sensor_snapshot(row) for row in database.sensors(new_id)],
            duration_s=duration_s(record),
        )
        assert dialog.table.item(0, 4).text() == fmt_fps(summary.avg_fps) == "100"
        dialog.close()


def test_save_note_keeps_the_selection(app: QApplication, tmp_path: Path) -> None:
    with SessionDatabase(tmp_path / "sessions.db") as database:
        new_id, _old_id = _seed(database)
        dialog = SessionsDialog(database)
        dialog.table.selectRow(0)
        assert dialog.note_edit.isEnabled()
        assert dialog.note_button.isEnabled()
        assert dialog.csv_button.isEnabled()
        assert dialog.note_edit.text() == "erste"
        assert dialog.single_findings.text() == "Keine Auffälligkeiten."
        dialog.note_edit.setText("danach")
        dialog.note_button.click()
        stored = database.get_session(new_id)
        assert stored is not None
        assert stored.note == "danach"
        assert _selected_ids(dialog) == {new_id}
        assert dialog.note_edit.text() == "danach"
        dialog.close()


def test_confirm_delete_removes_the_session(app: QApplication, tmp_path: Path) -> None:
    with SessionDatabase(tmp_path / "sessions.db") as database:
        new_id, old_id = _seed(database)
        dialog = SessionsDialog(database)
        dialog.table.selectRow(0)
        dialog.confirm_delete = lambda count: True
        dialog.delete_button.click()
        assert database.get_session(new_id) is None
        assert database.get_session(old_id) is not None
        assert dialog.table.rowCount() == 1
        assert dialog.table.item(0, 0).text() == "old.exe"
        dialog.close()


def test_confirm_delete_false_deletes_nothing(app: QApplication, tmp_path: Path) -> None:
    with SessionDatabase(tmp_path / "sessions.db") as database:
        new_id, _old_id = _seed(database)
        dialog = SessionsDialog(database)
        dialog.table.selectRow(0)
        seen: list[int] = []

        def deny(count: int) -> bool:
            seen.append(count)
            return False

        dialog.confirm_delete = deny
        dialog.delete_button.click()
        assert seen == [1]
        assert database.get_session(new_id) is not None
        assert dialog.table.rowCount() == 2
        dialog.close()


def test_export_session_writes_header_and_one_row_per_sample(
    app: QApplication, tmp_path: Path
) -> None:
    with SessionDatabase(tmp_path / "sessions.db") as database:
        new_id, _old_id = _seed(database)
        dialog = SessionsDialog(database)
        path = tmp_path / "out.csv"
        written = dialog.export_session(new_id, path)
        with path.open(encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.reader(handle))
        assert tuple(rows[0]) == CSV_HEADER
        expected = len(database.frames(new_id)) + len(database.sensors(new_id))
        assert len(rows) - 1 == expected
        assert written == expected
        dialog.close()


def test_two_sessions_show_two_graphs_and_disable_the_note(
    app: QApplication, tmp_path: Path
) -> None:
    with SessionDatabase(tmp_path / "sessions.db") as database:
        _seed(database)
        dialog = SessionsDialog(database)
        dialog.show()
        _select_rows(dialog, 0, 1)
        app.processEvents()
        assert dialog.stack.currentWidget() is dialog.compare_page
        assert dialog.compare_graphs[0].isVisible()
        assert dialog.compare_graphs[1].isVisible()
        assert dialog.compare_graphs[0].series_title == (
            f"new.exe · {LATE.astimezone().strftime('%d.%m.%Y %H:%M')}"
        )
        assert dialog.compare_graphs[1].series_title.startswith("old.exe · ")
        assert dialog.compare_findings[0].text().splitlines()[0] == "new.exe"
        assert dialog.compare_findings[1].text().splitlines()[0] == "old.exe"
        assert not dialog.note_button.isEnabled()
        assert not dialog.note_edit.isEnabled()
        assert not dialog.csv_button.isEnabled()
        assert dialog.delete_button.isEnabled()
        dialog.compare_graphs[0].grab()
        dialog.close()


def test_empty_database_shows_the_hint(app: QApplication, tmp_path: Path) -> None:
    with SessionDatabase(tmp_path / "sessions.db") as database:
        dialog = SessionsDialog(database)
        dialog.show()
        assert dialog.table.rowCount() == 0
        assert dialog.empty_hint.text() == "Noch keine Sessions."
        assert dialog.empty_hint.isVisible()
        assert dialog.hint_label.text() == "Session auswählen."
        dialog.close()


def test_host_open_twice_returns_the_same_dialog(app: QApplication, tmp_path: Path) -> None:
    with SessionDatabase(tmp_path / "sessions.db") as database:
        host = SessionsDialogHost(database)
        first = host.open()
        second = host.open()
        assert first is second
        assert first.isVisible()
        first.close()

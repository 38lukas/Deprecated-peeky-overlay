"""Appearance tab (M8.7): theme, style groups and a live tile preview.

Edits call ``on_change`` with the new :class:`AppearanceForm`. The dialog turns
that into a provisional overlay update. This page does not save settings.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from peeky.dialogs.appearance_fields import StyleFields
from peeky.dialogs.appearance_form import (
    AppearanceForm,
    appearance_from_settings,
    reset_all,
    reset_group,
    with_style_edit,
    with_theme,
)
from peeky.dialogs.preview import PreviewPane
from peeky.overlay.contrast import with_outline
from peeky.settings import (
    OverlayStyle,
    Settings,
    ThemeError,
    builtin_theme,
    builtin_themes,
    export_theme,
    import_theme,
    list_user_themes,
    sanitize_theme_filename,
    save_user_theme,
    themes_dir,
)

_CHANGED = " (geändert)"


class _FormScroll(QScrollArea):
    """Keeps the settings dialog from growing to the full form height."""

    def sizeHint(self) -> QSize:
        return QSize(460, 520)


class AppearancePage(QWidget):
    """Left: the style form. Right: the preview. ``themes_directory`` replaces the app folder."""

    def __init__(
        self,
        themes_directory: Path | None = None,
        on_change: Callable[[AppearanceForm], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._themes_directory = themes_directory
        self._on_change = on_change
        self._form = appearance_from_settings(Settings())
        self._imported: list[tuple[str, OverlayStyle]] = []
        self._user_themes: tuple[tuple[str, OverlayStyle], ...] = ()
        self._combo_styles: list[tuple[str, OverlayStyle]] = []
        self._favorite_boxes: dict[str, QCheckBox] = {}
        self._renamed: tuple[int, str] | None = None
        self._loading = True
        self._build()
        self.set_form(self._form)

    def form(self) -> AppearanceForm:
        return self._form

    def set_form(self, form: AppearanceForm) -> None:
        """Show ``form`` without telling ``on_change``."""
        self._loading = True
        self._form = form
        self.fields.load(form.style)
        self._show_theme_name(form.theme_name)
        self._sync_favorite_checks()
        self.preview.set_style(form.style)
        self._loading = False

    def _build(self) -> None:
        row = QHBoxLayout(self)
        scroll = _FormScroll()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        column = QVBoxLayout(inner)
        column.addWidget(self._build_theme())
        self.fields = StyleFields()
        self.fields.edited.connect(self._on_edited)
        self.fields.reset_requested.connect(self._on_reset)
        self.fields.outline_button.clicked.connect(self._on_outline)
        column.addWidget(self.fields)
        self.reset_all_button = QPushButton("Alles auf Theme zurücksetzen")
        self.reset_all_button.setAutoDefault(False)
        self.reset_all_button.clicked.connect(self._reset_all)
        column.addWidget(self.reset_all_button, alignment=Qt.AlignmentFlag.AlignLeft)
        column.addStretch(1)
        scroll.setWidget(inner)
        self.preview_pane = PreviewPane()
        self.preview = self.preview_pane.view
        self.preview_pane.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)
        row.addWidget(scroll, 1)
        row.addWidget(self.preview_pane)
        self.radius_spin = self.fields.ints["corner_radius_px"].spin
        self.order_list = self.fields.order_list
        self.up_button = self.fields.up_button
        self.down_button = self.fields.down_button
        self.outline_button = self.fields.outline_button
        self.readability_label = self.fields.readability
        self.font_warning = self.fields.font_warning
        self.tabular_warning = self.fields.tabular_warning

    def _build_theme(self) -> QWidget:
        box = QWidget()
        layout = QVBoxLayout(box)
        layout.setContentsMargins(0, 0, 0, 0)
        title = QLabel("Theme")
        title.setStyleSheet("font-weight: 600;")
        layout.addWidget(title)
        self.theme_combo = QComboBox()
        self.theme_combo.currentIndexChanged.connect(self._on_theme)
        layout.addWidget(self.theme_combo)
        buttons = QHBoxLayout()
        save = QPushButton("Als Theme speichern…")
        import_button = QPushButton("Importieren…")
        export_button = QPushButton("Exportieren…")
        for button, slot in (
            (save, self._save_theme),
            (import_button, self._import_theme),
            (export_button, self._export_theme),
        ):
            button.setAutoDefault(False)
            button.clicked.connect(slot)
            buttons.addWidget(button)
        layout.addLayout(buttons)
        layout.addWidget(QLabel("Favoriten"))
        self._favorites_host = QWidget()
        self._favorites_layout = QVBoxLayout(self._favorites_host)
        self._favorites_layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._favorites_host)
        self._reload_themes()
        return box

    def _directory(self) -> Path:
        if self._themes_directory is not None:
            return self._themes_directory
        return themes_dir()

    def _catalog(self) -> list[tuple[str, OverlayStyle]]:
        items = list(builtin_themes())
        items.extend(self._user_themes)
        names = {name for name, _style in items}
        for name, style in self._imported:
            if name not in names:
                items.append((name, style))
                names.add(name)
        return items

    def _reference(self) -> tuple[str, OverlayStyle]:
        """Builtin style, else the user theme still in memory, else Peeky."""
        base = self._form.theme_name.removesuffix(_CHANGED)
        try:
            return base, builtin_theme(base)
        except ThemeError:
            for name, style in self._catalog():
                if name == base:
                    return name, style
        return "Peeky", builtin_theme("Peeky")

    def _reload_themes(self) -> None:
        self._renamed = None
        self._user_themes = list_user_themes(self._directory())
        self._combo_styles = self._catalog()
        self.theme_combo.blockSignals(True)
        self.theme_combo.clear()
        for name, _style in self._combo_styles:
            self.theme_combo.addItem(name, name)
        self.theme_combo.blockSignals(False)
        self._show_theme_name(self._form.theme_name)
        self._rebuild_favorites()

    def _show_theme_name(self, theme_name: str) -> None:
        base = theme_name.removesuffix(_CHANGED)
        self.theme_combo.blockSignals(True)
        if self._renamed is not None:
            row, original = self._renamed
            if row < self.theme_combo.count():
                self.theme_combo.setItemText(row, original)
            self._renamed = None
        index = self.theme_combo.findData(base)
        if index < 0:
            self.theme_combo.insertItem(0, base, base)
            self._combo_styles.insert(0, (base, self._form.style))
            index = 0
        self.theme_combo.setCurrentIndex(index)
        if theme_name != base:
            self._renamed = (index, base)
            self.theme_combo.setItemText(index, theme_name)
        self.theme_combo.blockSignals(False)

    def _rebuild_favorites(self) -> None:
        while self._favorites_layout.count():
            item = self._favorites_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self._favorite_boxes = {}
        seen: set[str] = set()
        for name, _style in self._combo_styles:
            if name in seen:
                continue
            seen.add(name)
            box = QCheckBox(name)
            box.blockSignals(True)
            box.setChecked(name in self._form.favorite_themes)
            box.blockSignals(False)
            box.toggled.connect(self._on_favorite)
            self._favorites_layout.addWidget(box)
            self._favorite_boxes[name] = box

    def _sync_favorite_checks(self) -> None:
        chosen = set(self._form.favorite_themes)
        for name, box in self._favorite_boxes.items():
            box.blockSignals(True)
            box.setChecked(name in chosen)
            box.blockSignals(False)

    def _commit(self, form: AppearanceForm, *, refresh: bool) -> None:
        self._form = form
        if refresh:
            self._loading = True
            self.fields.load(form.style)
            self._loading = False
        else:
            self.fields.sync_warnings(form.style)
        self._show_theme_name(form.theme_name)
        self.preview.set_style(form.style)
        if self._on_change is not None and not self._loading:
            self._on_change(form)

    def _on_edited(self) -> None:
        if self._loading:
            return
        _name, theme = self._reference()
        style = self._form.style.model_copy(update=self.fields.values())
        self._commit(with_style_edit(self._form, style, theme), refresh=False)

    def _on_theme(self, index: int) -> None:
        if self._loading or not 0 <= index < len(self._combo_styles):
            return
        name, style = self._combo_styles[index]
        self._renamed = None
        self._commit(with_theme(self._form, name, style), refresh=True)

    def _on_reset(self, group: str) -> None:
        _name, theme = self._reference()
        style = reset_group(self._form.style, group, theme)
        self._commit(with_style_edit(self._form, style, theme), refresh=True)

    def _reset_all(self) -> None:
        name, theme = self._reference()
        self._commit(with_theme(self._form, name, reset_all(theme)), refresh=True)

    def _on_outline(self) -> None:
        _name, theme = self._reference()
        style = with_outline(self._form.style)
        self._commit(with_style_edit(self._form, style, theme), refresh=True)

    def _on_favorite(self, _checked: bool = False) -> None:
        if self._loading:
            return
        known = set(self._favorite_boxes)
        hidden = [name for name in self._form.favorite_themes if name not in known]
        visible = [name for name, box in self._favorite_boxes.items() if box.isChecked()]
        form = AppearanceForm(self._form.theme_name, self._form.style, tuple(hidden + visible))
        self._commit(form, refresh=False)

    def _save_theme(self) -> None:
        base = self._form.theme_name.removesuffix(_CHANGED)
        name, ok = QInputDialog.getText(self, "Theme speichern", "Name:", text=base)
        if not ok or not name.strip():
            return
        cleaned = name.strip()
        save_user_theme(self._directory(), cleaned, self._form.style)
        self._reload_themes()
        self._commit(with_theme(self._form, cleaned, self._form.style), refresh=True)

    def _import_theme(self) -> None:
        path, _selected = QFileDialog.getOpenFileName(
            self, "Theme importieren", str(self._directory()), "JSON (*.json)"
        )
        if not path:
            return
        try:
            name, style, repairs = import_theme(Path(path))
        except ThemeError as exc:
            QMessageBox.warning(self, "Theme", str(exc))
            return
        if repairs:
            QMessageBox.information(self, "Theme", "\n".join(repairs))
        self._imported.append((name, style))
        self._reload_themes()
        self._commit(with_theme(self._form, name, style), refresh=True)

    def _export_theme(self) -> None:
        base = self._form.theme_name.removesuffix(_CHANGED)
        suggested = self._directory() / f"{sanitize_theme_filename(base)}.json"
        path, _selected = QFileDialog.getSaveFileName(
            self, "Theme exportieren", str(suggested), "JSON (*.json)"
        )
        if not path:
            return
        target = Path(path)
        if target.suffix.lower() != ".json":
            target = target.with_suffix(".json")
        export_theme(target, base, self._form.style)

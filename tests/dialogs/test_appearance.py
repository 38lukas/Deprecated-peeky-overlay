"""Appearance page widgets (M8.7). Qt offscreen; APPDATA is isolated by conftest."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QApplication, QFormLayout, QLabel

from peeky.dialogs.appearance import AppearancePage
from peeky.dialogs.appearance_fields import StyleFields, has_tabular_digits
from peeky.dialogs.appearance_form import (
    POINT_FIELDS,
    AppearanceForm,
    appearance_from_settings,
    style_bounds,
)
from peeky.settings import Layout, OverlayStyle, Settings, TextEffect, WidthMode


@pytest.fixture(scope="module")
def app() -> QApplication:
    return QApplication.instance() or QApplication([])


def _page(style: OverlayStyle, changes: list[AppearanceForm] | None = None) -> AppearancePage:
    page = AppearancePage(on_change=None if changes is None else changes.append)
    page.set_form(appearance_from_settings(Settings(style=style)))
    return page


def test_half_point_sizes_survive_the_form(app: QApplication) -> None:
    style = OverlayStyle(process_pt=10.5, fps_pt=26.5, value_pt=11.5, label_pt=9.5)
    fields = StyleFields()
    fields.load(style)
    values = fields.values()
    for name in POINT_FIELDS:
        assert values[name] == getattr(style, name)
    widget = fields.points["value_pt"]
    low, high = style_bounds("value_pt")
    assert (widget.spin.minimum(), widget.spin.maximum()) == (low, high)
    assert widget.spin.singleStep() == 0.5
    widget.slider.setValue(widget.slider.value() + 1)
    assert fields.values()["value_pt"] == 12.0


def test_point_edit_reaches_the_form(app: QApplication) -> None:
    changes: list[AppearanceForm] = []
    page = _page(OverlayStyle(), changes)
    page.fields.points["label_pt"].spin.setValue(10.5)
    assert changes[-1].style.label_pt == 10.5
    assert page.form().style.label_pt == 10.5


def test_fields_without_effect_are_disabled(app: QApplication) -> None:
    fields = StyleFields()
    fields.load(OverlayStyle(width_mode=WidthMode.AUTO, text_effect=TextEffect.NONE, border_px=0))
    assert not fields.ints["width_px"].isEnabled()
    assert not fields.ints["outline_px"].isEnabled()
    assert not fields.ints["shadow_px"].isEnabled()
    assert not fields.colors["border"].isEnabled()
    fields.load(
        OverlayStyle(width_mode=WidthMode.FIXED, text_effect=TextEffect.OUTLINE, border_px=2)
    )
    assert fields.ints["width_px"].isEnabled()
    assert fields.ints["outline_px"].isEnabled()
    assert not fields.ints["shadow_px"].isEnabled()
    assert fields.colors["border"].isEnabled()


def test_editing_the_effect_enables_its_size(app: QApplication) -> None:
    page = _page(OverlayStyle(text_effect=TextEffect.NONE))
    shadow = page.fields.ints["shadow_px"]
    assert not shadow.isEnabled()
    page.fields.effect.setCurrentIndex(page.fields.effect.findData(TextEffect.SHADOW))
    assert shadow.isEnabled()


def _labels(fields: StyleFields) -> list[str]:
    texts: list[str] = []
    for form in fields.findChildren(QFormLayout):
        for row in range(form.rowCount()):
            item = form.itemAt(row, QFormLayout.ItemRole.LabelRole)
            if item is not None and isinstance(item.widget(), QLabel):
                texts.append(item.widget().text())
    return texts


def test_row_labels_are_unique_and_temperature_checks_are_named(app: QApplication) -> None:
    fields = StyleFields()
    labels = _labels(fields)
    assert len(labels) == len(set(labels))
    assert "Kachelbreite:" in labels
    assert "Feste Breite (px):" in labels
    assert fields.checks["temp_warn_enabled"].text() == "Temperatur gelb (GPU und CPU)"
    assert fields.checks["temp_bad_enabled"].text().startswith("Temperatur rot")


def test_threshold_conflict_is_shown_with_the_red_limit_from_hints(app: QApplication) -> None:
    page = _page(OverlayStyle(gpu_temp_warn_c=80))
    assert page.fields.threshold_warning.isHidden()
    page.set_context(Settings(gpu_temp_limit_c=75))
    assert not page.fields.threshold_warning.isHidden()
    assert "Gelb erscheint nie" in page.fields.threshold_warning.text()
    page.set_context(Settings())
    assert page.fields.threshold_warning.isHidden()
    page.fields.ints["fps_bad"].spin.setValue(70)
    assert "FPS: Gelb erscheint nie" in page.fields.threshold_warning.text()


def test_accent_note_follows_the_fps_thresholds(app: QApplication) -> None:
    page = _page(OverlayStyle())
    assert not page.fields.accent_note.isHidden()
    page.fields.checks["fps_bad_enabled"].setChecked(False)
    page.fields.checks["fps_warn_enabled"].setChecked(False)
    assert page.fields.accent_note.isHidden()


def test_tabular_hint_depends_on_the_font_digits(app: QApplication) -> None:
    fixed = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont).family()
    assert has_tabular_digits(fixed)
    fields = StyleFields()
    fields.load(OverlayStyle(font_family=fixed, tabular_figures=True))
    assert fields.tabular_warning.isHidden()


def test_tabular_hint_shows_for_proportional_digits(
    app: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    import peeky.dialogs.appearance_fields as module

    monkeypatch.setattr(module, "has_tabular_digits", lambda _family: False)
    fields = StyleFields()
    fields.load(OverlayStyle(tabular_figures=True))
    assert not fields.tabular_warning.isHidden()
    assert fields.tabular_warning.text() == "Schrift hat keine festen Ziffern"
    fields.load(OverlayStyle(tabular_figures=False))
    assert fields.tabular_warning.isHidden()


def test_set_context_reaches_the_preview(app: QApplication) -> None:
    page = _page(OverlayStyle())
    page.set_context(Settings(layout=Layout.COMPACT, scale_percent=150, opacity=0.5))
    assert page.preview.settings.layout is Layout.COMPACT
    assert page.preview.settings.scale_percent == 150
    assert page.preview.settings.opacity == 0.5


def test_width_fields_say_the_bar_is_always_automatic(app: QApplication) -> None:
    from peeky.dialogs.appearance_fields import BAR_WIDTH_HINT

    fields = StyleFields()
    assert "Leiste" in BAR_WIDTH_HINT
    assert fields.width_mode.toolTip() == BAR_WIDTH_HINT
    assert fields.ints["width_px"].toolTip() == BAR_WIDTH_HINT


def test_relative_fps_conflict_uses_the_monitor_hz(app: QApplication) -> None:
    style = OverlayStyle(fps_relative_to_hz=True, fps_bad=100)
    page = _page(style)
    page.set_context(Settings())  # no Hz known: 60 Hz, yellow from 57
    assert "FPS: Gelb erscheint nie" in page.fields.threshold_warning.text()
    page.set_context(Settings(), refresh_hz=144)  # yellow from 136,8
    assert page.fields.threshold_warning.isHidden()


def _themed_page(tmp_path, style: OverlayStyle) -> AppearancePage:
    page = AppearancePage(themes_directory=tmp_path)
    page.set_form(appearance_from_settings(Settings(style=style)))
    return page


def _type_name(monkeypatch: pytest.MonkeyPatch, name: str) -> None:
    monkeypatch.setattr(
        "peeky.dialogs.appearance.QInputDialog.getText", lambda *_a, **_k: (name, True)
    )


def _answer(monkeypatch: pytest.MonkeyPatch, button) -> list[str]:
    asked: list[str] = []

    def question(_parent, _title, text, *_args):
        asked.append(text)
        return button

    monkeypatch.setattr("peeky.dialogs.appearance.QMessageBox.question", question)
    return asked


def test_save_theme_with_a_taken_name_no_numbers_it(
    app: QApplication, monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    from PySide6.QtWidgets import QMessageBox

    from peeky.settings import find_theme, list_user_themes, save_user_theme

    save_user_theme(tmp_path, "Mein", OverlayStyle(text="#00FF00FF"))
    mine = OverlayStyle(text="#FF0000FF")
    page = _themed_page(tmp_path, mine)
    _type_name(monkeypatch, "Mein")
    asked = _answer(monkeypatch, QMessageBox.StandardButton.No)
    page._save_theme()
    assert asked
    assert page.form().theme_name == "Mein (2)"
    themes = list_user_themes(tmp_path)
    assert find_theme("Mein (2)", themes) == mine
    assert find_theme("Mein", themes) == OverlayStyle(text="#00FF00FF")
    assert page.theme_combo.currentText() == "Mein (2)"


def test_save_theme_with_a_taken_name_yes_overwrites(
    app: QApplication, monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    from PySide6.QtWidgets import QMessageBox

    from peeky.settings import list_user_themes, save_user_theme

    save_user_theme(tmp_path, "Mein", OverlayStyle(text="#00FF00FF"))
    mine = OverlayStyle(text="#FF0000FF")
    page = _themed_page(tmp_path, mine)
    _type_name(monkeypatch, "Mein")
    _answer(monkeypatch, QMessageBox.StandardButton.Yes)
    page._save_theme()
    assert page.form().theme_name == "Mein"
    assert list_user_themes(tmp_path) == (("Mein", mine),)


def test_save_theme_with_a_builtin_name_gets_a_number(
    app: QApplication, monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    from PySide6.QtWidgets import QMessageBox

    from peeky.settings import builtin_theme, find_theme, list_user_themes

    mine = OverlayStyle(text="#FF0000FF")
    page = _themed_page(tmp_path, mine)
    _type_name(monkeypatch, "Minimal")
    asked = _answer(monkeypatch, QMessageBox.StandardButton.Yes)
    page._save_theme()
    assert asked == []  # a built-in theme is never overwritten, so nothing to ask
    assert page.form().theme_name == "Minimal (2)"
    themes = list_user_themes(tmp_path)
    assert find_theme("Minimal", themes) == builtin_theme("Minimal")
    assert find_theme("Minimal (2)", themes) == mine


def test_import_copies_the_theme_into_the_theme_folder(
    app: QApplication, monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    from peeky.settings import export_theme, find_theme, list_user_themes

    folder = tmp_path / "themes"
    outside = tmp_path / "download" / "Geteilt.json"
    shared = OverlayStyle(text="#123456FF")
    export_theme(outside, "Geteilt", shared)
    monkeypatch.setattr(
        "peeky.dialogs.appearance.QFileDialog.getOpenFileName",
        lambda *_a, **_k: (str(outside), "JSON (*.json)"),
    )
    page = _themed_page(folder, OverlayStyle())
    page._import_theme()
    assert page.form().theme_name == "Geteilt"
    assert find_theme("Geteilt", list_user_themes(folder)) == shared
    # The same file again is not copied twice.
    page._import_theme()
    assert len(list_user_themes(folder)) == 1
    # Another look under that name gets "(2)".
    export_theme(outside, "Geteilt", OverlayStyle(text="#654321FF"))
    page._import_theme()
    assert page.form().theme_name == "Geteilt (2)"
    assert find_theme("Geteilt (2)", list_user_themes(folder)) == OverlayStyle(text="#654321FF")

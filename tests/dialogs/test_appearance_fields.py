"""Every style widget reaches the form through its real Qt signal (M8.7). Qt offscreen."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QColor, QFont, QFontDatabase
from PySide6.QtWidgets import QApplication, QComboBox

from peeky.dialogs.appearance import AppearancePage
from peeky.dialogs.appearance_fields import StyleFields
from peeky.dialogs.appearance_form import AppearanceForm, appearance_from_settings, style_bounds
from peeky.settings import OverlayStyle, Settings, TextEffect

_COMBOS = {
    "background_shape": "shape",
    "font_weight": "weight",
    "text_effect": "effect",
    "label_style": "label_style",
    "value_align": "align",
    "color_target": "color_target",
    "width_mode": "width_mode",
    "fps_placement": "fps_placement",
    "graph_style": "graph_style",
}


def _app() -> QApplication:
    return QApplication.instance() or QApplication([])


def _field_names() -> list[str]:
    _app()
    return sorted(StyleFields().values())


@pytest.fixture(scope="module")
def app() -> QApplication:
    return _app()


def _nudge(value: float, step: float, name: str) -> float:
    _low, high = style_bounds(name)
    return value + step if value + step <= high else value - step


def _change(page: AppearancePage, name: str, monkeypatch: pytest.MonkeyPatch) -> object:
    """Change the widget of ``name`` like a user would; return the value it should store."""
    fields = page.fields
    style = page.form().style
    current = getattr(style, name)
    if name in fields.ints:
        new = int(_nudge(current, 1, name))
        fields.ints[name].spin.setValue(new)
        return new
    if name in fields.points:
        new = _nudge(current, 0.5, name)
        fields.points[name].spin.setValue(new)
        return new
    if name in fields.floats:
        new = round(_nudge(current, 0.05, name), 2)
        fields.floats[name].spin.setValue(new)
        return new
    if name in fields.checks:
        fields.checks[name].setChecked(not current)
        return not current
    if name in fields.colors:
        monkeypatch.setattr(
            "peeky.dialogs.appearance_fields.QColorDialog.getColor",
            lambda *_args, **_kwargs: QColor(1, 2, 3, 4),
        )
        fields.colors[name].click()
        return "#01020304"
    if name in _COMBOS:
        combo: QComboBox = getattr(fields, _COMBOS[name])
        combo.setCurrentIndex((combo.currentIndex() + 1) % combo.count())
        return combo.currentData()
    if name == "font_family":
        combo = fields.font_combo
        others = [f for f in QFontDatabase.families() if f != combo.currentFont().family()]
        before = combo.currentFont().family()
        combo.setCurrentFont(QFont(others[0] if others else "Consolas"))
        if combo.currentFont().family() == before:
            # "offscreen" has no font list: send the combo's own signal instead.
            combo.currentFontChanged.emit(combo.currentFont())
        return combo.currentFont().family()
    if name == "metric_order":
        fields.order_list.setCurrentRow(0)
        fields.down_button.click()
        order = list(current)
        order[0], order[1] = order[1], order[0]
        return tuple(order)
    raise AssertionError(f"no widget known for {name}")


@pytest.mark.parametrize("name", _field_names())
def test_every_widget_edit_reaches_the_form(
    app: QApplication, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    changes: list[AppearanceForm] = []
    page = AppearancePage(on_change=changes.append)
    # Border and effect colour are greyed out (not clickable) without border or effect.
    style = OverlayStyle(border_px=1, text_effect=TextEffect.OUTLINE)
    page.set_form(appearance_from_settings(Settings(style=style)))
    expected = _change(page, name, monkeypatch)
    assert changes, f"{name}: no on_change"
    stored = getattr(page.form().style, name)
    if isinstance(expected, float):
        assert stored == pytest.approx(expected)
    else:
        assert stored == expected
    assert getattr(changes[-1].style, name) == stored


def test_float_spin_emits_edited(app: QApplication) -> None:
    fields = StyleFields()
    fields.load(OverlayStyle())
    seen: list[int] = []
    fields.edited.connect(lambda: seen.append(1))
    fields.floats["low_bad_ratio"].spin.setValue(0.4)
    assert seen == [1]
    assert fields.values()["low_bad_ratio"] == pytest.approx(0.4)

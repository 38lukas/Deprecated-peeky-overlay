"""Style widgets for the appearance page (M8.7). Limits come from the model."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontDatabase, QFontMetricsF
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDoubleSpinBox,
    QFontComboBox,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from peeky.dialogs.appearance_form import (
    POINT_FIELDS,
    POINT_STEP,
    accent_note,
    inactive_fields,
    style_bounds,
    threshold_conflicts,
)
from peeky.dialogs.settings_form import METRIC_LABELS
from peeky.overlay.contrast import readability_warning
from peeky.overlay.fonts import enable_tabular
from peeky.settings import (
    BACKGROUND_SHAPE_LABELS,
    COLOR_TARGET_LABELS,
    FONT_WEIGHT_LABELS,
    FPS_PLACEMENT_LABELS,
    GRAPH_STYLE_LABELS,
    LABEL_STYLE_LABELS,
    TEXT_EFFECT_LABELS,
    VALUE_ALIGN_LABELS,
    WIDTH_MODE_LABELS,
    OverlayStyle,
    color_to_hex,
    font_warning,
    parse_color,
)

DEFAULT_HZ = 60.0  # same default as ``overlay/thresholds.py`` without a known monitor
TABULAR_WARNING = "Schrift hat keine festen Ziffern"
BAR_WIDTH_HINT = "Die Leiste passt ihre Breite immer automatisch an."
# Mirrors ``TileStyle._value_color``: the FPS number gets ``accent`` in every layout
# (the bar too) while it has no level, i.e. both FPS limits are off.
ACCENT_TOOLTIP = (
    "Farbe der FPS-Zahl in allen Layouts, auch in der „Leiste“. Sie wirkt nur, solange "
    "die FPS-Zahl keine Stufe hat, also wenn beide FPS-Farbschwellen aus sind. Sonst "
    "hat die Zahl die Stufenfarbe (Gut/Warnung/Kritisch), bei Färbung "
    "„Zeilenhintergrund“ die Textfarbe."
)


def has_tabular_digits(family: str) -> bool:
    """True when "1111" and "8888" are equally wide in ``family``.

    Tabular figures are switched on first where Qt can (``enable_tabular``), so this is
    what the tile will draw, not only what the font does by default.
    """
    font = QFont(family)
    font.setPointSizeF(24.0)
    enable_tabular([font])
    metrics = QFontMetricsF(font)
    return abs(metrics.horizontalAdvance("1111") - metrics.horizontalAdvance("8888")) < 0.01


_COLOR_ROLES = (
    ("text", "Text"),
    ("label", "Beschriftung"),
    ("accent", "FPS-Zahl"),
    ("good", "Gut"),
    ("warn", "Warnung"),
    ("bad", "Kritisch"),
)


class BoundInt(QWidget):
    """Slider plus spin box. The range is ``style_bounds`` of ``name``."""

    changed = Signal()

    def __init__(self, name: str, suffix: str = "") -> None:
        super().__init__()
        low, high = style_bounds(name)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.spin = QSpinBox()
        self.slider.setRange(int(low), int(high))
        self.spin.setRange(int(low), int(high))
        self.spin.setSuffix(suffix)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.slider, 1)
        layout.addWidget(self.spin)
        self.slider.valueChanged.connect(self._on_slider)
        self.spin.valueChanged.connect(self._on_spin)

    def value(self) -> int:
        return self.spin.value()

    def set_value(self, value: int) -> None:
        self.slider.blockSignals(True)
        self.spin.blockSignals(True)
        self.slider.setValue(int(value))
        self.spin.setValue(int(value))
        self.slider.blockSignals(False)
        self.spin.blockSignals(False)

    def _on_slider(self, value: int) -> None:
        self.spin.blockSignals(True)
        self.spin.setValue(value)
        self.spin.blockSignals(False)
        self.changed.emit()

    def _on_spin(self, value: int) -> None:
        self.slider.blockSignals(True)
        self.slider.setValue(value)
        self.slider.blockSignals(False)
        self.changed.emit()


class BoundPoint(QWidget):
    """Slider plus a half-point spin box for a point size. Range from ``style_bounds``."""

    changed = Signal()

    def __init__(self, name: str) -> None:
        super().__init__()
        low, high = style_bounds(name)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.spin = QDoubleSpinBox()
        # The slider counts half points: 10,5 pt is 21.
        self.slider.setRange(round(low / POINT_STEP), round(high / POINT_STEP))
        self.spin.setDecimals(1)
        self.spin.setSingleStep(POINT_STEP)
        self.spin.setRange(float(low), float(high))
        self.spin.setSuffix(" pt")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.slider, 1)
        layout.addWidget(self.spin)
        self.slider.valueChanged.connect(self._on_slider)
        self.spin.valueChanged.connect(self._on_spin)

    def value(self) -> float:
        return float(self.spin.value())

    def set_value(self, value: float) -> None:
        self.slider.blockSignals(True)
        self.spin.blockSignals(True)
        self.spin.setValue(float(value))
        self.slider.setValue(round(float(value) / POINT_STEP))
        self.slider.blockSignals(False)
        self.spin.blockSignals(False)

    def _on_slider(self, steps: int) -> None:
        self.spin.blockSignals(True)
        self.spin.setValue(steps * POINT_STEP)
        self.spin.blockSignals(False)
        self.changed.emit()

    def _on_spin(self, value: float) -> None:
        self.slider.blockSignals(True)
        self.slider.setValue(round(value / POINT_STEP))
        self.slider.blockSignals(False)
        self.changed.emit()


class BoundFloat(QWidget):
    """One decimal spin for a ratio. The range is ``style_bounds`` of ``name``."""

    changed = Signal()

    def __init__(self, name: str) -> None:
        super().__init__()
        low, high = style_bounds(name)
        self.spin = QDoubleSpinBox()
        self.spin.setDecimals(2)
        self.spin.setRange(float(low), float(high))
        self.spin.setSingleStep(0.01)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.spin)
        # valueChanged carries the float; ``changed`` has no argument.
        self.spin.valueChanged.connect(self._on_spin)

    def _on_spin(self, _value: float) -> None:
        self.changed.emit()

    def value(self) -> float:
        return float(self.spin.value())

    def set_value(self, value: float) -> None:
        self.spin.blockSignals(True)
        self.spin.setValue(float(value))
        self.spin.blockSignals(False)


class ColorButton(QPushButton):
    """Opens a colour dialog with alpha. The swatch is the current colour."""

    changed = Signal()

    def __init__(self, caption: str) -> None:
        super().__init__(caption)
        self.setAutoDefault(False)
        self._color = "#000000FF"
        self.clicked.connect(self._pick)
        self._paint()

    def color(self) -> str:
        return self._color

    def set_color(self, value: str) -> None:
        self._color = value
        self._paint()

    def _paint(self) -> None:
        red, green, blue, alpha = parse_color(self._color)
        text = "#1A1A1E" if (red + green + blue) / 3 > 150 else "#F5F5F7"
        self.setStyleSheet(
            "QPushButton {"
            f"background-color: rgba({red}, {green}, {blue}, {alpha / 255:.3f});"
            f"color: {text}; border: 1px solid #888; padding: 4px 10px;"
            "}"
        )

    def _pick(self) -> None:
        initial = QColor(*parse_color(self._color))
        chosen = QColorDialog.getColor(
            initial,
            self,
            self.text(),
            QColorDialog.ColorDialogOption.ShowAlphaChannel,
        )
        if not chosen.isValid():
            return
        self.set_color(color_to_hex(chosen.red(), chosen.green(), chosen.blue(), chosen.alpha()))
        self.changed.emit()


def _enum_combo(labels: dict) -> QComboBox:
    combo = QComboBox()
    for value, label in labels.items():
        combo.addItem(label, value)
    return combo


def _select(combo: QComboBox, value: object) -> None:
    combo.blockSignals(True)
    index = combo.findData(value)
    if index >= 0:
        combo.setCurrentIndex(index)
    combo.blockSignals(False)


class StyleFields(QWidget):
    """Every style group except the theme. Emits ``edited`` and ``reset_requested``."""

    edited = Signal()
    reset_requested = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self.ints: dict[str, BoundInt] = {}
        self.points: dict[str, BoundPoint] = {}
        self.floats: dict[str, BoundFloat] = {}
        self.checks: dict[str, QCheckBox] = {}
        self.colors: dict[str, ColorButton] = {}
        self.reset_buttons: dict[str, QPushButton] = {}
        self._loaded_family = "Segoe UI"
        self._font_touched = False
        self._temp_limits = (83.0, 90.0)
        self._refresh_hz = DEFAULT_HZ
        self._style: OverlayStyle | None = None
        self._forms: dict[QWidget, QFormLayout] = {}
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        self._root = root
        self._build_background()
        self._build_font()
        self._build_colors()
        self._build_thresholds()
        self._build_order()
        self._build_graph()

    def load(self, style: OverlayStyle) -> None:
        """Show ``style``. Does not emit ``edited``."""
        self._loaded_family = style.font_family
        self._font_touched = False
        self._loading = True
        _select(self.shape, style.background_shape)
        self.colors["background"].set_color(style.background)
        self.colors["border"].set_color(style.border)
        for name, widget in self.ints.items():
            widget.set_value(int(getattr(style, name)))
        for name, widget in self.points.items():
            widget.set_value(float(getattr(style, name)))
        for name, widget in self.floats.items():
            widget.set_value(float(getattr(style, name)))
        for name, box in self.checks.items():
            box.blockSignals(True)
            box.setChecked(bool(getattr(style, name)))
            box.blockSignals(False)
        self.font_combo.blockSignals(True)
        self.font_combo.setCurrentFont(QFont(style.font_family))
        self.font_combo.blockSignals(False)
        _select(self.weight, style.font_weight)
        _select(self.effect, style.text_effect)
        self.colors["effect"].set_color(style.effect)
        _select(self.label_style, style.label_style)
        _select(self.align, style.value_align)
        for key, button in self.colors.items():
            if key in ("background", "border", "effect"):
                continue
            button.set_color(getattr(style, key))
        _select(self.color_target, style.color_target)
        self._write_order(style.metric_order)
        _select(self.width_mode, style.width_mode)
        _select(self.fps_placement, style.fps_placement)
        _select(self.graph_style, style.graph_style)
        self._loading = False
        self.sync_warnings(style)

    def values(self) -> dict[str, object]:
        """Current widget values, keyed by ``OverlayStyle`` field name."""
        family = (
            self.font_combo.currentFont().family() if self._font_touched else self._loaded_family
        )
        data: dict[str, object] = {
            "background_shape": self.shape.currentData(),
            "font_family": family,
            "font_weight": self.weight.currentData(),
            "text_effect": self.effect.currentData(),
            "label_style": self.label_style.currentData(),
            "value_align": self.align.currentData(),
            "color_target": self.color_target.currentData(),
            "width_mode": self.width_mode.currentData(),
            "fps_placement": self.fps_placement.currentData(),
            "graph_style": self.graph_style.currentData(),
            "metric_order": self._read_order(),
        }
        for name, widget in self.ints.items():
            data[name] = widget.value()
        for name, widget in self.points.items():
            data[name] = widget.value()
        for name, widget in self.floats.items():
            data[name] = widget.value()
        for name, button in self.colors.items():
            data[name] = button.color()
        for name, box in self.checks.items():
            data[name] = box.isChecked()
        return data

    def set_temp_limits(
        self, gpu_bad_c: float, cpu_bad_c: float, *, refresh_hz: float | None = None
    ) -> None:
        """Red temperature limits from "Hinweise" and the monitor Hz (``None`` = 60),
        for the threshold cross-check."""
        self._temp_limits = (float(gpu_bad_c), float(cpu_bad_c))
        self._refresh_hz = DEFAULT_HZ if not refresh_hz or refresh_hz <= 0 else float(refresh_hz)
        if self._style is not None:
            self.sync_warnings(self._style)

    def sync_warnings(self, style: OverlayStyle) -> None:
        """Hints and greyed-out fields for ``style``: font, digits, contrast, limits."""
        self._style = style
        missing = font_warning(style.font_family, QFontDatabase.families())
        self.font_warning.setVisible(missing is not None)
        if missing is not None:
            self.font_warning.setText(missing)
        text = readability_warning(style)
        show = text is not None
        self.readability.setVisible(show)
        self.outline_button.setVisible(show)
        if text is not None:
            self.readability.setText(text)
        tabular_missing = style.tabular_figures and not has_tabular_digits(style.font_family)
        self.tabular_warning.setVisible(tabular_missing)
        conflicts = threshold_conflicts(
            style, *self._temp_limits, refresh_hz=self._refresh_hz
        )
        self.threshold_warning.setVisible(bool(conflicts))
        self.threshold_warning.setText("\n".join(conflicts))
        note = accent_note(style)
        self.accent_note.setVisible(note is not None)
        self.accent_note.setText(note or "")
        self._sync_enabled(style)

    def _sync_enabled(self, style: OverlayStyle) -> None:
        inactive = inactive_fields(style)
        widgets: dict[str, QWidget] = {
            "width_px": self.ints["width_px"],
            "outline_px": self.ints["outline_px"],
            "shadow_px": self.ints["shadow_px"],
            "effect": self.colors["effect"],
            "border": self.colors["border"],
        }
        for name, widget in widgets.items():
            enabled = name not in inactive
            widget.setEnabled(enabled)
            form = self._forms.get(widget)
            label = None if form is None else form.labelForField(widget)
            if label is not None:
                label.setEnabled(enabled)

    def _emit(self, *_args: object) -> None:
        if not getattr(self, "_loading", False):
            self.edited.emit()

    def _on_font(self, _font: QFont) -> None:
        if getattr(self, "_loading", False):
            return
        self._font_touched = True
        self.edited.emit()

    def _group(self, title: str, key: str) -> QFormLayout:
        box = QGroupBox(title)
        outer = QVBoxLayout(box)
        form = QFormLayout()
        outer.addLayout(form)
        self._root.addWidget(box)
        button = QPushButton("Zurücksetzen")
        button.setAutoDefault(False)
        button.clicked.connect(lambda _checked=False, group=key: self.reset_requested.emit(group))
        outer.addWidget(button, alignment=Qt.AlignmentFlag.AlignLeft)
        self.reset_buttons[key] = button
        return form

    def _add_int(self, form: QFormLayout, label: str, name: str, suffix: str) -> None:
        widget = BoundInt(name, suffix)
        widget.changed.connect(self._emit)
        self.ints[name] = widget
        self._forms[widget] = form
        form.addRow(label, widget)

    def _add_point(self, form: QFormLayout, label: str, name: str) -> None:
        widget = BoundPoint(name)
        widget.changed.connect(self._emit)
        self.points[name] = widget
        form.addRow(label, widget)

    def _add_check_int(
        self, form: QFormLayout, label: str, name: str, suffix: str, enable: str | None
    ) -> None:
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        if enable is not None:
            box = QCheckBox()
            box.toggled.connect(self._emit)
            self.checks[enable] = box
            layout.addWidget(box)
        widget = BoundInt(name, suffix)
        widget.changed.connect(self._emit)
        self.ints[name] = widget
        layout.addWidget(widget, 1)
        form.addRow(label, row)

    def _add_check_float(self, form: QFormLayout, label: str, name: str, enable: str) -> None:
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        box = QCheckBox()
        box.toggled.connect(self._emit)
        self.checks[enable] = box
        widget = BoundFloat(name)
        widget.changed.connect(self._emit)
        self.floats[name] = widget
        layout.addWidget(box)
        layout.addWidget(widget, 1)
        form.addRow(label, row)

    def _add_check(self, form: QFormLayout, name: str, caption: str) -> None:
        box = QCheckBox(caption)
        box.toggled.connect(self._emit)
        self.checks[name] = box
        form.addRow(box)

    def _add_color(self, form: QFormLayout, name: str, caption: str) -> None:
        button = ColorButton(caption)
        button.changed.connect(self._emit)
        self.colors[name] = button
        self._forms[button] = form
        form.addRow(caption + ":", button)

    def _build_background(self) -> None:
        form = self._group("Hintergrund", "background")
        self.shape = _enum_combo(BACKGROUND_SHAPE_LABELS)
        self.shape.currentIndexChanged.connect(self._emit)
        form.addRow("Form:", self.shape)
        self._add_color(form, "background", "Farbe")
        self._add_int(form, "Eckenradius:", "corner_radius_px", " px")
        self._add_int(form, "Rahmenbreite:", "border_px", " px")
        self._add_color(form, "border", "Rahmen")
        self._add_int(form, "Innenabstand X:", "padding_x_px", " px")
        self._add_int(form, "Innenabstand Y:", "padding_y_px", " px")
        self._add_int(form, "Zeilenabstand:", "row_gap_px", " px")
        self._add_int(form, "Abschnittsabstand:", "section_gap_px", " px")

    def _build_font(self) -> None:
        form = self._group("Schrift", "font")
        self.font_combo = QFontComboBox()
        self.font_combo.currentFontChanged.connect(self._on_font)
        form.addRow("Schriftart:", self.font_combo)
        self.font_warning = QLabel()
        self.font_warning.setWordWrap(True)
        form.addRow(self.font_warning)
        self.tabular_warning = QLabel(TABULAR_WARNING)
        self.tabular_warning.setWordWrap(True)
        self.tabular_warning.setVisible(False)
        form.addRow(self.tabular_warning)
        self.weight = _enum_combo(FONT_WEIGHT_LABELS)
        self.weight.currentIndexChanged.connect(self._emit)
        form.addRow("Stärke:", self.weight)
        for label, name in zip(
            ("Prozessname:", "FPS-Zahl:", "Werte:", "Beschriftungen:"), POINT_FIELDS, strict=True
        ):
            self._add_point(form, label, name)
        self.effect = _enum_combo(TEXT_EFFECT_LABELS)
        self.effect.currentIndexChanged.connect(self._emit)
        form.addRow("Effekt:", self.effect)
        self._add_int(form, "Konturbreite:", "outline_px", " px")
        self._add_int(form, "Schattenversatz:", "shadow_px", " px")
        self._add_color(form, "effect", "Effektfarbe")
        self.label_style = _enum_combo(LABEL_STYLE_LABELS)
        self.label_style.currentIndexChanged.connect(self._emit)
        form.addRow("Beschriftungsstil:", self.label_style)
        self._add_check(form, "show_units", "Einheiten anzeigen")
        self.align = _enum_combo(VALUE_ALIGN_LABELS)
        self.align.currentIndexChanged.connect(self._emit)
        form.addRow("Ausrichtung:", self.align)
        self._add_check(form, "tabular_figures", "Feste Ziffernbreite")

    def _build_colors(self) -> None:
        box = QGroupBox("Farben")
        outer = QVBoxLayout(box)
        grid = QGridLayout()
        for index, (key, caption) in enumerate(_COLOR_ROLES):
            button = ColorButton(caption)
            button.changed.connect(self._emit)
            self.colors[key] = button
            grid.addWidget(button, index // 3, index % 3)
        outer.addLayout(grid)
        self.colors["accent"].setToolTip(ACCENT_TOOLTIP)
        self.accent_note = QLabel()
        self.accent_note.setWordWrap(True)
        outer.addWidget(self.accent_note)
        self.readability = QLabel()
        self.readability.setWordWrap(True)
        self.outline_button = QPushButton("Kontur einschalten")
        self.outline_button.setAutoDefault(False)
        outer.addWidget(self.readability)
        outer.addWidget(self.outline_button, alignment=Qt.AlignmentFlag.AlignLeft)
        button = QPushButton("Zurücksetzen")
        button.setAutoDefault(False)
        button.clicked.connect(lambda: self.reset_requested.emit("colors"))
        outer.addWidget(button, alignment=Qt.AlignmentFlag.AlignLeft)
        self.reset_buttons["colors"] = button
        self._root.addWidget(box)

    def _build_thresholds(self) -> None:
        form = self._group("Farbschwellen", "thresholds")
        self._add_check_int(form, "FPS rot unter:", "fps_bad", "", "fps_bad_enabled")
        self._add_check_int(form, "FPS gelb unter:", "fps_warn", "", "fps_warn_enabled")
        self._add_check(form, "fps_relative_to_hz", "Relativ zur Bildwiederholrate")
        self._add_check_float(form, "1%-Low rot unter:", "low_bad_ratio", "low_bad_enabled")
        self._add_check_float(form, "1%-Low gelb unter:", "low_warn_ratio", "low_warn_enabled")
        self._add_check(form, "temp_warn_enabled", "Temperatur gelb (GPU und CPU)")
        self._add_int(form, "GPU gelb ab:", "gpu_temp_warn_c", " °C")
        self._add_int(form, "CPU gelb ab:", "cpu_temp_warn_c", " °C")
        self._add_check(form, "temp_bad_enabled", "Temperatur rot (Grenzen GPU/CPU aus „Hinweise“)")
        self._add_check_int(form, "Stotterer gelb ab:", "stutter_warn", "", "stutter_warn_enabled")
        self._add_check_int(form, "Stotterer rot ab:", "stutter_bad", "", "stutter_bad_enabled")
        self.color_target = _enum_combo(COLOR_TARGET_LABELS)
        self.color_target.currentIndexChanged.connect(self._emit)
        form.addRow("Färbung:", self.color_target)
        note = QLabel("Rot bleibt die Grenze aus den Hinweisen.")
        note.setWordWrap(True)
        form.addRow(note)
        self.threshold_warning = QLabel()
        self.threshold_warning.setWordWrap(True)
        self.threshold_warning.setStyleSheet("color: #C0392B;")
        self.threshold_warning.setVisible(False)
        form.addRow(self.threshold_warning)

    def _build_order(self) -> None:
        form = self._group("Anordnung", "order")
        self.order_list = QListWidget()
        self.order_list.setMaximumHeight(160)
        buttons = QHBoxLayout()
        self.up_button = QPushButton("Hoch")
        self.down_button = QPushButton("Runter")
        self.up_button.setAutoDefault(False)
        self.down_button.setAutoDefault(False)
        self.up_button.clicked.connect(lambda: self._move(-1))
        self.down_button.clicked.connect(lambda: self._move(1))
        buttons.addWidget(self.up_button)
        buttons.addWidget(self.down_button)
        buttons.addStretch(1)
        form.addRow(self.order_list)
        form.addRow(buttons)
        self.width_mode = _enum_combo(WIDTH_MODE_LABELS)
        self.width_mode.currentIndexChanged.connect(self._emit)
        form.addRow("Kachelbreite:", self.width_mode)
        self._add_int(form, "Feste Breite (px):", "width_px", " px")
        for widget in (self.width_mode, self.ints["width_px"]):
            widget.setToolTip(BAR_WIDTH_HINT)
        self.fps_placement = _enum_combo(FPS_PLACEMENT_LABELS)
        self.fps_placement.currentIndexChanged.connect(self._emit)
        form.addRow("FPS:", self.fps_placement)

    def _build_graph(self) -> None:
        form = self._group("Graph", "graph")
        self._add_int(form, "Höhe:", "graph_height_px", " px")
        self.graph_style = _enum_combo(GRAPH_STYLE_LABELS)
        self.graph_style.currentIndexChanged.connect(self._emit)
        form.addRow("Stil:", self.graph_style)
        self._add_check(form, "show_graph_reference", "Referenzlinie")
        self._add_check(form, "show_stutter_marks", "Stotter-Markierungen")
        self._add_color(form, "graph_reference", "Referenz")
        self._add_color(form, "graph_fill", "Füllung")

    def _write_order(self, order: tuple[str, ...]) -> None:
        self.order_list.blockSignals(True)
        self.order_list.clear()
        for metric_id in order:
            item = QListWidgetItem(METRIC_LABELS.get(metric_id, metric_id))
            item.setData(Qt.ItemDataRole.UserRole, metric_id)
            self.order_list.addItem(item)
        if self.order_list.count():
            self.order_list.setCurrentRow(0)
        self.order_list.blockSignals(False)

    def _read_order(self) -> tuple[str, ...]:
        ids: list[str] = []
        for row in range(self.order_list.count()):
            item = self.order_list.item(row)
            metric_id = item.data(Qt.ItemDataRole.UserRole)
            if isinstance(metric_id, str):
                ids.append(metric_id)
        return tuple(ids)

    def _move(self, delta: int) -> None:
        row = self.order_list.currentRow()
        target = row + delta
        if row < 0 or not 0 <= target < self.order_list.count():
            return
        item = self.order_list.takeItem(row)
        self.order_list.insertItem(target, item)
        self.order_list.setCurrentRow(target)
        self._emit()

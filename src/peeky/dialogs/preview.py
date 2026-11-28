"""Live tile preview for the appearance tab (M8.7).

Paints with ``tile.py`` and animated data from ``sample_frame`` the same way
``overlay/window.py`` does: ``overlay_text`` plus ``apply_levels`` (with the
previous levels), ``layout_plan`` from the dialog's layout, check boxes and metric
order, ``TileStyle`` at the dialog's scale, and the window opacity. The backdrop
stays in this pane. The page's callback is what updates the real overlay.
"""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPaintEvent, QPixmap
from PySide6.QtWidgets import QComboBox, QFileDialog, QScrollArea, QVBoxLayout, QWidget

from peeky.overlay.coloring import apply_levels
from peeky.overlay.layouts import TileContent, layout_plan, tile_content, tile_metrics
from peeky.overlay.sample import sample_frame, sample_snapshot, sample_stats
from peeky.overlay.style import resolve_style
from peeky.overlay.text import overlay_text
from peeky.overlay.thresholds import Level
from peeky.overlay.tile import TileStyle
from peeky.settings import OverlayStyle, Settings

_BACKDROPS = (
    ("dark", "Dunkel"),
    ("light", "Hell"),
    ("checker", "Schachbrett"),
    ("gradient", "Verlauf"),
    ("image", "Eigenes Bild"),
)

_DARK = QColor("#1A1A1E")
_LIGHT = QColor("#F5F5F7")
_CHECK_LIGHT = QColor("#F0F0F2")
_CHECK_DARK = QColor("#C8C8CC")
_CHECK = 12


_MARGIN = 12
_MIN_SIZE = QSize(260, 200)
_MAX_HINT = QSize(560, 640)


class PreviewWidget(QWidget):
    """One backdrop with the tile painted on it. A 50 ms timer advances time.

    ``set_context`` takes the dialog's settings (layout, check boxes, scale, opacity,
    red temperature limits), ``set_style`` the edited look. The minimum size follows
    the tile, so a scroll area around the widget never cuts it off.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._settings = Settings()
        self._style = self._settings.style
        self._tile = self._make_tile()
        self._levels: dict[str, Level] = {}
        self._t = 0.0
        self._mode = "dark"
        self._pixmap: QPixmap | None = None
        self._content = self._next_content()
        self._sync_size()
        self._timer = QTimer(self)
        self._timer.setInterval(50)
        self._timer.timeout.connect(self._advance)
        self._timer.start()

    @property
    def settings(self) -> Settings:
        """Context settings with the previewed style on them."""
        return self._settings.model_copy(update={"style": self._style})

    @property
    def tile(self) -> TileStyle:
        return self._tile

    @property
    def content(self) -> TileContent:
        return self._content

    def tile_size(self) -> tuple[int, int]:
        """Painted tile size in px, as the overlay window would size itself."""
        return self._tile.width_for(self._content), self._tile.height(self._content)

    def set_style(self, style: OverlayStyle) -> None:
        self._style = style
        self._rebuild()

    def set_context(self, settings: Settings) -> None:
        """Layout, check boxes, scale, opacity and temperature limits. Its style is ignored."""
        self._settings = settings
        self._rebuild()

    def _rebuild(self) -> None:
        self._tile = self._make_tile()
        self._levels = {}
        self._content = self._next_content()
        self._sync_size()
        self.update()

    def _make_tile(self) -> TileStyle:
        scale = self._settings.scale_percent
        return TileStyle(tile_metrics(scale), resolve_style(self._style, scale))

    def _next_content(self) -> TileContent:
        frame = sample_frame(self._t)
        style = self._style
        stats = sample_stats(frame)
        text = overlay_text(
            sample_snapshot(frame),
            process=frame.process,
            fps=frame.fps,
            frames=stats,
            label_style=style.label_style,
            show_units=style.show_units,
        )
        text, self._levels = apply_levels(
            text,
            fps=frame.fps,
            low=frame.one_percent_low,
            stutters_per_minute=float(frame.stutters_per_minute),
            gpu_temp_c=frame.gpu_temp_c,
            cpu_temp_c=frame.cpu_temp_c,
            style=style,
            gpu_bad_c=self._settings.gpu_temp_limit_c,
            cpu_bad_c=self._settings.cpu_temp_limit_c,
            previous=self._levels,
        )
        plan = layout_plan(self._settings.layout, self._settings.metrics, style.metric_order)
        return tile_content(text, plan)

    def _sync_size(self) -> None:
        width, height = self.tile_size()
        wanted = QSize(
            max(_MIN_SIZE.width(), width + 2 * _MARGIN),
            max(_MIN_SIZE.height(), height + 2 * _MARGIN),
        )
        if self.minimumSize() != wanted:
            self.setMinimumSize(wanted)
            self.updateGeometry()

    def sizeHint(self) -> QSize:
        return self.minimumSize()

    def set_backdrop(self, mode: str, pixmap: QPixmap | None = None) -> None:
        self._mode = mode
        if pixmap is not None:
            self._pixmap = pixmap
        self.update()

    def _advance(self) -> None:
        self._t += 0.05
        self._content = self._next_content()
        self._sync_size()
        self.update()

    def paintEvent(self, _event: QPaintEvent) -> None:
        painter = QPainter(self)
        self._paint_backdrop(painter)
        self._paint_tile(painter)
        painter.end()

    def _paint_backdrop(self, painter: QPainter) -> None:
        rect = self.rect()
        if self._mode == "light":
            painter.fillRect(rect, _LIGHT)
            return
        if self._mode == "checker":
            self._checker(painter)
            return
        if self._mode == "gradient":
            gradient = QLinearGradient(0, 0, float(rect.width()), float(rect.height()))
            gradient.setColorAt(0.0, QColor("#00FFFF"))
            gradient.setColorAt(0.5, QColor("#FF00FF"))
            gradient.setColorAt(1.0, QColor("#FF8800"))
            painter.fillRect(rect, gradient)
            return
        if self._mode == "image" and self._pixmap is not None and not self._pixmap.isNull():
            painter.fillRect(rect, _DARK)
            scaled = self._pixmap.scaled(
                rect.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            x = (rect.width() - scaled.width()) // 2
            y = (rect.height() - scaled.height()) // 2
            painter.drawPixmap(x, y, scaled)
            return
        painter.fillRect(rect, _DARK)

    def _checker(self, painter: QPainter) -> None:
        rect = self.rect()
        painter.fillRect(rect, _CHECK_LIGHT)
        row = 0
        y = 0
        while y < rect.height():
            x = (row % 2) * _CHECK
            while x < rect.width():
                painter.fillRect(x, y, _CHECK, _CHECK, _CHECK_DARK)
                x += _CHECK * 2
            y += _CHECK
            row += 1

    def _paint_tile(self, painter: QPainter) -> None:
        frame = sample_frame(self._t)
        painter.save()
        painter.translate(_MARGIN, _MARGIN)
        # The overlay window fades as a whole. Here only the tile fades, not the backdrop.
        painter.setOpacity(self._settings.opacity)
        graph = (frame.frametimes_ms, frame.stutters, len(frame.frametimes_ms))
        self._tile.paint(painter, self._content, self.tile_size(), graph)
        painter.restore()


class _PreviewScroll(QScrollArea):
    """Scrolls a tile larger than the pane. Asks for the tile's size up to a cap."""

    def sizeHint(self) -> QSize:
        widget = self.widget()
        if widget is None:
            return super().sizeHint()
        hint = widget.sizeHint()
        frame = 2 * self.frameWidth() + 4
        return QSize(
            min(hint.width() + frame, _MAX_HINT.width()),
            min(hint.height() + frame, _MAX_HINT.height()),
        )


class PreviewPane(QWidget):
    """Backdrop combo plus the painting widget. Cancel on an image keeps the previous one."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.backdrop = QComboBox()
        for key, label in _BACKDROPS:
            self.backdrop.addItem(label, key)
        self.backdrop.currentIndexChanged.connect(self._on_backdrop)
        self.view = PreviewWidget()
        self.scroll = _PreviewScroll()
        self.scroll.setWidgetResizable(True)
        self.scroll.setWidget(self.view)
        layout.addWidget(self.backdrop)
        layout.addWidget(self.scroll, 1)
        self._index = 0

    def set_style(self, style: OverlayStyle) -> None:
        self.view.set_style(style)
        self.scroll.updateGeometry()

    def set_context(self, settings: Settings) -> None:
        self.view.set_context(settings)
        self.scroll.updateGeometry()

    def _on_backdrop(self, index: int) -> None:
        key = self.backdrop.itemData(index)
        if key == "image":
            path, _selected = QFileDialog.getOpenFileName(
                self,
                "Hintergrundbild",
                "",
                "Bilder (*.png *.jpg *.jpeg *.bmp *.webp)",
            )
            if not path:
                self._restore_backdrop()
                return
            pixmap = QPixmap(path)
            if pixmap.isNull():
                self._restore_backdrop()
                return
            self.view.set_backdrop("image", pixmap)
            self._index = index
            return
        self._index = index
        self.view.set_backdrop(str(key))

    def _restore_backdrop(self) -> None:
        self.backdrop.blockSignals(True)
        self.backdrop.setCurrentIndex(self._index)
        self.backdrop.blockSignals(False)

"""Live tile preview for the appearance tab (M8.7).

Paints with ``tile.py`` and animated data from ``sample_frame``. The backdrop
stays in this pane. The page's callback is what updates the real overlay.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPaintEvent, QPixmap
from PySide6.QtWidgets import QComboBox, QFileDialog, QVBoxLayout, QWidget

from peeky.metrics import SensorSnapshot
from peeky.overlay.layouts import layout_plan, tile_content, tile_metrics
from peeky.overlay.sample import sample_frame
from peeky.overlay.style import resolve_style
from peeky.overlay.text import FrameStats, overlay_text
from peeky.overlay.tile import TileStyle
from peeky.settings import Layout, MetricToggles, OverlayStyle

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


class PreviewWidget(QWidget):
    """One backdrop with the standard tile painted on it. A 50 ms timer advances time."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._style = OverlayStyle()
        self._tile: TileStyle | None = None
        self._tile_style: OverlayStyle | None = None
        self._t = 0.0
        self._mode = "dark"
        self._pixmap: QPixmap | None = None
        self._timer = QTimer(self)
        self._timer.setInterval(50)
        self._timer.timeout.connect(self._advance)
        self._timer.start()
        self.setMinimumSize(300, 480)

    def set_style(self, style: OverlayStyle) -> None:
        self._style = style
        self.update()

    def set_backdrop(self, mode: str, pixmap: QPixmap | None = None) -> None:
        self._mode = mode
        if pixmap is not None:
            self._pixmap = pixmap
        self.update()

    def _advance(self) -> None:
        self._t += 0.05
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
        style = self._style
        if self._tile is None or self._tile_style is not style:
            self._tile = TileStyle(tile_metrics(100), resolve_style(style, 100))
            self._tile_style = style
        frame = sample_frame(self._t)
        text = overlay_text(
            SensorSnapshot(
                cpu_load_percent=frame.cpu_load_percent,
                gpu_temp_c=frame.gpu_temp_c,
                gpu_name="Vorschau",
            ),
            process=frame.process,
            fps=frame.fps,
            frames=FrameStats(
                one_percent_low=frame.one_percent_low,
                stutters_per_minute=frame.stutters_per_minute,
            ),
            label_style=style.label_style,
            show_units=style.show_units,
        )
        content = tile_content(
            text, layout_plan(Layout.STANDARD, MetricToggles(), style.metric_order)
        )
        size = (self._tile.width_for(content), self._tile.height(content))
        painter.save()
        painter.translate(12, 12)
        graph = (frame.frametimes_ms, frame.stutters, len(frame.frametimes_ms))
        self._tile.paint(painter, content, size, graph)
        painter.restore()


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
        layout.addWidget(self.backdrop)
        layout.addWidget(self.view, 1)
        self._index = 0

    def set_style(self, style: OverlayStyle) -> None:
        self.view.set_style(style)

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

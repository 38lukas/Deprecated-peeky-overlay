import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from peeky.tray.icon import ICON_SIZES, draw_icon, peeky_icon


@pytest.fixture(scope="module")
def app() -> QApplication:
    return QApplication.instance() or QApplication([])


@pytest.mark.parametrize("size", ICON_SIZES)
def test_icon_draws_something_at_every_size(app: QApplication, size: int) -> None:
    image = draw_icon(size).toImage()
    assert (image.width(), image.height()) == (size, size)
    opaque = sum(1 for x in range(size) for y in range(size) if image.pixelColor(x, y).alpha() > 0)
    assert opaque > size  # not empty
    assert image.pixelColor(0, 0).alpha() == 0  # transparent corner


def test_qicon_has_all_sizes(app: QApplication) -> None:
    icon = peeky_icon()
    assert not icon.isNull()
    assert len(icon.availableSizes()) == len(ICON_SIZES)

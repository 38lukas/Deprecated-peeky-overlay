import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from peeky.tray import icon
from peeky.tray.icon import ICO_SIZES, ICON_SIZES, draw_icon, peeky_icon, write_ico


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


def test_write_ico_embeds_the_tray_drawing(
    app: QApplication, tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    captured: list[tuple[int, bytes]] = []
    original = icon._png_bytes

    def capture(pixmap):
        data = original(pixmap)
        image = pixmap.toImage()
        fresh = draw_icon(pixmap.width()).toImage()
        points = ((0, 0), (image.width() // 3, image.height() // 3))
        points += ((image.width() // 2, image.height() * 3 // 4),)
        for x, y in points:
            assert image.pixelColor(x, y).rgba() == fresh.pixelColor(x, y).rgba()
        captured.append((pixmap.width(), data))
        return data

    monkeypatch.setattr(icon, "_png_bytes", capture)
    path = tmp_path / "peeky.ico"
    write_ico(path, sizes=ICO_SIZES)

    assert [size for size, _png in captured] == list(ICO_SIZES)
    blob = path.read_bytes()
    assert blob[:6] == b"\x00\x00\x01\x00" + len(ICO_SIZES).to_bytes(2, "little")
    for _size, png in captured:
        assert png.startswith(b"\x89PNG")
        assert png in blob


def test_qicon_has_all_sizes(app: QApplication) -> None:
    qicon = peeky_icon()
    assert not qicon.isNull()
    assert len(qicon.availableSizes()) == len(ICON_SIZES)

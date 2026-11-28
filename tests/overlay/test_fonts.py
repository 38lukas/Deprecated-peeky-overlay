"""Font family choice (M8.3). Pure: no Qt call."""

from peeky.overlay.fonts import choose_family


def test_choose_family_falls_back_to_segoe_ui() -> None:
    assert choose_family("Missing", ["Segoe UI"]) == "Segoe UI"


def test_choose_family_returns_an_installed_family_as_requested() -> None:
    assert choose_family("Consolas", ["Segoe UI", "Consolas"]) == "Consolas"
    assert choose_family("segoe ui", ["Segoe UI"]) == "segoe ui"
    assert choose_family("CONSOLAS", ["consolas"]) == "CONSOLAS"

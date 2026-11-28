"""German text of the "Über Peeky" box. No Qt, so tests can read it without a dialog."""

from __future__ import annotations

import peeky


def about_text() -> str:
    """Version and what Peeky does. The version is ``peeky.__version__``."""
    return (
        f"Peeky {peeky.__version__}\n"
        "\n"
        "FPS- und Hardware-Overlay für Windows.\n"
        "PresentMon liest die Bildereignisse. Peeky injiziert nichts ins Spiel."
    )

# Peeky

Durchsichtiges FPS- und Hardware-Overlay für Windows. PresentMon misst die
Bilder im Hintergrund; das Overlay liest nur dessen Textausgabe. Nichts wird
ins Spiel injiziert.

## Stack

- Python 3.13, verwaltet mit [uv](https://docs.astral.sh/uv/)
- PySide6 (Overlay), PresentMon (FPS), LibreHardwareMonitor (Sensoren)

## Projektbaum

```text
src/peeky/          Python-Paket
vendor/             PresentMon.exe, LibreHardwareMonitorLib.dll (noch leer)
scripts/            Hilfsskripte (Vendor holen)
tests/              pytest
```

## Bau-Reihenfolge

1. Vendor-Dateien holen (`scripts/fetch_vendor.ps1`)
2. `uv sync`
3. Konsole als Administrator: `uv run peeky`

**Noch in Arbeit.** Phasen: Fenster → Sensoren → FPS → Graph → Einstellungen →
Sessions → Exe.

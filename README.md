# Peeky

Durchsichtiges FPS- und Hardware-Overlay für Windows. PresentMon misst die
Bilder im Hintergrund; das Overlay liest nur dessen Textausgabe. Nichts wird
ins Spiel injiziert.

## Stack

- Python 3.13, verwaltet mit [uv](https://docs.astral.sh/uv/)
- PySide6 (Overlay), PresentMon (FPS), LibreHardwareMonitor (Sensoren)
- pythonnet, psutil, pywin32, pydantic, loguru

## Projektbaum

Ein Ordner pro Modul. Die Tests unter `tests/` liegen spiegelbildlich dazu.

```text
src/peeky/
  app/          Start, Logbuch, Speicherorte
  metrics/      Reine Rechnungen: FPS, Lows, Stotterer, Zusammenfassung
  sensors/      psutil und LibreHardwareMonitor, Sensorthread
  overlay/      Overlay-Kachel: Text und Fenster
  capture/      PresentMon und CSV (ab M2)
  settings/     Einstellungen und Spielprofile (ab M4)
  hotkeys/      Globale Tastenkürzel (ab M4)
  tray/         Tray-Symbol (ab M4)
  dialogs/      Einstellungen, Sessions, Blur-Check (ab M4)
  recording/    SQLite-Sessions, Benchmark (ab M5)
  notify/       Psst-Hinweise (ab M7)
  display/      Monitor, Hz, HDR, randlos (ab M8)
  bridge/       Verbindung zum PeekyBridge-Add-on (ab M10)
vendor/         PresentMon.exe, LibreHardwareMonitorLib.dll und Abhängigkeiten
scripts/        Hilfsskripte (Vendor holen, LHM-Ladetest)
tests/          pytest, gleiche Ordner wie src/peeky/
```

## Bau-Reihenfolge

1. Vendor-Dateien holen (`scripts/fetch_vendor.ps1`)
2. `uv sync`
3. Konsole als Administrator: `uv run peeky`

**Noch in Arbeit.** Diese Anleitung wächst mit den Phasen: Fenster → Sensoren →
FPS → Graph → Einstellungen → Sessions → Exe.

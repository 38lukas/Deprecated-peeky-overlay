# Peeky

Peeky ist ein FPS- und Hardware-Overlay für Windows-Spiele. PresentMon liest die
Bildereignisse. Peeky injiziert nichts ins Spiel.

## Voraussetzungen

- Windows 10 oder 11, 64 Bit
- Administratorrechte für PresentMon und die Sensoren
- PawnIO, optional, nur für die CPU-Temperatur
- keine .NET-Installation; das Framework von Windows reicht

## Entwickeln

1. `powershell -File scripts/fetch_vendor.ps1`
2. `uv sync`
3. Konsole als Administrator öffnen
4. `uv run pytest`
5. `uv run ruff check`
6. `uv run peeky`

## Bauen

`uv run pyinstaller peeky.spec` erzeugt `dist/Peeky.exe`, etwa 80–120 MB.
Die Exe fordert beim Start Administratorrechte an.

Onefile-Exes werden manchmal vom Virenscanner gemeldet.

## Tastenkürzel

Alle mit Strg+Umschalt:

| Taste | Wirkung |
| --- | --- |
| F9 | Overlay ein/aus |
| F10 | Klicks durchlassen ein/aus |
| F8 | Einstellungen |
| F11 | Aufnahme starten/stoppen |
| F7 | Benchmark starten |

## Speicherorte

Unter `%APPDATA%\Peeky\`:

- `settings.json`
- `logs\peeky.log`
- `sessions.db`

## Definitionen

**FPS.** Die neuesten Frametimes werden aufsummiert, bis 1000 ms voll sind. Das Bild,
das über diese Grenze geht, zählt mit. FPS = Anzahl × 1000 / Summe. Liegt noch keine
volle Sekunde vor, zählen die vorhandenen Bilder. Seit über 1 s kein Bild: „—“, nie 0.

**1%-Low.** Letzte 1000 Bilder. Mittlere Frametime der langsamsten 1 % (aufgerundet,
mindestens ein Bild), umgerechnet in FPS. Nie höher als die aktuelle FPS. Unter 100
Bildern: „—“.

**0,1%-Low.** Letzte 10 000 Bilder, langsamste 0,1 %, in FPS, ebenfalls nie höher als
die aktuelle FPS. Unter 1000 Bildern: „—“.

**Stotterer.** Länger als das Doppelte des Medians der vorangehenden bis zu 120 Bilder
und länger als 25 ms. Gewertet wird erst ab 10 Vorgängern. Die Anzeige ist die Anzahl
der letzten Minute.

**Limit.** Median aus GPU-Busy ÷ Frametime der letzten Sekunde. Ab 0,90 GPU-Limit, bis
0,75 CPU-Limit, dazwischen ausgeglichen; die Grenzen zählen dazu. Ohne GPU-Busy keine
Zeile. Ein Wert von 0 gilt als fehlend.

## Projektbaum

```text
src/peeky/
  app/          Start, Log, Pfade, Ablauf
  metrics/      FPS, Lows, Stotterer, Limit, Zusammenfassung
  sensors/      Auslastung, RAM, LibreHardwareMonitor
  overlay/      Kachel, Text, Graph, Layouts
  capture/      PresentMon, CSV, Zielprozess
  settings/     Einstellungen
  hotkeys/      Tastenkürzel
  tray/         Symbol und Menü
  dialogs/      Einstellungen und Sessions
  recording/    Aufnahmen, Benchmark, SQLite, CSV
  display/      Monitor des Spiels
vendor/         PresentMon.exe und die Sensor-DLLs
scripts/        Vendor holen, LHM-Ladetest
tests/          pytest, gleiche Ordner wie src/peeky/
```

## Grenzen

Im exklusiven Vollbild ist das Overlay unsichtbar. Dafür ein randloses Fenster nutzen.
Ohne Present-Zeilen gibt es keine FPS.
Eine liegen gebliebene PresentMon-Sitzung „Peeky“ wird beim Start beendet.

## Lizenzen

- PresentMon: MIT
- LibreHardwareMonitor: MPL-2.0

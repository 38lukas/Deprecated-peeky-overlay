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
| F6 | Nächstes Lieblings-Theme |

## Aussehen

Im Einstellungsdialog stellt der Reiter „Aussehen“ Farben, Schrift, Hintergrund,
Farbschwellen, Anordnung und Graph ein. Jede Änderung ist sofort im Overlay zu sehen,
„Abbrechen“ dreht sie zurück. Eingebaute Themes: Peeky, Minimal, Hell, Hoher Kontrast,
Farbenblind, Terminal, Neon. Eigene Themes lassen sich speichern, als Datei exportieren
und importieren. Strg+Umschalt+F6 schaltet im Spiel durch die Lieblings-Themes. Ein
Spielprofil kann ein eigenes Theme haben.

## Hinweise

Eine kleine Blase unter der Kachel, 4 s lang, je Art höchstens alle 30 s. Jede Art lässt
sich im Reiter „Allgemein“ einzeln abschalten:

- 1%-Low bricht ein
- GPU oder CPU zu heiß, GPU drosselt den Takt
- PresentMon läuft nicht mehr – keine FPS
- Exklusives Vollbild vermutet (dort ist das Overlay unsichtbar)
- VSync ist an – FPS sind auf die Hz begrenzt
- Spielzeit-Erinnerung (Vorgabe aus)

Sind mehrere zugleich wahr, kommt zuerst 1%-Low, dann Temperatur, Throttling,
PresentMon, Vollbild, VSync und zuletzt die Spielzeit. Der Meme-Modus tauscht die Sätze
gegen lockere Sprüche.

## Anzeige-Check

Tray → „Anzeige-Check…“ zeigt für das aktuelle Spiel: Prozess, Monitor und
Bildwiederholrate, Fenstermodus (Fenster, randlos oder vermutlich exklusives Vollbild
mit Present-Modus), VSync (an, aus oder unbekannt, mit Grund und Grenze) und die FPS.
Die Werte laufen jede Sekunde nach.

- **Randlos machen** entfernt Titelleiste und Rahmen eines Spiels im Fenstermodus und
  legt das Fenster über den ganzen Monitor. **Zurücksetzen** stellt Stil und Größe
  wieder her. Beim Beenden setzt Peeky jedes Fenster zurück, das es randlos gemacht hat.
- **Randlos automatisch für dieses Spiel** speichert das im Spielprofil; das Fenster
  wird dann bei jedem Wechsel auf das Spiel randlos.
- **Alles Fixbare fixen** macht das Fenster randlos, wenn das geht. VSync und
  exklusives Vollbild lassen sich von außen nicht ändern; dafür steht dort, was im Spiel
  oder im Treiber umzustellen ist.

Peeky ändert dabei nur den Fensterstil, und nur auf Knopfdruck oder mit dem
Profilschalter. Es schickt keine Eingaben ans Spiel und injiziert nichts.

Der Frametime-Graph und die Farbschwelle „relativ zur Bildwiederholrate“ nutzen die Hz
des Monitors, auf dem das Spiel läuft. Ist sie unbekannt, gelten 60 Hz.

## Speicherorte

Unter `%APPDATA%\Peeky\`:

- `settings.json`
- `logs\peeky.log`
- `sessions.db`
- `themes\` (eigene Themes)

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
  dialogs/      Einstellungen, Aussehen, Sessions, Anzeige-Check
  recording/    Aufnahmen, Benchmark, SQLite, CSV
  notify/       Hinweise
  display/      Monitor des Spiels, Bildwiederholrate, randloses Fenster
vendor/         PresentMon.exe und die Sensor-DLLs
scripts/        Vendor holen, LHM-Ladetest
tests/          pytest, gleiche Ordner wie src/peeky/
```

## Grenzen

Im exklusiven Vollbild ist das Overlay unsichtbar. Dafür ein randloses Fenster nutzen.
Peeky erkennt das nur ungefähr am Present-Modus („Hardware: Legacy Flip“ oder „Legacy
Copy“), meldet es als Hinweis und schreibt es ins Log.
VSync erkennt Peeky am Sync-Intervall oder an FPS, die dauerhaft auf den Hz liegen. Ein
FPS-Limit genau auf die Hz sieht genauso aus.
Ohne Present-Zeilen gibt es keine FPS.
Eine liegen gebliebene PresentMon-Sitzung „Peeky“ wird beim Start beendet.

## Lizenzen

- PresentMon: MIT
- LibreHardwareMonitor: MPL-2.0

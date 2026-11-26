# Peeky – Hinweise für Claude

Peeky ist ein FPS- und Hardware-Overlay für Windows-Spiele (Python 3.13, PySide6, PresentMon, LibreHardwareMonitor) mit optionalem Akkumulations-Motion-Blur über ReShade. **Der vollständige Plan steht in `PLAN.md`.** Lies ihn, bevor du an einer Aufgabe arbeitest. Aufgaben haben IDs wie `M2.3`.

## Feste Regeln

- Oberfläche, Texte und README auf Deutsch. Code, Typen, Dateinamen, Commit-Texte auf Englisch.
- `src/peeky/metrics/` bleibt rein: kein Qt, kein PresentMon, kein pythonnet. Jede Kennzahl und jede Empfehlung ist dort eine testbare Funktion.
- Nur der Sensorthread fasst .NET-Objekte (LibreHardwareMonitor) an.
- Kein Qt-Signal pro Bild. Die Oberfläche liest Daten im 20-Hz-Timer.
- Fehlende Messwerte sind `None` und werden als „—“ gezeigt, nie als erfundene 0.
- Peeky injiziert nie selbst Code in Spiele und drückt keine Tasten für Spiele. Alles im Spiel läuft über ReShade und das PeekyBridge-Add-on, nur für Singleplayer.
- Keine Tastatur-Hooks, nur `RegisterHotKey`.
- Kein Netzwerkzugriff aus der App.
- Ein Ordner pro Modul unter `src/peeky/`, Tests spiegelbildlich unter `tests/`. Details in `PLAN.md` unter „Ordnerstruktur“.
- Nicht committen, nicht pushen, kein GitHub-Repository anlegen, außer der Nutzer bittet ausdrücklich darum.

## Befehle

- Tests: `uv run pytest`
- Lint/Format: `uv run ruff check` und `uv run ruff format`
- Starten: `uv run peeky` (braucht eine Administrator-Konsole, sonst liefern PresentMon und die Sensoren nichts)
- Vendor-Dateien: `powershell -File scripts/fetch_vendor.ps1`
- Exe bauen: `uv run pyinstaller peeky.spec`

## Wenn der Nutzer sagt „Setze M… um“

Du bist der **Koordinator**. Du kennst den Plan und verteilst die Arbeit:

1. Lies den Meilenstein in `PLAN.md` und alle schon erledigten Teile, die er voraussetzt.
2. Gib die Aufgaben nacheinander an den Subagenten **peeky-implementer**. Jeder Auftrag nennt: Aufgaben-IDs, betroffene Dateien, was die Tests prüfen sollen. Nie zwei Implementer gleichzeitig an denselben Dateien.
3. Danach prüft der Subagent **peeky-reviewer** den Stand gegen den Plan (nur lesen, Tests laufen lassen).
4. Behebe oder delegiere, was der Reviewer findet.
5. Hake in `PLAN.md` die erledigten Aufgaben ab (`[x]`). Nur abhaken, was umgesetzt und getestet ist.
6. Nenne dem Nutzer am Ende die Punkte unter „Fertig, wenn“, die nur er prüfen kann (Administrator, echtes Spiel, ReShade). Erst nach seiner Bestätigung gilt der Meilenstein als fertig.

Kleine Aufgaben (eine ID, eine Datei) darfst du selbst umsetzen, ohne Subagenten.

Weicht die Wirklichkeit vom Plan ab (andere Spaltennamen, API anders als erwartet), passe den Code an, trage die Abweichung kurz in `PLAN.md` beim betreffenden Punkt ein und sag es dem Nutzer.

# Peeky – Arbeitsregeln

Peeky ist ein FPS- und Hardware-Overlay für Windows-Spiele, ein persönliches Projekt von Lukas. PresentMon liefert die Bildereignisse, LibreHardwareMonitor die Sensoren. Peeky liest nur.

| Ordner | Inhalt | Stack |
| --- | --- | --- |
| `src/peeky/` | App, ein Ordner pro Modul | Python 3.13, PySide6, pydantic, pythonnet, pywin32, loguru |
| `tests/` | pytest, gleiche Ordner wie `src/peeky/` | pytest |
| `vendor/` | `PresentMon.exe` und die Sensor-DLLs | über `scripts/fetch_vendor.ps1` |
| `scripts/` | Vendor holen, LHM-Ladetest | PowerShell, Python |

`README.md` beschreibt Bedienung, Definitionen der Kennzahlen und den Projektbaum. `PLAN.md` hält Rahmen, verbindliches Verhalten und offene Prüfungen fest. Lies vor größeren Änderungen die betroffenen Abschnitte, nicht das ganze Dokument.

## Delegation: wer macht was

Das ist ein **Dauerauftrag des Nutzers**, Subagenten zu nutzen. Starte sie nach dieser Tabelle, ohne erneut zu fragen. Ordne jede Aufgabe zuerst ein und sag es in einem Halbsatz („klein, mache ich direkt“ / „normal → worker + reviewer“).

| Aufgabe | Wer |
| --- | --- |
| **Klein**: Frage, Erklärung, Analyse; Änderung an einer Stelle (etwa 1–3 Dateien) ohne Änderung am Einstellungsmodell, am Datenbankschema oder an Abhängigkeiten; Doku, `PLAN.md`, `.claude/` | Du selbst. Kein Subagent. Prüfen mit dem Skill `validate`. |
| **Normal oder groß**: alles darüber, jede Änderung an `settings/model.py` oder am SQLite-Schema, neue Funktionen, Entfernen eines Moduls | Ein Subagent `worker`, danach der Subagent `reviewer` auf dessen Diff. |
| **„heavy review“** (Codewort) | `heavy-reviewer` statt `reviewer`. Nur auf ausdrücklichen Wunsch. |
| Review ohne „heavy“ | `reviewer` |

- Unsicher zwischen klein und normal: normal.
- Klare normale Aufgabe: Worker ohne Rückfrage starten. Bei Änderungen am Einstellungsmodell, am Datenbankschema, an Abhängigkeiten oder beim Entfernen von Funktionen: erst den Plan zeigen und auf Freigabe warten.
- Der Worker kennt dieses Gespräch nicht. Der Auftrag muss vollständig sein: Ziel, Dateien, Grenzen, Prüfung. Nenne die Pfade der Dateien, die du schon gelesen hast.
- Nie zwei Worker gleichzeitig an denselben Dateien.
- Review-Befunde: sichere Kleinigkeiten selbst beheben, größere per `SendMessage` an **denselben Worker** zurück, danach erneut prüfen. Höchstens eine Korrekturrunde, dann berichten. Unsichere Befunde nicht umsetzen, sondern dem Nutzer nennen.
- Du schreibst den Abschlussbericht: Ergebnis des Workers, Befunde und ihr Umgang, Prüfung, Commit-Vorschlag. Nenne außerdem, was nur der Nutzer prüfen kann (Administrator, echtes Spiel).
- `PLAN.md`: Hake eine Aufgabe nur ab (`[x]`), wenn sie umgesetzt und getestet ist. Weicht die Wirklichkeit vom Plan ab, trage es kurz beim betreffenden Punkt ein und sag es dem Nutzer.

## Git

- Nie committen, pushen oder installieren ohne Freigabe. Ist die Arbeit fertig, schlage eine Commit-Nachricht vor (Conventional Commits, Imperativ, höchstens 72 Zeichen, Englisch) und frage.
- Branches mit `git switch` / `git switch -c` wechseln, nicht mit `checkout`. Pull nur mit `--ff-only`.
- Nie force-pushen, veröffentlichte Historie umschreiben oder nicht committete Änderungen verwerfen (`reset`, `stash`, `clean`, `restore`, `checkout -- <Datei>`).
- Keine Aktionen auf GitHub (PRs, Issues, Repositories) ohne ausdrücklichen Auftrag.

## Arbeitsregeln

- **Erst verstehen, dann ändern.** Lies den betroffenen Code und vergleichbare Stellen. Folge den vorhandenen Mustern.
- **Kleine, gezielte Änderungen.** Nur was die Aufgabe braucht. Kein Umbau, kein Umformatieren anderer Dateien, kein Code für späteren Bedarf.
- **Peeky bleibt schlank.** Keine neue Einstellung, kein neuer Dialog, kein neues Tastenkürzel ohne ausdrücklichen Wunsch. Im Zweifel ein fester, guter Standardwert statt einer Option.
- **Frag bei Unklarheit**, vor allem bei Änderungen am Einstellungsmodell, am Datenbankschema und bei allem, was schwer rückgängig zu machen ist.
- **Keine neuen Abhängigkeiten oder Werkzeuge** ohne Rückfrage.
- **Keine Geheimnisse** anfassen oder ausgeben (`.env*`, Schlüssel, Tokens).
- `peeky.spec`, `pyproject.toml`, `vendor/` und `scripts/fetch_vendor.ps1` nur auf ausdrücklichen Wunsch ändern.
- Oberfläche, Texte, Doku und Berichte auf Deutsch. Code, Bezeichner, Dateinamen, Code-Kommentare und Commit-Nachrichten auf Englisch.
- **Ehrlich berichten:** was geändert wurde, was geprüft wurde und was nicht (zum Beispiel „nicht im echten Spiel getestet“). Nie eine Prüfung als bestanden melden, die nicht lief.
- Projektstand gehört in `PLAN.md` und `README.md`, wiederverwendbares Wissen in memex, nichts davon in Claudes Auto-Memory.

## Peeky (`.`)

Befehle (im Repository-Wurzelordner):
- `uv run ruff check` – Lint
- `uv run ruff format --check` – Formatprüfung (`uv run ruff format` schreibt um)
- `uv run pytest` – Tests
- `uv run peeky` – Starten; braucht eine Administrator-Konsole, sonst liefern PresentMon und die Sensoren nichts
- `powershell -File scripts/fetch_vendor.ps1` – Vendor-Dateien holen
- `uv run pyinstaller peeky.spec` – Exe bauen (nur auf Wunsch)

Konventionen:
- `src/peeky/metrics/` bleibt rein: kein Qt, kein PresentMon, kein pythonnet. Jede Kennzahl und jede Empfehlung ist dort eine testbare Funktion.
- Nur der Sensorthread (`peeky-sensors`) fasst .NET-Objekte (LibreHardwareMonitor) an.
- Kein Qt-Signal pro Bild. Die Oberfläche liest Daten im 20-Hz-Timer.
- Fehlende Messwerte sind `None` und werden als „—“ gezeigt, nie als erfundene 0.
- Peeky greift nie in Spiele ein: keine Code-Injektion, kein ReShade, keine Shader, kein FPS-Limiter, keine Tastendrücke für Spiele.
- Keine Tastatur-Hooks, nur `RegisterHotKey`.
- Kein Netzwerkzugriff aus der App.
- Ein Ordner pro Modul unter `src/peeky/`, Tests spiegelbildlich unter `tests/`. Details in `PLAN.md` unter „Ordner und Regeln“.
- Einstellungen sind unveränderlich (`frozen`); Änderungen nur über `SettingsStore.update`.

## Vor dem Abschluss

Führe den Skill `validate` aus und nenne das Ergebnis je Prüfung. Schlägt etwas fehl, behebe es oder sag klar, was offen ist.

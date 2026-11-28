# Peeky – Gesamtplan

> Arbeitsweise: Jede Aufgabe hat eine ID (`M2.3`). Sag Claude z. B. „Setze M2 um“ oder „Mach M2.3 bis M2.5“.
> Erledigtes wird hier abgehakt (`[x]`). Ein Meilenstein ist erst fertig, wenn seine Tests grün sind **und** die Punkte unter „Fertig, wenn“ von dir geprüft wurden.

## Überblick

Die App heißt **Peeky**. Sichtbarer Name, Fenstertitel, Platzhaltertext und die Exe sind `Peeky` bzw. `Peeky.exe`. Das Python-Paket heißt `peeky` und liegt unter `src/peeky/`. Einstellungen, Logs und Sessions liegen unter `%APPDATA%\Peeky\`. Die PresentMon-Sitzung heißt ebenfalls `Peeky`.

Oberfläche, Texte und README sind Deutsch. Code, Typen und Dateinamen bleiben Englisch.

Peeky ist eine einzelne erhöhte `Peeky.exe` (Python). PresentMon misst die Bilder im Hintergrund, Peeky liest nur dessen Textausgabe. Peeky injiziert nichts in Spiele und verändert nichts im Spiel.

```mermaid
flowchart LR
  presentmon[PresentMon.exe]
  reader[Lesethread]
  sensors[Sensorthread]
  store[Ringe_und_Snapshot]
  calc[metrics.py]
  timer[QTimer 20Hz]
  overlay[OverlayWindow]
  rec[Aufnahme]
  db["settings.json und SQLite"]
  presentmon -->|"CSV auf stdout"| reader
  reader --> store
  sensors --> store
  store --> timer
  timer --> calc
  calc --> overlay
  reader -->|"Queue"| rec
  rec --> db
```

PresentMon und die Sensoren laufen neben der Oberfläche. Der Qt-Thread rechnet und zeichnet zwanzigmal pro Sekunde. Pro Bild gibt es kein Signal an Qt, sonst würde eine hohe Bildrate die Oberfläche fluten.

## Meilensteine auf einen Blick

| # | Meilenstein | Ergebnis, das du siehst | Aufwand |
|---|---|---|---|
| M0 | Fundament | Leeres, schwebendes, klick-durchlässiges Fenster | ✅ erledigt |
| M1 | Sensoren | Echte CPU-, GPU- und RAM-Werte im Overlay | ✅ erledigt |
| M2 | FPS live | FPS und Spielname eines laufenden Spiels | ✅ erledigt (2026-11-26) |
| M3 | Frametimes | Graph, 1%- und 0,1%-Low, CPU-/GPU-Limit | umgesetzt, Prüfung im Spiel offen |
| M4 | Bedienung | Tastenkürzel, Einstellungen, Tray-Symbol, Layouts | umgesetzt, Prüfung offen |
| M5 | Sessions & Benchmark | Aufnahmen, Auswertung, 60-s-Benchmark, CSV-Export | umgesetzt, Prüfung im Spiel offen |
| M6 | Release v0.1 | `Peeky.exe` und fertige README | 1 Abend |
| M7 | Gaming-Extras | Psst-Hinweise, Throttling, Profile, Meme-Modus, Autostart | 2–3 Abende |
| M8 | Anzeige-Check | Echte Hz, Randlos erzwingen, VSync- und Vollbild-Hinweis | 1–2 Abende |
| — | Später | Peeky Scale (eigenes Projekt) | — |

Reihenfolge: M1 → M6 der Reihe nach. M7 und M8 sind danach unabhängig voneinander.

## Festgelegte Rahmen

* **Python 3.13**, festgehalten in `.python-version` und als `requires-python = ">=3.13,<3.14"`. 3.14 bleibt außen vor, weil pythonnet- und PySide6-Räder dafür noch Lücken haben.
* **uv** verwaltet Python, Umgebung und Pakete. Befehle laufen über `uv run`.
* **PresentMon 2.4.x**, die Konsolen-Exe von Intel (MIT). Der Parser sucht Spalten **nach Namen** und kennt Aliase (siehe M2). Die Namen werden beim ersten echten Lauf am geloggten Header geprüft.
* **LibreHardwareMonitorLib ab 0.9.6** (MPL-2.0). Diese Linie nutzt PawnIO statt WinRing0. CPU-Temperatur bleibt leer, solange PawnIO nicht installiert ist. Das Programm installiert keinen Treiber.
* **pythonnet** lädt die DLL bevorzugt über die **.NET-Framework-Laufzeit**, die in Windows 10/11 bereits eingebaut ist (pythonnet-Standard unter Windows). Dafür wird `runtimes/win-x64/lib/net472/` aus dem NuGet-Paket verwendet, plus alle Abhängigkeits-DLLs (siehe M0.13). Dann braucht der Nutzer **keine** zusätzliche .NET-Installation. Ob das ohne Binding-Redirects lädt, klärt M0.13 per Test; sonst gilt der Rückfallweg dort. *(Korrektur gegenüber dem alten Plan.)*
* **Administratorrechte:** PresentMon (ETW) und LibreHardwareMonitor brauchen sie. Während der Entwicklung die Konsole einmal als Administrator öffnen. Die gepackte Exe fordert die Rechte über `--uac-admin` selbst an. `--restart_as_admin` von PresentMon nutzen wir nicht: dabei startet PresentMon neu und die stdout-Pipe reißt ab.
* **Pakete:** PySide6, pythonnet, psutil, pywin32, pydantic, loguru. Dev: pytest, ruff, pyinstaller.
* **Peeky greift nie in Spiele ein:** keine Injektion, kein Shader, kein FPS-Limiter, keine Tastendrücke für das Spiel. Peeky liest nur (PresentMon, Sensoren, Fensterinfos).
* **Lizenzen:** Eigenes Lizenzfile legen wir vorerst nicht an. In der README stehen MIT (PresentMon) und MPL-2.0 (LibreHardwareMonitor).
* **Git:** Commits, Push und das Anlegen eines GitHub-Repositorys nur auf ausdrückliche Bitte.

## Ordnerstruktur

Jedes Modul ist ein **Ordner** unter `src/peeky/`, auch solange es noch leer ist. Dann enthält es nur ein `__init__.py`, das beschreibt, was dort hineinkommt. Die Tests liegen **spiegelbildlich** unter `tests/`: zu `src/peeky/sensors/lhm.py` gehört `tests/sensors/test_lhm.py`.

```
src/peeky/
  app/          main.py · logs.py · paths.py · controller.py
  metrics/      snapshot.py · frames.py · ring.py · fps.py · lows.py · stutter.py · bound.py · latency.py · summary.py · findings.py · (M8) vsync.py
  sensors/      system.py · lhm.py · thread.py
  overlay/      text.py · window.py · tile.py · frame_state.py · graph.py · layouts.py · placement.py
  capture/      parser.py · presentmon.py · target.py · router.py · session.py
  settings/     model.py · store.py · (M7) profiles.py
  hotkeys/      keys.py · manager.py
  tray/         icon.py · tray.py
  dialogs/      settings.py · settings_form.py · sessions.py · session_data.py · session_graph.py · (M8) display_check.py
  recording/    database.py · writer.py · benchmark.py · samples.py · export.py
  notify/       (M7)
  display/      screens.py · monitor.py · (M8) …
tests/          dieselben Ordner, je test_<datei>.py
```

Die Dateinamen in Klammern sind Vorschläge. Die Umsetzung darf sie anders schneiden, solange die Regeln unten gelten.

| Ordner | Aufgabe |
|---|---|
| `app/` | `app/main.py` startet Log, Einstellungen, Qt, Threads, Tray und fährt alles beim Beenden geordnet herunter. `logs.py` richtet loguru ein. `paths.py` kennt `%APPDATA%\Peeky` und `vendor/` (auch in der Exe über `sys._MEIPASS`). `controller.py` (`AppController`, ohne Qt: Store, Overlay, Capture, Sensoren; Hotkeys, Tray und Dialog rufen nur ihn). Kein `__init__`-Weiterreichen, weil `app` alles andere importiert. |
| `metrics/` | **Rein:** Datenobjekte und Rechnungen: FPS, Lows, Stotterer, Limit-Erkennung, Session-Zusammenfassung (`summary.py`), Auffälligkeiten (`findings.py`), Empfehlungen. Kein Qt, kein PresentMon, kein pythonnet, keine Windows-Aufrufe. |
| `sensors/` | `system.py` (psutil, Vordergrundprozess), `lhm.py` (LibreHardwareMonitor, Sensorauswahl), `thread.py` (Sensorthread, einziger Ort mit .NET-Zugriff). |
| `overlay/` | `text.py` (**rein:** Werte als Text, „—“, Einheiten, Dezimalkomma), `frame_state.py` (ohne Qt: Ring lesen, Lows-Zwischenspeicher, Stotterer, Graph-Daten), `graph.py` (Graph-Geometrie rein, plus Zeichnen), `layouts.py` und `placement.py` (**rein:** was je Layout sichtbar ist, Maße je Skalierung, Ecke/freie Position), `tile.py` (Kachel messen und zeichnen), `window.py` (Qt-Fenster, 20-Hz-Timer, Ziehen, Monitorwahl). |
| `capture/` | PresentMon starten, CSV lesen, Zielprozess wählen (M2) |
| `settings/` | `model.py` (pydantic-Modell, feldweise Reparatur), `store.py` (laden, atomar speichern, `SettingsStore`); Spielprofile ab M7 |
| `hotkeys/` | `keys.py` (**rein:** Tastentabelle), `manager.py` (`RegisterHotKey` auf eigenem verstecktem `HotkeyWindow`) |
| `tray/` | `icon.py` (Symbol per QPainter), `tray.py` (Tray-Symbol und Menü) |
| `dialogs/` | `settings_form.py` (**rein:** Formular ↔ Settings, Grenzen aus dem Modell), `settings.py` (Einstellungsdialog); `session_data.py` (**rein:** Listenzeile, verdichtete Frametimes), `session_graph.py` und `sessions.py` (Auswertung); Anzeige-Check (M8) |
| `recording/` | `database.py` (SQLite), `writer.py` (Queue und Schreibthread), `benchmark.py` (Countdown und 60-s-Lauf), `samples.py` (gespeicherte Zeilen → `summarize`), `export.py` (CSV) |
| `notify/` | Psst-Hinweise und Meme-Modus (M7) |
| `display/` | `screens.py` (**rein:** Win32-Monitor ↔ Qt-Bildschirm, Platzierungsfläche), `monitor.py` (`MonitorFromWindow`); ab M8 Hz und Randlos |

In den Aufgaben unten bezeichnet `capture/`, `settings/` usw. den Ordner. In welche Datei darin etwas gehört, entscheidet die Umsetzung nach diesen Regeln.

### Regeln

Gilt für jede Aufgabe:

* **Ein Ordner pro Modul, eine Datei pro Aufgabe.** Ein Modul wird nie zur einzelnen Datei direkt unter `src/peeky/`. Innerhalb des Ordners hat jede Datei ein Thema, z. B. `lhm.py` nur LibreHardwareMonitor.
* **Richtwert ~250–300 Zeilen pro Datei.** Wird eine Datei größer, beim nächsten Arbeiten daran prüfen, ob sie sich an einer natürlichen Naht teilen lässt. Kein starres Limit: lieber eine längere Datei mit einem Thema als zwei halbe.
* **Dateien erst anlegen, wenn sie Inhalt bekommen.** Leere Modulordner ja, leere Dateien darin nein.
* **Reine Logik und Anbindung trennen.** Rechnen und Auswählen (testbar ohne Qt, .NET, Windows) steht in eigenen Dateien, getrennt von dem Code, der Hardware, Prozesse oder Fenster anfasst. Beispiele: `pick_lhm_values` und `LhmSensors`, `overlay/text.py` und `overlay/window.py`.
* **Importe über den Ordner.** Jedes `__init__.py` (außer `app/`) reicht die öffentlichen Namen weiter: `from peeky.sensors import SensorThread`. Tests, die per `monkeypatch` etwas austauschen, zeigen auf das Untermodul, das es wirklich benutzt (`peeky.sensors.system.psutil`).
* **Tests spiegeln den Quellbaum.** Neue Datei `src/peeky/x/y.py` → Tests in `tests/x/test_y.py`. pytest läuft mit `--import-mode=importlib`, deshalb brauchen die Testordner kein `__init__.py`.
* **Struktur hier pflegen.** Neue Dateien und Ordner werden oben im Baum und in der Tabelle eingetragen.
---

## M0 – Fundament ✅

- [x] M0.1 C#-Gerüst entfernen (FpsOverlay.slnx, Directory.Build.props, src/, tests/, .NET-README)
- [x] M0.2 uv-Projekt mit Python 3.13, Paket unter `src/peeky`
- [x] M0.3 Abhängigkeiten eintragen (Laufzeit + Dev-Gruppe)
- [x] M0.4 Ruff (Zeilenlänge 100, Ziel py313) und pytest (`testpaths = ["tests"]`) konfigurieren
- [x] M0.5 `.gitignore` (.venv, __pycache__, .pytest_cache, .ruff_cache, build, dist)
- [x] M0.6 README-Entwurf
- [x] M0.7 Leere Module, `__init__.py`, `__main__.py`, Skript-Einstieg `peeky = "peeky.main:main"` (seit dem Umbau auf Ordner: `peeky.app.main:main`)
- [x] M0.8 `scripts/fetch_vendor.ps1` (PresentMon 2.4.x, LibreHardwareMonitorLib ab 0.9.6), Versionen in `vendor/README.md`
- [x] M0.9 loguru: `%APPDATA%\Peeky\logs\peeky.log`, täglich rotiert, 7 Dateien
- [x] M0.10 Rahmenloses, durchsichtiges, immer oberes Fenster mit Platzhalter „Peeky“, Start bei 24/24
- [x] M0.11 `WindowTransparentForInput`, `Tool`, `WA_ShowWithoutActivating`
- [x] M0.12 Prüfung: bleibt vorn, Klick geht durch, nicht in Alt+Tab
- [x] **M0.13 Korrektur `fetch_vendor.ps1` und Lade-Test.** Stand: `vendor/` enthält nur `LibreHardwareMonitorLib.dll` aus `net8.0`, ohne Abhängigkeiten. Damit scheitert jeder Laufzeitweg, sobald LHM eine Abhängigkeit braucht.
  - Geprüfter Paketinhalt von LibreHardwareMonitorLib 0.9.6: Builds unter `runtimes/win-x64/lib/{net472,netstandard2.0,net8.0,net9.0,net10.0}/`. Abhängigkeiten für `.NETFramework4.7.2`: DiskInfoToolkit 1.1.2, HidSharp 2.6.4, RAMSPDToolkit-NDD 1.4.2, System.Management 10.0.2, System.Memory 4.6.3, System.Threading.AccessControl 10.0.3.
  - Skript: `runtimes/win-x64/lib/net472/LibreHardwareMonitorLib.dll` nehmen. Die Abhängigkeiten **rekursiv** über die NuGet-API (`api.nuget.org/v3-flatcontainer`) auflösen: je Paket die `.nuspec`, die passende Gruppe (`.NETFramework4.7.2`, sonst nächstniedriges `net4x`, sonst `.NETStandard2.0`), daraus die DLL aus `lib/<tfm>/` (oder `runtimes/win-x64/lib/<tfm>/`). Pakete, deren Ordner nur `_._` enthält, sind Teil des Frameworks und werden übersprungen. Alle DLLs flach nach `vendor/`.
  - `vendor/README.md`: Liste aller DLLs mit Version; den Satz „pythonnet braucht eine installierte .NET-Laufzeit“ ersetzen.
  - Lade-Test als Skript `scripts/check_lhm.py` (Konsole als Administrator): `pythonnet.load("netfx")`, `vendor` in `sys.path`, `clr.AddReference("LibreHardwareMonitorLib")`, `Computer` mit CPU+GPU+Memory öffnen, einmal `Update()`, alle Sensoren mit Wert ausgeben, `Close()`.
  - **Rückfallweg**, falls der Test mit `FileLoadException`/Versionskonflikt scheitert: `pythonnet.load("coreclr")` mit dem `net8.0`-Build und dessen Abhängigkeiten. Dann wird die **.NET-8-Desktop-Laufzeit** Voraussetzung (README, Startprüfung mit klarer Fehlermeldung). Die Entscheidung hier im Plan vermerken.
  - Fertig, wenn `scripts/check_lhm.py` GPU-Name und GPU-Last ausgibt.
  - **Entscheidung (2026-11-26):** `pythonnet.load("netfx")` mit dem `net472`-Build lädt ohne Binding-Redirects, auch ohne Administratorrechte getestet (Radeon 780M). Der Rückfallweg über .NET 8 entfällt, eine zusätzliche .NET-Installation ist nicht nötig. Der Lauf als Administrator steht noch aus.
  - **Abweichungen:** `vendor/` enthält 13 DLLs, auch transitive Abhängigkeiten (u. a. BlackSharp.Core, System.Buffers, System.CodeDom). `System.Management` liefert das Framework selbst (`_._`), es fehlt deshalb in `vendor/`. Das Skript sucht zusätzlich in `runtimes/win/lib/<tfm>/`, weil zwei System.Security-Pakete nur dort DLLs haben. Ohne Administratorrechte liefern einige CPU-Sensoren 0,00. M1.3 muss 0 deshalb weiter als fehlend behandeln.

---

## M1 – Sensoren, der erste sichtbare Erfolg ✅

**Ziel:** Das Overlay zeigt echte Hardwarewerte.

- [x] M1.1 `metrics/`: Datenobjekt `SensorSnapshot` (frozen dataclass): CPU-Last, CPU-Temperatur, GPU-Name, GPU-Last, GPU-Temperatur, GPU-Takt, VRAM belegt, VRAM gesamt, RAM belegt, RAM gesamt, Zeitstempel. Alle Messwerte `float | None`. Fehlende Werte sind `None`, nie eine erfundene 0.
  - Umgesetzt: Felder tragen die Einheit im Namen (`cpu_load_percent`, `gpu_temp_c`, `gpu_clock_mhz`, `vram_used_gb`, `ram_total_gb` …). VRAM und RAM in GB, also rechnet der Sensorteil die MB-Werte von LHM um. `gpu_name` ist `str | None`. `timestamp` ist `time.monotonic()` in Sekunden. Alle Felder sind standardmäßig `None`, `SensorSnapshot()` ist also der leere Snapshot für M1.4. Tests in `tests/metrics/test_snapshot.py`.
- [x] M1.2 `sensors/`, psutil-Teil: CPU-Last, RAM belegt/gesamt. Vordergrundprozess über `GetForegroundWindow` + `GetWindowThreadProcessId` (pywin32), dann `psutil.Process`.
  - Umgesetzt: Klasse `PsutilSensors` (`cpu_load_percent()`, `ram_gb()` → (belegt, gesamt)) und Funktion `foreground_process()` → `ForegroundProcess(pid, name)` oder `None`. Der Konstruktor ruft `psutil.cpu_percent()` einmal vorab auf, weil dieser erste Aufruf immer 0,0 liefert. RAM belegt = gesamt − verfügbar (wie im Task-Manager). GB = 1024³ Byte. Ist der Name nicht lesbar, bleibt die PID erhalten und `name` ist `None`. Tests in `tests/sensors/test_system.py`.
- [x] M1.3 `sensors/`, LHM-Teil: `clr.AddReference` auf `vendor/LibreHardwareMonitorLib.dll` (zur Laufzeit relativ zu `sys._MEIPASS` bzw. Projektwurzel auflösen). `Computer` mit CPU, GPU, Memory öffnen, jede Sekunde `Update()` auf Hardware und Unterkomponenten. Sensoren nach `SensorType` und Namen wählen. CPU-Temperatur 0 gilt als fehlend. Gefundene Sensornamen einmal loggen.
  - Umgesetzt: `LhmSensors` (`open()`, `read()`, `close()`) übersetzt den .NET-Sensorbaum in einfache `SensorReading`-Objekte. Die Auswahl macht die reine Funktion `pick_lhm_values()` und liefert `LhmValues`, deren Felder wie in `SensorSnapshot` heißen. `read()` ruft genau einmal `Update()` auf, den Sekundentakt übernimmt M1.4. Scheitert das Laden, wirft `open()` `LhmUnavailable` mit Grund; `read()` liefert dann leere Werte.
  - Auswahl:
    - CPU-Temperatur: `Core (Tctl/Tdie)`, dann `CPU Package`, `Core (Tdie)`, `Core (Tctl)`, `CPU Cores`, `Core Average`.
    - GPU: bei mehreren gewinnt die mit dem meisten VRAM, bei Gleichstand Nvidia vor AMD vor Intel.
    - GPU-Last: `GPU Core`, sonst `D3D 3D`.
    - GPU-Takt: `GPU Core`.
    - VRAM: `GPU Memory Used`/`GPU Memory Total` (MB, umgerechnet in GB), sonst `D3D Dedicated Memory …`.
  - **Abweichungen:**
    - Auch GPU-Temperaturen ≤ 0 gelten als fehlend, nicht nur die CPU-Temperatur.
    - Die AMD-iGPU (Radeon 780M) hat keine `GPU Core`-Temperatur. Deshalb wird die erste andere GPU-Temperatur genommen, nicht aber Hot Spot oder Speicher (dort `GPU VR SoC`).
    - RAM kommt weiter aus psutil (M1.2), LHM-Memory ist nur geöffnet.
    - In der Exe wird `vendor/` unter `sys._MEIPASS/vendor` erwartet; M6.1 muss die Dateien dorthin packen.
  - Tests in `tests/sensors/test_lhm.py`, mit echten Sensornamen aus einem Lauf auf dem Ryzen 7 PRO 8840HS.
  - **Offen, mit dedizierter GPU prüfen (spätestens M2/M3):**
    - GPUs werden nach Namen gruppiert. Zwei baugleiche Karten verschmelzen zu einer, ihre Werte mischen sich.
    - Meldet eine iGPU viel reservierten Speicher und die dGPU keinen `GPU Memory Total`, gewinnt die iGPU. Bei einem Gaming-Laptop wäre das die falsche Karte.
    - Den geloggten Sensorbaum („LHM sensor: …“) eines solchen Systems ansehen und die Regel anpassen.
- [x] M1.4 Sensorthread: einziger Thread, der .NET-Objekte anfasst. Neueste Momentaufnahme unter einem `Lock`. Fehlen DLL oder Laufzeit: Snapshot bleibt leer, Fenster läuft weiter, Log nennt den Grund. Sauberes `Close()` beim Beenden.
  - Umgesetzt in `sensors/thread.py`: `SensorThread` mit `start()`, `stop()` und `snapshot()`. Der Thread heißt `peeky-sensors`, LHM wird nur in diesem Thread geöffnet, gelesen und geschlossen. Er liest sofort einmal, danach jede Sekunde (`interval_s`, später aus den Einstellungen). `stop()` weckt den Thread über ein `Event` sofort auf und wartet bis zu 5 s. `app/main.py` startet ihn vor dem Overlay und stoppt ihn über `app.aboutToQuit`. Die reine Funktion `combine()` führt psutil- und LHM-Werte zum `SensorSnapshot` zusammen.
  - **Abweichung:** Fehlt LHM, bleibt der Snapshot nicht ganz leer. Die psutil-Werte (CPU-Last, RAM) kommen weiter, nur die LHM-Felder sind `None`. Wirft `read()` einen Fehler, gelten die LHM-Felder dieses Durchlaufs als `None`, und der Thread läuft weiter. Die ersten 3 Fehler werden mit Traceback geloggt.
  - Nach Review:
    - Fehler beim Einrichten (psutil, LHM-Konstruktor, unerwartete Fehler in `open()`) landen im Log statt nur auf stderr, das in der Exe fehlt.
    - `start()` nach `stop()` funktioniert. Ein zweiter Thread startet nicht, solange der alte noch läuft.
    - `app/main.py` beendet Peeky bei Strg+C über `app.quit()`. So laufen `aboutToQuit` und `Close()` wirklich (getestet).
  - Tests in `tests/sensors/test_thread.py`.
- [x] M1.5 Overlay: Kachel per `QPainter`, `QTimer` mit 20 Hz liest das Snapshot und ruft `update()`. Fehlende Werte als „—“.
  - Umgesetzt: Die Formatierung steht als reine Logik in `overlay/text.py` (ohne Qt). `overlay_text(snapshot)` liefert Titel und Zeilen. Deutsche Schreibweise mit Dezimalkomma und Leerzeichen vor der Einheit („2,2 / 4,0 GB“, „42 %“). Ein gemessenes 0 bleibt „0 %“, nur `None` wird „—“. `OverlayWindow(snapshot_source=…)` holt sich die Werte selbst im 20-Hz-Timer und ruft `update()` nur, wenn sich der Text geändert hat. Kachel: GPU-Name als Titel (sonst „Peeky“, zu lange Namen mit „…“), Zeilen CPU (Last, Temperatur), GPU (Last, Temperatur, Takt), VRAM, RAM.
  - Nach Review:
    - NaN und ±inf werden „—“, „-0“ wird „0“.
    - **Zusatz:** Ist ein Snapshot älter als 3 s (`STALE_AFTER_S`, also Sensorthread tot oder hängend), zeigt das Overlay „—“ statt alter Werte als wären sie aktuell.
  - Tests: `tests/overlay/test_text.py` (Formatierung) und `tests/overlay/test_window.py` (Timer, Aktualisierung, Zeichnen ohne sichtbares Fenster).

**Tests:** `tests/overlay/test_text.py`: Formatierung von `None` → „—“, Einheiten (°C, %, GB, MHz).

**Fertig, wenn** (du prüfst, Konsole als Administrator):
- Last und RAM ändern sich unter Last.
- GPU-Name erscheint.
- Ohne PawnIO bleibt die CPU-Temperatur „—“, der Rest läuft. Optional: `winget install -e --id namazso.PawnIO`.

---

## M2 – FPS live über PresentMon ✅

**Ziel:** FPS und Name des Spiels im Vordergrund.

- [x] M2.1 `metrics/`: Datenobjekt `FrameSample` (Zeitstempel, Frametime in ms, optional GPU-Busy in ms, optional Sync-Intervall, optional Present-Modus, optional PC-Latenz). Ringpuffer-Klasse mit fester Kapazität.
  - Umgesetzt:
    - `metrics/frames.py`: `FrameSample` (frozen) mit den Feldern `timestamp_s`, `frametime_ms`, `gpu_busy_ms`, `sync_interval`, `present_mode`, `pc_latency_ms`. Die optionalen Felder sind `None`, wenn die Spalte fehlt.
    - `metrics/ring.py`: generischer `RingBuffer[T]` auf einer festen Liste. Er hat `append`, `extend` (ein Schub Zeilen unter einer Sperre), `latest(n)` (die neuesten n, älteste zuerst, als Kopie), `clear()` (für den Prozesswechsel in M2.6) und `len()`. Er ist threadsicher über einen `Lock`, weil der Lesethread schreibt und der 20-Hz-Timer liest.
  - Tests in `tests/metrics/test_frames.py` und `tests/metrics/test_ring.py`. Dabei auch der Fall aus M3, dass der älteste Eintrag überschrieben wird, und ein Test mit gleichzeitigem Schreiben und Lesen.
- [x] M2.2 `metrics/`: `fps_last_second(frametimes)` – die neuesten Frametimes rückwärts aufsummieren, bis 1000 ms erreicht sind; FPS = Anzahl × 1000 / Summe. *(Korrektur: nicht nach Ankunftszeit zählen, weil die stdout-Pipe Zeilen in Schüben liefert.)*
  - Umgesetzt:
    - `metrics/fps.py`: Das Bild, das die 1000 ms überschreitet, zählt mit. Bei weniger als einer Sekunde Daten zählen die vorhandenen Bilder.
    - Fenstergröße einstellbar (`window_ms`), Eingabe älteste zuerst wie aus `RingBuffer.latest()`.
    - Frametimes ≤ 0, NaN und inf werden übersprungen, als zweite Sicherung nach dem Parser.
  - Tests in `tests/metrics/test_fps.py`.
- [x] M2.3 `capture/`, CSV-Parser nach Spaltennamen. Pflicht: `Application`, `ProcessID`, `SwapChainAddress`, Frametime (`MsBetweenPresents`, Aliase `msBetweenPresents`, `FrameTime`). Optional, wenn vorhanden: `SyncInterval`, `PresentMode`, `MsGPUBusy` (Alias `GPUBusy`), `MsPCLatency` (Alias `PCLatency`). `NA` und Frametimes ≤ 0 verwerfen. Den echten Header einmal loggen.
  - Umgesetzt:
    - `capture/parser.py`: `CsvLayout.from_header(zeile)` sucht die Spalten nach Namen und loggt den echten Header und die gewählten Spalten. `layout.parse(zeile)` liefert `PresentRow` (Application, ProcessID, SwapChain, `FrameSample`) oder `None`.
    - Verworfen werden: falsche Spaltenzahl, `NA`, Frametime ≤ 0, NaN/inf, unlesbare Prozess-ID und wiederholte Header.
    - Anwendungsnamen mit Komma in Anführungszeichen werden über das `csv`-Modul gelesen, aber nur dann; sonst reicht schnelles `split`.
    - Etwa 3 µs pro Zeile.
  - **Abweichung:** Zusätzlich ist eine **Zeitspalte Pflicht**, weil `FrameSample` einen Zeitstempel braucht. Gesucht wird `CPUStartTime` (2.x), `CPUStartTimeInSeconds` oder `TimeInSeconds` (1.x) in Sekunden, sonst `CPUStartTimeInMs` oder `TimeInMs` in Millisekunden, die umgerechnet werden.
  - **Geprüft am 2026-11-26 (Lauf als Administrator):** Der echte Header von 2.4.1 steht jetzt im Test. Erkannt werden `MsBetweenPresents`, `SyncInterval`, `PresentMode` und `MsGPUBusy`. Die Zeit kommt in **Millisekunden** (`CPUStartTimeInMs`, daneben `TimeInMs`), der ms-Alias greift. `MsPCLatency` fehlt ohne `--track_pc_latency`, PC-Latenz bleibt daher „—“.
- [x] M2.4 `tests/capture/test_parser.py`: feste Headerzeile im aktuellen Format und eine mit Alias `FrameTime` liefern dieselbe Frametime; `NA`-Zeile liefert nichts; fehlende optionale Spalten ergeben `None`. PresentMon wird dafür nicht gestartet.
  - Umgesetzt zusammen mit M2.3. Weitere Fälle: v1-Namen und kleingeschriebene Aliase, Zeit in ms, BOM/CRLF, Header ohne Frametime → `HeaderError`, Name mit Komma, unbrauchbare Frametimes.
- [x] M2.5 PresentMon als Kindprozess: `PresentMon.exe --output_stdout --no_console_stats --session_name Peeky --stop_existing_session`, `CREATE_NO_WINDOW`, `bufsize=1`, Text-Modus. Lesethread Zeile für Zeile. Beim Beenden `terminate`, 2 s warten, sonst `kill`. Stirbt PresentMon unerwartet: loggen, nach 5 s einmal neu starten.
  - Umgesetzt in `capture/presentmon.py`: `PresentMonProcess(on_row)` mit `start()` und `stop()`.
    - Lesethread `peeky-presentmon`: Er liest die erste brauchbare Zeile als Header, jede weitere über den Parser, und ruft für jede gültige Zeile `on_row(row)` auf (im Lesethread, kein Qt).
    - stderr wird in einem eigenen kleinen Thread Zeile für Zeile als Warnung geloggt (z. B. „access denied“).
    - `start()` liefert `False` mit Logfehler, wenn `PresentMon.exe` fehlt.
    - Ein Fehler im Callback stoppt das Lesen nicht.
  - **Auslegung „einmal neu starten“:** Nach dem ersten unerwarteten Ende wird nach 5 s neu gestartet. Endet auch dieser Lauf, gibt Peeky auf (Logfehler). Lief ein Prozess mindestens 60 s stabil, ist beim nächsten Absturz wieder ein Neustart erlaubt. So kostet ein einzelner Aussetzer in einer langen Sitzung nicht die FPS-Anzeige.
  - **Zusatz:** PresentMon läuft in einem Windows-Job-Objekt mit `KILL_ON_JOB_CLOSE`. Stürzt Peeky ab oder wird es hart beendet, beendet Windows PresentMon mit, statt es verwaist weiterlaufen zu lassen.
  - Ohne Administratorrechte getestet: PresentMon meldet „access denied“ (Exit-Code 6), Peeky startet einmal neu und gibt dann auf. Idee für später: Exit-Code 6 erkennen, sofort aufhören und „Als Administrator starten“ melden.
  - Noch nicht in `app/main.py` eingebunden. Das kommt mit M2.6/M2.7, wenn es einen Abnehmer für die Zeilen gibt.
  - Tests in `tests/capture/test_presentmon.py` mit einem falschen PresentMon (`tests/capture/fake_presentmon.py`), das schreibt, hängt, stirbt oder „access denied“ meldet.
- [x] M2.6 Zielprozess: alle 250 ms Vordergrundfenster. Ausgeschlossen: `dwm.exe`, `csrss.exe`, `explorer.exe`, `ApplicationFrameHost.exe`, `TextInputHost.exe`, `ShellExperienceHost.exe`, `Peeky.exe`, eigener Python-Prozess. Bei mehreren Swapchains die mit den meisten Zeilen der letzten Sekunde. Prozesswechsel leert das FPS-Fenster. Ist zwei Sekunden lang kein spielbares Fenster vorn, bleibt der letzte Spielprozess stehen. Optionales Einstellungsfeld nagelt einen Prozessnamen fest.
  - Umgesetzt, aufgeteilt in drei Dateien:
    - `capture/target.py` (rein): `is_playable`, `TargetSelector` (Ziel aus dem Vordergrund oder festgenagelter Name) und `SwapChainPicker`. Er zählt Bilder je Swapchain über die letzte Sekunde nach PresentMon-Zeitstempeln. Gewechselt wird nur bei echt mehr Bildern, das verhindert Hin- und Herspringen. Springt die PresentMon-Zeit zurück (Neustart), wird zurückgesetzt.
    - `capture/router.py`: `FrameRouter` legt nur Bilder der gewählten Swapchain des Zielprozesses in den Ring. Ein Lock schützt ihn für Lesethread, Vordergrund-Thread und UI. `status()` liefert Zielname und Zeitpunkt des letzten Bildes für M2.7.
    - `capture/session.py`: `FrameCapture` verbindet PresentMon, den Vordergrund-Thread `peeky-foreground` (alle 250 ms), Router und Ring (10 000 Bilder, genug für die 0,1%-Low in M3).
    - `app/main.py` startet `FrameCapture` und stoppt es über `aboutToQuit`.
  - **Auslegung der 2-s-Regel:** Ausgeschlossene Fenster (Desktop, Taskleiste, Peeky, eigener Prozess) ändern das Ziel nie, egal wie lange sie vorn sind. Das letzte Spiel bleibt Ziel, seine Bildhistorie bleibt erhalten. Nur ein anderes, nicht ausgeschlossenes Programm wird sofort neues Ziel.
  - **Weitere Festlegungen:**
    - Ein Prozess, dessen Name sich nicht lesen lässt, gilt als spielbar. Der Name kommt dann aus den PresentMon-Zeilen.
    - Auch ein Wechsel der Swapchain leert den Ring, damit sich nie zwei Quellen mischen.
    - Mit festgenageltem Namen bestimmen die PresentMon-Zeilen den Prozess. Eine neue PID mit demselben Namen (Spiel neu gestartet) wird neues Ziel.
    - Das Einstellungsfeld selbst kommt mit M4. Bis dahin ist es ein Parameter von `FrameCapture`.
  - Tests in `tests/capture/test_target.py`, `test_router.py` und `test_session.py`, Ende-zu-Ende mit falschem PresentMon und falschem Vordergrundfenster.
- [x] M2.7 Overlay: Prozessname über der FPS-Zahl. Kommen 1 s lang keine Zeilen für den Zielprozess: „—“, nie 0. Fehlt `PresentMon.exe`: klarer Logfehler, Sensoren laufen weiter.
  - Umgesetzt:
    - `metrics/fps.py`: `live_fps(frametimes, last_frame_at, now)` liefert `None`, wenn seit über 1 s kein Bild des Ziels kam. Die Anzeige ist dann „—“, nie 0.
    - `overlay/text.py`: `OverlayText` hat jetzt `process`, `fps`, `gpu_name` und `rows`. `fmt_fps` zeigt ganze Zahlen, unter 10 FPS eine Nachkommastelle („0,5“).
    - `overlay/window.py`: Das Fenster nimmt zusätzlich `frame_source` (`FrameCapture`) und holt im 20-Hz-Timer Status und die neuesten 2000 Frametimes.
    - Kachel von oben: Prozessname (klein, grau), FPS-Zahl groß mit „FPS“ daneben, GPU-Name, Sensorzeilen. Ohne Ziel steht „Peeky“ und „— FPS“.
    - Fehlt `PresentMon.exe`: Logfehler „PresentMon not found …“, Sensoren und Vordergrund-Erkennung laufen weiter (getestet).
  - **Änderung gegenüber M1.5:** Der GPU-Name ist nicht mehr Titel der Kachel, sondern steht als eigene Zeile über den Sensorwerten. Fehlt er, steht dort „—“.
  - Tests in `tests/metrics/test_fps.py` (`live_fps`), `tests/overlay/test_text.py`, `tests/overlay/test_window.py` (FPS erscheint, nach 1 s ohne Bild „—“) und `tests/capture/test_session.py` (fehlendes PresentMon).

**Nach Review (M2):**
- **ETW-Sitzung aufräumen:** `terminate`/`kill` beendet PresentMon hart, die ETW-Sitzung „Peeky“ lief danach weiter. Jetzt ruft `stop()` einmal `PresentMon.exe --session_name Peeky --terminate_existing_session` auf. Stürzt Peeky hart ab, räumt der nächste Start über `--stop_existing_session` auf.
- **Festgenagelter Name:** Laufen zwei Prozesse mit demselben Namen (Launcher und Spiel), wechselt das Ziel erst, wenn der aktuelle 2 s lang keine Bilder geschickt hat. Vorher sprang es bei jeder Zeile hin und her, leerte jedes Mal den Ring und flutete das Log.
- **Swapchain nach Ladebildschirm:** Verstummt die alte Swapchain und eine neue beginnt, gilt das jetzt als Wechsel und leert den Ring.
- `capture/target.py` und `capture/router.py` importieren `ForegroundProcess` nur noch für die Typprüfung (`TYPE_CHECKING`), nicht mehr pywin32 zur Laufzeit.
- `TimeoutExpired` nach `kill()` wird abgefangen und geloggt.
- **Chromium-Programme (gefunden beim ersten Lauf als Administrator):** Bei Chrome, Edge, VS Code, Discord usw. gehört das Fenster einem anderen Prozess als dem, der zeichnet. Das ist der GPU-Prozess, gleicher Exe-Name, andere PID. Gemessen: VS Code-Fenster PID 16496, Bilder von PID 18620. Peeky verwarf deshalb alle Bilder und zeigte „—“. Jetzt zählen auch Zeilen von Prozessen mit dem Namen des Ziels. Ist der Name nicht lesbar, gilt weiter nur die PID.
- **Offen, beim Lauf als Administrator prüfen:**
  - **Zeichensatz:** stdout wird mit der Windows-Codepage gelesen. Prüfen, ob ein Spiel mit Umlaut im Exe-Namen richtig heißt, sonst `encoding=` festlegen.
  - **Pufferung:** Schreibt PresentMon in Schüben von ~15–20 Zeilen, könnte ein Spiel unter ~15 FPS kurz „—“ flackern lassen. Mit einem FPS-Limit von z. B. 10 prüfen. Falls ja: Toleranz 2 s, oder `last_frame_at` aus den PresentMon-Zeitstempeln fortschreiben.
  - **Konsole als Ziel:** Das Konsolenfenster, aus dem Peeky gestartet wird (`WindowsTerminal.exe`, `conhost.exe`, `OpenConsole.exe`), ist nicht ausgeschlossen und wird beim Start Ziel. Kandidat für die Ausschlussliste.

**Tests:** `tests/metrics/test_fps.py`: 60 Abstände von 16,667 ms ergeben ≈ 60 FPS; leere Liste ergibt `None`.

**Fertig, wenn:**
- Ein Spiel oder ein Hardware-Video im Vordergrund zeigt plausible FPS und den Prozessnamen.
- Der Desktop allein zeigt „—“.
- Der geloggte Header enthält eine bekannte Frametime-Spalte. Abweichende Spaltennamen in die Aliase aufnehmen.
- Nach dem Beenden listet `logman query -ets` (Konsole als Administrator) keine Sitzung „Peeky“ mehr.

---

## M3 – Frametimes, Lows und Limit-Erkennung

**Ziel:** Das Overlay zeigt nicht nur, *wie viele* Bilder, sondern *wie gleichmäßig* und *woran es hängt*.

- [x] M3.1 `metrics/`: `low_fps(frametimes, fraction)` – bei mindestens 100 Frametimes die langsamsten `ceil(n × fraction)` (mindestens 1), deren mittlere Frametime, umgerechnet `1000 / Mittelwert`. 1%-Low mit `fraction=0.01` über die letzten 1000 Bilder, 0,1%-Low mit `fraction=0.001` über die letzten 10 000 Bilder (mindestens 1000 Bilder, sonst „—“).
  - Umgesetzt in `metrics/lows.py`: `low_fps`, `one_percent_low`, `point_one_percent_low` (über `heapq.nlargest`, `ceil` mit Toleranz 1e-9, damit 100 × 0,01 genau 1 ergibt). Tests in `tests/metrics/test_lows.py`.
  - **Abweichung:** Die angezeigten Lows werden mit `cap_to_fps` auf die aktuelle FPS begrenzt. Unter ~10 FPS hat die letzte Sekunde weniger Bilder als die 10 langsamsten, dann läge die 1%-Low rechnerisch über der FPS. Die 1%-Low wird jeden Tick gerechnet, die 0,1%-Low (10 000 Werte) nur alle 0,5 s.
  - **Abweichung im Testfall:** „≈ 91,7 FPS“ ist der Durchschnitt über alle 100 Bilder. `fps_last_second` mit 1-s-Fenster liefert 91,0 (es zählt nur 100 ms + 90 × 10 ms), der Test nutzt deshalb `window_ms=2000`.
- [x] M3.2 `metrics/`: `stutter_count(frametimes)` – ein Bild gilt als Stotterer, wenn es länger als 2 × Median der letzten 120 Bilder **und** länger als 25 ms dauert. Anzeige: Stotterer der letzten Minute.
  - Umgesetzt in `metrics/stutter.py`: `stutter_flags`, `stutter_count` und `StutterTracker`. Median über die **vorangehenden** ≤ 120 Bilder (gleitend über `bisect`), ein Urteil erst ab 10 gültigen Vorgängern.
  - **Abweichung:** Der Ring (10 000 Bilder) deckt bei 240 FPS nur ≈ 41 s ab. „Stotterer/min“ zählt deshalb der inkrementelle `StutterTracker` nach PresentMon-Zeitstempeln. Er setzt sich bei Zeitrücksprung, Zielwechsel und Ring-Leerung zurück.
- [x] M3.3 `metrics/`: `bound_state(frametimes, gpu_busy)` – Median von GPU-Busy ÷ Frametime der letzten Sekunde: ≥ 0,90 → „GPU-Limit“, ≤ 0,75 → „CPU-Limit“, dazwischen „ausgeglichen“. Fehlt GPU-Busy: `None`, Anzeige ausgeblendet.
  - Umgesetzt in `metrics/bound.py`: `BoundState` (GPU/CPU/BALANCED) und `bound_state`. Grenzen inklusive. GPU-Busy ≤ 0 gilt als fehlend, damit es kein CPU-Limit vortäuscht.
- [x] M3.4 Graph in derselben `paintEvent`: letzte 240 Frametimes, Y = Frametime in ms, skaliert auf das Fenstermaximum. Feine Linie bei 1000/Hz des Monitors (vorerst fest 16,67 ms, ab M8 echte Hz). Farbe: ruhig unter der Linie, gelblich bis 33,3 ms, darüber rot. Stotterer als kleine Markierung. `update()` nur vom 20-Hz-Timer.
  - Umgesetzt in `overlay/graph.py`: reine `graph_geometry()` plus `draw_frame_graph()`. 52 px hoch, zwischen FPS und Zeilen, das neueste Bild rechts. Die Skala reicht mindestens bis 1,25 × Referenzlinie, damit die Linie sichtbar bleibt. Die Referenzlinie ist gestrichelt (`REFERENCE_MS`). Stotterer sind kurze rote Striche oben. Neu gezeichnet wird nur bei neuem Text oder neuem Bild.
- [x] M3.5 Overlay-Zeilen: FPS, 1%-Low, 0,1%-Low, Stotterer/min, Limit-Zustand, optional PC-Latenz (wenn Spalte vorhanden).
  - Umgesetzt in `overlay/text.py` (`FrameStats`, `frame_rows`) und `overlay/frame_state.py` (`FrameState`, ohne Qt, liest den Ring einmal pro Tick). Reihenfolge: Prozess, FPS, Graph, 1%-Low, 0,1%-Low, Stotterer („N/min“), Limit, PC-Latenz, GPU-Name, Sensoren. Kommen keine Bilder: Lows/Stotterer „—“, Limit und PC-Latenz ausgeblendet, Graph leer.
  - PC-Latenz ist der Median der letzten Sekunde (`metrics/latency.py`, `pc_latency_ms`).

**Nach Review (M3):**
- **Pausen-Bilder:** Das erste Bild nach einer Pause trägt die ganze Pause als Frametime (z. B. 30 000 ms) und verdarb Lows, Stotterer und Graph für Minuten. Bilder über 1000 ms (`is_gap_frame`, dieselbe Schwelle wie „keine Bilder“) kommen nicht mehr in den Ring. `last_frame_at` und der Swapchain-Zähler sehen sie weiter. Folge: Echte Hänger über 1 s fehlen in Lows und Stotterern.
- **Ring-Generation:** `CaptureStatus.generation` zählt jedes Leeren des Rings (Ziel, Swapchain, gleicher Name mit neuer PID). Das Overlay setzt Stotterer und Lows darauf zurück, nicht nur beim Namenswechsel.
- **PresentMon-Neustart (Altlast M2):** `SwapChainPicker.add` meldet nach einem Zeitrücksprung > 5 s jetzt `True`, der Router leert den Ring. Vorher mischten sich alte und neue Sitzung.

**Tests** (`tests/metrics/`):
- 99 × 10 ms + 1 × 100 ms: Durchschnitt ≈ 91,7 FPS, 1%-Low genau 10 FPS.
- Unter 100 Bildern: 1%-Low `None`. Unter 1000: 0,1%-Low `None`.
- Ringpuffer überschreibt den ältesten Eintrag.
- Gleichmäßige 16,7 ms: 0 Stotterer. Eine 60-ms-Spitze: 1 Stotterer.
- GPU-Busy 15,9 von 16,7 ms → „GPU-Limit“; 8 von 16,7 → „CPU-Limit“.

**Fertig, wenn:** `uv run pytest` und `uv run ruff check` grün; im Overlay bewegt sich der Graph, die 1%-Low ist nie höher als die FPS.

---

## M4 – Bedienung

**Ziel:** Peeky lässt sich komplett ohne Konsole bedienen und beenden.

- [x] M4.1 `settings/`: pydantic-Modell in `%APPDATA%\Peeky\settings.json`, Schreiben atomar (Temp-Datei + `os.replace`). Fehlt die Datei oder ist sie ungültig: Vorgaben, Validierungsfehler wird geloggt.
  - Umgesetzt in `settings/model.py` und `store.py`. `Settings` ist unveränderlich (frozen), Änderungen laufen über `SettingsStore.update`. Speichern über `mkstemp` im selben Ordner, `fsync`, `os.replace`.
  - Zusätzliche Felder: `free_position` (Bruchteil des Spielraums auf dem Monitor, ohne Monitorbezug), `metrics` (Häkchen je Kennzahl), `first_run_done`.
  - **Abweichung:** Ungültige Werte fallen **einzeln** auf ihre Vorgabe zurück, der Rest bleibt (geloggt). Nur kaputtes JSON, ein Nicht-Objekt oder eine unlesbare Datei geben ganz die Vorgaben.
  Vorgaben: Overlay sichtbar, Klicks durchlassen, Ecke oben links, Abstand 24 px, Deckkraft 0,85, Skalierung 100 %, Layout „Standard“, Graph 240 Bilder, Sensoren 1000 ms, Refresh 20 Hz, kein festgenagelter Prozess, Meme-Modus aus, Psst-Hinweise an.
- [x] M4.2 `hotkeys/`: `RegisterHotKey` (pywin32) auf dem Fensterhandle des Overlays, Modifikator **Strg+Umschalt**, `WM_HOTKEY` in `nativeEvent`, kein Tastatur-Hook. Schlägt eine Registrierung fehl, läuft der Rest weiter, der Log nennt die Taste.
  - Strg+Umschalt+**F9**: Overlay ein/aus
  - Strg+Umschalt+**F10**: Klicks durchlassen ein/aus. Aus = `WindowTransparentForInput` entfernen und Fenster neu zeigen (Qt übernimmt den Flag-Wechsel erst nach `show`). Kachel ziehbar, Position wird beim Loslassen gespeichert.
  - Strg+Umschalt+**F11**: Aufnahme start/stopp (Aufnahme selbst in M5)
  - Strg+Umschalt+**F8**: Einstellungen. *(Korrektur: nicht F12 – F12 ist unter Windows für den Debugger reserviert.)*
  - Strg+Umschalt+**F7**: Benchmark (ab M5)
  - Umgesetzt in `hotkeys/keys.py` und `manager.py`, verdrahtet über `app/controller.py`. F10 und F9 speichern `click_through` bzw. `overlay_visible`, Ziehen speichert `free_position`.
  - **Abweichung:** Die Tasten hängen an einem eigenen, nie gezeigten `HotkeyWindow`, nicht am Overlay-HWND. Ein Wechsel der Window-Flags kann das native Overlay-Fenster neu anlegen, dann wären die Tasten weg. `RegisterHotKey(None, …)` wurde verworfen: Thread-Nachrichten gehen in fremden Modal-Schleifen verloren.
  - **Abweichung:** F11 und F7 werden erst mit M5 registriert, damit sie bis dahin keine fremden Tasten blockieren.
- [x] M4.3 `tray/`: `QSystemTrayIcon` mit einem per `QPainter` gezeichneten Symbol (zwei Augen, die über eine Kante schauen). Menü: Overlay ein/aus, Einstellungen, Sessions, Anzeige-Check (ab M8), Beenden. *(Neu: ohne Taskleisteneintrag ist das der einzige normale Weg zum Beenden.)*
  - Umgesetzt in `tray/icon.py` und `tray.py`. Menü: „Overlay anzeigen“, „Klicks durchlassen“ (beide abhakbar, folgen den Hotkeys), „Einstellungen…“, „Beenden“. Doppelklick öffnet die Einstellungen. `setQuitOnLastWindowClosed(False)`.
  - **Abweichung:** „Sessions“ und „Anzeige-Check“ kommen erst mit M5 bzw. M8 ins Menü.
- [x] M4.4 Layouts: „Nur FPS“, „Kompakt“ (FPS, 1%-Low, GPU-Temp), „Standard“ (alles), „Benchmark“ (große Zahlen). Position als Ecke (4 Ecken) + Abstand; Ziehen setzt eine freie Position.
  - Umgesetzt in `overlay/layouts.py`, `placement.py`, `tile.py` und `window.py` (`apply_settings`, `set_click_through`, Signal `position_dragged`).
    - „Nur FPS“: Prozess und FPS. „Kompakt“: Prozess, FPS, 1%-Low, GPU-Temp. „Standard“: alles. „Benchmark“: große FPS, 1%-Low und 0,1%-Low groß, ohne Graph und Sensoren.
    - Die Häkchen je Kennzahl (M4.6) wirken nur im Layout „Standard“. Der Prozessname steht in jedem Layout.
    - Skalierung wirkt auf Schriften, Breite, Abstände und Graph, nicht auf den Randabstand. `graph_frames` und `refresh_hz` werden übernommen.
  - **Festlegung:** Die freie Position gilt auf dem Monitor des Spiels. Zieht man die Kachel bei laufendem Spiel auf einen anderen Monitor, setzt die nächste Monitorprüfung sie mit demselben Bruchteil zurück auf den Spielmonitor.
- [x] M4.5 Overlay erscheint auf dem Monitor des Zielspiels (`MonitorFromWindow`), Qt-DPI pro Monitor beachten.
  - Umgesetzt in `display/monitor.py` (Win32) und `display/screens.py` (rein). `ForegroundProcess.hwnd` und `CaptureStatus.target_hwnd` liefern das Zielfenster. Geprüft wird alle 500 ms und sofort bei einem Zielwechsel, verschoben nur bei einem neuen Rechteck.
  - Füllt das Spiel seinen Monitor (randlos oder Vollbild), gilt das ganze Monitor-Rechteck, sonst der Arbeitsbereich.
  - Zuordnung Win32 ↔ Qt erst über den Gerätenamen, sonst über die Geometrie (Größe × devicePixelRatio). `QScreen.name()` ist unter Windows mal `\\.\DISPLAYn`, mal der Monitorname (z. B. `27G2G8`), deshalb ist der Geometrie-Abgleich nötig.
- [x] M4.6 Einstellungsdialog (normales Qt-Fenster): Häkchen je Kennzahl, Layout, Ecke, Deckkraft, Skalierung, Prozessname-Feld, Liste der Tastenkürzel als Hinweis. Öffnet sich beim ersten Start einmal.
  - Umgesetzt in `dialogs/settings_form.py` (rein) und `dialogs/settings.py`. Nicht modal, immer nur ein Dialog, die Grenzen kommen aus dem Modell. „OK“ nimmt nicht gezeigte Felder aus dem aktuellen Stand, ein inzwischen gedrückter Hotkey wird also nicht zurückgedreht.
  - Eine andere Ecke oder „Position zurücksetzen“ verwirft die gezogene Position. `first_run_done` wird schon beim Öffnen gesetzt.

**Nach Review (M4):**
- Plan und Ordnerstruktur nachgetragen. Tests `tests/overlay/test_tile.py` (gezeichnete gleich gemessene Höhe je Layout und Skalierung) und `tests/tray/test_icon.py` ergänzt.
- `settings_form.py` liest die Grenzen ohne Import von `annotated_types` (keine direkte Abhängigkeit).
- Bekannt: `SensorThread.set_interval_s` wirkt erst nach der laufenden Wartezeit (bis 10 s). Der Dialog bietet das Feld noch nicht an.

**Tests:** `tests/settings/`: kaputte JSON → Vorgaben; Speichern + Laden ergibt dasselbe Modell; unbekannte Felder werden ignoriert.

**Fertig, wenn:** F9 blendet aus/ein; Ziehen merkt sich die Stelle nach Neustart; Tray → Beenden beendet Peeky **und** PresentMon (Task-Manager prüfen); Layoutwechsel wirkt sofort.

---

## M5 – Sessions, Benchmark und Auswertung

**Ziel:** Spielsitzungen aufnehmen und später vergleichen.

- [x] M5.1 `recording/`: SQLite `%APPDATA%\Peeky\sessions.db`. Tabellen `Sessions` (Id, Prozessname, Art [Aufnahme/Benchmark], Start, Ende, Bildanzahl, Notiz), `FrameSamples` (SessionId, Zeitversatz ms, Frametime ms, GPU-Busy ms), `SensorSamples` (SessionId, Zeit, Sensorwerte). WAL-Modus.
  - Umgesetzt in `recording/database.py` (`SessionDatabase`). WAL, Fremdschlüssel, eine Sperre, damit Schreibthread und Dialog dieselbe Datei nutzen.
  - **Abweichung:** Tabellen- und Spaltennamen sind Englisch (`sessions`, `frame_samples`, `sensor_samples`, `kind` mit `recording`/`benchmark`). Die Oberfläche zeigt „Aufnahme“ und „Benchmark“.
- [x] M5.2 Aufnahme: Lesethread legt `FrameSample` per `put_nowait` in eine `queue.Queue(maxsize=8192)`, nur bei laufender Aufnahme. Volle Queue: verwerfen, zählen, loggen, Pipe weiterlesen. Schreibthread: einmal pro Sekunde Batch in einer Transaktion + eine Sensorzeile.
  - Umgesetzt in `recording/writer.py` (`SessionRecorder`), eingehängt über `FrameSink` in `capture/router.py`. Strg+Umschalt+F11 startet und stoppt. Der Prozessname ist das aktuelle Ziel, sonst „Peeky“.
  - **Abweichung:** Volle Queue zählt jedes verworfene Bild sofort, loggt die Zahl aber einmal pro Schreibvorgang, nicht pro Bild. Lückenbilder (Frametime über 1000 ms) kommen nicht in die Aufnahme, dieselbe Regel wie beim Ring. Bild-Zeitversatz ist die PresentMon-Zeit ab dem ersten Bild; die Sensorzeit ist `offset_ms` ab Aufnahmebeginn, keine Wanduhr.
- [x] M5.3 `metrics.summarize(samples)`: Dauer, Ø FPS, 1%-Low, 0,1%-Low, Stotterer/min, Limit-Anteile, max. GPU-/CPU-Temperatur. Overlay und Auswertung nutzen dieselbe Funktion.
  - Umgesetzt in `metrics/summary.py`. Ø FPS ist Bildanzahl geteilt durch die Dauer. Die 1%- und 0,1%-Low gelten über die ganze Session (`low_fps`, ab 100 bzw. 1000 Bildern), nicht über das rollierende Fenster der Live-Kachel. Limit-Anteile sind Sekunden-Abschnitte. `recording/samples.py` baut aus den gespeicherten Zeilen die Eingabe für `summarize`.
  - **Abweichung:** Die Live-Kachel bleibt das rollierende Fenster (letzte Sekunde, letzte 1000/10 000 Bilder, Stotterer der letzten Minute). Dieselbe Funktion nutzen der Benchmark-Abschluss im Overlay und der Auswertungsdialog. Eine normale Aufnahme zeigt im Dialog deshalb die Werte der ganzen Sitzung, nicht die letzte Live-Zahl.
- [x] M5.4 Benchmark: Strg+Umschalt+F7 startet 3-2-1-Countdown im Overlay, nimmt genau 60 s auf (Dauer einstellbar), zeigt danach 10 s lang die Zusammenfassung im Overlay.
  - Umgesetzt in `recording/benchmark.py` (`BenchmarkDriver`). Der bestehende 20-Hz-Timer der Kachel treibt den Ablauf. Einstellung `benchmark_seconds` (Vorgabe 60, 10–600) im Einstellungsdialog. F7 und F11 sind registriert.
  - **Abweichung:** Start und Stopp liegen auf dem nächsten Tick, die Aufnahme ist also 60 s plus höchstens ein Tick (bei 20 Hz unter 50 ms). Ein zweites F7 bricht ab, F11 ist während des Benchmarks wirkungslos, und ein laufender manueller Mitschnitt blockiert F7. Ist das Overlay aus, wird es eingeblendet.
- [x] M5.5 Auswertungsdialog: Sessionliste (Spiel, Art, Datum, Dauer, FPS, 1%-Low), Auswahl zeichnet verdichteten Frametime-Graph (`QPainter`, jeder n-te Punkt + Maxima je Abschnitt, damit Spitzen nicht verschwinden). Zwei Sessions markieren → Vergleich nebeneinander. Löschen und Notiz.
  - Umgesetzt in `dialogs/sessions.py`, `session_graph.py` und `session_data.py` (`condense_frames`). Tray-Menü „Sessions…“. Eine Auswahl zeigt den Graph und die Auffälligkeiten, zwei Auswahl die beiden Graphen nebeneinander, mehr als zwei einen Hinweis. Notiz nur bei genau einer Session, Löschen für die ganze Auswahl.
- [x] M5.6 Auffälligkeiten in der Auswertung: Zeitpunkte mit Stotter-Häufungen, Abschnitte mit Taktabfall bei hoher Temperatur (Text wie „bei 23:14 fiel der GPU-Takt um 18 % bei 84 °C“).
  - Umgesetzt in `metrics/findings.py`. Eine Häufung sind mindestens 3 Stotterer mit höchstens 2 s Abstand: „Stotter-Häufung bei 00:12 (3 Stotterer)“. Ein Taktabfall ist mindestens 15 % unter dem höchsten GPU-Takt der Session, bei mindestens 80 °C, über mindestens zwei Sensorzeilen.
- [x] M5.7 CSV-Export einer Session (Frametimes + Sensoren) über den Dialog.
  - Umgesetzt in `recording/export.py`, Knopf „CSV exportieren…“. Eine Datei, UTF-8 mit BOM, Komma, Dezimalpunkt. Spalte `art` ist „Bild“ oder „Sensor“.

**Nach Review (M5):** pytest 534 bestanden, ruff ohne Befund. Keine der neuen Dateien mischt zwei Themen. Die Live-Kachel und die Session-Zusammenfassung bleiben bewusst zwei Messungen; Benchmark-Overlay und Dialog teilen sich `summarize`.

**Tests:** `tests/recording/` mit Datenbank in `tmp_path`: Session schreiben, lesen, `summarize` stimmt mit direkt berechneten Werten überein; CSV-Export hat Header + richtige Zeilenzahl. Dazu Phasen des Benchmarks, Auffälligkeiten und der Dialog ohne echtes Spiel.

**Fertig, wenn:** Aufnahme mit Spiel/Video, stoppen, Dialog zeigt dieselben Kennzahlen wie das Overlay; Benchmark läuft 60 s und erscheint als „Benchmark“; zwei Läufe lassen sich vergleichen. Die Kennzahlen im Dialog sind die der ganzen Sitzung (siehe M5.3); die 10-s-Zusammenfassung nach einem Benchmark und die Zeile im Dialog müssen übereinstimmen.

---

## M6 – Release v0.1

**Ziel:** Eine Exe, die ein Freund ohne Python starten kann.

- [ ] M6.1 `peeky.spec`: `--onefile --windowed --uac-admin`, Name `Peeky`, Symbol aus dem Tray-Logo als `.ico`. `PresentMon.exe` und alle `vendor/*.dll` als Binärdaten, zur Laufzeit über `sys._MEIPASS`. Ausgabe `dist/Peeky.exe`. Hinweis in der README: Onefile-Exes werden manchmal fälschlich vom Virenscanner gemeldet.
- [ ] M6.2 README fertig, Gliederung: Was Peeky ist (PresentMon liest Bildereignisse, keine Injektion) · Voraussetzungen (Windows 10/11 x64, Administrator, PawnIO optional für CPU-Temperatur; keine .NET-Installation nötig) · Entwickeln (`scripts/fetch_vendor.ps1`, `uv sync`, Konsole als Admin, `uv run pytest`, `uv run ruff check`, `uv run peeky`) · Bauen (`uv run pyinstaller peeky.spec`, Größe 80–120 MB) · Tastenkürzel · Speicherorte · Definition FPS, 1%-/0,1%-Low, Stotterer, Limit · Projektbaum · Grenzen (Overlay unsichtbar im exklusiven Vollbild → randloses Fenster nutzen; ohne Present-Zeilen keine FPS; liegen gebliebene PresentMon-Sitzung „Peeky“ wird beim Start beendet) · Lizenzen.
- [ ] M6.3 Versionsnummer `0.1.0` in `pyproject.toml`, im Tray-Menü „Über Peeky“ anzeigen.

**Fertig, wenn:** `dist/Peeky.exe` startet per Doppelklick mit UAC-Abfrage, zeigt Sensoren und FPS, Beenden über Tray räumt PresentMon auf. Repository/Commit nur auf ausdrückliche Bitte.

---

## M7 – Gaming-Extras

**Ziel:** Peeky meldet sich, wenn etwas passiert – „psst“.

- [ ] M7.1 `notify/`: kleine Hinweisblase unter der Kachel, 4 s sichtbar, höchstens ein Hinweis pro 30 s je Art. Auslöser (alle einzeln abschaltbar):
  - 1%-Low fällt unter 50 % der Ø-FPS der letzten Minute
  - GPU ≥ 83 °C oder CPU ≥ 90 °C (Schwellen einstellbar)
  - Throttling-Verdacht: GPU-Last > 90 %, Temperatur ≥ Schwelle, Takt < 90 % des Session-Maximums
  - VSync erkannt (Sync-Intervall > 0), PresentMon verloren, Overlay vermutlich unsichtbar (siehe M8.4)
- [ ] M7.2 Meme-Modus (Vorgabe aus): Hinweise in Slang, z. B. „fps fell off 💀“, „GPU is cooking fr“, „1% lows are mid“, „peeky saw that frame drop 👀“. Texte in einer Liste in `notify/`, zufällig gewählt.
- [ ] M7.3 Spielprofile in `settings/`: pro Prozessname Layout, Ecke, Hinweise, später Randlos automatisch (M8). Profil wird beim Prozesswechsel aktiv; „Profil für dieses Spiel speichern“ im Tray-Menü.
- [ ] M7.4 Spielzeit-Erinnerung (Vorgabe aus): nach einstellbarer Zeit (z. B. 2 h) ein Hinweis „touch grass?“ bzw. sachlich „Du spielst seit 2 Stunden“.
- [ ] M7.5 Autostart (Vorgabe aus): Schalter in den Einstellungen legt eine Aufgabenplanung an (`schtasks /Create /TN Peeky /SC ONLOGON /RL HIGHEST /TR "<Pfad>\Peeky.exe"`), damit beim Anmelden keine UAC-Abfrage kommt; Ausschalten löscht sie.

**Tests:** Auslöselogik als reine Funktionen in `metrics/`/`notify/` testen (Throttling-Erkennung, Abklingzeit 30 s, Profilauswahl nach Prozessname).

**Fertig, wenn:** Hinweise erscheinen bei künstlich erzeugten Bedingungen (z. B. FPS-Limit im Spiel stark senken), Meme-Modus wechselt die Texte, Profil greift beim Spielwechsel.

---

## M8 – Anzeige-Check

**Ziel:** Ein Dialog, der zeigt, ob das Overlay im Spiel sichtbar ist und die Messung stimmt, und von außen fixt, was fixbar ist.

- [ ] M8.1 `display/`: Bildwiederholrate des Monitors, auf dem das Spiel läuft (`EnumDisplaySettings` mit `ENUM_CURRENT_SETTINGS`, `DisplayFrequency`). Ab jetzt nutzt der Graph diese Hz.
- [ ] M8.2 Randlos erzwingen, damit das Overlay sichtbar bleibt: beim Zielfenster `WS_CAPTION | WS_THICKFRAME | WS_SYSMENU | WS_MINIMIZEBOX | WS_MAXIMIZEBOX` und die Rand-Ex-Stile entfernen, `SetWindowPos` auf das Monitor-Rechteck mit `SWP_FRAMECHANGED`. Originalstil und -rechteck merken, Knopf „Zurücksetzen“. Funktioniert nur, wenn das Spiel im Fenstermodus läuft – exklusives Vollbild lässt sich von außen nicht umstellen; dann Hinweis.
- [ ] M8.3 VSync-Erkennung (`metrics/`, rein): Sync-Intervall-Spalte > 0 oder FPS dauerhaft ≈ Hz → Hinweis „VSync ist an – FPS sind auf die Hz begrenzt“.
- [ ] M8.4 Vollbild-Hinweis: meldet PresentMon den Present-Modus „Hardware: Legacy Flip“ bzw. „Legacy Copy“, ist das Spiel wahrscheinlich exklusiv im Vollbild und das Overlay unsichtbar → Hinweis „auf Randloses Fenster stellen“. Heuristik, im Log vermerken.
- [ ] M8.5 Dialog „Anzeige-Check“ (Tray-Menü), Beispiel:
  ```
  Anzeige-Check
   ✅ Monitor: 144 Hz
   ✅ Randloses Fenster                [Randlos erzwingen]
   ⚠️ VSync ist an                     FPS auf 144 begrenzt
   ✅ Kein exklusives Vollbild
   [ Alles Fixbare fixen ]
  ```

**Tests:** VSync-Erkennung aus Beispielzeilen, Vollbild-Heuristik aus Present-Modi, Stilberechnung für Randlos als reine Funktion (Bitmasken).

**Fertig, wenn:** Ein Spiel im Fenstermodus wird per Knopf randlos und lässt sich zurücksetzen; der Dialog zeigt für ein echtes Spiel plausible Werte.

---

## Später – Peeky Scale (eigenes Projekt)

Räumliches Upscaling wie FSR 1 über Fenster-Capture: C++ mit Direct3D 11, Windows Graphics Capture, FSR-1-Shader (MIT), Vollbildfenster über dem Spiel. Eigenes Repository; Peeky misst dabei die zusätzliche Latenz. Kein Teil dieses Plans.

## Bewusst nicht

* Frame-Generation (Forschungsniveau).
* Motion Blur, ReShade-Shader, ReShade-Add-ons, FPS-Limiter im Spiel. *(Peeky Blur und PeekyBridge wurden am 2026-11-27 gestrichen.)*
* Peeky injiziert selbst Code in Spiele.
* Netzwerkfunktionen (Update-Prüfung, Telemetrie).

---

## Korrekturen gegenüber dem alten Plan (für die bestehende Todo-Liste)

1. **FPS-Berechnung:** aus der Summe der neuesten Frametimes bis 1000 ms, nicht aus Ankunftszeiten der Zeilen (Pipe liefert in Schüben). → M2.2
2. **.NET:** Ziel ist keine zusätzliche .NET-Installation: pythonnet mit dem eingebauten .NET Framework, `net472`-DLL plus **alle** Abhängigkeiten nach `vendor/`. Ein Lade-Test entscheidet; Rückfallweg ist .NET 8. Die heutige `vendor/`-DLL (net8.0, ohne Abhängigkeiten) reicht in keinem Fall. → M0.13, README
3. **Tastenkürzel:** alle mit Strg+Umschalt; Einstellungen auf **F8** statt F12 (F12 ist für den Debugger reserviert). → M4.2
4. **Tray-Symbol** fehlte: ohne Taskleisteneintrag gab es keinen normalen Weg zum Beenden. → M4.3
5. **Zusätzliche Spalten** (Sync-Intervall, Present-Modus, GPU-Busy, PC-Latenz) gleich im Parser mitlesen, optional. → M2.3
6. **Aufnahme-Queue** mit `put_nowait`, damit der Lesethread nie blockiert. → M5.2
7. **0,1%-Low, Stotterer, CPU-/GPU-Limit** ergänzt. → M3
8. **Exklusives Vollbild:** Overlay ist dort unsichtbar; Hinweis statt stiller Fehler. → M8.4, README
9. **GitHub-Repository** nur auf ausdrückliche Bitte, wie Commits. → M6
10. Die alten Phasen 2–7 sind jetzt M1–M6; die Aufgaben-IDs ersetzen die bisherigen Todo-Texte.
11. **Ordnerstruktur (nach M1):** Jedes Modul ist ein Ordner, die Tests spiegeln den Quellbaum. Umgezogen sind:
    * `main.py` → aufgeteilt in `app/main.py`, `app/logs.py` und `app/paths.py`.
    * `metrics.py` → `metrics/snapshot.py`.
    * `overlay.py` → `overlay/window.py`.
    * `formatting.py` → `overlay/text.py`.
    * `vendor_dir()` → von `sensors/lhm.py` nach `app/paths.py`, weil ab M2 auch PresentMon `vendor/` braucht.
    * Künftige Module sind schon als leere Ordner angelegt. → „Ordnerstruktur“
12. **Peeky Blur gestrichen (2026-11-27):** Shader (`reshade/PeekyBlur.fx`), PeekyBridge-Add-on, `bridge/`, die alten Meilensteine M9–M11, Strg+Umschalt+B, HDR-Prüfung und `recommend_blur` entfallen. M8 heißt jetzt „Anzeige-Check“ und behält nur, was dem Overlay selbst dient (Hz, Randlos, VSync-, Vollbild-Hinweis).

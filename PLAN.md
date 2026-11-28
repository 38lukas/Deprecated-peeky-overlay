# Peeky – Gesamtplan

Aufgaben haben IDs (`M8.3`). Erledigtes ist `[x]`. Ein Meilenstein ist fertig, wenn seine Tests grün sind und die Punkte unter „Fertig, wenn“ geprüft sind.

Abgeschlossene Meilensteine nennen nur das Verhalten, an das sich späterer Code halten muss. Offene Meilensteine sind die Vorgabe für die Umsetzung.

## Überblick

Sichtbarer Name, Fenstertitel und Exe: `Peeky` / `Peeky.exe`. Paket: `peeky` unter `src/peeky/`. Einstellungen, Logs, Sessions und Themes: `%APPDATA%\Peeky\`. PresentMon-Sitzung: `Peeky`.

Oberfläche und README auf Deutsch. Code, Typen und Dateinamen auf Englisch.

PresentMon schreibt CSV auf stdout. Ein Lesethread und ein Sensorthread füllen Ring und Snapshot. Der Qt-Thread liest beides im 20-Hz-Timer, rechnet und zeichnet. Pro Bild gibt es kein Qt-Signal. Die Aufnahme hängt an einer Queue, nicht am Timer.

| # | Meilenstein | Status |
|---|---|---|
| M0 | Fundament | erledigt |
| M1 | Sensoren | erledigt |
| M2 | FPS live | erledigt |
| M3 | Frametimes, Lows, Limit | umgesetzt, Prüfung offen |
| M4 | Bedienung | umgesetzt, Prüfung offen |
| M5 | Sessions und Benchmark | umgesetzt, Prüfung offen |
| M6 | Release v0.1 | umgesetzt, Prüfung offen |
| M7 | Gaming-Extras | umgesetzt, Prüfung offen |
| M8 | Aussehen | offen |
| M9 | Anzeige-Check | offen |

Als Nächstes M8 oder M9, unabhängig voneinander. M8.8 kann ein Theme wählen, weil M7.3 fertig ist. Die Farbschwelle „FPS ≥ Hz“ (M8.4) nutzt bis M9.1 die feste Vorgabe 60.

## Rahmen

- Python 3.13 (`requires-python = ">=3.13,<3.14"`). uv, Befehle über `uv run`.
- PresentMon 2.4.x, Konsole, MIT. Spalten nach Namen, Aliase in M2. Kein `--restart_as_admin` (die stdout-Pipe reißt ab).
- LibreHardwareMonitorLib ≥ 0.9.6, MPL-2.0, über pythonnet `netfx` und `vendor/` aus `runtimes/win-x64/lib/net472/` samt Abhängigkeiten. Keine extra .NET-Installation, kein Treiber. CPU-Temperatur bleibt leer, solange PawnIO fehlt.
- In der Exe liegt `vendor/` unter `sys._MEIPASS/vendor`.
- Administrator: PresentMon (ETW) und LibreHardwareMonitor. Die Exe fordert die Rechte mit `--uac-admin` an.
- Pakete: PySide6, pythonnet, psutil, pywin32, pydantic, loguru. Dev: pytest, ruff, pyinstaller.
- Peeky liest nur. Keine Injektion, keine Shader, kein FPS-Limiter, keine Tastendrücke ins Spiel, keine Tastatur-Hooks (nur `RegisterHotKey`), kein Netzwerk.

## Ordner und Regeln

Jedes Modul ist ein Ordner unter `src/peeky/`. Tests spiegeln den Baum: `src/peeky/sensors/lhm.py` → `tests/sensors/test_lhm.py`. pytest mit `--import-mode=importlib`, Testordner ohne `__init__.py`.

```
src/peeky/
  app/          main.py · logs.py · paths.py · controller.py · autostart.py
  metrics/      snapshot.py · frames.py · ring.py · fps.py · lows.py · stutter.py · bound.py · latency.py · summary.py · findings.py · vsync.py · present_mode.py · display_watch.py
  sensors/      system.py · lhm.py · thread.py
  overlay/      text.py · window.py · tile.py · frame_state.py · graph.py · layouts.py · placement.py · bubble.py · render_cache.py · outline.py
  capture/      parser.py · presentmon.py · target.py · router.py · session.py
  settings/     model.py · store.py · profiles.py
  hotkeys/      keys.py · manager.py
  tray/         icon.py · tray.py · about.py
  dialogs/      settings.py · settings_form.py · hints.py · sessions.py · session_data.py · session_graph.py · display_check.py · display_check_data.py
  recording/    database.py · writer.py · benchmark.py · samples.py · export.py
  notify/       triggers.py · gate.py · texts.py · playtime.py · session.py
  display/      screens.py · monitor.py · rates.py · refresh.py · styles.py · borderless.py
```

Geplant, anlegen erst mit Inhalt:

- M8: `settings/style.py`, `themes.py`, `theme_store.py`; `overlay/style.py`, `thresholds.py`, `contrast.py`, `sample.py`, `render_cache.py`; `dialogs/appearance.py`, `appearance_form.py`, `preview.py`

| Ort | Inhalt |
|---|---|
| `app/` | Start, Log, Pfade (`%APPDATA%\Peeky`, `vendor/`), `AppController` ohne Qt. Kein `__init__`-Weiterreichen. |
| `metrics/` | Rein: Daten und Rechnungen. Kein Qt, kein PresentMon, kein pythonnet, kein Windows. |
| `sensors/` | psutil und Vordergrund (`system.py`), LHM (`lhm.py`), Sensorthread (`thread.py`, einziger .NET-Zugriff). |
| `overlay/` | Rein: `text.py`, `frame_state.py`, `layouts.py`, `placement.py`, ab M8 `style.py`, `thresholds.py`, `contrast.py`. Qt: `window.py`, `tile.py`, `graph.py` (Geometrie davon getrennt). |
| `capture/` | PresentMon, Parser, Ziel. Rein: `target.py`. |
| `settings/` | pydantic, feldweise Reparatur, atomares Speichern. |
| `hotkeys/` | Rein: `keys.py`. `RegisterHotKey` auf verstecktem `HotkeyWindow`. |
| `dialogs/` | Rein: `settings_form.py`, `session_data.py`, ab M8 `appearance_form.py`, ab M9 `display_check_data.py`. |
| `recording/` | SQLite, Queue, Benchmark, CSV. |
| `display/` | Rein: `screens.py`, `rates.py`, `styles.py`. Win32: `monitor.py`, `refresh.py`, `borderless.py`. |

Regeln für jede Aufgabe:

- Eine Datei, ein Thema. Richtwert 250–300 Zeilen; darüber an einer natürlichen Naht teilen. Dateinamen oben sind der Schnitt, die Umsetzung darf ihn an derselben Naht anders legen.
- Reine Logik getrennt von Hardware, Prozessen und Fenstern.
- Jedes `__init__.py` außer `app/` reicht die öffentlichen Namen weiter. `monkeypatch` zielt auf das Modul, das den Namen benutzt (`peeky.sensors.system.psutil`).
- Neue Dateien hier im Baum eintragen.
- Fehlende Messwerte sind `None` und werden „—“. Ein gemessenes 0 bleibt 0. NaN und ±inf sind fehlend.

---

## M0 – Fundament ✅

- [x] uv-Projekt, Python 3.13, Ruff (Zeilenlänge 100, py313), pytest, loguru unter `%APPDATA%\Peeky\logs\peeky.log` (täglich, 7 Dateien).
- [x] Rahmenloses, durchsichtiges, immer oberes Werkzeugfenster, `WindowTransparentForInput`, `WA_ShowWithoutActivating`, Start bei 24/24. Nicht in Alt+Tab, Klicks gehen durch.
- [x] `pythonnet.load("netfx")` mit dem net472-Build lädt ohne Binding-Redirects. Der .NET-8-Rückfallweg entfällt. `vendor/` enthält die transitiven DLLs flach; `System.Management` kommt aus dem Framework.

## M1 – Sensoren ✅

- [x] `SensorSnapshot` (frozen): `cpu_load_percent`, `cpu_temp_c`, `gpu_name`, `gpu_load_percent`, `gpu_temp_c`, `gpu_clock_mhz`, `vram_used_gb`, `vram_total_gb`, `ram_used_gb`, `ram_total_gb`, `timestamp` (`time.monotonic()`). VRAM und RAM in GB. Leerer Snapshot: `SensorSnapshot()`.
- [x] psutil: CPU-Last (erster Aufruf im Konstruktor verworfen), RAM = gesamt − verfügbar, GB = 1024³. `foreground_process()` → `ForegroundProcess(pid, name, hwnd)` oder `None`. Name unlesbar: PID bleibt, `name` ist `None`.
- [x] LHM nur im Thread `peeky-sensors` (`start` / `stop` / `snapshot`). `read()` ruft `Update()` einmal auf, Intervall aus den Einstellungen (Vorgabe 1 s). `stop()` weckt sofort und wartet bis 5 s. `start()` nach `stop()` ist erlaubt.
- [x] Auswahl in `pick_lhm_values`: CPU-Temperatur `Core (Tctl/Tdie)`, dann `CPU Package`, `Core (Tdie)`, `Core (Tctl)`, `CPU Cores`, `Core Average`. GPU mit dem meisten VRAM, Gleichstand Nvidia vor AMD vor Intel. GPU-Last `GPU Core`, sonst `D3D 3D`. Takt `GPU Core`. VRAM `GPU Memory Used/Total` (MB → GB), sonst `D3D Dedicated Memory`. Temperatur ≤ 0 fehlt. GPU-Temperatur: erste passende, nicht Hot Spot und nicht Speicher.
- [x] Fehlt LHM, bleiben CPU-Last und RAM. Fehler in `read()`: LHM-Felder dieses Durchlaufs `None`, Thread läuft weiter. Snapshot älter als 3 s (`STALE_AFTER_S`): Anzeige „—“.
- [x] GPUs gleichen Namens sind eine Karte. Ohne `GPU Memory Total` kann eine iGPU mit viel reserviertem Speicher die dGPU verdrängen.

## M2 – FPS ✅

- [x] `FrameSample`: `timestamp_s`, `frametime_ms`, `gpu_busy_ms`, `sync_interval`, `present_mode`, `pc_latency_ms`. Optionale Felder `None`, wenn die Spalte fehlt.
- [x] `RingBuffer`: feste Kapazität 10 000, threadsicher, `append` / `extend` / `latest(n)` (älteste zuerst) / `clear` / `len`.
- [x] `fps_last_second`: neueste Frametimes aufsummieren, bis 1000 ms erreicht sind; das überschreitende Bild zählt; FPS = Anzahl × 1000 / Summe. Weniger als eine Sekunde: vorhandene Bilder. Frametimes ≤ 0, NaN, inf überspringen.
- [x] Parser (`CsvLayout`): Pflicht `Application`, `ProcessID`, `SwapChainAddress`, Frametime (`MsBetweenPresents`, `msBetweenPresents`, `FrameTime`), Zeit (`CPUStartTime`, `CPUStartTimeInSeconds`, `TimeInSeconds` in Sekunden, sonst `CPUStartTimeInMs`, `TimeInMs`). Optional `SyncInterval`, `PresentMode`, `MsGPUBusy` (`GPUBusy`), `MsPCLatency` (`PCLatency`). Verwerfen: falsche Spaltenzahl, `NA`, Frametime ≤ 0, NaN/inf, unlesbare PID, wiederholter Header. Header ohne Frametime: `HeaderError`. Echter Header von 2.4.1: Zeit in Millisekunden, `MsPCLatency` nur mit `--track_pc_latency`.
- [x] `PresentMon.exe --output_stdout --no_console_stats --session_name Peeky --stop_existing_session`, `CREATE_NO_WINDOW`, Zeile für Zeile. `stop()`: `terminate`, 2 s, sonst `kill`, danach einmal `--terminate_existing_session`. Job mit `KILL_ON_JOB_CLOSE`. Unerwartetes Ende: nach 5 s ein Neustart; lief der Prozess ≥ 60 s, ist der nächste Neustart wieder erlaubt. Sonst aufgeben. Callback-Fehler stoppen das Lesen nicht. Fehlt die Exe: Logfehler, Sensoren laufen weiter.
- [x] Ziel alle 250 ms. Ausgeschlossen und damit nie ein Zielwechsel: `dwm.exe`, `csrss.exe`, `explorer.exe`, `ApplicationFrameHost.exe`, `TextInputHost.exe`, `ShellExperienceHost.exe`, `Peeky.exe`, eigener Python-Prozess. Name unlesbar gilt als spielbar. Swapchain mit den meisten Bildern der letzten Sekunde, Wechsel nur bei strikt mehr Bildern. Ring leer bei Namenswechsel, Swapchain-Wechsel, neuer PID und PresentMon-Zeitrücksprung über 5 s (`CaptureStatus.generation`). Festgenagelter Name: andere PID erst nach 2 s ohne Bilder. Zeilen zählen, wenn der Prozessname zum Ziel passt (GPU-Prozess von Chromium).
- [x] `live_fps` ist `None`, wenn seit über 1 s kein Bild des Ziels kam. Anzeige dann „—“.

## M3 – Frametimes ✅ (Prüfung offen)

- [x] `low_fps(frametimes, fraction)`: mindestens 100 Werte, die langsamsten `ceil(n × fraction)` (mindestens 1, Toleranz 1e-9), FPS = 1000 / deren Mittel. 1%-Low über die letzten 1000 (`0.01`), 0,1%-Low über die letzten 10 000 (`0.001`, sonst `None` unter 1000). Anzeige per `cap_to_fps` auf die aktuelle FPS begrenzt. 0,1%-Low nur alle 0,5 s.
- [x] Stotterer: länger als 2 × Median der vorangehenden ≤ 120 Bilder und länger als 25 ms, Urteil erst ab 10 Vorgängern. `StutterTracker` zählt nach PresentMon-Zeit und setzt sich bei `generation` zurück. Anzeige: Stotterer der letzten Minute.
- [x] `bound_state`: Median GPU-Busy ÷ Frametime der letzten Sekunde. ≥ 0,90 GPU-Limit, ≤ 0,75 CPU-Limit, dazwischen ausgeglichen, Grenzen inklusive. GPU-Busy fehlt oder ≤ 0: `None`, Zeile aus.
- [x] Graph in derselben `paintEvent`: letzte 240 Frametimes, neuestes rechts, Höhe 52 px (skaliert mit). Skala mindestens 1,25 × Referenz. Referenzlinie gestrichelt bei 16,67 ms bis M9.1. Farben fest bis M8.4: ruhig unter der Linie, gelblich bis 33,3 ms, darüber rot. Stotterer als kurze rote Striche. Neuzeichnen nur bei neuem Text oder neuem Bild.
- [x] Zeilen: Prozess, FPS, Graph, 1%-Low, 0,1%-Low, Stotterer (`N/min`), Limit, PC-Latenz (Median der letzten Sekunde), GPU-Name, Sensoren. Ohne Bilder: Lows und Stotterer „—“, Limit und PC-Latenz aus, Graph leer.
- [x] Bilder über 1000 ms (`is_gap_frame`) kommen nicht in den Ring. `last_frame_at` und der Swapchain-Zähler sehen sie. Hänger über 1 s fehlen deshalb in Lows und Stotterern.

**Fertig, wenn:** Im Overlay bewegt sich der Graph, die 1%-Low ist nie höher als die FPS.

## M4 – Bedienung ✅ (Prüfung offen)

- [x] `Settings` frozen, Änderungen über `SettingsStore.update`. Speichern atomar (`mkstemp`, `fsync`, `os.replace`). Ungültige Felder einzeln auf die Vorgabe, Rest bleibt. Kaputtes JSON, kein Objekt oder unlesbare Datei: ganz die Vorgaben. Unbekannte Felder ignorieren.
- [x] Vorgaben: Overlay sichtbar, Klicks durch, Ecke oben links, Abstand 24 px, Deckkraft 0,85, Skalierung 100 %, Layout „Standard“, Graph 240, Sensoren 1000 ms, Refresh 20 Hz, kein festgenagelter Prozess, Meme aus, Psst an. Dazu `free_position` (Bruchteil des Spielraums, ohne Monitorbezug), `metrics`, `first_run_done`. `benchmark_seconds` kommt aus M5 (60, Grenzen 10–600).
- [x] Tasten an einem nie gezeigten `HotkeyWindow`, Modifikator Strg+Umschalt. Fehlschlag einer Taste: Rest läuft, Log nennt die Taste. F9 Overlay ein/aus, F10 Klicks durch (danach `show`, Kachel ziehbar), F8 Einstellungen, F11 Aufnahme, F7 Benchmark. F6 kommt erst mit M8.
- [x] Layouts: „Nur FPS“ (Prozess, FPS), „Kompakt“ (dazu 1%-Low, GPU-Temp), „Standard“ (alles; Häkchen nur hier), „Benchmark“ (FPS, 1%-Low, 0,1%-Low groß, ohne Graph und Sensoren). Prozessname in jedem Layout. Skalierung auf Schriften, Breite, Abstände und Graph, nicht auf den Randabstand.
- [x] Freie Position gilt auf dem Monitor des Spiels. Ein Zug auf einen anderen Monitor wird bei der nächsten Prüfung mit demselben Bruchteil auf den Spielmonitor zurückgesetzt. Andere Ecke oder „Position zurücksetzen“ verwirft die freie Position.
- [x] Monitor des Zielfensters alle 500 ms und bei Zielwechsel, verschieben nur bei neuem Rechteck. Füllt das Fenster den Monitor, gilt das ganze Rechteck, sonst der Arbeitsbereich. Win32 ↔ Qt erst über den Gerätenamen, sonst über Größe × devicePixelRatio.
- [x] Einstellungsdialog nicht modal, nur eine Instanz, Grenzen aus dem Modell. „OK“ behält nicht gezeigte Felder vom aktuellen Stand. `first_run_done` beim Öffnen. Erster Start öffnet den Dialog einmal.
- [x] Tray: gezeichnetes Symbol, Menü „Overlay anzeigen“, „Klicks durchlassen“, „Einstellungen…“, „Sessions…“, „Beenden“. Doppelklick öffnet die Einstellungen. `setQuitOnLastWindowClosed(False)`. „Anzeige-Check“ kommt mit M9. „Über Peeky“ steht im Menü.

**Fertig, wenn:** F9 blendet aus und ein. Die gezogene Stelle bleibt nach einem Neustart. Tray → Beenden beendet Peeky und PresentMon. Ein Layoutwechsel wirkt sofort.

## M5 – Sessions ✅ (Prüfung offen)

- [x] SQLite `%APPDATA%\Peeky\sessions.db`, WAL, eine Sperre. Tabellen englisch: `sessions` (`kind` = `recording` oder `benchmark`), `frame_samples`, `sensor_samples`. Die Oberfläche sagt „Aufnahme“ und „Benchmark“.
- [x] Lesethread: `put_nowait` in `queue.Queue(maxsize=8192)`, nur während der Aufnahme. Volle Queue: Bild verwerfen, Zahl einmal pro Schreibvorgang loggen, Pipe weiterlesen. Schreibthread: einmal pro Sekunde ein Batch und eine Sensorzeile. Lückenbilder (über 1000 ms) werden nicht gespeichert. Bild-Zeitversatz ab dem ersten Bild, Sensorzeit ab Aufnahmebeginn.
- [x] `summarize`: Dauer, Ø FPS (Bilder ÷ Dauer), 1%-Low und 0,1%-Low über die ganze Session (ab 100 bzw. 1000 Bildern), Stotterer/min, Limit-Anteile je Sekundenabschnitt, max. GPU- und CPU-Temperatur. Die Live-Kachel bleibt das rollierende Fenster. Benchmark-Abschluss und Auswertungsdialog nutzen `summarize`.
- [x] F7: Countdown 3-2-1 im Overlay, Aufnahme `benchmark_seconds`, danach 10 s Zusammenfassung. Der 20-Hz-Timer treibt den Ablauf. Zweites F7 bricht ab. F11 während des Benchmarks wirkungslos, F7 während einer Aufnahme blockiert. Ist das Overlay aus, wird es eingeblendet. Dauer: Soll plus höchstens ein Tick.
- [x] Dialog „Sessions…“: Liste (Spiel, Art, Datum, Dauer, FPS, 1%-Low), verdichteter Frametime-Graph (jeder n-te Punkt plus Maximum je Abschnitt). Zwei Markierungen: Vergleich nebeneinander. Mehr als zwei: Hinweis. Notiz bei genau einer, Löschen für die Auswahl.
- [x] Auffälligkeiten: mindestens 3 Stotterer mit höchstens 2 s Abstand. GPU-Takt mindestens 15 % unter dem Session-Maximum, bei mindestens 80 °C, über mindestens zwei Sensorzeilen.
- [x] CSV einer Session: UTF-8 mit BOM, Komma, Dezimalpunkt, Spalte `art` = „Bild“ oder „Sensor“.

**Fertig, wenn:** Eine Aufnahme mit Spiel oder Video lässt sich stoppen, und der Dialog zeigt die Kennzahlen der ganzen Sitzung. Ein Benchmark läuft 60 s, heißt „Benchmark“, und seine 10-s-Zusammenfassung stimmt mit der Dialogzeile überein. Zwei Läufe lassen sich vergleichen.

---

## M6 – Release v0.1

**Ziel:** Eine Exe, die ohne Python startet.

- [x] M6.1 `peeky.spec`: `--onefile --windowed --uac-admin`, Name `Peeky`, Symbol aus dem Tray-Logo als `.ico`. `PresentMon.exe` und alle `vendor/*.dll` als Binärdaten unter `sys._MEIPASS`. Ausgabe `dist/Peeky.exe`. README-Hinweis: Onefile-Exes werden manchmal vom Virenscanner gemeldet. `vendor_bundle()` packt Exe und DLLs nach `vendor/` im Paket. Der Build ist 54 MB; die README nennt weiter die geschätzte Spanne 80–120 MB.
- [x] M6.2 README: Was Peeky ist (PresentMon liest Bildereignisse) · Voraussetzungen (Windows 10/11 x64, Administrator, PawnIO optional, keine .NET-Installation) · Entwickeln (`fetch_vendor.ps1`, `uv sync`, Admin-Konsole, pytest, ruff, `uv run peeky`) · Bauen (pyinstaller, etwa 80–120 MB) · Tastenkürzel · Speicherorte · Definition von FPS, 1%-Low, 0,1%-Low, Stotterer, Limit · Projektbaum · Grenzen (Overlay unsichtbar im exklusiven Vollbild; ohne Present-Zeilen keine FPS; eine liegen gebliebene Sitzung „Peeky“ wird beim Start beendet) · Lizenzen MIT und MPL-2.0, kein eigenes Lizenzfile.
- [x] M6.3 Version `0.1.0` in `pyproject.toml`. Tray-Menü „Über Peeky“. Der Text steht in `tray/about.py` und liest `peeky.__version__`.

**Fertig, wenn:** `dist/Peeky.exe` startet per Doppelklick mit UAC-Abfrage, zeigt Sensoren und FPS, und Beenden über den Tray räumt PresentMon auf.

## M7 – Gaming-Extras

**Ziel:** Hinweise, wenn etwas passiert. Auslöser sind reine Funktionen und einzeln abschaltbar.

- [x] M7.1 `notify/`: Blase unter der Kachel, 4 s sichtbar, höchstens ein Hinweis pro 30 s je Art. Zugleich wahr: zuerst 1%-Low, dann Temperatur, dann Throttling, dann Spielzeit. VSync, PresentMon verloren und unsichtbares Overlay bleiben aus, bis M9.3 und M9.4 das erkennen.
  - 1%-Low unter 50 % der angezeigten (auf die FPS gedeckelten) 1%-Low gegen die Ø-FPS der letzten Minute. Der Tick liest dafür den ganzen Ring. Oberhalb von etwa 166 FPS fasst der Ring keine volle Minute.
  - GPU ≥ `gpu_temp_limit_c` (83) oder CPU ≥ `cpu_temp_limit_c` (90). Dieselben Felder färben ab M8.4 die rote Stufe.
  - Throttling: GPU-Last > 90 %, Temperatur ≥ Schwelle, Takt < 90 % des Maximums seit dem aktuellen Ziel. Der Wert, der das Maximum neu setzt, löst nichts aus.
- [x] M7.2 Meme-Modus, Vorgabe aus. Hinweise aus einer Liste in `notify/texts.py`, zufällig. Beispiele: „fps fell off 💀“, „GPU is cooking fr“, „1% lows are mid“, „peeky saw that frame drop 👀“. Aus: sachliche Texte.
- [x] M7.3 Spielprofile in `settings/profiles.py`: je Prozessname Layout, Ecke, Hinweis-Schalter. Beim Zielwechsel nur auf dem Overlay, die gespeicherten allgemeinen Settings bleiben. Tray: „Profil für dieses Spiel speichern“. Randlos automatisch erst mit M9.
- [x] M7.4 Spielzeit-Erinnerung, Vorgabe aus, `playtime_minutes` 120. Einmal pro Zielname. Mit Meme „touch grass?“, sonst „Du spielst seit 2 Stunden.“
- [x] M7.5 Autostart, Vorgabe aus. An: `schtasks /Create /TN Peeky /SC ONLOGON /RL HIGHEST /F /TR "<Pfad>\Peeky.exe"`. `/F` ersetzt eine vorhandene Aufgabe. Aus: `schtasks /Delete /TN Peeky /F`, eine fehlende Aufgabe gilt als Erfolg. Nur wenn die laufende Datei `Peeky.exe` heißt, und nur beim Umschalten, nicht bei jedem Start.

**Tests:** Throttling, Abklingzeit 30 s, Profilwahl nach Prozessname.

**Fertig, wenn:** Hinweise erscheinen bei einem künstlich niedrigen FPS-Limit. Meme-Modus wechselt die Texte. Ein Profil greift beim Spielwechsel.

## M8 – Aussehen

**Ziel:** Farben, Schrift, Größe, Hintergrund, Deckkraft und Farbschwellen. Jede Änderung ist sofort im Overlay sichtbar. Themes lassen sich speichern und als Datei weitergeben.

Stil ist Daten: pydantic-Modell `OverlayStyle`, von `tile.py` und `graph.py` nur gelesen. Die Umrechnung Stil + Skalierung → Maße und Farben als RGBA-Tupel steht in `overlay/style.py` und ist ohne Qt testbar. Weiter ein einziges `paintEvent` im 20-Hz-Timer.

Rückwärtskompatibel: `settings.json` ohne `style` ergibt das Theme „Peeky“ und sieht aus wie nach M4. `opacity` bleibt die Fenster-Deckkraft, `scale` die Gesamt-Skalierung. Die neuen Werte wirken zusätzlich. Ungültige Stilwerte fallen einzeln auf ihre Vorgabe, der Rest bleibt.

Gespeichert wird immer der vollständige Stil, dazu `theme_name` nur als Anzeige (zum Beispiel „Minimal (geändert)“). Eine gelöschte Theme-Datei ändert das Overlay nicht.

- [x] M8.1 `settings/style.py`: `OverlayStyle` (frozen) als Feld `style` in `Settings`. Farben als `#RRGGBB` oder `#RRGGBBAA`, gespeichert als `#RRGGBBAA` in Großbuchstaben. `parse_color(text) → (r, g, b, a)`. Rollen: `background`, `border`, `text`, `label`, `accent` (FPS-Zahl), `good`, `warn`, `bad`, `graph_reference`, `graph_fill`, `effect`. Alle Zahlen mit `Field(ge=…, le=…)`, der Dialog liest die Grenzen von dort.
- [x] M8.2 Hintergrundfarbe mit eigenem Alpha, unabhängig von der Textfarbe. Form: „Kachel“, „Je Zeile“ (Pille hinter jeder Zeile), „Keiner“. Eckenradius 0–24 px, Rahmen 0–4 px, Innenabstand 4–32 px, Zeilenabstand. Alle px-Werte sind logische Pixel und wachsen mit `scale` und dem DPI des Monitors.
- [ ] M8.3 Schrift aus den installierten Schriften. Fehlt sie: „Segoe UI“, einmal loggen, im Dialog markieren. Stärke normal, halbfett, fett. Größe je Rolle relativ zur Skalierung: FPS-Zahl, Werte, Beschriftungen, Prozessname. Feste Ziffernbreite über `QFont.setFeature("tnum")`, wenn die PySide6-Version das kann; sonst im Dialog „Schrift hat keine festen Ziffern“. Texteffekt „keiner“, „Kontur“ (1–4 px, `QPainterPath.addText` und `strokePath`) oder „Schatten“ (Versatz 1–3 px), Farbe aus `effect`. Beschriftungen „lang“, „kurz“ oder „keine“. Einheiten ein oder aus. Werte links- oder rechtsbündig. Texte bleiben Deutsch mit Dezimalkomma.
- [x] M8.4 `overlay/thresholds.py`: Wert → Stufe `good` / `warn` / `bad`, jede Grenze einzeln abschaltbar. Die Funktion bekommt die vorige Stufe.
  - FPS: rot unter 30, gelb unter 60, sonst grün. Option „relativ zur Bildwiederholrate“ ersetzt die grüne Grenze durch 95 % der Hz. Bis M9.1 sind das 60 Hz, grün also ab 57.
  - 1%-Low im Verhältnis zur FPS: rot unter 50 %, gelb unter 75 %.
  - Temperatur, eine Quelle mit M7.1: gelb ab GPU 80 °C und CPU 85 °C. Rot und Psst-Hinweis teilen sich GPU 83 °C und CPU 90 °C.
  - Stotterer/min: gelb ab 3, rot ab 10.
  - Die schlechtere Stufe gilt sofort an der Grenze (inklusive). Die bessere Stufe erst, wenn der Wert 3 % (Temperatur: 2 °C) auf der besseren Seite der Grenze liegt. Beispiel FPS-Grenze 60: 59 gelb, 61 bleibt gelb, über 61,8 wird grün; fällt der Wert aus Grün auf 59,5, wird er sofort gelb.
  - Gefärbt wird „nur der Wert“, „Wert und Beschriftung“ oder der „Zeilenhintergrund“. „—“ bleibt in `label`.
  - Der Graph nutzt `good` / `warn` / `bad` statt der festen Farben aus M3.
- [ ] M8.5 Anordnung. Reihenfolge als Liste von Kennzahl-IDs, im Dialog hoch und runter. Unbekannte IDs weg, fehlende hinten an. Wirkt im Layout „Standard“ wie die Häkchen aus M4. Die anderen Layouts behalten ihre Kennzahlen und übernehmen Farben, Schrift und Hintergrund.
  - Layout „Leiste“: angehakte Kennzahlen in einer Zeile (`144 FPS · 1% 98 · GPU 71 °C · CPU 45 %`), optional eine Sparkline rechts. `layouts.py` und `placement.py` erweitern.
  - Breite automatisch oder fest in px. Automatisch misst den breitesten möglichen Wert („888“, „88,8 GB“), nicht den aktuellen.
  - Abweichung: Die „Leiste“ rechnet ihre Breite immer automatisch, `width_mode` und `width_px` gelten für sie nicht. Sie wird nie breiter als der Monitor, dann endet sie mit „…“. Der Dialog sagt das als Tooltip an der Kachelbreite.
  - FPS „groß oben“ oder „als normale Zeile“.
  - Graph: Höhe 24–120 px, Stil „Linie“, „Balken“ oder „Gefüllt“, Referenzlinie ein/aus, Stotter-Markierungen ein/aus.
- [ ] M8.6 Themes. `settings/themes.py` rein, `settings/theme_store.py` für Dateien. Eingebaut und gültig: „Peeky“ (Look nach M4, Vorgabe), „Minimal“ (kein Hintergrund, weißer Text, schwarze Kontur), „Hell“ (heller Hintergrund, dunkle Schrift), „Hoher Kontrast“ (schwarz, gelb, weiß, fett, etwas größer), „Farbenblind“ (Okabe-Ito: blau, orange, violett), „Terminal“ (grün, Festbreite, schwarz), „Neon“ (dunkles Violett, Cyan, Magenta).
  - „Als Theme speichern…“ schreibt `%APPDATA%\Peeky\themes\<Name>.json`: `{"peeky_theme": 1, "name": …, "style": {…}}`. Dateiname bereinigen, Kollision wird „(2)“.
  - Import und Export über den Dateidialog, dieselbe feldweise Reparatur. Reparaturen als kurze Liste im Dialog. Kaputte Datei: `ThemeError`, kein Absturz.
  - Ein Theme enthält nur Aussehen: keine Position, keine Tasten, keinen Prozessnamen.
  - Strg+Umschalt+F6 schaltet durch die Favoriten (Vorgabe: Peeky, Minimal). Die Taste wird erst hier registriert. Der Name steht 1,5 s klein in der Kachel.
- [x] M8.7 Reiter „Aussehen“ im Einstellungsdialog. Links: Theme, Hintergrund, Schrift, Farben, Farbschwellen, Anordnung, Graph. `QColorDialog` mit Alpha, `QFontComboBox`, Schieberegler plus Zahlenfeld. Rechts eine Vorschau, die `tile.py` zeichnet, mit animierten Daten aus `overlay/sample.py` (FPS 40–160, gelegentlich ein Stotterer). Vorschau-Hintergrund: dunkel, hell, Schachbrett, erzeugter bunter Verlauf oder ein eigenes Bild.
  - Jede Änderung gilt sofort als vorläufiger Stil im echten Overlay. „OK“ speichert und behält nicht gezeigte Felder. „Abbrechen“ oder Schließen stellt den gespeicherten Stil wieder her.
  - `overlay/contrast.py`: Kontrastverhältnis nach WCAG. Ist der Hintergrund teilweise durchsichtig, gegen Schwarz und gegen Weiß rechnen und den schlechteren Wert nehmen. Unter 3:1 ohne Kontur ein Hinweis „Text könnte auf hellen Szenen schwer lesbar sein“ und der Knopf „Kontur einschalten“.
  - „Zurücksetzen“ je Gruppe und „Alles auf Theme zurücksetzen“.
  - Sind die Klicks nicht durchgelassen, ändert Strg+Mausrad über der Kachel die Skalierung in 5-%-Schritten, gespeichert 500 ms nach der letzten Drehung.
- [ ] M8.8 Setzt M7.3 voraus. Ein Profil kann ein Theme wählen. Ohne Angabe gilt der allgemeine Stil. Beim Wechsel nur neu zeichnen.
  - `GameProfile.theme` (Name oder `None`). Name → Stil an einer Stelle: `themes.find_theme` (eingebaut vor Nutzer-Theme), auch für Strg+Umschalt+F6. Unbekanntes Theme: allgemeiner Stil, einmal je Name geloggt.
  - „Profil für dieses Spiel speichern“ speichert das gezeigte Theme nur, wenn `theme_name` kein „(geändert)“ trägt und der Stil vom allgemeinen abweicht. Sonst `None`, damit das Profil späteren Änderungen am allgemeinen Stil folgt.
- [ ] M8.9 `overlay/render_cache.py`: Hintergrund, Rahmen, Beschriftungen und Graph-Raster einmal in ein `QPixmap`. Schlüssel: Stil, Layout, Skalierung, devicePixelRatio, Größe. Pro Tick nur Werte und Graph darüber. Konturpfade je Text in einem LRU mit 256 Einträgen. Bei Monitorwechsel den Zwischenspeicher verwerfen. `paintEvent` mit `time.perf_counter` messen, alle 10 s Mittel und Maximum als Debug-Log. Ziel: typisch ≤ 1 ms, höchstens 3 ms bei 200 % auf 4K mit Kontur, Je-Zeile-Hintergrund und gefülltem Graph. `scripts/bench_paint.py` zeichnet 1000 Bilder offscreen und gibt die Zeiten aus. Das Skript ist kein pytest.
  - Abweichung: Der Schlüssel ist die Liste der statischen Zeichenschritte selbst (`TileStyle.static_ops`). Beschriftungen sind nur bei Färbung „nur der Wert“ statisch, eine Referenzlinie nur, solange sie nicht wandert. Auch ungecacht zeichnet `TileStyle.paint` erst alles Statische, dann die Werte; so sind beide Wege pixelgleich.
  - Abweichung: Konturpfade zu streichen kostet mit echten Schriften etwa 1 ms je Zeile. Die Kontur kommt deshalb aus Bildern (`overlay/outline.py`: Glyphen-LRU 1024, Text-LRU 256), gegenüber einem Strich über die ganze Zeile weichen einzelne Kantenpixel um wenige Stufen ab. Graph-Linie und Füllung gehen je Farbabschnitt in einem Aufruf. `bench_paint.py` nutzt die Windows-Plattform, weil „offscreen“ nur Kästchen-Glyphen hat.

Nicht Teil von M8: Hintergrund-Unschärfe, Bilder oder GIFs als Hintergrund, frei auf dem Bildschirm verteilte Einzelzeilen.

**Tests:**

- `tests/settings/test_style.py`: `parse_color` (drei Formate, Kleinbuchstaben, Unsinn), feldweise Reparatur, unbekannte Felder weg, Speichern und Laden, alte `settings.json` ohne `style` ergibt „Peeky“.
- `tests/settings/test_themes.py`: eingebaute Themes gültig. Import und Export in `tmp_path` ergeben denselben Stil. Kaputte Datei → `ThemeError`. Fehlende Schrift wird gemeldet. Namenskollision → „(2)“.
- `tests/overlay/test_thresholds.py`: Grenzen inklusive, Hysterese wie in M8.4, „—“ neutral, relativ zur Hz.
- `tests/overlay/test_contrast.py`: Weiß auf Schwarz 21:1, gleiche Farben 1:1, halbdurchsichtig nimmt den schlechteren Fall.
- `tests/overlay/test_style.py`: Maße wachsen mit `scale`. Automatische Breite hängt nicht vom aktuellen Wert ab. Zeilenreihenfolge mit unbekannten und fehlenden IDs.
- `tests/overlay/test_tile.py`: gezeichnete gleich gemessene Höhe und Breite für jedes eingebaute Theme × jedes Layout einschließlich „Leiste“ × Skalierung 75, 100 und 200 %.
- `tests/overlay/test_render_cache.py`: neuer Wert behält den Zwischenspeicher, neuer Stil oder neues DPI verwirft ihn.
- `tests/dialogs/test_appearance_form.py`: Formular und Stil hin und zurück, Grenzen aus dem Modell, „Abbrechen“ stellt den alten Stil her.

**Fertig, wenn:**

- Ohne Änderung sieht das Overlay aus wie vor M8.
- Durchsichtiger Hintergrund und Kontur bleiben in einer hellen Szene lesbar.
- Ein FPS-Limit von 25 färbt die FPS-Zahl rot, an der Grenze flackert sie nicht.
- Änderungen im Reiter „Aussehen“ sind sofort im Overlay da, „Abbrechen“ dreht sie zurück.
- Ein exportiertes Theme sieht auf einem zweiten PC gleich aus. Fehlt die Schrift, gibt es einen Hinweis.
- Strg+Umschalt+F6 wechselt das Theme im Spiel.
- `scripts/bench_paint.py` bleibt unter den Zielwerten.

## M9 – Anzeige-Check

**Ziel:** Ein Dialog, der zeigt, ob das Overlay im Spiel sichtbar ist und die Messung stimmt, und der von außen ändert, was sich von außen ändern lässt.

- [ ] M9.1 `display/`: Bildwiederholrate des Spielmonitors (`EnumDisplaySettings`, `ENUM_CURRENT_SETTINGS`, `DisplayFrequency`). Der Graph nutzt diese Hz statt 16,67 ms. M8.4 nutzt sie für „relativ zur Bildwiederholrate“.
- [ ] M9.2 Randlos erzwingen: am Zielfenster `WS_CAPTION | WS_THICKFRAME | WS_SYSMENU | WS_MINIMIZEBOX | WS_MAXIMIZEBOX` und die Rand-Ex-Stile entfernen, `SetWindowPos` auf das Monitor-Rechteck mit `SWP_FRAMECHANGED`. Originalstil und -rechteck merken, Knopf „Zurücksetzen“. Nur im Fenstermodus. Exklusives Vollbild lässt sich von außen nicht umstellen; dann Hinweis.
- [ ] M9.3 `metrics/`: VSync, wenn Sync-Intervall > 0 oder die FPS dauerhaft ≈ Hz sind. Hinweis „VSync ist an – FPS sind auf die Hz begrenzt“.
- [ ] M9.4 Present-Modus „Hardware: Legacy Flip“ oder „Legacy Copy“: wahrscheinlich exklusives Vollbild, Overlay unsichtbar. Hinweis „auf Randloses Fenster stellen“. Heuristik, im Log vermerken. M7.1 hängt seinen Hinweis daran.
- [ ] M9.5 Dialog „Anzeige-Check“ im Tray, zum Beispiel Monitor-Hz, Randlos mit Knopf, VSync mit der Grenze, exklusives Vollbild, und „Alles Fixbare fixen“.

**Tests:** VSync aus Beispielzeilen, Vollbild aus Present-Modi, Randlos-Stil als reine Bitmasken.

**Fertig, wenn:** Ein Spiel im Fenstermodus wird per Knopf randlos und lässt sich zurücksetzen. Der Dialog zeigt für ein echtes Spiel plausible Werte.

---

## Außen vor

Kein Frame-Generation, kein ReShade, kein FPS-Limiter, keine Netzwerkfunktionen. Peeky Scale (Upscaling über Fenster-Capture) ist ein anderes Projekt.

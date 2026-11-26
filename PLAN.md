# Peeky – Gesamtplan

> Arbeitsweise: Jede Aufgabe hat eine ID (`M2.3`). Sag Claude z. B. „Setze M2 um“ oder „Mach M2.3 bis M2.5“.
> Erledigtes wird hier abgehakt (`[x]`). Ein Meilenstein ist erst fertig, wenn seine Tests grün sind **und** die Punkte unter „Fertig, wenn“ von dir geprüft wurden.

## Überblick

Die App heißt **Peeky**. Sichtbarer Name, Fenstertitel, Platzhaltertext und die Exe sind `Peeky` bzw. `Peeky.exe`. Das Python-Paket heißt `peeky` und liegt unter `src/peeky/`. Einstellungen, Logs und Sessions liegen unter `%APPDATA%\Peeky\`. Die PresentMon-Sitzung heißt ebenfalls `Peeky`.

Oberfläche, Texte und README sind Deutsch. Code, Typen und Dateinamen bleiben Englisch.

Peeky besteht aus zwei Teilen:

1. **Das Overlay (Python):** eine einzelne erhöhte `Peeky.exe`. PresentMon misst die Bilder im Hintergrund, Peeky liest nur dessen Textausgabe. Peeky selbst injiziert nichts in Spiele.
2. **Peeky Blur (optional, nur Singleplayer):** Akkumulations-Motion-Blur als ReShade-Shader (`reshade/PeekyBlur.fx`). Peeky schaltet ihn über ein kleines ReShade-Add-on (`PeekyBridge`, C++) per Knopf ein, stellt die Bildanzahl automatisch ein und begrenzt die FPS passend zur Bildwiederholrate.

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
  bridge[bridge.py]
  addon["PeekyBridge-Add-on im Spiel"]
  blur[PeekyBlur.fx]
  presentmon -->|"CSV auf stdout"| reader
  reader --> store
  sensors --> store
  store --> timer
  timer --> calc
  calc --> overlay
  reader -->|"Queue"| rec
  rec --> db
  bridge -->|"Named Pipe"| addon
  addon --> blur
```

PresentMon und die Sensoren laufen neben der Oberfläche. Der Qt-Thread rechnet und zeichnet zwanzigmal pro Sekunde. Pro Bild gibt es kein Signal an Qt, sonst würde eine hohe Bildrate die Oberfläche fluten.

## Meilensteine auf einen Blick

| # | Meilenstein | Ergebnis, das du siehst | Aufwand |
|---|---|---|---|
| M0 | Fundament | Leeres, schwebendes, klick-durchlässiges Fenster | ✅ erledigt |
| M1 | Sensoren | Echte CPU-, GPU- und RAM-Werte im Overlay | ✅ erledigt |
| M2 | FPS live | FPS und Spielname eines laufenden Spiels | ✅ erledigt (2026-11-26) |
| M3 | Frametimes | Graph, 1%- und 0,1%-Low, CPU-/GPU-Limit | 1–2 Abende |
| M4 | Bedienung | Tastenkürzel, Einstellungen, Tray-Symbol, Layouts | 2 Abende |
| M5 | Sessions & Benchmark | Aufnahmen, Auswertung, 60-s-Benchmark, CSV-Export | 2 Abende |
| M6 | Release v0.1 | `Peeky.exe` und fertige README | 1 Abend |
| M7 | Gaming-Extras | Psst-Hinweise, Throttling, Profile, Meme-Modus, Autostart | 2–3 Abende |
| M8 | Blur-Ready-Check | Randlos erzwingen, VSync/HDR/FPS-Reserve prüfen | 2 Abende |
| M9 | PeekyBlur-Shader | Blur im Spiel, per ReShade-Menü geschaltet | 1 Abend |
| M10 | PeekyBridge | Knopf „Motion Blur an“ in Peeky, Auto-Bildanzahl, FPS-Limiter | 1 Wochenende |
| M11 | Ein-Klick-Einrichtung | Peeky installiert ReShade + Shader + Add-on ins Spiel | optional, 2 Abende |
| — | Später | Peeky Scale (eigenes Projekt) | — |

Reihenfolge: M1 → M6 der Reihe nach. M7 und M8 sind danach unabhängig voneinander. M9 kann jederzeit (auch sofort) getestet werden, M10 braucht M2, M8 und M9.

## Festgelegte Rahmen

* **Python 3.13**, festgehalten in `.python-version` und als `requires-python = ">=3.13,<3.14"`. 3.14 bleibt außen vor, weil pythonnet- und PySide6-Räder dafür noch Lücken haben.
* **uv** verwaltet Python, Umgebung und Pakete. Befehle laufen über `uv run`.
* **PresentMon 2.4.x**, die Konsolen-Exe von Intel (MIT). Der Parser sucht Spalten **nach Namen** und kennt Aliase (siehe M2). Die Namen werden beim ersten echten Lauf am geloggten Header geprüft.
* **LibreHardwareMonitorLib ab 0.9.6** (MPL-2.0). Diese Linie nutzt PawnIO statt WinRing0. CPU-Temperatur bleibt leer, solange PawnIO nicht installiert ist. Das Programm installiert keinen Treiber.
* **pythonnet** lädt die DLL bevorzugt über die **.NET-Framework-Laufzeit**, die in Windows 10/11 bereits eingebaut ist (pythonnet-Standard unter Windows). Dafür wird `runtimes/win-x64/lib/net472/` aus dem NuGet-Paket verwendet, plus alle Abhängigkeits-DLLs (siehe M0.13). Dann braucht der Nutzer **keine** zusätzliche .NET-Installation. Ob das ohne Binding-Redirects lädt, klärt M0.13 per Test; sonst gilt der Rückfallweg dort. *(Korrektur gegenüber dem alten Plan.)*
* **Administratorrechte:** PresentMon (ETW) und LibreHardwareMonitor brauchen sie. Während der Entwicklung die Konsole einmal als Administrator öffnen. Die gepackte Exe fordert die Rechte über `--uac-admin` selbst an. `--restart_as_admin` von PresentMon nutzen wir nicht: dabei startet PresentMon neu und die stdout-Pipe reißt ab.
* **Pakete:** PySide6, pythonnet, psutil, pywin32, pydantic, loguru. Dev: pytest, ruff, pyinstaller.
* **Peeky injiziert nie selbst in Spiele.** Alles, was im Spiel passiert (Blur, FPS-Limiter), läuft über ReShade und das PeekyBridge-Add-on, nur für Singleplayer-Spiele ohne Anti-Cheat.
* **Lizenzen:** Eigenes Lizenzfile legen wir vorerst nicht an. In der README stehen MIT (PresentMon), MPL-2.0 (LibreHardwareMonitor), BSD-3 (ReShade, sobald M11 es mitliefert).
* **Git:** Commits, Push und das Anlegen eines GitHub-Repositorys nur auf ausdrückliche Bitte.

## Ordnerstruktur

Jedes Modul ist ein **Ordner** unter `src/peeky/`, auch solange es noch leer ist. Dann enthält es nur ein `__init__.py`, das beschreibt, was dort hineinkommt. Die Tests liegen **spiegelbildlich** unter `tests/`: zu `src/peeky/sensors/lhm.py` gehört `tests/sensors/test_lhm.py`.

```
src/peeky/
  app/          main.py · logs.py · paths.py
  metrics/      snapshot.py · frames.py · ring.py · fps.py · (M3) lows.py, stutter.py, bound.py · (M5) summary.py · (M8) blur.py
  sensors/      system.py · lhm.py · thread.py
  overlay/      text.py · window.py · (M3) graph.py · (M4) layouts.py
  capture/      parser.py · presentmon.py · target.py · router.py · session.py
  settings/     (M4) model.py, store.py · (M7) profiles.py
  hotkeys/      (M4)
  tray/         (M4)
  dialogs/      (M4) settings.py · (M5) sessions.py · (M8) blur_check.py
  recording/    (M5) database.py, writer.py, benchmark.py, export.py
  notify/       (M7)
  display/      (M8)
  bridge/       (M10) protocol.py, client.py
tests/          dieselben Ordner, je test_<datei>.py
```

Die Dateinamen in Klammern sind Vorschläge. Die Umsetzung darf sie anders schneiden, solange die Regeln unten gelten.

| Ordner | Aufgabe |
|---|---|
| `app/` | `app/main.py` startet Log, Einstellungen, Qt, Threads, Tray und fährt alles beim Beenden geordnet herunter. `logs.py` richtet loguru ein. `paths.py` kennt `%APPDATA%\Peeky` und `vendor/` (auch in der Exe über `sys._MEIPASS`). Kein `__init__`-Weiterreichen, weil `app` alles andere importiert. |
| `metrics/` | **Rein:** Datenobjekte und Rechnungen: FPS, Lows, Stotterer, Limit-Erkennung, Zusammenfassung, Empfehlungen. Kein Qt, kein PresentMon, kein pythonnet, keine Windows-Aufrufe. |
| `sensors/` | `system.py` (psutil, Vordergrundprozess), `lhm.py` (LibreHardwareMonitor, Sensorauswahl), `thread.py` (Sensorthread, einziger Ort mit .NET-Zugriff). |
| `overlay/` | `text.py` (**rein:** Werte als Text, „—“, Einheiten, Dezimalkomma), `window.py` (Qt-Fenster, 20-Hz-Timer, Zeichnen). |
| `capture/` | PresentMon starten, CSV lesen, Zielprozess wählen (M2) |
| `settings/` | pydantic-Einstellungen und Spielprofile (M4, M7) |
| `hotkeys/` | Globale Tastenkürzel über `RegisterHotKey` (M4) |
| `tray/` | Tray-Symbol und Menü (M4) |
| `dialogs/` | Einstellungen, Sessions, Blur-Check (M4, M5, M8) |
| `recording/` | SQLite-Aufnahme, Benchmark, CSV-Export (M5) |
| `notify/` | Psst-Hinweise und Meme-Modus (M7) |
| `display/` | Monitor, Hz, HDR, Fenster randlos (M8) |
| `bridge/` | Named-Pipe-Client zum PeekyBridge-Add-on (M10) |
| `reshade/PeekyBlur.fx` | Akkumulations-Blur-Shader (liegt bereits vor) |
| `addon/` | C++-Quellcode des PeekyBridge-Add-ons (ab M10) |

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

- [ ] M3.1 `metrics/`: `low_fps(frametimes, fraction)` – bei mindestens 100 Frametimes die langsamsten `ceil(n × fraction)` (mindestens 1), deren mittlere Frametime, umgerechnet `1000 / Mittelwert`. 1%-Low mit `fraction=0.01` über die letzten 1000 Bilder, 0,1%-Low mit `fraction=0.001` über die letzten 10 000 Bilder (mindestens 1000 Bilder, sonst „—“).
- [ ] M3.2 `metrics/`: `stutter_count(frametimes)` – ein Bild gilt als Stotterer, wenn es länger als 2 × Median der letzten 120 Bilder **und** länger als 25 ms dauert. Anzeige: Stotterer der letzten Minute.
- [ ] M3.3 `metrics/`: `bound_state(frametimes, gpu_busy)` – Median von GPU-Busy ÷ Frametime der letzten Sekunde: ≥ 0,90 → „GPU-Limit“, ≤ 0,75 → „CPU-Limit“, dazwischen „ausgeglichen“. Fehlt GPU-Busy: `None`, Anzeige ausgeblendet.
- [ ] M3.4 Graph in derselben `paintEvent`: letzte 240 Frametimes, Y = Frametime in ms, skaliert auf das Fenstermaximum. Feine Linie bei 1000/Hz des Monitors (vorerst fest 16,67 ms, ab M8 echte Hz). Farbe: ruhig unter der Linie, gelblich bis 33,3 ms, darüber rot. Stotterer als kleine Markierung. `update()` nur vom 20-Hz-Timer.
- [ ] M3.5 Overlay-Zeilen: FPS, 1%-Low, 0,1%-Low, Stotterer/min, Limit-Zustand, optional PC-Latenz (wenn Spalte vorhanden).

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

- [ ] M4.1 `settings/`: pydantic-Modell in `%APPDATA%\Peeky\settings.json`, Schreiben atomar (Temp-Datei + `os.replace`). Fehlt die Datei oder ist sie ungültig: Vorgaben, Validierungsfehler wird geloggt.
  Vorgaben: Overlay sichtbar, Klicks durchlassen, Ecke oben links, Abstand 24 px, Deckkraft 0,85, Skalierung 100 %, Layout „Standard“, Graph 240 Bilder, Sensoren 1000 ms, Refresh 20 Hz, kein festgenagelter Prozess, Meme-Modus aus, Psst-Hinweise an.
- [ ] M4.2 `hotkeys/`: `RegisterHotKey` (pywin32) auf dem Fensterhandle des Overlays, Modifikator **Strg+Umschalt**, `WM_HOTKEY` in `nativeEvent`, kein Tastatur-Hook. Schlägt eine Registrierung fehl, läuft der Rest weiter, der Log nennt die Taste.
  - Strg+Umschalt+**F9**: Overlay ein/aus
  - Strg+Umschalt+**F10**: Klicks durchlassen ein/aus. Aus = `WindowTransparentForInput` entfernen und Fenster neu zeigen (Qt übernimmt den Flag-Wechsel erst nach `show`). Kachel ziehbar, Position wird beim Loslassen gespeichert.
  - Strg+Umschalt+**F11**: Aufnahme start/stopp (Aufnahme selbst in M5)
  - Strg+Umschalt+**F8**: Einstellungen. *(Korrektur: nicht F12 – F12 ist unter Windows für den Debugger reserviert.)*
  - Strg+Umschalt+**F7**: Benchmark (ab M5)
  - Strg+Umschalt+**B**: Motion Blur an/aus (ab M10)
- [ ] M4.3 `tray/`: `QSystemTrayIcon` mit einem per `QPainter` gezeichneten Symbol (zwei Augen, die über eine Kante schauen). Menü: Overlay ein/aus, Einstellungen, Sessions, Blur-Check (ab M8), Beenden. *(Neu: ohne Taskleisteneintrag ist das der einzige normale Weg zum Beenden.)*
- [ ] M4.4 Layouts: „Nur FPS“, „Kompakt“ (FPS, 1%-Low, GPU-Temp), „Standard“ (alles), „Benchmark“ (große Zahlen). Position als Ecke (4 Ecken) + Abstand; Ziehen setzt eine freie Position.
- [ ] M4.5 Overlay erscheint auf dem Monitor des Zielspiels (`MonitorFromWindow`), Qt-DPI pro Monitor beachten.
- [ ] M4.6 Einstellungsdialog (normales Qt-Fenster): Häkchen je Kennzahl, Layout, Ecke, Deckkraft, Skalierung, Prozessname-Feld, Liste der Tastenkürzel als Hinweis. Öffnet sich beim ersten Start einmal.

**Tests:** `tests/settings/`: kaputte JSON → Vorgaben; Speichern + Laden ergibt dasselbe Modell; unbekannte Felder werden ignoriert.

**Fertig, wenn:** F9 blendet aus/ein; Ziehen merkt sich die Stelle nach Neustart; Tray → Beenden beendet Peeky **und** PresentMon (Task-Manager prüfen); Layoutwechsel wirkt sofort.

---

## M5 – Sessions, Benchmark und Auswertung

**Ziel:** Spielsitzungen aufnehmen und später vergleichen.

- [ ] M5.1 `recording/`: SQLite `%APPDATA%\Peeky\sessions.db`. Tabellen `Sessions` (Id, Prozessname, Art [Aufnahme/Benchmark], Start, Ende, Bildanzahl, Notiz), `FrameSamples` (SessionId, Zeitversatz ms, Frametime ms, GPU-Busy ms), `SensorSamples` (SessionId, Zeit, Sensorwerte). WAL-Modus.
- [ ] M5.2 Aufnahme: Lesethread legt `FrameSample` per `put_nowait` in eine `queue.Queue(maxsize=8192)`, nur bei laufender Aufnahme. Volle Queue: verwerfen, zählen, loggen, Pipe weiterlesen. Schreibthread: einmal pro Sekunde Batch in einer Transaktion + eine Sensorzeile.
- [ ] M5.3 `metrics.summarize(samples)`: Dauer, Ø FPS, 1%-Low, 0,1%-Low, Stotterer/min, Limit-Anteile, max. GPU-/CPU-Temperatur. Overlay und Auswertung nutzen dieselbe Funktion.
- [ ] M5.4 Benchmark: Strg+Umschalt+F7 startet 3-2-1-Countdown im Overlay, nimmt genau 60 s auf (Dauer einstellbar), zeigt danach 10 s lang die Zusammenfassung im Overlay.
- [ ] M5.5 Auswertungsdialog: Sessionliste (Spiel, Art, Datum, Dauer, FPS, 1%-Low), Auswahl zeichnet verdichteten Frametime-Graph (`QPainter`, jeder n-te Punkt + Maxima je Abschnitt, damit Spitzen nicht verschwinden). Zwei Sessions markieren → Vergleich nebeneinander. Löschen und Notiz.
- [ ] M5.6 Auffälligkeiten in der Auswertung: Zeitpunkte mit Stotter-Häufungen, Abschnitte mit Taktabfall bei hoher Temperatur (Text wie „bei 23:14 fiel der GPU-Takt um 18 % bei 84 °C“).
- [ ] M5.7 CSV-Export einer Session (Frametimes + Sensoren) über den Dialog.

**Tests:** `tests/recording/` mit Datenbank in `tmp_path`: Session schreiben, lesen, `summarize` stimmt mit direkt berechneten Werten überein; CSV-Export hat Header + richtige Zeilenzahl.

**Fertig, wenn:** Aufnahme mit Spiel/Video, stoppen, Dialog zeigt dieselben Kennzahlen wie das Overlay; Benchmark läuft 60 s und erscheint als „Benchmark“; zwei Läufe lassen sich vergleichen.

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
  - VSync erkannt (Sync-Intervall > 0), PresentMon verloren, Overlay vermutlich unsichtbar (siehe M8.6)
- [ ] M7.2 Meme-Modus (Vorgabe aus): Hinweise in Slang, z. B. „fps fell off 💀“, „GPU is cooking fr“, „1% lows are mid“, „peeky saw that frame drop 👀“. Texte in einer Liste in `notify/`, zufällig gewählt.
- [ ] M7.3 Spielprofile in `settings/`: pro Prozessname Layout, Ecke, Hinweise, später Blur an/aus, Bildanzahl, FPS-Limit, Randlos automatisch. Profil wird beim Prozesswechsel aktiv; „Profil für dieses Spiel speichern“ im Tray-Menü.
- [ ] M7.4 Spielzeit-Erinnerung (Vorgabe aus): nach einstellbarer Zeit (z. B. 2 h) ein Hinweis „touch grass?“ bzw. sachlich „Du spielst seit 2 Stunden“.
- [ ] M7.5 Autostart (Vorgabe aus): Schalter in den Einstellungen legt eine Aufgabenplanung an (`schtasks /Create /TN Peeky /SC ONLOGON /RL HIGHEST /TR "<Pfad>\Peeky.exe"`), damit beim Anmelden keine UAC-Abfrage kommt; Ausschalten löscht sie.

**Tests:** Auslöselogik als reine Funktionen in `metrics/`/`notify/` testen (Throttling-Erkennung, Abklingzeit 30 s, Profilauswahl nach Prozessname).

**Fertig, wenn:** Hinweise erscheinen bei künstlich erzeugten Bedingungen (z. B. FPS-Limit im Spiel stark senken), Meme-Modus wechselt die Texte, Profil greift beim Spielwechsel.

---

## M8 – Blur-Ready-Check

**Ziel:** Ein Dialog, der zeigt, ob ein Spiel für Peeky Blur bereit ist, und fixt, was von außen fixbar ist.

- [ ] M8.1 `display/`: Bildwiederholrate des Monitors, auf dem das Spiel läuft (`EnumDisplaySettings` mit `ENUM_CURRENT_SETTINGS`, `DisplayFrequency`). Ab jetzt nutzt der Graph diese Hz.
- [ ] M8.2 Randlos erzwingen: beim Zielfenster `WS_CAPTION | WS_THICKFRAME | WS_SYSMENU | WS_MINIMIZEBOX | WS_MAXIMIZEBOX` und die Rand-Ex-Stile entfernen, `SetWindowPos` auf das Monitor-Rechteck mit `SWP_FRAMECHANGED`. Originalstil und -rechteck merken, Knopf „Zurücksetzen“. Funktioniert nur, wenn das Spiel im Fenstermodus läuft – exklusives Vollbild lässt sich von außen nicht umstellen; dann Hinweis.
- [ ] M8.3 VSync-Erkennung: Sync-Intervall-Spalte > 0 oder FPS dauerhaft ≈ Hz → „VSync ist an – im Spiel ausschalten“.
- [ ] M8.4 HDR-Erkennung: Windows-HDR des Spielmonitors über `DisplayConfigGetDeviceInfo` (Advanced-Color-Info) per ctypes. Ist HDR an: Hinweis. Das HDR-Setting im Spiel kann Peeky nicht sehen → Checkliste.
- [ ] M8.5 FPS-Reserve und Empfehlung (`metrics.recommend_blur(fps_p5, hz)`): `vielfaches = floor(p5_fps / hz)`; ≥ 2 → empfohlenes Limit `vielfaches × hz`, Bildanzahl `vielfaches` (max. 8); < 2 → „Blur lohnt sich hier nicht, zu wenig FPS“. `p5_fps` = 5.-Perzentil der FPS über 10 s.
- [ ] M8.6 Vollbild-Hinweis: meldet PresentMon den Present-Modus „Hardware: Legacy Flip“ bzw. „Legacy Copy“, ist das Spiel wahrscheinlich exklusiv im Vollbild und das Overlay unsichtbar → Hinweis „auf Randloses Fenster stellen“. Heuristik, im Log vermerken.
- [ ] M8.7 Dialog „Blur-Check“ (Tray-Menü), Beispiel:
  ```
  Motion Blur bereit?
   ✅ Randloses Fenster                [Randlos erzwingen]
   ✅ FPS-Reserve: 5. Perzentil 251 FPS → Limit 240, 4 Bilder
   ⚠️ VSync ist an                     Im Spiel ausschalten
   ✅ Windows-HDR aus
   ☐  Spiel-eigene Bewegungsunschärfe aus (bitte selbst prüfen)
   [ Alles Fixbare fixen ]   [ Motion Blur an ] (ab M10)
  ```

**Tests:** `recommend_blur` (60 Hz: 251 FPS → 240/4; 130 FPS → 120/2; 100 FPS → lohnt nicht; 144 Hz: 600 → 576/4), VSync-Erkennung aus Beispielzeilen, Stilberechnung für Randlos als reine Funktion (Bitmasken).

**Fertig, wenn:** Ein Spiel im Fenstermodus wird per Knopf randlos und lässt sich zurücksetzen; der Dialog zeigt für ein echtes Spiel plausible Werte.

---

## M9 – PeekyBlur-Shader (ReShade, manuell)

**Ziel:** Akkumulations-Blur läuft in einem echten Singleplayer-Spiel, noch ohne Peeky-Knopf.

Wirkprinzip: Das Spiel rendert schneller als der Monitor (z. B. 240 FPS auf 60 Hz). Der Shader hält die letzten Bilder in einem Ringpuffer (max. 8) und zeigt den Mittelwert der letzten N – wie ein Kameraverschluss, der eine Bildwiederholung lang offen ist. Kein Geisterschweif, weil nichts in die nächste Bildwiederholung übernommen wird. Gemischt wird in linearem Licht.

Entscheidung: **Nur Akkumulation.** Bewegungsvektoren (Accum + MV) wurden im Prototyp verglichen und bringen bei 3–4 Bildern pro Refresh kaum sichtbaren Gewinn, würden im echten Spiel aber geschätzte Vektoren mit Kantenfehlern brauchen.

- [ ] M9.1 `reshade/PeekyBlur.fx` ins Repository (liegt bei). Regler: `Frames` (1–8), `NewestBias` (0–1), `LinearLight` (an). Technik `PeekyBlur`.
- [ ] M9.2 `reshade/README.md`: Einrichtung von Hand: ReShade von reshade.me installieren, Spiel-Exe und Grafik-API wählen, Paket „Standard effects“ anhaken (enthält `ReShade.fxh`), `PeekyBlur.fx` nach `<Spiel>\reshade-shaders\Shaders\` kopieren, im Spiel VSync aus, FPS auf ein Vielfaches der Hz begrenzen, Spiel-eigene Bewegungsunschärfe aus, HDR aus, Pos1 drücken, Peeky Blur aktivieren und ans Ende der Liste ziehen, `Frames` = FPS ÷ Hz. Hinweis: nur Singleplayer, Spiele mit Anti-Cheat blockieren ReShade.
- [ ] M9.3 Kompiliert ReShade den Shader nicht: Fehlermeldung aus dem ReShade-Fenster an Claude geben und korrigieren.

**Fertig, wenn:** Shader kompiliert ohne Fehler; bei 240 FPS auf 60 Hz mit `Frames = 4` sieht eine schnelle Drehung weich verwischt aus, ohne Nachzieh-Schweif nach dem Stoppen; `Frames = 1` sieht aus wie ohne Shader. Peekys Overlay zeigt dabei die echte Spiel-FPS.

---

## M10 – PeekyBridge: Motion Blur per Knopf

**Ziel:** In Peeky „Motion Blur an“ klicken (oder Strg+Umschalt+B), und Peeky stellt alles passend ein.

Voraussetzung: ReShade-Build **mit Add-on-Unterstützung** (für Singleplayer gedacht), Visual Studio mit C++-Workload, ReShade-Add-on-Header (`include/` aus dem ReShade-Repository, passend zur installierten ReShade-Version).

- [ ] M10.1 `addon/` C++20-Projekt (CMake oder .vcxproj), Ausgabe `PeekyBridge.addon64` (optional `.addon32` für 32-Bit-Spiele). `reshade::register_addon`, Events `init_effect_runtime` / `destroy_effect_runtime` merken die Laufzeit.
- [ ] M10.2 Named Pipe `\\.\pipe\peeky-bridge-<PID des Spiels>`, eigener Thread, zeilenbasiertes Protokoll:
  - `blur on` / `blur off`
  - `frames <1-8>`
  - `cap <fps>` / `cap off`
  - `status` → `ok blur=1 frames=4 cap=240`
  - Antwort immer `ok …` oder `err <Grund>`
- [ ] M10.3 Befehle landen in einer Warteschlange und werden im `reshade_present`-Callback angewendet (nie direkt aus dem Pipe-Thread): `find_technique("PeekyBlur.fx", "PeekyBlur")` + `set_technique_state`, `find_uniform_variable("PeekyBlur.fx", "Frames")` + `set_uniform_value_int`.
- [ ] M10.4 FPS-Limiter im Add-on: im Present-Event bis zur Zielzeit warten (hochauflösender Waitable Timer, letzte ~0,5 ms aktiv warten), Zielabstand `1000 / cap` ms. Fehlende Shader-Datei oder Technik: `err no_peekyblur`.
- [ ] M10.5 `bridge/`: Pipe-Client (pywin32), Verbindung zur PID des Zielprozesses, Zeitlimit 500 ms, nicht verbunden = „ReShade/PeekyBridge nicht gefunden“. Protokoll-Parser als reine Funktionen.
- [ ] M10.6 Peeky-Logik: „Motion Blur an“ → Empfehlung aus M8.5 holen → `cap <empfohlen>`, `frames <n>`, `blur on`. Overlay-Zeile „Blur: an, 4×“ aus `status`. Fällt die 5.-Perzentil-FPS 10 s lang unter das Limit: Bildanzahl automatisch senken und Psst-Hinweis. Zustand im Spielprofil speichern.
- [ ] M10.7 Knopf im Blur-Check-Dialog, Tray-Menü-Eintrag und Strg+Umschalt+B.

**Tests:** `tests/bridge/`: Protokoll-Parser (`ok blur=1 frames=4 cap=240` → Objekt, `err …` → Fehler), Befehlsfolge bei „Blur an“ für gegebene Empfehlung, automatische Absenkung.

**Fertig, wenn:** Im Spiel mit ReShade + Add-on schaltet der Knopf den Blur sichtbar ein und aus, das Overlay zeigt den echten Zustand, die FPS werden auf das empfohlene Vielfache begrenzt.

*Rückfallebene, falls das Add-on nicht lädt:* in ReShade eine Umschalttaste für Peeky Blur belegen und von Hand drücken. Peeky drückt keine Tasten für das Spiel.

---

## M11 – Ein-Klick-ReShade-Einrichtung (optional)

- [ ] M11.1 Grafik-API des Spiels erkennen (geladene Module: `d3d9.dll`, `d3d11.dll`, `d3d12.dll`, `vulkan-1.dll`, `opengl32.dll`) und 32/64 Bit.
- [ ] M11.2 ReShade-Dateien (mitgeliefert, BSD-3-Lizenztext beilegen) unter dem passenden DLL-Namen in den Spielordner kopieren, `PeekyBlur.fx`, `ReShade.fxh`, `PeekyBridge.addon64` dazu, `ReShade.ini` mit Effektpfad schreiben.
- [ ] M11.3 Alles rückgängig machen per Knopf (nur Dateien entfernen, die Peeky selbst angelegt hat; Liste in `%APPDATA%\Peeky\installs.json`).
- [ ] M11.4 Warnung vor dem Einrichten: „Nur für Singleplayer-Spiele ohne Anti-Cheat.“

---

## Später – Peeky Scale (eigenes Projekt)

Räumliches Upscaling wie FSR 1 über Fenster-Capture: C++ mit Direct3D 11, Windows Graphics Capture, FSR-1-Shader (MIT), Vollbildfenster über dem Spiel. Eigenes Repository; Peeky misst dabei die zusätzliche Latenz. Kein Teil dieses Plans.

## Bewusst nicht

* Frame-Generation (Forschungsniveau).
* Bewegungsvektor-Blur bzw. Accum + MV (siehe Entscheidung in M9).
* Peeky injiziert selbst Code in Spiele.
* Unterstützung für Multiplayer-Spiele mit Anti-Cheat beim Blur.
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
8. **Exklusives Vollbild:** Overlay ist dort unsichtbar; Hinweis statt stiller Fehler. → M8.6, README
9. **GitHub-Repository** nur auf ausdrückliche Bitte, wie Commits. → M6
10. Die alten Phasen 2–7 sind jetzt M1–M6; die Aufgaben-IDs ersetzen die bisherigen Todo-Texte.
11. **Ordnerstruktur (nach M1):** Jedes Modul ist ein Ordner, die Tests spiegeln den Quellbaum. Umgezogen sind:
    * `main.py` → aufgeteilt in `app/main.py`, `app/logs.py` und `app/paths.py`.
    * `metrics.py` → `metrics/snapshot.py`.
    * `overlay.py` → `overlay/window.py`.
    * `formatting.py` → `overlay/text.py`.
    * `vendor_dir()` → von `sensors/lhm.py` nach `app/paths.py`, weil ab M2 auch PresentMon `vendor/` braucht.
    * Künftige Module sind schon als leere Ordner angelegt. → „Ordnerstruktur“

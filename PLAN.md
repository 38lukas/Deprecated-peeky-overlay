# Peeky – Plan

Peeky ist auf Live-Monitoring beim Spielen beschränkt. Neue Funktionen, Einstellungen,
Dialoge oder Tastenkürzel nur auf ausdrücklichen Wunsch. Der frühere Meilensteinplan
(M0–M9) steht in der Git-Historie.

## Rahmen

- Python 3.13 (`requires-python = ">=3.13,<3.14"`), Befehle über `uv run`.
- PresentMon 2.4.x, Konsole. Kein `--restart_as_admin` (die stdout-Pipe reißt ab).
- LibreHardwareMonitorLib ≥ 0.9.6 über pythonnet `netfx` aus `vendor/`; in der Exe unter
  `sys._MEIPASS/vendor`. CPU-Temperatur bleibt leer, solange PawnIO fehlt.
- Administratorrechte für PresentMon (ETW) und die Sensoren.
- Peeky liest nur: keine Injektion, keine Tastendrücke ins Spiel, keine Tastatur-Hooks
  (nur `RegisterHotKey`), kein Netzwerk.

## Ordner und Regeln

Jedes Modul ist ein Ordner unter `src/peeky/`, Tests spiegeln den Baum. pytest mit
`--import-mode=importlib`, Testordner ohne `__init__.py`. Der Projektbaum steht im README.

- Reine Logik getrennt von Hardware, Prozessen und Fenstern.
- Jedes `__init__.py` außer `app/` reicht die öffentlichen Namen weiter.
- Fehlende Messwerte sind `None` und werden „—“. NaN und ±inf sind fehlend.

## Verhalten, an das sich Code halten muss

- Ein Lesethread und ein Sensorthread füllen Ring und Snapshot. Der Qt-Thread liest im
  20-Hz-Timer. Kein Qt-Signal pro Bild. Die Aufnahme hängt an einer Queue, nicht am Timer.
- `RingBuffer`: 10 000 Bilder, threadsicher. Bilder über 1000 ms kommen nicht hinein.
- PresentMon: unerwartetes Ende führt nach 5 s zu einem Neustart; lief er mindestens 60 s,
  ist ein weiterer erlaubt. `stop()`: `terminate`, 2 s, sonst `kill`.
- Zielwahl alle 250 ms, Systemprozesse und Peeky selbst sind ausgeschlossen. Der Ring wird
  bei Wechsel von Prozess, PID oder Swapchain geleert.
- Das Overlay folgt dem Monitor des Spiels; eine gezogene Position wird als Bruchteil
  gespeichert.
- Feste Werte: Randabstand 24 px, Graph 240 Bilder, Sensoren 1000 ms, Anzeige 20 Hz, rot
  ab 83 °C (GPU) und 90 °C (CPU).
- Einstellungen sind `frozen`, Speichern atomar, ungültige Felder fallen einzeln auf die
  Vorgabe, unbekannte Schlüssel werden ignoriert (alte `settings.json` lädt weiter).
- SQLite `sessions.db`: `sessions`, `frame_samples`, `sensor_samples`. Alte Zeilen mit
  `kind = benchmark` bleiben lesbar.

## Offen (nur der Nutzer kann prüfen)

- [ ] Als Administrator im echten Spiel: Kachel in „Standard“ und „Kompakt“, Graph,
  Farbampel, Verschieben, F8–F11, Tray-Menü.
- [ ] Aufnahme starten, stoppen und im Sessions-Dialog ansehen.
- [ ] `uv run pyinstaller peeky.spec`: Exe startet mit UAC-Abfrage und zeigt Werte.

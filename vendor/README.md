# Vendor-Dateien

Dieses Verzeichnis hält die Binärdateien, die Peeky zur Laufzeit lädt.
Sie werden **nicht** mit Python gebaut. Holen mit:

```powershell
.\scripts\fetch_vendor.ps1
```

## Aktuelle Versionen

| Datei | Version | Quelle | Lizenz |
| --- | --- | --- | --- |
| `PresentMon.exe` | **2.4.1** (x64-Konsole) | [GameTechDev/PresentMon v2.4.1](https://github.com/GameTechDev/PresentMon/releases/tag/v2.4.1) — Asset `PresentMon-2.4.1-x64.exe`, lokal als `PresentMon.exe` gespeichert | MIT |
| `LibreHardwareMonitorLib.dll` | **0.9.6** | [NuGet LibreHardwareMonitorLib 0.9.6](https://www.nuget.org/packages/LibreHardwareMonitorLib/0.9.6) — entnommen aus `runtimes/win-x64/lib/net8.0/` (PawnIO-Linie, ohne WinRing0) | MPL-2.0 |

## Hinweise

- PresentMon bleibt in der **2.4.x**-Reihe. Neuere Major/Minor-Releases (z. B. 2.5) bewusst nicht ziehen, bis der Plan das freigibt.
- LibreHardwareMonitorLib ab **0.9.6** nutzt PawnIO statt WinRing0. Ohne installiertes PawnIO bleibt die CPU-Temperatur leer; GPU, Last, Takt, VRAM und RAM funktionieren weiter.
- pythonnet braucht eine installierte **.NET-Laufzeit** (Desktop oder Runtime, 8 oder neuer). Die DLL steckt nicht in der Peeky-Exe.
- Beim Wechsel der Versionen: `scripts/fetch_vendor.ps1` und diese README gemeinsam anpassen.

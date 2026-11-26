# Vendor-Dateien

Dieses Verzeichnis enthält die Binärdateien, die Peeky zur Laufzeit lädt.
Sie werden **nicht** mit Python gebaut. Holen mit:

```powershell
powershell -File scripts/fetch_vendor.ps1
```

Das Skript lädt PresentMon von GitHub und LibreHardwareMonitorLib samt allen Abhängigkeiten
von NuGet. Die Abhängigkeiten löst es rekursiv über die `.nuspec` der Pakete auf (Gruppe
`.NETFramework4.7.2`, sonst das nächstniedrige `net4x`, sonst `.NETStandard2.0`). Alle DLLs
landen flach in diesem Ordner, alte DLLs werden dabei ersetzt.

## Aktuelle Versionen

| Datei | Version | Quelle | Lizenz |
| --- | --- | --- | --- |
| `PresentMon.exe` | **2.4.1** (x64-Konsole) | [GameTechDev/PresentMon v2.4.1](https://github.com/GameTechDev/PresentMon/releases/tag/v2.4.1), Asset `PresentMon-2.4.1-x64.exe`, lokal als `PresentMon.exe` gespeichert | MIT |
| `LibreHardwareMonitorLib.dll` | **0.9.6** | NuGet `LibreHardwareMonitorLib` 0.9.6, `runtimes/win-x64/lib/net472/` (PawnIO-Linie, ohne WinRing0) | MPL-2.0 |
| `BlackSharp.Core.dll` | 1.0.7 | NuGet `BlackSharp.Core` 1.0.7, `lib/net472/` | MPL-2.0 |
| `DiskInfoToolkit.dll` | 1.1.2 | NuGet `DiskInfoToolkit` 1.1.2, `lib/net472/` | MPL-2.0 |
| `HidSharp.dll` | 2.6.4 | NuGet `HidSharp` 2.6.4, `lib/netstandard2.0/` | Apache-2.0 (`LICENSE.txt` im Paket) |
| `RAMSPDToolkit-NDD.dll` | 1.4.2 | NuGet `RAMSPDToolkit-NDD` 1.4.2, `lib/net472/` | MPL-2.0 |
| `System.Buffers.dll` | 4.6.1 (Assembly 4.0.5.0) | NuGet `System.Buffers` 4.6.1, `lib/net462/` | MIT |
| `System.CodeDom.dll` | 10.0.2 (Assembly 10.0.0.2) | NuGet `System.CodeDom` 10.0.2, `lib/net462/` | MIT |
| `System.Memory.dll` | 4.6.3 (Assembly 4.0.5.0) | NuGet `System.Memory` 4.6.3, `lib/net462/` | MIT |
| `System.Numerics.Vectors.dll` | 4.6.1 (Assembly 4.1.6.0) | NuGet `System.Numerics.Vectors` 4.6.1, `lib/net462/` | MIT |
| `System.Runtime.CompilerServices.Unsafe.dll` | 6.1.2 (Assembly 6.0.3.0) | NuGet `System.Runtime.CompilerServices.Unsafe` 6.1.2, `lib/net462/` | MIT |
| `System.Security.AccessControl.dll` | 6.0.0 | NuGet `System.Security.AccessControl` 6.0.0, `runtimes/win/lib/net461/` | MIT |
| `System.Security.Principal.Windows.dll` | 5.0.0 | NuGet `System.Security.Principal.Windows` 5.0.0, `runtimes/win/lib/net461/` | MIT |
| `System.Threading.AccessControl.dll` | 10.0.3 (Assembly 10.0.0.3) | NuGet `System.Threading.AccessControl` 10.0.3, `lib/net462/` | MIT |

`System.Management` 10.0.2 ist ebenfalls eine Abhängigkeit, bringt für .NET Framework aber nur
`_._` mit: Die Assembly gehört zum Framework und wird nicht kopiert.

## Hinweise

- PresentMon bleibt in der **2.4.x**-Reihe. Neuere Major/Minor-Releases (z. B. 2.5) bewusst nicht ziehen, bis der Plan das freigibt.
- LibreHardwareMonitorLib ab **0.9.6** nutzt PawnIO statt WinRing0. Ohne installiertes PawnIO bleibt die CPU-Temperatur leer; GPU, Last, Takt, VRAM und RAM funktionieren weiter.
- pythonnet lädt die DLLs über das **.NET Framework 4.7.2 oder neuer**, das in Windows 10/11 bereits eingebaut ist (`pythonnet.load("netfx")`). Eine zusätzliche .NET-Installation ist nicht nötig. Prüfen mit `uv run python scripts/check_lhm.py` (Konsole als Administrator).
- Beim Wechsel der Versionen: `scripts/fetch_vendor.ps1` ausführen und diese Tabelle anhand der Ausgabe des Skripts anpassen.

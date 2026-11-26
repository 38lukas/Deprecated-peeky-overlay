#Requires -Version 5.1
<#
.SYNOPSIS
  Downloads PresentMon and LibreHardwareMonitorLib into vendor/.

.DESCRIPTION
  PresentMon: console x64 build from GameTechDev/PresentMon 2.4.x.
  LibreHardwareMonitorLib: NuGet package >= 0.9.6 (PawnIO line, no WinRing0).

  Versions and sources are documented in vendor/README.md.
#>
[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $PSScriptRoot
$VendorDir = Join-Path $RepoRoot "vendor"
$TempDir = Join-Path ([System.IO.Path]::GetTempPath()) ("peeky-vendor-" + [guid]::NewGuid().ToString("N"))

# Pin versions so a later fetch stays reproducible. Bump both here and in vendor/README.md.
$PresentMonVersion = "2.4.1"
$PresentMonUrl = "https://github.com/GameTechDev/PresentMon/releases/download/v$PresentMonVersion/PresentMon-$PresentMonVersion-x64.exe"
$PresentMonOut = Join-Path $VendorDir "PresentMon.exe"

$LhmVersion = "0.9.6"
$LhmPackageId = "LibreHardwareMonitorLib"
$LhmNupkgUrl = "https://api.nuget.org/v3-flatcontainer/$($LhmPackageId.ToLowerInvariant())/$LhmVersion/$($LhmPackageId.ToLowerInvariant()).$LhmVersion.nupkg"
$LhmOut = Join-Path $VendorDir "LibreHardwareMonitorLib.dll"

# Prefer the win-x64 runtime build (ref/ is reference-only). Fall back to lib/.
$LhmFrameworkPreference = @(
    "runtimes/win-x64/lib/net8.0/LibreHardwareMonitorLib.dll",
    "runtimes/win-x64/lib/net9.0/LibreHardwareMonitorLib.dll",
    "runtimes/win-x64/lib/net10.0/LibreHardwareMonitorLib.dll",
    "runtimes/win-x64/lib/netstandard2.0/LibreHardwareMonitorLib.dll",
    "runtimes/win-x64/lib/net472/LibreHardwareMonitorLib.dll",
    "lib/net8.0/LibreHardwareMonitorLib.dll",
    "lib/net9.0/LibreHardwareMonitorLib.dll",
    "lib/net10.0/LibreHardwareMonitorLib.dll",
    "lib/netstandard2.0/LibreHardwareMonitorLib.dll",
    "lib/net472/LibreHardwareMonitorLib.dll"
)

function Write-Step([string]$Message) {
    Write-Host "==> $Message"
}

function Get-File([string]$Url, [string]$Destination) {
    Write-Step "Downloading $Url"
    Invoke-WebRequest -Uri $Url -OutFile $Destination -UseBasicParsing
}

try {
    New-Item -ItemType Directory -Force -Path $VendorDir | Out-Null
    New-Item -ItemType Directory -Force -Path $TempDir | Out-Null

    # --- PresentMon console x64 ---
    $presentMonTemp = Join-Path $TempDir "PresentMon-download.exe"
    Get-File -Url $PresentMonUrl -Destination $presentMonTemp
    Copy-Item -Path $presentMonTemp -Destination $PresentMonOut -Force
    Write-Step "Wrote $PresentMonOut (PresentMon $PresentMonVersion x64 console)"

    # --- LibreHardwareMonitorLib from NuGet ---
    # NuGet packages are ZIP archives; Expand-Archive only accepts a .zip extension.
    $nupkgPath = Join-Path $TempDir "$LhmPackageId.$LhmVersion.nupkg"
    $zipPath = Join-Path $TempDir "$LhmPackageId.$LhmVersion.zip"
    Get-File -Url $LhmNupkgUrl -Destination $nupkgPath
    Copy-Item -Path $nupkgPath -Destination $zipPath -Force

    $extractDir = Join-Path $TempDir "lhm-extract"
    Expand-Archive -Path $zipPath -DestinationPath $extractDir -Force

    $dllSource = $null
    foreach ($relative in $LhmFrameworkPreference) {
        $candidate = Join-Path $extractDir $relative
        if (Test-Path -LiteralPath $candidate) {
            $dllSource = $candidate
            Write-Step "Using NuGet asset $relative"
            break
        }
    }

    if (-not $dllSource) {
        # Last resort: any non-ref win-x64 DLL, then any non-ref DLL.
        $candidates = Get-ChildItem -Path $extractDir -Recurse -Filter "LibreHardwareMonitorLib.dll" |
            Where-Object { $_.FullName -notmatch '[\\/]ref[\\/]' }
        $dllSource = $candidates |
            Where-Object { $_.FullName -match '[\\/]win-x64[\\/]' } |
            Select-Object -First 1 -ExpandProperty FullName
        if (-not $dllSource) {
            $dllSource = $candidates | Select-Object -First 1 -ExpandProperty FullName
        }
        if (-not $dllSource) {
            throw "LibreHardwareMonitorLib.dll not found inside NuGet package $LhmVersion."
        }
        Write-Step "Using fallback asset $($dllSource.Substring($extractDir.Length).TrimStart('\','/'))"
    }

    Copy-Item -Path $dllSource -Destination $LhmOut -Force
    Write-Step "Wrote $LhmOut (LibreHardwareMonitorLib $LhmVersion)"

    Write-Host ""
    Write-Host "Vendor files ready:"
    Get-Item $PresentMonOut, $LhmOut | ForEach-Object {
        "{0}  ({1:N0} bytes)" -f $_.FullName, $_.Length
    }
}
finally {
    if (Test-Path -LiteralPath $TempDir) {
        Remove-Item -LiteralPath $TempDir -Recurse -Force -ErrorAction SilentlyContinue
    }
}

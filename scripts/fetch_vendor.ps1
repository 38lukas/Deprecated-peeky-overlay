#Requires -Version 5.1
<#
.SYNOPSIS
  Downloads PresentMon and LibreHardwareMonitorLib (plus all dependencies) into vendor/.

.DESCRIPTION
  PresentMon: console x64 build from GameTechDev/PresentMon 2.4.x.
  LibreHardwareMonitorLib: NuGet package >= 0.9.6 (PawnIO line, no WinRing0), net472 build,
  so pythonnet can load it through the .NET Framework that ships with Windows 10/11.

  Dependencies are resolved recursively through the NuGet flat container API:
  for every package the .nuspec is read, the best dependency group for .NET Framework 4.7.2
  is chosen (net472, then the next lower net4x, then netstandard2.0), and the DLLs are taken
  from lib/<tfm>/ or runtimes/win-x64/lib/<tfm>/. Folders that only contain "_._" mean the
  assembly is part of the framework; such packages are skipped. All DLLs land flat in vendor/.

  Versions and sources are documented in vendor/README.md.
#>
[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"
# Invoke-WebRequest is very slow with the progress bar in Windows PowerShell 5.1.
$ProgressPreference = "SilentlyContinue"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$RepoRoot = Split-Path -Parent $PSScriptRoot
$VendorDir = Join-Path $RepoRoot "vendor"
$TempDir = Join-Path ([System.IO.Path]::GetTempPath()) ("peeky-vendor-" + [guid]::NewGuid().ToString("N"))

# Pin versions so a later fetch stays reproducible. Bump both here and in vendor/README.md.
$PresentMonVersion = "2.4.1"
$PresentMonUrl = "https://github.com/GameTechDev/PresentMon/releases/download/v$PresentMonVersion/PresentMon-$PresentMonVersion-x64.exe"
$PresentMonOut = Join-Path $VendorDir "PresentMon.exe"

$LhmPackageId = "LibreHardwareMonitorLib"
$LhmVersion = "0.9.6"

$NuGetBase = "https://api.nuget.org/v3-flatcontainer"

# Target frameworks in order of preference for a .NET Framework 4.7.2 host.
$TfmPreference = @(
    "net472", "net471", "net47", "net462", "net461", "net46",
    "net452", "net451", "net45", "net403", "net40", "netstandard2.0"
)

# Asset folders inside a package, most specific first. %TFM% is replaced per framework.
$AssetFolderTemplates = @(
    "runtimes/win-x64/lib/%TFM%",
    "runtimes/win/lib/%TFM%",
    "lib/%TFM%"
)

function Write-Step([string]$Message) {
    Write-Host "==> $Message"
}

function Get-File([string]$Url, [string]$Destination) {
    Write-Step "Downloading $Url"
    Invoke-WebRequest -Uri $Url -OutFile $Destination -UseBasicParsing
}

# Turns a NuGet target framework (".NETFramework4.7.2", "net472", ".NETStandard2.0") into a
# short TFM ("net472", "netstandard2.0"). Returns $null for anything else.
function ConvertTo-ShortTfm([string]$TargetFramework) {
    if ([string]::IsNullOrWhiteSpace($TargetFramework)) { return $null }
    $tf = $TargetFramework.Trim().ToLowerInvariant()
    if ($tf -match '^\.netframework(\d+(\.\d+)*)$') {
        return "net" + ($Matches[1] -replace '\.', '')
    }
    if ($tf -match '^\.netstandard(\d+\.\d+)$') {
        return "netstandard" + $Matches[1]
    }
    return $tf
}

# Minimum version of a NuGet version range: "[1.2.3, )", "1.2.3", "[1.2.3]" -> "1.2.3".
function Get-MinVersion([string]$Range) {
    $inner = $Range.Trim().TrimStart('[', '(').TrimEnd(']', ')')
    $parts = $inner.Split(',') | ForEach-Object { $_.Trim() } | Where-Object { $_ }
    if (-not $parts) { throw "Cannot read version range '$Range'." }
    return @($parts)[0]
}

# Comparable [version] from a NuGet version string (prerelease suffix ignored).
function ConvertTo-Version([string]$Version) {
    $core = ($Version -split '[-+]')[0]
    if ($core -notmatch '\.') { $core = "$core.0" }
    return [version]$core
}

function Get-Nuspec([string]$Id, [string]$Version) {
    $idLower = $Id.ToLowerInvariant()
    $verLower = $Version.ToLowerInvariant()
    $path = Join-Path $TempDir "$idLower.$verLower.nuspec"
    if (-not (Test-Path -LiteralPath $path)) {
        Get-File -Url "$NuGetBase/$idLower/$verLower/$idLower.nuspec" -Destination $path
    }
    return [xml](Get-Content -LiteralPath $path -Raw -Encoding UTF8)
}

# Picks the dependency list that fits .NET Framework 4.7.2 best.
function Get-Dependencies([xml]$Nuspec) {
    $deps = $Nuspec.package.metadata.dependencies
    if (-not $deps) { return @() }

    $groups = @($deps.ChildNodes | Where-Object { $_.LocalName -eq "group" })
    if ($groups.Count -eq 0) {
        # Old-style flat list without target framework.
        return @($deps.ChildNodes | Where-Object { $_.LocalName -eq "dependency" })
    }

    $chosen = $null
    foreach ($tfm in $TfmPreference) {
        $chosen = $groups | Where-Object { (ConvertTo-ShortTfm $_.GetAttribute("targetFramework")) -eq $tfm } |
            Select-Object -First 1
        if ($chosen) { break }
    }
    if (-not $chosen) {
        # A group without targetFramework applies to every framework.
        $chosen = $groups | Where-Object { -not $_.GetAttribute("targetFramework") } | Select-Object -First 1
    }
    if (-not $chosen) { return @() }
    return @($chosen.ChildNodes | Where-Object { $_.LocalName -eq "dependency" })
}

function Get-License([xml]$Nuspec) {
    $meta = $Nuspec.package.metadata
    $license = $meta.license
    if ($license) {
        if ($license -is [System.Xml.XmlElement]) {
            if ($license.GetAttribute("type") -eq "file") { return "file:" + $license.InnerText }
            return $license.InnerText
        }
        return [string]$license
    }
    if ($meta.licenseUrl) { return [string]$meta.licenseUrl }
    return "unknown"
}

try {
    New-Item -ItemType Directory -Force -Path $VendorDir | Out-Null
    New-Item -ItemType Directory -Force -Path $TempDir | Out-Null

    # --- PresentMon console x64 ---
    $presentMonTemp = Join-Path $TempDir "PresentMon-download.exe"
    Get-File -Url $PresentMonUrl -Destination $presentMonTemp
    Copy-Item -Path $presentMonTemp -Destination $PresentMonOut -Force
    Write-Step "Wrote $PresentMonOut (PresentMon $PresentMonVersion x64 console)"

    # --- Resolve LibreHardwareMonitorLib and its dependency tree ---
    # Key: lower-case package id. Value: @{ Id; Version; License }. Highest requested version wins.
    $packages = @{}
    $queue = New-Object System.Collections.Queue
    $queue.Enqueue(@{ Id = $LhmPackageId; Version = $LhmVersion })

    while ($queue.Count -gt 0) {
        $item = $queue.Dequeue()
        $key = $item.Id.ToLowerInvariant()
        if ($packages.ContainsKey($key)) {
            $known = ConvertTo-Version $packages[$key].Version
            if ((ConvertTo-Version $item.Version) -le $known) { continue }
            Write-Step "Upgrading $($item.Id) $($packages[$key].Version) -> $($item.Version)"
        }

        $nuspec = Get-Nuspec -Id $item.Id -Version $item.Version
        $packages[$key] = @{
            Id = [string]$nuspec.package.metadata.id
            Version = $item.Version
            License = Get-License $nuspec
        }

        foreach ($dep in Get-Dependencies $nuspec) {
            $depVersion = Get-MinVersion $dep.GetAttribute("version")
            $queue.Enqueue(@{ Id = $dep.GetAttribute("id"); Version = $depVersion })
        }
    }

    # --- Download packages and collect DLLs into a staging folder ---
    $stagingDir = Join-Path $TempDir "staging"
    New-Item -ItemType Directory -Force -Path $stagingDir | Out-Null
    $results = New-Object System.Collections.ArrayList

    foreach ($pkg in ($packages.Values | Sort-Object { $_.Id })) {
        $idLower = $pkg.Id.ToLowerInvariant()
        $verLower = $pkg.Version.ToLowerInvariant()
        # NuGet packages are ZIP archives; Expand-Archive only accepts a .zip extension.
        $zipPath = Join-Path $TempDir "$idLower.$verLower.zip"
        Get-File -Url "$NuGetBase/$idLower/$verLower/$idLower.$verLower.nupkg" -Destination $zipPath
        $extractDir = Join-Path $TempDir "extract-$idLower"
        Expand-Archive -Path $zipPath -DestinationPath $extractDir -Force

        $assetDir = $null
        $assetRelative = $null
        foreach ($tfm in $TfmPreference) {
            foreach ($template in $AssetFolderTemplates) {
                $relative = $template.Replace("%TFM%", $tfm)
                $candidate = Join-Path $extractDir $relative
                if (Test-Path -LiteralPath $candidate -PathType Container) {
                    $assetDir = $candidate
                    $assetRelative = $relative
                    break
                }
            }
            if ($assetDir) { break }
        }

        if (-not $assetDir) {
            throw "Package $($pkg.Id) $($pkg.Version) has no assets for .NET Framework 4.7.2."
        }

        $dlls = @(Get-ChildItem -LiteralPath $assetDir -Filter "*.dll" -File)
        if ($dlls.Count -eq 0) {
            if (Test-Path -LiteralPath (Join-Path $assetDir "_._")) {
                Write-Step "Skipping $($pkg.Id) $($pkg.Version): $assetRelative is provided by the framework"
                continue
            }
            throw "Package $($pkg.Id) $($pkg.Version): no DLL in $assetRelative."
        }

        foreach ($dll in $dlls) {
            $target = Join-Path $stagingDir $dll.Name
            if (Test-Path -LiteralPath $target) {
                throw "$($dll.Name) is provided by more than one package."
            }
            Copy-Item -LiteralPath $dll.FullName -Destination $target
            $assemblyVersion = [System.Reflection.AssemblyName]::GetAssemblyName($target).Version
            [void]$results.Add([pscustomobject]@{
                    Dll = $dll.Name
                    Package = $pkg.Id
                    Version = $pkg.Version
                    AssemblyVersion = $assemblyVersion
                    Asset = $assetRelative
                    License = $pkg.License
                })
        }
    }

    # --- Replace the DLLs in vendor/ (removes stale ones, e.g. the old net8.0 build) ---
    Get-ChildItem -LiteralPath $VendorDir -Filter "*.dll" -File | Remove-Item -Force
    Get-ChildItem -LiteralPath $stagingDir -Filter "*.dll" -File |
        Copy-Item -Destination $VendorDir -Force

    Write-Host ""
    Write-Host "Vendor files ready in ${VendorDir}:"
    Write-Host ("  PresentMon.exe  (PresentMon {0})" -f $PresentMonVersion)
    # "file:..." means the license text is a file inside the package (see vendor/README.md).
    $results | Sort-Object Dll |
        Format-Table Dll, Package, Version, AssemblyVersion, License, Asset -AutoSize |
        Out-String -Width 250 | Write-Host
}
finally {
    if (Test-Path -LiteralPath $TempDir) {
        Remove-Item -LiteralPath $TempDir -Recurse -Force -ErrorAction SilentlyContinue
    }
}

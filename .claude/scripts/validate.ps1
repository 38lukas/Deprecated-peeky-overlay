<#
.SYNOPSIS
    Runs the project's checks and prints one line per check. Claude-only helper.

.DESCRIPTION
    Each check runs in its folder (relative to the repository root); nothing is rewritten.
    Exit code: 0 all passed, 1 at least one failed.

.EXAMPLE
    powershell -NoProfile -ExecutionPolicy Bypass -File .\.claude\scripts\validate.ps1 -Skip test
#>
[CmdletBinding()]
param(
    # Skip checks by name (comma-separated works with -File).
    [string[]] $Skip = @(),

    # Print the full output of failed checks (default: last 40 lines).
    [switch] $FullOutput
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 3.0

# One entry per check: name, folder relative to the repository root, executable, arguments.
$Checks = @(
    @{ Name = 'lint';   Path = '.'; Exe = 'uv'; Arguments = @('run', 'ruff', 'check') }
    @{ Name = 'format'; Path = '.'; Exe = 'uv'; Arguments = @('run', 'ruff', 'format', '--check') }
    @{ Name = 'test';   Path = '.'; Exe = 'uv'; Arguments = @('run', 'pytest', '-q') }
)

# powershell -File passes "a,b" as one string; split it.
$Skip = @($Skip | ForEach-Object { "$_" -split ',' } | ForEach-Object { $_.Trim() } | Where-Object { $_ })
$known = @($Checks | ForEach-Object { $_.Name })
$bad = @($Skip | Where-Object { $_ -notin $known })
if ($bad.Count -gt 0) { throw "Unknown check(s): $($bad -join ', '). Known: $($known -join ', ')" }

$Root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$results = [System.Collections.Generic.List[object]]::new()

function Invoke-Check([hashtable] $Check) {
    if ($Check.Name -in $Skip) { return [pscustomobject]@{ Status = 'skipped'; Output = @() } }
    if (-not (Get-Command $Check.Exe -ErrorAction SilentlyContinue)) {
        return [pscustomobject]@{ Status = "not run ($($Check.Exe) not found)"; Output = @() }
    }
    # Native tools write to stderr on success too; don't let that stop the script.
    $ErrorActionPreference = 'Continue'
    Push-Location -LiteralPath (Join-Path $Root $Check.Path)
    try { $output = @(& $Check.Exe @($Check.Arguments) 2>&1 | ForEach-Object { "$_" }) }
    finally { Pop-Location }
    $status = if ($LASTEXITCODE -eq 0) { 'passed' } else { "FAILED (exit $LASTEXITCODE)" }
    [pscustomobject]@{ Status = $status; Output = $output }
}

foreach ($check in $Checks) {
    $run = Invoke-Check $check
    $results.Add([pscustomobject]@{ Check = $check.Name; Status = $run.Status; Output = $run.Output })
    Write-Host ("{0,-12} {1}" -f $check.Name, $run.Status)
}

$failed = @($results | Where-Object { $_.Status -like 'FAILED*' -or $_.Status -like 'not run*' })
foreach ($f in $failed) {
    if (-not $f.Output) { continue }
    Write-Host ''
    Write-Host "----- $($f.Check) -----"
    $lines = if ($FullOutput) { $f.Output } else { $f.Output | Select-Object -Last 40 }
    $lines | ForEach-Object { Write-Host $_ }
}
Write-Host ''
if ($failed.Count -gt 0) { Write-Host "$($failed.Count) check(s) failed or did not run."; exit 1 }
Write-Host 'All checks passed.'
exit 0

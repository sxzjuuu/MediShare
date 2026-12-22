$ErrorActionPreference = 'Stop'
$MediRoot = Split-Path -Parent $PSScriptRoot
$MediStorage = Join-Path $MediRoot 'storage'
$MediPython = Join-Path $MediRoot '.venv\Scripts\python.exe'
if (Test-Path (Join-Path $MediRoot '.tooling\runtime\Scripts\python.exe')) {
    $MediPython = Join-Path $MediRoot '.tooling\runtime\Scripts\python.exe'
}
function Assert-MediExit([string]$Task) {
    if ($LASTEXITCODE -ne 0) { throw "$Task failed (exit $LASTEXITCODE)." }
}
function Assert-MediPython {
    if (-not (Test-Path -LiteralPath $MediPython)) { throw 'Run scripts/setup.ps1 to create the Python environment.' }
}
function Invoke-MediBackend {
    Assert-MediPython
    Push-Location (Join-Path $MediRoot 'backend')
    try {
        & $MediPython @args
        Assert-MediExit 'Backend command'
    } finally { Pop-Location }
}
function Invoke-MediFrontend {
    Push-Location (Join-Path $MediRoot 'frontend')
    try {
        & npm.cmd @args
        Assert-MediExit 'Frontend command'
    } finally { Pop-Location }
}
function Enter-MediLifecycle {
    New-Item -Path $MediStorage -ItemType Directory -Force | Out-Null
    try {
        [IO.File]::Open((Join-Path $MediStorage 'startup.lock'), [IO.FileMode]::OpenOrCreate, [IO.FileAccess]::ReadWrite, [IO.FileShare]::None)
    } catch [IO.IOException] {
        throw 'Another MediShare setup or startup is in progress. Wait for that command to finish.'
    }
}
function Get-MediPortOwners([int]$Port) {
    $endpoints = [Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners()
    if ($Port -notin $endpoints.Port) { return }
    $connections = @(Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue)
    if ($connections.Count) { $connections.OwningProcess | Sort-Object -Unique }
    else { 'unknown PID' }
}
function Get-MediService([int]$Port, [string]$Path, [string]$Module) {
    $owners = @(Get-MediPortOwners $Port)
    if (-not $owners.Count) { return }
    if ($owners.Count -eq 1 -and $owners[0] -isnot [string]) {
        $service = Get-CimInstance Win32_Process -Filter "ProcessId=$($owners[0])"
        $command = $service.CommandLine
        if ($command -and $command.IndexOf($Path, [StringComparison]::OrdinalIgnoreCase) -ge 0 -and $command.Contains($Module)) {
            return $owners[0]
        }
    }
    throw "Port $Port is occupied ($($owners -join ', ')). The listener is not identified as this workspace's $Module process. Stop the intended service in its own terminal or free the port, then retry. No process was stopped."
}
function Invoke-MediHealth([string]$Url) {
    try {
        (Invoke-WebRequest -UseBasicParsing -Uri $Url -TimeoutSec 2).StatusCode -eq 200
    } catch { $false }
}

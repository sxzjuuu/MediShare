[CmdletBinding(SupportsShouldProcess, ConfirmImpact='High')]
param()
. "$PSScriptRoot/common.ps1"
$target = [IO.Path]::GetFullPath((Join-Path $MediRoot 'storage\medishare-demo.db'))
$expected = [IO.Path]::GetFullPath((Join-Path $MediRoot 'storage')) + [IO.Path]::DirectorySeparatorChar
if (-not $target.StartsWith($expected, [StringComparison]::OrdinalIgnoreCase)) { throw 'Unexpected database location.' }
$storage = Split-Path -Parent $target
if ((Test-Path -LiteralPath $storage) -and ((Get-Item -LiteralPath $storage).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
    throw 'The storage directory resolves through a reparse point.'
}
if ($env:MEDISHARE_MODE -and $env:MEDISHARE_MODE -ne 'demo') { throw 'Demo reset requires demo mode.' }
if ($env:MEDISHARE_DB -and $env:MEDISHARE_DB -ne 'storage/medishare-demo.db') { throw 'The active database is not the standard demo path.' }
try {
    $null = Invoke-RestMethod -Uri 'http://localhost:8000/health' -TimeoutSec 2
    $running = $true
} catch { $running = $false }
if ($running) { throw 'Stop the backend before resetting the demo database.' }
if ($PSCmdlet.ShouldProcess($target,'Delete and recreate the local demonstration database')) {
    foreach ($file in @($target, "$target-wal", "$target-shm")) {
        if (Test-Path -LiteralPath $file) { Remove-Item -LiteralPath $file }
    }
    $env:MEDISHARE_DB = 'storage/medishare-demo.db'
    Invoke-MediBackend -m alembic upgrade head
    Invoke-MediBackend -m app.seed
}

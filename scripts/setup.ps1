param([switch]$SkipSeed)
. "$PSScriptRoot/common.ps1"
. "$PSScriptRoot/bootstrap.ps1"
$lock = Enter-MediLifecycle
try {
    $null = Get-MediService 8000 (Join-Path $MediRoot 'backend') 'app.main:app'
    Initialize-MediProject -SkipSeed:$SkipSeed
    Write-Host 'Setup complete. Run .\scripts\start.ps1'
} finally { $lock.Dispose() }

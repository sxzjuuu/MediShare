. "$PSScriptRoot/common.ps1"
Assert-MediPython
& $MediPython --version
& node --version
& npm.cmd --version
Invoke-MediBackend -m pip check
Invoke-MediBackend -m alembic current
Invoke-MediBackend -m app.ocr
Write-Host "Local environment file exists: $(Test-Path -LiteralPath (Join-Path $MediRoot '.env'))"
foreach ($port in @(8000, 5173)) {
    $owners = @(Get-MediPortOwners $port)
    if ($owners.Count) { Write-Host "Port $port listener PID: $($owners -join ', ')" }
    else { Write-Host "Port $port is free." }
}
foreach ($url in @('http://localhost:8000/ready','http://localhost:5173')) {
    try { Write-Host "$url HTTP $((Invoke-WebRequest -UseBasicParsing -Uri $url -TimeoutSec 3).StatusCode)" }
    catch { Write-Host "$url unavailable ($($_.Exception.Message))" }
}

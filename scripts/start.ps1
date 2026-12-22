param([ValidateRange(5, 180)][int]$TimeoutSeconds = 45, [switch]$SkipSeed)
. "$PSScriptRoot/common.ps1"
. "$PSScriptRoot/bootstrap.ps1"

$backendDir = Join-Path $MediRoot 'backend'
$frontendDir = Join-Path $MediRoot 'frontend'
$vite = Join-Path $frontendDir 'node_modules\vite\bin\vite.js'
$backend = $null
$frontend = $null
$backendListener = $null
$lock = Enter-MediLifecycle
try {
    $runningBackend = Get-MediService 8000 $backendDir 'app.main:app'
    $runningFrontend = Get-MediService 5173 $vite 'vite.js'
    if ($runningBackend -or $runningFrontend) {
        if ($runningBackend -and $runningFrontend -and (Invoke-MediHealth 'http://localhost:8000/ready') -and
            (Invoke-MediHealth 'http://localhost:5173/api/v1/system/config')) {
            Write-Host "MediShare is already running at http://localhost:5173 (frontend PID $runningFrontend, backend PID $runningBackend)."
            return
        }
        throw 'An incomplete MediShare instance is using a service port. Stop it in its original startup terminal, then run this command again.'
    }

    Initialize-MediProject -SkipSeed:$SkipSeed
    $backend = Start-Process -WindowStyle Hidden -FilePath $MediPython -WorkingDirectory $backendDir `
       -ArgumentList @('-m','uvicorn','app.main:app','--app-dir',('"{0}"' -f $backendDir),'--host','localhost','--port','8000') `
       -RedirectStandardOutput (Join-Path $MediStorage 'backend.log') -RedirectStandardError (Join-Path $MediStorage 'backend-error.log') -PassThru
    $frontend = Start-Process -WindowStyle Hidden -FilePath (Get-Command node).Source -WorkingDirectory $frontendDir `
       -ArgumentList @(('"{0}"' -f $vite),'--host','localhost','--port','5173','--strictPort') `
       -RedirectStandardOutput (Join-Path $MediStorage 'frontend.log') -RedirectStandardError (Join-Path $MediStorage 'frontend-error.log') -PassThru

    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    $ready = $false
    do {
        if ($backend.HasExited -or $frontend.HasExited) { throw 'A MediShare service failed to start. Inspect storage/backend-error.log and storage/frontend-error.log.' }
        $ready = (Invoke-MediHealth 'http://localhost:8000/ready') -and (Invoke-MediHealth 'http://localhost:5173/api/v1/system/config')
        if (-not $ready) { Start-Sleep -Milliseconds 350 }
    } until ($ready -or (Get-Date) -ge $deadline)
    if (-not $ready) { throw 'Services did not become ready. Run scripts/doctor.ps1 and inspect the storage logs.' }

    $boundBackend = Get-MediService 8000 $backendDir 'app.main:app'
    if ($boundBackend -and $boundBackend -ne $backend.Id) {
        $listener = Get-CimInstance Win32_Process -Filter "ProcessId=$boundBackend"
        if ($listener.ParentProcessId -eq $backend.Id) { $backendListener = Get-Process -Id $boundBackend }
    }
    Write-Host 'MediShare  http://localhost:5173'
    Write-Host 'Backend    http://localhost:8000'
    Write-Host 'API docs   http://localhost:8000/docs'
    Write-Host 'Press Ctrl+C in this terminal to stop the local services.'
    $lock.Dispose()
    $lock = $null
    while (-not $backend.HasExited -and -not $frontend.HasExited) { Start-Sleep -Seconds 1 }
    throw 'A local service stopped. Inspect the storage logs.'
} finally {
    if ($frontend -and -not $frontend.HasExited) { Stop-Process -InputObject $frontend }
    if ($backendListener -and -not $backendListener.HasExited) { Stop-Process -InputObject $backendListener }
    if ($backend -and -not $backend.HasExited) { Stop-Process -InputObject $backend }
    if ($lock) { $lock.Dispose() }
}

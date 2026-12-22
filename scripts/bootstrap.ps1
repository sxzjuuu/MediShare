function Initialize-MediProject([switch]$SkipSeed) {
    Get-Command node,npm.cmd -ErrorAction Stop | Out-Null
    $nodeVersion = (& node --version).TrimStart('v')
    Assert-MediExit 'Node version check'
    if ([int]($nodeVersion.Split('.')[0]) -lt 22) { throw 'Install Node.js 22 or newer.' }

    if (-not (Test-Path -LiteralPath $MediPython)) {
        Get-Command py -ErrorAction Stop | Out-Null
        & py -3.12 -m venv (Join-Path $MediRoot '.venv')
        Assert-MediExit 'Python 3.12 virtual environment'
    }
    & $MediPython -c 'import sys; sys.exit(sys.version_info[:2] not in ((3, 11), (3, 12)))'
    if ($LASTEXITCODE) { throw "MediShare needs Python 3.11 or 3.12. Check the project environment at $MediPython." }

    $frontendDir = Join-Path $MediRoot 'frontend'
    Push-Location $frontendDir
    try {
        & node (Join-Path $PSScriptRoot 'check-frontend.cjs')
        if ($LASTEXITCODE -ne 0) {
            $frontendOwners = @(
                Get-MediPortOwners 5173
                Get-CimInstance Win32_Process -Filter "Name='node.exe'" | Where-Object {
                    $_.CommandLine -and $_.CommandLine.IndexOf($frontendDir,[StringComparison]::OrdinalIgnoreCase) -ge 0 -and
                        $_.CommandLine -match '[\\/]vite[\\/]bin[\\/]vite\.js'
                } | Select-Object -ExpandProperty ProcessId
            ) | Sort-Object -Unique
            if ($frontendOwners.Count) {
                throw "Frontend dependencies need repair while a workspace frontend or port 5173 listener is running (PID $($frontendOwners -join ', ')). Stop the relevant service in its own terminal before running setup again. No process was stopped."
            }
            $installLog = Join-Path $MediStorage 'npm-install.log'
            $previousPreference = $ErrorActionPreference
            try {
                $ErrorActionPreference = 'Continue'
                & npm.cmd ci --no-fund --no-audit 2>&1 | Tee-Object -FilePath $installLog | ForEach-Object { Write-Host $_ }
                $installExit = $LASTEXITCODE
            } finally { $ErrorActionPreference = $previousPreference }
            if ($installExit) {
                if (Select-String -LiteralPath $installLog -Pattern 'EPERM|EBUSY|EACCES|(-4048)' -Quiet) {
                    throw "npm could not replace a locked dependency. Close the MediShare frontend terminal or application using the file named in $installLog, then rerun setup. No Node.js process was terminated."
                }
                throw "npm ci failed with exit $installExit. See $installLog."
            }
            & node (Join-Path $PSScriptRoot 'check-frontend.cjs')
            Assert-MediExit 'Installed frontend dependency and native module check'
        } else { Write-Host 'Frontend dependencies match the lockfile; skipping npm ci.' }
    } finally { Pop-Location }

    & $MediPython (Join-Path $PSScriptRoot 'check-runtime.py') (Join-Path $MediRoot 'backend\requirements.txt')
    if ($LASTEXITCODE -ne 0) {
        if (-not (Test-Path -LiteralPath (Join-Path (Split-Path -Parent $MediPython) 'pip.exe'))) {
            Invoke-MediBackend -m ensurepip --upgrade
        }
        Invoke-MediBackend -m pip install -r requirements.txt
        Invoke-MediBackend -m pip check
    } else { Write-Host 'Backend dependencies match requirements; skipping pip install.' }

    $environment = Join-Path $MediRoot '.env'
    if (-not (Test-Path -LiteralPath $environment)) {
        Copy-Item -LiteralPath (Join-Path $MediRoot '.env.example') -Destination $environment
    }
    if (-not (Invoke-MediHealth 'http://localhost:8000/ready')) {
        if (@(Get-MediPortOwners 8000).Count) { throw 'Port 8000 is occupied. Release it before migrating the local database.' }
        Invoke-MediBackend -m alembic upgrade head
        if (-not $SkipSeed) { Invoke-MediBackend -m app.seed }
    } else { Write-Host 'A ready backend is running; skipping migrations and demo seeding.' }
    Invoke-MediBackend -m app.ocr
}

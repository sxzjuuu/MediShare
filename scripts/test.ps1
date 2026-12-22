param([switch]$Browser)
. "$PSScriptRoot/common.ps1"
Invoke-MediBackend -m pytest -q
Invoke-MediFrontend test
Invoke-MediFrontend run lint
Invoke-MediFrontend run build
if ($Browser) { Invoke-MediFrontend run e2e }

param([string]$Clock)
. "$PSScriptRoot/common.ps1"
if ($Clock) { Invoke-MediBackend -m app.seed --clock $Clock }
else { Invoke-MediBackend -m app.seed }

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$runDir = Join-Path $root "run"

Write-Host "Stopping Meeting Assistant..."
foreach ($name in @("whisperlivekit", "ingest", "frontend-api", "cowagent")) {
    $pidFile = Join-Path $runDir "$name.pid"
    if (Test-Path $pidFile) {
        $processId = (Get-Content $pidFile -ErrorAction SilentlyContinue | Select-Object -First 1).Trim()
        if ($processId) {
            Stop-Process -Id ([int]$processId) -Force -ErrorAction SilentlyContinue
            Write-Host "[stop] $name (pid $processId)"
        }
        Remove-Item $pidFile -Force -ErrorAction SilentlyContinue
    }
}
Write-Host "Done."

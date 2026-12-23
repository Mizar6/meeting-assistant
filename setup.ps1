$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$cowAgent = Join-Path $root "CowAgent"
$wlkRoot = Join-Path $root "WhisperLiveKit"
$python311 = Join-Path $root "runtime\python311\python.exe"
$python312 = Join-Path $root "runtime\python312\python.exe"
$uv = Join-Path $root "tools\uv.exe"

if (-not (Test-Path $uv)) { throw "Missing tools\uv.exe" }

if (-not (Test-Path (Join-Path $cowAgent ".venv\Scripts\python.exe"))) {
    Write-Host "Creating CowAgent environment..."
    & $uv venv (Join-Path $cowAgent ".venv") --python $python311
    & $uv pip install --python (Join-Path $cowAgent ".venv\Scripts\python.exe") -r (Join-Path $cowAgent "requirements.txt")
    if ($LASTEXITCODE -ne 0) { throw "CowAgent dependency installation failed" }
}

if (-not (Test-Path (Join-Path $wlkRoot ".venv\Scripts\python.exe"))) {
    Write-Host "Creating WhisperLiveKit environment (this can take several minutes)..."
    Push-Location $wlkRoot
    try {
        & $uv sync --python $python312 --extra funasr --extra diarization-sortformer
        if ($LASTEXITCODE -ne 0) { throw "WhisperLiveKit dependency installation failed" }
    } finally {
        Pop-Location
    }
}

Write-Host "Environment setup complete."

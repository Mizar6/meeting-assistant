$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$cowAgent = Join-Path $root "CowAgent"
$wlkRoot = Join-Path $root "WhisperLiveKit"
$cowData = Join-Path $root "cow"
$logDir = Join-Path $root "logs"
$runDir = Join-Path $root "run"
$python311 = Join-Path $root "runtime\python311\python.exe"
$python312 = Join-Path $root "runtime\python312\python.exe"
$cowPython = Join-Path $cowAgent ".venv\Scripts\python.exe"
$wlkPython = Join-Path $wlkRoot ".venv\Scripts\python.exe"
$cowConfig = Join-Path $cowAgent "config.json"
$mcpConfig = Join-Path $cowData "mcp.json"

New-Item -ItemType Directory -Force $logDir, $runDir | Out-Null
Set-Location $root

function Set-PyVenvHome {
    param([string]$VenvDir, [string]$BaseDir)
    $cfg = Join-Path $VenvDir "pyvenv.cfg"
    if (-not (Test-Path $cfg)) { return }
    $lines = Get-Content $cfg
    $newLines = foreach ($line in $lines) {
        if ($line -match '^\s*home\s*=') {
            "home = $BaseDir"
        } elseif ($line -match '^\s*executable\s*=') {
            "executable = $BaseDir\python.exe"
        } else {
            $line
        }
    }
    [IO.File]::WriteAllLines($cfg, $newLines, (New-Object System.Text.UTF8Encoding($false)))
}

function Write-Utf8NoBom {
    param([string]$Path, [string]$Text)
    [IO.File]::WriteAllText($Path, $Text, (New-Object System.Text.UTF8Encoding($false)))
}

function Wait-Port {
    param([int]$Port, [int]$TimeoutSeconds = 120)
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        if (Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue) {
            return $true
        }
        Start-Sleep -Seconds 2
    }
    return $false
}

function Start-LocalService {
    param([string]$Name, [string]$Exe, [string[]]$ArgList, [string]$WorkDir, [int]$Port, [string]$PidFile)
    if (Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue) {
        Write-Host "[skip] $Name is already listening on port $Port"
        return $false
    }
    $out = Join-Path $logDir "$Name.out.log"
    $err = Join-Path $logDir "$Name.err.log"
    $p = Start-Process -FilePath $Exe -ArgumentList $ArgList -WorkingDirectory $WorkDir `
        -WindowStyle Hidden -PassThru -RedirectStandardOutput $out -RedirectStandardError $err
    $p.Id | Set-Content -Path $PidFile -Encoding ASCII
    Write-Host "[start] $Name (pid $($p.Id))"
    return $true
}

Write-Host "Preparing portable paths..."
if (-not (Test-Path $cowPython) -or -not (Test-Path $wlkPython)) {
    Write-Host "First run: installing dependencies..."
    & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $root "setup.ps1")
    if ($LASTEXITCODE -ne 0) { throw "Dependency setup failed" }
}
Set-PyVenvHome -VenvDir (Join-Path $cowAgent ".venv") -BaseDir (Join-Path $root "runtime\python311")
Set-PyVenvHome -VenvDir (Join-Path $wlkRoot ".venv") -BaseDir (Join-Path $root "runtime\python312")

if (-not (Test-Path $cowConfig)) { throw "Missing CowAgent config: $cowConfig" }
$cfg = Get-Content -Raw -Encoding UTF8 $cowConfig | ConvertFrom-Json
$cfg.agent_workspace = ($cowData -replace '\\', '/')
Write-Utf8NoBom -Path $cowConfig -Text ($cfg | ConvertTo-Json -Depth 30)

$mcp = @{
    mcpServers = @{
        meeting = @{
            command = $cowPython
            args = @((Join-Path $cowAgent "meeting\server.py"))
            env = @{
                MEETING_DATA_DIR = (Join-Path $cowData "meetings")
                MEETING_LLM_API_BASE = "https://api.deepseek.com/v1"
                MEETING_LLM_MODEL = "deepseek-flash"
                PYTHONIOENCODING = "utf-8"
            }
            timeout = 420
        }
    }
}
Write-Utf8NoBom -Path $mcpConfig -Text ($mcp | ConvertTo-Json -Depth 15)

$chatSessions = Join-Path $cowData "chat_sessions.json"
if (-not (Test-Path $chatSessions)) {
    Write-Utf8NoBom -Path $chatSessions -Text '{"sessions": []}'
}

$env:MEETING_DATA_DIR = Join-Path $cowData "meetings"
$env:CHAT_SESSIONS_PATH = $chatSessions
$env:MEETING_INGEST_URL = "http://127.0.0.1:8765/ingest"
$env:WLK_TRANSCRIBE_URL = "http://127.0.0.1:8000/v1/audio/transcriptions"
$env:WLK_INGEST_URL = "http://127.0.0.1:8765/ingest"
$env:HF_HOME = Join-Path $root "models\hf"
$env:MODELSCOPE_CACHE = Join-Path $root "models\modelscope"
$env:HF_ENDPOINT = "https://hf-mirror.com"
$env:CUDA_VISIBLE_DEVICES = ""
$env:NUMBA_DISABLE_JIT = "1"
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUTF8 = "1"

Write-Host "Starting WhisperLiveKit..."
Start-LocalService -Name "whisperlivekit" -Exe $wlkPython `
    -ArgList @("run_wlk.py", "--backend", "funasr", "--language", "auto", "--pcm-input", "--diarization", "--diarization-backend", "sortformer", "--host", "127.0.0.1", "--port", "8000") `
    -WorkDir $wlkRoot -Port 8000 -PidFile (Join-Path $runDir "whisperlivekit.pid") | Out-Null
if (-not (Wait-Port -Port 8000 -TimeoutSeconds 300)) {
    Write-Host "WARNING: WhisperLiveKit did not open port 8000. Check logs\whisperlivekit.*.log"
}

Write-Host "Starting ingest service..."
Start-LocalService -Name "ingest" -Exe $cowPython -ArgList @("meeting\ingest_server.py") `
    -WorkDir $cowAgent -Port 8765 -PidFile (Join-Path $runDir "ingest.pid") | Out-Null
Wait-Port -Port 8765 -TimeoutSeconds 60 | Out-Null

Write-Host "Starting meeting API..."
Start-LocalService -Name "frontend-api" -Exe $cowPython -ArgList @("meeting\frontend_api.py") `
    -WorkDir $cowAgent -Port 8770 -PidFile (Join-Path $runDir "frontend-api.pid") | Out-Null
Wait-Port -Port 8770 -TimeoutSeconds 60 | Out-Null

Write-Host "Starting CowAgent..."
Start-LocalService -Name "cowagent" -Exe $cowPython -ArgList @("app.py") `
    -WorkDir $cowAgent -Port 9899 -PidFile (Join-Path $runDir "cowagent.pid") | Out-Null
Wait-Port -Port 9899 -TimeoutSeconds 60 | Out-Null

Write-Host ""
Write-Host "Meeting Assistant is starting."
Write-Host "Open: http://127.0.0.1:8770/"
Write-Host "Logs: $logDir"
Start-Process "http://127.0.0.1:8770/" | Out-Null

# Start CowAgent with the local Vulkan Ollama backend.
# The CUDA backend crashes on this Windows 10 machine (cublasLt64_12.dll),
# so this script forces Ollama's Vulkan CPU/GPU path.
$env:OLLAMA_LLM_LIBRARY = "vulkan"
$env:OLLAMA_VULKAN = "1"
$env:OLLAMA_FLASH_ATTENTION = "0"
$env:PYTHONIOENCODING = "utf-8"

$ollama = "C:\Users\lucifer\AppData\Local\Programs\Ollama\ollama.exe"
if (-not (Get-Process -Name ollama -ErrorAction SilentlyContinue)) {
    Start-Process -FilePath $ollama -ArgumentList "serve" -WindowStyle Hidden
    Start-Sleep -Seconds 4
}

# Local HTTP endpoint for the recording/transcription layer.
if (-not (Get-NetTCPConnection -LocalPort 8765 -State Listen -ErrorAction SilentlyContinue)) {
    Start-Process -FilePath "C:\Users\lucifer\Desktop\CowAgent\.venv\Scripts\python.exe" `
        -ArgumentList "meeting\ingest_server.py" `
        -WorkingDirectory "C:\Users\lucifer\Desktop\CowAgent" `
        -WindowStyle Hidden
    Start-Sleep -Seconds 2
}

# Frontend REST API: meetings, minutes, structured data, capture controls.
if (-not (Get-NetTCPConnection -LocalPort 8770 -State Listen -ErrorAction SilentlyContinue)) {
    Start-Process -FilePath "C:\Users\lucifer\Desktop\CowAgent\.venv\Scripts\python.exe" `
        -ArgumentList "meeting\frontend_api.py" `
        -WorkingDirectory "C:\Users\lucifer\Desktop\CowAgent" `
        -WindowStyle Hidden
    Start-Sleep -Seconds 2
}

Set-Location "C:\Users\lucifer\Desktop\CowAgent"
& ".\.venv\Scripts\python.exe" app.py

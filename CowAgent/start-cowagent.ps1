# Compatibility entry point: start the whole meeting assistant from the
# repository root. The root start.ps1 starts WhisperLiveKit, the meeting
# services, and CowAgent without requiring a local LLM runtime.
$root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
& (Join-Path $root "start.ps1")

# The voice server on native Windows - best effort.
#
# The proven route on a Windows PC is WSL Ubuntu (GPU included):
#   wsl bash ~/care-companion/scripts/start_voice_server.sh
# and Windows reaches it at 127.0.0.1:8765 automatically. Use this native
# script only if you prefer to avoid WSL; some speech dependencies are
# Linux-first and may need attention on the first run.
#
# Run:  powershell -ExecutionPolicy Bypass -File scripts\start_voice_server.ps1
$ErrorActionPreference = "Stop"

$S2S     = if ($env:S2S_DIR)            { $env:S2S_DIR }            else { "$env:USERPROFILE\speech-to-speech" }
$Port    = if ($env:VOICE_PORT)         { [int]$env:VOICE_PORT }    else { 8765 }
$Speaker = if ($env:CARE_VOICE_SPEAKER) { $env:CARE_VOICE_SPEAKER } else { "Aiden" }
$Stt     = if ($env:CARE_STT)           { $env:CARE_STT }           else { "whisper" }
$SttModel= if ($env:CARE_STT_MODEL)     { $env:CARE_STT_MODEL }     else { "openai/whisper-large-v3-turbo" }
$Device  = if ($env:CARE_DEVICE)        { $env:CARE_DEVICE }        else { "cuda" }
$BrainUrl= if ($env:CARE_BRAIN_URL)     { $env:CARE_BRAIN_URL }     else { "http://127.0.0.1:8080/v1" }

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Host "uv is not installed. Install it once with:" -ForegroundColor Yellow
    Write-Host '  powershell -c "irm https://astral.sh/uv/install.ps1 | iex"'
    exit 1
}

if (-not (Test-Path $S2S)) {
    Write-Host "First run: installing the speech server into $S2S ..." -ForegroundColor Cyan
    git clone https://github.com/huggingface/speech-to-speech $S2S
    Push-Location $S2S; uv sync; Pop-Location
}

$busy = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
if ($busy) {
    Write-Host "Port $Port is already in use - a voice server may already be running." -ForegroundColor Yellow
    Write-Host "Stop it first, or set VOICE_PORT=8766 and run again."
    exit 1
}

Write-Host "Care Companion voice server (native Windows)" -ForegroundColor Cyan
Write-Host "  speech to text : $Stt ($SttModel)"
Write-Host "  voice          : qwen3, speaker $Speaker"
Write-Host "  device         : $Device     port: $Port"
Write-Host ""

Set-Location $S2S
while ($true) {
    uv run --no-sync speech-to-speech `
        --mode realtime --device $Device `
        --stt $Stt --stt_model_name $SttModel `
        --tts qwen3 `
        --qwen3_tts_model_name "Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice" `
        --qwen3_tts_speaker $Speaker `
        --llm_backend chat-completions `
        --responses_api_base_url $BrainUrl `
        --responses_api_api_key "not-needed" --responses_api_stream `
        --thresh 0.5 --min_speech_ms 500 --live_transcription_min_silence_ms 1200 `
        --ws_host 0.0.0.0 --ws_port $Port
    Write-Host "[watchdog] voice server stopped - restarting in 3s" -ForegroundColor Yellow
    Start-Sleep -Seconds 3
}

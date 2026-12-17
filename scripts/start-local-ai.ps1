param([string]$Root = 'D:\SurfaceTraceAI')
$ErrorActionPreference = 'Stop'
$env:OLLAMA_HOST = '127.0.0.1:11434'
$env:OLLAMA_NO_CLOUD = '1'
$env:OLLAMA_NUM_PARALLEL = '1'
$env:OLLAMA_MAX_LOADED_MODELS = '2'
$env:OLLAMA_MODELS = Join-Path $Root 'models'
$binary = Join-Path $Root 'bin\ollama.exe'
if (!(Test-Path -LiteralPath $binary)) { throw 'Extract the official Windows ZIP under bin first.' }
if (Get-NetTCPConnection -LocalPort 11434 -State Listen -ErrorAction SilentlyContinue) {
    throw 'Port 11434 is already in use. Check the existing listener first.'
}
Start-Process -FilePath $binary -ArgumentList 'serve' -WindowStyle Hidden -RedirectStandardError (Join-Path $Root 'service.log') -PassThru

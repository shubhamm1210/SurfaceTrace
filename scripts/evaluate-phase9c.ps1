param([switch]$BaselineOnly)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$output = Join-Path $root ('.local\phase9c-' + [guid]::NewGuid().ToString('N'))
$oldPath = $env:PYTHONPATH
$oldDocker = $env:AI_DOCKER
$oldContext = $env:AI_CONTEXT
$oldBytes = $env:AI_EMBED_BYTES
Push-Location (Join-Path $root 'backend')
try {
    $env:AI_DOCKER = '0'
    $env:AI_CONTEXT = '2048'
    $env:AI_EMBED_BYTES = '192'
    $env:PYTHONPATH = Join-Path $root '.venv\Lib\site-packages'
    New-Item -ItemType Directory -Path $output | Out-Null
    Write-Output "New reports go to $output"
    if (!$BaselineOnly) {
        curl.exe -fsS --noproxy '*' --max-time 5 http://127.0.0.1:11434/api/version
        if ($LASTEXITCODE) { throw 'Loopback Ollama is unavailable. Use -BaselineOnly for offline scoring.' }
        py -3.11 -B -c "import local_ai as ai; print(ai.provider.versions())"
        if ($LASTEXITCODE) { throw 'Check Python dependencies and installed local model names.' }
    }
    foreach ($split in @('dev','held')) {
        $arguments = @('-3.11','-B','evaluate_9c.py','--split',$split,'--output',(Join-Path $output "$split-v1.json"))
        if ($BaselineOnly) { $arguments += '--offline-baseline' }
        py @arguments
        if ($LASTEXITCODE) { throw "Evaluation failed on $split" }
    }
    if (!$BaselineOnly) {
        py -3.11 -B rank_9c.py --output (Join-Path $output 'ranking-v1.json')
        if ($LASTEXITCODE) { throw 'Retrieval sensitivity run failed.' }
    }
    Get-Content -Raw (Join-Path $output 'held-v1.json') | ConvertFrom-Json |
        Select-Object -ExpandProperty metrics | ConvertTo-Json -Depth 12
} finally {
    $env:PYTHONPATH = $oldPath
    $env:AI_DOCKER = $oldDocker
    $env:AI_CONTEXT = $oldContext
    $env:AI_EMBED_BYTES = $oldBytes
    Pop-Location
}

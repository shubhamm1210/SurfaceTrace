# Read-only inventory by default. -BuildIsolated creates a new project and volume.
param([switch]$BuildIsolated)
$ErrorActionPreference = 'Stop'
function Invoke-DockerCheck {
    & docker @args
    if ($LASTEXITCODE) { throw "Docker command failed ($LASTEXITCODE)" }
}
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    Get-Command docker -ErrorAction Stop | Select-Object Source
    Invoke-DockerCheck context show
    Invoke-DockerCheck version
    Invoke-DockerCheck compose version
    Invoke-DockerCheck compose ls
    Invoke-DockerCheck volume ls
    Invoke-DockerCheck ps -a --format '{{.Names}} {{.Image}} {{.Status}} {{.Ports}}'
    foreach ($project in 'surfacetrace','surfacetrace9b') {
        Invoke-DockerCheck compose -p $project ps -a
        Invoke-DockerCheck compose -p $project images
    }
    if (!$BuildIsolated) { return }
    foreach ($port in 58090,55190,55490) {
        if (Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue) {
            throw "Port $port is in use"
        }
    }
    $name = 'st9c' + [guid]::NewGuid().ToString('N')
    $path = Join-Path $PWD ".local\$name.yaml"
    New-Item -ItemType Directory -Force .local | Out-Null
    $spec = (Get-Content compose.yaml -Raw).Replace('127.0.0.1:8000:8000','127.0.0.1:58090:8000').Replace('127.0.0.1:5173:5173','127.0.0.1:55190:5173').Replace('$'+'{POSTGRES_PORT:-5432}','55490').Replace('$'+'{VITE_API_URL}','http://127.0.0.1:58090')
    $spec = $spec.Replace('POSTGRES_HOST: db', "POSTGRES_HOST: db" + [Environment]::NewLine + '      FRONTEND_ORIGINS: ''["http://127.0.0.1:55190"]''')
    [IO.File]::WriteAllText($path,$spec)
    $compose = @('compose','--project-directory',$PWD.Path,'--env-file','.env','-p',$name,'-f',$path)
    Write-Host "Project $name. To stop only this preview from the repository root run docker compose --project-directory . -p $name -f .local\$name.yaml stop"
    Invoke-DockerCheck @compose up --build -d --wait
    Invoke-DockerCheck @compose exec -T db postgres --version
    $url = 'http://127.0.0.1:58090'
    for ($i=0; $i -lt 60; $i++) {
        try {
            if ((Invoke-RestMethod "$url/health/db" -TimeoutSec 3).status -eq 'connected') { break }
        } catch {}
        Start-Sleep 2
    }
    if ($i -ge 60) { throw 'Isolated API did not connect' }
    Invoke-DockerCheck @compose exec -T api alembic current
    Invoke-DockerCheck @compose exec -T api alembic check
    1..2 | ForEach-Object { Invoke-DockerCheck @compose exec -T api python initialize.py --demo }
    Invoke-RestMethod "$url/priorities/summary"
    Invoke-RestMethod "$url/assistance/health"
    (Invoke-WebRequest 'http://127.0.0.1:55190' -UseBasicParsing).StatusCode
} finally { Pop-Location }

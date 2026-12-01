# Deploys the whole PracROC application to Docker on this machine (docker-compose.yml).
# 1. Backs up the database when its container is running (.runtime/backups/*.dump).
# 2. Builds the images, applies pending migrations and starts every container.
# 3. Waits until GET /api/v1/health/ready answers through the web front end.
#
#   powershell -ExecutionPolicy Bypass -File scripts/deployment/deploy.ps1 [-SkipBackup] [-TimeoutSeconds 300]
#
# See docs/operations/deployment.md.
param(
    [switch]$SkipBackup,
    [int]$TimeoutSeconds = 300
)

$ErrorActionPreference = 'Continue'
Set-Location (Resolve-Path (Join-Path $PSScriptRoot '..\..'))

if (-not (Test-Path '.env')) {
    Write-Warning '.env is missing: the connector will not start without a JWT_SECRET of at least 32 characters.'
}

# Published port of the web front end (PRACROC_WEB_PORT in the environment or .env).
$port = $env:PRACROC_WEB_PORT
if (-not $port -and (Test-Path '.env')) {
    $line = Get-Content '.env' | Where-Object { $_ -match '^\s*PRACROC_WEB_PORT\s*=' } | Select-Object -Last 1
    if ($line) { $port = ($line -split '=', 2)[1].Trim().Trim('"').Trim("'") }
}
if (-not $port) { $port = '5110' }

if (-not $SkipBackup) {
    $postgres = docker compose ps -q postgres
    if ($postgres) {
        $name = 'pracroc-' + (Get-Date -Format 'yyyyMMdd-HHmmss') + '-pre-deploy.dump'
        New-Item -ItemType Directory -Force '.runtime/backups' | Out-Null
        Write-Host "Backing up the database to .runtime/backups/$name"
        docker compose exec -T postgres pg_dump -U pracroc -d pracroc -Fc -f "/tmp/$name"
        if ($LASTEXITCODE -ne 0) { Write-Error 'Database backup failed; nothing was deployed.'; exit 1 }
        docker compose cp "postgres:/tmp/$name" ".runtime/backups/$name"
        if ($LASTEXITCODE -ne 0) { Write-Error 'Copying the backup out of the container failed; nothing was deployed.'; exit 1 }
        docker compose exec -T postgres rm -f "/tmp/$name" | Out-Null
    } else {
        Write-Host 'The database container is not running; no backup taken.'
    }
}

Write-Host 'Building images and starting the stack'
docker compose up -d --build
if ($LASTEXITCODE -ne 0) {
    Write-Host 'docker compose up failed. Recent logs:'
    docker compose logs --tail 60 migrate api connector relay scheduler web
    exit 1
}

$url = "http://127.0.0.1:$port/api/v1/health/ready"
Write-Host "Waiting for $url"
$deadline = (Get-Date).AddSeconds($TimeoutSeconds)
$ready = $false
while ((Get-Date) -lt $deadline) {
    try {
        $response = Invoke-WebRequest -UseBasicParsing -Uri $url -TimeoutSec 5
        if ($response.StatusCode -eq 200) { $ready = $true; break }
    } catch { }
    Start-Sleep -Seconds 3
}

docker compose ps
if (-not $ready) {
    Write-Host "Not ready after $TimeoutSeconds s. Recent logs:"
    docker compose logs --tail 60 api connector web
    exit 1
}
Write-Host "PracROC is up on http://localhost:$port"

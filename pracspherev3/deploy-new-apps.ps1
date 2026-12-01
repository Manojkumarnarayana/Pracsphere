# One-off (2026-11-02): start PracIPR, PracTDS, PracFEMA, PracLicenses; rebuild PracAudit and PracTax (IP / TDS moved out);
# restart the PracDevOps API so its stack list shows the new apps. Safe to re-run. Data volumes are kept.
#   powershell -ExecutionPolicy Bypass -File D:\pracspherev3\deploy-new-apps.ps1
$ErrorActionPreference = 'Continue'
$root = 'D:\pracspherev3'
docker network inspect pracsphere *> $null; if ($LASTEXITCODE -ne 0) { docker network create pracsphere | Out-Null }
$new = @(@{ App = 'PracIPR'; Web = 5742 }, @{ App = 'PracTDS'; Web = 5752 }, @{ App = 'PracFEMA'; Web = 5762 }, @{ App = 'PracLicenses'; Web = 5772 })
foreach ($a in $new) {
    Write-Host "== $($a.App): build and start" -ForegroundColor Cyan
    Push-Location (Join-Path $root $a.App)
    docker compose --env-file .env.docker up -d --build
    Pop-Location
}
foreach ($app in 'PracAudit', 'PracTax') {
    Write-Host "== ${app}: rebuild (no database change)" -ForegroundColor Cyan
    Push-Location (Join-Path $root $app)
    if (Test-Path .env.docker) { docker compose --env-file .env.docker up -d --build } else { docker compose up -d --build }
    Pop-Location
}
Write-Host "== PracDevOps API restart" -ForegroundColor Cyan
# The old 'PracDevOps API' task is disabled; 'PracSphere Startup Services' (startupservices.py) restarts the API after it exits.
Get-NetTCPConnection -LocalPort 8940 -State Listen -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force }
Start-ScheduledTask 'PracSphere Startup Services' -ErrorAction SilentlyContinue
Start-Sleep -Seconds 20
foreach ($a in $new) {
    try { $h = Invoke-RestMethod "http://127.0.0.1:$($a.Web)/api/health" -TimeoutSec 10; Write-Host "$($a.App): $($h.status) (db $($h.db), migrations $($h.migrations))" }
    catch { Write-Host "$($a.App): not answering yet on $($a.Web): $($_.Exception.Message)" -ForegroundColor Yellow }
}
Write-Host "Done. Next: PracHub > Admin > Register app with http://<app>-api:8000/api/manifest (see the reply in chat)."

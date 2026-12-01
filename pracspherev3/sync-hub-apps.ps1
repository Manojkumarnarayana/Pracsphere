# Register / refresh every Prac* app tile in PracHub (hub.db2.in) from each app's live manifest. Safe to re-run.
#   cd D:\pracspherev3; powershell -ExecutionPolicy Bypass -File D:\pracspherev3\sync-hub-apps.ps1
$hub = 'D:\pracspherev3\PracHub'
Push-Location $hub
$ea = @(); if (Test-Path .env.docker) { $ea = @('--env-file', '.env.docker') }
Get-Content -Raw backend\tools\sync_apps.py | docker compose @ea exec -T api python -
Pop-Location
Write-Host "Done. Reload https://hub.db2.in (new apps show under 'Available' for admins until you give people access in Admin)." -ForegroundColor Green

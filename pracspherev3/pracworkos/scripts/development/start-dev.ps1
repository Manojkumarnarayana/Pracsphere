param(
    [string]$ProjectRoot = "D:\pracspherev3\pracworkos"
)

$backend = Join-Path $ProjectRoot "backend"
$web = Join-Path $ProjectRoot "frontend/web"

Start-Process powershell -ArgumentList @(
    "-NoExit",
    "-Command",
    "Set-Location '$backend'; if (Test-Path '.\.venv\Scripts\Activate.ps1') { .\.venv\Scripts\Activate.ps1 }; uvicorn app.main:app --reload --port 8000"
)

Start-Process powershell -ArgumentList @(
    "-NoExit",
    "-Command",
    "Set-Location '$web'; pnpm dev"
)

Write-Host "PracWorkOS development services launched."
Write-Host "Backend: http://localhost:8000"
Write-Host "Swagger: http://localhost:8000/docs"
Write-Host "Web:     http://localhost:5173"

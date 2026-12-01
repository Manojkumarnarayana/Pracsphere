@echo off
rem Double-click to start PracIPR, PracTDS, PracFEMA, PracLicenses and rebuild PracAudit / PracTax (2026-11-02).
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0deploy-new-apps.ps1"
echo.
pause

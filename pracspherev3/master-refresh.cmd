@echo off
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File master-refresh.ps1 %*
pause

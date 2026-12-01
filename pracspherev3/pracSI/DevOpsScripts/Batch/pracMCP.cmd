@echo off
rem pracMCP: double-click to start; or pass start|stop|restart|status and any option of Powershell\pracMCP.ps1
rem   pracMCP.cmd stop      pracMCP.cmd status      pracMCP.cmd start -Migrate -With devstack      pracMCP.cmd start -Mode docker
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0..\Powershell\pracMCP.ps1" %*
if "%~1"=="" pause

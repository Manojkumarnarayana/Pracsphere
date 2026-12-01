@echo off
rem pracAgentLite: double-click to start; or pass start|stop|restart|status and any option of Powershell\pracAgentLite.ps1
rem   pracAgentLite.cmd stop      pracAgentLite.cmd status      pracAgentLite.cmd start -Migrate -With devstack      pracAgentLite.cmd start -Mode docker
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0..\Powershell\pracAgentLite.ps1" %*
if "%~1"=="" pause

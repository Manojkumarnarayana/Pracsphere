@echo off
rem pracAI: double-click to start; or pass start|stop|restart|status and any option of Powershell\pracAI.ps1
rem   pracAI.cmd stop      pracAI.cmd status      pracAI.cmd start -Migrate -With devstack      pracAI.cmd start -Mode docker
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0..\Powershell\pracAI.ps1" %*
if "%~1"=="" pause

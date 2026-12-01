@echo off
rem Double-click to deploy the pracSI apps (see deploy-pracsi.ps1). Log: state\deploy-pracsi-<time>.log
powershell -NoExit -ExecutionPolicy Bypass -File "%~dp0deploy-pracsi.ps1" -Yes

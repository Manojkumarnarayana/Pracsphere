@echo off
rem Runs the pracaisync CLI from this folder without installing it.
set PYTHONPATH=%~dp0;%PYTHONPATH%
py -3 -m pracaisync_cli %*

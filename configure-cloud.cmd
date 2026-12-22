@echo off
setlocal
cd /d "%~dp0"
set "OPENJARVIS_HOME=%~dp0..\echo-lite-config"
".venv\Scripts\python.exe" scripts\configure_echo_cloud.py
pause

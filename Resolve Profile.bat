@echo off
rem Resolve Profile - Oberflaeche starten (Windows, Entwicklungsumgebung).
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" (
    echo Erst einrichten:
    echo   py -3.13 -m venv .venv
    echo   .venv\Scripts\pip install -r requirements.txt
    pause
    exit /b 1
)
start "" ".venv\Scripts\pythonw.exe" launcher_gui.py %*

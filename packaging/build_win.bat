@echo off
rem Resolve Profile fuer Windows bauen. Ergebnis: dist\v<Version>\Resolve Profile\Resolve Profile.exe
rem Alte Builds werden nie ueberschrieben: __version__ in launcher.py erhoehen, dann bauen.
setlocal
cd /d "%~dp0.."
set "VPY=.venv\Scripts\python.exe"
if not exist "%VPY%" (
    echo Erst einrichten: py -3.13 -m venv .venv  und  .venv\Scripts\pip install -r requirements.txt
    pause
    exit /b 1
)
for /f "delims=" %%v in ('"%VPY%" -c "from launcher import __version__; print(__version__)"') do set "VERSION=%%v"
if not defined VERSION goto :fehler
set "OUT=dist\v%VERSION%"
if exist "%OUT%" (
    echo Build %OUT% existiert bereits und wird nicht ueberschrieben.
    echo Bitte __version__ in launcher.py erhoehen.
    pause
    exit /b 1
)
"%VPY%" -m pip install --quiet "pyinstaller>=6.6"
if errorlevel 1 goto :fehler
"%VPY%" -m PyInstaller packaging\ResolveProfile.spec --noconfirm --distpath "%OUT%" --workpath "build\v%VERSION%"
if errorlevel 1 goto :fehler
echo.
echo Fertig (Version %VERSION%): %OUT%\Resolve Profile\Resolve Profile.exe (den ganzen Ordner weitergeben)
pause
exit /b 0

:fehler
echo [FEHLER] Build fehlgeschlagen.
pause
exit /b 1

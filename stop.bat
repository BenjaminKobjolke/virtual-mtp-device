@echo off
rem Detach and stop only the session identified by the same ID used to start it.
setlocal
cd /d "%~dp0"

if "%~1"=="" (
    echo Usage: stop.bat ^<session-id^>
    exit /b 2
)

where usbip >nul 2>&1 || set "PATH=%PATH%;%ProgramFiles%\USBip"
uv run virtual-mtp-device stop "%~1"
if errorlevel 1 exit /b %errorlevel%
exit /b 0

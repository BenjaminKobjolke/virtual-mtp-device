@echo off
rem Start and attach one isolated session: start.bat <session-id> <folder>
setlocal
cd /d "%~dp0"

if "%~1"=="" (
    echo Usage: start.bat ^<session-id^> ^<folder^>
    exit /b 2
)
if "%~2"=="" (
    echo Usage: start.bat ^<session-id^> ^<folder^>
    exit /b 2
)

where usbip >nul 2>&1 || set "PATH=%PATH%;%ProgramFiles%\USBip"
uv run virtual-mtp-device start "%~1" "%~2"
if errorlevel 1 exit /b %errorlevel%
exit /b 0

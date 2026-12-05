@echo off
setlocal
cd /d "%~dp0"
uv sync || exit /b 1
where usbip >nul 2>&1 || if not exist "%ProgramFiles%\USBip\usbip.exe" (
    echo.
    echo usbip-win2 is not installed. Install it once, as admin:
    echo     winget install --id vadimgrn.usbip-win2 -e
    echo or download the signed release from https://github.com/vadimgrn/usbip-win2/releases
)

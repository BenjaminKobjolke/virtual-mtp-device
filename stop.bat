@echo off
rem Detach the virtual phone and stop the server.
setlocal
where usbip >nul 2>&1 || set "PATH=%PATH%;%ProgramFiles%\USBip"

usbip detach --all
if exist "%TEMP%\virtual-mtp-device.pid" (
    for /f %%p in (%TEMP%\virtual-mtp-device.pid) do taskkill /PID %%p /F >nul
    del "%TEMP%\virtual-mtp-device.pid"
)
echo Stopped.

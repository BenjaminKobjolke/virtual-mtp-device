@echo off
rem Serve [folder] (default: storage\) as a virtual phone and attach it to Windows.
setlocal
cd /d "%~dp0"
set "FOLDER=%~1"
if "%FOLDER%"=="" set "FOLDER=%~dp0storage"
rem git does not keep empty folders; the sample needs one
if not exist "%~dp0storage\Empty folder" mkdir "%~dp0storage\Empty folder"
where usbip >nul 2>&1 || set "PATH=%PATH%;%ProgramFiles%\USBip"

start "virtual-mtp-device" uv run virtual-mtp-device "%FOLDER%"

powershell -NoProfile -Command "for($i=0;$i -lt 30;$i++){try{(New-Object Net.Sockets.TcpClient('127.0.0.1',3240)).Close();exit 0}catch{Start-Sleep 1}};exit 1"
if errorlevel 1 (
    echo Server did not start on 127.0.0.1:3240, see the virtual-mtp-device window.
    exit /b 1
)

usbip attach -r 127.0.0.1 -b 1-1
if errorlevel 1 (
    echo usbip attach failed. Is usbip-win2 installed? See README.md.
    exit /b 1
)
echo Attached. The device appears under "This PC" in a few seconds.

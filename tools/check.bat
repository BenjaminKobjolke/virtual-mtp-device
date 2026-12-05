@echo off
rem Exits non-zero when the virtual phone or a file of storage\ is missing in the Shell namespace.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0check.ps1" %*
exit /b %errorlevel%

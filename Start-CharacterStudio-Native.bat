@echo off
setlocal
cd /d "%~dp0"

powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\run-desktop-with-backend.ps1"
if errorlevel 1 (
    echo.
    echo Character Studio could not be started.
    pause
)
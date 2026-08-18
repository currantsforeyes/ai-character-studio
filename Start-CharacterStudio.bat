@echo off
setlocal EnableExtensions
title Character Studio Launcher

set "ROOT=%~dp0"
set "BACKEND_HEALTH=http://127.0.0.1:8787/api/v1/health"
set "FRONTEND_URL=http://127.0.0.1:5173"

powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%ROOT%scripts\first-run.ps1" -RequireNative
if errorlevel 1 (
    echo First-run setup could not be completed.
    pause
    exit /b 1
)

if not exist "%ROOT%.venv-native\Scripts\python.exe" (
    echo Native Python environment not found.
    echo Run scripts\setup.ps1 and install the native requirements first.
    pause
    exit /b 1
)

if not exist "%ROOT%apps\desktop\node_modules" (
    echo Frontend dependencies not found.
    echo Run npm install in apps\desktop first.
    pause
    exit /b 1
)

echo Checking the Character Studio backend...
powershell.exe -NoLogo -NoProfile -Command "$r=try { Invoke-WebRequest -UseBasicParsing -Uri '%BACKEND_HEALTH%' -TimeoutSec 3 } catch { $null }; if($r -and $r.StatusCode -eq 200){exit 0}else{exit 1}"
if errorlevel 1 (
    echo First-run setup could not be completed.
    echo Starting the native CUDA backend...
    start "Character Studio Backend" powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -NoExit -File "%ROOT%scripts\run-native-backend.ps1"

    echo Waiting for the backend to become healthy...
    powershell.exe -NoLogo -NoProfile -Command "$deadline=(Get-Date).AddSeconds(180); do { try { $r=Invoke-WebRequest -UseBasicParsing -Uri '%BACKEND_HEALTH%' -TimeoutSec 3; if($r.StatusCode -eq 200){exit 0} } catch {}; Start-Sleep -Seconds 2 } while((Get-Date) -lt $deadline); exit 1"
    if errorlevel 1 echo Backend is still starting; the desktop will continue polling it.
) else (
    echo Backend is already running.
)

echo Checking the Character Studio desktop...
powershell.exe -NoLogo -NoProfile -Command "$r=try { Invoke-WebRequest -UseBasicParsing -Uri '%FRONTEND_URL%' -TimeoutSec 3 } catch { $null }; if($r -and $r.StatusCode -eq 200){exit 0}else{exit 1}"
if errorlevel 1 (
    echo First-run setup could not be completed.
    echo Starting the Vite desktop shell...
    start "Character Studio Desktop" powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -NoExit -Command "Set-Location -LiteralPath '%ROOT%apps\desktop'; npm run dev -- --host 127.0.0.1"

    echo Waiting for the desktop shell...
    powershell.exe -NoLogo -NoProfile -Command "$deadline=(Get-Date).AddSeconds(30); do { try { $r=Invoke-WebRequest -UseBasicParsing -Uri '%FRONTEND_URL%' -TimeoutSec 3; if($r.StatusCode -eq 200){exit 0} } catch {}; Start-Sleep -Seconds 1 } while((Get-Date) -lt $deadline)"
) else (
    echo Desktop shell is already running.
)

start "" "%FRONTEND_URL%"
echo Character Studio is launching at %FRONTEND_URL%.
exit /b 0

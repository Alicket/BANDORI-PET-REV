@echo off
setlocal
chcp 65001 >nul
title BandoriPet - Start as Administrator
cd /d "%~dp0"
set "PET_ROOT=%~dp0"

fltmc >nul 2>&1
if errorlevel 1 (
    echo Requesting administrator permission...
    powershell.exe -NoProfile -ExecutionPolicy Bypass -Command ^
        "Start-Process -FilePath '%~f0' -WorkingDirectory '%~dp0' -Verb RunAs"
    exit /b
)

if not exist "%PET_ROOT%venv\Scripts\pythonw.exe" (
    echo Project virtual environment not found:
    echo %PET_ROOT%venv\Scripts\pythonw.exe
    pause
    exit /b 1
)

if not exist "%PET_ROOT%native\pet_backend\target\release\bandori-pet-native.exe" (
    echo Native pet backend was not built:
    echo %PET_ROOT%native\pet_backend\target\release\bandori-pet-native.exe
    pause
    exit /b 1
)

set "RUNNING=0"
for /f %%I in ('powershell.exe -NoProfile -Command "@(Get-CimInstance Win32_Process ^| Where-Object { $_.Name -in @('python.exe','pythonw.exe') -and $_.CommandLine -like '*%PET_ROOT%main.py*' }).Count"') do set "RUNNING=%%I"
if not "%RUNNING%"=="0" (
    echo BandoriPet is already running from this project.
    timeout /t 3 /nobreak >nul
    exit /b 0
)

echo Starting BandoriPet as administrator...
start "" "%PET_ROOT%venv\Scripts\pythonw.exe" "%PET_ROOT%main.py"
timeout /t 2 /nobreak >nul
exit /b 0

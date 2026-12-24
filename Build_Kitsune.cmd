@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
title Kitsune - Build Windows Installer
where py.exe >nul 2>nul
if not errorlevel 1 (
    py -3 "%~dp0build_kitsune.py" %*
) else (
    python "%~dp0build_kitsune.py" %*
)
if errorlevel 1 (
    echo.
    echo Build failed. See build.log for details.
    pause
    exit /b 1
)
echo.
echo Done: see the release folder.
pause

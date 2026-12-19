@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel% equ 0 (
    set "PYTHON=py -3"
) else (
    where python >nul 2>nul
    if errorlevel 1 (
        echo Install Python 3 from https://python.org/ first.
        pause
        exit /b 1
    )
    set "PYTHON=python"
)
%PYTHON% -m pip install -r requirements.txt
if errorlevel 1 (
    echo Dependency installation failed.
    pause
    exit /b 1
)
%PYTHON% server.py
pause

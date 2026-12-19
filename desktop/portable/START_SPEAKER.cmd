@echo off
setlocal
cd /d "%~dp0"
title Speaker - Windows Audio Sender
if not exist "runtime\python.exe" (
  echo [ERROR] The runtime folder is missing.
  echo Please extract the WHOLE ZIP before launching.
  pause
  exit /b 1
)
echo Starting Speaker...
echo A six-digit PIN and the IP addresses will appear below.
echo.
"runtime\python.exe" "server.py"
echo.
echo Speaker has exited. Review any messages above.
pause

@echo off
setlocal
cd /d "%~dp0"
if not exist "runtime\pythonw.exe" (
 echo Speaker files incomplete. Extract the entire ZIP first.
 pause
 exit /b 1
)
start "" "runtime\pythonw.exe" "gui.py"

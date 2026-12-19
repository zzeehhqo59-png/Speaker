@echo off
setlocal
cd /d "%~dp0"
if not exist "runtime\pythonw.exe" (
 echo Speaker files incomplete. Extract the entire ZIP first.
 pause
 exit /b 1
)
set "TCL_LIBRARY=%~dp0tcl\tcl8.6"
set "TK_LIBRARY=%~dp0tcl\tk8.6"
start "" "runtime\pythonw.exe" "gui.py"

@echo off
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File "%~dp0Setup.ps1"
if errorlevel 1 echo Setup failed. See error above.
pause

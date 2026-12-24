@echo off
setlocal
if not exist "%~dp0collect-logs.ps1" (
    echo Extract the whole test ZIP, then run collect-logs.bat from that folder.
    pause
    exit /b 2
)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0collect-logs.ps1"
set "PARTY_RESULT=%ERRORLEVEL%"
echo.
pause
exit /b %PARTY_RESULT%

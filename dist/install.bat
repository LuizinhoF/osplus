@echo off
setlocal DisableDelayedExpansion
echo ======================================
echo           OSPlus - Installer
echo ======================================
echo.
if not exist "%~dp0practice.ps1" (
    echo [ERROR] Missing practice.ps1. Extract the complete OSPlus.zip first.
    pause
    exit /b 1
)
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "%~dp0practice.ps1" -Mode Install -Interactive
set "OSPLUS_RESULT=%errorlevel%"
if not "%OSPLUS_RESULT%"=="0" echo [ERROR] Install failed. See the message above.
pause
exit /b %OSPLUS_RESULT%

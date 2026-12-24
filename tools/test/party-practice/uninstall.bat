@echo off
setlocal
if not exist "%~dp0install.ps1" goto incomplete
if not exist "%~dp0common.ps1" goto incomplete
echo Restoring the installation before the Party Practice test...
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1" -Mode Uninstall
set "PARTY_RESULT=%ERRORLEVEL%"
if exist "%~dp0last-install-result.txt" type "%~dp0last-install-result.txt"
echo.
pause
exit /b %PARTY_RESULT%

:incomplete
echo Extract the whole test ZIP first, then run uninstall.bat from that folder.
echo The restore script and common.ps1 must be beside this file.
echo.
pause
exit /b 2

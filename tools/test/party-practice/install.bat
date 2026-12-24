@echo off
setlocal
if not exist "%~dp0install.ps1" goto incomplete
if not exist "%~dp0common.ps1" goto incomplete
if not exist "%~dp0bundle-manifest.json" goto incomplete
echo Installing the private OSPlus Party Practice test...
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1" -Mode Install
set "PARTY_RESULT=%ERRORLEVEL%"
if exist "%~dp0last-install-result.txt" type "%~dp0last-install-result.txt"
echo.
pause
exit /b %PARTY_RESULT%

:incomplete
echo This installer needs the other files from the ZIP beside it.
echo Close this window, right-click the ZIP and choose Extract All or Extract to.
echo Open the extracted folder, then double-click install.bat there.
echo Do not launch install.bat from inside WinRAR or the ZIP window.
echo.
pause
exit /b 2

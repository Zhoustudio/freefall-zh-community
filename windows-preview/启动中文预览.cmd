@echo off
rem For the official v0.3.0 MSI (offline-only preview), not a binary replacement.
setlocal EnableExtensions DisableDelayedExpansion
set "ERRORLEVEL="
chcp 65001 >nul
set "PY=%ProgramFiles%\Freefall\brain\python\python.exe"
if not exist "%PY%" goto missing
"%PY%" -I -B -X utf8 "%~dp0..\clients\windows\packaging\freefall-zh.py" --official-demo
set "CODE=%errorlevel%"
if not "%CODE%"=="0" pause
exit /b %CODE%
:missing
echo Install official Freefall v0.3.0 x64 MSI first using the verified SHA256.
pause
exit /b 1

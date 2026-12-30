@echo off
rem First-party localized menu. Python runs isolated; no PowerShell policy bypass.
setlocal EnableExtensions DisableDelayedExpansion
set "ERRORLEVEL="
chcp 65001 >nul
title Freefall
if not exist "%~dp0brain\python\python.exe" goto missing
if not exist "%~dp0freefall-zh.py" goto missing
"%~dp0brain\python\python.exe" -I -B -X utf8 "%~dp0freefall-zh.py"
set "CODE=%errorlevel%"
if not "%CODE%"=="0" pause
exit /b %CODE%
:missing
echo Freefall installation incomplete. Reinstall the verified package.
pause
exit /b 1

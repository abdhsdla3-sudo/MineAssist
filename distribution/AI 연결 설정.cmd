@echo off
setlocal EnableExtensions DisableDelayedExpansion
chcp 65001 >nul
if exist "%~dp0runtime\python.exe" (
    "%~dp0runtime\python.exe" -I -B -X utf8 "%~dp0ai-setup.py" --game-directory "%~dp0..\..\.." %*
    exit /b
)
py -3 -B -X utf8 "%~dp0ai-setup.py" --game-directory "%~dp0..\..\.." %*
exit /b %errorlevel%

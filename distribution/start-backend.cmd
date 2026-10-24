@echo off
setlocal EnableExtensions DisableDelayedExpansion
chcp 65001 >nul
where py >nul 2>nul
if errorlevel 1 (
    echo Python 실행기를 찾지 못했습니다. Python 3.11 이상을 설치하세요.
    exit /b 1
)
py -3 -X utf8 "%~dp0bundle.py" %*
exit /b %errorlevel%

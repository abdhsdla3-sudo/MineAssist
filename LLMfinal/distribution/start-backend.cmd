@echo off
setlocal EnableExtensions DisableDelayedExpansion
chcp 65001 >nul
if exist "%~dp0runtime\python.exe" (
    "%~dp0runtime\python.exe" -I -B -X utf8 "%~dp0bundle.py" %*
    exit /b
)
where py >nul 2>nul
if errorlevel 1 (
    echo 전용 Python이 없습니다. 수동 설치 폴더의 MineAssist-AI설치및복구.exe로 Backend를 복구하세요.
    exit /b 1
)
py -3 -X utf8 "%~dp0bundle.py" %*
exit /b %errorlevel%

@echo off
setlocal EnableExtensions DisableDelayedExpansion
chcp 65001 >nul
pushd "%~dp0"
if errorlevel 1 exit /b 1
echo Python 설정과 Backend·모드의 검사 및 빌드를 확인합니다.
echo 실제 게임이나 AI 모델은 실행하지 않습니다.
call "%~dp0start-backend.cmd" --check
if errorlevel 1 goto failed
cd /d "%~dp0"
call "%~dp0gradlew.bat" check build --no-daemon --console=plain
set "MINEASSIST_VERIFY_EXIT=%errorlevel%"
popd
exit /b %MINEASSIST_VERIFY_EXIT%

:failed
popd
exit /b 1

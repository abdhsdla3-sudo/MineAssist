@echo off
setlocal EnableExtensions DisableDelayedExpansion
chcp 65001 >nul
cd /d "%~dp0backend"
where py >nul 2>nul
if errorlevel 1 (
    echo Python 실행기를 찾지 못했습니다. Python 3.11 이상이 필요합니다.
    exit /b 1
)
py -3 -X utf8 -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)"
if errorlevel 1 (
    echo Python 3.11 이상인지 확인하세요.
    exit /b 1
)
if "%~1"=="--check" (
    py -3 -X utf8 -c "from mineassist_backend.llm import LLMConfig; LLMConfig.from_environment().validate(); print('Python 및 Backend 설정 확인 완료. 서버와 모델은 실행하지 않았습니다.')"
    exit /b
)
echo MineAssist Backend를 로컬 주소에서 실행합니다.
echo 이 창을 유지하세요. 종료하려면 Ctrl+C를 누르세요.
echo 모델을 자동 설치하거나 다운로드하지 않습니다.
py -3 -X utf8 -m mineassist_backend
if errorlevel 1 (
    echo Backend를 시작하지 못했습니다. 위 오류와 포트 8765 사용 여부를 확인하세요.
    exit /b 1
)
exit /b 0

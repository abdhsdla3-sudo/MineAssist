@echo off
setlocal EnableExtensions DisableDelayedExpansion
chcp 65001 >nul
set "MINEASSIST_LLM_PROVIDER=ollama"
if not defined MINEASSIST_LLM_MODEL (
    set "MINEASSIST_LLM_MODEL=qwen3:8b-q4_K_M"
    if exist "%LOCALAPPDATA%\Programs\Ollama\ollama.exe" (
        "%LOCALAPPDATA%\Programs\Ollama\ollama.exe" show qwen3:8b-q4_K_M >nul 2>nul
        if errorlevel 1 (
            "%LOCALAPPDATA%\Programs\Ollama\ollama.exe" show qwen3:4b-instruct-2507-q4_K_M >nul 2>nul
            if not errorlevel 1 set "MINEASSIST_LLM_MODEL=qwen3:4b-instruct-2507-q4_K_M"
        )
    )
)
set "MINEASSIST_LLM_URL=http://127.0.0.1:11434"
set "MINEASSIST_LLM_TIMEOUT=60"
echo 선택한 로컬 모델 %MINEASSIST_LLM_MODEL%을 사용합니다. Ollama가 실행 중이어야 합니다.
echo 이 실행기는 모델을 설치하거나 다운로드하지 않습니다.
call "%~dp0start-backend.cmd" %*
exit /b %errorlevel%

@echo off
setlocal EnableExtensions DisableDelayedExpansion
chcp 65001 >nul
rem 실제 플레이 평가용: AI Backend를 켜고, 게임에서 한 질문·당시 게임 상태·답변을 play-log 폴더에 저장한다.
rem 기록에는 인벤토리와 주변 블록 정보가 그대로 들어간다. 평소에는 start-ai-backend.cmd를 사용한다.
if not defined MINEASSIST_PLAY_LOG_DIR set "MINEASSIST_PLAY_LOG_DIR=%~dp0play-log"
echo 질문과 답변을 %MINEASSIST_PLAY_LOG_DIR% 에 기록합니다.
echo 플레이 후 play-log.cmd review 로 실제 결과를 입력하세요.
call "%~dp0start-ai-backend.cmd" %*
exit /b %errorlevel%

@echo off
setlocal EnableExtensions DisableDelayedExpansion
chcp 65001 >nul
rem 실제 플레이 기록 보기·검토·내보내기.
rem   play-log.cmd list            검토 안 된 기록
rem   play-log.cmd show <id>       기록 하나 자세히
rem   play-log.cmd review <id>     실제로 한 행동과 결과 입력
rem   play-log.cmd export 결과.csv  엑셀용 CSV
if not defined MINEASSIST_PLAY_LOG_DIR set "MINEASSIST_PLAY_LOG_DIR=%~dp0play-log"
cd /d "%~dp0backend"
py -3 -X utf8 -m mineassist_backend.play_log %*
exit /b %errorlevel%

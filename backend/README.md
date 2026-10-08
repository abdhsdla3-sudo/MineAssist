# MineAssist Backend

현재 Backend는 Python 표준 라이브러리만 사용하며 health/echo API, World Parser와 Structure Graph를 제공합니다.

## 테스트

```bat
cd /d "D:\마인크래프트 모드 파일\MineAssist\backend"
py -3 -m unittest discover -v
```

## 실행

```bat
cd /d "D:\마인크래프트 모드 파일\MineAssist\backend"
py -3 -m mineassist_backend
```

기본 주소는 `http://127.0.0.1:8765`이며 `/health`, `/echo`, `/parse`, `/graph` endpoint를 제공합니다.

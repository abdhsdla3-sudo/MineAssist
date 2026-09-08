# MineAssist

MineAssist는 Minecraft Java Edition의 실제 플레이어 및 월드 상태를 활용하는 Context-Aware AI Assistant 프로젝트입니다.

현재 구현 범위는 Phase 1~2입니다.

- Minecraft Java Edition 1.21.10
- Fabric Loader 0.17.3
- Fabric API 0.136.0+1.21.10
- Fabric 기반 프로젝트 구성
- `/ai status` 명령
- Python Backend, RAG, LLM 미구현

## 요구 사항

- Java 21
- 인터넷 연결(첫 Gradle 빌드 시 Minecraft/Fabric 의존성 다운로드)

## 빌드

Windows 명령 프롬프트에서 실행합니다.

```bat
cd /d "D:\마인크래프트 모드 파일\MineAssist"
gradlew.bat clean check build --no-daemon --console=plain
```

빌드 결과는 `fabric\build\libs\mineassist-0.1.0.jar`에 생성됩니다.

## 개발 클라이언트 실행

```bat
cd /d "D:\마인크래프트 모드 파일\MineAssist"
gradlew.bat :fabric:runClient --no-daemon --console=plain
```

월드에서 다음 명령을 실행합니다.

```text
/ai status
```

## 라이선스

Copyright (c) abdhs3. All rights reserved.

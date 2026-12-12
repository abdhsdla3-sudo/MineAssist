# 배경 생성 기록

- 생성일: 2026-12-12
- 방식: OpenAI 내장 `image_gen` 도구
- 결과: `minecraft-night-ai.png`
- 용도: 발표자료의 장식 배경. 실제 Minecraft 플레이 화면이나 실험 증빙이 아님.
- 참고 디자인: 기존 발표 이미지 slide09·slide11·slide12의 짙은 남색, 우측 상단 달, 하단 복셀 지형. 원본 발표 이미지 자체를 수정한 것은 아님.
- 텍스트와 표는 배경에 포함하지 않고 별도 편집 객체로 작성했다.

## 사용한 프롬프트

```text
Create a NEW 16:9 widescreen presentation background, 1920x1080 landscape, inspired by Minecraft voxel block worlds. No text, no letters, no logos, no UI, no slide numbers. Match a polished Korean academic Minecraft slide aesthetic: extremely dark midnight navy blue sky (#07152f to #142d50), subtle soft atmospheric gradient. The upper 82 percent and middle MUST remain almost completely empty dark navy negative space for editable white titles and dense tables later. Only the bottom 16 percent contains a finely detailed voxel landscape framing the slide: low grass-and-dirt block terraces at both bottom corners, dark blue stone blocks, sparse pixel grass, a single subtle warm lantern on each corner, a thin strip of dark water along the very bottom middle. Small redstone dust and a lever at bottom left, one unlit redstone lamp low at bottom right, all confined below the bottom 16 percent. Tiny sparse square stars and a small pale pixel square moon at x=92%, y=11% with very subtle glow. No bright nebula, no large objects in middle, no dramatic high mountains. Symmetric broad open composition with good readability, elegant crisp voxel art rendered with soft cinematic light, recognizable Minecraft-like block terrain, not photorealism. This is decorative generated artwork, not a real game screenshot. Keep overall background dark and subdued.
```

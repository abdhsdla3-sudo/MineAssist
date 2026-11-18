# Minecraft Wiki 자료의 출처와 이용 조건

이 자료는 비영리 MineAssist 프로젝트에서 검색 증강 생성(RAG)에 사용하기 위해 수집했다. 모델 가중치 학습에는 사용하지 않았다. 프로젝트 코드의 All-Rights-Reserved 표시는 아래 위키 기반 자료의 라이선스를 대체하지 않는다.

## 라이선스와 변경 사항

- 원문 저자: 각 언어 Minecraft Wiki 기여자들.
- 라이선스: [CC BY-NC-SA 3.0](https://creativecommons.org/licenses/by-nc-sa/3.0/).
- 본문 재사용·요약·번역에는 해당 라이선스가 적용된다. 이미지·음성·영상 파일은 수집 대상에서 제외했다.
- 변경 사항: HTML의 메뉴·스크립트·주석 표식·이미지를 제외하고 텍스트 단락을 추출했다. 활성 지식은 일부 일반 메커니즘을 한국어로 요약·편집하고 관측 한계를 덧붙였다.
- 출처 링크와 문서 수정 번호는 sources/wiki-import.json 및 knowledge/wiki_*.json에 보존했다. 아래 문서 이력 링크에서 기여자를 확인할 수 있다.
- CC BY-NC-SA 3.0은 비영리·저작자 표시·동일조건 공유 조건이다. 코드와 제3자 지식의 권리를 구분한다.

## 수집 범위와 버전 검토

영문·한국어 위키의 선택 문서 42개를 수집했다. 전체 위키 수집이나 학습을 완료한 것이 아니다. 수집 실패 4건은 manifest에 남긴다. 최신 문서에는 다른 에디션·최근 버전·과거 이력이 포함되므로 원문을 모두 Java 1.21.10 지식으로 등록하지 않았다. 17개 요약은 일반적인 Java 1.21.10 메커니즘으로 범위를 제한했다. 실제 게임의 모든 조건을 검증한 뜻은 아니다.

수집 도구는 tools/collect_wiki_knowledge.py이며 공개 기사 페이지를 요청한다. API·로그인·검색·사용자 문서 경로는 사용하지 않는다. 프로젝트 식별 User-Agent를 보내고 요청 사이에 1.5초를 둔다. 접근 오류 페이지는 지식으로 등록하지 않는다. 원본 HTML과 전체 추출 텍스트는 build/wiki-import/pages에 보관하며 기본 배포물에는 포함하지 않는다.

## 원문과 기여 이력

- [en · The Nether](https://minecraft.wiki/w/The_Nether) — 수정 3891994 · [기여 이력](https://minecraft.wiki/w/The_Nether?action=history)
- [ko · 네더](https://ko.minecraft.wiki/w/%EB%84%A4%EB%8D%94) — 수정 107594 · [기여 이력](https://ko.minecraft.wiki/w/%EB%84%A4%EB%8D%94?action=history)
- [en · The End](https://minecraft.wiki/w/The_End) — 수정 3900469 · [기여 이력](https://minecraft.wiki/w/The_End?action=history)
- [ko · 엔드](https://ko.minecraft.wiki/w/%EC%97%94%EB%93%9C) — 수정 107740 · [기여 이력](https://ko.minecraft.wiki/w/%EC%97%94%EB%93%9C?action=history)
- [en · Nether Portal](https://minecraft.wiki/w/Nether_Portal) — 수정 3885748 · [기여 이력](https://minecraft.wiki/w/Nether_Portal?action=history)
- [ko · 네더 차원문](https://ko.minecraft.wiki/w/%EB%84%A4%EB%8D%94_%EC%B0%A8%EC%9B%90%EB%AC%B8) — 수정 101603 · [기여 이력](https://ko.minecraft.wiki/w/%EB%84%A4%EB%8D%94_%EC%B0%A8%EC%9B%90%EB%AC%B8?action=history)
- [en · End portal](https://minecraft.wiki/w/End_portal) — 수정 3899036 · [기여 이력](https://minecraft.wiki/w/End_portal?action=history)
- [ko · 엔드 차원문](https://ko.minecraft.wiki/w/%EC%97%94%EB%93%9C_%EC%B0%A8%EC%9B%90%EB%AC%B8) — 수정 95850 · [기여 이력](https://ko.minecraft.wiki/w/%EC%97%94%EB%93%9C_%EC%B0%A8%EC%9B%90%EB%AC%B8?action=history)
- [en · Bed](https://minecraft.wiki/w/Bed) — 수정 3903414 · [기여 이력](https://minecraft.wiki/w/Bed?action=history)
- [ko · 침대](https://ko.minecraft.wiki/w/%EC%B9%A8%EB%8C%80) — 수정 105270 · [기여 이력](https://ko.minecraft.wiki/w/%EC%B9%A8%EB%8C%80?action=history)
- [en · Respawn Anchor](https://minecraft.wiki/w/Respawn_Anchor) — 수정 3903426 · [기여 이력](https://minecraft.wiki/w/Respawn_Anchor?action=history)
- [ko · 리스폰 정박기](https://ko.minecraft.wiki/w/%EB%A6%AC%EC%8A%A4%ED%8F%B0_%EC%A0%95%EB%B0%95%EA%B8%B0) — 수정 105073 · [기여 이력](https://ko.minecraft.wiki/w/%EB%A6%AC%EC%8A%A4%ED%8F%B0_%EC%A0%95%EB%B0%95%EA%B8%B0?action=history)
- [en · Water](https://minecraft.wiki/w/Water) — 수정 3903405 · [기여 이력](https://minecraft.wiki/w/Water?action=history)
- [ko · 물](https://ko.minecraft.wiki/w/%EB%AC%BC) — 수정 91063 · [기여 이력](https://ko.minecraft.wiki/w/%EB%AC%BC?action=history)
- [ko · 피글린](https://ko.minecraft.wiki/w/%ED%94%BC%EA%B8%80%EB%A6%B0) — 수정 106745 · [기여 이력](https://ko.minecraft.wiki/w/%ED%94%BC%EA%B8%80%EB%A6%B0?action=history)
- [en · Enderman](https://minecraft.wiki/w/Enderman) — 수정 3903110 · [기여 이력](https://minecraft.wiki/w/Enderman?action=history)
- [ko · 엔더맨](https://ko.minecraft.wiki/w/%EC%97%94%EB%8D%94%EB%A7%A8) — 수정 107432 · [기여 이력](https://ko.minecraft.wiki/w/%EC%97%94%EB%8D%94%EB%A7%A8?action=history)
- [ko · 엔더 드래곤](https://ko.minecraft.wiki/w/%EC%97%94%EB%8D%94_%EB%93%9C%EB%9E%98%EA%B3%A4) — 수정 107455 · [기여 이력](https://ko.minecraft.wiki/w/%EC%97%94%EB%8D%94_%EB%93%9C%EB%9E%98%EA%B3%A4?action=history)
- [en · Blaze](https://minecraft.wiki/w/Blaze) — 수정 3901924 · [기여 이력](https://minecraft.wiki/w/Blaze?action=history)
- [ko · 블레이즈](https://ko.minecraft.wiki/w/%EB%B8%94%EB%A0%88%EC%9D%B4%EC%A6%88) — 수정 105083 · [기여 이력](https://ko.minecraft.wiki/w/%EB%B8%94%EB%A0%88%EC%9D%B4%EC%A6%88?action=history)
- [en · Eye of Ender](https://minecraft.wiki/w/Eye_of_Ender) — 수정 3884976 · [기여 이력](https://minecraft.wiki/w/Eye_of_Ender?action=history)
- [ko · 엔더의 눈](https://ko.minecraft.wiki/w/%EC%97%94%EB%8D%94%EC%9D%98_%EB%88%88) — 수정 106833 · [기여 이력](https://ko.minecraft.wiki/w/%EC%97%94%EB%8D%94%EC%9D%98_%EB%88%88?action=history)
- [en · Food](https://minecraft.wiki/w/Food#Hunger) — 수정 3899008 · [기여 이력](https://minecraft.wiki/w/Food#Hunger?action=history)
- [ko · 허기](https://ko.minecraft.wiki/w/%ED%97%88%EA%B8%B0) — 수정 97462 · [기여 이력](https://ko.minecraft.wiki/w/%ED%97%88%EA%B8%B0?action=history)
- [en · Food](https://minecraft.wiki/w/Food) — 수정 3899008 · [기여 이력](https://minecraft.wiki/w/Food?action=history)
- [ko · 식료품](https://ko.minecraft.wiki/w/%EC%8B%9D%EB%A3%8C%ED%92%88) — 수정 107037 · [기여 이력](https://ko.minecraft.wiki/w/%EC%8B%9D%EB%A3%8C%ED%92%88?action=history)
- [en · Shield](https://minecraft.wiki/w/Shield) — 수정 3903506 · [기여 이력](https://minecraft.wiki/w/Shield?action=history)
- [ko · 방패](https://ko.minecraft.wiki/w/%EB%B0%A9%ED%8C%A8) — 수정 103028 · [기여 이력](https://ko.minecraft.wiki/w/%EB%B0%A9%ED%8C%A8?action=history)
- [en · Redstone circuits](https://minecraft.wiki/w/Redstone_circuits) — 수정 3826204 · [기여 이력](https://minecraft.wiki/w/Redstone_circuits?action=history)
- [ko · 레드스톤 회로](https://ko.minecraft.wiki/w/%EB%A0%88%EB%93%9C%EC%8A%A4%ED%86%A4_%ED%9A%8C%EB%A1%9C) — 수정 105808 · [기여 이력](https://ko.minecraft.wiki/w/%EB%A0%88%EB%93%9C%EC%8A%A4%ED%86%A4_%ED%9A%8C%EB%A1%9C?action=history)
- [en · Redstone Dust](https://minecraft.wiki/w/Redstone_Dust) — 수정 3883008 · [기여 이력](https://minecraft.wiki/w/Redstone_Dust?action=history)
- [ko · 레드스톤 가루](https://ko.minecraft.wiki/w/%EB%A0%88%EB%93%9C%EC%8A%A4%ED%86%A4_%EA%B0%80%EB%A3%A8) — 수정 105348 · [기여 이력](https://ko.minecraft.wiki/w/%EB%A0%88%EB%93%9C%EC%8A%A4%ED%86%A4_%EA%B0%80%EB%A3%A8?action=history)
- [en · Redstone Torch](https://minecraft.wiki/w/Redstone_Torch) — 수정 3892943 · [기여 이력](https://minecraft.wiki/w/Redstone_Torch?action=history)
- [ko · 레드스톤 횃불](https://ko.minecraft.wiki/w/%EB%A0%88%EB%93%9C%EC%8A%A4%ED%86%A4_%ED%9A%83%EB%B6%88) — 수정 97771 · [기여 이력](https://ko.minecraft.wiki/w/%EB%A0%88%EB%93%9C%EC%8A%A4%ED%86%A4_%ED%9A%83%EB%B6%88?action=history)
- [en · Redstone Repeater](https://minecraft.wiki/w/Redstone_Repeater) — 수정 3889176 · [기여 이력](https://minecraft.wiki/w/Redstone_Repeater?action=history)
- [ko · 레드스톤 중계기](https://ko.minecraft.wiki/w/%EB%A0%88%EB%93%9C%EC%8A%A4%ED%86%A4_%EC%A4%91%EA%B3%84%EA%B8%B0) — 수정 107999 · [기여 이력](https://ko.minecraft.wiki/w/%EB%A0%88%EB%93%9C%EC%8A%A4%ED%86%A4_%EC%A4%91%EA%B3%84%EA%B8%B0?action=history)
- [en · Redstone Comparator](https://minecraft.wiki/w/Redstone_Comparator) — 수정 3889790 · [기여 이력](https://minecraft.wiki/w/Redstone_Comparator?action=history)
- [ko · 레드스톤 비교기](https://ko.minecraft.wiki/w/%EB%A0%88%EB%93%9C%EC%8A%A4%ED%86%A4_%EB%B9%84%EA%B5%90%EA%B8%B0) — 수정 98150 · [기여 이력](https://ko.minecraft.wiki/w/%EB%A0%88%EB%93%9C%EC%8A%A4%ED%86%A4_%EB%B9%84%EA%B5%90%EA%B8%B0?action=history)
- [en · Redstone Lamp](https://minecraft.wiki/w/Redstone_Lamp) — 수정 3844060 · [기여 이력](https://minecraft.wiki/w/Redstone_Lamp?action=history)
- [ko · 레드스톤 조명](https://ko.minecraft.wiki/w/%EB%A0%88%EB%93%9C%EC%8A%A4%ED%86%A4_%EC%A1%B0%EB%AA%85) — 수정 105705 · [기여 이력](https://ko.minecraft.wiki/w/%EB%A0%88%EB%93%9C%EC%8A%A4%ED%86%A4_%EC%A1%B0%EB%AA%85?action=history)
- [en · Lever](https://minecraft.wiki/w/Lever) — 수정 3892423 · [기여 이력](https://minecraft.wiki/w/Lever?action=history)
- [ko · 레버](https://ko.minecraft.wiki/w/%EB%A0%88%EB%B2%84) — 수정 92570 · [기여 이력](https://ko.minecraft.wiki/w/%EB%A0%88%EB%B2%84?action=history)

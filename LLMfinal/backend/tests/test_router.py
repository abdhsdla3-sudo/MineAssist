from __future__ import annotations

import unittest

from mineassist_backend.parser import RequestValidationError
from mineassist_backend.router import route_question


class RouterTest(unittest.TestCase):
    def test_barrel_questions_do_not_confuse_unrelated_korean_words(self) -> None:
        for question in ("통으로 아이템이 안 들어가", "이 통이 가득 찼어", "나무통 확인", "배럴 확인", "barrel is full"):
            with self.subTest(question=question):
                self.assertEqual("engineering", route_question(question).mode)
        for question in ("통신이 안돼", "통과하는 방법", "보통 뭐부터 해야해", "barreled story", "통 제작법"):
            with self.subTest(question=question):
                self.assertEqual("basic", route_question(question).mode)

    def test_obtaining_an_item_is_not_a_device_question(self) -> None:
        for question in ("셜커 상자는 어떻게 얻어?", "셜커 상자 어디서 구해?", "비교기는 어디서 얻어?"):
            with self.subTest(question=question):
                self.assertEqual("basic", route_question(question).mode)
        for question in ("셜커 상자가 가득 찼어", "호퍼에서 아이템을 못 얻어", "레드스톤 신호를 어디서 얻어?"):
            with self.subTest(question=question):
                self.assertEqual("engineering", route_question(question).mode)

    def test_basic_questions_only_need_player(self) -> None:
        for question in ("나 지금 광질 가도 돼?", "횃불을 어떻게 만들어?", "네더 준비", "정체를 모르는 질문"):
            with self.subTest(question=question):
                self.assertEqual("basic", route_question(question).mode)
                self.assertEqual("player", route_question(question).sensor_profile)

    def test_engineering_questions_need_structure(self) -> None:
        for question in ("이 공장 왜 안 돌아가?", "호퍼가 멈췄어", "이 회로 봐줘", "My HOPPER is locked", "용광로가 안돼", "훈연기 확인", "smoker is not cooking", "blast furnace is stuck", "관측기 감지면", "피스톤이 안 밀어", "제작기 자동 제작", "구리 전구가 안 꺼져", "powered rail is not moving"):
            with self.subTest(question=question):
                self.assertEqual("engineering", route_question(question).mode)
                self.assertEqual("player_structure", route_question(question).sensor_profile)

    def test_redstone_component_questions_reach_engineering_knowledge(self) -> None:
        for question in ("나무 버튼이랑 돌 버튼 신호 차이", "감압판 종류별 차이가 뭐야?", "스컬크 감지기가 뭘 감지해?",
                         "덫 상자 열면 신호가 나와?", "슬라임 블록이랑 꿀 블록 차이", "버튼 하나로 켜고 끄는 회로",
                         "밤에 자동으로 켜지는 가로등 만들기", "how does a t flip-flop work"):
            with self.subTest(question=question):
                self.assertEqual("engineering", route_question(question).mode)
        # 신호기 (beacon) contains 신호 but is a survival block; recipes still win.
        for question in ("신호기 어떻게 써?", "신호기 피라미드", "버튼 만드는 법"):
            with self.subTest(question=question):
                self.assertEqual("basic", route_question(question).mode)

    def test_building_brewing_and_constructions_are_not_crafting_recipes(self) -> None:
        for question in ("철 골렘 만드는 법", "눈 골렘 만드는 법", "야간 투시 물약 만드는 법", "물 엘리베이터 만드는 법", "삽으로 흙길 만드는 법",
                         "네더 차원문 만드는 법", "호퍼로 아이템 분류기 만드는 법", "철팜 어떻게 만들어?", "조약돌 생성기 만드는 법",
                         "주민 교역소 만드는 법", "네더 고속도로 만드는 법", "닭 자동 농장 만드는 법"):
            with self.subTest(question=question):
                self.assertNotEqual("recipe_question", route_question(question).reason)
        # Community farm words must not swallow ordinary item recipes.
        for question in ("횃불 만드는 법", "철 곡괭이 만들어", "엔더의 눈 만드는 법"):
            with self.subTest(question=question):
                self.assertEqual("recipe_question", route_question(question).reason)
        for question in ("횃불을 어떻게 만들어?", "호퍼 만드는 법", "철 골렘 제작법"):
            with self.subTest(question=question):
                self.assertEqual("recipe_question", route_question(question).reason)
        self.assertEqual("engineering", route_question("호퍼로 아이템 분류기 만드는 법").mode)

    def test_recipe_takes_precedence(self) -> None:
        self.assertEqual("basic", route_question("호퍼 제작법 알려줘").mode)

    def test_english_boundaries(self) -> None:
        self.assertEqual("basic", route_question("grasshopper story").mode)

    def test_invalid_questions_rejected(self) -> None:
        for question in (None, 42, "", "  ", "x" * 501):
            with self.subTest(question=question), self.assertRaises(RequestValidationError):
                route_question(question)


if __name__ == "__main__":
    unittest.main()

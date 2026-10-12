from __future__ import annotations

import unittest

from mineassist_backend.parser import RequestValidationError
from mineassist_backend.router import route_question


class RouterTest(unittest.TestCase):
    def test_basic_questions_only_need_player(self) -> None:
        for question in ("나 지금 광질 가도 돼?", "횃불을 어떻게 만들어?", "네더 준비", "정체를 모르는 질문"):
            with self.subTest(question=question):
                self.assertEqual("basic", route_question(question).mode)
                self.assertEqual("player", route_question(question).sensor_profile)

    def test_engineering_questions_need_structure(self) -> None:
        for question in ("이 공장 왜 안 돌아가?", "호퍼가 멈췄어", "이 회로 봐줘", "My HOPPER is locked"):
            with self.subTest(question=question):
                self.assertEqual("engineering", route_question(question).mode)
                self.assertEqual("player_structure", route_question(question).sensor_profile)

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

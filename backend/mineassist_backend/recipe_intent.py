"""Keep exact recipe facts separate from survival and circuit explanations."""
import re
from .knowledge_intent import is_harvest_question


def is_recipe_question(question: str) -> bool:
    explicit = any(word in question for word in ("제작법", "조합법", "레시피", "크래프팅"))
    if not explicit and is_harvest_question(question):
        return False
    # Golems and portals are built in the world, potions are brewed, and elevators/streetlights/farms/
    # paths/item sorters are constructions: "만드는 법" for these is not a crafting-table recipe.
    if not explicit and (any(word in question for word in ("회로", "논리", "게이트", "공장", "자동화", "골렘", "물약", "포션",
                                                             "엘리베이터", "물엘베", "가로등", "농장", "흙길",
                                                             "차원문", "포탈", "포털", "분류기", "정렬기"))
                         or re.search(r"\b(circuit|gate|factory|automation|portal|sorter)\b", question, re.I)):
        return False
    return explicit or any(word in question for word in ("만드는 법", "만드는법", "어떻게 만들", "만들려", "만들어", "만들 수")) or bool(re.search(r"\b(recipe|crafting|craft|how to make)\b", question, re.I))

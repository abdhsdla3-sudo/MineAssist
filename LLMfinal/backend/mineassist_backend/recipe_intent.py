"""Keep exact recipe facts separate from survival and circuit explanations."""
import re
from .knowledge_intent import is_harvest_question
from .korean import normalize_question, context_question_kind


def is_recipe_question(question: str) -> bool:
    question = normalize_question(question)
    explicit = any(word in question for word in ("제작법", "조합법", "레시피", "크래프팅"))
    if not explicit and context_question_kind(question):
        return False
    if not explicit and is_harvest_question(question):
        return False
    # Golems and portals are built in the world, potions are brewed, and elevators/streetlights/farms/
    # paths/item sorters/generators/trading halls/highways are constructions: "만드는 법" for these
    # is not a crafting-table recipe. "팜" is community shorthand for a farm (철팜, 금팜).
    if not explicit and (any(word in question for word in ("회로", "논리", "게이트", "공장", "자동화", "골렘", "물약", "포션",
                                                             "엘리베이터", "물엘베", "가로등", "농장", "팜", "흙길", "생성기",
                                                             "교역소", "거래소", "고속도로", "얼음 길", "얼음길", "허브", "자동 ",
                                                             "차원문", "포탈", "포털", "분류기", "정렬기"))
                         or re.search(r"\b(circuit|gate|factory|automation|portal|sorter)\b", question, re.I)):
        return False
    # "캠핑장 만들어서 …", "만들어 놨는데" tell what the player already built, not ask for a recipe.
    making = re.sub(r"만들어\s?(?:서|놓|놨|봤|보니|두|뒀|둔)", " ", question)
    return explicit or any(word in making for word in ("만드는 법", "만드는법", "어떻게 만들", "만들려", "만들어", "만들 수", "만듦", "만듬", "만드냐")) or bool(re.search(r"\b(recipe|crafting|craft|how to make)\b", question, re.I))

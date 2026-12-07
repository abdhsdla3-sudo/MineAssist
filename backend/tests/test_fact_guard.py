import unittest

from mineassist_backend import fact_guard
from mineassist_backend.models import InventorySlot, ItemStack, PlayerSnapshot


def item(item_id: str, name: str = "", count: int = 1) -> ItemStack:
    return ItemStack(item_id, name or item_id, count, 64, 0, 0)


AIR = item("minecraft:air", count=0)


def player(*items: ItemStack) -> PlayerSnapshot:
    slots = tuple(InventorySlot(index, "hotbar", stack) for index, stack in enumerate(items))
    return PlayerSnapshot(0, 64, 0, "minecraft:overworld", 20, 20, 20, 5, items[0] if items else AIR, AIR, slots,
                          {"head": AIR, "chest": AIR, "legs": AIR, "feet": AIR})


class FalseClaimTest(unittest.TestCase):
    # Wrong sentences that real 4B/8B/9B runs produced (docs/knowledge/evidence).
    OBSERVED_ERRORS = {
        "필요 시 나무를 부수어 밀 씨앗을 얻어 빵을 만들 수도 있습니다.": "seeds_from_trees",
        "사과나 밀 씨앗으로 빵을 만들 수도 있으니, 주변을 확인해 보세요.": "bread_not_wheat",
        "밤이 오기 전에 나무를 베어 횃불을 만들고, 구조물을 만들어야 합니다.": "torch_wood_only",
        "독 효과는 체력 감소 속도를 늦추는 것이지 즉시 사망으로 이어지지 않으므로, 현재 상태는 위험하지 않습니다.": "poison_slows_loss",
        "Minecraft Wiki에 따르면 0틱 펄스 기능이 제거되어 식물이 즉시 자라지 않으며, 일반 농장을 쓰세요.": "zero_tick_pulse_removed",
        "흐르는 용암이 물에 닿으면 흑요석이 생성되므로, 물과 용암 사이에 공간을 두세요.": "lava_flow_obsidian",
        "엔더맨 농장은 오버월드에서도 뒤틀린 숲 근처에 짓는 것이 좋습니다.": "nether_biome_overworld",
        "엔더맨은 멀리서 화살이나 광선을 쏘므로 피하는 것이 가장 좋습니다.": "enderman_beam",
        "스폰 지점 근처 청크는 항상 로드되지만, 플레이어가 이동하면 로드되지 않을 수 있습니다.": "spawn_chunk_loaded",
        "요새 주변에는 블레이즈 막대가 있을 수 있으니, 이를 통해 위치를 파악할 수 있습니다.": "blaze_rod_locates_fortress",
    }
    CORRECT = (
        "풀을 부수면 밀 씨앗이 나오고, 그 씨앗을 심어 밀 3개를 얻어 빵을 만들 수 있습니다.",
        "스폰 청크가 항상 로드되는 기능이 제거되었으므로, 플레이어가 근처에 있어야 합니다.",
        "엔더맨은 광선을 쏘지 않습니다. 광선은 가디언의 공격입니다.",
        "0틱 펄스는 남아 있고, 막힌 것은 식물 성장 버그입니다.",
        "횃불은 막대기와 석탄 또는 숯으로 만듭니다. 나무를 베어 막대기를 만드세요.",
        "물이 용암 원천에 닿으면 흑요석, 흐르는 용암에 닿으면 조약돌이 생깁니다.",
        "호퍼는 초당 2.5개를 옮깁니다.",
        "다이아몬드는 Y=-59 부근에서 가장 많이 나옵니다.",
    )

    def test_observed_errors_are_flagged(self):
        for sentence, claim_id in self.OBSERVED_ERRORS.items():
            with self.subTest(sentence=sentence):
                self.assertIn(claim_id, [claim.claim_id for claim in fact_guard.false_claims(sentence)])

    def test_correct_statements_pass(self):
        for text in self.CORRECT:
            for sentence in fact_guard.sentences(text):
                with self.subTest(sentence=sentence):
                    self.assertEqual([], fact_guard.false_claims(sentence))


class OwnedItemTest(unittest.TestCase):
    def test_claimed_item_must_be_in_inventory(self):
        owned = fact_guard.player_items(player(item("minecraft:iron_pickaxe"), item("minecraft:cooked_beef", count=10)))
        self.assertEqual(["용암 양동이"], fact_guard.unowned_items("현재 보유한 연료 중에서는 용암 양동이가 가장 효율적입니다.", *owned))
        self.assertEqual(["물 양동이"], fact_guard.unowned_items("현재 보유한 물 양동이는 사용할 수 있습니다.", *owned))
        self.assertEqual([], fact_guard.unowned_items("보유한 철 곡괭이로 캘 수 있습니다.", *owned))
        self.assertEqual([], fact_guard.unowned_items("용암 양동이를 가지고 있다면 연료로 쓰세요.", *owned))
        self.assertEqual([], fact_guard.unowned_items("용암 양동이를 보유하지 않았으므로 켈프 블록을 쓰세요.", *owned))
        self.assertEqual([], fact_guard.unowned_items("용암 양동이가 가장 오래 탑니다.", *owned))
        self.assertEqual(["호박"], fact_guard.unowned_items("호박은 인벤토리에 16개 있으므로 준비가 되어 있습니다.", *owned))
        self.assertEqual(["철 주괴"], fact_guard.unowned_items("현재 소유한 철 주괴로 방패를 만드세요.", *owned))

    def test_flint_and_steel_counts_as_flint_claim(self):
        owned = fact_guard.player_items(player(item("minecraft:flint_and_steel")))
        self.assertEqual([], fact_guard.unowned_items("보유 중인 부싯돌로 불을 붙이세요.", *owned))


class ScreenTest(unittest.TestCase):
    def test_removes_only_flagged_sentences_and_keeps_line_breaks(self):
        text, removed = fact_guard.screen("빵은 밀 3개로 만듭니다.\n사과나 밀 씨앗으로 빵을 만들 수도 있습니다. 고기를 익혀 드세요.", player(item("minecraft:stick")))
        self.assertEqual("빵은 밀 3개로 만듭니다.\n고기를 익혀 드세요.", text)
        self.assertEqual(["fact:bread_not_wheat"], removed[0]["checks"])
        sized, removed = fact_guard.screen("침대 주변 2x2 영역과 위쪽 블록을 비우세요. 위 두 칸을 비우세요.", None, "침대 위 두 칸이 막히면 부활할 수 없다.")
        self.assertEqual(("위 두 칸을 비우세요.", ["number:2x2"]), (sized, removed[0]["checks"]))
        self.assertEqual([], fact_guard.screen("3×3 작업대가 필요합니다.", None, "3×3 작업대가 필요합니다.")[1])
        unchanged = "호퍼 신호 확인\n다음 줄"
        self.assertEqual((unchanged, []), fact_guard.screen(unchanged))


if __name__ == "__main__":
    unittest.main()

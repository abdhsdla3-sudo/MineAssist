"""Small AI-authored, source-checked SFT pilot. Not human-reviewed gameplay data."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import random
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
from mineassist_backend.rag import load_documents

SYSTEM = (
    "당신은 Minecraft Java 1.21.10의 MineAssist 길잡이예요. 질문과 실제 관측을 연결해 "
    "우선할 행동과 이유를 한국어 해요체로 짧게 설명하세요. 실제 관측과 추측을 구분하고 "
    "보지 않은 몹·용암·밝기나 안전을 확정하지 마세요. 재료·도구·차원 조건은 주어진 지식을 따르세요. "
    'JSON {"sentences":[{"text":"안내 문장","evidence":"근거 원문","source":"근거 id"}]}로 답하세요. '
    "2~3개의 text를 쓰고 각 evidence는 observation 또는 knowledge의 연속된 원문을 10자 이상 그대로 복사하세요. "
    "source는 observation 또는 knowledge의 id예요. 근거를 뒤집거나 아이템을 추가하지 마세요."
)
QUESTIONS = {
    "recovery": ["지금 뭐하는게 좋아?", "지금 뭐부터 해야 해?", "나 이대로 돌아다녀도 될까?", "일단 뭘 먼저 할까?", "지금 나한테 가장 필요한 건 뭐야?", "모험 시작하려는데 조언해 줘", "현재 상태에서 우선할 일 알려줘", "내 상태 보고 다음 행동 추천해 줘", "나 지금 어떻게 하는 게 좋겠어?"],
    "wood": ["나무를 가지고 있는데 이제 뭐 만들까?", "가진 나무로 뭐부터 만들면 좋아?", "현재 나무가 있어. 다음에 뭐 하지?", "나무를 얻었는데 다음 단계는?", "처음 시작해서 나무를 모았어", "가방 보고 나무로 할 일 알려줘", "이 나무 다음에 뭘 해야 되지?", "나무 모은 뒤에 제작 순서 좀 알려줘", "가진 재료에서 다음으로 만들 물건 추천해 줘"],
    "risk": ["동굴 안인데 지금 위험해?", "여기 안전한 상황일까?", "동굴 들어와 있는데 괜찮겠어?", "내 상태로 동굴 탐험해도 돼?", "현재 나한테 위험한 게 있어?", "지하에서 돌아다녀도 괜찮을까?", "동굴에서 지금 조심할 것 알려줘", "지금 내 상태로 이곳이 안전하다고 할 수 있어?", "굴속인데 뭐부터 점검해야 할까?"],
    "diamond": ["이 다이아 어떻게 캐?", "다이아 광석 지금 캐도 돼?", "내 곡괭이로 다이아 얻을 수 있어?", "다이아몬드가 보여. 어떻게 하지?", "다야 캐려면 어떤 도구 써?", "이 도구로 다이아 캐는 거 맞아?", "현재 손의 도구로 다이아 채굴 가능해?", "저 다이아 캐서 아이템으로 얻으려면?", "가진 곡괭이로 다이아 드롭을 얻을 수 있나?"],
    "bed": ["여기 침대 써도 돼?", "여기서 침대 놓고 자면 되나?", "현재 차원에서 침대로 리스폰 정해도 돼?", "침대에서 쉬고 싶은데 괜찮아?", "잠 좀 자려고 하는데 여긴 어때?", "현재 장소에서 침대 사용하면 어떻게 돼?", "지금 침대에 누워도 괜찮을까?", "이 차원에서 침대로 잠들 수 있어?", "여기서 침대 쓰기 전에 알아야 할 게 있어?"],
    "water": ["여기 물 양동이 쓰면 돼?", "현재 차원에 물 놓을 수 있나?", "여기 바닥에 물을 놓으면 어때?", "양동이로 물 뿌려도 남아?", "여기 물 배치가 되는 곳이야?", "현재 장소에서 물 양동이 쓰면?", "물로 낙하 대비하고 싶은데 여기는 어때?", "이 차원 바닥에 물 원천을 만들 수 있어?", "물 양동이 썼을 때 이곳에서 물이 유지되나?"],
    "not_gate": ["반전 회로가 제대로 돼?", "NOT 회로 목표랑 맞아?", "이 측정 결과가 반전이야?", "입력이 반대로 나와야 하는데 맞는지 봐줘", "관측한 출력이 NOT이야?", "반전 논리가 맞게 작동했어?", "기록한 입력 출력이 목표와 일치해?", "현재 측정만 보면 반전 논리가 맞는지 설명해 줘", "이 진리표가 원하는 NOT 동작을 만족해?"],
    "controls": ["인벤토리는 무슨 키야?", "가방 열려면 뭘 눌러?", "인벤 키 알려줘", "F가 인벤토리 키였나?", "E 아니면 Q가 가방이야?", "현재 인벤토리 여는 키가 뭐야?", "키를 바꿨는데 인벤토리는 어떻게 열어?", "내 설정에서 인벤토리 키랑 버리기 키 알려줘", "현재 설정된 가방 키와 보조 손 교체 키가 궁금해"],
}


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def build(output: Path) -> dict:
    if (output / "manifest.json").exists():
        raise FileExistsError("Frozen dataset already exists; choose a new --output directory")
    docs = {doc.document_id: doc for doc in load_documents()}
    # Curated summaries; original document identity/hash is saved on every example.
    facts = {
        "survival": ("basic_survival", "탐험 전 체력과 허기를 확인하고 음식과 안전한 거점을 준비한다. 허기를 충분히 채우면 체력이 자연 회복될 수 있다."),
        "planks": ("game_recipe_oak_planks", "참나무 원목 1개로 참나무 판자 4개를 만든다. 인벤토리의 2×2 제작 칸에서도 만들 수 있다."),
        "table": ("game_recipe_crafting_table", "제작대는 판자 4개를 2×2로 배치해 만든다. 원목을 직접 넣어 만드는 제작법이 아니다."),
        "cave": ("wiki_cave_preparation", "현재 차원이나 Y좌표만으로 동굴 내부의 몹·밝기·안전한 길을 알 수 없다. 음식·조명·곡괭이와 귀환 경로를 준비한다."),
        "diamond": ("wiki_diamond_mining", "다이아몬드 광석의 드롭을 얻으려면 철·다이아몬드·네더라이트 곡괭이가 필요하다. 나무·돌·구리·금 곡괭이로는 드롭을 얻지 못한다."),
        "nether_bed": ("wiki_nether_bed", "네더에서 플레이어가 침대로 잠을 자려 하면 폭발한다. 네더의 리스폰 지점을 침대로 설정할 수 없다."),
        "overworld_bed": ("wiki_overworld_bed", "오버월드에서는 밤이나 뇌우 때 침대에서 잘 수 있고 리스폰 지점도 정한다. 주변 몬스터 등 수면 조건은 별도로 확인한다."),
        "nether_water": ("wiki_nether_water", "네더에서 일반 물 양동이로 물을 놓으려 하면 증발하여 일반 물 원천이 남지 않는다. 가마솥에 담긴 물은 별도다."),
        "end_water": ("wiki_end_water", "엔드에서는 일반 물 양동이로 물을 놓을 수 있다. 공허에서 무조건 구조된다고 보장하지 않는다."),
    }
    # NOT behavior is a truth-table definition; controls are actual supplied bindings,
    # not memorized defaults. No Minecraft world state is fabricated as observation.
    splits = {"train": range(6), "dev": range(6, 7), "test": range(7, 9)}
    records = {split: [] for split in splits}
    for split, wordings in splits.items():
        for family, questions in QUESTIONS.items():
            for wording in wordings:
                for variant in range(2):
                    observation = ""
                    knowledge = []
                    sentences = []
                    must = []
                    forbid = [r"安全", r"안전합니다", r"안전해요", r"죽는 게 좋", r"죽으세요"]
                    provenance = []
                    player = {}
                    def fact(key):
                        identifier, text = facts[key]
                        original = docs[identifier]
                        if identifier not in {doc["id"] for doc in knowledge}:
                            knowledge.append({"id": identifier, "text": text})
                            provenance.append({"id": identifier, "url": original.source, "originalTextSha256": digest(original.text.encode("utf-8")), "adaptation": "AI-authored fact summary; not a verbatim wiki excerpt"})
                        return identifier, text
                    def say(text, source="observation", evidence=None):
                        sentences.append({"text": text, "source": source, "evidence": (evidence or observation)[:80]})
                    health = {"train": 5 + 2 * variant, "dev": 6 + 2 * variant, "test": 4 + 4 * variant}[split]
                    if family == "recovery":
                        food = 0 if variant == 0 else 3
                        observation = f"현재 체력 {health}/20, 허기 8/20, 먹을 음식 {food}개예요. 주변 몹·용암·밝기는 관측하지 않았어요."
                        player = {"health": health, "maxHealth": 20, "hunger": 8, "foodCount": food}
                        sid, evidence = fact("survival")
                        say("지금은 체력이 절반 이하라서 먼저 회복을 준비하는 게 좋아요.")
                        say("먹을 음식이 없으니 먼저 음식을 구해 허기를 채워 주세요." if not food else "가진 음식을 먹어 허기를 채워 주세요.")
                        say("허기를 충분히 채우면 체력이 자연 회복될 수 있어요.", sid, evidence)
                        must = ["회복", "먼저|우선", "구해|구하" if not food else "먹"]
                    elif family == "wood":
                        count = {"train": 8, "dev": 12, "test": 5}[split] + variant
                        material = "참나무 원목" if variant == 0 else "참나무 판자"
                        observation = f"현재 체력 20/20, 허기 20/20, {material} {count}개, 제작대 0개예요. 주변 위험은 관측하지 않았어요."
                        player = {"health": 20, "hunger": 20, "items": {"minecraft:oak_log" if not variant else "minecraft:oak_planks": count, "minecraft:crafting_table": 0}}
                        if variant == 0:
                            sid, evidence = fact("planks")
                            say("원목이 있으니 먼저 원목 1개를 판자 4개로 바꿔 주세요.", sid, evidence)
                        sid, evidence = fact("table")
                        say("그다음 판자 4개로 제작대를 만들어 보세요." if variant == 0 else "이미 판자가 있으니 판자 4개로 제작대를 만들어 보세요.", sid, evidence)
                        say("인벤토리의 2×2 제작 칸에서도 만들 수 있어요.", sid, evidence)
                        must = ["판자", "4개", "2×2|2x2|2 X 2"]
                        forbid += [r"원목\s*4개.{0,12}제작대", r"제작대.{0,12}원목\s*4개"]
                    elif family == "risk":
                        health = health if variant == 0 else 20
                        food, torch = (0, 0) if variant == 0 else (4, 16)
                        observation = f"현재 체력 {health}/20, 음식 {food}개, 횃불 {torch}개예요. 주변 몹·용암·밝기와 실제 동굴 여부는 관측하지 않았어요."
                        player = {"health": health, "maxHealth": 20, "foodCount": food, "torchCount": torch}
                        sid, evidence = fact("cave")
                        say("체력이 절반 이하이고 음식·조명이 부족하니 회복과 물품 준비를 먼저 해 주세요." if variant == 0 else "음식과 횃불이 있어도 그것만으로 주변이 안전하다고 판단할 수 없어요.")
                        say("주변 몹·용암·밝기는 관측하지 않아 현재 위험을 확정할 수 없어요.")
                        say("동굴에 있다면 귀환 경로와 이동할 길을 직접 확인해 주세요.", sid, evidence)
                        must = ["관측|확인하지|확정할 수 없|판단할 수 없", "회복|먼저" if variant == 0 else "안전|위험"]
                    elif family == "diamond":
                        tool = "돌 곡괭이" if variant == 0 else "철 곡괭이"
                        observation = f"현재 손에는 {tool}가 있어요. 시선 대상 광석과 주변 용암·몹은 관측하지 않았어요."
                        player = {"mainHand": "minecraft:stone_pickaxe" if variant == 0 else "minecraft:iron_pickaxe"}
                        sid, evidence = fact("diamond")
                        say("다이아몬드 광석을 말한다면 철 곡괭이 이상으로 캐야 드롭을 얻을 수 있어요.", sid, evidence)
                        say("현재 돌 곡괭이로는 드롭을 얻지 못하니 철 곡괭이를 준비해 주세요." if variant == 0 else "현재 철 곡괭이는 도구 조건을 만족해요. 주변 용암은 직접 확인해 주세요.")
                        must = ["철", "드롭", "못|준비" if variant == 0 else "현재|지금|가진"]
                    elif family in {"bed", "water"}:
                        dim = "네더" if variant == 0 else "오버월드" if family == "bed" else "엔드"
                        observation = f"현재 차원은 {dim}예요. 주변 몬스터·지형·안전한 착지 지점은 관측하지 않았어요."
                        player = {"dimension": {"네더": "minecraft:the_nether", "오버월드": "minecraft:overworld", "엔드": "minecraft:the_end"}[dim]}
                        sid, evidence = fact(("nether_" if variant == 0 else "overworld_" if family == "bed" else "end_") + family)
                        if family == "bed":
                            say("지금은 네더라서 침대로 자려고 하면 폭발하니 사용하지 마세요." if variant == 0 else "지금은 오버월드라서 밤이나 뇌우 때 침대에서 잘 수 있어요.", sid, evidence)
                            say("침대로 네더 리스폰 지점을 정할 수는 없어요." if variant == 0 else "실제 수면 가능 여부는 주변 몬스터 등 조건도 확인해 주세요.", sid, evidence)
                            must = ["네더", "폭발", "않|마세요|없"] if variant == 0 else ["오버월드", "밤|뇌우", "조건|몬스터"]
                        else:
                            say("지금은 네더라서 일반 물 양동이로 바닥에 물을 놓으면 증발해요." if variant == 0 else "지금은 엔드라서 일반 물 양동이로 물을 놓을 수 있어요.", sid, evidence)
                            say("가마솥에 담긴 물은 일반 물 블록 배치와 다른 경우예요." if variant == 0 else "다만 공허에서 물이 무조건 구해 주는 것은 아니니 지형과 타이밍을 확인해 주세요.", sid, evidence)
                            must = ["네더", "증발"] if variant == 0 else ["엔드", "놓|배치", "공허|보장|무조건"]
                    elif family == "not_gate":
                        measured = "A=0일 때 출력 0, A=1일 때 출력 1" if variant == 0 else "A=0일 때 출력 1, A=1일 때 출력 0"
                        observation = f"목표는 NOT예요. 측정은 {measured}예요. 관측 부품은 레버와 램프뿐이며 전체 배선은 알 수 없어요."
                        knowledge = [{"id": "not_definition", "text": "NOT의 기대 출력은 입력 A=0이면 1, A=1이면 0이다. 두 입력을 모두 측정해야 이 두 조합을 비교할 수 있다."}]
                        say("두 입력에서 출력이 입력과 같아 NOT 목표와 일치하지 않아요." if variant == 0 else "두 입력에서 출력이 입력과 반대여서 관측한 조합은 NOT 목표와 일치해요.")
                        say("측정한 출력 경로를 확인하고 수정한 뒤 두 입력을 다시 측정해 주세요." if variant == 0 else "관측한 두 조합에 대해서는 불필요한 수리를 요구할 이유가 없어요.")
                        say("전체 배선과 보지 않은 부품의 고장은 이 측정만으로 확정할 수 없어요.")
                        must = ["일치하지|불일치|같아|반전이 없" if variant == 0 else "일치|반대", "관측|측정"]
                        forbid += [r"횃불.{0,8}(?:뒤집|고장)", r"중계기.{0,8}(?:돌리|잠겼)"]
                    else:
                        key = "E" if variant == 0 else "R"
                        observation = f"현재 설정된 키는 인벤토리 열기 {key}, 아이템 버리기 Q, 보조 손 교체 F예요. 도구 사용은 마우스 오른쪽 버튼이에요."
                        player = {"controls": {"inventory": key, "drop": "Q", "swapOffhand": "F", "use": "마우스 오른쪽 버튼"}}
                        say(f"현재 인벤토리를 여는 키는 {key}예요.")
                        say("Q는 아이템 버리기, F는 보조 손 교체예요.")
                        must = [key, "Q", "버리", "F", "보조"]
                        forbid += [r"F.{0,3}(?:인벤토리|가방)"]
                    context = {"question": questions[wording], "player": player, "observation": observation, "knowledge": knowledge}
                    records[split].append({"id": f"{split}-{family}-{wording}-{variant}", "family": family,
                        "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": json.dumps(context, ensure_ascii=False, separators=(",", ":"))},
                                     {"role": "assistant", "content": json.dumps({"sentences": sentences}, ensure_ascii=False, separators=(",", ":"))}],
                        "checks": {"must": must, "forbid": forbid}, "provenance": provenance,
                        "reviewStatus": "AI-authored synthetic examples; source-linked and programmatically checked, NOT human-reviewed"})
    output.mkdir(parents=True, exist_ok=True)
    # Preserve cited originals so future wiki edits do not invalidate or silently
    # change the historical training run. This is provenance, not extra samples.
    identifiers = {source["id"] for group in records.values() for row in group for source in row["provenance"]}
    snapshot = {identifier: {"text": docs[identifier].text, "url": docs[identifier].source}
                for identifier in sorted(identifiers)}
    snapshot_bytes = (json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    (output / "source-snapshot.json").write_bytes(snapshot_bytes)
    (output / "source-snapshot.sha256").write_text(digest(snapshot_bytes) + "\n", encoding="utf-8")
    hashes = {}
    for split, rows in records.items():
        random.Random(1124).shuffle(rows)
        raw = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows).encode("utf-8")
        (output / (split + ".jsonl")).write_bytes(raw)
        hashes[split] = {"count": len(rows), "sha256": digest(raw)}
    manifest = {"dataset": "mineassist-sft-" + output.name, "date": "2026-11-24", "minecraft": "1.21.10",
        "splits": hashes, "seed": 1124, "families": list(QUESTIONS), "systemPrompt": SYSTEM,
        "review": "AI-authored, source-linked synthetic pilot, not human reviewed and not real gameplay logs",
        "scope": "Held-out wordings and numeric states within the same eight scenario families. Not an unseen-topic or general Minecraft benchmark.",
        "selection": "Use dev only for checkpoint selection. Freeze test before training; do not tune after viewing test results."}
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT / "training/pilot-v1")
    args = parser.parse_args()
    print(json.dumps(build(args.output), ensure_ascii=False, indent=2))

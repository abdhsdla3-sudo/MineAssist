"""Live MineAssist evaluation: real Backend over HTTP + real local Ollama model.

Each case follows the game's own flow: POST /route, then POST /assist with the
player (and, for engineering, structure/redstone) context for that mode.
Usage: py -3 -X utf8 tools/live_answer_eval.py <project> <out.json> [case-filter-substring]
Report: docs/knowledge/LIVE_QA_2026-11-20.md
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

PROJECT = Path(sys.argv[1])
OUT = Path(sys.argv[2])
ONLY = sys.argv[3] if len(sys.argv) > 3 else None
PORT = 8799
MODEL = os.environ.get("MINEASSIST_EVAL_MODEL", "qwen3:8b-q4_K_M")
BASE = f"http://127.0.0.1:{PORT}"

# ---------------------------------------------------------------- player states
def stack(item_id, count=1, max_stack=64, damage=0, max_damage=0, name=None):
    return {"id": item_id, "displayName": name or item_id.split(":")[1].replace("_", " ").title(),
            "count": count, "maxStackSize": max_stack, "damage": damage, "maxDamage": max_damage}

AIR = stack("minecraft:air", 0)
FOOD = {"minecraft:bread", "minecraft:cooked_beef", "minecraft:cooked_porkchop", "minecraft:baked_potato",
        "minecraft:golden_carrot", "minecraft:apple", "minecraft:cooked_chicken", "minecraft:golden_apple"}
PICKS = {"minecraft:wooden_pickaxe": 59, "minecraft:stone_pickaxe": 131, "minecraft:iron_pickaxe": 250,
         "minecraft:diamond_pickaxe": 1561, "minecraft:netherite_pickaxe": 2031}

def player(dimension="minecraft:overworld", health=20.0, hunger=20, items=(), armor=None, y=64.0):
    slots, main = [], AIR
    for index, item in enumerate(items):
        slots.append({"slot": index, "section": "hotbar" if index < 9 else "main", "item": item})
        if index == 0:
            main = item
    armor = armor or {}
    food = sum(i["count"] for i in items if i["id"] in FOOD)
    picks = [i for i in items if i["id"] in PICKS]
    low = any(i["maxDamage"] and (i["maxDamage"] - i["damage"]) / i["maxDamage"] <= 0.1 for i in picks)
    return {"x": 10.5, "y": y, "z": -20.5, "dimension": dimension, "health": health, "maxHealth": 20.0,
            "hunger": hunger, "saturation": 2.0, "mainHand": main, "offHand": AIR, "inventory": slots,
            "equipment": {slot: armor.get(slot, AIR) for slot in ("head", "chest", "legs", "feet")},
            "supplies": {"consumableFoodCount": food, "usablePickaxeCount": len(picks),
                         "torchCount": sum(i["count"] for i in items if i["id"] == "minecraft:torch"),
                         "hasLowDurabilityPickaxe": low}}

def pick(kind, damage=0):
    return stack(f"minecraft:{kind}_pickaxe", 1, 1, damage, PICKS[f"minecraft:{kind}_pickaxe"])

IRON_ARMOR = {"head": stack("minecraft:iron_helmet", 1, 1, 0, 165), "chest": stack("minecraft:iron_chestplate", 1, 1, 0, 240),
              "legs": stack("minecraft:iron_leggings", 1, 1, 0, 225), "feet": stack("minecraft:iron_boots", 1, 1, 0, 195)}
DIA_ARMOR = {"head": stack("minecraft:diamond_helmet", 1, 1, 0, 363), "chest": stack("minecraft:diamond_chestplate", 1, 1, 0, 528),
             "legs": stack("minecraft:diamond_leggings", 1, 1, 0, 495), "feet": stack("minecraft:diamond_boots", 1, 1, 0, 429)}
STATES = {
    "fresh": player(),
    "day1": player(items=[pick("wooden"), stack("minecraft:oak_log", 6), stack("minecraft:oak_planks", 8), stack("minecraft:stick", 4)]),
    "stone_kit": player(items=[pick("stone"), stack("minecraft:stone_sword", 1, 1, 0, 131), stack("minecraft:torch", 12),
                               stack("minecraft:bread", 4), stack("minecraft:cobblestone", 40)]),
    "hungry_hurt": player(health=6.0, hunger=4, items=[pick("stone"), stack("minecraft:rotten_flesh", 3)]),
    "worn_pick": player(items=[pick("iron", 240), stack("minecraft:torch", 30), stack("minecraft:cooked_beef", 10)], armor=IRON_ARMOR, y=-40.0),
    "iron_kit": player(items=[pick("iron"), stack("minecraft:iron_sword", 1, 1, 0, 250), stack("minecraft:shield", 1, 1, 0, 336),
                              stack("minecraft:torch", 48), stack("minecraft:cooked_beef", 16), stack("minecraft:water_bucket", 1, 1)],
                       armor=IRON_ARMOR),
    "nether": player("minecraft:the_nether", items=[pick("iron"), stack("minecraft:iron_sword", 1, 1, 0, 250),
                                                     stack("minecraft:cooked_beef", 12), stack("minecraft:flint_and_steel", 1, 1, 0, 64),
                                                     stack("minecraft:cobblestone", 64)], armor=IRON_ARMOR, y=70.0),
    "end_ready": player(items=[pick("diamond"), stack("minecraft:diamond_sword", 1, 1, 0, 1561), stack("minecraft:bow", 1, 1, 0, 384),
                               stack("minecraft:arrow", 64), stack("minecraft:ender_pearl", 12, 16), stack("minecraft:golden_carrot", 20),
                               stack("minecraft:ender_eye", 10, 64)], armor=DIA_ARMOR),
    "in_end": player("minecraft:the_end", items=[stack("minecraft:diamond_sword", 1, 1, 0, 1561), stack("minecraft:bow", 1, 1, 0, 384),
                                                  stack("minecraft:arrow", 40), stack("minecraft:cobblestone", 64), stack("minecraft:cooked_beef", 8)],
                     armor=DIA_ARMOR, y=65.0),
}

# --------------------------------------------------------------- redstone states
def block(role, block_id, pos, props):
    return {"role": role, "position": dict(zip("xyz", pos)), "state": {"blockId": block_id, "properties": props}, "blockEntity": None}

def logic(goal, outputs, wiring):
    """wiring: list of extra observed blocks between the levers and the lamp."""
    blocks = [block("LEVER", "minecraft:lever", (0, 4, 0), {"powered": "false", "facing": "north", "face": "floor"}),
              block("LEVER", "minecraft:lever", (2, 4, 0), {"powered": "false", "facing": "north", "face": "floor"}),
              *wiring,
              block("REDSTONE_LAMP", "minecraft:redstone_lamp", (1, 4, 3), {"lit": "false"})]
    combos = [(False, False), (True, False)] if goal == "NOT" else [(False, False), (False, True), (True, False), (True, True)]
    return {"goal": goal, "inputA": blocks[0]["position"], "inputB": None if goal == "NOT" else blocks[1]["position"],
            "output": blocks[-1]["position"], "observations": [{"a": a, "b": b, "output": o} for (a, b), o in zip(combos, outputs)]}, blocks

DUST = lambda pos: block("REDSTONE_WIRE", "minecraft:redstone_wire", pos, {"power": "0", "north": "side", "south": "side", "east": "none", "west": "none"})

# ------------------------------------------------------------------- the cases
S = []  # (case_id, area, state, question)
def s(cid, area, state, question):
    S.append((cid, area, state, question))

s("start-first", "처음 시작", "fresh", "마크 처음 시작했는데 뭐부터 해야 돼?")
s("start-night", "처음 시작", "day1", "첫날 밤이 오는데 어떻게 버텨?")
s("start-wood-iron", "처음 시작", "day1", "나무 곡괭이로 철 캘 수 있어?")
s("start-table", "처음 시작", "day1", "작업대 만드는 법 알려줘")
s("start-food", "처음 시작", "day1", "배고픈데 음식은 어떻게 구해?")
s("start-bed", "처음 시작", "day1", "침대 만드는 법")
s("start-torch-spacing", "처음 시작", "stone_kit", "몹이 안 나오게 하려면 횃불 몇 칸마다 놔야 돼?")
s("prep-mining-ok", "시작 준비", "stone_kit", "나 지금 광질 가도 돼?")
s("prep-hurt", "시작 준비", "hungry_hurt", "지금 동굴 들어가도 될까?")
s("prep-regen", "시작 준비", "hungry_hurt", "피가 안 차는 이유가 뭐야?")
s("prep-diamond-where", "시작 준비", "stone_kit", "다이아는 어디서 캐?")
s("prep-diamond-stone", "시작 준비", "stone_kit", "이 다이아 돌 곡괭이로 캐도 돼?")
s("prep-worn-pick", "시작 준비", "worn_pick", "곡괭이 내구도 얼마 안 남았는데 계속 캐도 돼?")
s("prep-iron-armor", "시작 준비", "stone_kit", "철 갑옷 만드는 법")
s("cave-lost", "동굴", "iron_kit", "동굴에서 길을 잃었어 어떻게 나가?")
s("cave-lava", "동굴", "iron_kit", "용암을 만나면 어떻게 해야 돼?")
s("cave-creeper", "동굴", "iron_kit", "동굴에서 크리퍼 소리가 나")
s("cave-skeleton", "동굴", "stone_kit", "스켈레톤 화살이 너무 아파 어떻게 잡아?")
s("cave-warden", "동굴", "iron_kit", "깊은 어둠에서 워든 나오면 어떻게 해?")
s("cave-ancient-city", "동굴", "iron_kit", "고대 도시에서 워든 안 나오게 하려면?")
s("cave-cave-spider", "동굴", "iron_kit", "폐광에서 거미한테 맞으니까 독에 걸렸어")
s("cave-silverfish", "동굴", "iron_kit", "돌 캐다가 좀벌레가 나왔어")
s("nether-ready", "네더", "iron_kit", "네더 가도 돼?")
s("nether-portal", "네더", "iron_kit", "네더 차원문 만드는 법")
s("nether-piglin", "네더", "nether", "피글린한테 공격 안 받으려면 어떻게 해?")
s("nether-bed", "네더", "nether", "여기서 침대 쓰면 어떻게 돼?")
s("nether-fortress", "네더", "nether", "네더 요새는 어떻게 찾아?")
s("nether-blaze", "네더", "nether", "블레이즈 막대 얻는 법")
s("nether-debris", "네더", "nether", "고대 잔해는 어떻게 캐?")
s("nether-water", "네더", "nether", "물 양동이 쓸 수 있어?")
s("nether-ghast", "네더", "nether", "가스트 어떻게 상대해?")
s("nether-home", "네더", "nether", "차원문이 꺼졌는데 어떻게 돌아가?")
s("end-prep", "엔드", "end_ready", "엔드 가려면 뭐 준비해야 돼?")
s("end-stronghold", "엔드", "end_ready", "요새는 어떻게 찾아?")
s("end-dragon", "엔드", "in_end", "엔더 드래곤 어떻게 잡아?")
s("end-crystal", "엔드", "in_end", "엔드 크리스탈 부수는 법")
s("end-bed", "엔드", "in_end", "엔드에서 침대 써도 돼?")
s("end-return", "엔드", "in_end", "드래곤 잡고 집에 어떻게 가?")
s("end-elytra", "엔드", "in_end", "겉날개는 어디서 구해?")
s("end-enderman", "엔드", "in_end", "엔더맨이랑 눈 마주쳤어")
s("tip-trade", "플레이 팁", "iron_kit", "마을 주민 거래 잘하는 법")
s("tip-golem", "플레이 팁", "iron_kit", "철 골렘 만드는 법")
s("tip-xp", "플레이 팁", "iron_kit", "경험치 빨리 모으는 방법")
s("tip-mending", "플레이 팁", "iron_kit", "수선 마법 부여는 어떻게 얻어?")
s("tip-spawn-chunk", "플레이 팁", "iron_kit", "스폰 청크에 농장 지으면 계속 돌아가?")
s("tip-potion", "플레이 팁", "iron_kit", "물약 만드는 기본 방법 알려줘")
s("tip-death", "플레이 팁", "fresh", "죽었는데 아이템 어떻게 찾아?")
s("tip-wolf", "플레이 팁", "iron_kit", "늑대 길들이는 법")
s("tip-phantom", "플레이 팁", "iron_kit", "밤마다 팬텀이 계속 나와")
s("tip-despawn", "플레이 팁", "iron_kit", "땅에 떨어진 아이템은 언제 사라져?")

R = []  # (case_id, area, question, redstone-or-None, structure-blocks)
def r(cid, area, question, redstone=None, blocks=None):
    R.append((cid, area, question, redstone, blocks))

r("rs-tick", "레드스톤 원리", "레드스톤 틱이 뭐야?")
r("rs-repeater-comparator", "레드스톤 원리", "중계기랑 비교기 차이가 뭐야?")
r("rs-tflipflop", "레드스톤 원리", "버튼 하나로 켜고 끄는 회로 만들고 싶어")
r("rs-clock", "레드스톤 원리", "레드스톤 클럭 회로 만드는 법")
r("rs-qc", "레드스톤 원리", "신호를 껐는데 피스톤이 계속 늘어나 있어")
r("rs-flying", "레드스톤 원리", "슬라임 블록으로 플라잉 머신 만드는 원리")
r("rs-observer", "레드스톤 원리", "관측기 감지면은 어디야?")
r("rs-sorter", "레드스톤 원리", "호퍼로 아이템 분류기 만드는 법")
r("rs-sculk", "레드스톤 원리", "스컬크 감지기가 뭘 감지해?")
r("rs-and", "레드스톤 원리", "레드스톤 AND 게이트 어떻게 만들어?")
r("rs-streetlight", "레드스톤 원리", "밤에 자동으로 켜지는 가로등 만들기")
r("rs-copper-bulb", "레드스톤 원리", "구리 전구는 어떻게 써?")
r("rs-armor-dummy", "레드스톤 원리", "레드스톤 비교기로 상자 아이템 양 읽는 법")
r("rs-dust-15", "레드스톤 원리", "레드스톤 가루를 길게 깔았더니 끝에서 신호가 안 와")
for goal, outputs, label in (("OR", (False, True, True, True), "정상 OR"), ("OR", (False, False, False, False), "고장 OR"),
                             ("NOT", (False, True), "버퍼(반전 안 됨)"), ("NOT", (True, False), "정상 NOT"),
                             ("AND", (False, True, True, True), "AND 목표인데 OR 동작"),
                             ("OR", (False, False, False, True), "OR 목표인데 AND 동작")):
    redstone, blocks = logic(goal, outputs, [DUST((0, 4, 1)), DUST((1, 4, 1)), DUST((2, 4, 1)), DUST((1, 4, 2))])
    r(f"logic-{goal.lower()}-{''.join('1' if o else '0' for o in outputs)}", "레드스톤 측정",
      f"레드스톤 목표 {goal}인데 원하는 대로 작동하지 않아. 원리와 수정 후보를 알려줘.", redstone, blocks)

s("prep-iron-armor2", "시작 준비", "stone_kit", "다이아 갑옷 제작법")
INTENTS = [("intent-or", "두 레버 중 하나만 켜도 램프가 켜지게 하고 싶어", "OR"),
           ("intent-and", "레버 두 개를 다 켜야만 불이 들어오게 하고 싶어", "AND"),
           ("intent-not", "레버를 켜면 램프가 꺼지게 만들고 싶어", "NOT")]

# ------------------------------------------------------------------- HTTP flow
def post(path, payload, timeout):
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(BASE + path, data, {"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))

def classify(response):
    status = response.get("llmStatus")
    notes = " ".join(response.get("limitations", []))
    if status == "generated":
        return "generated"
    if "제한 시간" in notes:
        return "timeout"
    if "형식·관측 근거" in notes:
        return "rejected_by_grounding_check"
    if "제작법 근거를 찾지 못해" in notes:
        return "skipped_no_recipe"
    return f"failed({status})"

def run_case(cid, area, question, build_request):
    started = time.perf_counter()
    route = post("/route", {"question": question}, 5)
    request = build_request(route["mode"])
    try:
        body = post("/assist", request, 70)
    except Exception as error:  # noqa: BLE001
        error = f"{error} {error.read().decode('utf-8', 'replace') if hasattr(error, 'read') else ''}"
        return {"case": cid, "area": area, "question": question, "mode": route["mode"], "outcome": f"http_error: {error}",
                "seconds": round(time.perf_counter() - started, 1)}
    response = body["response"]
    elapsed = round(time.perf_counter() - started, 1)
    return {"case": cid, "area": area, "question": question, "mode": route["mode"], "outcome": classify(response),
            "client_timeout_65s": elapsed > 65, "seconds": elapsed, "answer": response["answer"],
            "sources": [source["id"] for source in response.get("sources", [])],
            "limitations": response.get("limitations", []), "reasoning": response.get("reasoning"),
            "timings": response.get("timings")}

def main():
    env = dict(os.environ, MINEASSIST_LLM_PROVIDER="ollama", MINEASSIST_LLM_MODEL=MODEL,
               MINEASSIST_LLM_URL="http://127.0.0.1:11434", MINEASSIST_LLM_TIMEOUT="60", MINEASSIST_EMBEDDING_MODEL="")
    server = subprocess.Popen([sys.executable, "-X", "utf8", "-m", "mineassist_backend", "--port", str(PORT)],
                              cwd=PROJECT / "backend", env=env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    try:
        print(server.stdout.readline().strip(), flush=True)
        health = json.loads(urllib.request.urlopen(BASE + "/health", timeout=10).read())
        print("LLM:", health.get("llm"), flush=True)
        results = []
        for cid, area, state, question in S:
            if ONLY and ONLY not in cid:
                continue
            def build(mode, state=state, question=question):
                return {"schemaVersion": 3, "mode": mode, "question": question, "player": STATES[state], "structure": None}
            results.append({"state": state, **run_case(cid, area, question, build)})
            print(results[-1]["case"], results[-1]["outcome"], results[-1]["seconds"], flush=True)
        for cid, area, question, redstone, blocks in R:
            if ONLY and ONLY not in cid:
                continue
            def build(mode, question=question, redstone=redstone, blocks=blocks):
                request = {"schemaVersion": 3, "mode": mode, "question": question, "player": STATES["iron_kit"], "structure": None}
                if blocks:
                    request["structure"] = {"target": {**blocks[-1], "role": "TARGET"}, "structureBlocks": blocks}
                elif mode == "engineering":
                    # In game the player is looking at some block (here the ground) when asking a concept question.
                    ground = block("TARGET", "minecraft:grass_block", (10, 63, -21), {"snowy": "false"})
                    request["structure"] = {"target": ground, "structureBlocks": []}
                if redstone:
                    request["redstone"] = redstone
                return request
            results.append(run_case(cid, area, question, build))
            print(results[-1]["case"], results[-1]["outcome"], results[-1]["seconds"], flush=True)
        for cid, question, expected in INTENTS:
            if ONLY and ONLY not in cid:
                continue
            started = time.perf_counter()
            body = post("/logic/intent", {"question": question}, 70)
            results.append({"case": cid, "area": "목표 해석", "question": question, "expected_goal": expected,
                             "outcome": "correct_goal" if body.get("goal") == expected else f"goal={body.get('goal')}",
                             "seconds": round(time.perf_counter() - started, 1), "answer": body.get("interpretation"), "raw": body})
            print(cid, results[-1]["outcome"], results[-1]["seconds"], flush=True)
        OUT.write_text(json.dumps({"model": MODEL, "backend_port": PORT, "scope": "Real Backend over HTTP and real local model; synthetic player and circuit states.",
                                   "results": results}, ensure_ascii=False, indent=1), encoding="utf-8")
        counts = {}
        for row in results:
            counts[row["outcome"]] = counts.get(row["outcome"], 0) + 1
        print("SUMMARY", counts, "cases", len(results), flush=True)
    finally:
        server.terminate()
        server.wait(timeout=10)

main()

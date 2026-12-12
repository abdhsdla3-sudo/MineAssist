from __future__ import annotations


def redstone_request(goal: str = "OR", outputs: tuple[bool, ...] = (False, False, False, True)) -> dict:
    blocks = []
    for role, block_id, position, properties in (
        ("LEVER", "minecraft:lever", (0, 4, 0), {"powered": "false", "facing": "north", "face": "floor"}),
        ("LEVER", "minecraft:lever", (2, 4, 0), {"powered": "false", "facing": "north", "face": "floor"}),
        ("REDSTONE_LAMP", "minecraft:redstone_lamp", (1, 4, 2), {"lit": "false"}),
    ):
        blocks.append({"role": role, "position": dict(zip(("x", "y", "z"), position)),
                       "state": {"blockId": block_id, "properties": properties}, "blockEntity": None})
    combinations = [(False, False), (True, False)] if goal == "NOT" else [(False, False), (False, True), (True, False), (True, True)]
    return {"schemaVersion": 2, "mode": "engineering", "question": f"레드스톤 목표 {goal}인데 원하는 대로 작동하지 않아. 원리와 수정 후보를 알려줘.",
            "player": player_context(), "structure": {"target": {**blocks[-1], "role": "TARGET"}, "structureBlocks": blocks},
            "redstone": {"goal": goal, "inputA": blocks[0]["position"], "inputB": None if goal == "NOT" else blocks[1]["position"],
                         "output": blocks[-1]["position"], "observations": [dict(a=a, b=b, output=output) for (a, b), output in zip(combinations, outputs)]}}


def empty_item() -> dict:
    return {
        "id": "minecraft:air",
        "displayName": "Air",
        "count": 0,
        "maxStackSize": 64,
        "damage": 0,
        "maxDamage": 0,
    }


def item(item_id: str = "minecraft:cobblestone", count: int = 1, max_stack_size: int = 64) -> dict:
    return {
        "id": item_id,
        "displayName": item_id.removeprefix("minecraft:").replace("_", " ").title(),
        "count": count,
        "maxStackSize": max_stack_size,
        "damage": 0,
        "maxDamage": 0,
    }


def player_context() -> dict:
    return {
        "x": 1.5,
        "y": 64.0,
        "z": -2.5,
        "dimension": "minecraft:overworld",
        "health": 20.0,
        "maxHealth": 20.0,
        "hunger": 20,
        "saturation": 5.0,
        "mainHand": empty_item(),
        "offHand": empty_item(),
        "inventory": [],
        "equipment": {
            "head": empty_item(),
            "chest": empty_item(),
            "legs": empty_item(),
            "feet": empty_item(),
        },
    }


def engineering_request() -> dict:
    hopper = {
        "role": "HOPPER",
        "position": {"x": 1, "y": 64, "z": -3},
        "state": {
            "blockId": "minecraft:hopper",
            "properties": {"enabled": "true", "facing": "down"},
        },
        "blockEntity": {
            "type": "minecraft:hopper",
            "inventory": {"size": 5, "occupiedSlots": []},
        },
    }
    return {
        "schemaVersion": 2,
        "mode": "engineering",
        "question": "호퍼가 왜 멈췄어?",
        "player": player_context(),
        "structure": {"target": {**hopper, "role": "TARGET"}, "structureBlocks": [hopper]},
    }


def cooking_request(role: str, *, recipe: bool | None = True, lit: bool = False) -> dict:
    request = automatic_smelter_request()
    furnace = request["structure"]["structureBlocks"][2]
    block_id = {"FURNACE": "minecraft:furnace", "BLAST_FURNACE": "minecraft:blast_furnace", "SMOKER": "minecraft:smoker"}[role]
    furnace["role"] = role
    furnace["state"]["blockId"] = block_id
    furnace["state"]["properties"]["lit"] = str(lit).lower()
    furnace["blockEntity"]["type"] = block_id
    furnace["blockEntity"]["inputHasCookingRecipe"] = recipe
    furnace["blockEntity"]["inventory"]["occupiedSlots"] = [{"slot": 0, "section": "input", "item": item()}]
    request["structure"]["target"] = {**furnace, "role": "TARGET"}
    return request


def barrel_flow_request(*, above: bool = False, full: bool = True) -> dict:
    request = engineering_request()
    hopper = request["structure"]["structureBlocks"][0]
    hopper["blockEntity"]["inventory"]["occupiedSlots"] = [
        {"slot": 0, "section": "container", "item": item()}
    ]
    barrel = {
        "role": "BARREL",
        "position": {**hopper["position"], "y": hopper["position"]["y"] + (1 if above else -1)},
        "state": {"blockId": "minecraft:barrel", "properties": {"facing": "up", "open": "false"}},
        "blockEntity": {"type": "minecraft:barrel", "inventory": {"size": 27, "occupiedSlots": [
            {"slot": slot, "section": "container", "item": item(count=64 if full else 1)}
            for slot in range(27 if full else 1)
        ]}},
    }
    request["structure"]["structureBlocks"].append(barrel)
    return request


def shulker_flow_request(*, block_id: str = "minecraft:shulker_box", above: bool = False, full: bool = True) -> dict:
    request = barrel_flow_request(above=above, full=full)
    request["question"] = "셜커 상자에 아이템이 안 들어가"
    box = request["structure"]["structureBlocks"][1]
    box["role"] = "SHULKER_BOX"
    box["state"] = {"blockId": block_id, "properties": {"facing": "up"}}
    box["blockEntity"]["type"] = "minecraft:shulker_box"
    return request


def dispensing_flow_request(role: str = "DROPPER", *, above: bool = False, full: bool = True) -> dict:
    request = barrel_flow_request(above=above, full=full)
    request["question"] = "공급기 발사기에 아이템이 안 들어가"
    block = request["structure"]["structureBlocks"][1]
    block["role"] = role
    block["state"] = {"blockId": f"minecraft:{role.lower()}", "properties": {"facing": "up", "triggered": "false"}}
    block["blockEntity"]["type"] = f"minecraft:{role.lower()}"
    block["blockEntity"]["inventory"] = {"size": 9, "occupiedSlots": [
        {"slot": slot, "section": "container", "item": item(count=64 if full else 1)}
        for slot in range(9 if full else 1)
    ]}
    return request


def automatic_smelter_request() -> dict:
    def block(role: str, block_id: str, y: int, facing: str | None = None) -> dict:
        properties = {} if facing is None else {"enabled": "true", "facing": facing}
        if role == "CHEST":
            properties["type"] = "single"
        inventory_size = {"CHEST": 27, "HOPPER": 5, "FURNACE": 3}[role]
        return {
            "role": role,
            "position": {"x": 0, "y": y, "z": 0},
            "state": {"blockId": block_id, "properties": properties},
            "blockEntity": {"type": block_id, "inventory": {"size": inventory_size, "occupiedSlots": []}},
        }

    blocks = [
        block("CHEST", "minecraft:chest", 2),
        block("HOPPER", "minecraft:hopper", 1, "down"),
        block("FURNACE", "minecraft:furnace", 0),
        block("HOPPER", "minecraft:hopper", -1, "down"),
        block("CHEST", "minecraft:chest", -2),
    ]
    request = engineering_request()
    request["structure"] = {"target": {**blocks[2], "role": "TARGET"}, "structureBlocks": blocks}
    return request

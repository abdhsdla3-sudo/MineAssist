from __future__ import annotations


def empty_item() -> dict:
    return {
        "id": "minecraft:air",
        "displayName": "Air",
        "count": 0,
        "damage": 0,
        "maxDamage": 0,
    }


def player_context() -> dict:
    empty = empty_item()
    return {
        "x": 1.5,
        "y": 64.0,
        "z": -2.5,
        "dimension": "minecraft:overworld",
        "health": 20.0,
        "maxHealth": 20.0,
        "hunger": 20,
        "saturation": 5.0,
        "mainHand": empty,
        "offHand": empty,
        "inventory": [],
        "equipment": {"head": empty, "chest": empty, "legs": empty, "feet": empty},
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
        "schemaVersion": 1,
        "mode": "engineering",
        "question": "호퍼가 왜 멈췄어?",
        "player": player_context(),
        "structure": {"target": {**hopper, "role": "TARGET"}, "structureBlocks": [hopper]},
    }

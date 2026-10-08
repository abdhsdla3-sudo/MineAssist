from __future__ import annotations

from typing import Any

from .models import (
    BlockEntitySnapshot,
    BlockSnapshot,
    ContainerSnapshot,
    InventorySlot,
    ItemStack,
    ParsedRequest,
    PlayerSnapshot,
    Position,
    StructureSnapshot,
)

SUPPORTED_SCHEMA_VERSION = 1
SUPPORTED_MODES = {"basic", "engineering"}


class RequestValidationError(ValueError):
    pass


def parse_request(payload: dict[str, Any]) -> ParsedRequest:
    schema_version = _integer(payload, "schemaVersion", "request")
    if schema_version != SUPPORTED_SCHEMA_VERSION:
        raise RequestValidationError(f"request.schemaVersion: unsupported version {schema_version}")

    mode = _string(payload, "mode", "request")
    if mode not in SUPPORTED_MODES:
        raise RequestValidationError(f"request.mode: unsupported mode {mode!r}")

    question = _string(payload, "question", "request").strip()
    if not question:
        raise RequestValidationError("request.question: must not be empty")

    player = _parse_player(_object(payload, "player", "request"), "request.player")
    raw_structure = payload.get("structure")
    structure = None if raw_structure is None else _parse_structure(
        _as_object(raw_structure, "request.structure"),
        "request.structure",
    )
    if mode == "engineering" and structure is None:
        raise RequestValidationError("request.structure: required for engineering mode")

    return ParsedRequest(schema_version, mode, question, player, structure)


def _parse_player(value: dict[str, Any], path: str) -> PlayerSnapshot:
    equipment_value = _object(value, "equipment", path)
    equipment = {
        name: _parse_item(_object(equipment_value, name, f"{path}.equipment"), f"{path}.equipment.{name}")
        for name in ("head", "chest", "legs", "feet")
    }
    return PlayerSnapshot(
        x=_number(value, "x", path),
        y=_number(value, "y", path),
        z=_number(value, "z", path),
        dimension=_string(value, "dimension", path),
        health=_number(value, "health", path),
        max_health=_number(value, "maxHealth", path),
        hunger=_integer(value, "hunger", path),
        saturation=_number(value, "saturation", path),
        main_hand=_parse_item(_object(value, "mainHand", path), f"{path}.mainHand"),
        off_hand=_parse_item(_object(value, "offHand", path), f"{path}.offHand"),
        inventory=tuple(
            _parse_slot(slot, f"{path}.inventory[{index}]")
            for index, slot in enumerate(_list(value, "inventory", path))
        ),
        equipment=equipment,
    )


def _parse_structure(value: dict[str, Any], path: str) -> StructureSnapshot:
    return StructureSnapshot(
        target=_parse_block(_object(value, "target", path), f"{path}.target"),
        blocks=tuple(
            _parse_block(block, f"{path}.structureBlocks[{index}]")
            for index, block in enumerate(_list(value, "structureBlocks", path))
        ),
    )


def _parse_block(value: dict[str, Any], path: str) -> BlockSnapshot:
    position = _object(value, "position", path)
    state = _object(value, "state", path)
    raw_properties = _object(state, "properties", f"{path}.state")
    properties: dict[str, str] = {}
    for name, property_value in raw_properties.items():
        if not isinstance(name, str) or not isinstance(property_value, str):
            raise RequestValidationError(f"{path}.state.properties: keys and values must be strings")

        properties[name] = property_value

    raw_block_entity = value.get("blockEntity")
    block_entity = None if raw_block_entity is None else _parse_block_entity(
        _as_object(raw_block_entity, f"{path}.blockEntity"),
        f"{path}.blockEntity",
    )
    return BlockSnapshot(
        role=_string(value, "role", path),
        position=Position(
            _integer(position, "x", f"{path}.position"),
            _integer(position, "y", f"{path}.position"),
            _integer(position, "z", f"{path}.position"),
        ),
        block_id=_string(state, "blockId", f"{path}.state"),
        properties=properties,
        block_entity=block_entity,
    )


def _parse_block_entity(value: dict[str, Any], path: str) -> BlockEntitySnapshot:
    raw_inventory = value.get("inventory")
    inventory = None if raw_inventory is None else _parse_container(
        _as_object(raw_inventory, f"{path}.inventory"),
        f"{path}.inventory",
    )
    return BlockEntitySnapshot(_string(value, "type", path), inventory)


def _parse_container(value: dict[str, Any], path: str) -> ContainerSnapshot:
    size = _integer(value, "size", path)
    slots = tuple(
        _parse_slot(slot, f"{path}.occupiedSlots[{index}]")
        for index, slot in enumerate(_list(value, "occupiedSlots", path))
    )
    if size < 0 or any(slot.slot < 0 or slot.slot >= size for slot in slots):
        raise RequestValidationError(f"{path}: slot index outside container size")
    return ContainerSnapshot(size, slots)


def _parse_slot(value: Any, path: str) -> InventorySlot:
    slot = _as_object(value, path)
    return InventorySlot(
        slot=_integer(slot, "slot", path),
        section=_string(slot, "section", path),
        item=_parse_item(_object(slot, "item", path), f"{path}.item"),
    )


def _parse_item(value: dict[str, Any], path: str) -> ItemStack:
    count = _integer(value, "count", path)
    damage = _integer(value, "damage", path)
    max_damage = _integer(value, "maxDamage", path)
    if count < 0 or damage < 0 or max_damage < 0:
        raise RequestValidationError(f"{path}: item counts and damage must not be negative")
    return ItemStack(
        item_id=_string(value, "id", path),
        display_name=_string(value, "displayName", path),
        count=count,
        damage=damage,
        max_damage=max_damage,
    )


def _object(value: dict[str, Any], key: str, path: str) -> dict[str, Any]:
    if key not in value:
        raise RequestValidationError(f"{path}.{key}: missing required field")
    return _as_object(value[key], f"{path}.{key}")


def _as_object(value: Any, path: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise RequestValidationError(f"{path}: expected object")
    return value


def _list(value: dict[str, Any], key: str, path: str) -> list[Any]:
    result = value.get(key)
    if not isinstance(result, list):
        raise RequestValidationError(f"{path}.{key}: expected array")
    return result


def _string(value: dict[str, Any], key: str, path: str) -> str:
    result = value.get(key)
    if not isinstance(result, str):
        raise RequestValidationError(f"{path}.{key}: expected string")
    return result


def _integer(value: dict[str, Any], key: str, path: str) -> int:
    result = value.get(key)
    if isinstance(result, bool) or not isinstance(result, int):
        raise RequestValidationError(f"{path}.{key}: expected integer")
    return result


def _number(value: dict[str, Any], key: str, path: str) -> float:
    result = value.get(key)
    if isinstance(result, bool) or not isinstance(result, (int, float)):
        raise RequestValidationError(f"{path}.{key}: expected number")
    return float(result)

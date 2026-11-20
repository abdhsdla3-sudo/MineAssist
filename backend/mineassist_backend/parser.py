from __future__ import annotations

import math
import re
from typing import Any

from .models import (
    COOKING_RECIPE_TYPES,
    SHULKER_BOX_IDS,
    BlockEntitySnapshot,
    BlockSnapshot,
    ContainerSnapshot,
    InventorySlot,
    ItemStack,
    ParsedRequest,
    PlayerSnapshot,
    PlayerSupplies,
    Position,
    StructureSnapshot,
    RedstoneLesson,
    RedstoneObservation,
    RedstoneProbe,
)

SUPPORTED_SCHEMA_VERSIONS = {1, 2, 3}
SUPPORTED_MODES = {"basic", "engineering"}


class RequestValidationError(ValueError):
    pass


def parse_request(payload: dict[str, Any]) -> ParsedRequest:
    schema_version = _integer(payload, "schemaVersion", "request")
    if schema_version not in SUPPORTED_SCHEMA_VERSIONS:
        raise RequestValidationError(f"request.schemaVersion: unsupported version {schema_version}")

    mode = _string(payload, "mode", "request")
    if mode not in SUPPORTED_MODES:
        raise RequestValidationError(f"request.mode: unsupported mode {mode!r}")

    question = _string(payload, "question", "request").strip()
    if not question or len(question) > 500:
        raise RequestValidationError("request.question: must be non-blank and at most 500 characters")

    player = _parse_player(_object(payload, "player", "request"), "request.player", schema_version)
    raw_structure = payload.get("structure")
    structure = None if raw_structure is None else _parse_structure(
        _as_object(raw_structure, "request.structure"),
        "request.structure",
        schema_version,
    )
    if mode == "engineering" and structure is None:
        raise RequestValidationError("request.structure: required for engineering mode")
    if mode == "basic" and structure is not None:
        raise RequestValidationError("request.structure: basic mode must not include a structure")

    redstone = _parse_redstone(payload.get("redstone"), structure)
    return ParsedRequest(schema_version, mode, question, player, structure, redstone)


def _parse_redstone(value: Any, structure: StructureSnapshot | None) -> RedstoneLesson | None:
    if value is None:
        return None
    value = _as_object(value, "redstone")
    if structure is None or not isinstance(value.get("goal"), str) or value["goal"] not in {"AND", "OR", "NOT"}:
        raise RequestValidationError("redstone: requires a structure and a supported goal")
    positions = {}
    for key in ("inputA", "inputB", "output"):
        raw = value.get(key)
        if raw is None and key == "inputB" and value["goal"] == "NOT":
            positions[key] = None
            continue
        raw = _as_object(raw, "redstone." + key)
        positions[key] = Position(*(_integer(raw, axis, "redstone." + key) for axis in ("x", "y", "z")))
        expected = "minecraft:redstone_lamp" if key == "output" else "minecraft:lever"
        if not any(block.position == positions[key] and block.block_id == expected for block in structure.blocks):
            raise RequestValidationError("redstone: selected input/output must be in the observed structure")
    if positions["inputA"] == positions["inputB"] or value["goal"] == "NOT" and positions["inputB"] is not None:
        raise RequestValidationError("redstone: invalid input selection")
    observations = []
    for row in _list(value, "observations", "redstone"):
        row = _as_object(row, "redstone.observation")
        if any(type(row.get(key)) is not bool for key in ("a", "b", "output")):
            raise RequestValidationError("redstone: observations must contain Boolean values")
        if value["goal"] == "NOT" and row["b"]:
            raise RequestValidationError("redstone: NOT has no input B")
        observations.append(RedstoneObservation(row["a"], row["b"], row["output"]))
    if len(observations) > 4 or len({(row.a, row.b) for row in observations}) != len(observations):
        raise RequestValidationError("redstone: too many or duplicate input combinations")
    if structure.omitted_block_count or structure.skipped_block_count:
        raise RequestValidationError("redstone: partial scans cannot validate a lesson")
    probes = []
    raw_probes = value.get("probes", [])
    if not isinstance(raw_probes, list) or len(raw_probes) > 448:
        raise RequestValidationError("redstone: too many probe cells")
    for raw in raw_probes:
        raw = _as_object(raw, "redstone.probe")
        p = _as_object(raw.get("position"), "redstone.probe.position")
        position = Position(*(_integer(p, axis, "redstone.probe.position") for axis in ("x", "y", "z")))
        block_id = raw.get("blockId")
        if (not isinstance(block_id, str) or len(block_id) > 150
                or not re.fullmatch(r"[a-z0-9_.-]+:[a-z0-9_./-]+", block_id)
                or type(raw.get("conductor")) is not bool or type(raw.get("neighborSignal")) is not int
                or not 0 <= raw["neighborSignal"] <= 15
                or any(abs(getattr(position, axis) - getattr(positions["output"], axis)) > 6 for axis in ("x", "y", "z"))):
            raise RequestValidationError("redstone: invalid probe observation")
        observed = next((block for block in structure.blocks if block.position == position), None)
        if observed is not None and observed.block_id != block_id:
            raise RequestValidationError("redstone: conflicting probe and component")
        probes.append(RedstoneProbe(position, block_id, raw["conductor"], raw["neighborSignal"]))
    if len({probe.position for probe in probes}) != len(probes):
        raise RequestValidationError("redstone: duplicate probe positions")
    return RedstoneLesson(value["goal"], positions["inputA"], positions["inputB"], positions["output"], tuple(observations), tuple(probes))


def _parse_player(value: dict[str, Any], path: str, schema_version: int) -> PlayerSnapshot:
    equipment_value = _object(value, "equipment", path)
    equipment = {
        name: _parse_item(
            _object(equipment_value, name, f"{path}.equipment"),
            f"{path}.equipment.{name}",
            schema_version,
        )
        for name in ("head", "chest", "legs", "feet")
    }
    player = PlayerSnapshot(
        x=_number(value, "x", path),
        y=_number(value, "y", path),
        z=_number(value, "z", path),
        dimension=_string(value, "dimension", path),
        health=_number(value, "health", path),
        max_health=_number(value, "maxHealth", path),
        hunger=_integer(value, "hunger", path),
        saturation=_number(value, "saturation", path),
        main_hand=_parse_item(_object(value, "mainHand", path), f"{path}.mainHand", schema_version),
        off_hand=_parse_item(_object(value, "offHand", path), f"{path}.offHand", schema_version),
        inventory=tuple(
            _parse_slot(slot, f"{path}.inventory[{index}]", schema_version)
            for index, slot in enumerate(_list(value, "inventory", path))
        ),
        equipment=equipment,
        supplies=_parse_supplies(value, path, schema_version),
    )
    if not 0 <= player.hunger <= 20 or player.health < 0 or player.max_health <= 0 or player.health > player.max_health or player.saturation < 0:
        raise RequestValidationError(f"{path}: invalid health, hunger, or saturation")
    if len(player.inventory) > 36 or len({slot.slot for slot in player.inventory}) != len(player.inventory):
        raise RequestValidationError(f"{path}.inventory: too many or duplicate slots")
    for slot in player.inventory:
        if not 0 <= slot.slot < 36 or slot.section != ("hotbar" if slot.slot < 9 else "main"):
            raise RequestValidationError(f"{path}.inventory: invalid slot index or section")
    return player


def _parse_supplies(player: dict[str, Any], path: str, schema_version: int) -> PlayerSupplies | None:
    if schema_version < 3:
        return None
    path += ".supplies"
    value = _object(player, "supplies", path.removesuffix(".supplies"))
    counts = tuple(_integer(value, key, path) for key in ("consumableFoodCount", "usablePickaxeCount", "torchCount"))
    low_durability = value.get("hasLowDurabilityPickaxe")
    if any(count < 0 for count in counts) or not isinstance(low_durability, bool):
        raise RequestValidationError(f"{path}: invalid supply counts or durability flag")
    if low_durability and counts[1] == 0:
        raise RequestValidationError(f"{path}: low durability requires a usable pickaxe")
    return PlayerSupplies(*counts, low_durability)


def _parse_structure(value: dict[str, Any], path: str, schema_version: int) -> StructureSnapshot:
    structure = StructureSnapshot(
        target=_parse_block(_object(value, "target", path), f"{path}.target", schema_version),
        blocks=tuple(
            _parse_block(block, f"{path}.structureBlocks[{index}]", schema_version)
            for index, block in enumerate(_list(value, "structureBlocks", path))
        ),
        omitted_block_count=_omission_count(value, "omittedBlockCount", path),
        skipped_block_count=_omission_count(value, "skippedBlockCount", path),
    )
    if len({block.position for block in structure.blocks}) != len(structure.blocks):
        raise RequestValidationError(f"{path}: duplicate block position")
    supported = {
        "HOPPER": {"minecraft:hopper"},
        "CHEST": {"minecraft:chest", "minecraft:trapped_chest"},
        "BARREL": {"minecraft:barrel"},
        "SHULKER_BOX": SHULKER_BOX_IDS,
        "DROPPER": {"minecraft:dropper"},
        "DISPENSER": {"minecraft:dispenser"},
        "FURNACE": {"minecraft:furnace"},
        "BLAST_FURNACE": {"minecraft:blast_furnace"},
        "SMOKER": {"minecraft:smoker"},
        "LEVER": {"minecraft:lever"},
        "REDSTONE_WIRE": {"minecraft:redstone_wire"},
        "REDSTONE_TORCH": {"minecraft:redstone_torch", "minecraft:redstone_wall_torch"},
        "REPEATER": {"minecraft:repeater"},
        "COMPARATOR": {"minecraft:comparator"},
        "REDSTONE_LAMP": {"minecraft:redstone_lamp"},
    }
    for block in structure.blocks:
        if block.block_id not in supported.get(block.role, set()):
            raise RequestValidationError(f"{path}: unsupported block role/id combination")
        if block.role in {"LEVER", "REDSTONE_WIRE", "REDSTONE_TORCH", "REPEATER", "COMPARATOR", "REDSTONE_LAMP"} and block.block_entity is not None:
            raise RequestValidationError(f"{path}: redstone block entities are outside this sensor contract")
        expected_entities = {"minecraft:chest", "minecraft:trapped_chest"} if block.role == "CHEST" else {block.block_id}
        if block.role == "SHULKER_BOX":
            expected_entities = {"minecraft:shulker_box"}
        if block.block_entity is not None and block.block_entity.entity_type not in expected_entities:
            raise RequestValidationError(f"{path}: block entity type does not match block role")
        inventory = None if block.block_entity is None else block.block_entity.inventory
        if inventory is not None:
            expected_size = 3 if block.role in COOKING_RECIPE_TYPES else {"HOPPER": 5, "CHEST": 27, "BARREL": 27, "SHULKER_BOX": 27, "DROPPER": 9, "DISPENSER": 9}[block.role]
            if inventory.size != expected_size:
                raise RequestValidationError(f"{path}: inventory size does not match block role")
            for slot in inventory.occupied_slots:
                expected_section = ("input", "fuel", "output")[slot.slot] if block.role in COOKING_RECIPE_TYPES else "container"
                if slot.section != expected_section:
                    raise RequestValidationError(f"{path}: inventory section does not match slot")
        if block.role == "HOPPER" and block.properties.get("facing") == "up":
            raise RequestValidationError(f"{path}: hopper cannot face up")
    return structure


def _omission_count(value: dict[str, Any], key: str, path: str) -> int:
    count = 0 if key not in value else _integer(value, key, path)
    if not 0 <= count <= 2197:
        raise RequestValidationError(f"{path}.{key}: invalid omission count")
    return count


def _parse_block(value: Any, path: str, schema_version: int) -> BlockSnapshot:
    # structureBlocks entries come straight from a JSON list; reject non-objects instead of crashing.
    value = _as_object(value, path)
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
        schema_version,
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


def _parse_block_entity(value: dict[str, Any], path: str, schema_version: int) -> BlockEntitySnapshot:
    raw_inventory = value.get("inventory")
    inventory = None if raw_inventory is None else _parse_container(
        _as_object(raw_inventory, f"{path}.inventory"),
        f"{path}.inventory",
        schema_version,
    )
    input_recipe = value.get("inputHasSmeltingRecipe")
    if input_recipe is not None and not isinstance(input_recipe, bool):
        raise RequestValidationError(f"{path}.inputHasSmeltingRecipe: expected boolean or null")
    entity_type = _string(value, "type", path)
    if input_recipe is not None and entity_type != "minecraft:furnace":
        raise RequestValidationError(f"{path}.inputHasSmeltingRecipe: only supported for a furnace")
    cooking_recipe = value.get("inputHasCookingRecipe")
    if cooking_recipe is not None and not isinstance(cooking_recipe, bool):
        raise RequestValidationError(f"{path}.inputHasCookingRecipe: expected boolean or null")
    if cooking_recipe is not None and entity_type not in {"minecraft:furnace", "minecraft:blast_furnace", "minecraft:smoker"}:
        raise RequestValidationError(f"{path}.inputHasCookingRecipe: only supported for cooking devices")
    if input_recipe is not None and cooking_recipe is not None and input_recipe != cooking_recipe:
        raise RequestValidationError(f"{path}: conflicting input recipe observations")
    return BlockEntitySnapshot(entity_type, inventory, input_recipe, cooking_recipe)


def _parse_container(value: dict[str, Any], path: str, schema_version: int) -> ContainerSnapshot:
    size = _integer(value, "size", path)
    slots = tuple(
        _parse_slot(slot, f"{path}.occupiedSlots[{index}]", schema_version)
        for index, slot in enumerate(_list(value, "occupiedSlots", path))
    )
    if size < 0 or any(slot.slot < 0 or slot.slot >= size for slot in slots):
        raise RequestValidationError(f"{path}: slot index outside container size")
    if len({slot.slot for slot in slots}) != len(slots):
        raise RequestValidationError(f"{path}: duplicate slot index")
    return ContainerSnapshot(size, slots)


def _parse_slot(value: Any, path: str, schema_version: int) -> InventorySlot:
    slot = _as_object(value, path)
    return InventorySlot(
        slot=_integer(slot, "slot", path),
        section=_string(slot, "section", path),
        item=_parse_item(_object(slot, "item", path), f"{path}.item", schema_version),
    )


def _parse_item(value: dict[str, Any], path: str, schema_version: int) -> ItemStack:
    count = _integer(value, "count", path)
    damage = _integer(value, "damage", path)
    max_damage = _integer(value, "maxDamage", path)
    raw_max_stack_size = value.get("maxStackSize")
    if raw_max_stack_size is None:
        if schema_version >= 2:
            raise RequestValidationError(f"{path}.maxStackSize: missing required field")
        max_stack_size = None
    elif isinstance(raw_max_stack_size, bool) or not isinstance(raw_max_stack_size, int):
        raise RequestValidationError(f"{path}.maxStackSize: expected integer")
    else:
        max_stack_size = raw_max_stack_size
    if count < 0 or damage < 0 or max_damage < 0:
        raise RequestValidationError(f"{path}: item counts and damage must not be negative")
    if max_stack_size is not None and max_stack_size <= 0:
        raise RequestValidationError(f"{path}.maxStackSize: must be positive")
    return ItemStack(
        item_id=_string(value, "id", path),
        display_name=_string(value, "displayName", path),
        count=count,
        max_stack_size=max_stack_size,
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
    if len(result) > 2197:
        raise RequestValidationError(f"{path}.{key}: array is too large")
    return result


def _string(value: dict[str, Any], key: str, path: str) -> str:
    result = value.get(key)
    if not isinstance(result, str):
        raise RequestValidationError(f"{path}.{key}: expected string")
    if len(result) > 4096:
        raise RequestValidationError(f"{path}.{key}: string is too large")
    return result


def _integer(value: dict[str, Any], key: str, path: str) -> int:
    result = value.get(key)
    if isinstance(result, bool) or not isinstance(result, int):
        raise RequestValidationError(f"{path}.{key}: expected integer")
    if not -(2 ** 31) <= result < 2 ** 31:
        raise RequestValidationError(f"{path}.{key}: integer outside 32-bit range")
    return result


def _number(value: dict[str, Any], key: str, path: str) -> float:
    result = value.get(key)
    if isinstance(result, bool) or not isinstance(result, (int, float)):
        raise RequestValidationError(f"{path}.{key}: expected number")
    try:
        number = float(result)
    except OverflowError as error:
        raise RequestValidationError(f"{path}.{key}: expected finite number") from error
    if not math.isfinite(number):
        raise RequestValidationError(f"{path}.{key}: expected finite number")
    return number

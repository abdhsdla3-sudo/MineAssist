from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping

COOKING_RECIPE_TYPES = {"FURNACE": "smelting", "BLAST_FURNACE": "blasting", "SMOKER": "smoking"}
SHULKER_BOX_IDS = frozenset({"minecraft:shulker_box"} | {
    f"minecraft:{color}_shulker_box" for color in (
        "white", "orange", "magenta", "light_blue", "yellow", "lime", "pink", "gray",
        "light_gray", "cyan", "purple", "blue", "brown", "green", "red", "black",
    )
})


@dataclass(frozen=True)
class Position:
    x: int
    y: int
    z: int


@dataclass(frozen=True)
class ItemStack:
    item_id: str
    display_name: str
    count: int
    max_stack_size: int | None
    damage: int
    max_damage: int


@dataclass(frozen=True)
class InventorySlot:
    slot: int
    section: str
    item: ItemStack


@dataclass(frozen=True)
class ContainerSnapshot:
    size: int
    occupied_slots: tuple[InventorySlot, ...]


@dataclass(frozen=True)
class BlockEntitySnapshot:
    entity_type: str
    inventory: ContainerSnapshot | None
    input_has_smelting_recipe: bool | None = None
    input_has_cooking_recipe: bool | None = None

    @property
    def input_has_recipe(self) -> bool | None:
        return self.input_has_cooking_recipe if self.input_has_cooking_recipe is not None else self.input_has_smelting_recipe


@dataclass(frozen=True)
class BlockSnapshot:
    role: str
    position: Position
    block_id: str
    properties: Mapping[str, str]
    block_entity: BlockEntitySnapshot | None

    def __post_init__(self) -> None:
        object.__setattr__(self, "properties", MappingProxyType(dict(self.properties)))


@dataclass(frozen=True)
class PlayerSupplies:
    consumable_food_count: int
    usable_pickaxe_count: int
    torch_count: int
    has_low_durability_pickaxe: bool


@dataclass(frozen=True)
class PlayerSnapshot:
    x: float
    y: float
    z: float
    dimension: str
    health: float
    max_health: float
    hunger: int
    saturation: float
    main_hand: ItemStack
    off_hand: ItemStack
    inventory: tuple[InventorySlot, ...]
    equipment: Mapping[str, ItemStack]
    supplies: PlayerSupplies | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "equipment", MappingProxyType(dict(self.equipment)))


@dataclass(frozen=True)
class StructureSnapshot:
    target: BlockSnapshot
    blocks: tuple[BlockSnapshot, ...]
    omitted_block_count: int = 0
    skipped_block_count: int = 0


@dataclass(frozen=True)
class RedstoneObservation:
    a: bool
    b: bool
    output: bool


@dataclass(frozen=True)
class RedstoneProbe:
    position: Position
    block_id: str
    conductor: bool
    neighbor_signal: int


@dataclass(frozen=True)
class RedstoneLesson:
    goal: str
    input_a: Position
    input_b: Position | None
    output: Position
    observations: tuple[RedstoneObservation, ...]
    probes: tuple[RedstoneProbe, ...] = ()


@dataclass(frozen=True)
class ParsedRequest:
    schema_version: int
    mode: str
    question: str
    player: PlayerSnapshot
    structure: StructureSnapshot | None
    redstone: RedstoneLesson | None = None

    def summary(self) -> dict:
        structure_summary = None
        if self.structure is not None:
            role_counts: dict[str, int] = {}
            occupied_slots = 0
            for block in self.structure.blocks:
                role_counts[block.role] = role_counts.get(block.role, 0) + 1
                if block.block_entity is not None and block.block_entity.inventory is not None:
                    occupied_slots += len(block.block_entity.inventory.occupied_slots)
            structure_summary = {
                "targetBlockId": self.structure.target.block_id,
                "blockCount": len(self.structure.blocks),
                "roleCounts": role_counts,
                "occupiedContainerSlots": occupied_slots,
                "omittedBlockCount": self.structure.omitted_block_count,
                "skippedBlockCount": self.structure.skipped_block_count,
            }

        return {
            "schemaVersion": self.schema_version,
            "mode": self.mode,
            "question": self.question,
            "player": {
                "dimension": self.player.dimension,
                "health": self.player.health,
                "hunger": self.player.hunger,
                "occupiedInventorySlots": len(self.player.inventory),
            },
            "structure": structure_summary,
        }

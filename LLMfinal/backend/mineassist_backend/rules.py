from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .graph import StructureGraph, build_structure_graph
from .models import COOKING_RECIPE_TYPES, SHULKER_BOX_IDS, BlockSnapshot, ContainerSnapshot, ParsedRequest, Position


@dataclass(frozen=True)
class Finding:
    code: str
    severity: str
    message: str
    targets: tuple[Position, ...]
    evidence: dict[str, Any]

    def to_dict(self) -> dict:
        return {
            "code": self.code,
            "severity": self.severity,
            "message": self.message,
            "targets": [{"x": value.x, "y": value.y, "z": value.z} for value in self.targets],
            "evidence": self.evidence,
        }


@dataclass(frozen=True)
class RuleAnalysis:
    findings: tuple[Finding, ...]

    def to_dict(self) -> dict:
        return {
            "issueCount": len(self.findings),
            "findings": [finding.to_dict() for finding in self.findings],
        }


def analyze_request(request: ParsedRequest, graph: StructureGraph | None = None) -> RuleAnalysis:
    if request.structure is None:
        return RuleAnalysis(())

    graph = build_structure_graph(request.structure) if graph is None else graph
    findings = [
        *_find_locked_hoppers(request.structure.blocks),
        *_find_furnace_issues(request.structure.blocks),
        *_find_blocked_outputs(graph),
        *_find_shulker_nesting(graph),
    ]
    findings.sort(key=lambda value: (value.code, _position_key(value.targets[0])))
    return RuleAnalysis(tuple(findings))


def _find_locked_hoppers(blocks: tuple[BlockSnapshot, ...]) -> list[Finding]:
    return [
        Finding(
            code="HOPPER_LOCKED",
            severity="error",
            message="The hopper is powered and cannot perform its own transfers.",
            targets=(block.position,),
            evidence={"enabled": "false"},
        )
        for block in blocks
        if block.role == "HOPPER" and block.properties.get("enabled") == "false"
    ]


def _find_furnace_issues(blocks: tuple[BlockSnapshot, ...]) -> list[Finding]:
    findings: list[Finding] = []
    for block in blocks:
        if block.role not in COOKING_RECIPE_TYPES:
            continue
        inventory = _inventory(block)
        if inventory is None:
            continue
        input_present = _has_item_in_section(inventory, "input")
        fuel_present = _has_item_in_section(inventory, "fuel")
        input_recipe = block.block_entity.input_has_recipe
        recipe_evidence = {"recipeType": COOKING_RECIPE_TYPES[block.role], "inputHasCookingRecipe": input_recipe}
        if block.role == "FURNACE":
            recipe_evidence["inputHasSmeltingRecipe"] = input_recipe
        if input_present and input_recipe is False:
            findings.append(Finding(
                code="INVALID_SMELTING_INPUT",
                severity="warning",
                message="No registered smelting recipe matches the current furnace input.",
                targets=(block.position,),
                evidence={"inputPresent": True, **recipe_evidence},
            ))
        elif input_present and not fuel_present and block.properties.get("lit") == "false":
            findings.append(
                Finding(
                    code="NO_FUEL",
                    severity="error",
                    message="The furnace has input but no fuel and is not lit.",
                    targets=(block.position,),
                    evidence={"inputPresent": True, "fuelPresent": False, "lit": False, **recipe_evidence},
                )
            )
    return findings


def _find_blocked_outputs(graph: StructureGraph) -> list[Finding]:
    blocks_by_node = {node.node_id: node.block for node in graph.nodes}
    findings: list[Finding] = []
    reported_pairs: set[tuple[str, str]] = set()
    for edge in graph.edges:
        source = blocks_by_node[edge.source]
        destination = blocks_by_node[edge.target]
        # Furnace insertion is face/recipe dependent; merged chests require both
        # halves. Do not infer either from a single generic container snapshot.
        if destination.role in COOKING_RECIPE_TYPES:
            continue
        if destination.role == "CHEST" and destination.properties.get("type") != "single":
            continue
        if edge.edge_type == "HOPPER_PUSH" and source.properties.get("enabled") != "true":
            continue
        if edge.edge_type == "HOPPER_PULL" and destination.properties.get("enabled") != "true":
            continue
        destination_inventory = _inventory(destination)
        if not _has_transferable_output(source) or not _is_full(destination_inventory):
            continue
        pair = (edge.source, edge.target)
        if pair in reported_pairs:
            continue
        reported_pairs.add(pair)
        findings.append(
            Finding(
                code="OUTPUT_BLOCKED",
                severity="error",
                message="The destination inventory is full, so item transfer is blocked.",
                targets=(destination.position,),
                evidence={
                    "source": edge.source,
                    "destination": edge.target,
                    "edgeType": edge.edge_type,
                    "destinationSize": destination_inventory.size,
                },
            )
        )
    return findings


def _find_shulker_nesting(graph: StructureGraph) -> list[Finding]:
    blocks = {node.node_id: node.block for node in graph.nodes}
    findings = []
    for edge in graph.edges:
        source, destination = blocks[edge.source], blocks[edge.target]
        if edge.edge_type != "HOPPER_PUSH" or destination.role != "SHULKER_BOX" or source.properties.get("enabled") != "true":
            continue
        inventory = _inventory(source)
        rejected = [] if inventory is None else [slot.slot for slot in inventory.occupied_slots if slot.item.count > 0 and slot.item.item_id in SHULKER_BOX_IDS]
        if rejected:
            findings.append(Finding(
                code="SHULKER_NESTING_REJECTED", severity="warning",
                message="Shulker box items in the hopper cannot be inserted into another shulker box; other items are not classified by this check.",
                targets=(destination.position,),
                evidence={"source": edge.source, "destination": edge.target, "rejectedSlots": rejected},
            ))
    return findings


def _inventory(block: BlockSnapshot) -> ContainerSnapshot | None:
    if block.block_entity is None:
        return None
    return block.block_entity.inventory


def _has_item_in_section(inventory: ContainerSnapshot, section: str) -> bool:
    return any(slot.section == section and slot.item.count > 0 for slot in inventory.occupied_slots)


def _has_transferable_output(block: BlockSnapshot) -> bool:
    inventory = _inventory(block)
    if inventory is None:
        return False
    if block.role in COOKING_RECIPE_TYPES:
        return _has_item_in_section(inventory, "output")
    return any(slot.item.count > 0 for slot in inventory.occupied_slots)


def _is_full(inventory: ContainerSnapshot | None) -> bool:
    if inventory is None or inventory.size <= 0 or len(inventory.occupied_slots) < inventory.size:
        return False
    return all(
        slot.item.max_stack_size is not None
        and slot.item.count >= slot.item.max_stack_size
        for slot in inventory.occupied_slots
    )


def _position_key(position: Position) -> tuple[int, int, int]:
    return position.x, position.y, position.z

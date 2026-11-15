from __future__ import annotations

from dataclasses import dataclass

from .models import BlockSnapshot, Position, StructureSnapshot

FACING_OFFSETS = {
    "down": (0, -1, 0),
    "north": (0, 0, -1),
    "south": (0, 0, 1),
    "west": (-1, 0, 0),
    "east": (1, 0, 0),
}
CONTAINER_ROLES = {"HOPPER", "CHEST", "BARREL", "SHULKER_BOX", "DROPPER", "DISPENSER", "FURNACE", "BLAST_FURNACE", "SMOKER"}


@dataclass(frozen=True)
class GraphNode:
    node_id: str
    block: BlockSnapshot


@dataclass(frozen=True)
class GraphEdge:
    source: str
    target: str
    edge_type: str


@dataclass(frozen=True)
class StructureGraph:
    nodes: tuple[GraphNode, ...]
    edges: tuple[GraphEdge, ...]

    def summary(self) -> dict:
        return {
            "nodes": [
                {
                    "id": node.node_id,
                    "role": node.block.role,
                    "blockId": node.block.block_id,
                    "position": {
                        "x": node.block.position.x,
                        "y": node.block.position.y,
                        "z": node.block.position.z,
                    },
                }
                for node in self.nodes
            ],
            "edges": [
                {"source": edge.source, "target": edge.target, "type": edge.edge_type}
                for edge in self.edges
            ],
        }


def build_structure_graph(structure: StructureSnapshot) -> StructureGraph:
    blocks_by_position: dict[Position, BlockSnapshot] = {}
    for block in structure.blocks:
        if block.position in blocks_by_position:
            raise ValueError(f"Duplicate structure block position: {block.position}")
        blocks_by_position[block.position] = block

    nodes = tuple(
        GraphNode(_node_id(block.position), block)
        for block in sorted(structure.blocks, key=lambda value: _position_key(value.position))
    )
    edges: list[GraphEdge] = []
    connected_pairs: set[tuple[str, str, str]] = set()

    # A hopper pushes toward its facing direction.
    for block in structure.blocks:
        if block.role != "HOPPER":
            continue
        offset = FACING_OFFSETS.get(block.properties.get("facing", ""))
        if offset is None:
            continue
        destination = blocks_by_position.get(_offset(block.position, offset))
        if destination is not None and destination.role in CONTAINER_ROLES:
            _add_edge(edges, connected_pairs, block, destination, "HOPPER_PUSH")

    # A hopper pulls inventory from the block directly above it.
    for block in structure.blocks:
        if block.role != "HOPPER":
            continue
        source = blocks_by_position.get(_offset(block.position, (0, 1, 0)))
        if source is not None and source.role in CONTAINER_ROLES:
            _add_edge(edges, connected_pairs, source, block, "HOPPER_PULL")

    edges.sort(key=lambda edge: (edge.source, edge.target, edge.edge_type))
    return StructureGraph(nodes, tuple(edges))


def _add_edge(
    edges: list[GraphEdge],
    connected_pairs: set[tuple[str, str, str]],
    source: BlockSnapshot,
    target: BlockSnapshot,
    edge_type: str,
) -> None:
    pair = (_node_id(source.position), _node_id(target.position), edge_type)
    if pair in connected_pairs:
        return
    connected_pairs.add(pair)
    edges.append(GraphEdge(pair[0], pair[1], edge_type))


def _node_id(position: Position) -> str:
    return f"{position.x},{position.y},{position.z}"


def _offset(position: Position, offset: tuple[int, int, int]) -> Position:
    return Position(position.x + offset[0], position.y + offset[1], position.z + offset[2])


def _position_key(position: Position) -> tuple[int, int, int]:
    return position.x, position.y, position.z

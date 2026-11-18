"""Local measurements for the tutor; not a complete electrical simulator."""
from __future__ import annotations

from .models import ParsedRequest, Position
from .redstone import REDSTONE_ROLES

OFFSETS = {"north": (0, 0, -1), "south": (0, 0, 1), "east": (1, 0, 0), "west": (-1, 0, 0)}
AIR = {"minecraft:air", "minecraft:cave_air", "minecraft:void_air"}


def position_dict(position: Position) -> dict:
    return {"x": position.x, "y": position.y, "z": position.z}


def local_evidence(request: ParsedRequest) -> dict | None:
    lesson = request.redstone
    if lesson is None or request.structure is None:
        return None
    blocks = [block for block in request.structure.blocks if block.role in REDSTONE_ROLES]
    cells = {probe.position: probe for probe in lesson.probes}
    ports = []
    for index, block in enumerate(blocks):
        if block.role not in {"REPEATER", "COMPARATOR"}:
            continue
        offset = OFFSETS.get(block.properties.get("facing"))
        if offset is None:
            continue
        # DiodeBlock FACING points to its INPUT, not its output (Java 1.21.10).
        input_pos = Position(*(getattr(block.position, key) + delta for key, delta in zip(("x", "y", "z"), offset)))
        output_pos = Position(*(getattr(block.position, key) - delta for key, delta in zip(("x", "y", "z"), offset)))
        port = {"componentIndex": index, "kind": block.role, "inputPosition": position_dict(input_pos), "outputPosition": position_dict(output_pos),
                "powered": block.properties.get("powered"), "locked": block.properties.get("locked")}
        for label, position in (("inputCell", input_pos), ("outputCell", output_pos)):
            if position in cells:
                probe = cells[position]
                port[label] = {"blockId": probe.block_id, "conductor": probe.conductor, "neighborSignal": probe.neighbor_signal}
        if "inputCell" in port and "outputCell" in port:
            port["observation"] = (f"입력 인접 칸 {input_pos.x},{input_pos.y},{input_pos.z}: {port['inputCell']['blockId']}; "
                                   f"출력 인접 칸 {output_pos.x},{output_pos.y},{output_pos.z}: {port['outputCell']['blockId']}. "
                                   "neighborSignal은 그 칸 주변의 신호이며 그 칸이 전달하는 신호라는 뜻은 아닙니다.")
        ports.append(port)
    gaps = []
    for left_index, left in enumerate(blocks):
        if left.role not in {"REDSTONE_WIRE", "REPEATER", "COMPARATOR", "REDSTONE_LAMP"}:
            continue
        for right_index in range(left_index + 1, len(blocks)):
            right = blocks[right_index]
            if right.role not in {"REDSTONE_WIRE", "REPEATER", "COMPARATOR", "REDSTONE_LAMP"}:
                continue
            a, b = left.position, right.position
            if a.y != b.y or not ((a.x == b.x and abs(a.z - b.z) == 2) or (a.z == b.z and abs(a.x - b.x) == 2)):
                continue
            midpoint = Position((a.x + b.x) // 2, a.y, (a.z + b.z) // 2)
            if midpoint in cells and cells[midpoint].block_id in AIR:
                gaps.append({"components": [left_index, right_index], "airPosition": position_dict(midpoint),
                             "meaning": "Observed air between nearby components; a missing wire is a hypothesis only if this is the intended path."})
    lamp = cells.get(lesson.output)
    return {"scope": "Local current snapshot, not a reconstructed full circuit or a fault verdict. Unknown cells are not air. Old truth-table rows are historical measurements.",
            "probeCount": len(cells), "ports": ports[:16], "portsTruncated": len(ports) > 16,
            "observedAirGaps": gaps[:16], "airGapsTruncated": len(gaps) > 16,
            "outputNeighborSignal": None if lamp is None else lamp.neighbor_signal,
            "limits": "No complete connectivity, strong/weak power propagation, clocks, timing or hidden external input simulation. Air gaps may be intentional; do not call them proved faults."}


def retrieval_hints(request: ParsedRequest) -> str:
    evidence = local_evidence(request)
    if evidence is None:
        return ""
    hints = []
    if evidence["ports"]:
        hints.append("중계기 방향" if any(block.role == "REPEATER" for block in request.structure.blocks) else "비교기")
    if any(port["locked"] == "true" for port in evidence["ports"]):
        hints.append("중계기 잠금")
    if evidence["observedAirGaps"]:
        hints.append("단선 가루 연결")
    if request.redstone.goal == "NOT":
        hints.append("횃불 반전")
    return " ".join(hints)


def observation_notes(request: ParsedRequest) -> str:
    """Render only measured neighboring cells, not an inferred fault verdict."""
    evidence = local_evidence(request)
    if evidence is None:
        return ""
    notes = []
    for port in evidence["ports"][:2]:
        if "inputCell" in port:
            p = port["inputPosition"]
            cell = port["inputCell"]["blockId"]
            notes.append(f"입력 인접 칸 ({p['x']}, {p['y']}, {p['z']})은 {cell}입니다.")
    return " ".join(notes)

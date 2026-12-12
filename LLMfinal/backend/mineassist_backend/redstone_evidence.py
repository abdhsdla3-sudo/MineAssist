"""Local measurements for the tutor; not a complete electrical simulator."""
from __future__ import annotations

import re
from .models import ParsedRequest, Position
from .redstone import REDSTONE_ROLES

OFFSETS = {"north": (0, 0, -1), "south": (0, 0, 1), "east": (1, 0, 0), "west": (-1, 0, 0)}
AIR = {"minecraft:air", "minecraft:cave_air", "minecraft:void_air"}


def position_dict(position: Position) -> dict:
    return {"x": position.x, "y": position.y, "z": position.z}


def local_evidence(request: ParsedRequest) -> dict | None:
    lesson = request.redstone
    if request.structure is None:
        return None
    blocks = [block for block in request.structure.blocks if block.role in REDSTONE_ROLES]
    if not blocks:
        return None
    cells = {} if lesson is None else {probe.position: probe for probe in lesson.probes}
    observed = {block.position: block for block in request.structure.blocks}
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
        port["adjacentLamps"] = [{"position": position_dict(position), "side": side, "lit": observed[position].properties.get("lit")} for side, position in (("input", input_pos), ("output", output_pos))
                                 if position in observed and observed[position].role == "REDSTONE_LAMP"]
        port["componentOutputActive"] = {"true": True, "false": False}.get(block.properties.get("powered")) if block.role == "REPEATER" else None
        for label, position in (("inputCell", input_pos), ("outputCell", output_pos)):
            if position in cells:
                probe = cells[position]
                port[label] = {"blockId": probe.block_id, "conductor": probe.conductor, "neighborSignal": probe.neighbor_signal}
            elif position in observed:
                block = observed[position]
                port[label] = {"blockId": block.block_id, "properties": dict(block.properties)}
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
    lamp = None if lesson is None else cells.get(lesson.output)
    summaries = []
    for port in ports[:16]:
        for adjacent_lamp in port["adjacentLamps"]:
            side = "입력" if adjacent_lamp["side"] == "input" else "출력"
            summaries.append(f"부품 #{port['componentIndex']} {port['kind']}의 {side} 쪽 바로 옆에 관측한 램프가 있습니다. "
                             + ("중계기 자체 출력은 ON입니다." if port["componentOutputActive"] is True else "중계기 자체 출력은 OFF입니다." if port["componentOutputActive"] is False else "현재 출력 세기는 이 정보만으로 확정하지 않습니다.")
                             + (" 해당 램프는 현재 켜져 있습니다." if adjacent_lamp["lit"] == "true" else " 해당 램프는 현재 꺼져 있습니다." if adjacent_lamp["lit"] == "false" else ""))
    return {"scope": "Local current snapshot, not a reconstructed full circuit or a fault verdict. Unknown cells are not air. Old truth-table rows are historical measurements.",
            "geometrySummary": summaries,
            "probeCount": len(cells), "ports": ports[:16], "portsTruncated": len(ports) > 16,
            "observedAirGaps": gaps[:16], "airGapsTruncated": len(gaps) > 16,
            "outputNeighborSignal": None if lamp is None else lamp.neighbor_signal,
            "limits": "No complete connectivity, strong/weak power propagation, clocks, timing or hidden external input simulation. Air gaps may be intentional; do not call them proved faults."}


def snapshot_explanation_is_grounded(answer: str, request: ParsedRequest) -> bool:
    """Reject a few observed single-repeater contradictions; not a general proof."""
    evidence = local_evidence(request)
    if evidence is None:
        return True
    ports = [port for port in evidence["ports"] if port["kind"] == "REPEATER"]
    if len(ports) != 1 or len(ports[0]["adjacentLamps"]) != 1:
        return True
    side = ports[0]["adjacentLamps"][0]["side"]
    for sentence in re.split(r"[.。\n]", answer):
        if re.search(r"고장.{0,15}배제", sentence):
            return False
        if ports[0]["adjacentLamps"][0]["lit"] == "true" and re.search(r"램프.{0,20}(?:켜지지\s*않|꺼져|꺼진|꺼짐|lit\s*=\s*false)", sentence):
            return False
        if any(word in sentence for word in ("아니", "필요 없", "필요없", "단정하지", "바꾸지 않", "변경하지 않")):
            continue
        wrong_side = "입력" if side == "output" else "출력"
        if re.search(r"램프.{0,20}" + wrong_side + r"\s*(?:쪽|측)", sentence):
            return False
        if side == "output" and (re.search(r"(?:출력\s*방향|중계기(?:의)?\s*방향).{0,25}(?:바꾸|변경|조정|향하게|향하도록|뒤집|잘못|반대)", sentence)
                                 or re.search(r"중계기.{0,15}뒤집", sentence)):
            return False
        if ports[0]["componentOutputActive"] is True and re.search(r"입력\s*신호.{0,12}없.{0,12}출력.{0,20}(?:없|전달되지)", sentence):
            return False
        if re.search(r"램프.{0,25}(?:lit\s*=\s*false|꺼져).{0,10}(?:이므로|으로|때문|있어|로).{0,15}신호.{0,15}(?:없|전달되지)", sentence):
            return False
    return True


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
    if request.redstone is not None and request.redstone.goal == "NOT":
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

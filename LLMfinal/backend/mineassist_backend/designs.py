"""Bounded, immutable catalog. External drafts cannot promote themselves through RAG/LLM."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re

TARGET_VERSION = "1.21.10"
MAX_DESIGN_BYTES = 65_536
ROOT = Path(__file__).resolve().parents[2]
DESIGN_FIELDS = {
    "schemaVersion", "designId", "revision", "contentHash", "title", "edition", "candidateVersions",
    "authorClaimedVersions", "testedExactVersions", "review", "visibility", "sourceRefs", "coordinateSystem",
    "bounds", "materials", "substitutions", "blocks", "temporaryBlocks", "fluids", "entities", "environment",
    "steps", "commissioning", "limitations", "extensions",
}
PROPERTIES = {
    "minecraft:chest": {"facing": {"north", "east", "south", "west"}, "type": {"single"}, "waterlogged": {"false"}},
    "minecraft:hopper": {"facing": {"north", "east", "south", "west", "down"}},
    "minecraft:furnace": {"facing": {"north", "east", "south", "west"}},
}


class DesignValidationError(ValueError):
    pass


def require(condition: bool, message: str) -> None:
    if not condition:
        raise DesignValidationError(message)


def canonical(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def content_hash(value: dict) -> str:
    return "sha256:" + hashlib.sha256(canonical({key: item for key, item in value.items() if key != "contentHash"}).encode("utf-8")).hexdigest()


def verification_input_hash(value: dict) -> str:
    # A review promotion changes release metadata, not the already tested construction inputs.
    excluded = {"contentHash", "revision", "review", "visibility", "testedExactVersions"}
    return "sha256:" + hashlib.sha256(canonical({key: item for key, item in value.items() if key not in excluded}).encode("utf-8")).hexdigest()


def _integer(value: object, minimum: int, maximum: int) -> bool:
    return type(value) is int and minimum <= value <= maximum


def _position(value: object) -> bool:
    return isinstance(value, list) and len(value) == 3 and all(_integer(item, -64, 64) for item in value)


def _identifier(value: object) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[a-z0-9][a-z0-9_.-]{0,99}", value) is not None


def valid_reference(design_id: object, revision: object) -> bool:
    return (isinstance(design_id, str) and len(design_id) <= 120 and ".." not in design_id
            and re.fullmatch(r"[a-z0-9_.-]+:[a-z0-9_][a-z0-9_./-]*", design_id) is not None and _integer(revision, 1, 2_147_483_647))


def validate_design(value: object) -> dict:
    try:
        return _validate_design(value)
    except (TypeError, KeyError, OverflowError) as error:
        raise DesignValidationError("설계 필드의 형식이 잘못되었습니다.") from error


def _validate_design(value: object) -> dict:
    require(isinstance(value, dict), "설계는 객체여야 합니다.")
    required = DESIGN_FIELDS - {"extensions"}
    require(required.issubset(value) and set(value).issubset(DESIGN_FIELDS), "설계 필드가 누락되었거나 지원하지 않는 필드가 있습니다.")
    require(type(value["schemaVersion"]) is int and value["schemaVersion"] == 1, "지원하지 않는 설계 스키마입니다.")
    require(valid_reference(value["designId"], value["revision"]), "잘못된 설계 ID 또는 개정 번호입니다.")
    require(isinstance(value["title"], str) and 1 <= len(value["title"]) <= 200, "잘못된 설계 이름입니다.")
    require(value["edition"] == "java", "현재는 Java 설계만 지원합니다.")
    for key in ("candidateVersions", "authorClaimedVersions", "testedExactVersions", "sourceRefs", "limitations"):
        require(isinstance(value[key], list) and len(value[key]) <= 32 and all(isinstance(item, str) and len(item) <= 1000 for item in value[key]), "잘못된 목록입니다: " + key)
    require(value["sourceRefs"] and len(set(value["sourceRefs"])) == len(value["sourceRefs"]), "출처 참조가 필요합니다.")
    require(value["visibility"] in {"development_only", "public"}, "잘못된 공개 상태입니다.")
    coordinates = value["coordinateSystem"]
    require(isinstance(coordinates, dict) and coordinates == {"anchorRole": "output_hopper_cell", "positiveX": "east", "positiveY": "up", "positiveZ": "south", "rotations": [0, 90, 180, 270], "mirrorAllowed": False}, "지원하지 않는 좌표계입니다.")
    require(coordinates["mirrorAllowed"] is False and all(type(item) is int for item in coordinates["rotations"]), "좌표계 값 형식이 잘못되었습니다.")
    for unsupported in ("substitutions", "temporaryBlocks", "fluids", "entities"):
        require(value[unsupported] == [], "초기 catalog에서 지원하지 않는 설계 기능입니다: " + unsupported)
    bounds = value["bounds"]
    require(isinstance(bounds, dict) and set(bounds) == {"min", "max"} and _position(bounds["min"]) and _position(bounds["max"]), "잘못된 영역입니다.")
    require(all(low <= high for low, high in zip(bounds["min"], bounds["max"])), "영역 순서가 잘못되었습니다.")
    volume = 1
    for low, high in zip(bounds["min"], bounds["max"]):
        volume *= high - low + 1
    require(volume <= 4096, "검사 영역이 너무 큽니다.")
    blocks = value["blocks"]
    require(isinstance(blocks, list) and 1 <= len(blocks) <= 64, "블록 수가 제한을 벗어납니다.")
    ids, positions, counts = set(), set(), Counter()
    for block in blocks:
        require(isinstance(block, dict) and set(block) == {"id", "pos", "blockId", "properties"}, "잘못된 블록 항목입니다.")
        require(_identifier(block["id"]) and block["id"] not in ids, "블록 ID가 잘못되었거나 중복됩니다.")
        require(_position(block["pos"]), "정수 블록 좌표가 필요합니다.")
        position = tuple(block["pos"])
        require(position not in positions and all(low <= item <= high for item, low, high in zip(position, bounds["min"], bounds["max"])), "좌표 중복 또는 영역 이탈입니다.")
        require(isinstance(block["blockId"], str) and block["blockId"] in PROPERTIES, "지원하지 않는 블록입니다.")
        properties = block["properties"]
        allowed = PROPERTIES[block["blockId"]]
        require(isinstance(properties, dict) and "facing" in properties and set(properties).issubset(allowed), "지원하지 않는 BlockState입니다.")
        require(all(isinstance(item, str) and item in allowed[key] for key, item in properties.items()), "잘못된 BlockState 값입니다.")
        if block["blockId"] == "minecraft:chest":
            require(properties.get("type") == "single" and properties.get("waterlogged") == "false", "단일 비침수 상자 조건이 필요합니다.")
        ids.add(block["id"])
        positions.add(position)
        counts[block["blockId"]] += 1
    materials = value["materials"]
    require(isinstance(materials, list) and 1 <= len(materials) <= 64, "재료 목록이 잘못되었습니다.")
    supplied = {}
    for material in materials:
        require(isinstance(material, dict) and set(material) == {"itemId", "count"}, "잘못된 재료 항목입니다.")
        require(isinstance(material["itemId"], str) and material["itemId"] not in supplied and _integer(material["count"], 1, 64), "재료 중복 또는 수량 오류입니다.")
        supplied[material["itemId"]] = material["count"]
    require(counts == supplied, "완성품 재료 수량이 블록 수와 다릅니다.")
    steps = value["steps"]
    require(isinstance(steps, list) and 1 <= len(steps) <= 96, "단계 수가 잘못되었습니다.")
    seen, placed = set(), []
    for step in steps:
        require(isinstance(step, dict) and set(step) == {"id", "dependsOn", "action", "targets", "instruction", "check"}, "잘못된 단계 필드입니다.")
        require(_identifier(step["id"]) and step["id"] not in seen, "단계 ID가 잘못되었거나 중복됩니다.")
        dependencies = step["dependsOn"]
        require(isinstance(dependencies, list) and len(dependencies) <= 96 and all(isinstance(item, str) and item in seen for item in dependencies)
                and len(dependencies) == len(set(dependencies)), "단계 의존성이 순환하거나 순서/참조가 잘못되었습니다.")
        require(isinstance(step["targets"], list) and len(step["targets"]) <= 8 and all(isinstance(item, str) and item in ids for item in step["targets"]), "단계 대상이 잘못되었습니다.")
        require(isinstance(step["instruction"], str) and 1 <= len(step["instruction"]) <= 1000, "단계 설명이 필요합니다.")
        checks = {"inspect_environment": "environment", "place": "block_state", "observe": "bounded_observation"}
        require(isinstance(step["action"], str) and step["action"] in checks and step["check"] == {"type": checks[step["action"]]}, "지원하지 않는 단계/검사입니다.")
        if step["action"] == "place":
            require(len(step["targets"]) == 1, "설치 단계는 한 블록을 대상으로 합니다.")
            placed.extend(step["targets"])
        seen.add(step["id"])
    require(len(placed) == len(ids) and set(placed) == ids and steps[0]["action"] == "inspect_environment" and steps[-1]["action"] == "observe", "설치 누락/중복 또는 시작/가동 단계 누락입니다.")
    environment = value["environment"]
    require(isinstance(environment, dict) and set(environment) == {"requiresLoadedChunks", "requiresWalkableFloorAtY", "requiresAccessReview", "requiresChestClearance", "requiresUnpoweredHoppers", "rejectAdjacentChestMerge"}
            and type(environment["requiresWalkableFloorAtY"]) is int and environment["requiresWalkableFloorAtY"] == -1 and all(item is True for key, item in environment.items() if key != "requiresWalkableFloorAtY"), "초기 환경 제약과 다릅니다.")
    commissioning = value["commissioning"]
    require(isinstance(commissioning, dict) and set(commissioning) == {"input", "fuel", "expectedOutput", "sampleEveryTicks", "maxTicks", "requireNativeRecipeMatch", "onTimeout", "productionRate"}, "가동 검사 필드가 잘못되었습니다.")
    for key, count_key in (("input", "count"), ("fuel", "count"), ("expectedOutput", "delta")):
        item = commissioning[key]
        require(isinstance(item, dict) and set(item) == {"container", "itemId", count_key} and isinstance(item["container"], str)
                and item["container"] in ids and item["itemId"] == {"input": "minecraft:cobblestone", "fuel": "minecraft:coal", "expectedOutput": "minecraft:stone"}[key]
                and _integer(item[count_key], 1, 1), "가동 시험 재료/대상이 잘못되었습니다.")
    require(_integer(commissioning["sampleEveryTicks"], 5, 100) and _integer(commissioning["maxTicks"], 1, 600)
            and commissioning["sampleEveryTicks"] <= commissioning["maxTicks"] and commissioning["requireNativeRecipeMatch"] is True
            and commissioning["onTimeout"] == "INCONCLUSIVE" and commissioning["productionRate"] is None, "가동 관측 상한/조건이 잘못되었습니다.")
    review = value["review"]
    require(isinstance(review, dict) and set(review).issubset({"state", "gameVerified", "evidenceIds", "reviewer"}) and {"state", "gameVerified", "evidenceIds"}.issubset(review), "검토 필드가 잘못되었습니다.")
    require(review["state"] in {"COLLECTED", "DRAFTED", "REVIEW_REQUIRED", "GAME_VERIFIED", "STALE", "REJECTED"}
            and type(review["gameVerified"]) is bool and review["gameVerified"] == (review["state"] == "GAME_VERIFIED"), "검증 상태가 일치하지 않습니다.")
    require(isinstance(review["evidenceIds"], list) and len(review["evidenceIds"]) <= 32 and all(_identifier(item) for item in review["evidenceIds"]), "검증 증거 참조가 잘못되었습니다.")
    require(value["contentHash"] is None or value["contentHash"] == content_hash(value), "설계 hash가 일치하지 않습니다.")
    require(len(canonical(value).encode("utf-8")) <= MAX_DESIGN_BYTES, "설계 크기 제한을 초과했습니다.")
    return value


def _publishable(value: dict, sources: dict[str, dict]) -> bool:
    review = value["review"]
    if value["contentHash"] is None or value["visibility"] != "public" or review["state"] != "GAME_VERIFIED" or TARGET_VERSION not in value["testedExactVersions"]:
        return False
    if not isinstance(review.get("reviewer"), str) or not review["reviewer"].strip() or not review["evidenceIds"]:
        return False
    evidence = {}
    for source_id in value["sourceRefs"]:
        source = sources.get(source_id)
        if not isinstance(source, dict) or source.get("status") != "GAME_VERIFIED" or not isinstance(source.get("reviewedBy"), str) or not source["reviewedBy"].strip() or TARGET_VERSION not in source.get("testedExactVersions", []):
            return False
        rights = source.get("rights", {})
        if not isinstance(rights, dict) or rights.get("status") != "CONFIRMED" or rights.get("redistributionAllowed") is not True:
            return False
        source_evidence = source.get("evidence", {})
        if not isinstance(source_evidence, dict) or not isinstance(source_evidence.get("gameTestRuns"), list):
            return False
        for run in source_evidence["gameTestRuns"]:
            if isinstance(run, dict) and isinstance(run.get("id"), str):
                if run["id"] in evidence:
                    return False
                evidence[run["id"]] = run
    for evidence_id in review["evidenceIds"]:
        run = evidence.get(evidence_id, {})
        if run.get("verificationInputHash") != verification_input_hash(value) or run.get("edition") != "java" or run.get("minecraftVersion") != TARGET_VERSION or run.get("rotations") != [0, 90, 180, 270]:
            return False
        if not isinstance(run.get("reviewer"), str) or not run["reviewer"].strip() or not isinstance(run.get("testedOn"), str) or not run["testedOn"] or any(run.get(key) is not True for key in ("placementPassed", "textBuildPassed", "correctionPassed", "operationPassed", "resumePassed")):
            return False
    return True


@dataclass(frozen=True)
class DesignCatalog:
    _entries: tuple[str, ...] = ()
    rejected_count: int = 0

    @classmethod
    def load(cls, designs: Path = ROOT / "designs", sources: Path = ROOT / "sources") -> "DesignCatalog":
        source_map, entries, rejected, keys = {}, [], 0, set()
        source_conflicts, design_conflicts = set(), set()
        for path in sorted(sources.glob("*.json"))[:64]:
            try:
                item = _read(path)
                require(isinstance(item, dict) and _identifier(item.get("sourceId")), "잘못된 출처 ID입니다.")
                if item["sourceId"] in source_map or item["sourceId"] in source_conflicts:
                    source_conflicts.add(item["sourceId"])
                    source_map.pop(item["sourceId"], None)
                    raise DesignValidationError("중복 출처 ID입니다.")
                source_map[item["sourceId"]] = item
            except (ValueError, OSError, TypeError, KeyError, RecursionError):
                rejected += 1
        for path in sorted(designs.glob("*.json"))[:64]:
            try:
                item = validate_design(_read(path))
                key = (item["designId"], item["revision"])
                if key in keys:
                    design_conflicts.add(key)
                    raise DesignValidationError("중복 설계 개정입니다.")
                keys.add(key)
                if _publishable(item, source_map):
                    entries.append(canonical(item))
            except (ValueError, OSError, TypeError, KeyError, RecursionError):
                rejected += 1
        return cls(tuple(entry for entry in entries if (json.loads(entry)["designId"], json.loads(entry)["revision"]) not in design_conflicts), rejected)

    def summaries(self) -> list[dict]:
        return [{key: item[key] for key in ("designId", "revision", "contentHash", "title", "edition", "testedExactVersions", "materials", "bounds", "sourceRefs")} for item in map(json.loads, self._entries)]

    def resolve(self, design_id: str, revision: int) -> dict | None:
        for item in map(json.loads, self._entries):
            if item["designId"] == design_id and item["revision"] == revision:
                return item
        return None


def _read(path: Path) -> object:
    require(not path.is_symlink() and path.stat().st_size <= MAX_DESIGN_BYTES, "자료 경로/크기 제한 위반입니다.")
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, "JSON 중복 키입니다.")
            result[key] = value
        return result
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=pairs, parse_constant=lambda _: require(False, "유한 JSON 값이 필요합니다."))

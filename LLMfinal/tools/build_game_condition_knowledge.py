"""Compile bounded Java 1.21.10 harvest, loot and enchantment evidence.

Loot conditions are preserved at their original pool/entry scope. This tool does
not execute loot functions, derive complete probabilities, or inspect a world.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date
import hashlib
import json
from pathlib import Path
import re
import zipfile

VERSION = "1.21.10"
SOURCE = "https://www.minecraft.net/en-us/article/minecraft-java-edition-1-21-10"


def build(game_jar: Path, asset_index: Path, objects: Path, output: Path, manifest_path: Path, aliases_path: Path) -> dict:
    rows, skipped, resources = [], [], {}
    aliases = json.loads(aliases_path.read_text(encoding="utf-8"))
    with zipfile.ZipFile(game_jar) as archive:
        def read(resource):
            raw = archive.read(resource)
            resources[resource] = hashlib.sha256(raw).hexdigest()
            return json.loads(raw)
        if read("version.json")["id"] != VERSION:
            raise ValueError("Game version mismatch; no condition knowledge written")
        language_info = json.loads(asset_index.read_text(encoding="utf-8"))["objects"]["minecraft/lang/ko_kr.json"]
        language_raw = (objects / language_info["hash"][:2] / language_info["hash"]).read_bytes()
        if hashlib.sha1(language_raw).hexdigest() != language_info["hash"]:
            raise ValueError("Language asset hash mismatch")
        korean = json.loads(language_raw)
        english = read("assets/minecraft/lang/en_us.json")
        cache = {}

        def tag(kind, name, visiting=()):
            key = (kind, name)
            if key in cache:
                return cache[key]
            if key in visiting:
                raise ValueError("Cyclic registry tag: " + name)
            values = read(f"data/minecraft/tags/{kind}/{name}.json")["values"]
            result = []
            for value in values:
                value = value if isinstance(value, str) else value["id"]
                result.extend(tag(kind, value.removeprefix("#minecraft:"), visiting + (key,)) if value.startswith("#minecraft:") else [value])
            cache[key] = tuple(dict.fromkeys(result))
            return cache[key]

        def label(identifier, lang=korean, kind=None):
            namespace, name = identifier.removeprefix("#").split(":", 1)
            prefixes = (kind,) if kind else ("item", "block", "entity", "enchantment")
            return next((lang[p + "." + namespace + "." + name] for p in prefixes if p + "." + namespace + "." + name in lang), identifier)

        def words(*values):
            return list(dict.fromkeys(word for value in values for word in (value, value.replace(" ", "")) if word and len(word) <= 100))[:64]

        def identifier_words(identifier):
            if identifier.startswith("#minecraft:"):
                return words(*aliases.get("tag/" + identifier.removeprefix("#minecraft:"), []))
            if not identifier.startswith("minecraft:"):
                return []
            name = identifier.split(":", 1)[1]
            translated = label(identifier)
            values = [translated, label(identifier, english)] if translated != identifier else []
            for kind in ("item", "block", "entity", "enchantment"):
                values.extend(aliases.get(kind + "/" + name, []))
            return words(*values)

        def referenced_words(value):
            if isinstance(value, str):
                return identifier_words(value)
            if isinstance(value, dict):
                return [word for child in value.values() for word in referenced_words(child)]
            if isinstance(value, list):
                return [word for child in value for word in referenced_words(child)]
            return []

        def add(key, title, text, keywords, mechanic, resource):
            if len(text) > 1600 or "§" in text or any(not c.isprintable() and c != "\n" for c in text):
                skipped.append({"key": key, "resource": resource, "reason": "Text outside bounded knowledge contract; not truncated or registered"})
                return
            identifier = "game_" + key
            if len(identifier) > 100:
                identifier = "game_" + hashlib.sha256(key.encode()).hexdigest()[:24]
            rows.append({"id": identifier, "title": title[:200], "edition": "java", "minecraft_version": VERSION,
                         "category": "basic", "mechanic": mechanic, "source": SOURCE, "verified_on": date.today().isoformat(),
                         "text": text, "keywords": keywords, "resource": resource})

        materials = ("wooden", "stone", "copper", "gold", "iron", "diamond", "netherite")
        incorrect = {material: set(tag("block", "incorrect_for_" + material + "_tool")) for material in materials}
        needs = {tier: set(tag("block", "needs_" + tier + "_tool")) for tier in ("stone", "iron", "diamond")}
        mining = {tool: set(tag("block", "mineable/" + tool)) for tool in ("pickaxe", "axe", "shovel", "hoe")}
        # Restrict positive material requirements to blocks with an explicit tier tag.
        # A mineable/shovel tag alone does NOT mean hands cannot drop dirt.
        for block in sorted(set().union(*needs.values())):
            tools = [tool for tool in mining if block in mining[tool]]
            if not tools:
                skipped.append({"key": block, "reason": "Tier tag without a recognized efficient tool; no harvest claim generated"})
                continue
            name = label(block)
            allowed = [label("minecraft:" + ("golden" if material == "gold" else material) + "_" + tool) for tool in tools for material in materials if block not in incorrect[material]]
            tiers = [tier for tier in needs if block in needs[tier]]
            resource = "data/minecraft/tags/block/needs_" + tiers[0] + "_tool.json"
            text = (f"Java {VERSION} 기본 블록 {name} ({block})의 도구 조건 자료. 포함 태그: " + ", ".join("needs_" + tier + "_tool" for tier in tiers)
                    + ". 효율 도구 태그: " + ", ".join(tools) + ". 기본 도구의 등급 제한을 충족하는 후보: " + ", ".join(allowed)
                    + ". 이 태그 자료는 모든 드롭 아이템·수량·섬세한 손길·행운·블록 파괴 방식까지 판정하지 않는다. 실제 대상과 도구·내구도를 확인하며 다른 모드나 데이터 팩의 수정은 범위 밖이다.")
            short = name.removeprefix("심층암 ").removesuffix(" 광석") if "광석" in name else name
            add("harvest_" + block.split(":", 1)[1], name + " 채굴 도구 조건", text, words(name, short, label(block, english), block, *identifier_words(block)), "harvest_tool_requirement", resource)

        def subject(table):
            parts = table.split("/")
            if parts[0] in {"entities", "blocks"}:
                kind = "entity" if parts[0] == "entities" else "block"
                return words(label("minecraft:" + parts[1], kind=kind), label("minecraft:" + parts[1], english, kind), parts[1].replace("_", " "), *identifier_words("minecraft:" + parts[1]))
            result = [alias for key in sorted(aliases, key=len, reverse=True) if key in table for alias in aliases[key]]
            return words(*(result + [table.replace("_", " ")]))

        def candidates(entry):
            names, refs = [], []
            kind = entry.get("type")
            if kind == "minecraft:item":
                names.append(entry["name"])
            elif kind == "minecraft:tag":
                refs.append("#" + entry["name"])
            elif kind == "minecraft:loot_table":
                refs.append(str(entry.get("value", entry.get("name", "unknown reference"))))
            for child in entry.get("children", []):
                child_names, child_refs = candidates(child)
                names.extend(child_names); refs.extend(child_refs)
            return names, refs

        loot_prefixes = ("data/minecraft/loot_table/chests/", "data/minecraft/loot_table/entities/", "data/minecraft/loot_table/gameplay/", "data/minecraft/loot_table/archaeology/", "data/minecraft/loot_table/blocks/")
        for resource in sorted(name for name in archive.namelist() if name.startswith(loot_prefixes) and name.endswith(".json")):
            data = read(resource)
            table = resource.removeprefix("data/minecraft/loot_table/").removesuffix(".json")
            subjects = subject(table)
            names, refs = [], []
            for pool_index, pool in enumerate(data.get("pools", [])):
                for entry_index, entry in enumerate(pool.get("entries", [])):
                    entry_names, entry_refs = candidates(entry)
                    names.extend(entry_names); refs.extend(entry_refs)
                    evidence = {"poolIndex": pool_index, "poolRolls": pool.get("rolls"), "poolConditions": pool.get("conditions", []),
                                "poolFunctions": pool.get("functions", []), "entry": entry, "tableFunctions": data.get("functions", [])}
                    if table.startswith("blocks/"):
                        block = "minecraft:" + table.split("/", 1)[1]
                        evidence["crossReferenceHarvestTags"] = ["needs_" + tier + "_tool" for tier, members in needs.items() if block in members]
                    text = (f"Java {VERSION} 전리품 조건 {table}, pool {pool_index}, entry {entry_index}. "
                            "다음은 원래 pool·entry 범위의 조건 필드다. 선택 후보이며 실제 드롭 보장이 아니다. weight를 백분율로 읽지 않는다. "
                            "추첨·함수·참조·현재 엔티티 상태를 전부 실행하지 않았으므로 최종 수량·확률·완성 아이템을 단정하지 않는다. 경험치·특수 이벤트는 별도다. "
                            + json.dumps(evidence, ensure_ascii=False, separators=(",", ":")))
                    keys = words(*subjects, *(label(item) for item in entry_names), *(word for ref in entry_refs for word in identifier_words(ref)), *referenced_words(evidence))
                    detail = label(entry_names[0]) if entry_names else "후보"
                    add("loot_condition_" + table.replace("/", "_") + f"_{pool_index}_{entry_index}", subjects[0] + " → " + detail + " 전리품 조건", text, keys, "loot_conditions", resource)
            names, refs = list(dict.fromkeys(names)), list(dict.fromkeys(refs))
            for offset in range(0, max(1, len(names)), 16):
                listed = names[offset:offset + 16]
                text = (f"Java {VERSION} 전리품 테이블 {table}. 직접 표기된 아이템 후보 {len(names)}종 중 {offset + 1}번째부터의 일부: "
                        + (", ".join(label(item) + " (" + item + ")" for item in listed) if listed else "직접 아이템 항목 없음")
                        + ". 참조 태그·테이블: " + (", ".join(refs[:8]) if refs else "없음")
                        + ". 후보 목록이며 항상 얻는다는 뜻이 아니다. 조건·추첨·함수가 최종 결과를 바꿀 수 있다. 참조의 전체 아이템, 모든 조건의 실행과 확률은 계산하지 않았다. 경험치·특수 이벤트는 별도다.")
                add("loot_candidates_" + table.replace("/", "_") + "_" + str(offset), subjects[0] + " 전리품 후보 목록", text, words(*subjects), "loot_candidates", resource)

        for resource in sorted(name for name in archive.namelist() if name.startswith("data/minecraft/enchantment/") and name.endswith(".json")):
            data = read(resource)
            identifier = "minecraft:" + resource.rsplit("/", 1)[1].removesuffix(".json")
            name = label(identifier, kind="enchantment")
            def members(value, registry):
                if isinstance(value, list):
                    return [part for item in value for part in members(item, registry)]
                return list(tag(registry, value.removeprefix("#minecraft:"))) if value.startswith("#minecraft:") else [value]
            supported = members(data["supported_items"], "item")
            exclusive = [item for item in members(data.get("exclusive_set", []), "enchantment") if item != identifier]
            text = (f"Java {VERSION} 마법 부여 {name} ({identifier})의 선언 정보. 기본 최대 레벨 {data['max_level']}. "
                    + "적용 장비 슬롯: " + ", ".join(data.get("slots", []))
                    + f". 지원 아이템 {len(supported)}종 중 일부: " + ", ".join(label(item) for item in supported[:12])
                    + ". 같은 배타 집합의 다른 마법 부여: " + (", ".join(label(item, kind="enchantment") for item in exclusive) if exclusive else "이 자료에 없음")
                    + ". 이것은 일반 최대 레벨·지원 범위·배타 집합 정보이며 모든 효과·획득 경로·모루 비용·명령어 예외·실제 장비의 부가 데이터를 판정하지 않는다.")
            extra_aliases = aliases.get("enchantment/" + identifier.split(":", 1)[1], [])
            add("enchantment_" + identifier.split(":", 1)[1], name + " 마법 부여 조건", text, words(name, label(identifier, english, "enchantment"), identifier, *extra_aliases), "enchantment_properties", resource)

        biome_features = {}
        for biome_resource in sorted(name for name in archive.namelist() if name.startswith("data/minecraft/worldgen/biome/") and name.endswith(".json")):
            biome_id = "minecraft:" + biome_resource.rsplit("/", 1)[1].removesuffix(".json")
            for stage in read(biome_resource).get("features", []):
                for feature in stage:
                    if isinstance(feature, str):
                        biome_features.setdefault(feature, []).append(biome_id)
        dimension_biomes = {name: set(tag("worldgen/biome", "is_" + name)) for name in ("overworld", "nether", "end")}
        target_ores = {"coal_ore", "iron_ore", "copper_ore", "gold_ore", "redstone_ore", "lapis_ore", "diamond_ore", "emerald_ore", "ancient_debris", "nether_gold_ore", "nether_quartz_ore"}
        for resource in sorted(name for name in archive.namelist() if name.startswith("data/minecraft/worldgen/placed_feature/ore_") and name.endswith(".json")):
            placed = read(resource)
            configured = placed.get("feature")
            if not isinstance(configured, str) or not configured.startswith("minecraft:"):
                skipped.append({"resource": resource, "reason": "Inline or external configured feature not interpreted"})
                continue
            configuration = read("data/minecraft/worldgen/configured_feature/" + configured.split(":", 1)[1] + ".json").get("config", {})
            targets = list(dict.fromkeys(target.get("state", {}).get("Name", "") for target in configuration.get("targets", [])))
            ores = [identifier for identifier in targets if identifier.removeprefix("minecraft:").removeprefix("deepslate_") in target_ores]
            if not ores:
                continue
            feature_id = "minecraft:" + resource.rsplit("/", 1)[1].removesuffix(".json")
            biomes = biome_features.get(feature_id, [])
            dimensions = [name for name, members in dimension_biomes.items() if any(biome in members for biome in biomes)]
            params = [value for value in placed.get("placement", []) if value.get("type") in {"minecraft:height_range", "minecraft:count", "minecraft:rarity_filter"}]
            text = (f"Java {VERSION} 광석 생성 시도 자료 {feature_id}. 대상: " + ", ".join(label(item) for item in ores)
                    + ". 참조 생물군계 중 일부: " + ", ".join(label(item, kind="biome") for item in biomes[:8])
                    + ". 생물군계 태그로 확인한 차원: " + ", ".join(dimensions)
                    + ". 높이·횟수 파라미터: " + json.dumps(params, ensure_ascii=False, separators=(",", ":"))
                    + ". above_bottom은 차원 최저 높이를 기준으로 더하는 값이며 absolute는 절대 Y다. "
                    "이는 생성 시도 분포이고 월드 높이·기반암·대체 블록·생물군계 조건이 함께 적용된다. 광맥 좌표·보장 수량·최적 안전 층을 확정하지 않는다. 옛 버전의 Y층 권고와 섞지 않는다.")
            keys = words(*(word for ore in ores for word in identifier_words(ore)), *(label(ore).removeprefix("심층암 ").removesuffix(" 광석") for ore in ores))
            add("ore_generation_" + feature_id.split(":", 1)[1], label(ores[0]) + " 생성 높이·조건", text, keys, "ore_generation", resource)

    output.mkdir(parents=True, exist_ok=True)
    for offset in range(0, len(rows), 100):
        path = output / f"game_conditions_{offset // 100:02d}.json"
        temporary = path.with_suffix(".json.tmp")
        temporary.write_text(json.dumps(rows[offset:offset + 100], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        temporary.replace(path)
    manifest = {"minecraft_version": VERSION, "source": SOURCE, "game_archive_sha256": hashlib.sha256(game_jar.read_bytes()).hexdigest(),
                "language_asset_sha1": language_info["hash"], "subject_aliases_sha256": hashlib.sha256(aliases_path.read_bytes()).hexdigest(), "counts": dict(Counter(row["mechanic"] for row in rows)),
                "resources": resources, "skipped": skipped,
                "scope": "Bounded extracted facts and original condition fields, not all game mechanics or a live condition/probability evaluator."}
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game-jar", type=Path, required=True)
    parser.add_argument("--asset-index", type=Path, required=True)
    parser.add_argument("--asset-objects", type=Path, required=True)
    args = parser.parse_args()
    result = build(args.game_jar, args.asset_index, args.asset_objects, Path("knowledge"), Path("sources/game-conditions-1.21.10.json"), Path("sources/game-subject-aliases.json"))
    print(result["counts"], "skipped", len(result["skipped"]))

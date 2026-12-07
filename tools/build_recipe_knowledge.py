"""Compile bounded recipe facts from the user's exact 1.21.10 game resources.

Game archives, textures and complete language files are not copied into the mod.
Special/dynamic recipes are represented by scope notices, not invented outputs.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date
import hashlib
import json
from pathlib import Path
import zipfile

VERSION = "1.21.10"
SOURCE = "https://www.minecraft.net/en-us/article/minecraft-java-edition-1-21-10"
STATIONS = {"crafting_shaped": "패턴 제작", "crafting_shapeless": "순서 없는 제작", "crafting_transmute": "아이템 변환 제작",
            "stonecutting": "석재 절단기", "smelting": "화로", "blasting": "용광로", "smoking": "훈연기",
            "campfire_cooking": "모닥불", "smithing_transform": "대장장이 작업대 업그레이드", "smithing_trim": "갑옷 장식"}
ALIASES = {"minecraft:crafting_table": ["작업대", "제작대"], "minecraft:repeater": ["중계기", "리피터", "레드스톤 중계기"],
           "minecraft:comparator": ["비교기", "레드스톤 비교기"], "minecraft:redstone_lamp": ["레드스톤 램프", "레드스톤 조명"],
           "minecraft:redstone_torch": ["레드스톤 횃불", "레드스톤 토치"], "minecraft:barrel": ["나무통", "배럴"],
           "minecraft:enchanting_table": ["마법 부여대", "마법부여대"], "minecraft:smithing_table": ["대장장이 작업대"],
           "minecraft:elytra": ["엘리트라", "겉날개"]}


def label(identifier: str, language: dict) -> str:
    identifier = identifier.removeprefix("#")
    namespace, name = identifier.split(":", 1)
    return language.get("item." + namespace + "." + name, language.get("block." + namespace + "." + name, identifier))


def ingredient(value, language: dict, tags: dict | None = None) -> str:
    if isinstance(value, str):
        if value.startswith("#"):
            members = None if tags is None else tags.get(value[1:])
            if members is None:
                return "태그 " + value
            names = [label(member, language) for member in members[:8]]
            remaining = " 외 " + str(len(members) - 8) + "종" if len(members) > 8 else ""
            return "태그 " + value + " (" + " 또는 ".join(names) + remaining + ")"
        return label(value, language)
    if isinstance(value, list):
        return " 또는 ".join(ingredient(item, language, tags) for item in value)
    if isinstance(value, dict):
        if "item" in value:
            return label(value["item"], language)
        if "tag" in value:
            return ingredient("#" + value["tag"], language, tags)
    raise ValueError("Unsupported ingredient representation")


def recipe_document(resource: str, recipe: dict, korean: dict, english: dict, tags: dict | None = None) -> dict:
    recipe_id = resource.removeprefix("data/minecraft/recipe/").removesuffix(".json")
    kind = recipe["type"].removeprefix("minecraft:")
    result = recipe.get("result")
    if isinstance(result, str):
        result = {"id": result}
    fixed = kind in STATIONS and kind != "smithing_trim" and isinstance(result, dict) and isinstance(result.get("id"), str)
    title = label(result["id"], korean) if fixed else recipe_id.replace("_", " ")
    english_name = label(result["id"], english) if fixed else recipe_id
    parts = [f"Minecraft Java {VERSION} 원본 제작법 {recipe_id}. 유형: {STATIONS.get(kind, kind)}."]
    if fixed:
        parts.append(f"결과: {title} ({result['id']}) {result.get('count', 1)}개.")
        if kind == "crafting_shaped":
            pattern = recipe["pattern"]
            counts = Counter("".join(pattern).replace(" ", ""))
            parts.append("패턴(위에서 아래, ·는 빈 칸): " + " / ".join(row.replace(" ", "·") for row in pattern) + ".")
            parts.append("기호별 재료: " + "; ".join(f"{key}={ingredient(recipe['key'][key], korean, tags)} {count}개" for key, count in counts.items()) + ".")
            parts.append("3×3 작업대가 필요합니다." if len(pattern) > 2 or max(map(len, pattern)) > 2 else "이 패턴은 2×2 제작 칸에도 들어갑니다.")
        elif kind == "crafting_shapeless":
            counts = Counter(ingredient(value, korean, tags) for value in recipe["ingredients"])
            parts.append("재료(배치 순서 무관): " + "; ".join(f"{name} {count}개" for name, count in counts.items()) + ".")
            if len(recipe["ingredients"]) > 4:
                parts.append("재료 칸 수 때문에 3×3 작업대가 필요합니다.")
            else:
                parts.append("인벤토리의 2×2 제작 칸에서도 만들 수 있습니다. 작업대가 필수는 아닙니다.")
        elif kind == "crafting_transmute":
            parts.append("입력: " + ingredient(recipe["input"], korean, tags) + "; 추가 재료: " + ingredient(recipe["material"], korean, tags) + ". 부가 데이터 보존은 게임 제작 판정을 따릅니다.")
        elif kind == "smithing_transform":
            parts.append("템플릿: " + ingredient(recipe["template"], korean, tags) + "; 기본 아이템: " + ingredient(recipe["base"], korean, tags) + "; 추가 재료: " + ingredient(recipe["addition"], korean, tags) + ".")
        else:
            parts.append("입력 재료: " + ingredient(recipe["ingredient"], korean, tags) + ".")
            if "cookingtime" in recipe:
                parts.append(f"기본 조리 시간: {recipe['cookingtime']} 게임 틱. 연료와 실제 장치 상태는 별도 확인합니다.")
        parts.append("태그는 그 태그에 속한 재료 중 하나를 뜻합니다. 실제 재료 보유와 제작 가능 여부는 게임에서 확인해야 합니다.")
        keywords = [title, english_name, result["id"], recipe_id.replace("_", " ")]
        keywords.extend(ALIASES.get(result["id"], []))
        group = recipe.get("group")
        if group in {"planks", "bed", "boat", "chest_boat", "wool", "stained_glass", "concrete_powder"}:
            keywords.extend([group.replace("_", " "), {"planks":"판자", "bed":"침대", "boat":"보트", "chest_boat":"상자가 실린 보트", "wool":"양털", "stained_glass":"색유리", "concrete_powder":"콘크리트 가루"}[group]])
    else:
        title = "동적 제작법: " + recipe_id.replace("_", " ")
        parts.append("이 항목은 특수·동적 제작법입니다. 정적 리소스만으로 최종 결과·수량·모든 조건을 확정하지 않으며 실제 게임의 제작 판정이 필요합니다.")
        keywords = [recipe_id, recipe_id.replace("_", " "), kind]
        dynamic_names = {"armor_dye": ["가죽 갑옷 염색"], "banner_duplicate": ["현수막 복제"],
                         "book_cloning": ["책 복제"], "decorated_pot": ["장식된 도자기"],
                         "firework_rocket": ["폭죽 로켓", "폭죽", "firework rocket"],
                         "firework_star": ["폭죽 탄약", "firework star"], "firework_star_fade": ["폭죽 색 변경"],
                         "map_cloning": ["지도 복제"], "map_extending": ["지도 확장"],
                         "repair_item": ["아이템 수리"], "shield_decoration": ["방패 장식"], "tipped_arrow": ["물약이 묻은 화살"]}
        keywords.extend(dynamic_names.get(recipe_id, []))
        if kind == "smithing_trim":
            keywords.extend(["갑옷 장식", ingredient(recipe["template"], korean, tags)])
            parts.append("장식 템플릿: " + ingredient(recipe["template"], korean, tags) + "; 기본 아이템: " + ingredient(recipe["base"], korean, tags) + "; 재료: " + ingredient(recipe["addition"], korean, tags) + ".")
    identifier = "game_recipe_" + recipe_id
    if len(identifier) > 100:
        identifier = "game_recipe_" + hashlib.sha256(recipe_id.encode()).hexdigest()[:24]
    text = " ".join(parts)
    if len(text) > 1600:
        raise ValueError("Recipe facts exceed the knowledge contract: " + recipe_id)
    return {"id": identifier, "title": title, "edition": "java", "minecraft_version": VERSION,
            "category": "basic", "mechanic": "recipe_" + kind, "source": SOURCE,
            "verified_on": date.today().isoformat(), "text": text,
            "keywords": list(dict.fromkeys(word for word in keywords if len(word) <= 100)), "resource": resource,
            "result_kind": "fixed" if fixed else "dynamic_notice"}


def resolve_item_tags(raw_tags: dict) -> dict:
    resolved = {}
    def resolve(name: str, visiting: set) -> tuple:
        if name in resolved:
            return resolved[name]
        if name in visiting or name not in raw_tags:
            raise ValueError("Cyclic or missing vanilla item tag: " + name)
        values = []
        for value in raw_tags[name]["values"]:
            identifier = value if isinstance(value, str) else value["id"]
            values.extend(resolve(identifier[1:], visiting | {name}) if identifier.startswith("#") else [identifier])
        resolved[name] = tuple(dict.fromkeys(values))
        return resolved[name]
    for name in raw_tags:
        resolve(name, set())
    return resolved


def build(game_jar: Path, asset_index: Path, objects: Path, output: Path, manifest_path: Path) -> dict:
    index = json.loads(asset_index.read_text(encoding="utf-8"))
    korean_info = index["objects"]["minecraft/lang/ko_kr.json"]
    korean_bytes = (objects / korean_info["hash"][:2] / korean_info["hash"]).read_bytes()
    if hashlib.sha1(korean_bytes).hexdigest() != korean_info["hash"]:
        raise ValueError("Korean language asset hash mismatch")
    korean = json.loads(korean_bytes)
    documents, resources, tag_resources = [], [], []
    with zipfile.ZipFile(game_jar) as archive:
        if json.loads(archive.read("version.json"))["id"] != VERSION:
            raise ValueError("Game version mismatch; no knowledge files written")
        english = json.loads(archive.read("assets/minecraft/lang/en_us.json"))
        raw_tags = {}
        for resource in sorted(name for name in archive.namelist() if name.startswith("data/minecraft/tags/item/") and name.endswith(".json")):
            raw = archive.read(resource)
            name = "minecraft:" + resource.removeprefix("data/minecraft/tags/item/").removesuffix(".json")
            raw_tags[name] = json.loads(raw)
            tag_resources.append({"resource": resource, "sha256": hashlib.sha256(raw).hexdigest()})
        tags = resolve_item_tags(raw_tags)
        for resource in sorted(name for name in archive.namelist() if name.startswith("data/minecraft/recipe/") and name.endswith(".json")):
            raw = archive.read(resource)
            row = recipe_document(resource, json.loads(raw), korean, english, tags)
            documents.append(row)
            resources.append({"id": row["id"], "resource": resource, "sha256": hashlib.sha256(raw).hexdigest(), "result_kind": row["result_kind"]})
    if not documents:
        raise ValueError("No recipes in the selected archive")
    output.mkdir(parents=True, exist_ok=True)
    for offset in range(0, len(documents), 100):
        (output / f"game_recipes_{offset // 100:02d}.json").write_text(json.dumps(documents[offset:offset + 100], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    manifest = {"minecraft_version": VERSION, "source": SOURCE, "source_kind": "Facts derived from exact local game resources, not wiki text",
                "game_archive_sha256": hashlib.sha256(game_jar.read_bytes()).hexdigest(), "korean_language_sha1": korean_info["hash"],
                "counts": dict(Counter(row["result_kind"] for row in documents)), "recipes": resources, "item_tags": tag_resources,
                "scope": "Recipe entries only. Dynamic algorithms, all game behavior and player crafting availability are not reconstructed. Original game archives and complete language assets are not distributed."}
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game-jar", type=Path, required=True)
    parser.add_argument("--asset-index", type=Path, required=True)
    parser.add_argument("--asset-objects", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path("knowledge"))
    parser.add_argument("--manifest", type=Path, default=Path("sources/game-recipes-1.21.10.json"))
    args = parser.parse_args()
    result = build(args.game_jar, args.asset_index, args.asset_objects, args.output, args.manifest)
    print(result["counts"])

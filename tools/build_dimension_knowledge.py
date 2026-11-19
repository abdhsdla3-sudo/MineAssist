"""Extract dimension-type and diamond harvest facts from exact Java 1.21.10 resources."""
from __future__ import annotations

import argparse
from datetime import date
import hashlib
import json
from pathlib import Path
import zipfile

VERSION = "1.21.10"
SOURCE = "https://www.minecraft.net/en-us/article/minecraft-java-edition-1-21-10"
DIMENSIONS = {"overworld": ("오버월드", ["오버월드", "지상 차원"]),
              "the_nether": ("네더", ["네더", "지옥"]), "the_end": ("엔드", ["엔드", "엔더월드"])}


def build(game_jar: Path, output: Path, manifest_path: Path) -> None:
    rows, resources = [], []
    with zipfile.ZipFile(game_jar) as archive:
        if json.loads(archive.read("version.json"))["id"] != VERSION:
            raise ValueError("Game version mismatch; no dimension facts written")
        for key, (name, aliases) in DIMENSIONS.items():
            resource = f"data/minecraft/dimension_type/{key}.json"
            raw = archive.read(resource)
            data = json.loads(raw)
            facts = {field: data[field] for field in ("bed_works", "respawn_anchor_works", "ultrawarm", "coordinate_scale")}
            sleep = "지원" if facts["bed_works"] else "지원하지 않음"
            anchor = "지원" if facts["respawn_anchor_works"] else "지원하지 않음"
            text = (f"Minecraft Java {VERSION}의 {name} 차원 유형 리소스. 침대의 수면·리스폰 기능: {sleep} "
                    f"(bed_works={str(facts['bed_works']).lower()}). 리스폰 정박기의 리스폰 기능: {anchor} "
                    f"(respawn_anchor_works={str(facts['respawn_anchor_works']).lower()}). "
                    f"coordinate_scale={facts['coordinate_scale']}, ultrawarm={str(facts['ultrawarm']).lower()}. "
                    "이 자료는 차원 유형의 선언값이며 모든 아이템 상호작용·폭발 조건·안전을 증명하지 않는다. "
                    "플레이어의 현재 차원과 질문에서 준비하려는 차원을 구분한다.")
            rows.append({"id": "game_dimension_" + key, "title": name + " 차원 유형의 침대·정박기 규칙", "edition": "java",
                         "minecraft_version": VERSION, "category": "basic", "mechanic": "dimension_" + key,
                         "source": SOURCE, "verified_on": date.today().isoformat(), "text": text,
                         "keywords": [alias + suffix for alias in aliases for suffix in (" 차원 규칙", " 리스폰 규칙")], "resource": resource})
            resources.append({"resource": resource, "sha256": hashlib.sha256(raw).hexdigest(), "facts": facts})
    output.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    manifest_path.write_text(json.dumps({"minecraft_version": VERSION, "source": SOURCE,
        "game_archive_sha256": hashlib.sha256(game_jar.read_bytes()).hexdigest(), "resources": resources,
        "scope": "Dimension-type declaration facts only; not all dimension behavior or wiki text."}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def build_mining(game_jar: Path, output: Path, manifest_path: Path) -> None:
    resources = {}
    with zipfile.ZipFile(game_jar) as archive:
        if json.loads(archive.read("version.json"))["id"] != VERSION:
            raise ValueError("Game version mismatch; no mining facts written")
        def tag(name: str, seen: set) -> set:
            if name in seen:
                raise ValueError("Cyclic block tag")
            path = "data/minecraft/tags/block/" + name + ".json"
            raw = archive.read(path)
            resources[path] = hashlib.sha256(raw).hexdigest()
            result = set()
            for value in json.loads(raw)["values"]:
                result.update(tag(value.removeprefix("#minecraft:"), seen | {name}) if value.startswith("#minecraft:") else {value})
            return result
        ore = "minecraft:diamond_ore"
        if ore not in tag("mineable/pickaxe", set()) or ore not in tag("needs_iron_tool", set()):
            raise ValueError("Unexpected diamond harvest tags")
        accepted = ["minecraft:" + material + "_pickaxe" for material in ("wooden", "stone", "copper", "gold", "iron", "diamond", "netherite")
                    if ore not in tag("incorrect_for_" + material + "_tool", set())]
    row = {"id": "game_diamond_harvest", "title": "1.21.10 다이아몬드 광석의 채굴 도구", "edition": "java", "minecraft_version": VERSION,
           "category": "basic", "mechanic": "diamond_mining", "source": SOURCE, "verified_on": date.today().isoformat(),
           "text": "Minecraft Java 1.21.10 기본 게임의 diamond_ore는 곡괭이 채굴 대상이며 needs_iron_tool에 속한다. 다이아몬드를 얻는 도구 조건은 철·다이아몬드·네더라이트 곡괭이가 충족한다. 나무·돌·구리·금 곡괭이는 이 광석의 수확 도구 조건을 충족하지 못한다. 빨리 부술 수 있는 것과 아이템을 얻는 것은 다르다. 실제 손의 도구와 내구도를 확인하며, 이 조건만으로 주변 용암·낙하·몹에 안전하다고 판정하지 않는다. 데이터 팩·다른 모드가 바꾼 도구 성능은 이 자료의 범위 밖이다.",
           "keywords": ["다이아", "다이아몬드", "다이아 캐", "다이아 캘", "다이아몬드 광석", "diamond ore"],
           "resource": "data/minecraft/tags/block/needs_iron_tool.json"}
    output.write_text(json.dumps([row], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    manifest_path.write_text(json.dumps({"minecraft_version": VERSION, "source": SOURCE,
        "game_archive_sha256": hashlib.sha256(game_jar.read_bytes()).hexdigest(), "diamondHarvestPickaxes": accepted,
        "resources": resources, "scope": "Vanilla diamond ore harvest-tool tags only, not a complete mining simulator."}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game-jar", type=Path, required=True)
    args = parser.parse_args()
    build(args.game_jar, Path("knowledge/game_dimensions.json"), Path("sources/game-dimensions-1.21.10.json"))
    build_mining(args.game_jar, Path("knowledge/game_mining.json"), Path("sources/game-mining-1.21.10.json"))

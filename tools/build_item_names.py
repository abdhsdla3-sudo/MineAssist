"""Build sources/game-item-names-ko-1.21.10.json from the official 1.21.10 Korean language asset.

Usage: py -3 -X utf8 tools/build_item_names.py <asset-index.json> <objects-dir>
The Backend's answer check uses the table to tell a real item name from an invented one
and to compare "보유한 X" claims with the player's inventory ids.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "sources/game-item-names-ko-1.21.10.json"
# Common names in Korean answers that the language file spells differently.
ALIASES = {"minecraft:potion": ["물병"], "minecraft:blaze_rod": ["블레이즈 막대"], "minecraft:iron_ingot": ["철괴"],
           "minecraft:gold_ingot": ["금괴"], "minecraft:ender_eye": ["엔더 눈"], "minecraft:flint_and_steel": ["라이터", "부싯돌"]}


def build(asset_index: Path, objects: Path) -> dict:
    info = json.loads(asset_index.read_text(encoding="utf-8"))["objects"]["minecraft/lang/ko_kr.json"]
    raw = (objects / info["hash"][:2] / info["hash"]).read_bytes()
    if hashlib.sha1(raw).hexdigest() != info["hash"]:
        raise ValueError("Korean language asset hash mismatch")
    language = json.loads(raw)
    names: dict[str, str] = {}
    for prefix in ("block.minecraft.", "item.minecraft."):  # item names win over block names
        for key, value in language.items():
            if key.startswith(prefix) and key.count(".") == 2:
                names["minecraft:" + key[len(prefix):]] = value
    return {"minecraft_version": "1.21.10", "source": "minecraft/lang/ko_kr.json", "korean_language_sha1": info["hash"],
            "names": dict(sorted(names.items())), "aliases": ALIASES}


if __name__ == "__main__":
    table = build(Path(sys.argv[1]), Path(sys.argv[2]))
    OUTPUT.write_text(json.dumps(table, ensure_ascii=False, indent=0), encoding="utf-8")
    print(OUTPUT, len(table["names"]))

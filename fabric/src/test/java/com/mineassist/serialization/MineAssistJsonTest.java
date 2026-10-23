package com.mineassist.serialization;

import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import com.mineassist.dto.AiRequestDto;
import com.mineassist.dto.BlockPositionDto;
import com.mineassist.dto.BlockStateDto;
import com.mineassist.dto.EquipmentDto;
import com.mineassist.dto.ItemStackDto;
import com.mineassist.dto.PlayerContextDto;
import com.mineassist.dto.PlayerSuppliesDto;
import com.mineassist.dto.StructureBlockDto;
import com.mineassist.dto.StructureContextDto;
import java.util.List;
import java.util.Map;

public final class MineAssistJsonTest {
	private MineAssistJsonTest() {
	}

	public static void main(String[] args) {
		ItemStackDto empty = new ItemStackDto("minecraft:air", "Air", 0, 64, 0, 0);
		PlayerContextDto player = new PlayerContextDto(
			1.5D,
			64.0D,
			-2.5D,
			"minecraft:overworld",
			20.0F,
			20.0F,
			20,
			5.0F,
			empty,
			empty,
			List.of(),
			new EquipmentDto(empty, empty, empty, empty),
			new PlayerSuppliesDto(3, 1, 16, false)
		);
		StructureBlockDto target = new StructureBlockDto(
			"TARGET",
			new BlockPositionDto(1, 64, -3),
			new BlockStateDto("minecraft:hopper", Map.of("enabled", "true", "facing", "down")),
			null
		);
		StructureContextDto structure = new StructureContextDto(target, List.of(target), 12, 3);
		String json = MineAssistJson.serialize(AiRequestDto.engineering("호퍼 상태 확인", player, structure));
		JsonObject root = JsonParser.parseString(json).getAsJsonObject();

		require(root.get("schemaVersion").getAsInt() == 3, "schemaVersion");
		require(root.getAsJsonObject("structure").get("omittedBlockCount").getAsInt() == 12, "omittedBlockCount");
		require(root.getAsJsonObject("structure").get("skippedBlockCount").getAsInt() == 3, "skippedBlockCount");
		require(root.getAsJsonObject("player").getAsJsonObject("supplies").get("torchCount").getAsInt() == 16, "supplies");
		require(root.getAsJsonObject("player")
			.getAsJsonObject("mainHand")
			.get("maxStackSize")
			.getAsInt() == 64, "maxStackSize");
		require(root.get("mode").getAsString().equals("engineering"), "mode");
		require(root.get("question").getAsString().equals("호퍼 상태 확인"), "UTF-8 question");
		require(root.getAsJsonObject("structure")
			.getAsJsonObject("target")
			.getAsJsonObject("state")
			.getAsJsonObject("properties")
			.get("enabled")
			.getAsString()
			.equals("true"), "block state property");
		require(JsonParser.parseString(MineAssistJson.serialize(AiRequestDto.basic("준비 확인", player)))
			.getAsJsonObject()
			.get("structure")
			.isJsonNull(), "basic structure null");
	}

	private static void require(boolean condition, String field) {
		if (!condition) {
			throw new AssertionError("JSON field validation failed: " + field);
		}
	}
}

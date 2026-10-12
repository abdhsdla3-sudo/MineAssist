package com.mineassist.network;

import com.mineassist.dto.AiRequestDto;
import com.mineassist.dto.EquipmentDto;
import com.mineassist.dto.ItemStackDto;
import com.mineassist.dto.PlayerContextDto;
import com.mineassist.dto.PlayerSuppliesDto;
import com.mineassist.serialization.MineAssistJson;
import java.util.List;

public final class BackendClientIntegrationTest {
	private BackendClientIntegrationTest() {
	}

	public static void main(String[] args) throws Exception {
		BackendClient client = new BackendClient(BackendClient.DEFAULT_BASE_URL);
		var health = client.health().get();
		if (!"ok".equals(health.status()) || health.apiVersion() != 1) {
			throw new AssertionError("Unexpected Backend health response: " + health);
		}

		var echo = client.echo("{\"mode\":\"test\",\"question\":\"한글 연결 확인\"}").get();
		if (!"ok".equals(echo.status())) {
			throw new AssertionError("Unexpected Backend echo response: " + echo);
		}
		ItemStackDto empty = new ItemStackDto("minecraft:air", "Air", 0, 64, 0, 0);
		PlayerContextDto player = new PlayerContextDto(0, 64, 0, "minecraft:overworld", 7, 20, 20, 5,
			empty, empty, List.of(), new EquipmentDto(empty, empty, empty, empty), new PlayerSuppliesDto(0, 0, 0, false));
		var assistant = client.assist(MineAssistJson.serialize(AiRequestDto.basic("나 지금 광질 가도 돼?", player))).get();
		if (!assistant.response().mode().equals("basic") || !assistant.response().answer().contains("7/20")) {
			throw new AssertionError("Assistant ignored observed health");
		}
	}
}

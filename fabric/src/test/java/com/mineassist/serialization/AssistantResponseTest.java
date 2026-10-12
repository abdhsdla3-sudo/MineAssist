package com.mineassist.serialization;

import com.mineassist.dto.BackendAssistantDto;
import com.mineassist.dto.BackendHealthDto;

public final class AssistantResponseTest {
	private AssistantResponseTest() {
	}

	public static void main(String[] args) {
		String health = """
			{"status":"ok","service":"mineassist-backend","version":"0.11.0","apiVersion":1,
			"llm":{"provider":"ollama","configured":true,"model":"local-model","availability":"model_loaded","loaded":true}}
			""";
		if (!Boolean.TRUE.equals(MineAssistJson.deserialize(health, BackendHealthDto.class).llm().loaded())) {
			throw new AssertionError("LLM status missing");
		}
		for (String invalid : new String[]{health.replace("model_loaded", "invented"), health.replace("\"loaded\":true", "\"loaded\":false"), health.replace("\"apiVersion\":1", "\"apiVersion\":2")}) {
			try {
				MineAssistJson.deserialize(invalid, BackendHealthDto.class);
				throw new AssertionError("Invalid health response accepted");
			} catch (RuntimeException expected) {
				// Invalid local service responses must fail safely.
			}
		}
		String valid = """
			{"status":"ok","response":{"responseVersion":1,"mode":"engineering",
			"cause":"hopper_locked","answer":"호퍼 신호를 확인하세요.",
			"targets":[{"x":1,"y":64,"z":-3}],"suggestions":["신호 점검"],
			"sources":[{"id":"hopper","title":"호퍼","source":"https://www.minecraft.net/"}],
			"llmStatus":"disabled","limitations":["스냅샷만 분석합니다."]}}
			""";
		var envelope = MineAssistJson.deserialize(valid, BackendAssistantDto.class);
		if (!envelope.response().answer().equals("호퍼 신호를 확인하세요.") || envelope.response().targets().size() != 1) {
			throw new AssertionError("Response contract or UTF-8 text changed");
		}
		for (String invalid : new String[]{
			"{\"status\":\"ok\"}",
			valid.replace("\"responseVersion\":1", "\"responseVersion\":2"),
			valid.replace("\"llmStatus\":\"disabled\"", "\"llmStatus\":\"unknown\""),
			valid.replace("\"targets\":[{\"x\":1,\"y\":64,\"z\":-3}]", "\"targets\":null"),
			valid.replace("호퍼 신호를 확인하세요.", "")
		}) {
			boolean rejected = false;
			try {
				MineAssistJson.deserialize(invalid, BackendAssistantDto.class);
			} catch (RuntimeException expected) {
				rejected = true;
			}
			if (!rejected) {
				throw new AssertionError("Invalid assistant response accepted");
			}
		}
	}
}

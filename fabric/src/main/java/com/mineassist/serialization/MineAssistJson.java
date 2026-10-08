package com.mineassist.serialization;

import com.google.gson.Gson;
import com.google.gson.GsonBuilder;
import com.mineassist.dto.AiRequestDto;

public final class MineAssistJson {
	private static final Gson GSON = new GsonBuilder()
		.disableHtmlEscaping()
		.serializeNulls()
		.create();

	private MineAssistJson() {
	}

	public static String serialize(AiRequestDto request) {
		return GSON.toJson(request);
	}

	public static <T> T deserialize(String json, Class<T> type) {
		return GSON.fromJson(json, type);
	}
}

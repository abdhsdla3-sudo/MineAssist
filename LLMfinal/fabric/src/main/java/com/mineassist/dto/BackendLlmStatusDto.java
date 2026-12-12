package com.mineassist.dto;

import java.util.Set;

public record BackendLlmStatusDto(String provider, boolean configured, String model, String availability, Boolean loaded) {
	public BackendLlmStatusDto {
		if (provider == null || availability == null
			|| !Set.of("disabled", "ollama").contains(provider)
			|| !Set.of("disabled", "unavailable", "model_missing", "model_available", "model_loaded").contains(availability)
			|| configured != provider.equals("ollama")
			|| (configured && (model == null || model.isBlank() || model.length() > 200))
			|| (availability.equals("model_loaded") && !Boolean.TRUE.equals(loaded))
			|| (provider.equals("disabled") != availability.equals("disabled"))) {
			throw new IllegalArgumentException("Invalid backend LLM status");
		}
	}
}

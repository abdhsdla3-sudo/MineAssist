package com.mineassist.dto;

import java.util.List;
import java.util.Objects;

public record AssistantResponseDto(
	int responseVersion,
	String mode,
	String cause,
	String answer,
	List<BlockPositionDto> targets,
	List<String> suggestions,
	List<KnowledgeSourceDto> sources,
	String llmStatus,
	List<String> limitations,
	BackendTimingsDto timings
) {
	public AssistantResponseDto {
		if (responseVersion != 1 || !List.of("basic", "engineering").contains(mode)
			|| !List.of("disabled", "generated", "unavailable").contains(llmStatus)) {
			throw new IllegalArgumentException("Unsupported assistant response contract");
		}
		requireText(cause, 64);
		requireText(answer, 4000);
		targets = List.copyOf(Objects.requireNonNull(targets));
		suggestions = copyTextList(suggestions, 32);
		limitations = copyTextList(limitations, 8);
		sources = List.copyOf(Objects.requireNonNull(sources));
		if (targets.size() > 64 || sources.size() > 3) {
			throw new IllegalArgumentException("Assistant response list is too large");
		}
	}

	private static List<String> copyTextList(List<String> values, int maxSize) {
		List<String> result = List.copyOf(Objects.requireNonNull(values));
		if (result.size() > maxSize) {
			throw new IllegalArgumentException("Assistant text list is too large");
		}
		result.forEach(value -> requireText(value, 500));
		return result;
	}

	static void requireText(String value, int maxLength) {
		if (value == null || value.isBlank() || value.length() > maxLength) {
			throw new IllegalArgumentException("Invalid assistant response text");
		}
	}
}

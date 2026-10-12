package com.mineassist.dto;

public record BackendAssistantDto(String status, AssistantResponseDto response) {
	public BackendAssistantDto {
		if (!"ok".equals(status) || response == null) {
			throw new IllegalArgumentException("Invalid assistant envelope");
		}
	}
}

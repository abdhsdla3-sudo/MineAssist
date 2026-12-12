package com.mineassist.dto;

public record KnowledgeSourceDto(String id, String title, String source) {
	public KnowledgeSourceDto {
		AssistantResponseDto.requireText(id, 100);
		AssistantResponseDto.requireText(title, 200);
		AssistantResponseDto.requireText(source, 500);
	}
}

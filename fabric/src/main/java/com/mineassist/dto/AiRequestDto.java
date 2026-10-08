package com.mineassist.dto;

public record AiRequestDto(
	int schemaVersion,
	String mode,
	String question,
	PlayerContextDto player,
	StructureContextDto structure
) {
	public static final int CURRENT_SCHEMA_VERSION = 1;

	public static AiRequestDto basic(String question, PlayerContextDto player) {
		return new AiRequestDto(CURRENT_SCHEMA_VERSION, "basic", question, player, null);
	}

	public static AiRequestDto engineering(
		String question,
		PlayerContextDto player,
		StructureContextDto structure
	) {
		return new AiRequestDto(CURRENT_SCHEMA_VERSION, "engineering", question, player, structure);
	}
}

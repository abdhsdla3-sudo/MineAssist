package com.mineassist.dto;

public record AiRequestDto(
	int schemaVersion,
	String mode,
	String question,
	PlayerContextDto player,
	StructureContextDto structure,
	RedstoneLessonDto redstone
) {
	public static final int CURRENT_SCHEMA_VERSION = 3;

	public static AiRequestDto basic(String question, PlayerContextDto player) {
		return new AiRequestDto(CURRENT_SCHEMA_VERSION, "basic", question, player, null, null);
	}

	public static AiRequestDto engineering(
		String question,
		PlayerContextDto player,
		StructureContextDto structure
	) {
		return new AiRequestDto(CURRENT_SCHEMA_VERSION, "engineering", question, player, structure, null);
	}

	public static AiRequestDto redstone(String question, PlayerContextDto player, StructureContextDto structure, RedstoneLessonDto lesson) {
		return new AiRequestDto(CURRENT_SCHEMA_VERSION, "engineering", question, player, structure, lesson);
	}
}

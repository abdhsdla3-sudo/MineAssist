package com.mineassist.dto;

public record StructureBlockDto(
	String role,
	BlockPositionDto position,
	BlockStateDto state,
	BlockEntityDto blockEntity
) {
}

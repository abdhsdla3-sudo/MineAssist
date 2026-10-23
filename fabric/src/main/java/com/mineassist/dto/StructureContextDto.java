package com.mineassist.dto;

import java.util.List;

public record StructureContextDto(
	StructureBlockDto target,
	List<StructureBlockDto> structureBlocks,
	int omittedBlockCount,
	int skippedBlockCount
) {
	public StructureContextDto {
		structureBlocks = List.copyOf(structureBlocks);
		if (omittedBlockCount < 0 || skippedBlockCount < 0) {
			throw new IllegalArgumentException("Structure omission counts must not be negative");
		}
	}
}

package com.mineassist.dto;

import java.util.List;

public record StructureContextDto(
	StructureBlockDto target,
	List<StructureBlockDto> structureBlocks
) {
	public StructureContextDto {
		structureBlocks = List.copyOf(structureBlocks);
	}
}

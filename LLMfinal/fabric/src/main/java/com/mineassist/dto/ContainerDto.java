package com.mineassist.dto;

import java.util.List;

public record ContainerDto(
	int size,
	List<InventorySlotDto> occupiedSlots
) {
	public ContainerDto {
		occupiedSlots = List.copyOf(occupiedSlots);
	}
}

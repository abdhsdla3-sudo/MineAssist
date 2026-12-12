package com.mineassist.dto;

public record InventorySlotDto(
	int slot,
	String section,
	ItemStackDto item
) {
}

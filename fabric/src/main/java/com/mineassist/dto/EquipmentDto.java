package com.mineassist.dto;

public record EquipmentDto(
	ItemStackDto head,
	ItemStackDto chest,
	ItemStackDto legs,
	ItemStackDto feet
) {
}

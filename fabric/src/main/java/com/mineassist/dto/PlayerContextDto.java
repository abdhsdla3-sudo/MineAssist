package com.mineassist.dto;

import java.util.List;

public record PlayerContextDto(
	double x,
	double y,
	double z,
	String dimension,
	float health,
	float maxHealth,
	int hunger,
	float saturation,
	ItemStackDto mainHand,
	ItemStackDto offHand,
	List<InventorySlotDto> inventory,
	EquipmentDto equipment,
	PlayerSuppliesDto supplies
) {
	public PlayerContextDto {
		inventory = List.copyOf(inventory);
	}
}

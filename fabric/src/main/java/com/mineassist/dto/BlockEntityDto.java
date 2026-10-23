package com.mineassist.dto;

public record BlockEntityDto(
	String type,
	ContainerDto inventory,
	Boolean inputHasSmeltingRecipe,
	Boolean inputHasCookingRecipe
) {
}

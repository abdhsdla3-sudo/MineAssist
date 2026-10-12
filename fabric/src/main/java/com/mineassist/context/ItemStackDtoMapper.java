package com.mineassist.context;

import com.mineassist.dto.ItemStackDto;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.world.item.ItemStack;

public final class ItemStackDtoMapper {
	private ItemStackDtoMapper() {
	}

	public static ItemStackDto toDto(ItemStack stack) {
		return new ItemStackDto(
			BuiltInRegistries.ITEM.getKey(stack.getItem()).toString(),
			stack.getHoverName().getString(),
			stack.getCount(),
			stack.getMaxStackSize(),
			stack.getDamageValue(),
			stack.getMaxDamage()
		);
	}
}

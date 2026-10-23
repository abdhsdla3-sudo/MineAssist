package com.mineassist.context;

import com.mineassist.dto.ItemStackDto;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.world.item.ItemStack;

public final class ItemStackDtoMapper {
	public static final int MAX_DISPLAY_NAME_CHARACTERS = 80;
	private ItemStackDtoMapper() {
	}

	public static ItemStackDto toDto(ItemStack stack) {
		String displayName = stack.getHoverName().getString();
		if (displayName.codePointCount(0, displayName.length()) > MAX_DISPLAY_NAME_CHARACTERS) {
			displayName = displayName.substring(0, displayName.offsetByCodePoints(0, MAX_DISPLAY_NAME_CHARACTERS));
		}
		return new ItemStackDto(
			BuiltInRegistries.ITEM.getKey(stack.getItem()).toString(),
			displayName,
			stack.getCount(),
			stack.getMaxStackSize(),
			stack.getDamageValue(),
			stack.getMaxDamage()
		);
	}
}

package com.mineassist.build;

import com.mineassist.ui.ItemDisplay;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.item.ItemStack;

/** Names come from native client translations, never from the model or tag aliases. */
public final class BuildText {
	private BuildText() { }

	public static Component item(String itemId, int count) {
		if (itemId == null || itemId.length() > 120 || itemId.startsWith("#") || count < 1 || count > 4096) {
			throw new IllegalArgumentException("Expected an item ID and bounded quantity");
		}
		ResourceLocation id = ResourceLocation.tryParse(itemId);
		if (id == null || !BuiltInRegistries.ITEM.containsKey(id)) {
			return Component.translatable("build.mineassist.unknown_item", Component.literal(itemId), count);
		}
		return ItemDisplay.format(new ItemStack(BuiltInRegistries.ITEM.getValue(id), count));
	}

	public static Component placement(String itemId, BlockPos relative, BlockPos absolute, String facing) {
		if (!java.util.Set.of("north", "east", "south", "west", "up", "down").contains(facing)) {
			throw new IllegalArgumentException("Invalid fixed facing");
		}
		return Component.translatable("build.mineassist.place", item(itemId, 1), relative.getX(), relative.getY(), relative.getZ(),
			absolute.getX(), absolute.getY(), absolute.getZ(), Component.translatable("build.mineassist.facing." + facing));
	}
}

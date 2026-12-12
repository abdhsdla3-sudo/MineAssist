package com.mineassist.build;

import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Set;
import net.minecraft.core.component.DataComponents;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.player.Inventory;
import net.minecraft.world.item.ItemStack;

/** Finished items only. Tags, crafting potential and container contents are not substitutions. */
public final class BuildMaterialCheck {
	private static final Set<String> ITEMS = Set.of("minecraft:chest", "minecraft:hopper", "minecraft:furnace");
	private BuildMaterialCheck() { }

	public record Material(ResourceLocation itemId, int needed, int available, int missing, int incompatible) { }

	public static Map<ResourceLocation, Material> check(ServerPlayer player, Map<ResourceLocation, Integer> required) {
		if (!player.level().getServer().isSameThread()) { throw new IllegalStateException("Materials require the server thread"); }
		if (required == null || required.isEmpty() || required.size() > 64) { throw new IllegalArgumentException("Invalid materials"); }
		Map<ResourceLocation, Material> result = new LinkedHashMap<>();
		for (var entry : required.entrySet()) {
			ResourceLocation id = entry.getKey();
			if (id == null || !ITEMS.contains(id.toString()) || !BuiltInRegistries.ITEM.containsKey(id)
				|| entry.getValue() == null || entry.getValue() < 1 || entry.getValue() > 64) {
				throw new IllegalArgumentException("Unsupported material ID or quantity");
			}
			var item = BuiltInRegistries.ITEM.getValue(id);
			ItemStack standard = new ItemStack(item);
			int available = 0;
			int incompatible = 0;
			for (int slot = 0; slot <= Inventory.INVENTORY_SIZE; slot++) {
				ItemStack stack = slot == Inventory.INVENTORY_SIZE ? player.getOffhandItem() : player.getInventory().getItem(slot);
				if (stack.isEmpty() || !stack.is(item)) { continue; }
				ItemStack comparable = stack.copy();
				comparable.remove(DataComponents.CUSTOM_NAME);
				if (ItemStack.isSameItemSameComponents(comparable, standard)) { available = Math.addExact(available, stack.getCount()); }
				else { incompatible = Math.addExact(incompatible, stack.getCount()); }
			}
			result.put(id, new Material(id, entry.getValue(), available, Math.max(0, entry.getValue() - available), incompatible));
		}
		return Map.copyOf(result);
	}
}

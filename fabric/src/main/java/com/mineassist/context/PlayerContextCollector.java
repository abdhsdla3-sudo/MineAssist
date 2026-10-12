package com.mineassist.context;

import com.mineassist.dto.EquipmentDto;
import com.mineassist.dto.InventorySlotDto;
import com.mineassist.dto.PlayerContextDto;
import com.mineassist.dto.PlayerSuppliesDto;
import java.util.ArrayList;
import java.util.List;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.core.component.DataComponents;
import net.minecraft.tags.ItemTags;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.entity.player.Inventory;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;

public final class PlayerContextCollector {
	private PlayerContextCollector() {
	}

	public static PlayerContextDto collect(ServerPlayer player) {
		Inventory inventory = player.getInventory();
		List<InventorySlotDto> occupiedSlots = new ArrayList<>();

		for (int slot = 0; slot < Inventory.INVENTORY_SIZE; slot++) {
			ItemStack stack = inventory.getItem(slot);
			if (!stack.isEmpty()) {
				occupiedSlots.add(new InventorySlotDto(
					slot,
					Inventory.isHotbarSlot(slot) ? "hotbar" : "main",
					ItemStackDtoMapper.toDto(stack)
				));
			}
		}

		EquipmentDto equipment = new EquipmentDto(
			ItemStackDtoMapper.toDto(player.getItemBySlot(EquipmentSlot.HEAD)),
			ItemStackDtoMapper.toDto(player.getItemBySlot(EquipmentSlot.CHEST)),
			ItemStackDtoMapper.toDto(player.getItemBySlot(EquipmentSlot.LEGS)),
			ItemStackDtoMapper.toDto(player.getItemBySlot(EquipmentSlot.FEET))
		);

		return new PlayerContextDto(
			player.getX(),
			player.getY(),
			player.getZ(),
			player.level().dimension().location().toString(),
			player.getHealth(),
			player.getMaxHealth(),
			player.getFoodData().getFoodLevel(),
			player.getFoodData().getSaturationLevel(),
			ItemStackDtoMapper.toDto(player.getMainHandItem()),
			ItemStackDtoMapper.toDto(player.getOffhandItem()),
			occupiedSlots,
			equipment,
			collectSupplies(inventory, player.getOffhandItem())
		);
	}

	private static PlayerSuppliesDto collectSupplies(Inventory inventory, ItemStack offHand) {
		int food = 0;
		int pickaxes = 0;
		int torches = 0;
		boolean lowDurability = false;
		// Main hand is already one of the inventory slots; only add offhand separately.
		for (int slot = 0; slot <= Inventory.INVENTORY_SIZE; slot++) {
			ItemStack stack = slot == Inventory.INVENTORY_SIZE ? offHand : inventory.getItem(slot);
			if (stack.isEmpty()) {
				continue;
			}
			if (stack.has(DataComponents.FOOD) && stack.has(DataComponents.CONSUMABLE)) {
				food = Math.addExact(food, stack.getCount());
			}
			if (stack.is(ItemTags.PICKAXES) && (!stack.isDamageableItem() || stack.getDamageValue() < stack.getMaxDamage())) {
				pickaxes = Math.addExact(pickaxes, stack.getCount());
				if (stack.isDamageableItem() && (long) (stack.getMaxDamage() - stack.getDamageValue()) * 10 <= stack.getMaxDamage()) {
					lowDurability = true;
				}
			}
			if (stack.is(Items.TORCH) || stack.is(Items.SOUL_TORCH)) {
				torches = Math.addExact(torches, stack.getCount());
			}
		}
		return new PlayerSuppliesDto(food, pickaxes, torches, lowDurability);
	}
}

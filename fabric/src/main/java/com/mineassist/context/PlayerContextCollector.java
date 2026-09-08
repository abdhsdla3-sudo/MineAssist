package com.mineassist.context;

import com.mineassist.dto.EquipmentDto;
import com.mineassist.dto.InventorySlotDto;
import com.mineassist.dto.ItemStackDto;
import com.mineassist.dto.PlayerContextDto;
import java.util.ArrayList;
import java.util.List;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.entity.player.Inventory;
import net.minecraft.world.item.ItemStack;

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
					toDto(stack)
				));
			}
		}

		EquipmentDto equipment = new EquipmentDto(
			toDto(player.getItemBySlot(EquipmentSlot.HEAD)),
			toDto(player.getItemBySlot(EquipmentSlot.CHEST)),
			toDto(player.getItemBySlot(EquipmentSlot.LEGS)),
			toDto(player.getItemBySlot(EquipmentSlot.FEET))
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
			toDto(player.getMainHandItem()),
			toDto(player.getOffhandItem()),
			occupiedSlots,
			equipment
		);
	}

	private static ItemStackDto toDto(ItemStack stack) {
		return new ItemStackDto(
			BuiltInRegistries.ITEM.getKey(stack.getItem()).toString(),
			stack.getHoverName().getString(),
			stack.getCount(),
			stack.getDamageValue(),
			stack.getMaxDamage()
		);
	}
}

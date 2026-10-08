package com.mineassist.context;

import com.mineassist.dto.EquipmentDto;
import com.mineassist.dto.InventorySlotDto;
import com.mineassist.dto.PlayerContextDto;
import java.util.ArrayList;
import java.util.List;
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
			equipment
		);
	}
}

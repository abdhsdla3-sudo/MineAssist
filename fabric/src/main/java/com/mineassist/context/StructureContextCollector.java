package com.mineassist.context;

import com.mineassist.dto.BlockEntityDto;
import com.mineassist.dto.BlockPositionDto;
import com.mineassist.dto.BlockStateDto;
import com.mineassist.dto.ContainerDto;
import com.mineassist.dto.InventorySlotDto;
import com.mineassist.dto.StructureBlockDto;
import com.mineassist.dto.StructureContextDto;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.Container;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.block.entity.AbstractFurnaceBlockEntity;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.entity.FurnaceBlockEntity;
import net.minecraft.world.level.block.entity.BlastFurnaceBlockEntity;
import net.minecraft.world.level.block.entity.SmokerBlockEntity;
import net.minecraft.world.item.crafting.RecipeType;
import net.minecraft.world.item.crafting.SingleRecipeInput;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.Property;

public final class StructureContextCollector {
	private StructureContextCollector() {
	}

	public static StructureContextDto collect(ServerLevel level, StructureScanResult scanResult) {
		BlockPos targetPosition = scanResult.targetPosition().orElseThrow();
		BlockState targetState = scanResult.targetState().orElseThrow();
		StructureBlockDto target = toDto(level, "TARGET", targetPosition, targetState);
		List<StructureBlockDto> structureBlocks = scanResult.structureBlocks().stream()
			.map(block -> toDto(level, block.type().name(), block.position(), block.state()))
			.toList();

		return new StructureContextDto(target, structureBlocks, scanResult.omittedBlocks(), scanResult.skippedBlocks());
	}

	private static StructureBlockDto toDto(
		ServerLevel level,
		String role,
		BlockPos position,
		BlockState state
	) {
		return new StructureBlockDto(
			role,
			new BlockPositionDto(position.getX(), position.getY(), position.getZ()),
			toBlockStateDto(state),
			toBlockEntityDto(level, level.getBlockEntity(position))
		);
	}

	private static BlockStateDto toBlockStateDto(BlockState state) {
		Map<String, String> properties = new TreeMap<>();
		for (Property<?> property : state.getValues().keySet()) {
			properties.put(property.getName(), propertyValueName(property, state));
		}

		return new BlockStateDto(
			BuiltInRegistries.BLOCK.getKey(state.getBlock()).toString(),
			properties
		);
	}

	private static <T extends Comparable<T>> String propertyValueName(Property<T> property, BlockState state) {
		return property.getName(state.getValue(property));
	}

	private static BlockEntityDto toBlockEntityDto(ServerLevel level, BlockEntity blockEntity) {
		if (blockEntity instanceof net.minecraft.world.level.block.entity.ComparatorBlockEntity) { return null; }
		if (blockEntity == null) {
			return null;
		}

		ContainerDto inventory = blockEntity instanceof Container container
			? toContainerDto(blockEntity, container)
			: null;
		return new BlockEntityDto(
			BuiltInRegistries.BLOCK_ENTITY_TYPE.getKey(blockEntity.getType()).toString(),
			inventory,
			blockEntity instanceof FurnaceBlockEntity furnace
				? level.recipeAccess().getRecipeFor(RecipeType.SMELTING, new SingleRecipeInput(furnace.getItem(0)), level).isPresent()
				: null,
			hasCookingRecipe(level, blockEntity)
		);
	}

	private static Boolean hasCookingRecipe(ServerLevel level, BlockEntity blockEntity) {
		if (blockEntity instanceof BlastFurnaceBlockEntity furnace) {
			return level.recipeAccess().getRecipeFor(RecipeType.BLASTING, new SingleRecipeInput(furnace.getItem(0)), level).isPresent();
		}
		if (blockEntity instanceof SmokerBlockEntity smoker) {
			return level.recipeAccess().getRecipeFor(RecipeType.SMOKING, new SingleRecipeInput(smoker.getItem(0)), level).isPresent();
		}
		return null;
	}

	private static ContainerDto toContainerDto(BlockEntity blockEntity, Container container) {
		List<InventorySlotDto> occupiedSlots = new ArrayList<>();
		for (int slot = 0; slot < container.getContainerSize(); slot++) {
			ItemStack stack = container.getItem(slot);
			if (!stack.isEmpty()) {
				occupiedSlots.add(new InventorySlotDto(
					slot,
					getSlotRole(blockEntity, slot),
					ItemStackDtoMapper.toDto(stack)
				));
			}
		}
		return new ContainerDto(container.getContainerSize(), occupiedSlots);
	}

	private static String getSlotRole(BlockEntity blockEntity, int slot) {
		if (blockEntity instanceof AbstractFurnaceBlockEntity) {
			return switch (slot) {
				case 0 -> "input";
				case 1 -> "fuel";
				case 2 -> "output";
				default -> "container";
			};
		}
		return "container";
	}
}

package com.mineassist.context;

import net.minecraft.core.BlockPos;
import net.minecraft.world.level.block.state.BlockState;

public record StructureBlockRef(
	StructureBlockType type,
	BlockPos position,
	BlockState state
) {
}

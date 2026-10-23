package com.mineassist.context;

import java.util.List;
import java.util.Optional;
import net.minecraft.core.BlockPos;
import net.minecraft.world.level.block.state.BlockState;

public record StructureScanResult(
	Optional<BlockPos> targetPosition,
	Optional<BlockState> targetState,
	List<StructureBlockRef> structureBlocks,
	int scannedBlocks,
	int skippedBlocks,
	int omittedBlocks,
	long elapsedNanos
) {
	public StructureScanResult {
		structureBlocks = List.copyOf(structureBlocks);
	}

	public static StructureScanResult miss() {
		return new StructureScanResult(Optional.empty(), Optional.empty(), List.of(), 0, 0, 0, 0);
	}
}

package com.mineassist.context;

import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import net.minecraft.core.BlockPos;
import net.minecraft.core.SectionPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.level.ClipContext;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.HitResult;
import net.minecraft.world.phys.Vec3;

public final class WorldStructureScanner {
	public static final double LOOK_DISTANCE = 8.0D;
	public static final int SCAN_RADIUS = 6;

	private WorldStructureScanner() {
	}

	public static StructureScanResult scan(ServerPlayer player) {
		Vec3 eyePosition = player.getEyePosition();
		Vec3 rayEnd = eyePosition.add(player.getViewVector(1.0F).scale(LOOK_DISTANCE));
		HitResult hitResult = player.level().clip(new ClipContext(
			eyePosition,
			rayEnd,
			ClipContext.Block.OUTLINE,
			ClipContext.Fluid.NONE,
			player
		));
		if (!(hitResult instanceof BlockHitResult blockHitResult)
			|| hitResult.getType() != HitResult.Type.BLOCK) {
			return StructureScanResult.miss();
		}

		ServerLevel level = player.level();
		BlockPos targetPosition = blockHitResult.getBlockPos().immutable();
		BlockState targetState = level.getBlockState(targetPosition);
		List<StructureBlockRef> structureBlocks = scanAround(level, targetPosition);

		return new StructureScanResult(
			Optional.of(targetPosition),
			Optional.of(targetState),
			structureBlocks
		);
	}

	private static List<StructureBlockRef> scanAround(ServerLevel level, BlockPos center) {
		BlockPos minimum = center.offset(-SCAN_RADIUS, -SCAN_RADIUS, -SCAN_RADIUS);
		BlockPos maximum = center.offset(SCAN_RADIUS, SCAN_RADIUS, SCAN_RADIUS);
		List<StructureBlockRef> results = new ArrayList<>();

		for (BlockPos position : BlockPos.betweenClosed(minimum, maximum)) {
			if (!level.isInWorldBounds(position) || !level.hasChunk(
				SectionPos.blockToSectionCoord(position.getX()),
				SectionPos.blockToSectionCoord(position.getZ())
			)) {
				continue;
			}

			BlockState state = level.getBlockState(position);
			StructureBlockType type = classify(state);
			if (type != null) {
				results.add(new StructureBlockRef(type, position.immutable(), state));
			}
		}

		return results;
	}

	private static StructureBlockType classify(BlockState state) {
		if (state.is(Blocks.HOPPER)) {
			return StructureBlockType.HOPPER;
		}
		if (state.is(Blocks.CHEST) || state.is(Blocks.TRAPPED_CHEST)) {
			return StructureBlockType.CHEST;
		}
		if (state.is(Blocks.FURNACE)) {
			return StructureBlockType.FURNACE;
		}
		return null;
	}
}

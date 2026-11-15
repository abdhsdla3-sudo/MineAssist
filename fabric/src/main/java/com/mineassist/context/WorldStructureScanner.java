package com.mineassist.context;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Optional;
import net.minecraft.core.BlockPos;
import net.minecraft.core.SectionPos;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.level.ClipContext;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.ShulkerBoxBlock;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.HitResult;
import net.minecraft.world.phys.Vec3;

public final class WorldStructureScanner {
	public static final double LOOK_DISTANCE = 8.0D;
	public static final int SCAN_RADIUS = 6;
	public static final int MAX_STRUCTURE_BLOCKS = 64;

	private WorldStructureScanner() {
	}

	public static StructureScanResult scan(ServerPlayer player) {
		long started = System.nanoTime();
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
		NearbyScan nearby = scanAround(level, targetPosition);

		return new StructureScanResult(
			Optional.of(targetPosition),
			Optional.of(targetState),
			nearby.blocks(), nearby.scanned(), nearby.skipped(), nearby.omitted(), System.nanoTime() - started
		);
	}

	private record NearbyScan(List<StructureBlockRef> blocks, int scanned, int skipped, int omitted) {
	}

	private static NearbyScan scanAround(ServerLevel level, BlockPos center) {
		BlockPos minimum = center.offset(-SCAN_RADIUS, -SCAN_RADIUS, -SCAN_RADIUS);
		BlockPos maximum = center.offset(SCAN_RADIUS, SCAN_RADIUS, SCAN_RADIUS);
		List<StructureBlockRef> results = new ArrayList<>();
		int scanned = 0;
		int skipped = 0;

		for (BlockPos position : BlockPos.betweenClosed(minimum, maximum)) {
			if (!level.isInWorldBounds(position) || !level.hasChunk(
				SectionPos.blockToSectionCoord(position.getX()),
				SectionPos.blockToSectionCoord(position.getZ())
			)) {
				skipped++;
				continue;
			}

			BlockState state = level.getBlockState(position);
			scanned++;
			StructureBlockType type = classify(state);
			if (type != null) {
				results.add(new StructureBlockRef(type, position.immutable(), state));
			}
		}

		results.sort(Comparator.comparingDouble((StructureBlockRef block) -> block.position().distSqr(center))
			.thenComparingInt(block -> block.position().getX())
			.thenComparingInt(block -> block.position().getY())
			.thenComparingInt(block -> block.position().getZ()));
		int omitted = Math.max(0, results.size() - MAX_STRUCTURE_BLOCKS);
		return new NearbyScan(List.copyOf(results.subList(0, Math.min(results.size(), MAX_STRUCTURE_BLOCKS))), scanned, skipped, omitted);
	}

	private static StructureBlockType classify(BlockState state) {
		if (state.is(Blocks.LEVER)) { return StructureBlockType.LEVER; }
		if (state.is(Blocks.REDSTONE_WIRE)) { return StructureBlockType.REDSTONE_WIRE; }
		if (state.is(Blocks.REDSTONE_TORCH) || state.is(Blocks.REDSTONE_WALL_TORCH)) { return StructureBlockType.REDSTONE_TORCH; }
		if (state.is(Blocks.REPEATER)) { return StructureBlockType.REPEATER; }
		if (state.is(Blocks.COMPARATOR)) { return StructureBlockType.COMPARATOR; }
		if (state.is(Blocks.REDSTONE_LAMP)) { return StructureBlockType.REDSTONE_LAMP; }
		if (state.is(Blocks.HOPPER)) {
			return StructureBlockType.HOPPER;
		}
		if (state.is(Blocks.CHEST) || state.is(Blocks.TRAPPED_CHEST)) {
			return StructureBlockType.CHEST;
		}
		if (state.is(Blocks.FURNACE)) {
			return StructureBlockType.FURNACE;
		}
		if (state.is(Blocks.BARREL)) {
			return StructureBlockType.BARREL;
		}
		if (state.is(Blocks.DROPPER)) {
			return StructureBlockType.DROPPER;
		}
		if (state.is(Blocks.DISPENSER)) {
			return StructureBlockType.DISPENSER;
		}
		if (state.getBlock() instanceof ShulkerBoxBlock
			&& BuiltInRegistries.BLOCK.getKey(state.getBlock()).getNamespace().equals("minecraft")) {
			return StructureBlockType.SHULKER_BOX;
		}
		if (state.is(Blocks.BLAST_FURNACE)) {
			return StructureBlockType.BLAST_FURNACE;
		}
		if (state.is(Blocks.SMOKER)) {
			return StructureBlockType.SMOKER;
		}
		return null;
	}

	public static BlockPos lookedAt(ServerPlayer player) {
		Vec3 eye = player.getEyePosition();
		var hit = player.level().clip(new ClipContext(eye, eye.add(player.getViewVector(1.0F).scale(LOOK_DISTANCE)),
			ClipContext.Block.OUTLINE, ClipContext.Fluid.NONE, player));
		if (hit.getType() != HitResult.Type.BLOCK) { throw new IllegalArgumentException("바라보는 블록이 없습니다. 8블록 이내의 대상을 바라보세요."); }
		return hit.getBlockPos().immutable();
	}

	public static StructureScanResult scanAt(ServerLevel level, BlockPos center) {
		long started = System.nanoTime();
		NearbyScan nearby = scanAround(level, center);
		return new StructureScanResult(Optional.of(center), Optional.of(level.getBlockState(center)),
			nearby.blocks(), nearby.scanned(), nearby.skipped(), nearby.omitted(), System.nanoTime() - started);
	}
}

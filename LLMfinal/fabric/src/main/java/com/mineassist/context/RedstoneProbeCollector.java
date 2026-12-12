package com.mineassist.context;

import com.mineassist.dto.BlockPositionDto;
import com.mineassist.dto.RedstoneLessonDto;
import java.util.LinkedHashSet;
import java.util.List;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.SectionPos;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.server.level.ServerLevel;

/** Read-only neighboring cells; never force-load chunks or infer missing cells as air. */
public final class RedstoneProbeCollector {
	private RedstoneProbeCollector() { }
	public static List<RedstoneLessonDto.Probe> collect(ServerLevel level, List<StructureBlockRef> blocks, BlockPos center) {
		var cells = new LinkedHashSet<BlockPos>();
		for (var block : blocks) {
			if (!java.util.Set.of("LEVER", "REDSTONE_WIRE", "REDSTONE_TORCH", "REPEATER", "COMPARATOR", "REDSTONE_LAMP").contains(block.type().name())) { continue; }
			cells.add(block.position().immutable());
			for (Direction direction : Direction.values()) {
				var adjacent = block.position().relative(direction);
				if (Math.abs(adjacent.getX() - center.getX()) <= 6 && Math.abs(adjacent.getY() - center.getY()) <= 6
					&& Math.abs(adjacent.getZ() - center.getZ()) <= 6) { cells.add(adjacent.immutable()); }
			}
		}
		return cells.stream().filter(p -> level.isInWorldBounds(p)
			&& level.hasChunk(SectionPos.blockToSectionCoord(p.getX()), SectionPos.blockToSectionCoord(p.getZ())))
			.map(p -> {
				var state = level.getBlockState(p);
				return new RedstoneLessonDto.Probe(new BlockPositionDto(p.getX(), p.getY(), p.getZ()),
					BuiltInRegistries.BLOCK.getKey(state.getBlock()).toString(), state.isRedstoneConductor(level, p), level.getBestNeighborSignal(p));
			}).toList();
	}
}

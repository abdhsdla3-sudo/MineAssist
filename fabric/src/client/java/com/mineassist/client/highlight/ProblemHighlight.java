package com.mineassist.client.highlight;

import java.util.List;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents;
import net.fabricmc.fabric.api.client.networking.v1.ClientPlayConnectionEvents;
import net.minecraft.core.BlockPos;
import net.minecraft.core.particles.DustParticleOptions;

public final class ProblemHighlight {
	private static List<BlockPos> targets = List.of();
	private static String dimension = "";
	private static long expiresAt;
	private static int ticks;

	private ProblemHighlight() {
	}

	public static void show(String targetDimension, List<BlockPos> positions) {
		targets = positions.stream().limit(8).map(BlockPos::immutable).toList();
		dimension = targetDimension;
		expiresAt = System.nanoTime() + 15_000_000_000L;
		ticks = 0;
	}

	public static void register() {
		ClientPlayConnectionEvents.DISCONNECT.register((handler, client) -> clear());
		ClientTickEvents.END_CLIENT_TICK.register(client -> {
			if (targets.isEmpty()) {
				return;
			}
			if (client.level == null || client.player == null || System.nanoTime() >= expiresAt
				|| !client.level.dimension().location().toString().equals(dimension)) {
				clear();
				return;
			}
			if (++ticks % 10 != 0 || client.options.hideGui || client.screen != null) {
				return;
			}
			var particle = new DustParticleOptions(0xFFAA33, 0.7F);
			for (BlockPos position : targets) {
				if (position.distToCenterSqr(client.player.position()) > 32 * 32
					|| !client.level.hasChunk(position.getX() >> 4, position.getZ() >> 4)
					|| client.level.getBlockState(position).isAir()) {
					continue;
				}
				// Mark the eight corners, without changing blocks or world rendering.
				for (int corner = 0; corner < 8; corner++) {
					client.level.addParticle(particle,
						position.getX() + ((corner & 1) == 0 ? -0.04 : 1.04),
						position.getY() + ((corner & 2) == 0 ? -0.04 : 1.04),
						position.getZ() + ((corner & 4) == 0 ? -0.04 : 1.04), 0, 0, 0);
				}
			}
		});
	}

	private static void clear() {
		targets = List.of();
		dimension = "";
	}
}

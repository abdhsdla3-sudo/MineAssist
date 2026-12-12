package com.mineassist.build;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.block.Rotation;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.Property;

/** Read-only, explicitly bounded placement checks. The session owner must apply revision gates. */
public final class BuildPlacementVerifier {
	private static final Set<String> BLOCKS = Set.of("minecraft:air", "minecraft:chest", "minecraft:hopper", "minecraft:furnace");
	private BuildPlacementVerifier() { }

	public record Requirement(String id, BlockPos relative, ResourceLocation blockId, Map<String, String> properties) {
		public Requirement {
			if (id == null || !id.matches("[a-z0-9][a-z0-9_.-]{0,99}") || relative == null || blockId == null
				|| Math.abs((long) relative.getX()) > 64 || Math.abs((long) relative.getY()) > 64 || Math.abs((long) relative.getZ()) > 64
				|| !BLOCKS.contains(blockId.toString()) || properties == null || properties.size() > 3) {
				throw new IllegalArgumentException("Invalid placement requirement");
			}
			relative = relative.immutable();
			properties = Map.copyOf(properties);
			Set<String> allowed = switch (blockId.toString()) {
				case "minecraft:air" -> Set.of();
				case "minecraft:chest" -> Set.of("facing", "type", "waterlogged");
				default -> Set.of("facing");
			};
			if (!allowed.containsAll(properties.keySet()) || !blockId.toString().equals("minecraft:air") && !properties.containsKey("facing")) {
				throw new IllegalArgumentException("Unsupported placement property");
			}
			if (blockId.toString().equals("minecraft:chest") && (!"single".equals(properties.get("type")) || !"false".equals(properties.get("waterlogged")))) {
				throw new IllegalArgumentException("Only single non-waterlogged chests are supported");
			}
		}
	}

	public enum Outcome { CORRECT, MISSING, BLOCKED, WRONG_BLOCK, WRONG_STATE, UNLOADED, OUT_OF_BOUNDS }
	public record Check(String id, BlockPos position, Outcome outcome, String actualBlockId, Map<String, String> expected, Map<String, String> actual, long observedAtTick) { }
	public record Snapshot(List<Check> checks, int expectedCount, boolean complete, boolean cancelled, long startedAtTick, long endedAtTick) {
		public Snapshot { checks = List.copyOf(checks); }
		public boolean passed() {
			return complete && !cancelled && checks.size() == expectedCount && checks.stream().allMatch(check -> check.outcome() == Outcome.CORRECT);
		}
	}

	public static BlockPos rotate(BlockPos local, Rotation rotation) {
		return switch (rotation) {
			case NONE -> local.immutable();
			case CLOCKWISE_90 -> new BlockPos(-local.getZ(), local.getY(), local.getX());
			case CLOCKWISE_180 -> new BlockPos(-local.getX(), local.getY(), -local.getZ());
			case COUNTERCLOCKWISE_90 -> new BlockPos(local.getZ(), local.getY(), -local.getX());
		};
	}

	public static final class Job {
		private final ServerLevel level;
		private final List<Requirement> requirements;
		private final List<BlockState> expectedStates;
		private final BlockPos anchor;
		private final Rotation rotation;
		private final List<Check> checks = new ArrayList<>();
		private final long startedAtTick;
		private int cursor;
		private volatile boolean cancelled;

		public Job(ServerLevel level, List<Requirement> requirements, BlockPos anchor, Rotation rotation) {
			if (requirements == null || requirements.isEmpty() || requirements.size() > 64 || level == null || anchor == null || rotation == null) {
				throw new IllegalArgumentException("Invalid bounded placement job");
			}
			if (!level.getServer().isSameThread()) { throw new IllegalStateException("Placement jobs require the server thread"); }
			if (requirements.stream().map(Requirement::id).distinct().count() != requirements.size()
				|| requirements.stream().map(Requirement::relative).distinct().count() != requirements.size()) {
				throw new IllegalArgumentException("Duplicate placement ID or position");
			}
			this.level = level;
			this.requirements = List.copyOf(requirements);
			this.anchor = anchor.immutable();
			this.rotation = rotation;
			this.startedAtTick = level.getGameTime();
			this.expectedStates = requirements.stream().map(requirement -> {
				if (!BuiltInRegistries.BLOCK.containsKey(requirement.blockId())) { throw new IllegalArgumentException("Unknown block ID"); }
				BlockState state = BuiltInRegistries.BLOCK.getValue(requirement.blockId()).defaultBlockState();
				for (var entry : requirement.properties().entrySet()) {
					Property<?> property = state.getBlock().getStateDefinition().getProperty(entry.getKey());
					if (property == null) { throw new IllegalArgumentException("Unknown block property"); }
					state = withValue(state, property, entry.getValue());
				}
				return state.rotate(rotation);
			}).toList();
		}

		/** Call on the owning server thread. No chunk request is made for unavailable positions. */
		public Snapshot tick() {
			if (!level.getServer().isSameThread()) { throw new IllegalStateException("World reads require the server thread"); }
			long started = System.nanoTime();
			int read = 0;
			while (!cancelled && cursor < requirements.size() && read < 128 && (read == 0 || System.nanoTime() - started < 2_000_000)) {
				Requirement requirement = requirements.get(cursor);
				BlockState expected = expectedStates.get(cursor++);
				BlockPos position = anchor.offset(rotate(requirement.relative(), rotation));
				long tick = level.getGameTime();
				Map<String, String> expectedValues = values(expected, requirement.properties().keySet());
				if (level.isOutsideBuildHeight(position) || !level.getWorldBorder().isWithinBounds(position)) {
					checks.add(new Check(requirement.id(), position, Outcome.OUT_OF_BOUNDS, null, expectedValues, Map.of(), tick));
				} else if (!level.getChunkSource().hasChunk(position.getX() >> 4, position.getZ() >> 4)) {
					checks.add(new Check(requirement.id(), position, Outcome.UNLOADED, null, expectedValues, Map.of(), tick));
				} else {
					BlockState actual = level.getBlockState(position);
					boolean same = actual.is(expected.getBlock());
					Map<String, String> actualValues = same ? values(actual, requirement.properties().keySet()) : Map.of();
					Outcome outcome = same ? (actualValues.equals(expectedValues) ? Outcome.CORRECT : Outcome.WRONG_STATE)
						: actual.isAir() ? Outcome.MISSING : expected.isAir() ? Outcome.BLOCKED : Outcome.WRONG_BLOCK;
					checks.add(new Check(requirement.id(), position, outcome, BuiltInRegistries.BLOCK.getKey(actual.getBlock()).toString(), expectedValues, actualValues, tick));
				}
				read++;
			}
			return snapshot();
		}

		public void cancel() { cancelled = true; }
		public Snapshot snapshot() { return new Snapshot(checks, requirements.size(), cursor == requirements.size(), cancelled, startedAtTick, level.getGameTime()); }
	}

	private static <T extends Comparable<T>> BlockState withValue(BlockState state, Property<T> property, String value) {
		return state.setValue(property, property.getValue(value).orElseThrow(() -> new IllegalArgumentException("Invalid block property value")));
	}

	private static Map<String, String> values(BlockState state, Set<String> names) {
		Map<String, String> result = new LinkedHashMap<>();
		for (String name : names) {
			result.put(name, value(state, state.getBlock().getStateDefinition().getProperty(name)));
		}
		return Map.copyOf(result);
	}

	private static <T extends Comparable<T>> String value(BlockState state, Property<T> property) {
		return property.getName(state.getValue(property));
	}
}

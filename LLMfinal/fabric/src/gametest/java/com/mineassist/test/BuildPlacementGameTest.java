package com.mineassist.test;

import com.mineassist.build.BuildMaterialCheck;
import com.mineassist.build.BuildPlacementVerifier;
import com.mineassist.build.BuildPlacementVerifier.Requirement;
import com.mineassist.build.BuildPlacementVerifier.Outcome;
import java.util.List;
import java.util.Map;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.component.DataComponents;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.ChestBlock;
import net.minecraft.world.level.block.HopperBlock;
import net.minecraft.world.level.block.Rotation;
import net.minecraft.world.level.block.state.properties.ChestType;

/** Disposable geometry/material fixtures, not manual construction or commissioning evidence. */
final class BuildPlacementGameTest {
	private BuildPlacementGameTest() { }

	static void run(TestSingleplayerContext singleplayer) {
		singleplayer.getServer().runOnServer(server -> {
			var level = server.overworld();
			var hopperId = ResourceLocation.parse("minecraft:hopper");
			var requirements = List.of(
				new Requirement("output", BlockPos.ZERO, hopperId, Map.of("facing", "south")),
				new Requirement("clearance", new BlockPos(0, 1, 0), ResourceLocation.parse("minecraft:air"), Map.of())
			);
			BlockPos anchor = new BlockPos(32, 4, 32);
			BlockPos explicit = BuildPlacementVerifier.rotate(new BlockPos(-3, 2, 5), Rotation.CLOCKWISE_90);
			if (!explicit.equals(new BlockPos(-5, 2, -3))) { throw new AssertionError("Clockwise local-coordinate convention changed"); }
			BlockPos roundtrip = new BlockPos(-3, 2, 5);
			for (int turn = 0; turn < 4; turn++) { roundtrip = BuildPlacementVerifier.rotate(roundtrip, Rotation.CLOCKWISE_90); }
			if (!roundtrip.equals(new BlockPos(-3, 2, 5))) { throw new AssertionError("Four rotations must restore coordinates"); }
			for (Rotation rotation : Rotation.values()) {
				var state = Blocks.HOPPER.defaultBlockState().setValue(HopperBlock.FACING, Direction.SOUTH).rotate(rotation);
				level.setBlock(anchor, state, 3);
				level.setBlock(anchor.above(), Blocks.AIR.defaultBlockState(), 3);
				var good = new BuildPlacementVerifier.Job(level, requirements, anchor, rotation);
				var result = finish(good);
				if (!result.passed() || !level.getBlockState(anchor).equals(state) || !level.getBlockState(anchor.above()).isAir()) {
					throw new AssertionError("Correct placement must pass without world changes");
				}
				level.setBlock(anchor, state.setValue(HopperBlock.FACING, Direction.DOWN), 3);
				var wrong = finish(new BuildPlacementVerifier.Job(level, requirements, anchor, rotation));
				if (wrong.passed() || wrong.checks().getFirst().outcome() != Outcome.WRONG_STATE) { throw new AssertionError("Wrong facing must be distinct from a missing block"); }
			}
			level.setBlock(anchor, Blocks.AIR.defaultBlockState(), 3);
			level.setBlock(anchor.above(), Blocks.STONE.defaultBlockState(), 3);
			var missing = finish(new BuildPlacementVerifier.Job(level, requirements, anchor, Rotation.NONE));
			if (missing.checks().getFirst().outcome() != Outcome.MISSING || missing.checks().get(1).outcome() != Outcome.BLOCKED) {
				throw new AssertionError("Missing placements and occupied clearance need separate outcomes");
			}
			BlockPos far = new BlockPos(1_000_000, 4, 1_000_000);
			if (level.getChunkSource().hasChunk(far.getX() >> 4, far.getZ() >> 4)) { throw new AssertionError("Fixture chunk should be unloaded"); }
			var unknown = finish(new BuildPlacementVerifier.Job(level, requirements, far, Rotation.NONE));
			if (unknown.passed() || unknown.checks().stream().anyMatch(check -> check.outcome() != Outcome.UNLOADED)
				|| level.getChunkSource().hasChunk(far.getX() >> 4, far.getZ() >> 4)) { throw new AssertionError("Verification must not load unavailable chunks"); }
			var outside = finish(new BuildPlacementVerifier.Job(level, requirements, new BlockPos(32, -1024, 32), Rotation.NONE));
			if (outside.checks().getFirst().outcome() != Outcome.OUT_OF_BOUNDS) { throw new AssertionError("Build-height errors must not become missing blocks"); }
			var cancelled = new BuildPlacementVerifier.Job(level, requirements, anchor, Rotation.NONE);
			cancelled.cancel();
			if (!cancelled.tick().cancelled() || !cancelled.snapshot().checks().isEmpty() || cancelled.snapshot().passed()) { throw new AssertionError("Cancelled jobs must not read or pass"); }
			try {
				new BuildPlacementVerifier.Job(level, List.of(new Requirement("bad", BlockPos.ZERO, hopperId, Map.of("facing", "up"))), anchor, Rotation.NONE);
				throw new AssertionError("Invalid native hopper property accepted");
			} catch (IllegalArgumentException expected) { }
			level.setBlock(anchor, Blocks.AIR.defaultBlockState(), 3);
			level.setBlock(anchor.above(), Blocks.AIR.defaultBlockState(), 3);
			var chestRequirements = List.of(new Requirement("chest", BlockPos.ZERO, ResourceLocation.parse("minecraft:chest"), Map.of("facing", "north", "type", "single", "waterlogged", "false")));
			level.setBlock(anchor, Blocks.CHEST.defaultBlockState().setValue(ChestBlock.TYPE, ChestType.LEFT), 2);
			if (finish(new BuildPlacementVerifier.Job(level, chestRequirements, anchor, Rotation.NONE)).checks().getFirst().outcome() != Outcome.WRONG_STATE) {
				throw new AssertionError("A merged chest must not pass a single-chest requirement");
			}
			level.setBlock(anchor, Blocks.CHEST.defaultBlockState().setValue(ChestBlock.WATERLOGGED, true), 2);
			if (finish(new BuildPlacementVerifier.Job(level, chestRequirements, anchor, Rotation.NONE)).checks().getFirst().outcome() != Outcome.WRONG_STATE) {
				throw new AssertionError("Waterlogged and dry chest requirements must remain distinct");
			}
			level.setBlock(anchor, Blocks.AIR.defaultBlockState(), 3);

			var player = server.getPlayerList().getPlayers().getFirst();
			player.getInventory().clearContent();
			var named = new ItemStack(Items.HOPPER, 2);
			named.set(DataComponents.CUSTOM_NAME, Component.literal("보유 호퍼"));
			player.getInventory().setItem(0, named);
			player.setItemSlot(EquipmentSlot.OFFHAND, new ItemStack(Items.HOPPER));
			var changed = new ItemStack(Items.HOPPER, 4);
			changed.set(DataComponents.MAX_STACK_SIZE, 16);
			player.getInventory().setItem(1, changed);
			var chestId = ResourceLocation.parse("minecraft:chest");
			player.getInventory().setItem(9, new ItemStack(Items.CHEST, 2));
			var materials = BuildMaterialCheck.check(player, Map.of(hopperId, 3, chestId, 3));
			if (materials.get(hopperId).available() != 3 || materials.get(hopperId).incompatible() != 4 || materials.get(hopperId).missing() != 0
				|| materials.get(chestId).missing() != 1 || named.getCount() != 2 || !named.has(DataComponents.CUSTOM_NAME)) {
				throw new AssertionError("Materials must count main hand once, add offhand, preserve custom names and separate component mismatches");
			}
			try {
				BuildMaterialCheck.check(player, Map.of(ResourceLocation.parse("mineassist:missing"), 1));
				throw new AssertionError("Unknown IDs must not resolve to air or tag substitutes");
			} catch (IllegalArgumentException expected) { }
			player.getInventory().clearContent();
			player.setItemSlot(EquipmentSlot.OFFHAND, ItemStack.EMPTY);
		});
	}

	private static BuildPlacementVerifier.Snapshot finish(BuildPlacementVerifier.Job job) {
		var result = job.tick();
		for (int attempt = 0; attempt < 64 && !result.complete(); attempt++) { result = job.tick(); }
		if (!result.complete()) { throw new AssertionError("Bounded fixture did not finish"); }
		return result;
	}
}

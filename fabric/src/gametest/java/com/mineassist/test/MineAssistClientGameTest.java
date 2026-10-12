package com.mineassist.test;

import com.mineassist.client.hud.AssistantHud;
import com.mineassist.context.PlayerContextCollector;
import com.mineassist.context.StructureContextCollector;
import com.mineassist.context.WorldStructureScanner;
import com.mineassist.network.AssistantDisplayPayload;
import java.lang.reflect.Field;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.minecraft.core.BlockPos;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.entity.AbstractFurnaceBlockEntity;

public final class MineAssistClientGameTest implements FabricClientGameTest {
	@Override
	public void runTest(ClientGameTestContext context) {
		try (TestSingleplayerContext singleplayer = context.worldBuilder().create()) {
			singleplayer.getServer().runOnServer(server -> {
				var player = server.getPlayerList().getPlayers().getFirst();
				player.setHealth(7);
				player.getFoodData().setFoodLevel(13);
				var snapshot = PlayerContextCollector.collect(player);
				if (snapshot.health() != 7 || snapshot.hunger() != 13) {
					throw new AssertionError("Player collector did not read server state");
				}
			});
			singleplayer.getServer().runOnServer(server -> {
				var player = server.getPlayerList().getPlayers().getFirst();
				server.getCommands().performPrefixedCommand(player.createCommandSourceStack(), "ai 나 지금 광질 가도 돼?");
			});
			context.waitFor(client -> current() != null && current().mode().equals("basic") && current().answer().contains("7/20"), 600);
			singleplayer.getClientWorld().waitForChunksRender();
			context.takeScreenshot("mineassist-basic-answer");

			BlockPos hopper = new BlockPos(0, 4, 3);
			BlockPos furnace = new BlockPos(1, 4, 3);
			singleplayer.getServer().runOnServer(server -> {
				var level = server.overworld();
				for (BlockPos position : BlockPos.betweenClosed(-2, 3, -1, 2, 3, 4)) {
					level.setBlock(position, Blocks.STONE.defaultBlockState(), 3);
				}
				level.setBlock(hopper, Blocks.HOPPER.defaultBlockState(), 3);
				level.setBlock(hopper.west(), Blocks.REDSTONE_BLOCK.defaultBlockState(), 3);
				level.setBlock(furnace, Blocks.FURNACE.defaultBlockState(), 3);
				var furnaceEntity = (AbstractFurnaceBlockEntity) level.getBlockEntity(furnace);
				furnaceEntity.setItem(0, new ItemStack(Items.COBBLESTONE));
				var player = server.getPlayerList().getPlayers().getFirst();
				server.getCommands().performPrefixedCommand(server.createCommandSourceStack(), "tp @p 0.5 4 0.5 0 22");
				var scan = WorldStructureScanner.scan(player);
				if (scan.scannedBlocks() + scan.skippedBlocks() != 2197 || scan.elapsedNanos() < 0) {
					throw new AssertionError("Scan instrumentation is inconsistent");
				}
				var structure = StructureContextCollector.collect(level, scan);
				if (!structure.target().state().blockId().equals("minecraft:hopper") || structure.structureBlocks().size() != 2) {
					throw new AssertionError("World scanner did not read placed hopper/furnace");
				}
				var furnaceSnapshot = structure.structureBlocks().stream().filter(block -> block.role().equals("FURNACE")).findFirst().orElseThrow();
				if (furnaceSnapshot.blockEntity().inventory().occupiedSlots().size() != 1) {
					throw new AssertionError("Furnace inventory snapshot is missing input");
				}
			});
			singleplayer.getServer().runOnServer(server -> {
				var player = server.getPlayerList().getPlayers().getFirst();
				server.getCommands().performPrefixedCommand(player.createCommandSourceStack(), "ai 이 공장 왜 안 돌아가?");
			});
			context.waitFor(client -> current() != null && current().mode().equals("engineering") && current().targets().contains(hopper) && current().targets().contains(furnace), 600);
			context.waitTicks(20);
			singleplayer.getClientWorld().waitForChunksRender();
			context.takeScreenshot("mineassist-engineering-answer");
		}
		context.waitFor(client -> current() == null);
	}

	private static AssistantDisplayPayload current() {
		try {
			Field field = AssistantHud.class.getDeclaredField("current");
			field.setAccessible(true);
			return (AssistantDisplayPayload) field.get(null);
		} catch (ReflectiveOperationException error) {
			throw new AssertionError("HUD state not available", error);
		}
	}
}

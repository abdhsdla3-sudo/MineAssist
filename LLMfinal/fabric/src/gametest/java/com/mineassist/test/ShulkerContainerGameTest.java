package com.mineassist.test;

import com.mineassist.context.StructureContextCollector;
import com.mineassist.context.WorldStructureScanner;
import com.mineassist.network.AssistantDisplayPayload;
import java.util.ArrayList;
import java.util.function.Supplier;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.world.Container;
import net.minecraft.world.WorldlyContainer;
import net.minecraft.world.item.DyeColor;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.ShulkerBoxBlock;

final class ShulkerContainerGameTest {
	private ShulkerContainerGameTest() {
	}

	static void run(ClientGameTestContext context, TestSingleplayerContext singleplayer, BlockPos hopper,
		BlockPos destination, Supplier<AssistantDisplayPayload> current) {
		var previous = context.computeOnClient(client -> current.get());
		singleplayer.getServer().runOnServer(server -> {
			var level = server.overworld();
			var player = server.getPlayerList().getPlayers().getFirst();
			var variants = new ArrayList<Block>();
			variants.add(Blocks.SHULKER_BOX);
			for (DyeColor color : DyeColor.values()) {
				variants.add(ShulkerBoxBlock.getBlockByColor(color));
			}
			if (variants.size() != 17) {
				throw new AssertionError("Expected undyed and sixteen dyed vanilla shulker boxes");
			}
			for (Block variant : variants) {
				((Container) level.getBlockEntity(destination)).clearContent();
				level.setBlock(destination, variant.defaultBlockState(), 3);
				var box = (WorldlyContainer) level.getBlockEntity(destination);
				if (box.canPlaceItemThroughFace(0, new ItemStack(Items.BLUE_SHULKER_BOX), Direction.UP)
					|| !box.canPlaceItemThroughFace(0, new ItemStack(Items.COBBLESTONE), Direction.UP)) {
					throw new AssertionError("Native shulker insertion must reject shulker items, not ordinary items");
				}
				for (int slot = 0; slot < box.getContainerSize(); slot++) {
					box.setItem(slot, new ItemStack(Items.COBBLESTONE, 64));
				}
				var snapshot = StructureContextCollector.collect(level, WorldStructureScanner.scan(player))
					.structureBlocks().stream().filter(block -> block.role().equals("SHULKER_BOX")).findFirst().orElseThrow();
				if (!snapshot.blockEntity().type().equals("minecraft:shulker_box")
					|| snapshot.blockEntity().inventory().size() != 27
					|| snapshot.blockEntity().inventory().occupiedSlots().size() != 27) {
					throw new AssertionError("Every shulker variant must expose the actual shared entity and 27 slots");
				}
			}
			((Container) level.getBlockEntity(hopper)).setItem(0, new ItemStack(Items.COBBLESTONE));
			server.getCommands().performPrefixedCommand(player.createCommandSourceStack(), "ai 셜커 상자가 가득 찼어");
		});
		context.waitFor(client -> current.get() != null && current.get() != previous
			&& current.get().targets().contains(destination) && current.get().answer().contains("가득 찼어요"), 600);
		context.takeScreenshot("mineassist-shulker-output-blocked");
		var fullResponse = context.computeOnClient(client -> current.get());
		singleplayer.getServer().runOnServer(server -> {
			var level = server.overworld();
			((Container) level.getBlockEntity(destination)).clearContent();
			Container source = (Container) level.getBlockEntity(hopper);
			source.clearContent();
			source.setItem(0, new ItemStack(Items.BLUE_SHULKER_BOX));
			var player = server.getPlayerList().getPlayers().getFirst();
			server.getCommands().performPrefixedCommand(player.createCommandSourceStack(), "ai 셜커 상자에 왜 안 들어가?");
		});
		context.waitFor(client -> current.get() != null && current.get() != fullResponse
			&& current.get().targets().contains(destination) && current.get().answer().contains("다른 셜커 상자 안에 들어가지 않아요"), 600);
		context.takeScreenshot("mineassist-shulker-nesting-rejected");
		var nestingResponse = context.computeOnClient(client -> current.get());
		BlockPos supply = hopper.above();
		singleplayer.getServer().runOnServer(server -> {
			var level = server.overworld();
			level.setBlock(supply, Blocks.RED_SHULKER_BOX.defaultBlockState(), 3);
			var box = (WorldlyContainer) level.getBlockEntity(supply);
			box.setItem(0, new ItemStack(Items.COBBLESTONE, 64));
			if (!box.canTakeItemThroughFace(0, box.getItem(0), Direction.DOWN)) {
				throw new AssertionError("Native shulker contents must allow downward hopper extraction");
			}
			Container source = (Container) level.getBlockEntity(hopper);
			for (int slot = 0; slot < source.getContainerSize(); slot++) {
				source.setItem(slot, new ItemStack(Items.COBBLESTONE, 64));
			}
			var player = server.getPlayerList().getPlayers().getFirst();
			server.getCommands().performPrefixedCommand(player.createCommandSourceStack(), "ai 셜커 상자에서 호퍼로 꺼내지 못해");
		});
		context.waitFor(client -> current.get() != null && current.get() != nestingResponse
			&& current.get().targets().contains(hopper) && !current.get().targets().contains(supply), 600);
		context.takeScreenshot("mineassist-shulker-pull-output-blocked");
		// Leave the pre-existing regression scenarios' barrel fixture unchanged.
		singleplayer.getServer().runOnServer(server -> {
			var level = server.overworld();
			((Container) level.getBlockEntity(supply)).clearContent();
			level.setBlock(supply, Blocks.AIR.defaultBlockState(), 3);
			((Container) level.getBlockEntity(destination)).clearContent();
			level.setBlock(destination, Blocks.BARREL.defaultBlockState(), 3);
			Container barrel = (Container) level.getBlockEntity(destination);
			for (int slot = 0; slot < barrel.getContainerSize(); slot++) {
				barrel.setItem(slot, new ItemStack(Items.COBBLESTONE, 64));
			}
			Container source = (Container) level.getBlockEntity(hopper);
			source.clearContent();
			source.setItem(0, new ItemStack(Items.COBBLESTONE));
		});
	}
}

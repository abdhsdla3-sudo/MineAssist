package com.mineassist.test;

import com.mineassist.context.StructureContextCollector;
import com.mineassist.context.WorldStructureScanner;
import com.mineassist.network.AssistantDisplayPayload;
import java.util.List;
import java.util.function.Supplier;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.minecraft.core.BlockPos;
import net.minecraft.world.Container;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.block.Blocks;

final class DispensingContainerGameTest {
	private DispensingContainerGameTest() {
	}

	static void run(ClientGameTestContext context, TestSingleplayerContext singleplayer, BlockPos hopper,
		BlockPos destination, Supplier<AssistantDisplayPayload> current) {
		BlockPos supply = hopper.above();
		for (String role : List.of("DROPPER", "DISPENSER")) {
			var previous = context.computeOnClient(client -> current.get());
			singleplayer.getServer().runOnServer(server -> {
				var level = server.overworld();
				((Container) level.getBlockEntity(destination)).clearContent();
				level.setBlock(destination, (role.equals("DROPPER") ? Blocks.DROPPER : Blocks.DISPENSER).defaultBlockState(), 3);
				Container device = (Container) level.getBlockEntity(destination);
				for (int slot = 0; slot < device.getContainerSize(); slot++) {
					device.setItem(slot, new ItemStack(Items.COBBLESTONE, 64));
				}
				Container source = (Container) level.getBlockEntity(hopper);
				source.clearContent();
				source.setItem(0, new ItemStack(Items.COBBLESTONE));
				var player = server.getPlayerList().getPlayers().getFirst();
				var snapshot = StructureContextCollector.collect(level, WorldStructureScanner.scan(player)).structureBlocks()
					.stream().filter(block -> block.role().equals(role)).findFirst().orElseThrow();
				if (!snapshot.blockEntity().type().equals("minecraft:" + role.toLowerCase(java.util.Locale.ROOT))
					|| snapshot.blockEntity().inventory().size() != 9
					|| snapshot.blockEntity().inventory().occupiedSlots().size() != 9) {
					throw new AssertionError("Actual dispenser/dropper entity must expose nine occupied container slots");
				}
				String question = role.equals("DROPPER") ? "ai 공급기가 가득 찼어" : "ai 발사기가 가득 찼어";
				server.getCommands().performPrefixedCommand(player.createCommandSourceStack(), question);
			});
			context.waitFor(client -> current.get() != null && current.get() != previous
				&& current.get().targets().contains(destination) && current.get().answer().contains("가득 찼습니다"), 600);
			context.takeScreenshot("mineassist-" + role.toLowerCase(java.util.Locale.ROOT) + "-full");
			var pushResponse = context.computeOnClient(client -> current.get());
			singleplayer.getServer().runOnServer(server -> {
				var level = server.overworld();
				level.setBlock(supply, (role.equals("DROPPER") ? Blocks.DROPPER : Blocks.DISPENSER).defaultBlockState(), 3);
				((Container) level.getBlockEntity(supply)).setItem(0, new ItemStack(Items.COBBLESTONE, 64));
				Container target = (Container) level.getBlockEntity(hopper);
				for (int slot = 0; slot < target.getContainerSize(); slot++) {
					target.setItem(slot, new ItemStack(Items.COBBLESTONE, 64));
				}
				var player = server.getPlayerList().getPlayers().getFirst();
				server.getCommands().performPrefixedCommand(player.createCommandSourceStack(), "ai 호퍼가 위 공급원에서 꺼내지 못해");
			});
			context.waitFor(client -> current.get() != null && current.get() != pushResponse
				&& current.get().targets().contains(hopper) && !current.get().targets().contains(supply), 600);
			context.takeScreenshot("mineassist-" + role.toLowerCase(java.util.Locale.ROOT) + "-pull");
			singleplayer.getServer().runOnServer(server -> {
				var level = server.overworld();
				((Container) level.getBlockEntity(supply)).clearContent();
				level.setBlock(supply, Blocks.AIR.defaultBlockState(), 3);
			});
		}
		// Restore the shared fixture for the later cooking/dense-structure regressions.
		singleplayer.getServer().runOnServer(server -> {
			var level = server.overworld();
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

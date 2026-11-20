package com.mineassist.test;

import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.properties.BlockStateProperties;
import net.minecraft.world.level.block.state.properties.AttachFace;

/** Physical buffer-to-NOT repair, measured by the same commands used by players. */
final class RedstoneLearningGameTest {
	private RedstoneLearningGameTest() { }
	static void run(ClientGameTestContext context) {
		try (TestSingleplayerContext singleplayer = context.worldBuilder().create()) {
			if (Boolean.getBoolean("mineassist.test.managed")) {
				context.waitFor(client -> com.mineassist.client.MineAssistClient.backendStartup().state()
					== com.mineassist.network.BackendProcessManager.State.READY_OWNED, 600);
			}
			context.runOnClient(client -> client.gui.getChat().clearMessages(true));
			singleplayer.getServer().runOnServer(server -> {
				var level = server.overworld();
				for (int x = -1; x <= 4; x++) {
					for (int z = -1; z <= 5; z++) { level.setBlock(new BlockPos(x, 3, z), Blocks.STONE.defaultBlockState(), 3); }
				}
				level.setBlock(new BlockPos(0, 4, 0), Blocks.STONE.defaultBlockState(), 3);
				level.setBlock(new BlockPos(0, 5, 0), Blocks.LEVER.defaultBlockState().setValue(BlockStateProperties.ATTACH_FACE, AttachFace.FLOOR), 3);
				level.setBlock(new BlockPos(1, 4, 0), Blocks.REDSTONE_WIRE.defaultBlockState(), 3);
				level.setBlock(new BlockPos(2, 4, 0), Blocks.REDSTONE_WIRE.defaultBlockState(), 3);
				level.setBlock(new BlockPos(3, 4, 0), Blocks.REDSTONE_LAMP.defaultBlockState(), 3);
			});
			command(singleplayer, "ai logic not");
			command(singleplayer, "tp @p 0.5 4 4.5 180 5.3");
			context.waitTicks(3);
			command(singleplayer, "ai logic a");
			command(singleplayer, "tp @p 3.5 4 4.5 180 15.65");
			context.waitTicks(3);
			command(singleplayer, "ai logic output");
			context.waitFor(client -> MineAssistClientGameTest.chatMessages(client).stream().anyMatch(message -> message.content().getString().contains("output 지정")), 200);
			sample(context, singleplayer, false);
			sample(context, singleplayer, true);
			command(singleplayer, "ai logic explain");
			context.waitFor(client -> MineAssistClientGameTest.chatMessages(client).stream().anyMatch(message -> message.content().getString().contains("목표와 출력이 다른 조합 2개")), 1800);
			context.takeScreenshot("mineassist-redstone-not-measurement");
			if (Boolean.getBoolean("mineassist.test.reasoning")) {
				context.runOnClient(client -> {
					if (MineAssistClientGameTest.chatMessages(client).stream().noneMatch(message -> message.content().getString().contains("가설 1 (미검증)"))) {
						throw new AssertionError("NOT mismatch response arrived without a generated hypothesis; screenshot preserved");
					}
				});
			}
			context.takeScreenshot("mineassist-redstone-not-mismatch");
			singleplayer.getServer().runOnServer(server -> server.overworld().setBlock(new BlockPos(1, 4, 0),
				Blocks.REDSTONE_WALL_TORCH.defaultBlockState().setValue(BlockStateProperties.HORIZONTAL_FACING, Direction.EAST), 3));
			context.waitTicks(20);
			command(singleplayer, "ai logic explain");
			context.waitFor(client -> MineAssistClientGameTest.chatMessages(client).stream().anyMatch(message -> message.content().getString().contains("입력 조합 0/2개")), 1800);
			sample(context, singleplayer, false);
			sample(context, singleplayer, true);
			command(singleplayer, "ai logic explain");
			context.waitFor(client -> MineAssistClientGameTest.chatMessages(client).stream().anyMatch(message -> message.content().getString().contains("검사한 모든 입력 조합에서 목표 출력과 일치")), 1800);
			context.takeScreenshot("mineassist-redstone-not-repaired");
			// A routed redstone concept question asked while looking at the sky, with no device nearby, must still be answered.
			context.runOnClient(client -> client.gui.getChat().clearMessages(true));
			command(singleplayer, "tp @p 40.5 4 40.5 0 -90"); // away from the lesson circuit
			context.waitTicks(3);
			command(singleplayer, "ai ask 레드스톤 틱이 뭐야?");
			context.waitFor(client -> MineAssistClientGameTest.chatMessages(client).stream()
				.anyMatch(message -> message.content().getString().contains("원리 설명으로 답합니다")), 1800);
			context.runOnClient(client -> {
				if (MineAssistClientGameTest.chatMessages(client).stream().anyMatch(message -> message.content().getString().contains("바라보는 블록이 없습니다"))) {
					throw new AssertionError("A routed concept question must not require a targeted block");
				}
			});
			context.takeScreenshot("mineassist-redstone-concept-no-target");
		}
	}

	private static void sample(ClientGameTestContext context, TestSingleplayerContext singleplayer, boolean powered) {
		singleplayer.getServer().runOnServer(server -> {
			var level = server.overworld();
			BlockPos input = new BlockPos(0, 5, 0);
			level.setBlock(input, level.getBlockState(input).setValue(BlockStateProperties.POWERED, powered), 3);
			level.updateNeighborsAt(input.below(), Blocks.LEVER);
		});
		context.waitTicks(12);
		long previous = context.computeOnClient(client -> MineAssistClientGameTest.chatMessages(client).stream()
			.filter(message -> message.content().getString().contains("측정 완료 A=")).count());
		command(singleplayer, "ai logic sample");
		context.waitFor(client -> MineAssistClientGameTest.chatMessages(client).stream()
			.filter(message -> message.content().getString().contains("측정 완료 A=")).count() > previous, 200);
	}

	private static void command(TestSingleplayerContext singleplayer, String command) {
		singleplayer.getServer().runOnServer(server -> {
			var player = server.getPlayerList().getPlayers().getFirst();
			server.getCommands().performPrefixedCommand(command.startsWith("tp ") ? server.createCommandSourceStack() : player.createCommandSourceStack(), command);
		});
	}
}

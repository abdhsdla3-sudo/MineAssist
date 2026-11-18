package com.mineassist.test;

import com.mineassist.client.hud.AssistantHud;
import com.mineassist.context.PlayerContextCollector;
import com.mineassist.context.RedstoneProbeCollector;
import com.mineassist.context.StructureContextCollector;
import com.mineassist.context.WorldStructureScanner;
import com.mineassist.dto.AiRequestDto;
import com.mineassist.dto.BlockPositionDto;
import com.mineassist.dto.RedstoneLessonDto;
import com.mineassist.network.AssistantDisplayPayload;
import com.mineassist.serialization.MineAssistJson;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.properties.AttachFace;
import net.minecraft.world.level.block.state.properties.BlockStateProperties;

/** Physical OR circuit: reversed repeater -> repair -> removed wire -> repair. */
final class RedstoneFaultGameTest {
	private static final BlockPos A = new BlockPos(0, 5, 0), B = new BlockPos(0, 5, 2), OUTPUT = new BlockPos(5, 4, 1);
	private static final BlockPos REPEATER = new BlockPos(4, 4, 1), GAP = new BlockPos(3, 4, 1);
	private RedstoneFaultGameTest() { }
	static void run(ClientGameTestContext context) {
		context.runOnClient(client -> {
			client.getWindow().setWindowed(1440, 900);
			client.options.guiScale().set(2);
			client.options.chatHeightFocused().set(1.0);
			client.options.chatWidth().set(1.0);
			client.resizeDisplay();
		});
		try (TestSingleplayerContext singleplayer = context.worldBuilder().create()) {
			if (Boolean.getBoolean("mineassist.test.managed")) {
				context.waitFor(client -> com.mineassist.client.MineAssistClient.backendStartup().state()
					== com.mineassist.network.BackendProcessManager.State.READY_OWNED, 600);
			}
			singleplayer.getServer().runOnServer(server -> {
				var level = server.overworld();
				for (BlockPos p : BlockPos.betweenClosed(-1, 3, -1, 7, 3, 7)) { level.setBlock(p, Blocks.STONE.defaultBlockState(), 3); }
				for (BlockPos p : List.of(A, B)) {
					level.setBlock(p.below(), Blocks.STONE.defaultBlockState(), 3);
					level.setBlock(p, Blocks.LEVER.defaultBlockState().setValue(BlockStateProperties.ATTACH_FACE, AttachFace.FLOOR), 3);
				}
				for (BlockPos p : List.of(new BlockPos(1, 4, 0), new BlockPos(2, 4, 0), new BlockPos(1, 4, 2), new BlockPos(2, 4, 2), new BlockPos(2, 4, 1), GAP)) {
					level.setBlock(p, Blocks.REDSTONE_WIRE.defaultBlockState(), 3);
				}
				level.setBlock(REPEATER, Blocks.REPEATER.defaultBlockState().setValue(BlockStateProperties.HORIZONTAL_FACING, Direction.EAST), 3);
				level.setBlock(OUTPUT, Blocks.REDSTONE_LAMP.defaultBlockState(), 3);
			});
			command(singleplayer, "ai logic or");
			command(singleplayer, "tp @p 0.5 4 4.5 180 5.3"); context.waitTicks(3); command(singleplayer, "ai logic a");
			command(singleplayer, "tp @p 0.5 4 6.5 180 5.3"); context.waitTicks(3); command(singleplayer, "ai logic b");
			command(singleplayer, "tp @p 5.5 4 5.5 180 15.65"); context.waitTicks(3); command(singleplayer, "ai logic output");
			measureAndExplain(context, singleplayer, "repeater-reversed", false);
			singleplayer.getServer().runOnServer(server -> server.overworld().setBlock(REPEATER,
				Blocks.REPEATER.defaultBlockState().setValue(BlockStateProperties.HORIZONTAL_FACING, Direction.WEST), 3));
			measureAndExplain(context, singleplayer, "repeater-repaired", true);
			singleplayer.getServer().runOnServer(server -> server.overworld().setBlock(GAP, Blocks.AIR.defaultBlockState(), 3));
			measureAndExplain(context, singleplayer, "wire-missing", false);
			singleplayer.getServer().runOnServer(server -> server.overworld().setBlock(GAP, Blocks.REDSTONE_WIRE.defaultBlockState(), 3));
			measureAndExplain(context, singleplayer, "wire-repaired", true);
		}
	}

	private static void measureAndExplain(ClientGameTestContext context, TestSingleplayerContext singleplayer, String name, boolean working) {
		context.runOnClient(client -> client.gui.getChat().clearMessages(true));
		List<RedstoneLessonDto.Observation> observations = new ArrayList<>();
		for (boolean a : new boolean[]{false, true}) {
			for (boolean b : new boolean[]{false, true}) {
				singleplayer.getServer().runOnServer(server -> {
					var level = server.overworld();
					level.setBlock(A, level.getBlockState(A).setValue(BlockStateProperties.POWERED, a), 3);
					level.setBlock(B, level.getBlockState(B).setValue(BlockStateProperties.POWERED, b), 3);
					level.updateNeighborsAt(A.below(), Blocks.LEVER); level.updateNeighborsAt(B.below(), Blocks.LEVER);
				});
				context.waitTicks(12);
				long before = context.computeOnClient(client -> MineAssistClientGameTest.chatMessages(client).stream().filter(m -> m.content().getString().contains("측정 완료 A=")).count());
				command(singleplayer, "ai logic sample");
				context.waitFor(client -> MineAssistClientGameTest.chatMessages(client).stream().filter(m -> m.content().getString().contains("측정 완료 A=")).count() > before, 300);
				singleplayer.getServer().runOnServer(server -> {
					boolean output = server.overworld().getBlockState(OUTPUT).getValue(BlockStateProperties.LIT);
					if (output != (working && (a || b))) { throw new AssertionError("Physical fixture output disagrees with expected OR behavior: " + name); }
					observations.add(new RedstoneLessonDto.Observation(a, b, output));
				});
			}
		}
		// Preserve real measured requests from this isolated fixture, never player worlds.
		singleplayer.getServer().runOnServer(server -> {
			var player = server.getPlayerList().getPlayers().getFirst();
			var scan = WorldStructureScanner.scanAt(server.overworld(), OUTPUT);
			var lesson = new RedstoneLessonDto("OR", position(A), position(B), position(OUTPUT), observations,
				RedstoneProbeCollector.collect(server.overworld(), scan.structureBlocks(), OUTPUT));
			var request = AiRequestDto.redstone("레드스톤 목표 OR. 관측한 진리표와 현재 부품을 근거로 동작 원리, 목표와 다른 이유, 수정 후보와 재검증 방법을 초보자에게 설명해 줘.", PlayerContextCollector.collect(player),
				StructureContextCollector.collect(server.overworld(), scan), lesson);
			write("evidence/" + name + "-request.json", MineAssistJson.serialize(request));
		});
		var previous = context.computeOnClient(client -> current());
		command(singleplayer, "ai logic explain");
		context.waitFor(client -> current() != null && current() != previous, 1800);
		var response = context.computeOnClient(client -> current());
		write("evidence/" + name + "-answer.txt", response.answer());
		context.runOnClient(client -> client.setScreen(new net.minecraft.client.gui.screens.ChatScreen("", false)));
		context.waitTicks(3); context.takeScreenshot("mineassist-" + name + "-latest");
		context.runOnClient(client -> client.gui.getChat().scrollChat(12));
		context.waitTicks(3); context.takeScreenshot("mineassist-" + name + "-earlier");
		context.runOnClient(client -> client.gui.getChat().scrollChat(12));
		context.waitTicks(3); context.takeScreenshot("mineassist-" + name + "-start");
		context.runOnClient(client -> client.setScreen(null));
		if (!response.answer().contains(working ? "검사한 모든 입력 조합에서 목표 출력과 일치" : "목표와 출력이 다른 조합 3개")) {
			throw new AssertionError("Measured truth-table assessment missing: " + name);
		}
		if (Boolean.getBoolean("mineassist.test.model") && !response.llmStatus().equals("generated")) { throw new AssertionError("Actual model plan missing: " + name); }
	}
	private static BlockPositionDto position(BlockPos p) { return new BlockPositionDto(p.getX(), p.getY(), p.getZ()); }
	private static void command(TestSingleplayerContext singleplayer, String value) {
		singleplayer.getServer().runOnServer(server -> {
			var source = value.startsWith("tp ") ? server.createCommandSourceStack() : server.getPlayerList().getPlayers().getFirst().createCommandSourceStack();
			server.getCommands().performPrefixedCommand(source, value);
		});
	}
	private static void write(String path, String value) {
		try { Path p = Path.of(path); Files.createDirectories(p.getParent()); Files.writeString(p, value, StandardCharsets.UTF_8); }
		catch (java.io.IOException failure) { throw new AssertionError("Could not save fixture evidence", failure); }
	}
	private static AssistantDisplayPayload current() {
		try { var field = AssistantHud.class.getDeclaredField("current"); field.setAccessible(true); return (AssistantDisplayPayload) field.get(null); }
		catch (ReflectiveOperationException error) { throw new AssertionError(error); }
	}
}

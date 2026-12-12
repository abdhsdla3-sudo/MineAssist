package com.mineassist.test;

import com.mineassist.client.hud.AssistantHud;
import com.mineassist.client.highlight.ProblemHighlight;
import com.mineassist.client.screen.AssistantScreen;
import com.mojang.blaze3d.platform.InputConstants;
import com.mineassist.context.PlayerContextCollector;
import com.mineassist.context.StructureContextCollector;
import com.mineassist.context.WorldStructureScanner;
import com.mineassist.context.ItemStackDtoMapper;
import com.mineassist.dto.AiRequestDto;
import com.mineassist.network.BackendClient;
import com.mineassist.serialization.MineAssistJson;
import com.mineassist.network.AssistantDisplayPayload;
import java.lang.reflect.Field;
import java.util.List;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.minecraft.core.BlockPos;
import net.minecraft.core.component.DataComponents;
import net.minecraft.network.chat.Component;
import java.nio.charset.StandardCharsets;
import net.minecraft.client.GuiMessage;
import net.minecraft.client.Minecraft;
import net.minecraft.client.KeyMapping;
import net.minecraft.client.gui.components.Button;
import net.minecraft.client.gui.components.EditBox;
import net.minecraft.client.input.KeyEvent;
import org.lwjgl.glfw.GLFW;
import net.minecraft.client.gui.components.ChatComponent;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.entity.AbstractFurnaceBlockEntity;
import net.minecraft.world.Container;
import net.minecraft.world.level.block.HopperBlock;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.level.Level;

public final class MineAssistClientGameTest implements FabricClientGameTest {
	@Override
	public void runTest(ClientGameTestContext context) {
		var reload = context.computeOnClient(client -> {
			client.options.languageCode = "ko_kr";
			client.getLanguageManager().setSelected("ko_kr");
			return client.reloadResourcePacks();
		});
		context.waitFor(client -> reload.isDone(), 600);
		reload.join();
		context.waitFor(client -> client.getOverlay() == null, 600);
		if (Boolean.getBoolean("mineassist.test.korean")) {
			KoreanUiGameTest.run(context);
			return;
		}
		if (Boolean.getBoolean("mineassist.test.model")) {
			if (Boolean.getBoolean("mineassist.test.faults")) { RedstoneLearningGameTest.run(context); RedstoneFaultGameTest.run(context); return; }
			if (Boolean.getBoolean("mineassist.test.reasoning")) { RedstoneLearningGameTest.run(context); }
			LocalModelGameTest.run(context);
			return;
		}
		if (Boolean.getBoolean("mineassist.test.offline")) {
			runOfflineTest(context);
			return;
		}
		RedstoneLearningGameTest.run(context);
		try (TestSingleplayerContext singleplayer = context.worldBuilder().create()) {
			if (Boolean.getBoolean("mineassist.test.managed")) {
				context.waitFor(client -> com.mineassist.client.MineAssistClient.backendStartup().state()
					== com.mineassist.network.BackendProcessManager.State.READY_OWNED, 600);
			}
			CommandUsabilityGameTest.run(context, singleplayer);
			BuildPlacementGameTest.run(singleplayer);
			checkBuildCatalog(context, singleplayer, true);
			singleplayer.getServer().runOnServer(server -> {
				var player = server.getPlayerList().getPlayers().getFirst();
				for (String command : List.of("ai cancel", "ai 취소할 질문", "ai cancel", "basic 취소할 직접 질문", "ai cancel", "ai cancel")) {
					server.getCommands().performPrefixedCommand(player.createCommandSourceStack(), command);
				}
			});
			context.waitFor(client -> chatMessages(client).stream().filter(message -> message.content().getString().startsWith("분석 대기를 취소했습니다")).count() == 2
				&& chatMessages(client).stream().filter(message -> message.content().getString().startsWith("취소할 분석 대기가 없습니다")).count() == 2, 600);
			context.waitTicks(10);
			context.runOnClient(client -> {
				if (current() != null || chatMessages(client).stream().anyMatch(message -> message.content().getString().contains("[MineAssist/기본] 답변"))) {
					throw new AssertionError("Cancelled questions must not deliver delayed chat or HUD answers");
				}
			});
			context.takeScreenshot("mineassist-cancelled-questions");
			context.runOnClient(client -> KeyMapping.click(InputConstants.Type.KEYSYM.getOrCreate(GLFW.GLFW_KEY_K)));
			context.waitFor(client -> client.screen instanceof AssistantScreen, 600);
			context.runOnClient(client -> {
				var screen = client.screen;
				var field = screen.children().stream().filter(EditBox.class::isInstance).map(EditBox.class::cast).findFirst().orElseThrow();
				var send = screen.children().stream().filter(Button.class::isInstance).map(Button.class::cast)
					.filter(button -> button.getMessage().getString().equals("질문 보내기")).findFirst().orElseThrow();
				if (send.active || screen.isPauseScreen()) {
					throw new AssertionError("Empty questions must not be sent and the window must not pause gameplay");
				}
				field.setValue("가".repeat(501));
				if (field.getValue().length() != 500) {
					throw new AssertionError("Question window must enforce the server's 500-character limit");
				}
				var mining = screen.children().stream().filter(Button.class::isInstance).map(Button.class::cast)
					.filter(button -> button.getMessage().getString().equals("광질 준비 질문")).findFirst().orElseThrow();
				mining.onPress(new KeyEvent(GLFW.GLFW_KEY_ENTER, 0, 0));
				screen.resize(client, 320, 240);
				for (var child : screen.children()) {
					if (child instanceof net.minecraft.client.gui.components.AbstractWidget widget
						&& (widget.getX() < 0 || widget.getY() < 0 || widget.getX() + widget.getWidth() > 320 || widget.getY() + widget.getHeight() > 240)) {
						throw new AssertionError("Question window controls must fit the minimum supported GUI size");
					}
				}
				screen.resize(client, client.getWindow().getGuiScaledWidth(), client.getWindow().getGuiScaledHeight());
				var resizedField = screen.children().stream().filter(EditBox.class::isInstance).map(EditBox.class::cast).findFirst().orElseThrow();
				if (!resizedField.getValue().equals("나 지금 광질 가도 돼?")) {
					throw new AssertionError("Window resizing must preserve the selected question");
				}
			});
			context.takeScreenshot("mineassist-question-window");
			context.runOnClient(client -> client.screen.keyPressed(new KeyEvent(GLFW.GLFW_KEY_ENTER, 0, 0)));
			context.waitFor(client -> client.screen == null && current() != null && current().mode().equals("basic"), 600);
			context.takeScreenshot("mineassist-window-answer");
			singleplayer.getServer().runOnServer(server -> {
				var player = server.getPlayerList().getPlayers().getFirst();
				server.getCommands().performPrefixedCommand(player.createCommandSourceStack(), "ai status");
			});
			context.waitFor(client -> chatMessages(client).stream().anyMatch(message -> message.content().getString().startsWith("실제 AI 모델: 미설정")), 600);
			context.runOnClient(client -> {
				if (chatMessages(client).stream().anyMatch(message -> message.content().getString().contains("check server logs"))) {
					throw new AssertionError("Model status was not encoded as a normal chat packet");
				}
			});
			context.takeScreenshot("mineassist-model-status");
			singleplayer.getServer().runOnServer(server -> {
				var player = server.getPlayerList().getPlayers().getFirst();
				server.getCommands().performPrefixedCommand(server.createCommandSourceStack(), "tp @p ~ ~ ~ 0 -90");
				server.getCommands().performPrefixedCommand(player.createCommandSourceStack(), "eng 대상 없음 확인");
				server.getCommands().performPrefixedCommand(player.createCommandSourceStack(), "eng 대상 없음 재시도");
			});
			context.waitFor(client -> chatMessages(client).stream().filter(message -> message.content().getString().startsWith("바라보는 블록이 없습니다")).count() == 2, 600);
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
			singleplayer.getServer().runOnServer(server -> {
				var player = server.getPlayerList().getPlayers().getFirst();
				player.getInventory().setItem(9, new ItemStack(Items.BREAD, 3));
				player.getInventory().setItem(10, new ItemStack(Items.TORCH, 16));
				ItemStack pickaxe = new ItemStack(Items.IRON_PICKAXE);
				pickaxe.setDamageValue(pickaxe.getMaxDamage() - 1);
				player.getInventory().setItem(0, pickaxe);
				player.setItemSlot(EquipmentSlot.OFFHAND, new ItemStack(Items.TORCH, 5));
				var supplies = PlayerContextCollector.collect(player).supplies();
				if (supplies.consumableFoodCount() != 3 || supplies.usablePickaxeCount() != 1 || supplies.torchCount() != 21 || !supplies.hasLowDurabilityPickaxe()) {
					throw new AssertionError("Supplies must use actual components/tags and not double-count the main hand");
				}
				server.getCommands().performPrefixedCommand(player.createCommandSourceStack(), "ai 나 지금 광질 가도 돼?");
			});
			context.waitFor(client -> current() != null && current().answer().contains("먹을 음식 3개") && current().answer().contains("횃불 21개"), 600);
			context.takeScreenshot("mineassist-observed-supplies");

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
				if (!Boolean.TRUE.equals(furnaceSnapshot.blockEntity().inputHasSmeltingRecipe())) {
					throw new AssertionError("Actual furnace recipe lookup must accept cobblestone");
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

			BlockPos destination = hopper.below();
			singleplayer.getServer().runOnServer(server -> {
				var level = server.overworld();
				level.setBlock(hopper.west(), Blocks.AIR.defaultBlockState(), 3);
				level.setBlock(destination, Blocks.CHEST.defaultBlockState(), 3);
				Container chest = (Container) level.getBlockEntity(destination);
				for (int slot = 0; slot < chest.getContainerSize(); slot++) {
					chest.setItem(slot, new ItemStack(Items.COBBLESTONE, 64));
				}
				((Container) level.getBlockEntity(hopper)).setItem(0, new ItemStack(Items.COBBLESTONE));
				var player = server.getPlayerList().getPlayers().getFirst();
				var structure = StructureContextCollector.collect(level, WorldStructureScanner.scan(player));
				var chestSnapshot = structure.structureBlocks().stream()
					.filter(block -> block.position().y() == destination.getY() && block.state().blockId().equals("minecraft:chest"))
					.findFirst().orElseThrow();
				if (!"single".equals(chestSnapshot.state().properties().get("type"))) {
					throw new AssertionError("Block state properties must use canonical Minecraft names");
				}
				server.getCommands().performPrefixedCommand(player.createCommandSourceStack(), "eng 호퍼가 왜 아이템을 안 옮겨?");
			});
			context.waitFor(client -> current() != null && current().targets().contains(destination) && !current().targets().contains(hopper), 600);
			context.waitTicks(20);
			context.takeScreenshot("mineassist-output-blocked");
			var chestResponse = context.computeOnClient(client -> current());
			singleplayer.getServer().runOnServer(server -> {
				var level = server.overworld();
				level.setBlock(destination, Blocks.BARREL.defaultBlockState(), 3);
				Container barrel = (Container) level.getBlockEntity(destination);
				for (int slot = 0; slot < barrel.getContainerSize(); slot++) {
					barrel.setItem(slot, new ItemStack(Items.COBBLESTONE, 64));
				}
				((Container) level.getBlockEntity(hopper)).setItem(0, new ItemStack(Items.COBBLESTONE));
				var player = server.getPlayerList().getPlayers().getFirst();
				var structure = StructureContextCollector.collect(level, WorldStructureScanner.scan(player));
				var snapshot = structure.structureBlocks().stream().filter(block -> block.role().equals("BARREL")).findFirst().orElseThrow();
				if (snapshot.blockEntity().inventory().size() != 27 || snapshot.blockEntity().inventory().occupiedSlots().size() != 27) {
					throw new AssertionError("Actual barrel inventory must contain all 27 occupied slots");
				}
				server.getCommands().performPrefixedCommand(player.createCommandSourceStack(), "ai 통으로 아이템이 안 들어가");
			});
			context.waitFor(client -> current() != null && current() != chestResponse && current().targets().contains(destination)
				&& current().answer().contains("가득 찼어요"), 600);
			context.waitTicks(20);
			context.takeScreenshot("mineassist-barrel-output-blocked");
			ShulkerContainerGameTest.run(context, singleplayer, hopper, destination, MineAssistClientGameTest::current);
			DispensingContainerGameTest.run(context, singleplayer, hopper, destination, MineAssistClientGameTest::current);

			BlockPos upper = new BlockPos(3, 5, 3);
			BlockPos lower = upper.below();
			singleplayer.getServer().runOnServer(server -> {
				var level = server.overworld();
				level.setBlock(upper, Blocks.HOPPER.defaultBlockState(), 3);
				level.setBlock(lower, Blocks.HOPPER.defaultBlockState(), 3);
				level.setBlock(upper.west(), Blocks.REDSTONE_BLOCK.defaultBlockState(), 3);
				((Container) level.getBlockEntity(upper)).setItem(0, new ItemStack(Items.COBBLESTONE, 64));
			});
			context.waitTicks(40);
			singleplayer.getServer().runOnServer(server -> {
				var level = server.overworld();
				if (level.getBlockState(upper).getValue(HopperBlock.ENABLED)
					|| !level.getBlockState(lower).getValue(HopperBlock.ENABLED)
					|| ((Container) level.getBlockEntity(lower)).getItem(0).isEmpty()) {
					throw new AssertionError("Enabled lower hopper should pull from a locked upper hopper");
				}
			});
			singleplayer.getServer().runOnServer(server -> {
				var level = server.overworld();
				((Container) level.getBlockEntity(furnace)).setItem(0, new ItemStack(Items.DIRT));
				var player = server.getPlayerList().getPlayers().getFirst();
				var structure = StructureContextCollector.collect(level, WorldStructureScanner.scan(player));
				var snapshot = structure.structureBlocks().stream().filter(block -> block.role().equals("FURNACE")).findFirst().orElseThrow();
				if (!Boolean.FALSE.equals(snapshot.blockEntity().inputHasSmeltingRecipe())) {
					throw new AssertionError("Actual furnace recipe lookup must reject dirt");
				}
				server.getCommands().performPrefixedCommand(player.createCommandSourceStack(), "eng 화로 입력이 왜 안 구워져?");
			});
			context.waitFor(client -> current() != null && current().answer().contains("구울 수 있는 제작법이 없어요") && !current().answer().contains("연료가 없어"), 600);
			context.takeScreenshot("mineassist-invalid-smelting-input");
			BlockPos blastFurnace = new BlockPos(-2, 4, 3);
			BlockPos smoker = new BlockPos(-1, 4, 3);
			var previousCookingResponse = context.computeOnClient(client -> current());
			singleplayer.getServer().runOnServer(server -> {
				var level = server.overworld();
				((Container) level.getBlockEntity(furnace)).clearContent();
				level.setBlock(blastFurnace, Blocks.BLAST_FURNACE.defaultBlockState(), 3);
				level.setBlock(smoker, Blocks.SMOKER.defaultBlockState(), 3);
				((Container) level.getBlockEntity(blastFurnace)).setItem(0, new ItemStack(Items.RAW_IRON));
				((Container) level.getBlockEntity(smoker)).setItem(0, new ItemStack(Items.PORKCHOP));
				var player = server.getPlayerList().getPlayers().getFirst();
				var structure = StructureContextCollector.collect(level, WorldStructureScanner.scan(player));
				for (String role : List.of("BLAST_FURNACE", "SMOKER")) {
					var snapshot = structure.structureBlocks().stream().filter(block -> block.role().equals(role)).findFirst().orElseThrow();
					if (!Boolean.TRUE.equals(snapshot.blockEntity().inputHasCookingRecipe()) || snapshot.blockEntity().inputHasSmeltingRecipe() != null
						|| !snapshot.blockEntity().inventory().occupiedSlots().getFirst().section().equals("input")) {
						throw new AssertionError("Cooking devices must use their own actual recipe type and input slot: " + role);
					}
				}
				server.getCommands().performPrefixedCommand(player.createCommandSourceStack(), "ai 용광로와 훈연기가 왜 안 돌아가?");
			});
			context.waitFor(client -> current() != null && current() != previousCookingResponse && current().targets().contains(blastFurnace)
				&& current().targets().contains(smoker) && current().answer().contains("연료가 없어"), 600);
			context.takeScreenshot("mineassist-cooking-no-fuel");
			var validCookingResponse = context.computeOnClient(client -> current());
			singleplayer.getServer().runOnServer(server -> {
				var level = server.overworld();
				((Container) level.getBlockEntity(blastFurnace)).setItem(0, new ItemStack(Items.COBBLESTONE));
				((Container) level.getBlockEntity(smoker)).setItem(0, new ItemStack(Items.COBBLESTONE));
				var player = server.getPlayerList().getPlayers().getFirst();
				var structure = StructureContextCollector.collect(level, WorldStructureScanner.scan(player));
				for (String role : List.of("BLAST_FURNACE", "SMOKER")) {
					var snapshot = structure.structureBlocks().stream().filter(block -> block.role().equals(role)).findFirst().orElseThrow();
					if (!Boolean.FALSE.equals(snapshot.blockEntity().inputHasCookingRecipe())) {
						throw new AssertionError("Cobblestone is valid in a furnace but not a blast furnace or smoker: " + role);
					}
				}
				server.getCommands().performPrefixedCommand(player.createCommandSourceStack(), "eng 용광로와 훈연기 입력 점검");
			});
			context.waitFor(client -> current() != null && current() != validCookingResponse && current().targets().contains(blastFurnace)
				&& current().targets().contains(smoker) && current().answer().contains("구울 수 있는 제작법이 없어요")
				&& !current().answer().contains("연료가 없어"), 600);
			context.takeScreenshot("mineassist-cooking-invalid-input");
			var previousLargeResponse = context.computeOnClient(client -> current());
			singleplayer.getServer().runOnServer(server -> {
				var level = server.overworld();
				var largeStack = new ItemStack(Items.COBBLESTONE, 64);
				largeStack.set(DataComponents.CUSTOM_NAME, Component.literal("💎".repeat(1000)));
				for (BlockPos position : BlockPos.betweenClosed(-6, 7, -3, 6, 7, 9)) {
					level.setBlock(position, Blocks.BARREL.defaultBlockState(), 3);
					Container barrel = (Container) level.getBlockEntity(position);
					for (int slot = 0; slot < barrel.getContainerSize(); slot++) {
						barrel.setItem(slot, largeStack.copy());
					}
				}
				var player = server.getPlayerList().getPlayers().getFirst();
				var scan = WorldStructureScanner.scan(player);
				if (scan.structureBlocks().size() != WorldStructureScanner.MAX_STRUCTURE_BLOCKS || scan.omittedBlocks() < 100
					|| !scan.structureBlocks().getFirst().position().equals(hopper)) {
					throw new AssertionError("Dense scans must be bounded and retain the target as the closest block");
				}
				var structure = StructureContextCollector.collect(level, scan);
				var barrel = structure.structureBlocks().stream().filter(block -> block.position().y() == 7).findFirst().orElseThrow();
				if (!barrel.blockEntity().inventory().occupiedSlots().getFirst().item().displayName().equals("💎".repeat(ItemStackDtoMapper.MAX_DISPLAY_NAME_CHARACTERS))) {
					throw new AssertionError("Long Unicode item names must be bounded without splitting surrogate pairs");
				}
				String json = MineAssistJson.serialize(AiRequestDto.engineering("대형 창고 점검", PlayerContextCollector.collect(player), structure));
				if (json.getBytes(StandardCharsets.UTF_8).length > BackendClient.MAX_REQUEST_BYTES) {
					throw new AssertionError("Bounded dense snapshots must fit the Backend UTF-8 body limit");
				}
				server.getCommands().performPrefixedCommand(player.createCommandSourceStack(), "eng 대형 창고 점검");
			});
			context.waitFor(client -> current() != null && current() != previousLargeResponse
				&& chatMessages(client).stream().anyMatch(message -> message.content().getString().contains("전체 구조 진단이 아닙니다")), 600);
			context.takeScreenshot("mineassist-bounded-dense-structure");
			singleplayer.getServer().runOnServer(server -> {
				var player = server.getPlayerList().getPlayers().getFirst();
				server.getCommands().performPrefixedCommand(player.createCommandSourceStack(), "eng 차원 전환 중 분석 결과 확인");
				server.getCommands().performPrefixedCommand(server.createCommandSourceStack(), "execute in minecraft:the_nether run tp @a 0 64 0");
			});
			context.waitFor(client -> client.level != null && client.level.dimension().equals(Level.NETHER) && client.screen == null && current() == null && markerTargetsEmpty(), 600);
			context.takeScreenshot("mineassist-dimension-cleared");
			// Let the respawn/chunk packet tail finish before disconnecting the test world.
			context.waitTicks(20);
		}
		context.waitFor(client -> current() == null);
	}

	private static void runOfflineTest(ClientGameTestContext context) {
		try (TestSingleplayerContext singleplayer = context.worldBuilder().create()) {
			CommandUsabilityGameTest.run(context, singleplayer);
			BuildPlacementGameTest.run(singleplayer);
			checkBuildCatalog(context, singleplayer, false);
			singleplayer.getServer().runOnServer(server -> {
				var player = server.getPlayerList().getPlayers().getFirst();
				server.getCommands().performPrefixedCommand(player.createCommandSourceStack(), "ai status");
				server.getCommands().performPrefixedCommand(player.createCommandSourceStack(), "basic 연결 실패 확인");
			});
			context.waitFor(client -> unavailableCount(client) >= 2, 600);
			singleplayer.getServer().runOnServer(server -> {
				var player = server.getPlayerList().getPlayers().getFirst();
				server.getCommands().performPrefixedCommand(player.createCommandSourceStack(), "ai ask help 연결 실패 후 재시도");
				server.overworld().setBlock(new BlockPos(0, 4, 3), Blocks.STONE.defaultBlockState(), 3);
			});
			context.waitFor(client -> unavailableCount(client) >= 3, 600);
			context.runOnClient(client -> {
				if (current() != null || chatMessages(client).stream().anyMatch(message -> message.content().getString().contains("이전 분석이 진행 중"))) {
					throw new AssertionError("Offline failures must not leave a HUD answer or a stuck request");
				}
			});
			singleplayer.getServer().runOnServer(server -> {
				if (!server.overworld().getBlockState(new BlockPos(0, 4, 3)).is(Blocks.STONE)) {
					throw new AssertionError("World operations should continue after Backend failures");
				}
			});
			context.takeScreenshot("mineassist-backend-offline");
		}
	}

	private static long unavailableCount(Minecraft client) {
		return chatMessages(client).stream().filter(message -> message.content().getString().startsWith("AI Backend에 연결할 수 없습니다")).count();
	}

	private static void checkBuildCatalog(ClientGameTestContext context, TestSingleplayerContext singleplayer, boolean available) {
		singleplayer.getServer().runOnServer(server -> {
			var player = server.getPlayerList().getPlayers().getFirst();
			server.getCommands().performPrefixedCommand(player.createCommandSourceStack(), "ai build list");
		});
		context.waitFor(client -> chatMessages(client).stream().anyMatch(message -> message.content().getString().startsWith(
			available ? "아직 게임 검증을 마친 설계가 없습니다" : "설계 catalog에 연결할 수 없거나")), 600);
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

	private static boolean markerTargetsEmpty() {
		try {
			Field field = ProblemHighlight.class.getDeclaredField("targets");
			field.setAccessible(true);
			return ((List<?>) field.get(null)).isEmpty();
		} catch (ReflectiveOperationException error) {
			throw new AssertionError("Problem marker state not available", error);
		}
	}

	@SuppressWarnings("unchecked")
	static List<GuiMessage> chatMessages(Minecraft client) {
		try {
			Field field = ChatComponent.class.getDeclaredField("allMessages");
			field.setAccessible(true);
			return (List<GuiMessage>) field.get(client.gui.getChat());
		} catch (ReflectiveOperationException error) {
			throw new AssertionError("Chat history not available", error);
		}
	}
}

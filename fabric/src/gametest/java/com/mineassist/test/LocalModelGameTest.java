package com.mineassist.test;

import com.mineassist.client.hud.AssistantHud;
import com.mineassist.network.AssistantDisplayPayload;
import com.mineassist.network.BackendClient;
import java.lang.reflect.Field;
import java.util.List;
import java.util.concurrent.TimeUnit;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.minecraft.core.BlockPos;
import net.minecraft.world.Container;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.block.Blocks;

/** Opt-in test against an installed local model, never a download or cloud request. */
public final class LocalModelGameTest {
	private LocalModelGameTest() {
	}

	public static void run(ClientGameTestContext context) {
		try (TestSingleplayerContext singleplayer = context.worldBuilder().create()) {
			if (Boolean.getBoolean("mineassist.test.managed")) {
				context.waitFor(client -> com.mineassist.client.MineAssistClient.backendStartup().state()
					== com.mineassist.network.BackendProcessManager.State.READY_OWNED, 600);
			}
			try {
				var health = BackendClient.getInstance().health().get(5, TimeUnit.SECONDS);
				if (health.llm() == null || !List.of("model_available", "model_loaded").contains(health.llm().availability())) {
					throw new AssertionError("Start the selected-model Backend and install its local model before opting into this test");
				}
			} catch (Exception failure) {
				throw new AssertionError("Local-model test requires a reachable Backend", failure);
			}
			singleplayer.getServer().runOnServer(server -> {
				var player = server.getPlayerList().getPlayers().getFirst();
				server.getCommands().performPrefixedCommand(player.createCommandSourceStack(), "ai logic goal 두 레버 중 하나 이상이 켜지면 램프가 켜지고 둘 다 꺼지면 꺼지게 하고 싶어");
			});
			context.waitFor(client -> MineAssistClientGameTest.chatMessages(client).stream()
				.anyMatch(message -> message.content().getString().contains("[OR 목표로 시작]")), 1800);
			context.takeScreenshot("mineassist-llm-goal-interpretation");
			singleplayer.getServer().runOnServer(server -> {
				var player = server.getPlayerList().getPlayers().getFirst();
				player.setHealth(7);
				player.getFoodData().setFoodLevel(13);
				player.getInventory().setItem(0, new ItemStack(Items.IRON_PICKAXE));
				player.getInventory().setItem(9, new ItemStack(Items.BREAD, 3));
				player.getInventory().setItem(10, new ItemStack(Items.TORCH, 16));
				server.getCommands().performPrefixedCommand(player.createCommandSourceStack(), "ai 나 지금 광질 가도 돼?");
			});
			context.waitFor(client -> current() != null, 1800);
			context.runOnClient(client -> {
				requireGenerated(current(), "basic");
				if (!current().answer().startsWith("확인: 현재 체력 7/20") || !current().answer().split("\n", 2)[0].contains("체력이 절반 이하")) {
					throw new AssertionError("The observed low-health warning must precede model wording");
				}
			});
			context.takeScreenshot("mineassist-local-model-basic");
			var previous = context.computeOnClient(client -> current());
			BlockPos hopper = new BlockPos(0, 4, 3);
			singleplayer.getServer().runOnServer(server -> {
				var level = server.overworld();
				for (BlockPos position : BlockPos.betweenClosed(-2, 3, -1, 2, 3, 4)) {
					level.setBlock(position, Blocks.STONE.defaultBlockState(), 3);
				}
				level.setBlock(hopper, Blocks.HOPPER.defaultBlockState(), 3);
				level.setBlock(hopper.west(), Blocks.REDSTONE_BLOCK.defaultBlockState(), 3);
				server.getCommands().performPrefixedCommand(server.createCommandSourceStack(), "tp @p 0.5 4 0.5 0 22");
				var player = server.getPlayerList().getPlayers().getFirst();
				server.getCommands().performPrefixedCommand(player.createCommandSourceStack(), "ai 이 호퍼가 왜 안 돌아가?");
			});
			context.waitFor(client -> current() != null && current() != previous, 1800);
			context.runOnClient(client -> {
				requireGenerated(current(), "engineering");
				if (!current().answer().startsWith("확인: 레드스톤 신호를 받는 잠긴 호퍼를 발견했습니다.")) {
					throw new AssertionError("Confirmed diagnosis must precede the model explanation");
				}
				if (!current().targets().equals(List.of(hopper))) {
					throw new AssertionError("Real model explanations must retain only the rule-grounded target");
				}
			});
			context.takeScreenshot("mineassist-local-model-engineering");
			var lockedResponse = context.computeOnClient(client -> current());
			BlockPos box = hopper.below();
			singleplayer.getServer().runOnServer(server -> {
				var level = server.overworld();
				level.setBlock(hopper.west(), Blocks.AIR.defaultBlockState(), 3);
				level.setBlock(box, Blocks.BLUE_SHULKER_BOX.defaultBlockState(), 3);
				((Container) level.getBlockEntity(hopper)).setItem(0, new ItemStack(Items.RED_SHULKER_BOX));
				var player = server.getPlayerList().getPlayers().getFirst();
				server.getCommands().performPrefixedCommand(player.createCommandSourceStack(), "ai 셜커 상자에 왜 안 들어가?");
			});
			context.waitFor(client -> current() != null && current() != lockedResponse, 1800);
			context.runOnClient(client -> {
				requireGenerated(current(), "engineering");
				if (!current().targets().equals(List.of(box)) || !current().answer().startsWith("확인: 셜커 상자 안에 다른 셜커 상자")) {
					throw new AssertionError("Real model must retain the shulker nesting diagnosis and target");
				}
			});
			context.takeScreenshot("mineassist-local-model-shulker");
		}
		context.waitFor(client -> current() == null);
	}

	private static void requireGenerated(AssistantDisplayPayload result, String mode) {
		if (!result.mode().equals(mode) || !result.llmStatus().equals("generated") || result.answer().isBlank()) {
			throw new AssertionError("Expected an actual local-model explanation, not fallback: " + result.llmStatus());
		}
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

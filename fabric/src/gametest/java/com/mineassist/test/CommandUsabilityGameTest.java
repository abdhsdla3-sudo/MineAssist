package com.mineassist.test;

import com.mineassist.ui.ItemDisplay;
import com.mineassist.build.BuildText;
import java.util.List;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.minecraft.client.Minecraft;
import net.minecraft.core.component.DataComponents;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;

/** Native command, packet and translation checks; also runs with the Backend offline. */
final class CommandUsabilityGameTest {
	private CommandUsabilityGameTest() {
	}

	static void run(ClientGameTestContext context, TestSingleplayerContext singleplayer) {
		context.runOnClient(client -> client.gui.getChat().clearMessages(true));
		singleplayer.getServer().runOnServer(server -> {
			var player = server.getPlayerList().getPlayers().getFirst();
			player.getInventory().clearContent();
			var named = new ItemStack(Items.TORCH, 3);
			named.set(DataComponents.CUSTOM_NAME, Component.literal("나의 횃불"));
			player.getInventory().setItem(0, named);
			for (int slot = 1; slot < 9; slot++) {
				player.getInventory().setItem(slot, new ItemStack(Items.TORCH, slot + 1));
			}
			player.setItemSlot(EquipmentSlot.OFFHAND, new ItemStack(Items.BREAD, 2));
			for (String command : List.of("ai help", "ai help dev", "ai context", "ai context inventory", "ai context inventory 2", "ai context inventory 3", "ai help invalid", "ai context inventory 0")) {
				server.getCommands().performPrefixedCommand(player.createCommandSourceStack(), command);
			}
		});
		context.waitFor(client -> has(client, "슬롯 9: 횃불 ×9") && has(client, "페이지는 1~2")
			&& has(client, "나의 횃불 (횃불) ×3") && has(client, "보조손: 빵 ×2")
			&& has(client, "개발용 명령 안내"), 600);
		context.runOnClient(client -> {
			if (has(client, "정보를 선택 중") || has(client, "연결 확인 중") || has(client, "minecraft:torch")) {
				throw new AssertionError("Local help/context must not start a Backend request or display raw item IDs");
			}
			if (MineAssistClientGameTest.chatMessages(client).stream().filter(message -> message.content().getString().startsWith("슬롯 ")).count() != 9) {
				throw new AssertionError("Inventory pages must contain 8 then 1 occupied slots");
			}
			var longName = new ItemStack(Items.TORCH);
			longName.set(DataComponents.CUSTOM_NAME, Component.literal("😀".repeat(81)));
			String rendered = ItemDisplay.format(longName).getString();
			if (!rendered.equals("😀".repeat(80) + "… (횃불) ×1")) {
				throw new AssertionError("Custom names must be clipped at Unicode code point boundaries");
			}
			if (!ItemDisplay.format(ItemStack.EMPTY).getString().equals("없음")) {
				throw new AssertionError("Empty items must use a localized label");
			}
			if (!BuildText.item("minecraft:hopper", 2).getString().equals("호퍼 ×2")
				|| !BuildText.item("mineassist:missing", 1).getString().contains("알 수 없는 아이템 (mineassist:missing)")) {
				throw new AssertionError("Build names must use native translations and preserve unknown IDs");
			}
			try {
				BuildText.item("#minecraft:planks", 1);
				throw new AssertionError("Item tags must not be treated as item IDs");
			} catch (IllegalArgumentException expected) { }
			var styled = new ItemStack(Items.TORCH);
			styled.set(DataComponents.ITEM_NAME, Items.TORCH.getName().copy()
				.withStyle(style -> style.withClickEvent(new net.minecraft.network.chat.ClickEvent.RunCommand("say name-test"))));
			Component safe = ItemDisplay.format(styled);
			var activeStyle = new java.util.concurrent.atomic.AtomicBoolean();
			safe.visit((net.minecraft.network.chat.Style style, String text) -> {
				if (style.getClickEvent() != null || style.getHoverEvent() != null) { activeStyle.set(true); }
				return java.util.Optional.<Boolean>empty();
			}, net.minecraft.network.chat.Style.EMPTY);
			if (activeStyle.get() || !safe.getString().equals("횃불 ×1")) { throw new AssertionError("Item name events must be stripped while preserving native translation keys"); }
		});
		context.takeScreenshot("mineassist-local-help-context-ko");
		setLanguage(context, "en_us");
		context.runOnClient(client -> client.gui.getChat().clearMessages(true));
		singleplayer.getServer().runOnServer(server -> {
			var player = server.getPlayerList().getPlayers().getFirst();
			server.getCommands().performPrefixedCommand(player.createCommandSourceStack(), "ai context");
			server.getCommands().performPrefixedCommand(player.createCommandSourceStack(), "ai help");
		});
		context.waitFor(client -> has(client, "나의 횃불 (Torch) ×3") && has(client, "off hand: Bread ×2") && has(client, "Open the question window"), 600);
		context.runOnClient(client -> {
			if (!BuildText.item("minecraft:hopper", 2).getString().equals("Hopper ×2")) { throw new AssertionError("Language changes must not reuse a Korean literal-name cache"); }
		});
		context.takeScreenshot("mineassist-local-help-context-en");
		setLanguage(context, "ko_kr");
		singleplayer.getServer().runOnServer(server -> {
			var player = server.getPlayerList().getPlayers().getFirst();
			player.getInventory().clearContent();
			player.setItemSlot(EquipmentSlot.OFFHAND, ItemStack.EMPTY);
			server.getCommands().performPrefixedCommand(player.createCommandSourceStack(), "ai context inventory");
		});
		context.waitFor(client -> has(client, "인벤토리 1/1 페이지") && has(client, "없음"), 600);
		context.runOnClient(client -> client.gui.getChat().clearMessages(true));
	}

	private static void setLanguage(ClientGameTestContext context, String language) {
		var reload = context.computeOnClient(client -> {
			client.options.languageCode = language;
			client.getLanguageManager().setSelected(language);
			return client.reloadResourcePacks();
		});
		context.waitFor(client -> reload.isDone(), 600);
		reload.join();
		context.waitFor(client -> client.getOverlay() == null, 600);
		context.waitTicks(2);
	}

	private static boolean has(Minecraft client, String text) {
		return MineAssistClientGameTest.chatMessages(client).stream().anyMatch(message -> message.content().getString().contains(text));
	}
}

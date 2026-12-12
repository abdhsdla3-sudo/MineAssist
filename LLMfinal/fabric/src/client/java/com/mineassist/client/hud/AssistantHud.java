package com.mineassist.client.hud;

import com.mineassist.network.AssistantDisplayPayload;
import com.mineassist.client.highlight.ProblemHighlight;
import com.mineassist.ui.AssistantText;
import java.util.List;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents;
import net.fabricmc.fabric.api.client.networking.v1.ClientPlayNetworking;
import net.fabricmc.fabric.api.client.networking.v1.ClientPlayConnectionEvents;
import net.fabricmc.fabric.api.client.rendering.v1.hud.HudElementRegistry;
import net.fabricmc.fabric.api.client.rendering.v1.hud.VanillaHudElements;
import net.minecraft.client.Minecraft;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.util.FormattedCharSequence;

public final class AssistantHud {
	private static AssistantDisplayPayload current;
	private static long expiresAt;
	private static List<FormattedCharSequence> lines = List.of();
	private static int cachedWidth;
	private static boolean truncated;

	private AssistantHud() {
	}

	public static void register() {
		ClientPlayConnectionEvents.DISCONNECT.register((handler, client) -> clear());
		ClientPlayNetworking.registerGlobalReceiver(AssistantDisplayPayload.TYPE, (payload, context) -> {
			if (context.client().level == null || !context.client().level.dimension().location().toString().equals(payload.dimension())) {
				return;
			}
			current = payload;
			ProblemHighlight.show(payload.dimension(), payload.targets());
			expiresAt = System.nanoTime() + 15_000_000_000L;
			cachedWidth = 0;
		});
		ClientTickEvents.END_CLIENT_TICK.register(client -> {
			if (current != null && (client.level == null || System.nanoTime() >= expiresAt
				|| !client.level.dimension().location().toString().equals(current.dimension()))) {
				clear();
			}
		});
		HudElementRegistry.attachElementBefore(VanillaHudElements.CHAT,
			ResourceLocation.fromNamespaceAndPath("mineassist", "assistant_hud"), (graphics, deltaTracker) -> {
				Minecraft client = Minecraft.getInstance();
				if (current == null || client.level == null || client.player == null || client.screen != null) {
					return;
				}
				// Reserve the vanilla toast area on narrow game windows.
				int width = Math.min(280, graphics.guiWidth() - 184);
				if (width < 80) {
					return;
				}
				if (cachedWidth != width) {
					var wrapped = client.font.split(Component.literal(current.answer()), width);
					lines = wrapped.stream().limit(3).toList();
					truncated = wrapped.size() > 3;
					cachedWidth = width;
				}
				int height = 24 + (lines.size() + (truncated ? 1 : 0)) * (client.font.lineHeight + 2);
				graphics.fill(6, 6, width + 18, height + 6, 0xB0000000);
				graphics.enableScissor(6, 6, width + 18, height + 6);
				graphics.drawString(client.font, Component.translatable("hud.mineassist.header", AssistantText.mode(current.mode()), AssistantText.model(current.llmStatus())), 12, 12, 0xFFFFCC66);
				int y = 26;
				for (FormattedCharSequence line : lines) {
					graphics.drawString(client.font, line, 12, y, 0xFFFFFFFF);
					y += client.font.lineHeight + 2;
				}
				if (truncated) {
					graphics.drawString(client.font, Component.translatable("hud.mineassist.more"), 12, y, 0xFFBBBBBB);
				}
				graphics.disableScissor();
			});
	}

	private static void clear() {
		current = null;
		lines = List.of();
		cachedWidth = 0;
		truncated = false;
	}
}

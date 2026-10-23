package com.mineassist.client;

import com.mineassist.MineAssist;
import com.mineassist.client.hud.AssistantHud;
import com.mineassist.client.highlight.ProblemHighlight;
import com.mineassist.client.screen.AssistantScreen;
import net.fabricmc.api.ClientModInitializer;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents;
import net.fabricmc.fabric.api.client.keybinding.v1.KeyBindingHelper;
import net.minecraft.client.KeyMapping;
import net.minecraft.resources.ResourceLocation;
import org.lwjgl.glfw.GLFW;

public final class MineAssistClient implements ClientModInitializer {
	@Override
	public void onInitializeClient() {
		AssistantHud.register();
		ProblemHighlight.register();
		var category = KeyMapping.Category.register(ResourceLocation.fromNamespaceAndPath(MineAssist.MOD_ID, "controls"));
		var open = KeyBindingHelper.registerKeyBinding(new KeyMapping("key.mineassist.open", GLFW.GLFW_KEY_K, category));
		ClientTickEvents.END_CLIENT_TICK.register(client -> {
			while (open.consumeClick()) {
				if (client.player != null && client.screen == null) {
					client.setScreen(new AssistantScreen());
				}
			}
		});
		MineAssist.LOGGER.info("MineAssist client initialized");
	}
}

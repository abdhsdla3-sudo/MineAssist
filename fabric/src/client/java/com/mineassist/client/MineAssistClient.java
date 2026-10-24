package com.mineassist.client;

import com.mineassist.MineAssist;
import com.mineassist.client.hud.AssistantHud;
import com.mineassist.client.highlight.ProblemHighlight;
import com.mineassist.client.screen.AssistantScreen;
import com.mineassist.network.BackendClient;
import com.mineassist.network.BackendProcessManager;
import net.fabricmc.api.ClientModInitializer;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientLifecycleEvents;
import net.fabricmc.loader.api.FabricLoader;
import net.fabricmc.fabric.api.client.keybinding.v1.KeyBindingHelper;
import net.minecraft.client.KeyMapping;
import net.minecraft.resources.ResourceLocation;
import org.lwjgl.glfw.GLFW;

public final class MineAssistClient implements ClientModInitializer {
	private static BackendProcessManager backendStartup;

	public static BackendProcessManager backendStartup() { return backendStartup; }

	@Override
	public void onInitializeClient() {
		backendStartup = new BackendProcessManager(FabricLoader.getInstance().getGameDir(), BackendClient.getInstance());
		ClientLifecycleEvents.CLIENT_STOPPING.register(client -> backendStartup.close());
		AssistantHud.register();
		ProblemHighlight.register();
		var category = KeyMapping.Category.register(ResourceLocation.fromNamespaceAndPath(MineAssist.MOD_ID, "controls"));
		var open = KeyBindingHelper.registerKeyBinding(new KeyMapping("key.mineassist.open", GLFW.GLFW_KEY_K, category));
		ClientTickEvents.END_CLIENT_TICK.register(client -> {
			backendStartup.setSingleplayer(client.getSingleplayerServer() != null);
			while (open.consumeClick()) {
				if (client.player != null && client.screen == null) {
					client.setScreen(new AssistantScreen());
				}
			}
		});
		MineAssist.LOGGER.info("MineAssist client initialized");
	}
}

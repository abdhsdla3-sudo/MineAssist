package com.mineassist.client;

import com.mineassist.MineAssist;
import com.mineassist.client.hud.AssistantHud;
import net.fabricmc.api.ClientModInitializer;

public final class MineAssistClient implements ClientModInitializer {
	@Override
	public void onInitializeClient() {
		AssistantHud.register();
		MineAssist.LOGGER.info("MineAssist client initialized");
	}
}

package com.mineassist.client;

import com.mineassist.MineAssist;
import net.fabricmc.api.ClientModInitializer;

public final class MineAssistClient implements ClientModInitializer {
	@Override
	public void onInitializeClient() {
		MineAssist.LOGGER.info("MineAssist client initialized");
	}
}

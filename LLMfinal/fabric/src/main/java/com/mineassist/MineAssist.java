package com.mineassist;

import com.mineassist.command.MineAssistCommands;
import com.mineassist.command.BackendCommandSupport;
import com.mineassist.network.AssistantDisplayPayload;
import net.fabricmc.api.ModInitializer;
import net.fabricmc.fabric.api.networking.v1.PayloadTypeRegistry;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class MineAssist implements ModInitializer {
	public static final String MOD_ID = "mineassist";
	public static final String TARGET_MINECRAFT_VERSION = "1.21.10";
	public static final Logger LOGGER = LoggerFactory.getLogger(MOD_ID);

	@Override
	public void onInitialize() {
		PayloadTypeRegistry.playS2C().register(AssistantDisplayPayload.TYPE, AssistantDisplayPayload.CODEC);
		MineAssistCommands.register();
		BackendCommandSupport.registerLifecycleCallbacks();
		LOGGER.info("MineAssist initialized for Minecraft {}", TARGET_MINECRAFT_VERSION);
	}
}

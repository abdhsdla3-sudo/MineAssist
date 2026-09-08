package com.mineassist;

import com.mineassist.command.MineAssistCommands;
import net.fabricmc.api.ModInitializer;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class MineAssist implements ModInitializer {
	public static final String MOD_ID = "mineassist";
	public static final String TARGET_MINECRAFT_VERSION = "1.21.10";
	public static final Logger LOGGER = LoggerFactory.getLogger(MOD_ID);

	@Override
	public void onInitialize() {
		MineAssistCommands.register();
		LOGGER.info("MineAssist initialized for Minecraft {}", TARGET_MINECRAFT_VERSION);
	}
}

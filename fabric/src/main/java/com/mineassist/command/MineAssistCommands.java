package com.mineassist.command;

import com.mineassist.MineAssist;
import com.mojang.brigadier.Command;
import net.fabricmc.fabric.api.command.v2.CommandRegistrationCallback;
import net.fabricmc.loader.api.FabricLoader;
import net.minecraft.commands.Commands;
import net.minecraft.network.chat.Component;

public final class MineAssistCommands {
	private MineAssistCommands() {
	}

	public static void register() {
		CommandRegistrationCallback.EVENT.register((dispatcher, registryAccess, environment) ->
			dispatcher.register(Commands.literal("ai")
				.then(Commands.literal("status")
					.executes(context -> showStatus(context.getSource()))))
		);
	}

	private static int showStatus(net.minecraft.commands.CommandSourceStack source) {
		String modVersion = FabricLoader.getInstance()
			.getModContainer(MineAssist.MOD_ID)
			.map(container -> container.getMetadata().getVersion().getFriendlyString())
			.orElse("unknown");

		source.sendSuccess(() -> Component.translatable("command.mineassist.status.header"), false);
		source.sendSuccess(() -> Component.translatable("command.mineassist.status.mod_version", modVersion), false);
		source.sendSuccess(() -> Component.translatable(
			"command.mineassist.status.minecraft_version",
			MineAssist.TARGET_MINECRAFT_VERSION
		), false);
		source.sendSuccess(() -> Component.translatable("command.mineassist.status.backend_pending"), false);

		return Command.SINGLE_SUCCESS;
	}
}

package com.mineassist.command;

import com.mineassist.MineAssist;
import com.mineassist.network.BackendClient;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.network.chat.Component;

public final class BackendCommandSupport {
	private BackendCommandSupport() {
	}

	public static void checkHealth(CommandSourceStack source) {
		source.sendSuccess(() -> Component.translatable("command.mineassist.backend.checking"), false);
		BackendClient.getInstance().health().whenComplete((response, error) ->
			source.getServer().execute(() -> {
				if (error != null || response == null || !"ok".equals(response.status())) {
					if (error != null) {
						MineAssist.LOGGER.debug("MineAssist Backend health check failed", error);
					}
					source.sendFailure(Component.translatable("command.mineassist.backend.unavailable"));
					return;
				}
				source.sendSuccess(() -> Component.translatable(
					"command.mineassist.backend.online",
					response.version(),
					response.apiVersion()
				), false);
			})
		);
	}

	public static void sendEcho(CommandSourceStack source, String json) {
		source.sendSuccess(() -> Component.translatable("command.mineassist.backend.sending"), false);
		BackendClient.getInstance().echo(json).whenComplete((response, error) ->
			source.getServer().execute(() -> {
				if (error != null || response == null || !"ok".equals(response.status())) {
					MineAssist.LOGGER.debug("MineAssist Backend echo failed", error);
					source.sendFailure(Component.translatable("command.mineassist.backend.unavailable"));
					return;
				}
				source.sendSuccess(() -> Component.translatable("command.mineassist.backend.echo_ok"), false);
			})
		);
	}
}

package com.mineassist.command;

import com.mineassist.MineAssist;
import com.mineassist.network.BackendClient;
import com.mineassist.dto.AssistantResponseDto;
import com.mineassist.dto.BlockPositionDto;
import com.mineassist.network.AssistantDisplayPayload;
import net.fabricmc.fabric.api.networking.v1.ServerPlayNetworking;
import net.minecraft.core.BlockPos;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.network.chat.Component;
import com.mojang.brigadier.exceptions.CommandSyntaxException;
import com.mojang.brigadier.Command;

public final class BackendCommandSupport {
	private static final Set<UUID> PENDING_PLAYERS = ConcurrentHashMap.newKeySet();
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

	public static boolean beginRequest(CommandSourceStack source, String question) {
		if (question.isBlank() || question.length() > 500) {
			source.sendFailure(Component.translatable("command.mineassist.request.invalid_question"));
			return false;
		}
		if (!PENDING_PLAYERS.add(source.getPlayer().getUUID())) {
			source.sendFailure(Component.translatable("command.mineassist.request.busy"));
			return false;
		}
		return true;
	}

	public static int routeQuestion(CommandSourceStack source, String question) throws CommandSyntaxException {
		var player = source.getPlayerOrException();
		if (!beginRequest(source, question)) {
			return 0;
		}
		var dimension = player.level().dimension();
		source.sendSuccess(() -> Component.translatable("command.mineassist.request.routing"), false);
		BackendClient.getInstance().route(question).whenComplete((route, error) -> source.getServer().execute(() -> {
			if (source.getServer().getPlayerList().getPlayer(player.getUUID()) != player) {
				cancelRequest(source);
				return;
			}
			if (!player.level().dimension().equals(dimension) || error != null || route == null) {
				cancelRequest(source);
				source.sendFailure(Component.translatable(error != null || route == null ? "command.mineassist.backend.unavailable" : "command.mineassist.response.stale"));
				return;
			}
			try {
				if (route.mode().equals("engineering")) {
					EngineeringCommand.runAccepted(source, question);
				} else {
					BasicCommand.runAccepted(source, question);
				}
			} catch (CommandSyntaxException | RuntimeException failure) {
				cancelRequest(source);
				MineAssist.LOGGER.debug("MineAssist context collection failed", failure);
				source.sendFailure(Component.translatable("command.mineassist.request.collection_failed"));
			}
		}));
		return Command.SINGLE_SUCCESS;
	}

	public static void cancelRequest(CommandSourceStack source) {
		PENDING_PLAYERS.remove(source.getPlayer().getUUID());
	}

	public static void sendAssistant(CommandSourceStack source, String json, String expectedMode, Set<BlockPositionDto> allowedTargets) {
		var player = source.getPlayer();
		var dimension = player.level().dimension();
		source.sendSuccess(() -> Component.translatable("command.mineassist.backend.analyzing"), false);
		BackendClient.getInstance().assist(json).whenComplete((envelope, error) -> {
			PENDING_PLAYERS.remove(player.getUUID());
			source.getServer().execute(() -> {
				// Do not deliver a previous session's result after reconnecting.
				if (source.getServer().getPlayerList().getPlayer(player.getUUID()) != player) {
					return;
				}
				if (!player.level().dimension().equals(dimension)) {
					source.sendFailure(Component.translatable("command.mineassist.response.stale"));
					return;
				}
				if (error != null || envelope == null || !expectedMode.equals(envelope.response().mode())
					|| !allowedTargets.containsAll(envelope.response().targets())) {
					MineAssist.LOGGER.debug("MineAssist assistant request failed", error);
					source.sendFailure(Component.translatable("command.mineassist.backend.unavailable"));
					return;
				}
				showResponse(source, envelope.response());
				if (ServerPlayNetworking.canSend(player, AssistantDisplayPayload.TYPE)) {
					var response = envelope.response();
					ServerPlayNetworking.send(player, new AssistantDisplayPayload(dimension.location().toString(), response.mode(), response.llmStatus(), response.answer(),
						response.targets().stream().limit(8).map(position -> new BlockPos(position.x(), position.y(), position.z())).toList()));
				}
			});
		});
	}

	private static void showResponse(CommandSourceStack source, AssistantResponseDto response) {
		source.sendSuccess(() -> Component.translatable("command.mineassist.response.header", response.mode(), response.llmStatus()), false);
		source.sendSuccess(() -> Component.literal(response.answer()), false);
		for (String suggestion : response.suggestions()) {
			source.sendSuccess(() -> Component.translatable("command.mineassist.response.suggestion", suggestion), false);
		}
		response.targets().stream().limit(8).forEach(position -> source.sendSuccess(() -> Component.translatable(
			"command.mineassist.response.target", position.x(), position.y(), position.z()
		), false));
		for (var reference : response.sources()) {
			source.sendSuccess(() -> Component.translatable("command.mineassist.response.source", reference.title(), reference.source()), false);
		}
		for (String limitation : response.limitations()) {
			source.sendSuccess(() -> Component.translatable("command.mineassist.response.limitation", limitation), false);
		}
	}
}

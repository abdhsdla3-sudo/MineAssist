package com.mineassist.command;

import com.mineassist.MineAssist;
import com.mineassist.network.BackendClient;
import com.mineassist.dto.AssistantResponseDto;
import com.mineassist.dto.BlockPositionDto;
import com.mineassist.network.AssistantDisplayPayload;
import com.mineassist.network.RequestMetrics;
import com.mineassist.network.PendingAnalysis;
import com.mineassist.ui.AssistantText;
import com.mineassist.build.BuildText;
import net.fabricmc.fabric.api.networking.v1.ServerPlayNetworking;
import net.fabricmc.fabric.api.networking.v1.ServerPlayConnectionEvents;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerLifecycleEvents;
import net.minecraft.core.BlockPos;
import java.util.Set;
import java.util.Map;
import java.util.Locale;
import java.util.UUID;
import java.util.Objects;
import java.util.concurrent.ConcurrentHashMap;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.network.chat.Component;
import com.mojang.brigadier.exceptions.CommandSyntaxException;
import com.mojang.brigadier.Command;

public final class BackendCommandSupport {
	private static final Map<UUID, PendingAnalysis> PENDING_PLAYERS = new ConcurrentHashMap<>();
	private static final boolean DEBUG_METRICS = Boolean.getBoolean("mineassist.debug");
	private BackendCommandSupport() {
	}

	public static boolean isDebugEnabled() {
		return DEBUG_METRICS;
	}

	public static void registerLifecycleCallbacks() {
		ServerPlayConnectionEvents.DISCONNECT.register((handler, server) -> cancelPlayer(handler.player.getUUID()));
		ServerLifecycleEvents.SERVER_STOPPED.register(server -> {
			var previous = java.util.List.copyOf(PENDING_PLAYERS.values());
			PENDING_PLAYERS.clear();
			previous.forEach(PendingAnalysis::cancel);
		});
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
				var llm = response.llm();
				if (llm == null) {
					source.sendSuccess(() -> Component.translatable("command.mineassist.status.llm.unknown"), false);
				} else {
					source.sendSuccess(() -> Component.translatable("command.mineassist.status.llm." + llm.availability(), llm.model() == null ? "" : llm.model()), false);
					if (llm.availability().equals("model_available") && llm.loaded() == null) {
						source.sendSuccess(() -> Component.translatable("command.mineassist.status.llm.runtime_unknown"), false);
					}
				}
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
		if (PENDING_PLAYERS.putIfAbsent(source.getPlayer().getUUID(), new PendingAnalysis()) != null) {
			source.sendFailure(Component.translatable("command.mineassist.request.busy"));
			return false;
		}
		return true;
	}

	public static int routeQuestion(CommandSourceStack source, String question) throws CommandSyntaxException {
		var player = source.getPlayerOrException();
		if (com.mineassist.ui.ControlHelp.matches(question)) {
			return com.mineassist.ui.ControlHelp.show(source);
		}
		if (!beginRequest(source, question)) {
			return 0;
		}
		var dimension = player.level().dimension();
		PendingAnalysis pending = PENDING_PLAYERS.get(player.getUUID());
		source.sendSuccess(() -> Component.translatable("command.mineassist.request.routing"), false);
		var future = BackendClient.getInstance().route(question);
		pending.attach(future);
		future.whenComplete((route, error) -> source.getServer().execute(() -> {
			if (!Objects.equals(pending, PENDING_PLAYERS.get(player.getUUID()))) {
				return;
			}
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
				collectionFailed(source, failure);
			}
		}));
		return Command.SINGLE_SUCCESS;
	}

	public static int showBuildCatalog(CommandSourceStack source) throws CommandSyntaxException {
		var player = source.getPlayerOrException();
		if (!beginRequest(source, "build catalog")) { return 0; }
		var dimension = player.level().dimension();
		PendingAnalysis pending = PENDING_PLAYERS.get(player.getUUID());
		source.sendSuccess(() -> Component.translatable("command.mineassist.build.loading"), false);
		var future = BackendClient.getInstance().buildCatalog();
		pending.attach(future);
		future.whenComplete((catalog, error) -> source.getServer().execute(() -> {
			if (!PENDING_PLAYERS.remove(player.getUUID(), pending) || source.getServer().getPlayerList().getPlayer(player.getUUID()) != player) { return; }
			if (!player.level().dimension().equals(dimension)) {
				source.sendFailure(Component.translatable("command.mineassist.response.stale"));
				return;
			}
			if (error != null || catalog == null) {
				source.sendFailure(Component.translatable("command.mineassist.build.unavailable"));
				return;
			}
			if (catalog.designs().isEmpty()) {
				source.sendSuccess(() -> Component.translatable("command.mineassist.build.empty"), false);
				return;
			}
			for (var design : catalog.designs().stream().limit(3).toList()) {
				source.sendSuccess(() -> Component.translatable("command.mineassist.build.entry", Component.literal(design.title()), design.designId(), design.revision()), false);
				var materials = Component.empty();
				for (var material : design.materials()) {
					if (!materials.getSiblings().isEmpty()) { materials.append(Component.literal(", ")); }
					materials.append(BuildText.item(material.itemId(), material.count()));
				}
				source.sendSuccess(() -> Component.translatable("command.mineassist.build.materials", materials), false);
			}
			source.sendSuccess(() -> Component.translatable("command.mineassist.build.preview", Math.min(3, catalog.designs().size()), catalog.designs().size()), false);
		}));
		return Command.SINGLE_SUCCESS;
	}

	public static void cancelRequest(CommandSourceStack source) {
		cancelPlayer(source.getPlayer().getUUID());
	}

	private static boolean cancelPlayer(UUID playerId) {
		PendingAnalysis pending = PENDING_PLAYERS.remove(playerId);
		if (pending == null) {
			return false;
		}
		pending.cancel();
		return true;
	}

	public static int cancelAnalysis(CommandSourceStack source) throws CommandSyntaxException {
		if (!cancelPlayer(source.getPlayerOrException().getUUID())) {
			source.sendFailure(Component.translatable("command.mineassist.request.not_pending"));
			return 0;
		}
		source.sendSuccess(() -> Component.translatable("command.mineassist.request.cancelled"), false);
		return Command.SINGLE_SUCCESS;
	}

	public static int inferLogicGoal(CommandSourceStack source, String question) throws CommandSyntaxException {
		var player = source.getPlayerOrException();
		if (!beginRequest(source, question)) { return 0; }
		var dimension = player.level().dimension();
		PendingAnalysis pending = PENDING_PLAYERS.get(player.getUUID());
		source.sendSuccess(() -> Component.literal("[MineAssist] LLM이 원하는 동작을 해석 중입니다. /ai cancel로 대기를 취소할 수 있습니다."), false);
		var future = BackendClient.getInstance().logicIntent(question);
		pending.attach(future);
		future.whenComplete((result, error) -> source.getServer().execute(() -> {
			if (!PENDING_PLAYERS.remove(player.getUUID(), pending) || source.getServer().getPlayerList().getPlayer(player.getUUID()) != player) { return; }
			if (!player.level().dimension().equals(dimension)) { source.sendFailure(Component.translatable("command.mineassist.response.stale")); return; }
			if (error != null || result == null) { source.sendFailure(Component.translatable("command.mineassist.backend.unavailable")); return; }
			source.sendSuccess(() -> Component.literal("[AI 목표 해석 · " + result.llmStatus() + "] " + result.interpretation()), false);
			if (!result.clarifyingQuestion().isBlank()) { source.sendSuccess(() -> Component.literal(result.clarifyingQuestion()), false); }
			if (!result.goal().equals("UNKNOWN")) {
				source.sendSuccess(() -> Component.literal("원하는 동작이 맞으면 클릭 [" + result.goal() + " 목표로 시작]").withStyle(style -> style
					.withColor(net.minecraft.ChatFormatting.AQUA).withClickEvent(new net.minecraft.network.chat.ClickEvent.RunCommand("/ai logic " + result.goal().toLowerCase(Locale.ROOT)))), false);
			}
		}));
		return Command.SINGLE_SUCCESS;
	}

	public static int collectionFailed(CommandSourceStack source, Exception failure) {
		cancelRequest(source);
		MineAssist.LOGGER.debug("MineAssist context collection failed", failure);
		source.sendFailure(Component.translatable("command.mineassist.request.collection_failed"));
		return 0;
	}

	public static void sendAssistant(CommandSourceStack source, String json, String expectedMode, Set<BlockPositionDto> allowedTargets, RequestMetrics metrics) {
		var player = source.getPlayer();
		var dimension = player.level().dimension();
		long networkStarted = System.nanoTime();
		PendingAnalysis pending = PENDING_PLAYERS.get(player.getUUID());
		if (pending == null) {
			return;
		}
		source.sendSuccess(() -> Component.translatable("command.mineassist.backend.analyzing"), false);
		var future = BackendClient.getInstance().assist(json);
		pending.attach(future);
		future.whenComplete((envelope, error) -> {
			double networkMs = (System.nanoTime() - networkStarted) / 1_000_000.0;
			source.getServer().execute(() -> {
				if (!PENDING_PLAYERS.remove(player.getUUID(), pending)) {
					return;
				}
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
				if (DEBUG_METRICS) {
					double totalMs = (System.nanoTime() - pending.startedNanos()) / 1_000_000.0;
					String details = String.format(Locale.ROOT,
						"scan=%.2fms (%d read, %d relevant, %d skipped), context=%.2fms, JSON=%.2fms, HTTP=%.2fms, total=%.2fms",
						metrics.scanMs(), metrics.scannedBlocks(), metrics.relevantBlocks(), metrics.skippedBlocks(), metrics.contextMs(), metrics.serializationMs(), networkMs, totalMs);
					MineAssist.LOGGER.info("MineAssist timings: {} backend={}", details, envelope.response().timings());
					source.sendSuccess(() -> Component.literal("[MineAssist/debug] " + details), false);
				}
				if (ServerPlayNetworking.canSend(player, AssistantDisplayPayload.TYPE)) {
					var response = envelope.response();
					ServerPlayNetworking.send(player, new AssistantDisplayPayload(dimension.location().toString(), response.mode(), response.llmStatus(), response.answer(),
						response.targets().stream().limit(8).map(position -> new BlockPos(position.x(), position.y(), position.z())).toList()));
				}
			});
		});
	}

	private static void showResponse(CommandSourceStack source, AssistantResponseDto response) {
		source.sendSuccess(() -> Component.translatable("command.mineassist.response.header", AssistantText.mode(response.mode()), AssistantText.model(response.llmStatus())), false);
		source.sendSuccess(() -> Component.literal(response.answer()), false);
		for (String suggestion : response.suggestions().stream().limit(DEBUG_METRICS ? 32 : 3).toList()) {
			source.sendSuccess(() -> Component.translatable("command.mineassist.response.suggestion", suggestion), false);
		}
		response.targets().stream().limit(8).forEach(position -> source.sendSuccess(() -> Component.translatable(
			"command.mineassist.response.target", position.x(), position.y(), position.z()
		), false));
		if (!response.sources().isEmpty()) {
			var references = Component.empty();
			for (var reference : response.sources().stream().limit(DEBUG_METRICS ? 10 : 2).toList()) {
				if (!references.getSiblings().isEmpty()) {
					references.append(Component.literal(" · "));
				}
				references.append(AssistantText.source(reference));
			}
			source.sendSuccess(() -> Component.translatable("command.mineassist.response.sources", references), false);
		}
		if (DEBUG_METRICS) {
			for (String limitation : response.limitations()) {
				source.sendSuccess(() -> Component.translatable("command.mineassist.response.limitation", limitation), false);
			}
		}
	}
}

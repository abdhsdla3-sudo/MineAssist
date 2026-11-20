package com.mineassist.command;

import static com.mojang.brigadier.arguments.StringArgumentType.getString;
import static com.mojang.brigadier.arguments.StringArgumentType.greedyString;

import com.mineassist.context.PlayerContextCollector;
import com.mineassist.context.StructureContextCollector;
import com.mineassist.context.StructureScanResult;
import com.mineassist.context.WorldStructureScanner;
import com.mineassist.dto.AiRequestDto;
import com.mineassist.dto.StructureBlockDto;
import com.mineassist.dto.StructureContextDto;
import com.mineassist.serialization.MineAssistJson;
import com.mineassist.network.RequestMetrics;
import com.mojang.brigadier.Command;
import com.mojang.brigadier.CommandDispatcher;
import com.mojang.brigadier.exceptions.CommandSyntaxException;
import java.nio.charset.StandardCharsets;
import java.util.stream.Collectors;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.Commands;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerPlayer;

public final class EngineeringCommand {
	private EngineeringCommand() {
	}

	public static void register(CommandDispatcher<CommandSourceStack> dispatcher) {
		dispatcher.register(Commands.literal("eng")
		.executes(context -> showUsage(context.getSource()))
		.then(Commands.argument("question", greedyString())
			.executes(context -> handle(
				context.getSource(),
				getString(context, "question")
			))));
	}

	private static int handle(CommandSourceStack source, String question) throws CommandSyntaxException {
		try {
			return run(source, question, false);
		} catch (RuntimeException failure) {
			return BackendCommandSupport.collectionFailed(source, failure);
		}
	}

	public static int runAccepted(CommandSourceStack source, String question) throws CommandSyntaxException {
		return run(source, question, true);
	}

	private static int run(CommandSourceStack source, String question, boolean accepted) throws CommandSyntaxException {
		ServerPlayer player = source.getPlayerOrException();
		if (!accepted && !BackendCommandSupport.beginRequest(source, question)) {
			return 0;
		}
		long started = System.nanoTime();
		StructureScanResult scanResult = WorldStructureScanner.scan(player);
		if (accepted && scanResult.targetPosition().isEmpty()) {
			// A routed concept question ("레드스톤 틱이 뭐야?") needs no target; scan where the player stands
			// so the Backend can still answer from knowledge instead of the question being dropped.
			scanResult = WorldStructureScanner.scanAt(player.level(), player.blockPosition().below());
		}

		if (BackendCommandSupport.isDebugEnabled()) {
			source.sendSuccess(() -> Component.translatable("command.mineassist.engineering.header"), false);
			source.sendSuccess(() -> Component.translatable("command.mineassist.request.question", question), false);
		}
		if (scanResult.targetPosition().isEmpty() || scanResult.targetState().isEmpty()) {
			BackendCommandSupport.cancelRequest(source);
			source.sendFailure(Component.translatable("command.mineassist.engineering.no_target"));
			return 0;
		}

		StructureContextDto structureContext = StructureContextCollector.collect(player.level(), scanResult);
		AiRequestDto request = AiRequestDto.engineering(
			question,
			PlayerContextCollector.collect(player),
			structureContext
		);
		long collected = System.nanoTime();
		String json = MineAssistJson.serialize(request);
		long serialized = System.nanoTime();
		if (BackendCommandSupport.isDebugEnabled()) {
			var targetPosition = structureContext.target().position();
			source.sendSuccess(() -> Component.translatable(
				"command.mineassist.engineering.target",
				structureContext.target().state().blockId(),
				targetPosition.x(),
				targetPosition.y(),
				targetPosition.z()
			), false);

			long hopperCount = count(structureContext, "HOPPER");
			long chestCount = count(structureContext, "CHEST");
			long furnaceCount = count(structureContext, "FURNACE") + count(structureContext, "BLAST_FURNACE") + count(structureContext, "SMOKER");
			long barrelCount = count(structureContext, "BARREL");
			long shulkerCount = count(structureContext, "SHULKER_BOX");
			long dispensingCount = count(structureContext, "DROPPER") + count(structureContext, "DISPENSER");
			source.sendSuccess(() -> Component.translatable(
				"command.mineassist.engineering.scan_summary",
				hopperCount,
				chestCount,
				furnaceCount,
				barrelCount,
				shulkerCount,
				dispensingCount,
				WorldStructureScanner.SCAN_RADIUS
			), false);
			long containerCount = structureContext.structureBlocks().stream()
				.filter(block -> block.blockEntity() != null && block.blockEntity().inventory() != null)
				.count();
			long occupiedSlotCount = structureContext.structureBlocks().stream()
				.filter(block -> block.blockEntity() != null && block.blockEntity().inventory() != null)
				.mapToLong(block -> block.blockEntity().inventory().occupiedSlots().size())
				.sum();
			source.sendSuccess(() -> Component.translatable(
				"command.mineassist.engineering.inventory_summary",
				containerCount,
				occupiedSlotCount
			), false);

			if (!structureContext.structureBlocks().isEmpty()) {
				source.sendSuccess(() -> Component.translatable(
					"command.mineassist.engineering.scan_positions",
					formatPositions(structureContext)
				), false);
			}
			source.sendSuccess(() -> Component.translatable(
				"command.mineassist.request.json_size",
				json.getBytes(StandardCharsets.UTF_8).length
			), false);
		}
		BackendCommandSupport.sendAssistant(source, json, "engineering", structureContext.structureBlocks().stream()
			.map(StructureBlockDto::position).collect(Collectors.toUnmodifiableSet()), new RequestMetrics(
			(collected - started) / 1_000_000.0, (serialized - collected) / 1_000_000.0,
			scanResult.elapsedNanos() / 1_000_000.0, scanResult.scannedBlocks(), structureContext.structureBlocks().size(), scanResult.skippedBlocks()));

		return Command.SINGLE_SUCCESS;
	}

	private static int showUsage(CommandSourceStack source) {
		source.sendFailure(Component.translatable("command.mineassist.engineering.usage"));
		return 0;
	}

	private static long count(StructureContextDto structureContext, String role) {
		return structureContext.structureBlocks().stream()
			.filter(block -> block.role().equals(role))
			.count();
	}

	private static String formatPositions(StructureContextDto structureContext) {
		return structureContext.structureBlocks().stream()
			.limit(8)
			.map(EngineeringCommand::formatPosition)
			.collect(Collectors.joining(", "));
	}

	private static String formatPosition(StructureBlockDto block) {
		return "%s@(%d,%d,%d)".formatted(
			block.role(),
			block.position().x(),
			block.position().y(),
			block.position().z()
		);
	}
}

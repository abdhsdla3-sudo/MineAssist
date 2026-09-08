package com.mineassist.command;

import static com.mojang.brigadier.arguments.StringArgumentType.getString;
import static com.mojang.brigadier.arguments.StringArgumentType.greedyString;

import com.mineassist.context.StructureBlockRef;
import com.mineassist.context.StructureBlockType;
import com.mineassist.context.StructureScanResult;
import com.mineassist.context.WorldStructureScanner;
import com.mojang.brigadier.Command;
import com.mojang.brigadier.CommandDispatcher;
import com.mojang.brigadier.exceptions.CommandSyntaxException;
import java.util.stream.Collectors;
import net.minecraft.core.registries.BuiltInRegistries;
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
		ServerPlayer player = source.getPlayerOrException();
		StructureScanResult scanResult = WorldStructureScanner.scan(player);

		source.sendSuccess(() -> Component.translatable("command.mineassist.engineering.header"), false);
		source.sendSuccess(() -> Component.translatable("command.mineassist.request.question", question), false);
		if (scanResult.targetPosition().isEmpty() || scanResult.targetState().isEmpty()) {
			source.sendFailure(Component.translatable("command.mineassist.engineering.no_target"));
			return 0;
		}

		var targetPosition = scanResult.targetPosition().orElseThrow();
		var targetState = scanResult.targetState().orElseThrow();
		source.sendSuccess(() -> Component.translatable(
			"command.mineassist.engineering.target",
			BuiltInRegistries.BLOCK.getKey(targetState.getBlock()).toString(),
			targetPosition.getX(),
			targetPosition.getY(),
			targetPosition.getZ()
		), false);

		long hopperCount = count(scanResult, StructureBlockType.HOPPER);
		long chestCount = count(scanResult, StructureBlockType.CHEST);
		long furnaceCount = count(scanResult, StructureBlockType.FURNACE);
		source.sendSuccess(() -> Component.translatable(
			"command.mineassist.engineering.scan_summary",
			hopperCount,
			chestCount,
			furnaceCount,
			WorldStructureScanner.SCAN_RADIUS
		), false);

		if (!scanResult.structureBlocks().isEmpty()) {
			source.sendSuccess(() -> Component.translatable(
				"command.mineassist.engineering.scan_positions",
				formatPositions(scanResult)
			), false);
		}
		source.sendSuccess(() -> Component.translatable("command.mineassist.engineering.pending"), false);

		return Command.SINGLE_SUCCESS;
	}

	private static int showUsage(CommandSourceStack source) {
		source.sendFailure(Component.translatable("command.mineassist.engineering.usage"));
		return 0;
	}

	private static long count(StructureScanResult scanResult, StructureBlockType type) {
		return scanResult.structureBlocks().stream()
			.filter(block -> block.type() == type)
			.count();
	}

	private static String formatPositions(StructureScanResult scanResult) {
		return scanResult.structureBlocks().stream()
			.limit(8)
			.map(EngineeringCommand::formatPosition)
			.collect(Collectors.joining(", "));
	}

	private static String formatPosition(StructureBlockRef block) {
		return "%s@(%d,%d,%d)".formatted(
			block.type(),
			block.position().getX(),
			block.position().getY(),
			block.position().getZ()
		);
	}
}

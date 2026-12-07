package com.mineassist.command;

import static com.mojang.brigadier.arguments.StringArgumentType.getString;
import static com.mojang.brigadier.arguments.StringArgumentType.greedyString;

import com.mineassist.context.PlayerContextCollector;
import com.mineassist.dto.AiRequestDto;
import com.mineassist.dto.ItemStackDto;
import com.mineassist.dto.PlayerContextDto;
import com.mineassist.serialization.MineAssistJson;
import com.mineassist.network.RequestMetrics;
import com.mojang.brigadier.Command;
import com.mojang.brigadier.CommandDispatcher;
import com.mojang.brigadier.exceptions.CommandSyntaxException;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.Set;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.Commands;
import net.minecraft.network.chat.Component;

public final class BasicCommand {
	private BasicCommand() {
	}

	public static void register(CommandDispatcher<CommandSourceStack> dispatcher) {
		dispatcher.register(Commands.literal("basic")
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
		var player = source.getPlayerOrException();
		if (!accepted && com.mineassist.ui.ControlHelp.matches(question)) {
			return com.mineassist.ui.ControlHelp.show(source);
		}
		if (!accepted && !BackendCommandSupport.beginRequest(source, question)) {
			return 0;
		}
		long started = System.nanoTime();
		PlayerContextDto playerContext = PlayerContextCollector.collect(player);
		long collected = System.nanoTime();
		String json = MineAssistJson.serialize(AiRequestDto.basic(question, playerContext));
		long serialized = System.nanoTime();

		if (BackendCommandSupport.isDebugEnabled()) {
			source.sendSuccess(() -> Component.translatable("command.mineassist.basic.header"), false);
			source.sendSuccess(() -> Component.translatable("command.mineassist.request.question", question), false);
			source.sendSuccess(() -> Component.translatable(
				"command.mineassist.basic.context",
				formatDecimal(playerContext.health()),
				formatDecimal(playerContext.maxHealth()),
				playerContext.hunger(),
				playerContext.inventory().size(),
				formatItem(playerContext.mainHand())
			), false);
			source.sendSuccess(() -> Component.translatable(
				"command.mineassist.request.json_size",
				json.getBytes(StandardCharsets.UTF_8).length
			), false);
		}
		BackendCommandSupport.sendAssistant(source, json, "basic", Set.of(), new RequestMetrics(
			(collected - started) / 1_000_000.0, (serialized - collected) / 1_000_000.0, 0, 0, 0, 0));

		return Command.SINGLE_SUCCESS;
	}

	private static int showUsage(CommandSourceStack source) {
		source.sendFailure(Component.translatable("command.mineassist.basic.usage"));
		return 0;
	}

	private static String formatItem(ItemStackDto item) {
		return item.isEmpty() ? "-" : item.id() + " x" + item.count();
	}

	private static String formatDecimal(double value) {
		return String.format(Locale.ROOT, "%.1f", value);
	}
}
